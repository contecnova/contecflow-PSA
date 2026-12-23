"""
approvals.py — Motor de aprobaciones multi-nivel configurables.

Soporta: timesheets, gastos, change requests, milestones, compras.
Flujo: request → step 1 → step 2 → ... → step N → decision final
"""
from fastapi import APIRouter, Depends, Body, Query, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session
from typing import Optional
import logging

from app.core.periodo import CON_HORA, Periodo, periodo
from app.core.abac_enforce import enforce_abac
from app.db.session import get_db, sesion_de_sistema
from app.core.ratelimit import limiter
from app.core.config import settings
from app.core.deps import get_current_user, requiere_capacidad
from app.models.user import User, UserRole
from app.services.approval_engine import (
    create_approval_request,
    decide_approval_request,
    get_pending_for_user,
    list_workflows,
    create_workflow,
    get_workflow,
    update_workflow,
    delete_workflow,
    add_workflow_step,
    update_workflow_step,
    delete_workflow_step,
    list_approval_requests,
    cancel_approval_request,
    get_financial_audit_entries,
    get_approval_stats,
    process_approval_timeouts,
    list_workflow_templates,
    create_workflow_from_template,
    simulate_workflow,
    validate_workflow,
    publish_workflow,
    clone_workflow_as_version,
    get_workflow_bottlenecks,
    get_approver_load,
    list_approval_groups,
    get_approval_group,
    create_approval_group,
    update_approval_group,
    delete_approval_group,
    serialize_approval_group as _group_out,
    serialize_step as _step_out,
    serialize_workflow as _workflow_out,
    serialize_approval_request as _request_out,
)
from app.schemas.approvals import WorkflowIn, StepIn, ApprovalRequestIn, DecisionIn
from app.services.approval_engine import contador as _contador
from app.core.responses import APIListResponse, APIResponse
from app.schemas.salidas import AuditoriaFinancieraSalida, AusenciaYDelegacionSalida, FlujoDeAprobacionSalida, GrupoDeAprobadoresSalida, PendientesDeMiSalida, SolicitudDeAprobacionSalida, SolicitudPorCorreoSalida
from app.core.codigos_de_error import error_http
from app.core.topes_de_texto import TextoCodigo, TextoId, TextoLargo, TextoToken
from app.services.approval_engine import diagrama, por_correo
from app.services.approval_engine.ausencias import fijar_ausencia
from app.services.approval_engine.detalle import detalle

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/approvals", tags=["approvals"])

_FINANCIAL_ENTITY_TYPES = {
    "timesheet", "expense", "milestone", "purchase", "invoice",
    "contract", "budget", "leave", "deliverable", "proposal",
    "subcontractor", "scope_change", "hire", "price_change",
    "overtime",   # horas extra (18-11-2026): se pagan o van a la bolsa; escalados incluidos
    "supplier_statement",  # estados de cuenta / facturas de proveedor (migración 191)
    "internal_charge",     # cargos internos que exceden el presupuesto de la unidad (rev. 193)
}



# ── CRUD Workflows ─────────────────────────────────────────────────────────────
@router.get("/workflows", response_model=APIListResponse[FlujoDeAprobacionSalida], summary="Listar flujos de aprobación")
def list_workflows_endpoint(
    entity_type: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    items = [_workflow_out(w, include_steps=True) for w in list_workflows(db, entity_type=entity_type)]
    return APIListResponse.ok(items=items, total=len(items))


@router.post("/workflows", summary="Crear flujo de aprobación")
def create_workflow_endpoint(
    payload: WorkflowIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("aprobaciones.administrar")),
):
    w = create_workflow(db, payload.model_dump())
    return APIResponse.ok(data=_workflow_out(w, include_steps=True))


@router.get("/workflow-templates", response_model=APIListResponse[dict], summary="Listar plantillas de flujos")
def list_workflow_templates_endpoint(
    current_user: User = Depends(get_current_user),
):
    items = list_workflow_templates()
    return APIListResponse.ok(items=items, total=len(items))


@router.post("/workflows/from-template", summary="Crear flujo desde plantilla")
def create_workflow_from_template_endpoint(
    payload: dict = Body(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("aprobaciones.administrar")),
):
    template_id = payload.get("template_id")
    name = payload.get("name")
    if not template_id:
        raise error_http(400, "campo_obligatorio", detail="template_id es obligatorio", campo="template_id")
    w = create_workflow_from_template(db, template_id, override_name=name)
    return APIResponse.ok(data=_workflow_out(w, include_steps=True))


@router.get("/workflows/{workflow_id}", response_model=APIResponse[FlujoDeAprobacionSalida], summary="Detalle de flujo")
def get_workflow_endpoint(
    workflow_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    w = get_workflow(db, workflow_id)
    if not w:
        raise error_http(404, "no_encontrado", que="flujo")
    return APIResponse.ok(data=_workflow_out(w, include_steps=True))


@router.get("/workflows/{workflow_id}/diagram", response_model=APIResponse[dict], summary="Diagrama gráfico del flujo (generado de los pasos si no hay)")
def get_workflow_diagram(
    workflow_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("aprobaciones.administrar")),
):
    return APIResponse.ok(data=diagrama.diagrama_de(db, workflow_id))


@router.post("/workflows/{workflow_id}/diagram/check", summary="Validar y compilar un diagrama sin guardarlo")
def check_workflow_diagram(
    workflow_id: str,
    payload: dict = Body(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("aprobaciones.administrar")),
):
    return APIResponse.ok(data=diagrama.comprobar(db, workflow_id, payload))


@router.put("/workflows/{workflow_id}/diagram", summary="Guardar el diagrama (se compila a los pasos del flujo)")
def save_workflow_diagram(
    workflow_id: str,
    payload: dict = Body(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("aprobaciones.administrar")),
):
    return APIResponse.ok(data=diagrama.guardar(db, current_user, workflow_id, payload))


@router.patch("/workflows/{workflow_id}", summary="Actualizar flujo")
def update_workflow_endpoint(
    workflow_id: str,
    payload: dict = Body(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("aprobaciones.administrar")),
):
    w = update_workflow(db, workflow_id, payload)
    if not w:
        raise error_http(404, "no_encontrado", que="flujo")
    return APIResponse.ok(data=_workflow_out(w, include_steps=True))


@router.get("/workflows/{workflow_id}/validate", response_model=APIResponse[dict], summary="Validar flujo")
def validate_workflow_endpoint(
    workflow_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return APIResponse.ok(data=validate_workflow(db, workflow_id))


@router.post("/workflows/{workflow_id}/publish", summary="Publicar flujo")
def publish_workflow_endpoint(
    workflow_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("aprobaciones.administrar")),
):
    w = publish_workflow(db, workflow_id)
    return APIResponse.ok(data=_workflow_out(w, include_steps=True))


@router.post("/workflows/{workflow_id}/clone-version", summary="Clonar flujo como nueva versión")
def clone_workflow_version_endpoint(
    workflow_id: str,
    payload: dict = Body(default={}),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("aprobaciones.administrar")),
):
    suffix = payload.get("suffix")
    w = clone_workflow_as_version(db, workflow_id, suffix=suffix)
    return APIResponse.ok(data=_workflow_out(w, include_steps=True))


@router.post("/simulate", summary="Simular selección y ruta de flujo")
def simulate_workflow_endpoint(
    payload: dict = Body(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("aprobaciones.administrar")),  # auditoria 2026-09: sus hermanas del fichero usan esa guarda
):
    entity_type = payload.get("entity_type")
    context = payload.get("context") or {}
    if not entity_type:
        raise error_http(400, "campo_obligatorio", detail="entity_type es obligatorio", campo="entity_type")
    return APIResponse.ok(data=simulate_workflow(db, entity_type=entity_type, context=context))


@router.delete("/workflows/{workflow_id}", summary="Eliminar flujo")
def delete_workflow_endpoint(
    workflow_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("aprobaciones.administrar")),
):
    enforce_abac(db, current_user, "approval_workflow", workflow_id, action="delete")
    if not delete_workflow(db, workflow_id):
        raise error_http(404, "no_encontrado", que="flujo")
    return APIResponse.ok(data={"ok": True})


# ── CRUD Steps ─────────────────────────────────────────────────────────────────
@router.post("/workflows/{workflow_id}/steps", summary="Añadir paso al flujo")
def add_step(
    workflow_id: str,
    payload: StepIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("aprobaciones.administrar")),
):
    s = add_workflow_step(db, workflow_id, payload.model_dump())
    if not s:
        raise error_http(404, "no_encontrado", que="flujo")
    return APIResponse.ok(data=_step_out(s))


@router.patch("/workflows/{workflow_id}/steps/{step_id}", summary="Actualizar paso")
def update_step(
    workflow_id: str, step_id: str,
    payload: dict = Body(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("aprobaciones.administrar")),
):
    s = update_workflow_step(db, workflow_id, step_id, payload)
    if not s:
        raise error_http(404, "no_encontrado", que="paso_de_aprobacion")
    return APIResponse.ok(data=_step_out(s))


@router.delete("/workflows/{workflow_id}/steps/{step_id}", summary="Eliminar paso")
def delete_step(
    workflow_id: str, step_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("aprobaciones.administrar")),
):
    enforce_abac(db, current_user, "approval_workflow_step", step_id, action="delete")
    if not delete_workflow_step(db, workflow_id, step_id):
        raise error_http(404, "no_encontrado", que="paso_de_aprobacion")
    return APIResponse.ok(data={"ok": True})


# ── Requests ───────────────────────────────────────────────────────────────────
@router.get("/requests", response_model=APIListResponse[SolicitudDeAprobacionSalida], summary="Solicitudes de aprobación — mis pendientes")
def list_requests_endpoint(
    status:      Optional[str] = Query(None),
    entity_type: Optional[str] = Query(None),
    mine:        bool           = Query(True),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # Non-managers can only query their own requests
    if not mine and current_user.role not in (UserRole.admin, UserRole.pm, UserRole.hr):
        raise error_http(403, "solo_gestores", detail="Acceso denegado: solo managers pueden ver todas las solicitudes")
    items = [_request_out(r) for r in list_approval_requests(db, current_user, status=status, entity_type=entity_type, mine=mine)]
    return APIListResponse.ok(items=items, total=len(items))


@router.get("/requests/pending-my-action", response_model=APIListResponse[SolicitudDeAprobacionSalida], summary="Solicitudes que yo debo aprobar ahora")
def pending_my_action(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        pairs = get_pending_for_user(db, current_user)
        result = []
        for req, step in pairs:
            r = _request_out(req)
            r["step_name"] = step.name
            r["step_order"] = step.step_order
            r["step_origin"] = getattr(step, "origen", None)   # rev. 166: paso añadido por una política
            result.append(r)
        _contador.recordar(db, current_user, len(result))
        return APIListResponse.ok(items=result, total=len(result))
    except Exception:
        logger.exception("pending-my-action failed for user_id=%s", getattr(current_user, "id", None))
        return APIListResponse.ok(items=[], total=0)


@router.get("/requests/pending-my-action/count", response_model=APIResponse[PendientesDeMiSalida], summary="Cuántas solicitudes debo aprobar ahora")
def pending_my_action_count(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """El número de la barra superior (PENDIENTE 78): la misma regla que
    `/requests/pending-my-action`, sin descargar la bandeja; en caché por
    empresa y persona (`approval_engine/contador.py`)."""
    try:
        return APIResponse.ok(data={"pending_count": _contador.contar(db, current_user)})
    except Exception:
        logger.exception("pending-my-action/count failed for user_id=%s", getattr(current_user, "id", None))
        return APIResponse.ok(data={"pending_count": 0})


@router.get("/requests/{request_id}/detail", response_model=APIResponse[dict], summary="Ficha de una solicitud: qué se aprueba y su circuito")
def request_detail(
    request_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Datos clave de lo que se aprueba, cada paso con su estado (quién decidió, cuándo y su nota; quién puede
    decidir el actual) y cuánto lleva esperando. Solo para quien la pidió, quien interviene y la dirección
    (`approval_engine/detalle.py`); a los demás, 404."""
    ficha = detalle(db, request_id, current_user)
    if ficha is None:
        raise error_http(404, "no_encontrado", detail="Solicitud no encontrada", que="solicitud")
    return APIResponse.ok(data=ficha)


@router.post("/requests", summary="Crear solicitud de aprobación")
def create_request(
    payload: ApprovalRequestIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    req = create_approval_request(payload, db, current_user)
    return APIResponse.ok(data=_request_out(req))


@router.post("/requests/{request_id}/decide", summary="Aprobar, rechazar o delegar un paso")
def decide_request(
    request_id: str,
    payload: DecisionIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    req = decide_approval_request(
        request_id, payload.decision, payload.note, payload.delegate_to,
        db, current_user,
        attachment_url=getattr(payload, "attachment_url", None),
    )
    return APIResponse.ok(data=_request_out(req))


@router.post("/requests/{request_id}/cancel", summary="Cancelar solicitud")
def cancel_request(
    request_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    cancel_approval_request(db, request_id, current_user)
    return APIResponse.ok(data={"ok": True})


# ── Financial Audit Log ────────────────────────────────────────────────────────
@router.get(
    "/requests/{request_id}/financial-audit", response_model=APIResponse[AuditoriaFinancieraSalida],
    summary="Audit trail inmutable de una solicitud financiera (SOX/ISAE 3402)",
)
def get_financial_audit_log(
    request_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("aprobaciones.gestionar")),
):
    req, entries = get_financial_audit_entries(db, request_id, current_user)
    if not req:
        raise error_http(404, "no_encontrado", detail="Solicitud no encontrada", que="solicitud")
    if req.entity_type not in _FINANCIAL_ENTITY_TYPES:
        raise error_http(
            404, "solicitud_no_financiera",
            detail=f"Esta solicitud es de tipo '{req.entity_type}', que no es una entidad financiera. "
            "El audit log financiero sólo existe para: " + ", ".join(sorted(_FINANCIAL_ENTITY_TYPES)),
        )
    return APIResponse.ok(data={
        "request_id": request_id,
        "entity_type": req.entity_type,
        "entity_id": req.entity_id,
        "entries": [
            {
                "id": e.id,
                "action": e.action,
                "decision": e.decision,
                "actor_user_id": e.actor_user_id,
                "step_order": e.step_order,
                "note": e.note,
                "created_at": str(e.created_at) if e.created_at else None,
            }
            for e in entries
        ],
    })


# ── Timeout job ───────────────────────────────────────────────────────────────
@router.post(
    "/process-timeouts",
    summary="Procesar timeouts de aprobaciones vencidas (job manual/cron)",
)
def run_approval_timeouts(
    db: Session = Depends(get_db),
    _: User = Depends(requiere_capacidad("aprobaciones.administrar")),
):
    """
    Evalúa todas las solicitudes pendientes y aplica la acción configurada
    (escalar, auto-aprobar o rechazar) para los pasos que superaron su timeout.
    En producción lo ejecuta el scheduler periódicamente cada hora.
    """
    result = process_approval_timeouts(db)
    return APIResponse.ok(data=result)


# ── Stats ──────────────────────────────────────────────────────────────────────
@router.get("/stats", response_model=APIResponse[dict], summary="Estadísticas de aprobaciones")
def approval_stats(
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("aprobaciones.gestionar")),
):
    return APIResponse.ok(data=get_approval_stats(db, current_user))


# Periodo libre (16-11-2026): solicitudes y decisiones con instante -> admiten
# hora. `days` (1..365) sigue valiendo como alias.
_PERIODO_APROBACIONES_SERIE = periodo(dias_por_defecto=90, granularidades=CON_HORA, serie=True,
                                      alias_dias=("days",), dias_alias_max=365)
_PERIODO_APROBACIONES = periodo(dias_por_defecto=90, granularidades=CON_HORA, serie=False,
                                alias_dias=("days",), dias_alias_max=365)


@router.get("/analytics/bottlenecks", response_model=APIResponse[dict], summary="Cuellos de botella por flujo/paso")
def approval_bottlenecks(
    workflow_id: Optional[str] = Query(None),
    p: Periodo = Depends(_PERIODO_APROBACIONES_SERIE),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("aprobaciones.gestionar")),
):
    return APIResponse.ok(data=get_workflow_bottlenecks(db, current_user, p, workflow_id=workflow_id))


@router.get("/analytics/approver-load", response_model=APIResponse[dict], summary="Carga de trabajo por aprobador")
def approver_load_endpoint(
    p: Periodo = Depends(_PERIODO_APROBACIONES),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("aprobaciones.gestionar")),
):
    return APIResponse.ok(data=get_approver_load(db, current_user, p))


# ── Approver Groups ──────────────────────────────────────────────────────────────
@router.get("/groups", response_model=APIListResponse[GrupoDeAprobadoresSalida], summary="Listar grupos de aprobadores")
def list_groups(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    items = [_group_out(g) for g in list_approval_groups(db)]
    return APIListResponse.ok(items=items, total=len(items))


@router.post("/groups", summary="Crear grupo de aprobadores")
def create_group(
    payload: dict = Body(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("aprobaciones.administrar")),
):
    g = create_approval_group(
        db,
        name=payload.get("name", "Nuevo grupo"),
        description=payload.get("description"),
        member_ids=payload.get("member_ids", []),
        created_by=current_user.id,
    )
    return APIResponse.ok(data=_group_out(g))


@router.get("/groups/{group_id}", response_model=APIResponse[GrupoDeAprobadoresSalida], summary="Detalle de grupo")
def get_group(
    group_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    g = get_approval_group(db, group_id)
    if not g:
        raise error_http(404, "no_encontrado", que="grupo")
    return APIResponse.ok(data=_group_out(g))


@router.patch("/groups/{group_id}", summary="Actualizar grupo")
def update_group(
    group_id: str,
    payload: dict = Body(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("aprobaciones.administrar")),
):
    g = update_approval_group(
        db, group_id,
        name=payload.get("name"),
        description=payload.get("description"),
        member_ids=payload.get("member_ids"),
    )
    if not g:
        raise error_http(404, "no_encontrado", que="grupo")
    return APIResponse.ok(data=_group_out(g))


@router.delete("/groups/{group_id}", summary="Eliminar grupo")
def delete_group(
    group_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("aprobaciones.administrar")),
):
    enforce_abac(db, current_user, "approval_group", group_id, action="delete")
    if not delete_approval_group(db, group_id):
        raise error_http(404, "no_encontrado", que="grupo")
    return APIResponse.ok(data={"ok": True})



# ── Revision 2026-11: decidir desde el enlace del correo (sin sesión) ────────

class DecisionPorCorreoIn(BaseModel):
    token: TextoToken
    decision: TextoCodigo
    note: Optional[TextoLargo] = None


@router.get("/email-decision", response_model=APIResponse[SolicitudPorCorreoSalida], summary="Resumen de la solicitud del enlace del correo (público)")
def email_decision_summary(token: str, db: Session = Depends(sesion_de_sistema("aprobación por correo: token firmado"))):
    return APIResponse.ok(data=por_correo.resumen(db, token))


@router.post("/email-decision", summary="Aprobar o rechazar con el enlace del correo (público)")
@limiter.limit(settings.RATE_LIMIT_ESCRITURA_SENSIBLE)
def email_decision(request: Request, payload: DecisionPorCorreoIn, db: Session = Depends(sesion_de_sistema("aprobación por correo: token firmado"))):
    return APIResponse.ok(data=por_correo.decidir(db, payload.token, payload.decision, payload.note))



# ── Revision 2026-11: fuera de la oficina ────────────────────────────────────

class FueraDeLaOficinaIn(BaseModel):
    delegate_id: Optional[TextoId] = None
    away_from: Optional[TextoCodigo] = None
    away_until: Optional[TextoCodigo] = None


@router.get("/out-of-office", response_model=APIResponse[AusenciaYDelegacionSalida], summary="Mi ausencia y a quién delego las aprobaciones")
def get_out_of_office(current_user: User = Depends(get_current_user)):
    return APIResponse.ok(data={
        "delegate_id": current_user.away_delegate_id,
        "away_from": current_user.away_from.isoformat() if current_user.away_from else None,
        "away_until": current_user.away_until.isoformat() if current_user.away_until else None,
    })


@router.put("/out-of-office", summary="Fijar o quitar mi ausencia")
def put_out_of_office(payload: FueraDeLaOficinaIn, db: Session = Depends(get_db),
                      current_user: User = Depends(get_current_user)):
    return APIResponse.ok(data=fijar_ausencia(db, current_user, payload.delegate_id,
                                              payload.away_from, payload.away_until))
