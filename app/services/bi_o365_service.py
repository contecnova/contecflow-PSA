"""
bi_o365_service.py — Office 365 productivity data → BI analytics.

Pulls O365 usage reports from Microsoft Graph and stores them as BI datasets:
  - Teams activity (messages, meetings, calls)
  - SharePoint usage (active sites, files, storage)
  - OneDrive usage
  - Email activity (send/receive counts)
  - User adoption metrics

All data stored as AppSetting JSON blobs (no new DB tables).

PENDIENTE 25 (06-12-2026, RGPD): el uso por persona (`bi.o365.data.*`: nombre, correo, actividad) entra en la copia
del art. 15 y en la supresión del art. 17 (`app/services/bi_datos_personales.py`), tiene retención por antigüedad
(tipo `bi_instantaneas_de_datos`) y se borra al desactivar el conector. Cada sincronización sustituye la anterior (solo
se guarda la última foto). Para no traer nombres, Microsoft 365 permite ocultarlos en el propio informe (centro de
administración › Configuración › Informes: «mostrar nombres ocultos»).

Revisión 2026-11. Medido antes: un informe que Graph rechazaba devolvía `[]` y
la sincronización quedaba como correcta con 0 filas; `enabled` y el secreto no
se guardaban (había que teclear el secreto en cada sincronización); y la
adopción contaba seis productos escritos a mano. Ahora el error de cada informe
queda en el resultado y en el registro, el secreto se guarda cifrado y los
productos salen de las columnas «Is Licensed For …» que trae el informe.

D-16 resto completo (01-12-2026, migración 258): el secreto de cliente ya no va dentro
del JSON `bi.o365.config`; es una credencial del almacén común (`integration_credentials`,
proveedor `ajuste.bi_o365`, `conexion_id` = id de la fila del ajuste, clave
`client_secret`), con su rotación de clave y la auditoría de cada cambio.
"""
from __future__ import annotations

import json
import logging
import uuid
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.models.settings import AppSetting
from app.core.config import settings
from app.core.codigos_de_error import ErrorConCodigo
from app.services.textos_de_salida import texto
from app.core.resumen_de_error import descripcion_segura, resumen_de_error
import csv
import httpx
import io
from app.services.bi_datos_personales import borrar_copias
from app.services.integration_credentials_service import (
    AJUSTE_BI_O365,
    fila_de_ajuste,
    guardar_secreto_de_conexion,
    secreto_de_conexion,
    tiene_secreto_de_conexion,
)
from app.services.settings_service import outbound_http_timeout

logger = logging.getLogger(__name__)

_CONFIG_KEY = "bi.o365.config"
_DATA_KEY_TPL = "bi.o365.data.{report}"
_SYNC_LOG_KEY = "bi.o365.sync_log"

_SUPPORTED_REPORTS = [
    "teams_activity",
    "sharepoint_activity",
    "onedrive_activity",
    "email_activity",
    "user_adoption",
]

_DEFAULT_CONFIG: Dict[str, Any] = {
    "tenant_id": "",
    "client_id": "",
    "enabled": True,
    "sync_period": "D7",  # D7 | D30 | D90 | D180
    "enabled_reports": _SUPPORTED_REPORTS,
    "last_sync_at": None,
}


def _now_iso() -> str:
    # import tardío: los tests sustituyen `utcnow_aware`
    from app.core.timeutil import utcnow_aware  # PENDIENTE 146: un único reloj
    return utcnow_aware().isoformat()


def _get_json(db: Session, key: str, org_id: Optional[str], *, default=None):
    q = db.query(AppSetting).filter(AppSetting.key == key)
    if org_id:
        q = q.filter(AppSetting.organization_id == org_id)
    else:
        q = q.filter(AppSetting.organization_id.is_(None))
    row = q.first()
    if not row or not row.value:
        return default
    try:
        return json.loads(row.value)
    except Exception:
        logger.warning("Failed to decode O365 AppSetting JSON key=%s org=%s", key, org_id, exc_info=True)
        return default


def _set_json(db: Session, key: str, org_id: Optional[str], value: Any, desc: str = "") -> None:
    payload = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    q = db.query(AppSetting).filter(AppSetting.key == key)
    if org_id:
        q = q.filter(AppSetting.organization_id == org_id)
    else:
        q = q.filter(AppSetting.organization_id.is_(None))
    row = q.first()
    if not row:
        row = AppSetting(key=key, organization_id=org_id, description=desc, value=payload)
        db.add(row)
    else:
        row.value = payload
    db.commit()


# ── Microsoft Graph helpers ───────────────────────────────────────────────────

def _plazo() -> float:
    return outbound_http_timeout()


def _get_graph_token(tenant_id: str, client_id: str, client_secret: str) -> str:
    """Obtain an OAuth2 token from Microsoft Identity (client credentials flow)."""
    # 23-11-2026 (03 A-MP3): el mismo camino que el resto de Graph (tenant
    # validado antes de ir a la ruta del token y token cacheado por credencial).
    try:
        from app.services.m365_service import token_de_graph_sync
        return token_de_graph_sync({"tenant_id": tenant_id, "client_id": client_id,
                                    "client_secret": client_secret})
    except Exception as exc:
        logger.warning("_get_graph_token failed: %s", exc)
        raise


def _fetch_graph_report(token: str, report_name: str, period: str) -> List[Dict[str, Any]]:
    """Fetch a usage report from Microsoft Graph Reports API."""
    _GRAPH_REPORT_MAP = {
        "teams_activity": f"getTeamsUserActivityUserDetail(period='{period}')",
        "sharepoint_activity": f"getSharePointActivityUserDetail(period='{period}')",
        "onedrive_activity": f"getOneDriveActivityUserDetail(period='{period}')",
        "email_activity": f"getEmailActivityUserDetail(period='{period}')",
        "user_adoption": f"getOffice365ActiveUserDetail(period='{period}')",
    }
    path = _GRAPH_REPORT_MAP.get(report_name)
    if not path:
        raise ErrorConCodigo("informe_desconocido", informe=report_name)
    url = f"{settings.MICROSOFT_GRAPH_BASE}/v1.0/reports/{path}"
    headers = {"Authorization": f"Bearer {token}"}
    with httpx.Client(timeout=_plazo()) as client:
        resp = client.get(url, headers=headers, follow_redirects=True)
        resp.raise_for_status()
        # Graph reports return CSV
        reader = csv.DictReader(io.StringIO(resp.text))
        return [dict(row) for row in reader]


# ── Public API ────────────────────────────────────────────────────────────────

def _fila_de_config(db: Session, org_id: Optional[str], *, crear: bool = False):
    return fila_de_ajuste(db, _CONFIG_KEY, org_id, crear=crear, descripcion=texto("ajuste.bi_o365.descripcion"))


def _secreto(db: Session, org_id: Optional[str]) -> Optional[str]:
    """El secreto de cliente, descifrado, del almacén común (D-16)."""
    fila = _fila_de_config(db, org_id)
    return secreto_de_conexion(db, AJUSTE_BI_O365, fila.id, "client_secret") if fila is not None else None


def _tiene_secreto(db: Session, org_id: Optional[str]) -> bool:
    fila = _fila_de_config(db, org_id)
    return bool(fila is not None and tiene_secreto_de_conexion(db, AJUSTE_BI_O365, fila.id, "client_secret"))


def get_config(db: Session, org_id: Optional[str]) -> Dict[str, Any]:
    cfg = _get_json(db, _CONFIG_KEY, org_id, default={}) or {}
    # Never expose secret
    merged = {**_DEFAULT_CONFIG, **cfg}
    merged.pop("client_secret_ref", None)
    merged.pop("client_secret", None)
    merged["secret_puesto"] = _tiene_secreto(db, org_id)
    merged["reports"] = list(_SUPPORTED_REPORTS)
    return merged


def save_config(db: Session, org_id: Optional[str], updates: Dict[str, Any], *,
                actor_id: Optional[str] = None) -> Dict[str, Any]:
    cfg = dict(_get_json(db, _CONFIG_KEY, org_id, default=_DEFAULT_CONFIG) or _DEFAULT_CONFIG)
    cfg.pop("client_secret", None)    # D-16: nunca dentro del JSON
    updates = dict(updates)
    secreto = (updates.pop("client_secret", None) or "").strip()
    desconocidos = set(updates.get("enabled_reports") or []) - set(_SUPPORTED_REPORTS)
    if desconocidos:
        raise ErrorConCodigo("informe_desconocido", detail=f"Informes desconocidos: {', '.join(sorted(desconocidos))}", informe=', '.join(sorted(desconocidos)))
    if secreto:                       # vacío = dejar el que hay
        fila = _fila_de_config(db, org_id, crear=True)
        guardar_secreto_de_conexion(db, proveedor=AJUSTE_BI_O365, conexion_id=fila.id, clave="client_secret",
                                    valor=secreto, organization_id=org_id, actor_id=actor_id)
    cfg.update(updates)
    if updates.get("enabled") is False:
        # PENDIENTE 25 (RGPD, minimización): desactivado, el uso por persona ya no tiene finalidad: fuera sus
        # copias (respeta el bloqueo legal del tipo `bi_instantaneas_de_datos`).
        borradas = borrar_copias(db, org_id, "bi.o365.data.")
        if borradas:
            logger.info("O365 BI desactivado: %s copias de uso por persona borradas (org=%s)", borradas, org_id)
    _set_json(db, _CONFIG_KEY, org_id, cfg, "O365 BI connector configuration")
    return get_config(db, org_id)


def run_sync(
    db: Session,
    org_id: Optional[str],
    reports: Optional[List[str]] = None,
    *,
    client_secret: Optional[str] = None,
) -> Dict[str, Any]:
    """Pull O365 usage data and store to BI blobs. Returns sync summary."""
    cfg = _get_json(db, _CONFIG_KEY, org_id, default=_DEFAULT_CONFIG) or _DEFAULT_CONFIG
    if not cfg.get("enabled", True):
        return {"ok": False, "error": texto("bi.o365.desactivado"), "code": "connector_disabled", "synced": []}

    tenant_id = cfg.get("tenant_id", "")
    client_id = cfg.get("client_id", "")
    period = cfg.get("sync_period", "D7")

    if not tenant_id or not client_id:
        return {"ok": False, "error": texto("bi.o365.sin_tenant"), "synced": []}

    target_reports = reports or cfg.get("enabled_reports", _SUPPORTED_REPORTS)
    results = []

    try:
        secret = client_secret or _secreto(db, org_id) or ""
        if not secret:
            return {"ok": False, "error": texto("bi.o365.sin_secreto"), "synced": []}
        token = _get_graph_token(tenant_id, client_id, secret)
    except Exception as exc:
        logger.exception("O365 Graph auth failed for tenant=%s client=%s", tenant_id, client_id)
        return {"ok": False, "error": texto("bi.o365.fallo_autenticacion", detalle=descripcion_segura(exc)), "synced": []}

    for report_name in target_reports:
        try:
            rows = _fetch_graph_report(token, report_name, period)
            key = _DATA_KEY_TPL.format(report=report_name)
            _set_json(db, key, org_id, {"rows": rows, "fetched_at": _now_iso(), "count": len(rows)}, f"O365 {report_name} data")
            results.append({"report": report_name, "ok": True, "records": len(rows)})
        except Exception as exc:
            logger.exception("O365 report sync failed for report=%s org=%s", report_name, org_id)
            results.append({"report": report_name, "ok": False, **resumen_de_error(exc, codigo="servicio_externo_fallido", servicio="Microsoft 365")})

    # Update last_sync_at
    cfg["last_sync_at"] = _now_iso()
    _set_json(db, _CONFIG_KEY, org_id, cfg, "O365 BI connector configuration")

    # Append to sync log
    log = _get_json(db, _SYNC_LOG_KEY, org_id, default=[]) or []
    ok = all(r["ok"] for r in results)
    log.append({"run_id": str(uuid.uuid4()), "ts": _now_iso(), "ok": ok, "results": results})
    # import tardío: los tests sustituyen `get_runtime_int`
    from app.services.settings_service import get_runtime_int
    log = log[-int(get_runtime_int(db, "BI_ETL_LOG_MAX_ENTRIES", org_id)):]
    _set_json(db, _SYNC_LOG_KEY, org_id, log, "O365 sync log")

    fallos = [f"{r['report']}: {r['error']}" for r in results if not r["ok"]]
    return {"ok": ok, "synced": results, "period": period, **({"error": "; ".join(fallos)} if fallos else {})}


def get_report_data(db: Session, org_id: Optional[str], report_name: str) -> Dict[str, Any]:
    if report_name not in _SUPPORTED_REPORTS:
        raise ErrorConCodigo("informe_desconocido", detail=f"Unknown report: {report_name!r}", informe=report_name)
    key = _DATA_KEY_TPL.format(report=report_name)
    data = _get_json(db, key, org_id, default={}) or {}
    return {
        "report": report_name,
        "rows": data.get("rows", []),
        "count": data.get("count", 0),
        "fetched_at": data.get("fetched_at"),
    }


def get_sync_log(db: Session, org_id: Optional[str], limit: int = 20) -> List[Dict[str, Any]]:
    log = _get_json(db, _SYNC_LOG_KEY, org_id, default=[]) or []
    return log[-limit:]


def get_adoption_summary(db: Session, org_id: Optional[str]) -> Dict[str, Any]:
    """Return aggregated adoption metrics from user_adoption report data."""
    data = get_report_data(db, org_id, "user_adoption")
    rows = data.get("rows", [])
    # Segunda auditoria 2026-11: sin datos se devolvia `products` y con datos
    # `by_product` (lo que lee la pantalla). Una sola forma en los dos casos;
    # `note` solo cuando aun no hay datos sincronizados.
    if not rows:
        return {
            "total_users": 0, "active_users": 0, "adoption_rate": 0,
            "by_product": {}, "fetched_at": data.get("fetched_at"),
            "note": "No data synced yet",
        }
    active_users = sum(1 for r in rows if r.get("Has Any Product", "") == "True")
    prefijo = "Is Licensed For "
    columnas = [k for k in rows[0] if k.startswith(prefijo)]
    product_counts = {k[len(prefijo):]: sum(1 for r in rows if r.get(k, "") == "True") for k in columnas}
    return {
        "total_users": len(rows),
        "active_users": active_users,
        "adoption_rate": round(active_users / len(rows) * 100, 1) if rows else 0,
        "by_product": product_counts,
        "fetched_at": data.get("fetched_at"),
    }
