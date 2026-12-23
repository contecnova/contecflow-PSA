"""Identificadores externos que una empresa puede reclamar (29-11-2026, docs/seguridad/multitenant.md §6.1).

Un identificador reclamable es un valor externo que ENRUTA datos hacia una
empresa: el correo que llega a una dirección de soporte se convierte en ticket
de la empresa que la declara; un comando de Slack se ejecuta en la empresa que
declara el workspace; una llamada a un número de Twilio es de quien declara el
número. Hasta hoy el enrutado rechazaba un identificador declarado por dos
empresas («ambiguo = ninguna»), pero cualquiera podía declararlo: una empresa
dejaba sin canal a otra escribiendo su identificador.

Ahora, en tres capas:

1. **Unicidad al guardar** (`comprobar_ajuste`, `comprobar_credencial`,
   `comprobar_dominio`): un valor que ya declara otra empresa se rechaza con
   409 `identificador_ya_reclamado` (sin decir cuál), salvo que quien guarda
   haya PROBADO la propiedad y la otra no («verificado gana»: así no basta con
   llegar antes para quedárselo).
2. **Propiedad** donde el proveedor lo permite (`iniciar_verificacion`):

   - `correo` (dirección de soporte): código de un solo uso enviado a la
     dirección, con `Auto-Submitted` para que el lector de buzones nunca lo
     convierta en ticket (si no, la empresa que la ocupa leería el código);
   - `bot` (workspace de Slack, tenant de Teams): código que se escribe al bot
     (`verificar <código>`); la petición la firma Slack o Microsoft y lleva el
     workspace o tenant de verdad;
   - `proveedor` (números de Twilio y de WhatsApp): consulta con la credencial
     PROPIA de la empresa (Twilio: el número está en su cuenta; WhatsApp: su
     token lee ese `phone_number_id`);
   - `dns` (dominio propio del portal): registro TXT `_contecflow-verificacion.<dominio>`.

3. **Enrutado con duplicados** (`organizacion_unica`): un valor declarado por
   una sola empresa es suyo; por varias, el de la ÚNICA que lo ha verificado;
   si no, de ninguna (lo de siempre). La pantalla avisa (`estado`).

Los espacios agrupan claves que comparten valores: un número de Twilio puede
estar en el ajuste `TWILIO_PHONE_NUMBERS` o en la credencial `twilio.from_number`
y es el mismo número.

Auditoría: cada verificación iniciada, confirmada o fallida queda en el
registro (`IDENTIFICADOR_VERIFICACION_*`); los rechazos al guardar, en el log.
"""
from __future__ import annotations

import hashlib
import hmac
import logging
import secrets
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Callable, Iterable, Optional

from app.core.codigos_de_error import error
from app.core.topes_de_texto import es_correo
from app.core.constantes import NOMBRE_DEL_PRODUCTO
from app.core.encryption import decrypt_value
from app.db.session import con_empresa, sin_filtro_de_tenant
from app.models.cierres_multitenant import CodigoDeVerificacion, IdentificadorVerificado
from app.models.settings import AppSetting, IntegrationCredential
from app.models.user import User
from app.models.white_label import OrgBranding
from app.services.textos_de_salida import texto as _texto

logger = logging.getLogger(__name__)

#: Minutos que vale un código de verificación.
MINUTOS_DE_VALIDEZ = 30
#: Intentos de confirmación por código antes de invalidarlo.
INTENTOS_MAXIMOS = 5
#: Alfabeto de los códigos: sin 0/O ni 1/I/L (se dictan y se teclean).
_ALFABETO = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
#: Registro TXT del dominio propio.
PREFIJO_DNS = "_contecflow-verificacion"


# ── Normalización ────────────────────────────────────────────────────────────

def _correo(v: str) -> str:
    return (v or "").strip().lower()


def _tenant(v: str) -> str:
    return (v or "").strip().lower()


def _workspace(v: str) -> str:
    return (v or "").strip().upper()


def _numero(v: str) -> str:
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.service_desk.sms_service import _normalizar_numero
    return _normalizar_numero(v)


def _id_numerico(v: str) -> str:
    return "".join(c for c in str(v or "") if c.isdigit())


def _dominio(v: str) -> str:
    return (v or "").strip().lower().rstrip(".")


@dataclass(frozen=True)
class Fuente:
    """Dónde se declara un valor: un ajuste por empresa, una credencial o el dominio del portal."""
    tipo: str                      # ajuste | credencial | dominio
    clave: str                     # clave del ajuste o campo de la credencial
    proveedor: Optional[str] = None
    lista: bool = False            # valores separados por comas


@dataclass(frozen=True)
class Espacio:
    nombre: str
    metodo: str                    # correo | bot | proveedor | dns
    normalizar: Callable[[str], str]
    fuentes: tuple


ESPACIOS: dict[str, Espacio] = {e.nombre: e for e in (
    Espacio("correo_soporte", "correo", _correo, (Fuente("ajuste", "SD_INBOUND_ADDRESS"),)),
    Espacio("slack_workspace", "bot", _workspace, (Fuente("ajuste", "SLACK_TEAM_ID"),)),
    Espacio("teams_tenant", "bot", _tenant, (Fuente("ajuste", "TEAMS_TENANT_ID"),)),
    Espacio("twilio_numero", "proveedor", _numero, (Fuente("ajuste", "TWILIO_PHONE_NUMBERS", lista=True),
                                                     Fuente("credencial", "from_number", "twilio"))),
    Espacio("whatsapp_numero", "proveedor", _id_numerico, (Fuente("credencial", "phone_number_id", "whatsapp"),)),
    Espacio("dominio_portal", "dns", _dominio, (Fuente("dominio", "custom_domain"),)),
)}

#: Clave de ajuste -> espacio.
_POR_AJUSTE = {f.clave: e for e in ESPACIOS.values() for f in e.fuentes if f.tipo == "ajuste"}
#: (proveedor, campo) -> espacio.
_POR_CREDENCIAL = {(f.proveedor, f.clave): e for e in ESPACIOS.values() for f in e.fuentes if f.tipo == "credencial"}


def espacio_de_ajuste(clave: str) -> Optional[Espacio]:
    return _POR_AJUSTE.get(clave)


def valores(espacio: Espacio, crudo: Optional[str], lista: bool = False) -> set[str]:
    """Los valores normalizados de lo que se guarda (una lista CSV da varios)."""
    trozos = (crudo or "").split(",") if lista else [crudo or ""]
    return {v for v in (espacio.normalizar(t) for t in trozos) if v}


# ── Lecturas entre empresas ──────────────────────────────────────────────────

@contextmanager
def _entre_empresas(db):
    """Lee las declaraciones de TODAS las empresas: es lo que hay que comparar."""
    with sin_filtro_de_tenant(db):
        yield


def declaraciones(db, espacio: Espacio) -> dict[str, set[str]]:
    """valor normalizado -> empresas que lo declaran (las filas globales no enrutan)."""
    salida: dict[str, set[str]] = {}
    with _entre_empresas(db):
        for f in espacio.fuentes:
            if f.tipo == "ajuste":
                filas = db.query(AppSetting.organization_id, AppSetting.value).filter(
                    AppSetting.key == f.clave, AppSetting.organization_id.isnot(None)).all()
            elif f.tipo == "credencial":
                filas = db.query(IntegrationCredential.organization_id, IntegrationCredential.value).filter(
                    IntegrationCredential.provider == f.proveedor, IntegrationCredential.key == f.clave,
                    IntegrationCredential.organization_id.isnot(None)).all()
            else:
                filas = db.query(OrgBranding.organization_id, OrgBranding.custom_domain).filter(
                    OrgBranding.custom_domain.isnot(None), OrgBranding.organization_id.isnot(None)).all()
            for org, crudo in filas:
                for v in valores(espacio, crudo, f.lista):
                    salida.setdefault(v, set()).add(org)
    return salida


def verificadas(db, espacio: Espacio, valor: str) -> set[str]:
    """Empresas que han probado la propiedad de `valor`."""
    with _entre_empresas(db):
        return {o for (o,) in db.query(IdentificadorVerificado.organization_id).filter(
            IdentificadorVerificado.clave == espacio.nombre, IdentificadorVerificado.valor == valor).all()}


def organizacion_unica(db, espacio_o_nombre, valor: str, candidatas: Iterable[str]) -> Optional[str]:
    """La empresa a la que se entrega `valor` entre las que lo declaran, o None.

    Una sola: esa. Varias: la ÚNICA que lo ha verificado; si ninguna o más de
    una lo han verificado, ninguna (el enrutado no adivina).
    """
    candidatas = {c for c in candidatas if c}
    if len(candidatas) <= 1:
        return next(iter(candidatas), None)
    espacio = ESPACIOS[espacio_o_nombre] if isinstance(espacio_o_nombre, str) else espacio_o_nombre
    con_prueba = verificadas(db, espacio, espacio.normalizar(valor)) & candidatas
    if len(con_prueba) == 1:
        return con_prueba.pop()
    logger.error("%s: valor declarado por %d empresas y verificado por %d: no se entrega a ninguna",
                 espacio.nombre, len(candidatas), len(con_prueba))
    return None


# ── Unicidad al guardar ──────────────────────────────────────────────────────

def _comprobar(db, espacio: Espacio, nuevos: set[str], org_id: Optional[str]) -> None:
    if not org_id or not nuevos:
        return  # una fila global no enruta (el enrutado mira solo filas de empresa)
    todas = declaraciones(db, espacio)
    for v in sorted(nuevos):
        otras = todas.get(v, set()) - {org_id}
        if not otras:
            continue
        prueba = verificadas(db, espacio, v)
        if org_id in prueba and not (prueba & otras):
            logger.warning("%s: %s guarda un valor que también declara otra empresa, con propiedad verificada",
                           espacio.nombre, org_id)
            continue
        logger.warning("%s: %s intenta declarar un valor de otra empresa; rechazado", espacio.nombre, org_id)
        raise error(409, "identificador_ya_reclamado", espacio=espacio.nombre, valor=v[:120])


def comprobar_ajuste(db, clave: str, valor, org_id: Optional[str]) -> None:
    """Antes de guardar un ajuste por empresa: 409 si el identificador ya es de otra."""
    espacio = _POR_AJUSTE.get(clave)
    if espacio is None:
        return
    lista = any(f.lista for f in espacio.fuentes if f.tipo == "ajuste" and f.clave == clave)
    _comprobar(db, espacio, valores(espacio, None if valor is None else str(valor), lista), org_id)


def comprobar_credencial(db, proveedor: str, campo: str, valor, org_id: Optional[str]) -> None:
    espacio = _POR_CREDENCIAL.get((proveedor, campo))
    if espacio is None:
        return
    _comprobar(db, espacio, valores(espacio, None if valor is None else str(valor)), org_id)


def comprobar_dominio(db, dominio: Optional[str], org_id: Optional[str]) -> None:
    _comprobar(db, ESPACIOS["dominio_portal"], valores(ESPACIOS["dominio_portal"], dominio), org_id)


# ── Lo que ve la pantalla ────────────────────────────────────────────────────

def estado(db, org_id: str) -> list[dict]:
    """Cada identificador que declara la empresa: si está verificado, si otra lo
    declara también y a quién se entrega hoy (`esta`, `otra` o `ninguna`).

    No dice qué otra empresa: solo que existe el conflicto.
    """
    salida = []
    for espacio in ESPACIOS.values():
        todas = declaraciones(db, espacio)
        for v, orgs in sorted(todas.items()):
            if org_id not in orgs:
                continue
            prueba = verificadas(db, espacio, v)
            destino = organizacion_unica(db, espacio, v, orgs) if len(orgs) > 1 else org_id
            salida.append({
                "espacio": espacio.nombre, "valor": v, "metodo": espacio.metodo,
                "verificado": org_id in prueba,
                "en_conflicto": len(orgs) > 1,
                "entrega": "esta" if destino == org_id else ("ninguna" if destino is None else "otra"),
            })
    return salida


def conflictos(db, org_id: str) -> list[dict]:
    return [e for e in estado(db, org_id) if e["en_conflicto"]]


# ── Verificación de propiedad ────────────────────────────────────────────────

def _huella(codigo: str) -> str:
    return hashlib.sha256(codigo.strip().upper().encode()).hexdigest()


def nuevo_codigo(longitud: int = 8) -> str:
    return "".join(secrets.choice(_ALFABETO) for _ in range(longitud))


def _ahora() -> datetime:
    # import tardío: los tests sustituyen `utcnow_aware`
    from app.core.timeutil import utcnow_aware  # PENDIENTE 146: un único reloj
    return utcnow_aware()


def _aware(d: Optional[datetime]) -> Optional[datetime]:
    if d is not None and d.tzinfo is None:
        return d.replace(tzinfo=timezone.utc)
    return d


def crear_codigo(db, usuario, proposito: str, *, clave: Optional[str] = None, valor: Optional[str] = None) -> str:
    """Un código de un solo uso; solo su huella va a la base. Anula los anteriores sin usar."""
    db.query(CodigoDeVerificacion).filter(
        CodigoDeVerificacion.organization_id == usuario.organization_id,
        CodigoDeVerificacion.user_id == usuario.id,
        CodigoDeVerificacion.proposito == proposito,
        CodigoDeVerificacion.clave == clave,
        CodigoDeVerificacion.consumed_at.is_(None),
    ).update({CodigoDeVerificacion.consumed_at: _ahora()}, synchronize_session=False)
    codigo = nuevo_codigo()
    db.add(CodigoDeVerificacion(
        organization_id=usuario.organization_id, user_id=usuario.id, proposito=proposito, clave=clave,
        valor=valor, huella=_huella(codigo), expires_at=_ahora() + timedelta(minutes=MINUTOS_DE_VALIDEZ)))
    db.flush()
    return codigo


def codigo_vigente(db, huella: str, proposito: str, clave: Optional[str] = None):
    """El código vigente con esa huella, en CUALQUIER empresa (quien lo teclea en el
    bot aún no tiene empresa: el código es lo que la dice)."""
    with _entre_empresas(db):
        q = db.query(CodigoDeVerificacion).filter(
            CodigoDeVerificacion.huella == huella, CodigoDeVerificacion.proposito == proposito,
            CodigoDeVerificacion.consumed_at.is_(None))
        if clave is not None:
            q = q.filter(CodigoDeVerificacion.clave == clave)
        fila = q.first()
    if fila is None or _aware(fila.expires_at) < _ahora():
        return None
    return fila


def _marcar_verificado(db, org_id: str, espacio: Espacio, valor: str, metodo: str, usuario_id: Optional[str]) -> None:
    with con_empresa(db, org_id):
        ya = db.query(IdentificadorVerificado.id).filter(
            IdentificadorVerificado.organization_id == org_id, IdentificadorVerificado.clave == espacio.nombre,
            IdentificadorVerificado.valor == valor).first()
        if ya is None:
            db.add(IdentificadorVerificado(organization_id=org_id, clave=espacio.nombre, valor=valor,
                                           metodo=metodo, verificado_por=usuario_id))
        db.flush()


def _auditar(db, usuario, accion: str, espacio: Espacio, valor: str, **extra) -> None:
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    audit_log(db, usuario, accion, "identificador_reclamable", espacio.nombre, espacio.nombre,
              new_values={"valor": valor, "metodo": espacio.metodo, **extra})


def iniciar_verificacion(db, usuario, nombre: str, valor: str) -> dict:
    """Arranca la prueba de propiedad de `valor` en el espacio `nombre` para la empresa del usuario."""
    espacio = ESPACIOS.get(nombre)
    if espacio is None:
        raise error(404, "identificador_desconocido", espacio=str(nombre)[:40])
    v = espacio.normalizar(valor or "")
    if not v:
        raise error(422, "identificador_vacio", espacio=nombre)
    org = usuario.organization_id
    _auditar(db, usuario, "IDENTIFICADOR_VERIFICACION_INICIADA", espacio, v)
    if espacio.metodo == "correo":
        if not es_correo(v):
            raise error(422, "identificador_correo_no_valido")
        codigo = crear_codigo(db, usuario, "verificar_identificador", clave=nombre, valor=v)
        enviado = _enviar_codigo_por_correo(v, codigo)
        db.commit()
        if not enviado:
            raise error(502, "identificador_correo_no_enviado")
        return {"metodo": "correo", "enviado_a": v, "caduca_en_minutos": MINUTOS_DE_VALIDEZ}
    if espacio.metodo == "bot":
        codigo = crear_codigo(db, usuario, "verificar_identificador", clave=nombre, valor=v)
        db.commit()
        return {"metodo": "bot", "codigo": codigo, "orden": f"verificar {codigo}",
                "caduca_en_minutos": MINUTOS_DE_VALIDEZ}
    if espacio.metodo == "dns":
        return {"metodo": "dns", "registro": f"{PREFIJO_DNS}.{v}", "tipo": "TXT",
                "valor": testigo_dns(org, v)}
    # proveedor: se comprueba ahora mismo con la credencial propia.
    ok = _comprobar_con_el_proveedor(db, espacio, v, org)
    if not ok:
        _auditar(db, usuario, "IDENTIFICADOR_VERIFICACION_FALLIDA", espacio, v)
        db.commit()
        raise error(422, "identificador_no_es_de_la_cuenta", espacio=nombre)
    _marcar_verificado(db, org, espacio, v, "proveedor", usuario.id)
    _auditar(db, usuario, "IDENTIFICADOR_VERIFICADO", espacio, v)
    db.commit()
    return {"metodo": "proveedor", "verificado": True}


def confirmar_codigo(db, usuario, nombre: str, codigo: str) -> dict:
    """Confirma el código recibido por correo (solo la empresa y la persona que lo pidieron)."""
    espacio = ESPACIOS.get(nombre)
    if espacio is None or espacio.metodo != "correo":
        raise error(404, "identificador_desconocido", espacio=str(nombre)[:40])
    fila = db.query(CodigoDeVerificacion).filter(
        CodigoDeVerificacion.organization_id == usuario.organization_id,
        CodigoDeVerificacion.user_id == usuario.id,
        CodigoDeVerificacion.proposito == "verificar_identificador",
        CodigoDeVerificacion.clave == nombre,
        CodigoDeVerificacion.consumed_at.is_(None),
    ).order_by(CodigoDeVerificacion.created_at.desc()).first()
    if fila is None or _aware(fila.expires_at) < _ahora():
        raise error(410, "codigo_de_verificacion_caducado")
    fila.intentos = (fila.intentos or 0) + 1
    if not hmac.compare_digest(fila.huella, _huella(codigo or "")):
        if fila.intentos >= INTENTOS_MAXIMOS:
            fila.consumed_at = _ahora()
        _auditar(db, usuario, "IDENTIFICADOR_VERIFICACION_FALLIDA", espacio, fila.valor or "", intentos=fila.intentos)
        db.commit()
        raise error(422, "codigo_de_verificacion_incorrecto")
    fila.consumed_at = _ahora()
    _marcar_verificado(db, usuario.organization_id, espacio, fila.valor, "correo", usuario.id)
    _auditar(db, usuario, "IDENTIFICADOR_VERIFICADO", espacio, fila.valor)
    db.commit()
    return {"verificado": True, "valor": fila.valor}


def confirmar_desde_el_bot(db, nombre: str, valor_firmado: Optional[str], codigo: str) -> Optional[str]:
    """`verificar <código>` escrito al bot de Slack o Teams.

    `valor_firmado` es el workspace o tenant que trae la petición FIRMADA por el
    proveedor. El código dice la empresa y la persona; el valor tiene que ser el
    mismo que pidió verificar. Devuelve la empresa verificada o None.
    """
    espacio = ESPACIOS[nombre]
    v = espacio.normalizar(valor_firmado or "")
    fila = codigo_vigente(db, _huella(codigo or ""), "verificar_identificador", nombre)
    if fila is None or not v or fila.valor != v:
        logger.warning("%s: verificación desde el bot rechazada (código o valor no casan)", nombre)
        return None
    org = fila.organization_id
    with con_empresa(db, org):
        fila.consumed_at = _ahora()
        _marcar_verificado(db, org, espacio, v, "bot", fila.user_id)
        usuario = db.get(User, fila.user_id)
        _auditar(db, usuario, "IDENTIFICADOR_VERIFICADO", espacio, v, desde="bot")
        db.commit()
    return org


def testigo_dns(org_id: str, dominio: str) -> str:
    """El valor del TXT que prueba el dominio: HMAC de la clave del servidor (no se guarda)."""
    from app.core.config import settings
    firma = hmac.new(str(settings.SECRET_KEY).encode(), f"dominio:{org_id}:{dominio}".encode(), hashlib.sha256)
    return f"contecflow-verificacion={firma.hexdigest()[:40]}"


def comprobar_dns(db, usuario, dominio: str) -> dict:
    espacio = ESPACIOS["dominio_portal"]
    v = espacio.normalizar(dominio or "")
    if not v:
        raise error(422, "identificador_vacio", espacio=espacio.nombre)
    esperado = testigo_dns(usuario.organization_id, v)
    try:
        import dns.resolver
        respuestas = dns.resolver.resolve(f"{PREFIJO_DNS}.{v}", "TXT", lifetime=5.0)
        textos = {b"".join(r.strings).decode(errors="ignore").strip() for r in respuestas}
    except Exception:
        logger.info("dominio_portal: TXT no resuelto para %s", v, exc_info=True)
        textos = set()
    if esperado not in textos:
        _auditar(db, usuario, "IDENTIFICADOR_VERIFICACION_FALLIDA", espacio, v)
        db.commit()
        raise error(422, "identificador_dns_no_encontrado", registro=f"{PREFIJO_DNS}.{v}")
    _marcar_verificado(db, usuario.organization_id, espacio, v, "dns", usuario.id)
    _auditar(db, usuario, "IDENTIFICADOR_VERIFICADO", espacio, v)
    db.commit()
    return {"verificado": True, "valor": v}


# ── Medios externos ──────────────────────────────────────────────────────────

def _enviar_codigo_por_correo(direccion: str, codigo: str) -> bool:
    """El código a la dirección que se verifica. `Auto-Submitted` y la cabecera
    propia hacen que el lector de buzones lo ignore (`inbound_mail.es_automatico`):
    si llegara como ticket, lo leería quien ocupa la dirección."""
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.notification_service import ErrorDeCorreo
    from app.services.notification_service import ServidorSmtp  # import tardío: ídem
    from app.services.notification_service import construir_mensaje  # import tardío: ídem
    from app.services.notification_service import entregar  # import tardío: ídem
    from app.services.settings_service import outbound_http_timeout  # import tardío: ídem
    servidor = ServidorSmtp.del_entorno(timeout=outbound_http_timeout(default=15.0))
    if not servidor.configurado:
        logger.warning("correo_soporte: SMTP sin configurar; no se envía el código")
        return False
    # 30-11-2026: del catálogo, en el idioma de quien lo pide (antes castellano + inglés fijos).
    texto = _texto("correo.verificar_soporte.cuerpo", producto=NOMBRE_DEL_PRODUCTO, codigo=codigo,
                   minutos=MINUTOS_DE_VALIDEZ)
    msg = construir_mensaje(remitente=servidor.remitente_efectivo(), para=direccion,
                            asunto=_texto("correo.verificar_soporte.asunto"), texto=texto)
    msg["Auto-Submitted"] = "auto-generated"
    msg["X-Contecflow-Verificacion"] = "1"
    try:
        entregar(servidor, msg, [direccion])
    except (ErrorDeCorreo, OSError):
        logger.warning("correo_soporte: no se pudo enviar el código", exc_info=True)
        return False
    return True


def _propio(db, proveedor: str, campo: str, org_id: str) -> Optional[str]:
    """El valor que declara ESA empresa (sin respaldo global ni del entorno)."""
    fila = db.query(IntegrationCredential).filter(
        IntegrationCredential.provider == proveedor, IntegrationCredential.key == campo,
        IntegrationCredential.organization_id == org_id).first()
    if fila is None:
        return None
    return decrypt_value(fila.value_encrypted) if fila.value_encrypted else fila.value


def _comprobar_con_el_proveedor(db, espacio: Espacio, valor: str, org_id: str) -> bool:
    try:
        if espacio.nombre == "whatsapp_numero":
            from app.services.integration_test_service import _test_whatsapp
            cfg = {"phone_number_id": valor, "access_token": _propio(db, "whatsapp", "access_token", org_id),
                   "api_version": _propio(db, "whatsapp", "api_version", org_id)}
            return bool(_test_whatsapp(cfg, db).get("ok"))
        if espacio.nombre == "twilio_numero":
            sid = _propio(db, "twilio", "account_sid", org_id)
            token = _propio(db, "twilio", "auth_token", org_id)
            if not (sid and token):
                return False
            from twilio.rest import Client as _Twilio
            numeros = _Twilio(sid, token).incoming_phone_numbers.list(phone_number=valor, limit=1)
            return any(_numero(getattr(n, "phone_number", "")) == valor for n in numeros)
    except Exception:
        logger.warning("%s: la comprobación con el proveedor falló", espacio.nombre, exc_info=True)
    return False
