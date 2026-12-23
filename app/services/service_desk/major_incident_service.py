from datetime import datetime, timezone as tz
from typing import Optional

from sqlalchemy.orm import Session, joinedload

from app.services.numbering import next_numbered_code

from app.models.service_desk import MajorIncident, Ticket
from app.models.service_desk._enums import ESTADOS_DE_INCIDENTE_MAYOR_RESUELTOS
import logging
from app.core.codigos_de_error import error
from app.core.errores import ErrorDeDominio
from app.models.service_desk._enums import SupportLevel, TicketPriority
from app.models.user import User
from app.services.service_desk.scoping import scope_ticket_query
from app.services.service_desk.ticket_update_service import cambiar_prioridad

logger = logging.getLogger(__name__)


def build_major_incidents_query(db: Session, status: Optional[str]):
    q = db.query(MajorIncident).options(joinedload(MajorIncident.commander))
    if status:
        q = q.filter(MajorIncident.status == status)
    return q


def list_major_incidents_payload(db: Session, status: Optional[str]) -> list[dict]:
    query = build_major_incidents_query(db, status)
    major_incidents = query.order_by(MajorIncident.declared_at.desc()).all()
    return [serialize_major_incident(mi) for mi in major_incidents]


def serialize_major_incident(major_incident: MajorIncident) -> dict:
    return {
        "id": major_incident.id,
        "number": major_incident.number,
        "title": major_incident.title,
        "status": major_incident.status.value,
        "severity": major_incident.severity,
        # Segunda auditoria 2026-11: `str()` daba "2026-11-14 10:00:00+00:00"
        # (con espacio, no ISO 8601) y "None" si faltaba la fecha.
        "declared_at": major_incident.declared_at.isoformat() if major_incident.declared_at else None,
        "resolved_at": major_incident.resolved_at.isoformat() if major_incident.resolved_at else None,
        "commander": major_incident.commander.full_name if major_incident.commander else None,
        "commander_id": major_incident.incident_commander_id,
        "comm_lead_id": major_incident.communication_lead_id,
        "resolution_summary": major_incident.resolution_summary,
        "impact_statement": major_incident.impact_statement,
        "notifications_sent": major_incident.notifications_sent,
    }


def next_major_incident_number(db: Session) -> str:
    return next_numbered_code(db, "major_incident", prefix="MI", padding=4, separator="")


def build_major_incident(payload: dict, number: str, fallback_commander_id: str) -> MajorIncident:
    if not payload.get("title"):
        raise error(422, "campo_obligatorio", detail="title es obligatorio", campo="title")

    return MajorIncident(
        number=number,
        title=payload["title"],
        severity=payload.get("severity", "P1"),
        impact_statement=payload.get("impact_statement"),
        incident_commander_id=payload.get("commander_id", fallback_commander_id),
        communication_lead_id=payload.get("comm_lead_id"),
    )


def declare_major_incident_record(db: Session, payload: dict, fallback_commander_id: str) -> MajorIncident:
    major_incident = build_major_incident(
        payload,
        number=next_major_incident_number(db),
        fallback_commander_id=fallback_commander_id,
    )
    db.add(major_incident)
    db.flush()
    escalate_linked_tickets_to_major_incident(db, payload.get("ticket_ids", []), major_incident)
    return major_incident


def get_major_incident_by_id(db: Session, mi_id: str):
    return db.query(MajorIncident).filter(MajorIncident.id == mi_id).first()


def get_major_incident_or_404(db: Session, mi_id: str) -> MajorIncident:
    major_incident = get_major_incident_by_id(db, mi_id)
    if not major_incident:
        raise ErrorDeDominio(404)
    return major_incident


#: Campo del formulario → columna.
_CAMPOS_EDITABLES = {
    "title": "title", "status": "status", "severity": "severity", "impact_statement": "impact_statement",
    "resolution_summary": "resolution_summary", "timeline": "timeline", "notifications_sent": "notifications_sent",
    "commander_id": "incident_commander_id", "comm_lead_id": "communication_lead_id",
}


def apply_major_incident_update(major_incident: MajorIncident, payload: dict) -> None:
    for field, columna in _CAMPOS_EDITABLES.items():
        if field in payload:
            setattr(major_incident, columna, payload[field])

    if payload.get("status") in ESTADOS_DE_INCIDENTE_MAYOR_RESUELTOS:
        major_incident.resolved_at = major_incident.resolved_at or datetime.now(tz.utc)
    elif "status" in payload:
        major_incident.resolved_at = None


def _responsable_de_la_empresa(db: Session, user_id: Optional[str]) -> Optional[str]:
    """La persona elegida, si es de la empresa de la sesión."""
    if not user_id:
        return None
    org = db.info.get("organization_id")
    q = db.query(User.id).filter(User.id == user_id)
    if org:
        q = q.filter(User.organization_id == org)
    if q.first() is None:
        raise error(404, "no_encontrado", detail="Usuario no encontrado", que="usuario")
    return user_id


def _foto(major_incident: MajorIncident) -> dict:
    valores = {c: getattr(major_incident, c) for c in _CAMPOS_EDITABLES.values()}
    return {c: str(getattr(v, "value", v) or "") for c, v in valores.items()}


def update_major_incident_record(db: Session, mi_id: str, payload: dict, usuario=None) -> MajorIncident:
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    major_incident = get_major_incident_or_404(db, mi_id)
    personas = {c: _responsable_de_la_empresa(db, payload[c]) for c in ("commander_id", "comm_lead_id") if c in payload}
    antes = _foto(major_incident)
    apply_major_incident_update(major_incident, {**payload, **personas})
    db.flush()
    despues = _foto(major_incident)
    cambiados = [c for c in antes if despues[c] != antes[c]]
    if cambiados:
        audit_log(db, usuario, "UPDATE", "sd_major_incidents", major_incident.id, major_incident.number,
                  old_values={c: antes[c] for c in cambiados}, new_values={c: despues[c] for c in cambiados})
    db.refresh(major_incident)
    return major_incident


def major_incident_detail_payload(db: Session, current_user, mi_id: str) -> dict:
    """La ficha: lo de la lista, quién comunica y los tickets agrupados que esta persona puede ver."""
    mi = get_major_incident_or_404(db, mi_id)
    tickets = scope_ticket_query(db.query(Ticket), db, current_user).filter(
        Ticket.major_incident_id == mi.id).order_by(Ticket.created_at.desc()).limit(200).all()
    return {
        **serialize_major_incident(mi),
        "comm_lead": mi.comm_lead.full_name if mi.comm_lead else None,
        "tickets": [{"id": t.id, "number": t.number, "title": t.title,
                     "status": getattr(t.status, "value", t.status)} for t in tickets],
    }


def escalate_linked_tickets_to_major_incident(db: Session, ticket_ids: list[str],
                                              major_incident: Optional[MajorIncident] = None) -> None:
    """Sube los tickets a P1/L3 y los agrupa en el incidente mayor.

    Auditoria 2026-11-22 (A-SD17): nada escribia `Ticket.major_incident_id`,
    asi que el incidente mayor nunca tenia tickets. Solo se agrupan tickets
    de la empresa del incidente.
    """
    org = getattr(major_incident, "organization_id", None) or db.info.get("organization_id")
    for tid in ticket_ids:
        ticket = db.query(Ticket).filter(Ticket.id == tid).first()
        if not ticket or (org and ticket.organization_id != org):
            continue
        cambiar_prioridad(db, ticket, TicketPriority.p1_critical.value)
        ticket.support_level = SupportLevel.l3.value
        if major_incident is not None:
            ticket.major_incident_id = major_incident.id
