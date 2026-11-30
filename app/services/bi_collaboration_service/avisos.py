"""Avisos de colaboracion en paneles e instantanea de cambios.

Parte de `app.services.bi_collaboration_service` (auditoria 2026-11, #24): se partio por responsabilidad
sin cambiar el codigo. El paquete reexporta todos los nombres.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional
from sqlalchemy.orm import Session
from app.models.enterprise import Notification

from app.services.bi_collaboration_service._comun import RECURSO_PANEL, _iso_now
from app.services.bi_collaboration_service.comentarios import list_comments
from app.services.bi_collaboration_service.compartir import list_dashboard_shares
from app.services.bi_collaboration_service.vistas_y_versiones import list_dashboard_versions


def dashboard_update_snapshot(
    db: Session,
    *,
    organization_id: Optional[str],
    dashboard_key: str,
) -> dict[str, Any]:
    versions = list_dashboard_versions(db, organization_id=organization_id, dashboard_key=dashboard_key)
    comments = list_comments(
        db,
        organization_id=organization_id,
        dashboard_key=dashboard_key,
        include_resolved=False,
    )
    shares = list_dashboard_shares(db, organization_id=organization_id, dashboard_key=dashboard_key)

    latest_version = max((v.get("version", 0) for v in versions), default=0)
    return {
        "type": "bi_dashboard_update",
        "dashboard_key": dashboard_key,
        "timestamp": _iso_now(),
        "latest_version": latest_version,
        "version_count": len(versions),
        "comment_count": len(comments),
        "share_count": len(shares),
        "recent_comments": comments[:5],
    }


def _como_aviso_de_panel(r: Notification) -> dict[str, Any]:
    """La fila de la bandeja común con la forma de siempre de los avisos del panel."""
    recurso = r.resource or ""
    return {
        "id": r.id,
        "dashboard_key": r.resource_id,
        "event_type": recurso.split(".", 1)[1] if "." in recurso else "",
        "recipient_user_id": r.user_id,
        "payload": {},
        "title": r.title,
        "is_read": bool(r.is_read),
        "read_at": r.read_at.isoformat() if r.read_at else None,
        "created_at": r.created_at.isoformat() if r.created_at else None,
    }


def _de_paneles(db: Session, organization_id: Optional[str], recipient_user_id: Optional[str]):
    """Los avisos de paneles de BI de la bandeja común (D-28), de esa persona y su empresa."""
    q = db.query(Notification).filter(Notification.resource.like(RECURSO_PANEL + ".%"),
                                      Notification.is_active.isnot(False))
    if organization_id:
        q = q.filter(Notification.organization_id == organization_id)
    if recipient_user_id:
        q = q.filter(Notification.user_id == recipient_user_id)
    return q


def list_notifications(
    db: Session,
    *,
    organization_id: Optional[str],
    recipient_user_id: Optional[str] = None,
    dashboard_key: Optional[str] = None,
    only_unread: bool = True,
) -> list[dict[str, Any]]:
    """Los avisos de paneles de una persona (D-28: de la bandeja común, misma respuesta)."""
    q = _de_paneles(db, organization_id, recipient_user_id)
    if dashboard_key:
        q = q.filter(Notification.resource_id == dashboard_key)
    if only_unread:
        q = q.filter(Notification.is_read.isnot(True))
    return [_como_aviso_de_panel(r) for r in q.order_by(Notification.created_at.desc()).all()]


def mark_notification_read(
    db: Session,
    *,
    organization_id: Optional[str],
    notification_id: str,
    recipient_user_id: Optional[str],
    is_read: bool = True,
) -> dict[str, Any]:
    """Marca leído o no un aviso de panel (D-28: la misma fila que ve la campana)."""
    row = _de_paneles(db, organization_id, recipient_user_id).filter(Notification.id == notification_id).first()
    if not row:
        raise ValueError("notification_not_found")

    row.is_read = is_read
    if is_read:
        row.read_at = datetime.now(timezone.utc)
    else:
        row.read_at = None
    db.commit()

    return _como_aviso_de_panel(row)
