"""Avisos del usuario: listado, lectura y limpieza.

Parte de `app.services.enterprise_service` (auditoria 2026-11, #24): se partio por responsabilidad
sin cambiar el codigo. El paquete reexporta todos los nombres.
"""
from __future__ import annotations

from datetime import datetime, timezone
from sqlalchemy.orm import Session
from app.models.enterprise import Notification
from datetime import timedelta
from sqlalchemy import func as _func
from app.services.textos_de_salida import texto


# ── Notifications ─────────────────────────────────────────────────────────────

def get_my_notifications(current_user, unread_only: bool, page: int, page_size: int, db: Session, archivo=None) -> dict:
    from app.core.archivo import filtrar as filtrar_archivo
    q = db.query(Notification).filter(
        Notification.user_id == current_user.id,
        Notification.is_active == True,
    )
    if unread_only:
        q = q.filter(Notification.is_read == False)
    # PENDIENTE 79 (pieza 4): sin `archivo`, los leídos hace más de N años salen de la lista.
    q = filtrar_archivo(q, Notification, archivo)
    total = q.count()
    unread_count = count_unread_notifications(current_user, db)
    items = q.order_by(Notification.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return {
        "total": total, "unread_count": unread_count, "page": page,
        "notifications": [{
            "id": n.id, "type": n.type, "title": n.title, "body": n.body,
            "icon": n.icon, "color": n.color, "resource": n.resource,
            "resource_id": n.resource_id, "action_url": n.action_url,
            "is_read": n.is_read, "read_at": str(n.read_at)[:16] if n.read_at else None,
            "created_at": str(n.created_at)[:16],
            # Con zona: la campana pinta «hace 5 min» y necesita el instante
            # exacto (`created_at` se queda como estaba para quien ya lo usa).
            "created_at_iso": _iso(n.created_at),
        } for n in items],
    }


def _iso(dt) -> str | None:
    if dt is None:
        return None
    if dt.tzinfo is None:  # SQLite devuelve la fecha sin zona: es UTC
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.isoformat()


def count_unread_notifications(current_user, db: Session) -> int:
    """Avisos sin leer de la persona: un `COUNT` acotado a su `user_id`.

    Es lo que consulta la campana de la barra superior (16-11-2026); no carga
    filas, así que se puede pedir a menudo sin coste.
    """
    return int(db.query(_func.count(Notification.id)).filter(
        Notification.user_id == current_user.id,
        Notification.is_read == False,
        Notification.is_active == True,
    ).scalar() or 0)


def mark_all_notifications_read(current_user, db: Session) -> dict:
    now = datetime.now(timezone.utc)
    db.query(Notification).filter(
        Notification.user_id == current_user.id,
        Notification.is_read == False,
        Notification.is_active == True,
    ).update({"is_read": True, "read_at": now})
    db.commit()
    return {"ok": True}


def mark_notification_read(notif_id: str, current_user, db: Session) -> dict:
    n = db.query(Notification).filter(
        Notification.id == notif_id,
        Notification.user_id == current_user.id,
        Notification.is_active == True,
    ).first()
    if not n:
        raise ValueError("not_found")
    n.is_read = True
    n.read_at = datetime.now(timezone.utc)
    db.commit()
    return {"ok": True}


def clear_old_notifications(current_user, days: int, db: Session) -> dict:
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    deleted = db.query(Notification).filter(
        Notification.user_id == current_user.id,
        Notification.is_active == True,
        Notification.is_read == True,
        Notification.created_at < cutoff,
    ).update({"is_active": False}, synchronize_session=False)
    db.commit()
    return {"ok": True, "deleted": deleted, "message": texto("ok.avisos_antiguos_eliminados")}
