from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.models.service_desk import AgentGroup, AgentGroupMember, Ticket, TicketPriority, TicketStatus
from app.models.user import User
from app.services.sla_service import log_history
import logging
from app.core.errores import ErrorDeDominio
from app.core.codigos_de_error import error
from app.services.service_desk.asignacion import elegir, registrar_sugerencia_semantica
from app.services.service_desk.ml_routing_service import record_routing_event

logger = logging.getLogger(__name__)


def get_group_with_members_or_404(db: Session, group_id: str) -> AgentGroup:
    group = db.query(AgentGroup).options(
        joinedload(AgentGroup.members).joinedload(AgentGroupMember.user)
    ).filter(AgentGroup.id == group_id).first()
    if not group:
        raise ErrorDeDominio(404)
    return group


def _count_open_tickets_for_user(db: Session, user_id: str) -> int:
    return db.query(func.count(Ticket.id)).filter(
        Ticket.assigned_to_user_id == user_id,
        Ticket.status.not_in([TicketStatus.resolved, TicketStatus.closed, TicketStatus.cancelled]),
    ).scalar() or 0


def _count_p1_tickets_for_user(db: Session, user_id: str) -> int:
    return db.query(func.count(Ticket.id)).filter(
        Ticket.assigned_to_user_id == user_id,
        Ticket.priority == TicketPriority.p1_critical,
        Ticket.status.not_in([TicketStatus.resolved, TicketStatus.closed, TicketStatus.cancelled]),
    ).scalar() or 0


def build_group_workload_response(db: Session, group: AgentGroup, group_id: str) -> dict:
    result = []
    for member in group.members:
        open_count = _count_open_tickets_for_user(db, member.user_id)
        p1_count = _count_p1_tickets_for_user(db, member.user_id)
        result.append(
            {
                "user_id": member.user_id,
                "user_name": member.user.full_name if member.user else None,
                "is_lead": member.is_lead,
                "open_tickets": open_count,
                "p1_tickets": p1_count,
            }
        )

    result.sort(key=lambda x: x["open_tickets"])
    return {
        "group_id": group_id,
        "group_name": group.name,
        "agents": result,
        "recommended_assignee": result[0] if result else None,
    }


def get_group_workload_payload(db: Session, group_id: str) -> dict:
    group = get_group_with_members_or_404(db, group_id)
    return build_group_workload_response(db, group, group_id)


def get_ticket_for_auto_assign_or_404(db: Session, ticket_id: str) -> Ticket:
    ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
    if not ticket:
        raise ErrorDeDominio(404)
    if not ticket.assigned_group_id:
        raise error(400, "ticket_sin_grupo", detail="El ticket no tiene grupo asignado. Asigna un grupo primero.")
    return ticket


def get_group_members_or_400(db: Session, group_id: str):
    members = db.query(AgentGroupMember).filter(AgentGroupMember.group_id == group_id).all()
    if not members:
        raise error(400, "grupo_sin_agentes")
    return members


def apply_auto_assignment(db: Session, ticket: Ticket, best_agent_id: str):
    old_assignee = ticket.assigned_to_user_id
    ticket.assigned_to_user_id = best_agent_id
    if ticket.status == TicketStatus.new:
        # PENDIENTE 55 [A2]: por la máquina de estados (historial y auditoría encadenada).
        # import tardío: los tests sustituyen `cambiar_estado_por_automatismo`
        from app.services.service_desk.ticket_update_service import cambiar_estado_por_automatismo
        cambiar_estado_por_automatismo(db, ticket, TicketStatus.assigned.value, origen="asignacion_automatica")
    return old_assignee


def get_user_name_by_id(db: Session, user_id: str):
    user = db.query(User).filter(User.id == user_id).first()
    return user.full_name if user else None


# D-14 (duplicados, 30-11-2026): aqui habia un cuarto puntuador
# (`score_agent_for_ticket`: habilidad 40 %, carga 30 %, CSAT 30 %) que solo usaba
# la explicacion de la IA del ticket y ordenaba a los agentes distinto que el
# enrutado. Se quito: la puntuacion es la de `ml_routing_service` y la decision la
# de `asignacion.elegir`.


def auto_assign_ticket_ml_command(db: Session, ticket_id: str, current_user_id: str) -> dict:
    """Auto-asigna el ticket con el orquestador comun (`asignacion.elegir`).

    D-14: el mismo criterio que el alta del ticket (semantico si la empresa lo
    tiene activo y, si no, enrutado por datos). Registra el evento de enrutado y,
    si eligio la IA, su sugerencia pendiente.
    """

    ticket = get_ticket_for_auto_assign_or_404(db, ticket_id)
    members = get_group_members_or_400(db, ticket.assigned_group_id)

    decision = elegir(db, ticket, members)
    candidates = decision["ranking"]
    best_agent_id = decision["user_id"]

    if not best_agent_id:
        raise error(400, "sin_agentes_disponibles")

    old_assignee = apply_auto_assignment(db, ticket, best_agent_id)
    log_history(db, ticket.id, "assigned_to_user_id", old_assignee, best_agent_id, current_user_id)
    record_routing_event(db, ticket)
    registrar_sugerencia_semantica(db, ticket)

    best_candidate = next((c for c in candidates if c["user_id"] == best_agent_id), {})

    return {
        "ok": True,
        "assigned_to": best_agent_id,
        "agent_name": get_user_name_by_id(db, best_agent_id),
        "method": decision["metodo"],
        "composite_score": best_candidate.get("composite_score"),
        "components": best_candidate.get("components"),
    }
