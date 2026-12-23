"""Service Desk — Tickets subdomain router."""
from fastapi import APIRouter, Depends, Query, Header, Body, BackgroundTasks, Response
from sqlalchemy.orm import Session
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field

from app.db.session import get_db
from app.core.deps import get_current_user, requiere_capacidad
from app.models.user import User
from app.core.abac_enforce import enforce_abac
from app.core.responses import APIResponse, APIListResponse
from app.schemas.salidas import RegistroDeTiempoDeTicketSalida, TicketSalida
from app.services.service_desk.ticket_ops_service import commit_or_rollback as _commit_or_rollback
from app.services.sla_service import ticket_out as _ticket_out
from app.schemas.service_desk import (
    TicketCreateIn, TicketUpdateIn, CommentIn, TimeLogIn, TimeLogUpdateIn, CSATIn, MergeIn, SplitTicketIn,
)
from app.services.service_desk.ticket_read_service import (
    list_tickets_payload, my_queue_payload, my_queue_prioritized_payload, client_my_tickets_payload,
    client_ticket_detail_payload, ticket_detail_payload,
    candidatos_de_asignacion, explicacion_de_decision_de_ia,
)
from app.services.service_desk.ticket_update_service import get_scoped_ticket_or_404, apply_ticket_update
from app.services.service_desk.ticket_creation_service import build_internal_ticket, build_client_portal_ticket
from app.services.service_desk.ticket_creation_service import acotar_alta_del_externo
from app.services.service_desk.comment_service import (
    get_scoped_ticket_or_404 as get_scoped_ticket_for_comment_or_404,
    add_internal_comment,
    get_client_ticket_or_404 as get_ticket_for_client_comment_or_404,
    add_client_comment as add_client_comment_svc,
)
from app.services.service_desk.csat_service import submit_ticket_csat
from app.services.service_desk.ticket_ops_service import (
    get_scoped_ticket_or_404 as get_scoped_ticket_for_ops_or_404,
    add_ticket_time, escalate_ticket_level, restore_pending_snapshot,
    list_ticket_time, update_ticket_time, delete_ticket_time,
)
from app.services.service_desk.link_service import (
    list_ticket_links_payload, create_ticket_link_record,
    delete_ticket_link as delete_ticket_link_svc,
)
from app.services.service_desk.sla_event_service import (
    pause_ticket_sla_from_payload, resume_ticket_sla, list_sla_events,
)
from app.services.service_desk.watcher_service import (
    watchers_para, watch_ticket_command, unwatch_ticket_command,
)
from app.services.service_desk.merge_split_service import (
    merge_ticket_command, split_ticket_command, list_ticket_merges_payload,
)
from app.services.service_desk.ai_suggest_service import build_ai_ticket_suggestion
from app.services.service_desk.workload_service import auto_assign_ticket_ml_command
from app.services.service_desk.kb_service import create_kb_from_ticket
from app.core.deps import get_current_portal_client
from app.services.service_desk.semantic_feedback_service import (
    enqueue_profile_refresh, enqueue_reassign_feedback, enqueue_routing_outcome, enqueue_cierre_semantico,
)
from app.core.constantes import MAX_TAMANO_DE_PAGINA
from app.core.archivo import Archivo
from app.core.topes_de_texto import TextoCodigo
from app.services.traduccion.textos_del_sistema import en_idioma

router = APIRouter()


@router.get("/tickets", response_model=APIListResponse[TicketSalida], summary="Listar tickets con filtros")
def list_tickets(
    status: Optional[str] = None, priority: Optional[str] = None,
    ticket_type: Optional[str] = None, assigned_to: Optional[str] = None,
    group_id: Optional[str] = None, project_id: Optional[str] = None,
    support_level: Optional[str] = None, sla_breached: Optional[bool] = None,
    search: Optional[str] = None,
    abiertos: bool = Query(False, description="Solo los que no están resueltos, cerrados ni cancelados"),
    desde: Optional[datetime] = Query(None, description="Creados a partir de este momento"),
    hasta: Optional[datetime] = Query(None, description="Creados antes de este momento"),
    archivo: Optional[Archivo] = Query(None, description="activos | archivados | todos (PENDIENTE 79, app/core/archivo.py)"),
    page: int = Query(1, ge=1), page_size: int = Query(25, ge=1, le=MAX_TAMANO_DE_PAGINA),
    db: Session = Depends(get_db), current_user: User = Depends(get_current_user),
):
    payload = list_tickets_payload(
        db=db, current_user=current_user, ticket_out=_ticket_out,
        status=status, priority=priority, ticket_type=ticket_type,
        assigned_to=assigned_to, group_id=group_id, project_id=project_id,
        support_level=support_level, sla_breached=sla_breached,
        search=search, page=page, page_size=page_size, archivo=archivo,
        abiertos=abiertos, desde=desde, hasta=hasta,
    )
    return APIListResponse.ok(
        items=payload["tickets"], total=payload["total"],
        page=payload["page"], page_size=page_size,
    )


@router.get("/tickets/my-queue", response_model=APIListResponse[TicketSalida], summary="Mi cola de trabajo")
def my_queue(
    page: int = Query(1, ge=1), page_size: int = Query(25, ge=1, le=MAX_TAMANO_DE_PAGINA),
    response: Response = None,
    db: Session = Depends(get_db), current_user: User = Depends(get_current_user),
):
    tickets = my_queue_payload(db, current_user, _ticket_out)
    total = len(tickets)
    start = (page - 1) * page_size
    items = tickets[start:start + page_size]
    if response is not None:
        response.headers["X-Total-Count"] = str(total)
        response.headers["X-Page"] = str(page)
        response.headers["X-Page-Size"] = str(page_size)
    return APIListResponse.ok(items=items, total=total, page=page, page_size=page_size)


@router.get("/tickets/my-queue/prioritized", response_model=APIListResponse[TicketSalida], summary="Mi cola priorizada por riesgo SLA y valor de negocio")
def my_queue_prioritized(
    page: int = Query(1, ge=1), page_size: int = Query(25, ge=1, le=MAX_TAMANO_DE_PAGINA),
    response: Response = None,
    db: Session = Depends(get_db), current_user: User = Depends(get_current_user),
):
    tickets = my_queue_prioritized_payload(db, current_user, _ticket_out)
    total = len(tickets)
    start = (page - 1) * page_size
    items = tickets[start:start + page_size]
    if response is not None:
        response.headers["X-Total-Count"] = str(total)
        response.headers["X-Page"] = str(page)
        response.headers["X-Page-Size"] = str(page_size)
    return APIListResponse.ok(items=items, total=total, page=page, page_size=page_size)


def _salida_para_el_cliente(client):
    """`ticket_out` para el portal de clientes: los tickets que abrio el sistema
    (plantillas de `textos_del_sistema`, en 8 idiomas) salen en el idioma de la
    ficha del cliente, no en el que se escribieron (16-11-2026)."""
    idioma = getattr(client, "language", None)

    def salida(ticket, **kw):
        return en_idioma(_ticket_out(ticket, **kw), ticket, idioma)
    return salida


@router.get("/tickets/client/my", response_model=APIListResponse[TicketSalida], summary="Mis tickets (cliente)")
def client_my_tickets(
    status: Optional[str] = None,
    page: int = Query(1, ge=1), page_size: int = Query(25, ge=1, le=MAX_TAMANO_DE_PAGINA),
    response: Response = None,
    db: Session = Depends(get_db),
    client=Depends(get_current_portal_client),
):
    items = client_my_tickets_payload(db, client.id, _salida_para_el_cliente(client), status)
    total = len(items)
    items = items[(page - 1) * page_size:(page - 1) * page_size + page_size]
    if response is not None:
        response.headers["X-Total-Count"] = str(total)
        response.headers["X-Page"] = str(page)
        response.headers["X-Page-Size"] = str(page_size)
    return APIListResponse.ok(items=items, total=total, page=page, page_size=page_size)


@router.get("/tickets/client/{ticket_id}", response_model=APIResponse[TicketSalida], summary="Detalle de ticket (cliente portal)")
def get_ticket_client(
    ticket_id: str,
    db: Session = Depends(get_db),
    client=Depends(get_current_portal_client),
):
    return APIResponse.ok(data=client_ticket_detail_payload(db, client.id, ticket_id, _salida_para_el_cliente(client)))


@router.get("/tickets/{ticket_id}", response_model=APIResponse[TicketSalida], summary="Detalle de ticket")
def get_ticket(ticket_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return APIResponse.ok(data=ticket_detail_payload(db, current_user, ticket_id, _ticket_out))


@router.post("/tickets", summary="Crear ticket (agente interno)")
def create_ticket(payload: TicketCreateIn, db: Session = Depends(get_db), current_user: User = Depends(get_current_user),
    # Externos como internos (16-11-2026): tambien el subcontratado, acotado por
    # `acotar_alta_del_externo` (proyecto suyo, sin datos comerciales ajenos).
    _rol: User = Depends(requiere_capacidad("sd.trabajar")),
):
    acotar_alta_del_externo(db, payload, current_user)
    ticket = build_internal_ticket(db, payload, current_user.id)
    _commit_or_rollback(db); db.refresh(ticket)
    return APIResponse.ok(data=_ticket_out(ticket))


@router.post("/tickets/client", summary="Crear ticket desde portal cliente")
def create_ticket_client(
    payload: TicketCreateIn,
    db: Session = Depends(get_db),
    client=Depends(get_current_portal_client),
):
    ticket = build_client_portal_ticket(db, payload, client)
    _commit_or_rollback(db); db.refresh(ticket)
    return APIResponse.ok(data=_ticket_out(ticket))


@router.patch("/tickets/{ticket_id}", summary="Actualizar ticket")
def update_ticket(
    ticket_id: str, payload: TicketUpdateIn,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db), current_user: User = Depends(get_current_user),
):
    ticket = get_scoped_ticket_or_404(db, current_user, ticket_id)
    old_assigned_to = ticket.assigned_to_user_id
    old_support_level = ticket.support_level
    effects = apply_ticket_update(
        db=db, ticket=ticket, ticket_id=ticket_id, payload=payload,
        current_user_id=current_user.id,
        old_assigned_to=old_assigned_to, old_support_level=old_support_level,
        organization_id=getattr(current_user, "organization_id", None),
    )
    _commit_or_rollback(db); db.refresh(ticket)
    # M8 / informe 03: las tareas de fondo trabajan en la empresa del ticket.
    _org_del_ticket = getattr(ticket, "organization_id", None)
    if effects["refresh_profile"]:
        enqueue_profile_refresh(background_tasks, ticket.assigned_to_user_id, org_id=_org_del_ticket)
        # 23-11-2026: historial del nivel 3 y veredicto de la sugerencia de la IA.
        enqueue_cierre_semantico(background_tasks, "ticket", ticket_id, org_id=_org_del_ticket)
    if effects["reassigned"]:
        enqueue_reassign_feedback(background_tasks, ticket_id, "ticket", org_id=_org_del_ticket,
                                  nuevo_user_id=ticket.assigned_to_user_id)
    if effects.get("record_routing_outcome"):
        enqueue_routing_outcome(background_tasks, ticket_id, org_id=_org_del_ticket)
    return APIResponse.ok(data=_ticket_out(ticket))


@router.post("/tickets/{ticket_id}/comments", summary="Añadir comentario")
def add_comment(
    ticket_id: str, payload: CommentIn,
    authorization: Optional[str] = Header(None),
    db: Session = Depends(get_db), current_user: Optional[User] = Depends(get_current_user),
    # Externos como internos (16-11-2026): solo en tickets de su alcance (`scope_ticket_query`).
    _rol: User = Depends(requiere_capacidad("sd.trabajar")),
):
    ticket = get_scoped_ticket_for_comment_or_404(db, current_user, ticket_id)
    comment = add_internal_comment(db, ticket, ticket_id, payload.body, payload.is_public, current_user,
                                   client_text=payload.client_text if payload.is_public else None,
                                   client_language=payload.client_language if payload.is_public else None)
    _commit_or_rollback(db); db.refresh(comment)
    return APIResponse.ok(data={
        "id": comment.id, "body": comment.body, "is_public": comment.is_public, "language": comment.language,
        "author_name": current_user.full_name if current_user else "Cliente",
        "created_at": str(comment.created_at)[:16],
    })


@router.post("/tickets/{ticket_id}/comments/client", summary="Comentario del cliente")
def add_client_comment(
    ticket_id: str, payload: CommentIn,
    db: Session = Depends(get_db),
    client=Depends(get_current_portal_client),
):
    ticket = get_ticket_for_client_comment_or_404(db, ticket_id, client.id)
    comment = add_client_comment_svc(db, ticket, ticket_id, payload.body, client.id)
    _commit_or_rollback(db)
    return APIResponse.ok(data={"id": comment.id, "created_at": str(comment.created_at)[:16]})


class AprobacionIn(BaseModel):
    decision: TextoCodigo = Field(..., pattern="^(approved|rejected)$")
    comment: Optional[str] = Field(None, max_length=4000)


@router.post("/tickets/{ticket_id}/approval", summary="Aprobar o rechazar la petición del catálogo")
def decide_approval(
    ticket_id: str, payload: AprobacionIn,
    db: Session = Depends(get_db), current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("sd.completo")),  # auditoria 2026-11: decide el aprobador, que es un usuario
):
    from app.services.service_desk import catalog_approval_service as aprobacion
    ticket = get_scoped_ticket_or_404(db, current_user, ticket_id)
    a = aprobacion.decidir(db, ticket, current_user, payload.decision, payload.comment)
    _commit_or_rollback(db)
    return APIResponse.ok(data=aprobacion.serializar(a))


@router.get("/approvals/mine", summary="Peticiones del catálogo pendientes de mi aprobación")
def my_pending_approvals(db: Session = Depends(get_db), current_user: User = Depends(get_current_user),
                         _rol: User = Depends(requiere_capacidad("sd.completo"))):
    from app.services.service_desk import catalog_approval_service as aprobacion
    return APIListResponse.ok(items=aprobacion.mis_pendientes(db, current_user))


@router.post("/tickets/{ticket_id}/time-log", summary="Registrar tiempo")
def log_time(ticket_id: str, payload: TimeLogIn, db: Session = Depends(get_db), current_user: User = Depends(get_current_user),
    # Externos como internos (16-11-2026): ticket de su alcance; el paso a partes
    # valida la pertenencia al proyecto (`validate_and_create_imputation`).
    _rol: User = Depends(requiere_capacidad("sd.trabajar")),
):
    ticket = get_scoped_ticket_for_ops_or_404(db, current_user, ticket_id)
    result = add_ticket_time(db, ticket, ticket_id, current_user, payload.minutes, payload.description,
                             payload.unit, billable=payload.billable)
    _commit_or_rollback(db)
    return APIResponse.ok(data=result)


@router.get("/tickets/{ticket_id}/time-logs", response_model=APIListResponse[RegistroDeTiempoDeTicketSalida], summary="Tiempo registrado en el ticket: quién, cuándo y cuánto")
def list_time_logs(ticket_id: str, db: Session = Depends(get_db),
                   current_user: User = Depends(requiere_capacidad("sd.trabajar"))):
    ticket = get_scoped_ticket_for_ops_or_404(db, current_user, ticket_id)
    return APIListResponse.ok(items=list_ticket_time(db, ticket, current_user))


@router.patch("/tickets/{ticket_id}/time-logs/{log_id}", summary="Corregir un apunte de tiempo del ticket")
def edit_time_log(ticket_id: str, log_id: str, payload: TimeLogUpdateIn, db: Session = Depends(get_db),
                  current_user: User = Depends(requiere_capacidad("sd.trabajar"))):
    ticket = get_scoped_ticket_for_ops_or_404(db, current_user, ticket_id)
    cambios = {k: v for k, v in payload.model_dump(exclude_unset=True).items() if v is not None or k == "description"}
    result = update_ticket_time(db, ticket, log_id, current_user, cambios)
    _commit_or_rollback(db)
    return APIResponse.ok(data=result)


@router.delete("/tickets/{ticket_id}/time-logs/{log_id}", summary="Quitar un apunte de tiempo del ticket")
def remove_time_log(ticket_id: str, log_id: str, db: Session = Depends(get_db),
                    current_user: User = Depends(requiere_capacidad("sd.trabajar"))):
    ticket = get_scoped_ticket_for_ops_or_404(db, current_user, ticket_id)
    result = delete_ticket_time(db, ticket, log_id, current_user)
    _commit_or_rollback(db)
    return APIResponse.ok(data=result)


@router.post("/tickets/{ticket_id}/restore-pending", summary="Restaurar información previa al estado pendiente")
def restore_pending(
    ticket_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("sd.trabajar")),  # externos como internos (16-11-2026): ticket de su alcance
):
    ticket = get_scoped_ticket_for_ops_or_404(db, current_user, ticket_id)
    result = restore_pending_snapshot(db, ticket, current_user.id)
    _commit_or_rollback(db)
    return APIResponse.ok(data=result)


@router.post("/tickets/{ticket_id}/escalate", summary="Escalar ticket")
def escalate_ticket(
    ticket_id: str, to_level: str = Query(...), reason: Optional[str] = Query(None),
    db: Session = Depends(get_db), current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("sd.trabajar")),  # externos como internos (16-11-2026): ticket de su alcance
):
    ticket = get_scoped_ticket_for_ops_or_404(db, current_user, ticket_id)
    result = escalate_ticket_level(db, ticket, ticket_id, to_level, reason, current_user.id)
    _commit_or_rollback(db)
    return APIResponse.ok(data=result)


@router.post("/tickets/{ticket_id}/csat", summary="Valoración de satisfacción")
def submit_csat(
    ticket_id: str, payload: CSATIn,
    db: Session = Depends(get_db),
    client=Depends(get_current_portal_client),
):
    result = submit_ticket_csat(db, ticket_id, client.id, payload.score, payload.comment)
    _commit_or_rollback(db)
    return APIResponse.ok(data=result)


@router.get("/tickets/{ticket_id}/links", response_model=APIListResponse[dict], summary="Ver tickets vinculados")
def get_ticket_links(ticket_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return APIListResponse.ok(items=list_ticket_links_payload(db, ticket_id))


@router.post("/tickets/{ticket_id}/links", summary="Vincular tickets")
def link_tickets(ticket_id: str, payload: dict = Body(...), db: Session = Depends(get_db), current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("sd.completo")),  # auditoria 2026-09: excepcion revisada: vincular tickets, reversible
):
    lk = create_ticket_link_record(db, ticket_id, payload, current_user.id)
    _commit_or_rollback(db)
    return APIResponse.ok(data={"ok": True, "link_id": lk.id})


@router.delete("/tickets/{ticket_id}/links/{link_id}", summary="Eliminar vínculo")
def delete_ticket_link(
    ticket_id: str,
    link_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    # Auditoria 2026-09: el unico control era `enforce_abac`, que sin
    # politicas activas no comprueba nada.
    #
    # No se exige gestor a proposito: crear el vinculo (`POST
    # .../links`) esta abierto a cualquier agente y quitarlo es la
    # operacion inversa exacta —se puede volver a crear—, asi que
    # pedir rol de gestion para deshacer lo que uno mismo puede
    # hacer romperia el trabajo diario del service desk. Lo que si
    # hay que impedir es que un subcontratista toque la relacion
    # entre tickets de la organizacion.
    _: User = Depends(requiere_capacidad("sd.completo")),
):
    enforce_abac(db, current_user, "sd_ticket_link", link_id, action="delete")
    delete_ticket_link_svc(db, link_id)
    _commit_or_rollback(db)
    return APIResponse.ok(data={"ok": True})


@router.post("/tickets/{ticket_id}/sla/pause", summary="Pausar SLA")
def pause_sla(ticket_id: str, payload: dict = Body(default={}), db: Session = Depends(get_db), current_user: User = Depends(get_current_user),
    # Externos como internos (16-11-2026). El servicio busca el ticket sin acotar:
    # se exige aqui que este en el alcance de quien llama (404 si no).
    _rol: User = Depends(requiere_capacidad("sd.trabajar")),
):
    get_scoped_ticket_for_ops_or_404(db, current_user, ticket_id)
    result = pause_ticket_sla_from_payload(db, ticket_id, current_user.id, payload)
    _commit_or_rollback(db)
    return APIResponse.ok(data=result)


@router.post("/tickets/{ticket_id}/sla/resume", summary="Reanudar SLA")
def resume_sla(ticket_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("sd.trabajar")),  # externos como internos (16-11-2026): ticket de su alcance
):
    get_scoped_ticket_for_ops_or_404(db, current_user, ticket_id)
    result = resume_ticket_sla(db, ticket_id, current_user.id)
    _commit_or_rollback(db)
    return APIResponse.ok(data=result)


@router.get("/tickets/{ticket_id}/sla/events", response_model=APIListResponse[dict], summary="Historial de eventos SLA")
def get_sla_events(ticket_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return APIListResponse.ok(items=list_sla_events(db, ticket_id))


@router.get("/tickets/{ticket_id}/watchers", response_model=APIListResponse[dict], summary="Ver seguidores del ticket")
def get_watchers(ticket_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return APIListResponse.ok(items=watchers_para(db, current_user, ticket_id))


@router.post("/tickets/{ticket_id}/watch", summary="Seguir ticket", status_code=201)
def watch_ticket(ticket_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user),
    # Externos como internos (16-11-2026): el servicio no acota; se exige aqui.
    _rol: User = Depends(requiere_capacidad("sd.trabajar")),
):
    get_scoped_ticket_for_ops_or_404(db, current_user, ticket_id)
    result = watch_ticket_command(db, ticket_id, current_user.id)
    _commit_or_rollback(db)
    return APIResponse.ok(data=result)


@router.delete("/tickets/{ticket_id}/watch", summary="Dejar de seguir ticket")
def unwatch_ticket(ticket_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("sd.trabajar")),  # externos como internos (16-11-2026): ticket de su alcance
):
    enforce_abac(db, current_user, "sd_ticket", ticket_id, action="delete")
    get_scoped_ticket_for_ops_or_404(db, current_user, ticket_id)
    result = unwatch_ticket_command(db, ticket_id, current_user.id)
    _commit_or_rollback(db)
    return APIResponse.ok(data=result)


@router.post("/tickets/{ticket_id}/merge", summary="Fusionar ticket duplicado en éste")
def merge_ticket(ticket_id: str, payload: MergeIn, db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("sd.gestionar"))):
    result = merge_ticket_command(db, ticket_id, payload.merged_ticket_id, payload.reason, current_user.id)
    _commit_or_rollback(db)
    return APIResponse.ok(data=result)


@router.post("/tickets/{ticket_id}/split", summary="Dividir ticket en ticket hijo")
def split_ticket(ticket_id: str, payload: SplitTicketIn, db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("sd.gestionar"))):
    result = split_ticket_command(db=db, ticket_id=ticket_id, payload=payload, current_user_id=current_user.id)
    _commit_or_rollback(db); db.refresh(result["child"])
    return APIResponse.ok(data={"ok": True, "parent": result["parent"].number, "child": result["child"].number, "child_id": result["child"].id})


@router.post("/tickets/{ticket_id}/ai-suggest", summary="Sugerir respuesta IA para ticket")
def suggest_ticket_response_ai(ticket_id: str, payload: Optional[dict] = Body(default=None), db: Session = Depends(get_db), current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("sd.completo")),  # auditoria 2026-09: trabajo diario: la forma de la ruta manda sobre el fichero
):
    return APIResponse.ok(data=build_ai_ticket_suggestion(db, ticket_id, payload, current_user))


@router.post("/tickets/{ticket_id}/auto-assign", summary="Auto-asignar ticket al agente con menos carga del grupo")
def auto_assign_ticket(ticket_id: str, db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("sd.gestionar"))):
    result = auto_assign_ticket_ml_command(db, ticket_id, current_user.id)
    _commit_or_rollback(db)
    return APIResponse.ok(data=result)


@router.get("/tickets/{ticket_id}/routing-candidates", response_model=APIResponse[dict], summary="Candidatos de asignación ML rankeados por score")
def routing_candidates(
    ticket_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("sd.gestionar")),
):
    """Return ranked agents for this ticket with full score breakdown.

    Requires the ticket to have an assigned_group_id.
    """
    return APIResponse.ok(
        data=candidatos_de_asignacion(db, current_user, ticket_id))


@router.post("/tickets/{ticket_id}/smart-assign", summary="Asignación ML inteligente con explicación")
def smart_assign_ticket(
    ticket_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("sd.gestionar")),
):
    """Assign ticket to the ML-predicted best available agent and return score explanation."""
    result = auto_assign_ticket_ml_command(db, ticket_id, current_user.id)
    _commit_or_rollback(db)
    return APIResponse.ok(data=result)


@router.get("/tickets/{ticket_id}/ai-explain", response_model=APIResponse[dict], summary="Explicación de confianza IA para asignación y auto-resolución")
def explain_ai_decision(ticket_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return APIResponse.ok(
        data=explicacion_de_decision_de_ia(db, current_user, ticket_id))


@router.get("/tickets/{ticket_id}/merges", response_model=APIListResponse[dict], summary="Ver merges de un ticket")
def get_merges(ticket_id: str, db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    return APIListResponse.ok(items=list_ticket_merges_payload(db, ticket_id))


@router.post("/tickets/{ticket_id}/to-kb", summary="Convertir resolución de ticket en artículo KB")
def ticket_to_kb(ticket_id: str, title: str = Query(...), db: Session = Depends(get_db), current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("sd.completo")),  # auditoria 2026-09: excepcion revisada: el agente escribe la base de conocimiento
):
    a = create_kb_from_ticket(db, ticket_id, title, current_user.id)
    _commit_or_rollback(db); db.refresh(a)
    return APIResponse.ok(data={"id": a.id, "number": a.number})
