"""Service layer for Salesforce sync operations."""
from datetime import date, datetime, timezone
from app.core.timeutil import utcnow
from typing import List, Optional

from sqlalchemy.orm import Session
from app.models.marketplace import IntegrationInstance
from app.models.marketplace import IntegrationConnector
from app.models.pipeline import Opportunity
from app.core.codigos_de_error import error

#: 09-12-2026 (PENDIENTE 42, segunda parte): entrada, salida y bidireccional, de verdad
#: (antes solo entrada y las otras dos daban 422). Conflictos: ver `resolver_conflicto`.
SENTIDOS_IMPLEMENTADOS = ("bidirectional", "inbound", "outbound")


def _version_de_api() -> str:
    """Version de la API REST de Salesforce (`SALESFORCE_API_VERSION`; ronda 2
    auditoria 2026-11-22, §6: antes `v57.0` escrito en la URL)."""
    from app.core.config import settings
    v = str(getattr(settings, "SALESFORCE_API_VERSION", "") or "v57.0").strip()
    return v if v.startswith("v") else f"v{v}"

def get_salesforce_instance(db: Session, instance_id: str, org_id: Optional[str]):
    """Return enabled IntegrationInstance for Salesforce, scoped to org."""

    return (
        db.query(IntegrationInstance)
        .filter(
            IntegrationInstance.id == instance_id,
            IntegrationInstance.organization_id == org_id,
            IntegrationInstance.is_enabled == True,
        )
        .first()
    )


def get_salesforce_connector(db: Session, connector_id: str):
    """Return IntegrationConnector with slug=='salesforce'."""

    return (
        db.query(IntegrationConnector)
        .filter(
            IntegrationConnector.id == connector_id,
            IntegrationConnector.slug == "salesforce",
        )
        .first()
    )


def find_opportunity_by_external_id(db: Session, sf_id: str, org_id: Optional[str] = None):
    """La oportunidad ya importada con ese id de Salesforce, o None. Con `org_id`, solo dentro de esa empresa
    (PENDIENTE 16: el trabajo de fondo puede no tener la sesión filtrada y el mismo id podía casar con otra)."""
    q = db.query(Opportunity).filter(Opportunity.external_id == sf_id)
    if org_id:
        q = q.filter(Opportunity.organization_id == org_id)
    return q.first()


def _cliente_de(sf_opp: dict) -> str:
    """Nombre de la cuenta (nunca su id: no se enseñan identificadores) o, sin cuenta, «Salesforce»."""
    cuenta = sf_opp.get("Account") or {}
    return str((cuenta.get("Name") if isinstance(cuenta, dict) else None) or "Salesforce")[:255]


def upsert_opportunity(db: Session, sf_opp: dict, mapped_stage: str, close_date: Optional[date],
                       org_id: Optional[str] = None):
    """Crea o pone al día la oportunidad local de un registro de Salesforce.

    PENDIENTE 16 (04-12-2026): el alta fallaba siempre (`code` NOT NULL sin valor); además la fecha de cierre no se
    guardaba (el campo es `expected_close_date`) y el cliente quedaba con el id de la cuenta de Salesforce.
    """
    from app.models.pipeline import OpportunityStage
    sf_id = sf_opp.get("Id")
    existing = find_opportunity_by_external_id(db, sf_id, org_id)
    etapa = OpportunityStage(mapped_stage)
    if existing:
        existing.name = (sf_opp.get("Name") or existing.name)[:255]
        if sf_opp.get("Amount") is not None:
            existing.expected_revenue = sf_opp.get("Amount")
        existing.stage = etapa
        if sf_opp.get("Account"):
            existing.client_name = _cliente_de(sf_opp)
        if close_date:
            existing.expected_close_date = close_date
        return None
    from app.services.numbering import next_numbered_code
    new_opp = Opportunity(
        code=next_numbered_code(db, "opportunity", prefix="OPP", padding=4, org_id=org_id),
        name=(sf_opp.get("Name") or "Salesforce")[:255],
        client_name=_cliente_de(sf_opp),
        stage=etapa,
        expected_revenue=sf_opp.get("Amount") or 0,
        external_id=sf_id,
        expected_close_date=close_date,
    )
    if org_id:
        new_opp.organization_id = org_id
    db.add(new_opp)
    db.flush()   # el siguiente código de la numeración ya ve este
    return new_opp


def commit_opportunities(db: Session) -> None:
    """Flush upserted opportunities to the database."""
    db.commit()


def update_instance_sync_status(
    db: Session, inst, records: int, errors: List[str]
) -> None:
    """Persist last-sync metadata on the IntegrationInstance."""
    inst.last_sync_at = utcnow()
    inst.last_sync_status = "error" if errors else "ok"
    inst.last_sync_records = records
    inst.last_error = "; ".join(errors) if errors else None
    db.commit()


# ── Sincronizacion de oportunidades (segunda auditoria 2026-11, n.º 20) ──────
# Estaba entera en el endpoint. Aqui la ejecuta el worker via `encolar`.
#
# 09-12-2026 (PENDIENTE 42, segunda parte): salida y bidireccional.
#
# - **Entrada**: oportunidades abiertas de Salesforce y, desde la última sincronización, también las
#   cerradas que cambiaron (para traer «ganada»/«perdida» de las ya importadas). Paginación por
#   `nextRecordsUrl` (solo del mismo origen).
# - **Salida**: las oportunidades de contecflow enlazadas (`external_id`) que cambiaron desde la última
#   sincronización se actualizan en Salesforce (`PATCH /sobjects/Opportunity/{Id}`: nombre, importe,
#   fase y fecha de cierre); las que no están enlazadas se crean (`POST /sobjects/Opportunity`) si la
#   instalación lo permite (`crear_en_salesforce`, «si» por defecto) y no están perdidas ni canceladas, y
#   se enlazan con el id devuelto. La fase sale de `STAGE_MAP` al revés (`FASE_DE_SALIDA`).
# - **Bidireccional**: las dos cosas. **Conflicto** = la misma oportunidad cambió en los dos lados desde
#   la última sincronización (`LastModifiedDate` de Salesforce y `updated_at` de contecflow posteriores a
#   `last_sync_at`). Lo resuelve la regla de la instalación (`conflictos`):
#   `salesforce` (por defecto: el CRM es el sistema de registro de las oportunidades) gana Salesforce y se
#   importa; `contecflow` gana contecflow y se envía; `mas_reciente` gana el cambio más reciente. Cada
#   conflicto va en el resultado y en la auditoría (código, nombre y quién ganó), nunca se pierde en
#   silencio. La primera sincronización (sin `last_sync_at`) no tiene conflictos: manda la regla.
# - **Token**: con `refresh_token` + `client_id` (+ `client_secret`), un 401 renueva el token contra
#   `{CONECTOR_SALESFORCE_LOGIN_URL}/services/oauth2/token` y se guarda cifrado (con la `instance_url`
#   que devuelva). Reintentos y límite de ritmo: el cliente común de los conectores.

STAGE_MAP = {
    "Prospecting": "lead",
    "Qualification": "qualification",
    "Needs Analysis": "qualification",
    "Value Proposition": "proposal",
    "Id. Decision Makers": "proposal",
    "Perception Analysis": "negotiation",
    "Proposal/Price Quote": "proposal",
    "Negotiation/Review": "negotiation",
    "Closed Won": "won",
    "Closed Lost": "lost",
}
#: Fase de contecflow -> fase estándar de Salesforce (la primera de `STAGE_MAP` con ese destino).
FASE_DE_SALIDA = {
    "lead": "Prospecting", "qualification": "Qualification", "proposal": "Proposal/Price Quote",
    "negotiation": "Negotiation/Review", "won": "Closed Won", "lost": "Closed Lost", "cancelled": "Closed Lost",
}
REGLAS_DE_CONFLICTO = ("salesforce", "contecflow", "mas_reciente")
_CAMPOS_SOQL = "Id,Name,Amount,StageName,CloseDate,Account.Name,LastModifiedDate"


def preparar_sincronizacion(db: Session, instance_id: str, org_id: Optional[str]):
    """(instancia, url, token) o ErrorDeDominio 404/400/503, como antes."""
    inst, config = _instancia_y_config(db, instance_id, org_id)
    sf_base = config.get("instance_url", "")
    access_token = config.get("access_token", "")
    if not sf_base or not (access_token or config.get("refresh_token")):
        raise error(503, "esign_credenciales_incompletas", detail="Salesforce credentials incomplete. Configure instance_url and access_token in the integration settings.", servicio="Salesforce")
    return inst, sf_base, access_token


def _instancia_y_config(db: Session, instance_id: str, org_id: Optional[str]):
    import logging
    inst = get_salesforce_instance(db, instance_id, org_id)
    if not inst:
        raise error(404, "no_encontrado", detail="Salesforce integration instance not found or disabled", que="integracion")
    if not get_salesforce_connector(db, inst.connector_id):
        raise error(400, "integracion_no_es_salesforce", detail="This instance is not a Salesforce connector")
    try:
        from app.services.marketplace_service import config_de_instancia
        config = config_de_instancia(db, inst)
    except Exception:
        logging.getLogger(__name__).debug("salesforce: configuración ilegible", exc_info=True)
        config = {}
    return inst, config


class _Sesion:
    """Llamadas a la API REST de Salesforce de una instalación, con renovación del token en un 401."""

    def __init__(self, db: Session, inst, config: dict, http=None):
        from app.services.conectores_marketplace.base import Contexto
        from app.services.conectores_marketplace.http import cliente_para
        self.db, self.inst, self.config = db, inst, config
        self.http = http or cliente_para(db, "salesforce")
        self.ctx = Contexto(config=config, http=self.http, guardar=self._guardar)

    def _guardar(self, cambios: dict) -> None:
        from app.services.conectores_marketplace.sincronizacion import _guardar_config
        self.config.update(cambios)
        _guardar_config(self.db, self.inst, self.config, None)
        self.db.commit()

    @property
    def base(self) -> str:
        from app.core.outbound_url import validate_outbound_url
        url = str(self.config.get("instance_url") or "").rstrip("/")
        validate_outbound_url(url, field="instance_url", require_https=True)
        return f"{url}/services/data/{_version_de_api()}"

    def _token(self, forzar: bool) -> str:
        from app.core.config import settings
        from app.services.conectores_marketplace import oauth
        tok = self.config.get("access_token")
        if tok and not forzar:
            return str(tok)
        if not (self.config.get("refresh_token") and self.config.get("client_id")):
            from app.services.conectores_marketplace.base import ErrorDeConector
            raise ErrorDeConector("AUTH_FAILED", "Token de Salesforce caducado y sin refresh_token", estado_http=401)
        cuerpo = {"grant_type": "refresh_token", "refresh_token": self.config["refresh_token"],
                  "client_id": self.config["client_id"]}
        if self.config.get("client_secret"):
            cuerpo["client_secret"] = self.config["client_secret"]
        return oauth.renovar(self.ctx, f"{settings.CONECTOR_SALESFORCE_LOGIN_URL.rstrip('/')}/services/oauth2/token",
                             cuerpo)

    def json(self, metodo: str, ruta_o_url: str, **kw):
        from app.services.conectores_marketplace import oauth

        def llamar(tok):
            url = ruta_o_url if ruta_o_url.startswith("https://") else f"{self.base}{ruta_o_url}"
            return self.http.json(metodo, url, headers={"Authorization": f"Bearer {tok}"}, **kw)
        return oauth.con_renovacion(self.ctx, self._token, llamar)

    def consulta(self, soql: str, max_paginas: int) -> list:
        from app.core.outbound_url import mismo_origen
        r = self.json("GET", "/query", params={"q": soql})
        filas = list(r.get("records") or [])
        for _ in range(max_paginas - 1):
            siguiente = r.get("nextRecordsUrl")
            if not siguiente:
                break
            url = f"{str(self.config.get('instance_url')).rstrip('/')}{siguiente}"
            if not mismo_origen(self.base, url):
                break
            r = self.json("GET", url)
            filas.extend(r.get("records") or [])
        return filas


def probar_conexion(db: Session, instance_id: str, org_id: Optional[str], http=None) -> dict:
    """Prueba real contra Salesforce (23-11-2026), solo lectura:

    - `credencial`: `GET /services/data/{version}/limits` (token válido —o renovado— y versión de API).
    - `oportunidades`: `SELECT Id FROM Opportunity LIMIT 1` (la lectura que usa la entrada).
    - `salida`: `GET /sobjects/Opportunity/describe` dice si el usuario puede crear y editar
      oportunidades (`createable`/`updateable`), lo que usa la salida. No escribe nada.

    Nunca devuelve el texto de la respuesta remota más allá del mensaje de error recortado."""
    from app.services.conectores_marketplace.base import ErrorDeConector

    preparar_sincronizacion(db, instance_id, org_id)
    inst, config = _instancia_y_config(db, instance_id, org_id)
    sesion = _Sesion(db, inst, config, http)
    resultado = {"ok": False, "verificado": "nada", "credencial": False, "oportunidades": False,
                 "salida": False, "api_version": _version_de_api()}
    try:
        sesion.json("GET", "/limits")
        resultado.update(credencial=True, verificado="credencial")
        sesion.json("GET", "/query", params={"q": "SELECT Id FROM Opportunity LIMIT 1"})
        resultado.update(oportunidades=True, verificado="credencial_y_uso", ok=True)
        d = sesion.json("GET", "/sobjects/Opportunity/describe")
        resultado["salida"] = bool(d.get("createable") and d.get("updateable"))
    except ErrorDeConector as exc:
        resultado.update(codigo=exc.codigo, status=exc.estado_http, error=exc.mensaje[:300])
    except Exception as exc:  # noqa: BLE001 - se informa la clase, no el texto
        import logging
        logging.getLogger(__name__).info("prueba de Salesforce fallida", exc_info=True)
        resultado["error"] = type(exc).__name__
    resultado["llamadas"] = sesion.http.llamadas
    return resultado


def _instante(valor) -> Optional[datetime]:
    """`2026-12-09T10:00:00.000+0000` (Salesforce) o datetime de la base -> aware UTC."""
    if valor is None:
        return None
    if isinstance(valor, datetime):
        return valor if valor.tzinfo else valor.replace(tzinfo=timezone.utc)
    texto = str(valor).replace("Z", "+00:00")
    if len(texto) > 5 and texto[-5] in "+-" and texto[-3] != ":":
        texto = texto[:-2] + ":" + texto[-2:]
    try:
        d = datetime.fromisoformat(texto)
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def resolver_conflicto(regla: str, cambio_sf: Optional[datetime], cambio_local: Optional[datetime]) -> str:
    """Quién gana cuando la oportunidad cambió en los dos lados: `salesforce` o `contecflow`."""
    if regla == "contecflow":
        return "contecflow"
    if regla == "mas_reciente" and cambio_sf and cambio_local:
        return "contecflow" if cambio_local > cambio_sf else "salesforce"
    return "salesforce"


def _cuerpo_de_salida(opp, *, al_crear: bool) -> dict:
    from app.core.timeutil import utcnow
    cuerpo = {"Name": (opp.name or "")[:120], "StageName": FASE_DE_SALIDA.get(getattr(opp.stage, "value", opp.stage),
                                                                             "Prospecting")}
    if opp.expected_revenue is not None:
        cuerpo["Amount"] = float(opp.expected_revenue)
    cierre = opp.expected_close_date or (utcnow().date() if al_crear else None)   # Salesforce la exige al crear
    if cierre:
        cuerpo["CloseDate"] = cierre.isoformat()
    return cuerpo


class _Pasada:
    """El estado de una sincronización: recuentos, conflictos y lo ya aplicado (para no devolverlo)."""

    def __init__(self, db: Session, org: str, sesion: "_Sesion", regla: str, ultimo: Optional[datetime],
                 direction: str):
        self.db, self.org, self.sesion, self.regla, self.ultimo, self.direction = db, org, sesion, regla, ultimo, direction
        self.entrada = self.salida = self.creadas = 0
        self.errores: List[str] = []
        self.conflictos: List[dict] = []
        self.importadas: set = set()       # ids de Salesforce ya aplicados en esta pasada
        self.a_enviar: set = set()         # ids locales que ganaron un conflicto


def _cambio_local(o) -> Optional[datetime]:
    return _instante(o.updated_at or o.created_at)


def _gana_contecflow(p: _Pasada, local, sf_opp: dict) -> bool:
    """Conflicto (cambió en los dos lados desde la última pasada): lo apunta y dice si gana contecflow."""
    if p.direction != "bidirectional" or local is None or not p.ultimo:
        return False
    cambio_sf, cambio_cf = _instante(sf_opp.get("LastModifiedDate")), _cambio_local(local)
    if not ((cambio_cf or p.ultimo) > p.ultimo and (cambio_sf or p.ultimo) > p.ultimo):
        return False
    ganador = resolver_conflicto(p.regla, cambio_sf, cambio_cf)
    p.conflictos.append({"codigo": local.code, "nombre": local.name, "ganador": ganador})
    if ganador == "contecflow":
        p.a_enviar.add(local.id)
    return ganador == "contecflow"


def _importar(p: _Pasada, sf_opp: dict) -> None:
    import logging
    try:
        close_date = date.fromisoformat(sf_opp["CloseDate"]) if sf_opp.get("CloseDate") else None
    except ValueError:
        close_date = None
    try:
        upsert_opportunity(p.db, sf_opp, STAGE_MAP.get(sf_opp.get("StageName", ""), "lead"), close_date, p.org)
        p.importadas.add(sf_opp.get("Id"))
        p.entrada += 1
    except Exception as exc:  # noqa: BLE001  una oportunidad mala no para las demás
        logging.getLogger(__name__).warning("salesforce: oportunidad no importada", exc_info=True)
        p.errores.append(f"Salesforce opportunity: {type(exc).__name__}")


def _traer(p: _Pasada) -> None:
    from app.core.config import settings
    from app.services.conectores_marketplace.base import ErrorDeConector
    filtro = "IsClosed = false"
    if p.ultimo:
        filtro = f"({filtro} OR LastModifiedDate > {p.ultimo.strftime('%Y-%m-%dT%H:%M:%SZ')})"
    try:
        soql = f"SELECT {_CAMPOS_SOQL} FROM Opportunity WHERE {filtro} ORDER BY LastModifiedDate DESC"  # noqa: S608 - SOQL con fecha propia, sin datos de fuera
        sf_opps = p.sesion.consulta(soql, settings.CONECTOR_MAX_PAGINAS)
    except ErrorDeConector as exc:
        p.errores.append(f"Salesforce API error: {exc.codigo}")
        return
    for sf_opp in sf_opps:
        local = find_opportunity_by_external_id(p.db, sf_opp.get("Id"), p.org)
        if not _gana_contecflow(p, local, sf_opp):
            _importar(p, sf_opp)
    p.db.commit()


def _enviar_una(p: _Pasada, opp, crear: bool) -> None:
    from app.services.conectores_marketplace.base import ErrorDeConector
    try:
        if opp.external_id:
            p.sesion.json("PATCH", f"/sobjects/Opportunity/{opp.external_id}", json=_cuerpo_de_salida(opp, al_crear=False))
            p.salida += 1
        elif crear and getattr(opp.stage, "value", opp.stage) not in ("lost", "cancelled"):
            r = p.sesion.json("POST", "/sobjects/Opportunity", json=_cuerpo_de_salida(opp, al_crear=True))
            if r.get("id"):
                opp.external_id = str(r["id"])
                p.creadas += 1
                p.salida += 1
    except ErrorDeConector as exc:
        p.errores.append(f"Salesforce {'update' if opp.external_id else 'create'} {opp.code}: {exc.codigo}")


def _llevar(p: _Pasada, crear: bool) -> None:
    opps = p.db.query(Opportunity).filter(Opportunity.organization_id == p.org,
                                          Opportunity.is_active.isnot(False)).all()
    for opp in opps:
        if opp.external_id and opp.id not in p.a_enviar:
            cambio = _cambio_local(opp)
            if opp.external_id in p.importadas or (p.ultimo and (cambio is None or cambio <= p.ultimo)):
                continue
        _enviar_una(p, opp, crear)
    p.db.commit()


def sincronizar_oportunidades(db: Session, *, instance_id: str, direction: str,
                              org_id: Optional[str], http=None) -> dict:
    """Entrada, salida o las dos, con resolución de conflictos (ver la cabecera de esta sección)."""
    from app.services.audit import audit_log
    from app.services.marketplace_service import sentido_para

    direction = sentido_para("salesforce", direction)
    preparar_sincronizacion(db, instance_id, org_id)
    inst, config = _instancia_y_config(db, instance_id, org_id)
    regla = config.get("conflictos") if config.get("conflictos") in REGLAS_DE_CONFLICTO else "salesforce"
    p = _Pasada(db, org_id or inst.organization_id, _Sesion(db, inst, config, http), regla,
                _instante(inst.last_sync_at), direction)
    if direction in ("inbound", "bidirectional"):
        _traer(p)
    if direction in ("outbound", "bidirectional"):
        _llevar(p, (config.get("crear_en_salesforce") or "si") == "si")

    update_instance_sync_status(db, inst, p.entrada + p.salida, p.errores)
    audit_log(db, None, "SYNC", "integration_instance", inst.id, inst.name,
              new_values={"conector": "salesforce", "direction": direction, "entrada": p.entrada,
                          "salida": p.salida, "creadas_en_salesforce": p.creadas, "regla_de_conflicto": regla,
                          "conflictos": p.conflictos, "errores": len(p.errores)},
              organization_id=inst.organization_id)
    db.commit()
    return {"ok": not p.errores, "direction": direction, "synced_inbound": p.entrada, "synced_outbound": p.salida,
            "created_outbound": p.creadas, "conflicts": p.conflictos, "conflict_rule": regla, "errors": p.errores,
            "llamadas": p.sesion.http.llamadas, "synced_at": str(utcnow())}
