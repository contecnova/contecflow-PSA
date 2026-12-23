"""Claves de ajuste, JSON en ajustes, reloj y aviso de cambios en un panel.

Parte de `app.services.bi_collaboration_service` (auditoria 2026-11, #24): se partio por responsabilidad
sin cambiar el codigo. El paquete reexporta todos los nombres.
"""
from __future__ import annotations

import json
import logging
from typing import Any, Optional
from sqlalchemy.orm import Session
from sqlalchemy import inspect
from app.models.settings import AppSetting
from app.services.textos_de_salida import TEXTOS


logger = logging.getLogger("app.services.bi_collaboration_service")

COMMENTS_KEY = "bi.phase1.comments"
RULES_KEY = "bi.phase1.governance.rules"
LAST_RUN_KEY = "bi.phase1.governance.last_run"
SHARED_VIEWS_KEY = "bi.phase3.shared_views"
VERSIONS_KEY_PREFIX = "bi.collab.versions."
SHARES_KEY_PREFIX = "bi.collab.shares."
CACHE_POLICY_KEY = "bi.collab.cache.policy"


def _iso_now() -> str:
    # import tardío: los tests sustituyen `utcnow_aware`
    from app.core.timeutil import utcnow_aware  # PENDIENTE 146: un único reloj
    return utcnow_aware().isoformat()


def _to_json_value(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def _from_json_value(value: str, default: Any) -> Any:
    try:
        return json.loads(value)
    except Exception:
        logger.warning("Error parseando JSON en BI collaboration setting", exc_info=True)
        return default


def _is_missing_table_error(exc: Exception, table_name: str) -> bool:
    message = str(exc).lower()
    return f"no such table: {table_name}" in message


def _table_exists(db: Session, table_name: str) -> bool:
    """Return True when the underlying DB has table_name available."""
    try:
        bind = db.get_bind()
        return table_name in inspect(bind).get_table_names()
    except Exception:
        logger.warning("Error inspeccionando existencia de tabla %s", table_name, exc_info=True)
        return False


#: Recurso de los avisos de un panel en la bandeja común (`notifications.resource`): «bi_dashboard.<evento>»;
#: `resource_id` es la clave del panel (D-28, migración 232).
RECURSO_PANEL = "bi_dashboard"


def _emit_dashboard_notification(
    db: Session,
    *,
    organization_id: Optional[str],
    dashboard_key: str,
    event_type: str,
    payload: dict[str, Any],
    recipient_user_id: Optional[str] = None,
) -> None:
    """Aviso de un panel de BI a una persona, en la bandeja COMÚN (campana, preferencias, WebSocket).

    D-28 (DUPLICADOS.md, 30-11-2026): antes era una fila de `dashboard_notifications`, una bandeja
    propia que solo pintaba la pestaña «Avisos» del panel y nunca la campana. Los eventos sin
    destinatario (comentario, versión, comentario resuelto) se escribían pero **nadie los veía**:
    la lista filtraba siempre por destinatario. Ya no se escriben; el panel enseña esos cambios en
    sus pestañas de comentarios y versiones. `payload` se conserva en la firma (lo pasan los
    llamadores) pero el aviso solo lleva texto traducible y el enlace al panel.
    """
    if not recipient_user_id:
        return
    # import tardío: los tests sustituyen `notify_user`
    from app.services.notifications import notify_user
    clave = f"bi_panel.aviso.{event_type}"
    aviso = {"titulo": clave if clave in TEXTOS else "bi_panel.aviso.otro", "params": {"panel": dashboard_key}}
    notify_user(
        db, recipient_user_id, "system",
        title=f"{dashboard_key}: {event_type.replace('_', ' ')}",
        resource=f"{RECURSO_PANEL}.{event_type}", resource_id=dashboard_key,
        action_url=f"/executive?dashboard={dashboard_key}",
        aviso=aviso,
    )


def _setting_row(db: Session, key: str, organization_id: Optional[str]) -> Optional[AppSetting]:
    q = db.query(AppSetting).filter(AppSetting.key == key)
    if organization_id:
        q = q.filter(AppSetting.organization_id == organization_id)
    else:
        q = q.filter(AppSetting.organization_id.is_(None))
    return q.first()


def _get_json(db: Session, key: str, organization_id: Optional[str], default: Any) -> Any:
    row = _setting_row(db, key, organization_id)
    if not row or not row.value:
        return default
    try:
        return json.loads(row.value)
    except Exception:
        logger.warning("Error parseando JSON de AppSetting key=%s organization_id=%s", key, organization_id, exc_info=True)
        return default


def _set_json(db: Session, key: str, organization_id: Optional[str], value: Any, description: str) -> None:
    row = _setting_row(db, key, organization_id)
    if not row:
        row = AppSetting(
            key=key,
            organization_id=organization_id,
            description=description,
            value=_to_json_value(value),
        )
        db.add(row)
    else:
        row.value = _to_json_value(value)
        if not row.description:
            row.description = description
    db.commit()
