import math
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session, joinedload

from app.models.service_desk._enums import ESTADOS_DE_TICKET_CERRADOS
from app.models.service_desk import (
    AgentGroupMember, Ticket, TicketComment,
)
from app.models.user import User
from app.services.service_desk.scoping import (
    get_scoped_ticket_or_404, scope_ticket_query,
)
from app.services.service_desk.status_compat import normalize_ticket_status
from app.services.service_desk.ticket_query_service import build_ticket_list_query
from app.services.service_desk.dynamic_ticket_fields_service import (
    get_ticket_dynamic_fields, get_tickets_dynamic_fields,
)
import logging
from app.core.codigos_de_error import error as error_con_codigo
from app.services.textos_de_salida import texto
from app.core.archivo import filtrar as filtrar_archivo
from app.services.service_desk.fulfillment_service import estado_de_las_tareas
from app.services.service_desk.incident_intelligence_service import score_auto_resolution
from app.services.textos_guardados import pintar
from app.services.traduccion.mensajes import idioma_de_usuario
from app.services.traduccion.textos_del_sistema import comentarios_en_idioma

logger = logging.getLogger(__name__)


def pintar_historial(payload: dict, idioma: Optional[str]) -> dict:
    """El historial con los textos del sistema en `idioma` (migracion 192).

    Las entradas con `new_value_key` (posible duplicado, resuelto con la KB,
    aprovisionado, avisos del agente autonomo...) se pintan en el idioma de
    quien mira; las demas, y las de antes de la migracion, salen con el texto
    guardado. Las columnas internas (`new_value_key`, `new_value_params`) no
    salen.
    """
    for h in payload.get("history") or []:
        clave = h.pop("new_value_key", None)
        datos = h.pop("new_value_params", None)
        if clave:
            h["new_value"] = pintar(clave, datos, h.get("new_value"), idioma)
    return payload


def list_tickets_payload(
    db: Session,
    current_user: User,
    ticket_out,
    status: Optional[str] = None,
    priority: Optional[str] = None,
    ticket_type: Optional[str] = None,
    assigned_to: Optional[str] = None,
    group_id: Optional[str] = None,
    project_id: Optional[str] = None,
    support_level: Optional[str] = None,
    sla_breached: Optional[bool] = None,
    search: Optional[str] = None,
    page: int = 1,
    page_size: int = 25,
    archivo=None,
    abiertos: bool = False,
    desde: Optional[datetime] = None,
    hasta: Optional[datetime] = None,
) -> dict:
    query = build_ticket_list_query(
        db=db,
        current_user=current_user,
        status=status,
        priority=priority,
        ticket_type=ticket_type,
        assigned_to=assigned_to,
        group_id=group_id,
        project_id=project_id,
        support_level=support_level,
        sla_breached=sla_breached,
        search=search,
    )
    # PENDIENTE 88: los enlaces de los indicadores del soporte («abiertos», «creados en el periodo»).
    if abiertos:
        query = query.filter(Ticket.status.notin_(ESTADOS_DE_TICKET_CERRADOS))
    if desde:
        query = query.filter(Ticket.created_at >= desde)
    if hasta:
        query = query.filter(Ticket.created_at < hasta)
    # PENDIENTE 79 (pieza 4): sin `archivo`, los cerrados hace más de N años salen de la lista general; con proyecto,
    # búsqueda o fechas la petición ya está acotada y se incluyen.
    query = filtrar_archivo(query, Ticket, archivo, acotada=bool(project_id or search or desde))

    total = query.count()
    tickets = query.order_by(Ticket.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    campos = get_tickets_dynamic_fields(db, tickets)
    return {
        "tickets": [
            {
                **ticket_out(ticket),
                "dynamic_fields": campos[ticket.id],
            }
            for ticket in tickets
        ],
        "total": total,
        "page": page,
        "pages": math.ceil(total / page_size),
    }


def my_queue_payload(db: Session, current_user: User, ticket_out) -> list[dict]:
    tickets = (
        db.query(Ticket)
        .options(
            joinedload(Ticket.requester_user),
            joinedload(Ticket.requester_client),
            joinedload(Ticket.project),
        )
        .filter(
            Ticket.assigned_to_user_id == current_user.id,
            Ticket.status.notin_(ESTADOS_DE_TICKET_CERRADOS),
        )
        .order_by(Ticket.priority, Ticket.created_at)
        .all()
    )
    return [ticket_out(ticket) for ticket in tickets]


def _sla_risk_score(ticket: Ticket) -> float:
    if not ticket.sla_resolution_due or not ticket.created_at:
        return 0.0
    now = datetime.now(timezone.utc)
    created_at = ticket.created_at
    due_at = ticket.sla_resolution_due
    if created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=timezone.utc)
    if due_at.tzinfo is None:
        due_at = due_at.replace(tzinfo=timezone.utc)
    total = (due_at - created_at).total_seconds()
    if total <= 0:
        return 100.0
    elapsed = max((now - created_at).total_seconds(), 0.0)
    return min((elapsed / total) * 100.0, 100.0)


def _business_value_score(ticket: Ticket) -> float:
    priority_weights = {
        "p1_critical": 100.0,
        "p2_high": 75.0,
        "p3_medium": 45.0,
        "p4_low": 20.0,
    }
    p = str(ticket.priority)
    if "." in p:
        p = p.split(".", 1)[1]
    base = priority_weights.get(p, 40.0)
    if ticket.project_id:
        base += 10.0
    if ticket.contract_id:
        base += 8.0
    if ticket.client_id:
        base += 5.0
    return min(base, 100.0)


def my_queue_prioritized_payload(db: Session, current_user: User, ticket_out) -> list[dict]:
    tickets = (
        db.query(Ticket)
        .options(
            joinedload(Ticket.requester_user),
            joinedload(Ticket.requester_client),
            joinedload(Ticket.project),
        )
        .filter(
            Ticket.assigned_to_user_id == current_user.id,
            Ticket.status.notin_(ESTADOS_DE_TICKET_CERRADOS),
        )
        .all()
    )

    # Peso del riesgo de SLA frente al valor de negocio (ajuste por empresa,
    # `SD_QUEUE_SLA_RISK_WEIGHT`; antes 0,65 fijo en el codigo).
    # import tardío: los tests sustituyen `get_runtime_float`
    from app.services.settings_service import get_runtime_float
    peso_sla = get_runtime_float(db, "SD_QUEUE_SLA_RISK_WEIGHT", getattr(current_user, "organization_id", None))
    peso_sla = min(1.0, max(0.0, float(peso_sla if peso_sla is not None else 0.65)))
    rows = []
    for ticket in tickets:
        sla_risk = _sla_risk_score(ticket)
        business_value = _business_value_score(ticket)
        priority_score = round((sla_risk * peso_sla) + (business_value * (1 - peso_sla)), 2)
        out = ticket_out(ticket)
        out["priority_score"] = priority_score
        out["sla_risk_score"] = round(sla_risk, 2)
        out["business_value_score"] = round(business_value, 2)
        rows.append(out)

    rows.sort(key=lambda r: r.get("priority_score", 0), reverse=True)
    return rows


def client_my_tickets_payload(db: Session, client_id: str, ticket_out, status: Optional[str] = None) -> list[dict]:
    query = (
        db.query(Ticket)
        .options(
            joinedload(Ticket.assigned_to),
            joinedload(Ticket.assigned_group),
            joinedload(Ticket.project),
        )
        .filter(Ticket.requester_client_id == client_id)
    )
    normalized_status = normalize_ticket_status(status)
    if normalized_status:
        query = query.filter(Ticket.status == normalized_status)
    return [ticket_out(ticket) for ticket in query.order_by(Ticket.created_at.desc()).all()]


def client_ticket_detail_payload(db: Session, client_id: str, ticket_id: str, ticket_out) -> dict:
    ticket = (
        db.query(Ticket)
        .options(
            joinedload(Ticket.requester_user),
            joinedload(Ticket.requester_client),
            joinedload(Ticket.assigned_to),
            joinedload(Ticket.assigned_group),
            joinedload(Ticket.project),
            joinedload(Ticket.service_item),
            joinedload(Ticket.comments).joinedload(TicketComment.author_user),
            joinedload(Ticket.comments).joinedload(TicketComment.author_client),
        )
        .filter(
            Ticket.id == ticket_id,
            Ticket.requester_client_id == client_id,
        )
        .first()
    )

    if not ticket:
        raise error_con_codigo(404, "ticket_no_encontrado")

    # import tardío: los tests sustituyen `idioma_de_salida`
    from app.services.formato_regional import idioma_de_salida
    return pintar_historial({
        **ticket_out(ticket, include_comments=True),
        "dynamic_fields": get_ticket_dynamic_fields(db, ticket.id),
    }, idioma_de_salida(db, org_id=ticket.organization_id, preferido=getattr(ticket, "language", None)))


def _marca_de(db: Session, ticket) -> dict:
    from app.services import clasificacion
    proyecto = getattr(ticket, "project", None)
    return clasificacion.marca(db, ticket.organization_id, ticket.clasificacion,
                               getattr(proyecto, "clasificacion", None))


def ticket_detail_payload(db: Session, current_user: User, ticket_id: str, ticket_out) -> dict:
    query = db.query(Ticket).options(
        joinedload(Ticket.requester_user),
        joinedload(Ticket.requester_client),
        joinedload(Ticket.assigned_to),
        joinedload(Ticket.assigned_group),
        joinedload(Ticket.project),
        joinedload(Ticket.ci),
        joinedload(Ticket.service_item),
        joinedload(Ticket.comments).joinedload(TicketComment.author_user),
        joinedload(Ticket.comments).joinedload(TicketComment.author_client),
        joinedload(Ticket.time_logs),
    )

    ticket = scope_ticket_query(query, db, current_user).filter(Ticket.id == ticket_id).first()
    if not ticket:
        raise error_con_codigo(404, "no_encontrado", detail="Ticket no encontrado", que="ticket")

    from app.services.service_desk import catalog_approval_service as _aprobacion
    payload = {
        **ticket_out(ticket, include_comments=True, include_internal=True),
        "dynamic_fields": get_ticket_dynamic_fields(db, ticket.id),
        # PENDIENTE 54: nivel propio, marca y base efectiva (la del proyecto si es más alta). Solo operadores.
        "clasificacion": ticket.clasificacion,
        "marca_clasificacion": _marca_de(db, ticket),
        "approval": _aprobacion.serializar(_aprobacion.ultima(db, ticket.id)),
        "fulfillment_tasks": [{
            "id": h.id, "number": h.number, "title": h.title,
            "status": getattr(h.status, "value", h.status),
            "group_name": h.assigned_group.name if h.assigned_group else None,
            "assignee_name": h.assigned_to.full_name if h.assigned_to else None,
            # Mejoras de mercado 16-11-2026: SLA propio de la tarea.
            "sla_resolution_due": h.sla_resolution_due.isoformat() if h.sla_resolution_due else None,
            "sla_breached": bool(h.sla_resolution_breached),
        } for h in db.query(Ticket).filter(Ticket.parent_ticket_id == ticket.id, Ticket.source == "fulfillment")
            .order_by(Ticket.created_at).all()],
        # Todas las tareas del servicio con su estado, también las de etapas que aún no han nacido.
        "fulfillment_plan": _plan_de_tareas(db, ticket),
        "parent": ({"id": ticket.parent_ticket_id,
                    "number": db.query(Ticket.number).filter(Ticket.id == ticket.parent_ticket_id).scalar()}
                   if ticket.parent_ticket_id else None),
    }

    # D-02 (30-11-2026, migración 229): el hilo de un ticket es solo `sd_ticket_comments`. Los
    # comentarios en hilo de tickets (`threaded_comments`, entity_type="ticket") se movieron
    # allí como notas internas con el mismo id; ya no se mezclan aquí (antes salían como
    # públicos y con autor «Usuario»).

    # 16-11-2026: los comentarios automaticos (plantillas de
    # `textos_del_sistema.COMENTARIOS`) en el idioma del operador que mira (sus
    # preferencias o el de la empresa), no en el que se guardaron.
    comentarios_en_idioma(payload, ticket, idioma_de_usuario(db, current_user))
    # Migracion 192: los textos del sistema del historial, tambien en su idioma.
    pintar_historial(payload, idioma_de_usuario(db, current_user))
    # PENDIENTE 54 (TISAX): leer un ticket de nivel prototipo (propio o de su proyecto) queda en la auditoría.
    from app.services import clasificacion
    clasificacion.registrar_lectura(db, current_user, "sd_tickets", ticket.id, f"{ticket.number} · {ticket.title}",
                                    ticket.clasificacion, getattr(ticket.project, "clasificacion", None))
    return payload


# -- Los dos endpoints de IA sobre un ticket ---------------------------------
#
# Auditoria 2026-08 (hallazgo 22). Los dos buscaban el ticket asi:
#
#     ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
#
# Sin ambito de ninguna clase, mientras su vecino `ticket_detail_payload`, en
# este mismo modulo, usa `scope_ticket_query`. Es la asimetria de siempre: dos
# lecturas del mismo ticket por id, una comprobada y la otra no.
#
# Lo que se filtraba no era solo el ticket: `/ai-explain` devuelve ademas la
# lista de agentes candidatos con su puntuacion, es decir **los nombres y el
# rendimiento del equipo de soporte de otro cliente**, y cuelga de
# `get_current_user` a secas, no de un rol de gestion.
#
# Los miembros del grupo se buscan por `group_id` sin filtro de organizacion, y
# eso es correcto: el grupo sale de un ticket que ya se verifico, asi que el
# ambito llega por la clave padre.

#: Los pesos del score de asignacion, tal como los publica la API. Estaban en
#: duro en el cuerpo del endpoint.
PESOS_DEL_SCORE_DE_ASIGNACION = {
    "availability": "30%",
    "historical_speed": "35%",
    "historical_csat": "20%",
    "skill_match": "15%",
}

#: A partir de que confianza la auto-resolucion se considera fiable. Tambien
#: estaba en duro.
UMBRAL_DE_AUTO_RESOLUCION = 85

#: Cuantos candidatos se devuelven en la explicacion.
TOPE_DE_CANDIDATOS = 5


def candidatos_de_asignacion(
    db: Session, current_user: User, ticket_id: str
) -> dict:
    """Los agentes del grupo del ticket, ordenados por su score."""
    # import tardío: los tests sustituyen `get_routing_candidates`
    from app.services.service_desk.ml_routing_service import get_routing_candidates

    ticket = get_scoped_ticket_or_404(db, current_user, ticket_id)
    if not ticket.assigned_group_id:
        raise error_con_codigo(400, "ticket_sin_grupo")

    miembros = (
        db.query(AgentGroupMember)
        .filter(AgentGroupMember.group_id == ticket.assigned_group_id)
        .all()
    )
    return {
        "ticket_id": ticket_id,
        "ticket_number": ticket.number,
        "candidates": get_routing_candidates(db, ticket, miembros),
        "score_weights": PESOS_DEL_SCORE_DE_ASIGNACION,
    }


def explicacion_de_decision_de_ia(
    db: Session, current_user: User, ticket_id: str
) -> dict:
    """Confianza de la auto-resolucion y candidatos de asignacion del ticket.

    Devuelve `{"ok": False, ...}` en vez de lanzar un 404 porque es la forma
    que ya tenia la respuesta y no hay motivo para cambiarla de paso. Lo que si
    cambia es que ahora un ticket de otro cliente responde lo mismo que uno que
    no existe.
    """
    # import tardío: los tests sustituyen `get_routing_candidates`
    from app.services.service_desk.ml_routing_service import get_routing_candidates

    ticket = (
        scope_ticket_query(db.query(Ticket), db, current_user)
        .filter(Ticket.id == ticket_id)
        .first()
    )
    if not ticket:
        return {"ok": False, "error": texto("ok.ticket_no_encontrado")}

    candidatos = []
    if ticket.assigned_group_id:
        miembros = (
            db.query(AgentGroupMember)
            .filter(AgentGroupMember.group_id == ticket.assigned_group_id)
            .all()
        )
        # D-14 (duplicados, 30-11-2026): la puntuacion del enrutado, la misma que
        # decide la asignacion (antes un puntuador propio con otros pesos).
        candidatos = [
            {"user_id": c["user_id"], "assignment_score": c.get("composite_score", 0.0)}
            for c in get_routing_candidates(db, ticket, miembros)
        ]

    auto = score_auto_resolution(db, ticket)
    return {
        "ticket_id": ticket.id,
        "ticket_number": ticket.number,
        "auto_resolution": auto,
        "assignment_candidates": candidatos[:TOPE_DE_CANDIDATOS],
        "confidence_trace": {
            # D-14: el umbral de la empresa, el que decide de verdad (antes 85 fijo).
            "auto_resolution_threshold": auto.get("threshold", UMBRAL_DE_AUTO_RESOLUCION),
            "routing_method": "ml_score_v2",
        },
    }


def _plan_de_tareas(db: Session, ticket: Ticket) -> list[dict]:
    """Las tareas del servicio de la peticion y su estado (mejoras de mercado 16-11-2026)."""
    if not ticket.service_item_id or ticket.source == "fulfillment":
        return []
    return estado_de_las_tareas(db, ticket)
