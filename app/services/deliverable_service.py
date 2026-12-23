from typing import Optional

from sqlalchemy.orm import Session, joinedload

from app.models.resources import Deliverable, DeliverableStatus
from app.services.numbering import next_numbered_code
import logging
from app.core import timeutil
from app.services.textos_de_salida import texto
from app.services.approval_engine._base import exigir_que_no_sea_suyo

logger = logging.getLogger(__name__)


def _next_code(db: Session) -> str:
    return next_numbered_code(db, "deliverable", prefix="DEL", padding=3)


def list_all_deliverables(db: Session, limit: int = 500, offset: int = 0) -> list[Deliverable]:
    return (
        db.query(Deliverable)
        .options(joinedload(Deliverable.owner), joinedload(Deliverable.project))
        .filter(Deliverable.status.notin_(["accepted"]), Deliverable.is_active == True)
        .order_by(Deliverable.planned_date)
        .offset(offset)
        .limit(limit)
        .all()
    )


def list_project_deliverables(
    db: Session, project_id: str, status: Optional[str] = None
) -> list[Deliverable]:
    q = (
        db.query(Deliverable)
        .options(joinedload(Deliverable.owner))
        .filter(Deliverable.project_id == project_id, Deliverable.is_active == True)
    )
    if status:
        q = q.filter(Deliverable.status == status)
    return q.order_by(Deliverable.sort_order, Deliverable.planned_date).all()


def get_one(db: Session, del_id: str) -> Optional[Deliverable]:
    """Un entregable sin saber su proyecto (los enlaces `/deliverables?id=`). La RLS limita la empresa."""
    return (db.query(Deliverable).options(joinedload(Deliverable.owner), joinedload(Deliverable.project))
            .filter(Deliverable.id == del_id, Deliverable.is_active == True).first())


def get_deliverable(db: Session, del_id: str, project_id: Optional[str] = None) -> Optional[Deliverable]:
    q = db.query(Deliverable).filter(Deliverable.id == del_id, Deliverable.is_active == True)
    if project_id is not None:
        q = q.filter(Deliverable.project_id == project_id)
    return q.first()


def create_deliverable(
    db: Session,
    project_id: str,
    **fields,
) -> Deliverable:
    d = Deliverable(
        project_id=project_id,
        code=_next_code(db),
        **fields,
    )
    db.add(d)
    db.commit()
    db.refresh(d)
    return d


def _exigir_otra_persona(db: Session, d: Deliverable, actor) -> None:
    """PENDIENTE 59 (09-12-2026, decisión del usuario): quien lo entregó no lo acepta ni lo rechaza (403 SoD)."""
    exigir_que_no_sea_suyo(db, d.delivered_by, actor, "deliverable", d.id)


def _auditar(db: Session, actor, d: Deliverable, antes: str, extra: Optional[dict] = None) -> None:
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    accion = {"accepted": "APPROVE", "rejected": "REJECT"}.get(str(getattr(d.status, "value", d.status)), "UPDATE")
    audit_log(db, actor, accion, "deliverable", d.id, d.code, old_values={"status": antes},
              new_values={"status": str(getattr(d.status, "value", d.status)), **(extra or {})})


def update_deliverable(db: Session, d: Deliverable, updates: dict, actor=None) -> Deliverable:
    antes = str(getattr(d.status, "value", d.status))
    nuevo = updates.get("status")
    if nuevo in ("accepted", "rejected") and nuevo != antes:
        _exigir_otra_persona(db, d, actor)
    for k, v in updates.items():
        setattr(d, k, v)

    if nuevo == "delivered" and nuevo != antes:
        d.delivered_by = getattr(actor, "id", None)
    if updates.get("status") == "delivered" and not d.delivered_date:
        d.delivered_date = timeutil.today()
    if updates.get("status") == "accepted" and not d.accepted_date:
        d.accepted_date = timeutil.today()

    if nuevo and nuevo != antes:
        _auditar(db, actor, d, antes)
    db.commit()
    db.refresh(d)
    return d


def mark_delivered(
    db: Session, d: Deliverable, document_url: Optional[str] = None, actor=None,
) -> Deliverable:
    antes = str(getattr(d.status, "value", d.status))
    d.status = DeliverableStatus.delivered
    d.delivered_date = timeutil.today()
    d.delivered_by = getattr(actor, "id", None)
    if document_url:
        d.document_url = document_url
    _auditar(db, actor, d, antes)
    db.commit()
    return d


def mark_accepted(db: Session, d: Deliverable, actor=None) -> Deliverable:
    _exigir_otra_persona(db, d, actor)
    antes = str(getattr(d.status, "value", d.status))
    d.status = DeliverableStatus.accepted
    d.accepted_date = timeutil.today()
    _auditar(db, actor, d, antes)
    db.commit()
    return d


def mark_rejected(db: Session, d: Deliverable, reason: str, actor=None) -> Deliverable:
    _exigir_otra_persona(db, d, actor)
    antes = str(getattr(d.status, "value", d.status))
    d.status = DeliverableStatus.rejected
    d.rejection_reason = reason
    _auditar(db, actor, d, antes, {"reason": reason})
    db.commit()
    return d


def delete_deliverable(db: Session, d: Deliverable) -> None:
    """Soft-delete a deliverable."""
    d.is_active = False
    db.commit()


# ── Status labels ─────────────────────────────────────────────────────────────

# 30-11-2026: la etiqueta sale del catálogo (`entregable.estado.*`) en el idioma de la petición.
STATUS_CFG = {
    "planned":     {"color": "#7a8aaa", "icon": "📋"},
    "in_progress": {"color": "#00d4ff", "icon": "🔄"},
    "in_review":   {"color": "#ffb800", "icon": "👁"},
    "delivered":   {"color": "#7c3aed", "icon": "📤"},
    "accepted":    {"color": "#00e5a0", "icon": "✅"},
    "rejected":    {"color": "#ff4757", "icon": "❌"},
}


# ── Serialization helper ──────────────────────────────────────────────────

def serialize_deliverable(d) -> dict:
    cfg = STATUS_CFG.get(d.status, STATUS_CFG["planned"])
    on_time = None
    if d.planned_date and d.delivered_date:
        on_time = d.delivered_date <= d.planned_date
    elif d.planned_date and d.status not in ["delivered", "accepted"]:
        on_time = timeutil.today() <= d.planned_date
    return {
        "id": d.id, "code": d.code, "project_id": d.project_id,
        "phase_id": d.phase_id, "name": d.name, "description": d.description,
        "format": d.format,
        "status": d.status,
        "status_label": texto(f"entregable.estado.{d.status if d.status in STATUS_CFG else 'planned'}"),
        "status_color": cfg["color"],
        "status_icon": cfg["icon"],
        "planned_date": str(d.planned_date) if d.planned_date else None,
        "delivered_date": str(d.delivered_date) if d.delivered_date else None,
        "accepted_date": str(d.accepted_date) if d.accepted_date else None,
        # PENDIENTE 59: quien lo entregó (la pantalla deshabilita aceptar o rechazar si es la propia persona).
        "delivered_by": d.delivered_by,
        "owner_id": d.owner_id,
        "owner_name": d.owner.full_name if d.owner else None,
        "client_contact": d.client_contact,
        "acceptance_criteria": d.acceptance_criteria,
        "rejection_reason": d.rejection_reason,
        "milestone_id": d.milestone_id,
        "document_url": d.document_url,
        "sort_order": d.sort_order,
        "on_time": on_time,
        "overdue": d.planned_date and timeutil.today() > d.planned_date and d.status not in ["delivered", "accepted"],
    }
