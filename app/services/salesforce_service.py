"""Service layer for Salesforce sync operations."""
from datetime import date
from app.core.timeutil import utcnow
from typing import List, Optional

from sqlalchemy.orm import Session
from app.models.marketplace import IntegrationInstance
from app.models.marketplace import IntegrationConnector
from app.models.pipeline import Opportunity
from app.services.settings_service import outbound_http_timeout
from app.core.codigos_de_error import error

#: 09-12-2026 (PENDIENTE 42): lo único que hace la sincronización es traer oportunidades
#: (entrada). La salida (y por tanto «bidireccional») no existe: se rechaza con 422 en vez de
#: aceptarla y no hacer nada. Hacerla es decisión del usuario (docs/auditoria/PENDIENTE.md, 42).
SENTIDOS_IMPLEMENTADOS = ("inbound",)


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
                       org_id: Optional[str] = None) -> None:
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
        existing.expected_revenue = sf_opp.get("Amount") or existing.expected_revenue
        existing.stage = etapa
        if sf_opp.get("Account"):
            existing.client_name = _cliente_de(sf_opp)
        if close_date:
            existing.expected_close_date = close_date
        return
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


def preparar_sincronizacion(db: Session, instance_id: str, org_id: Optional[str]):
    """(instancia, url, token) o ErrorDeDominio 404/400/503, como antes."""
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
        logging.getLogger(__name__).debug("sync_salesforce_opportunities: excepcion ignorada", exc_info=True)
        config = {}
    sf_base = config.get("instance_url", "")
    access_token = config.get("access_token", "")
    if not sf_base or not access_token:
        raise error(503, "esign_credenciales_incompletas", detail="Salesforce credentials incomplete. Configure instance_url and access_token in the integration settings.", servicio="Salesforce")
    return inst, sf_base, access_token


def probar_conexion(db: Session, instance_id: str, org_id: Optional[str]) -> dict:
    """Prueba real contra Salesforce (23-11-2026, «sin probar contra el servicio
    real»), solo lectura:

    - `credencial`: `GET /services/data/{version}/limits` (token válido y versión
      de API admitida por esa instancia).
    - `oportunidades`: `SELECT Id FROM Opportunity LIMIT 1` (el permiso de
      lectura que usa la sincronización de entrada).

    La sincronización de SALIDA no está implementada (`salida: no_implementada`).
    Nunca devuelve el texto de la respuesta remota."""
    from app.core.outbound_url import cliente_httpx, validate_outbound_url

    _, sf_base, access_token = preparar_sincronizacion(db, instance_id, org_id)
    validate_outbound_url(sf_base, field="instance_url", require_https=True)
    base = f"{sf_base.rstrip('/')}/services/data/{_version_de_api()}"
    cabeceras = {"Authorization": f"Bearer {access_token}"}
    resultado = {"ok": False, "verificado": "nada", "credencial": False, "oportunidades": False,
                 "salida": "no_implementada", "api_version": _version_de_api()}
    try:
        with cliente_httpx(timeout=outbound_http_timeout(db, default=15.0)) as client:
            r = client.get(f"{base}/limits", headers=cabeceras)
            if r.status_code != 200:
                return {**resultado, "status": r.status_code}
            resultado.update(credencial=True, verificado="credencial")
            q = client.get(f"{base}/query", params={"q": "SELECT Id FROM Opportunity LIMIT 1"}, headers=cabeceras)
            if q.status_code == 200:
                resultado.update(oportunidades=True, verificado="credencial_y_uso", ok=True)
            else:
                resultado["status"] = q.status_code
    except Exception as exc:  # noqa: BLE001 - se informa la clase, no el texto
        import logging
        logging.getLogger(__name__).info("prueba de Salesforce fallida", exc_info=True)
        resultado["error"] = type(exc).__name__
    return resultado


def sincronizar_oportunidades(db: Session, *, instance_id: str, direction: str,
                              org_id: Optional[str]) -> dict:
    """Trae las oportunidades abiertas de Salesforce al pipeline."""
    import logging

    from app.services.marketplace_service import sentido_para
    direction = sentido_para("salesforce", direction)
    inst, sf_base, access_token = preparar_sincronizacion(db, instance_id, org_id)
    synced_in = 0
    synced_out = 0
    errors: List[str] = []

    if direction == "inbound":
        try:
            # 22-11-2026 (03 A-RZ4): `instance_url` es configuración de empresa y
            # recibe el Bearer: HTTPS y guardia SSRF central (IP conectada).
            from app.core.outbound_url import cliente_httpx, validate_outbound_url
            validate_outbound_url(sf_base, field="instance_url", require_https=True)
            with cliente_httpx(timeout=outbound_http_timeout(db, default=20.0)) as client:
                resp = client.get(
                    f"{sf_base}/services/data/{_version_de_api()}/query",
                    params={
                        "q": "SELECT Id,Name,Amount,StageName,CloseDate,Account.Name FROM Opportunity WHERE IsClosed=false LIMIT 200"
                    },
                    headers={"Authorization": f"Bearer {access_token}"},
                )
                resp.raise_for_status()
                sf_opps = resp.json().get("records", [])
        except Exception as exc:
            logging.getLogger(__name__).warning("sync_salesforce_opportunities: excepcion ignorada", exc_info=True)
            errors.append(f"Salesforce API error: {getattr(exc, 'detail', None) or type(exc).__name__}")
            sf_opps = []

        for sf_opp in sf_opps:
            mapped_stage = STAGE_MAP.get(sf_opp.get("StageName", ""), "lead")
            try:
                close_date = date.fromisoformat(sf_opp["CloseDate"]) if sf_opp.get("CloseDate") else None
            except ValueError:
                close_date = None
            try:
                upsert_opportunity(db, sf_opp, mapped_stage, close_date, org_id or inst.organization_id)
                synced_in += 1
            except Exception as exc:  # noqa: BLE001  una oportunidad mala no para las demás
                logging.getLogger(__name__).warning("salesforce: oportunidad no importada", exc_info=True)
                errors.append(f"Salesforce opportunity: {type(exc).__name__}")

        if sf_opps:
            commit_opportunities(db)

    update_instance_sync_status(db, inst, synced_in + synced_out, errors)

    return {
        "ok": not errors,
        "direction": direction,
        "synced_inbound": synced_in,
        "synced_outbound": synced_out,
        "errors": errors,
        "synced_at": str(utcnow()),
    }
