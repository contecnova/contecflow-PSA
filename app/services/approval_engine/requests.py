"""approval_engine.requests — extracted from the former 1827-LOC god-file."""

from __future__ import annotations
import json
import uuid
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy.orm import Session, joinedload
from app.models.user import User
from app.models.billing_reports import ApprovalRequest
from app.models.billing_reports import ApprovalWorkflow
from app.models.billing_reports import ApprovalDecision
from app.core.errores import ErrorDeDominio
from app.db.session import is_postgres


from app.services.approval_engine._base import _apply_entity_final_decision, _is_authorized, _notify_requester_approved, _record_sod_violation, log_financial_approval_event, logger, notify_approver, scope_request_query
from app.models.user import UserRole
from app.core.codigos_de_error import error
from app.models.billing_reports import ApprovalGroup, ApprovalRequestStep
from app.schemas.approvals import parse_auto_approval_rules
from app.services.flujos_comunes import condiciones as C
from app.services.politicas.motor import condicion_de_rama, ejecutar_avisos

def create_approval_request(payload, db: Session, current_user: User, confirmar: bool = True,
                            politicas: Optional[dict] = None, de_confianza: bool = False) -> dict:
    """
    `de_confianza` (auditoría 22-11-2026, C1): el `context` lo ha construido el
    SERVIDOR (un dominio al enviar su entidad, una automatización, MCP). Sin
    él —la API pública `POST /approvals/requests`— el contexto del cliente NO
    decide nada: flujo, auto-aprobación y condiciones de paso se evalúan con
    los datos de la entidad real (`fuentes.contexto_de_entidad`), y lo que
    mandó el cliente se guarda en `contexto["_cliente"]` solo para informar.
    El flujo pedido por id tiene que ser activo, del mismo tipo y de la empresa.

    `politicas` (tarea #26): el resultado combinado del motor de políticas
    (`app.services.politicas.evaluar(...)["resultado"]`). Si dice
    `auto_approve`, la solicitud nace aprobada; si pide niveles o pasos, se
    añaden a ESTA solicitud (`pasos.anadir_por_politicas`); sus `notify` se
    envían al abrirla. Un `block` no llega aquí: lo para el dominio antes.

    payload must have: workflow_id (optional), entity_type, entity_id, entity_summary (optional)
    Returns serialised ApprovalRequest dict (caller should use _request_out).
    Raises HTTPException if no workflow found.

    `confirmar=False` (revisión 2026-11): la abre una automatización dentro de
    su propia transacción; se hace flush y quien llama confirma.
    """

    org_id = getattr(current_user, "organization_id", None)
    ctx_reglas, contexto_guardado = _contextos(db, payload, org_id, de_confianza)
    # Lo que se evalúa (auto-aprobación, condiciones de paso) es SIEMPRE ctx_reglas.
    payload_reglas = _ContextoDeReglas(ctx_reglas)
    wf, wf_id = _flujo_de_la_solicitud(db, payload, current_user, ctx_reglas, politicas, de_confianza)

    if politicas and politicas.get("decision") == "block":
        motivo = "; ".join(b.get("mensaje") or "" for b in politicas.get("bloqueos") or [])
        raise error(422, "bloqueado_por_politica", detail=motivo or "Lo impide una política", motivo=motivo)
    contexto_json = None
    if contexto_guardado:
        contexto_json = json.dumps(contexto_guardado, ensure_ascii=False, default=str)

    # ── Auto-aprobación: comprobar reglas antes de crear la solicitud ──────────
    # Rev. 166 (#27): si las políticas piden niveles o pasos, la auto-aprobación
    # del flujo no los salta.
    exige_mas = bool(politicas and (politicas.get("niveles") or politicas.get("pasos")))
    auto_result = None if (wf is None or exige_mas) else _check_auto_approval(wf, payload_reglas)
    if not auto_result and politicas and politicas.get("decision") == "auto_approve":
        auto_result = "política de " + str(payload.entity_type)
    if auto_result:
        return _crear_auto_aprobada(db, payload, current_user, wf_id, contexto_json, auto_result, confirmar)

    req = ApprovalRequest(
        id=str(uuid.uuid4()),
        workflow_id=wf_id,
        entity_type=payload.entity_type,
        entity_id=payload.entity_id,
        entity_summary=getattr(payload, 'entity_summary', None),
        requested_by=current_user.id,
        current_step=1,
        status="pending",
        step_started_at=datetime.now(timezone.utc),
        contexto=contexto_json,
    )
    db.add(req)
    db.flush()
    log_financial_approval_event(
        db=db,
        request_id=req.id,
        entity_type=req.entity_type,
        entity_id=req.entity_id,
        action="requested",
        actor_user_id=current_user.id,
        step_order=1,
        note=getattr(payload, 'entity_summary', None),
    )
    _abrir_primera_etapa(db, req, wf, politicas, current_user)
    _confirmar_o_volcar(db, req, confirmar)
    # import tardío: los tests sustituyen `emit`
    from app.core.events import emit, EventType
    emit(db, EventType.APPROVAL_REQUESTED,
         {"entity_type": req.entity_type, "entity_id": req.entity_id,
          "summary": req.entity_summary, "workflow_id": req.workflow_id},
         resource_type="approval_request", resource_id=req.id)
    return req


def _contextos(db: Session, payload, org_id, de_confianza: bool) -> tuple[dict, Optional[dict]]:
    """(contexto con el que se evalúan las reglas, contexto que se guarda en la solicitud).

    De confianza, el del servidor que llama; si no, el de la entidad real, y el del cliente solo
    se guarda en `_cliente` para informar."""
    contexto_cliente = payload.context if isinstance(getattr(payload, "context", None), dict) else {}
    if de_confianza:
        return dict(contexto_cliente), contexto_cliente or None
    # import tardío: ciclo con app.services.approval_engine.fuentes
    from app.services.approval_engine.fuentes import contexto_de_entidad
    servidor = contexto_de_entidad(db, payload.entity_type, payload.entity_id, org_id)
    if servidor is None:
        raise error(404, "no_encontrado", que="entidad")
    contexto_guardado = {**servidor, "_cliente": contexto_cliente} if contexto_cliente else dict(servidor)
    return dict(servidor), contexto_guardado


def _flujo_de_la_solicitud(db: Session, payload, current_user: User, ctx_reglas: dict,
                           politicas: Optional[dict], de_confianza: bool):
    """(flujo, id del flujo): el pedido por id o el que eligen las condiciones del tipo."""
    wf_id = payload.workflow_id
    if wf_id:
        return _flujo_pedido(db, payload, wf_id, getattr(current_user, "organization_id", None), de_confianza), wf_id
    # import tardío: ciclo con app.services.approval_engine._base
    from app.services.approval_engine._base import elegir_flujo
    contexto = dict(ctx_reglas)
    contexto.setdefault("category", getattr(payload, "category", None))
    # El departamento de quien pide, para las condiciones por departamento.
    contexto.setdefault("department", getattr(current_user, "department", None))
    wf = elegir_flujo(db, payload.entity_type, contexto)
    # Rev. 166 (#27): sin flujo, una solicitud vale si las políticas piden
    # niveles o pasos (la solicitud lleva solo esos pasos).
    if not wf and not (politicas and (politicas.get("niveles") or politicas.get("pasos"))):
        raise error(404, "sin_flujo_aprobacion", detail=f"No hay flujo de aprobación configurado para '{payload.entity_type}'", entidad=payload.entity_type)
    return wf, wf.id if wf else None


def _flujo_pedido(db: Session, payload, wf_id: str, org_id, de_confianza: bool):
    q = db.query(ApprovalWorkflow).filter(ApprovalWorkflow.id == wf_id)
    if not de_confianza:
        # C1: el flujo lo elige el cliente; solo uno activo, de ese tipo y de su empresa.
        q = q.filter(ApprovalWorkflow.entity_type == payload.entity_type,
                     ApprovalWorkflow.is_active.is_(True))
        if org_id:
            q = q.filter(ApprovalWorkflow.organization_id == org_id)
    wf = q.first()
    if not wf:
        raise error(404, "no_encontrado", detail="Flujo no encontrado", que="flujo")
    return wf


def _confirmar_o_volcar(db: Session, req, confirmar: bool) -> None:
    """`confirmar=False`: quien llama confirma en su propia transacción; aquí solo se hace flush."""
    if confirmar:
        db.commit()
        db.refresh(req)
    else:
        db.flush()


def _crear_auto_aprobada(db: Session, payload, current_user: User, wf_id, contexto_json,
                         auto_result: str, confirmar: bool):
    """La solicitud nace aprobada (regla del flujo o política) y se aplica a su entidad."""
    req = ApprovalRequest(
        id=str(uuid.uuid4()),
        workflow_id=wf_id,
        entity_type=payload.entity_type,
        entity_id=payload.entity_id,
        entity_summary=getattr(payload, 'entity_summary', None),
        requested_by=current_user.id,
        current_step=1,
        status="approved",
        final_decision="approved",
        final_note=f"Auto-aprobado por regla: {auto_result}",
        completed_at=datetime.now(timezone.utc),
        step_started_at=datetime.now(timezone.utc),
        contexto=contexto_json,
    )
    db.add(req)
    db.flush()
    log_financial_approval_event(
        db=db, request_id=req.id, entity_type=req.entity_type,
        entity_id=req.entity_id, action="approved", decision="approved",
        actor_user_id=current_user.id, step_order=0,
        note=req.final_note,
    )
    _apply_entity_final_decision(req, "approved", current_user, db)
    _confirmar_o_volcar(db, req, confirmar)
    return req


def _abrir_primera_etapa(db: Session, req, wf, politicas: Optional[dict], current_user: User) -> None:
    """Pasos de las políticas, sus avisos y la primera etapa con algo que decidir."""
    # import tardío: ciclo con app.services.approval_engine
    from app.services.approval_engine import pasos as _pasos
    if politicas:
        _pasos.anadir_por_politicas(db, req, politicas)
        ejecutar_avisos(db, politicas, req.requested_by, "approval_request", req.id,
                        req.entity_summary or req.entity_id, req.organization_id)
    todos = _pasos.pasos_de(db, req, wf)
    # Rev. 165: la primera etapa con algo que decidir (las de «informar» se
    # avisan y se pasan). Un flujo SOLO de pasos informativos se aprueba al
    # informar. Sin ninguna etapa activa, como antes: espera en el primer paso.
    if _pasos.avanzar(db, req, todos, 0):
        return
    decidir = [s for s in todos if not _pasos.es_informativo(s)]
    if todos and not decidir:
        req.status = req.final_decision = "approved"
        req.final_note = "Solo pasos informativos"
        req.completed_at = datetime.now(timezone.utc)
        _apply_entity_final_decision(req, "approved", current_user, db)
        return
    first_step = _first_active_step(decidir, req)
    if first_step:
        req.current_step = first_step.step_order
        notify_approver(req, first_step, db)


def _bloquear_solicitud(request_id: str, db: Session) -> None:
    """Bloquea la fila de la solicitud: quien decide después espera y ve el estado ya decidido.

    PENDIENTE 174 (25-12-2026): dos decisiones a la vez se aceptaban las dos (solicitud rechazada y factura emitida).
    Va en una consulta aparte, antes de leer los votos: leídos en la misma, serían los de antes de la espera."""
    if is_postgres():
        db.query(ApprovalRequest.id).filter(ApprovalRequest.id == request_id).with_for_update().first()

def _load_request_and_workflow_for_decision(
    request_id: str, db: Session, current_user: User
):
    """Load request, workflow and current step for a decision, raising HTTPException on errors."""
    _bloquear_solicitud(request_id, db)
    req = db.query(ApprovalRequest).options(
        joinedload(ApprovalRequest.decisions)
    )
    req = scope_request_query(req, db, current_user).filter(
        ApprovalRequest.id == request_id
    ).populate_existing().first()
    if not req:
        raise ErrorDeDominio(404)
    if req.status != "pending":
        raise error(400, "solicitud_ya_en_estado", detail=f"La solicitud ya está en estado '{req.status}'", estado=req.status)

    wf = db.query(ApprovalWorkflow).options(
        joinedload(ApprovalWorkflow.steps)
    ).filter(ApprovalWorkflow.id == req.workflow_id).first() if req.workflow_id else None
    if not wf and req.workflow_id:
        raise error(404, "no_encontrado", detail="Flujo no encontrado", que="flujo")

    # import tardío: ciclo con app.services.approval_engine.pasos
    from app.services.approval_engine.pasos import pasos_de
    steps = pasos_de(db, req, wf)
    step = next((s for s in steps if s.step_order == req.current_step), None)
    if not step:
        raise error(400, "no_encontrado", detail="No se encontró el paso actual del flujo de aprobación", que="paso_de_aprobacion")
    return req, wf, steps, step

def _validate_decision_authorization(
    req, step, decision: str, attachment_url: Optional[str], current_user: User, db: Session
) -> None:
    """Apply authorization / SoD / attachment / double-vote validations."""
    if not _is_authorized(step, current_user, req.requested_by, db, req=req):
        raise error(403, "sin_permiso_aprobar_paso")

    if req.requested_by == current_user.id:
        _record_sod_violation(req, current_user, db)
        raise error(403, "sod_no_puedes_aprobar_lo_tuyo", detail="SoD: el solicitante no puede aprobar su propia solicitud (Segregación de Funciones — crear ≠ aprobar)")

    if step.requires_attachment and decision in ("approved", "rejected") and not attachment_url:
        raise error(400, "paso_requiere_documento")

    existing_vote = next(
        (d for d in (req.decisions or [])
         if d.step_order == req.current_step and d.approver_id == current_user.id
         # Auditoria 2026-11: la fila «delegated» del escalado por caducidad
         # registra a quien se pasa el paso; no es un voto suyo.
         and d.decision != "delegated"),
        None
    )
    if existing_vote:
        raise error(400, "voto_ya_emitido")

def _record_decision_row(
    req, decision: str, note: Optional[str], delegate_to: Optional[str],
    attachment_url: Optional[str], current_user: User, db: Session, step_ref: Optional[str] = None,
) -> None:
    """Persist the ApprovalDecision row and the audit log entry."""
    db.add(ApprovalDecision(
        id=str(uuid.uuid4()),
        request_id=req.id,
        step_order=req.current_step,
        approver_id=current_user.id,
        decision=decision,
        note=note,
        attachment_url=attachment_url,
        delegate_to=delegate_to if decision == "delegated" else None,
        step_ref=step_ref,
    ))
    db.flush()
    log_financial_approval_event(
        db=db,
        request_id=req.id,
        entity_type=req.entity_type,
        entity_id=req.entity_id,
        action=decision,
        decision=decision,
        actor_user_id=current_user.id,
        step_order=req.current_step,
        note=note,
        metadata_=f"delegate_to={delegate_to}" if decision == "delegated" else None,
    )
    db.refresh(req)

def _apply_rejected_decision(req, note: Optional[str], current_user: User, db: Session) -> None:
    req.status = "rejected"
    req.final_decision = "rejected"
    req.final_note = note
    req.completed_at = datetime.now(timezone.utc)
    _apply_entity_final_decision(req, "rejected", current_user, db)

def _apply_delegated_decision(
    req, steps, note: Optional[str], delegate_to: Optional[str], db: Session
) -> None:
    if not delegate_to:
        raise error(400, "campo_obligatorio", detail="Debes indicar delegate_to para delegar la aprobación", campo="delegate_to")
    req.final_note = f"Delegado a {delegate_to} ({note or 'sin nota'})"
    db.commit()
    notify_approver(
        req,
        next((s for s in steps if s.step_order == req.current_step), None),
        db,
        explicit_user_id=delegate_to,
    )

def _quorum_satisfied(req, step) -> bool:
    """Return True if the parallel-quorum requirement of `step` is met by current votes."""
    if not step.parallel_quorum:
        return True
    step_approvals = [
        d for d in (req.decisions or [])
        if d.step_order == req.current_step and d.decision == "approved"
    ]
    required = step.required_approvals or 1
    return len(step_approvals) >= required

def _apply_approved_decision(
    req, wf, steps, step, current_user: User, db: Session
) -> bool:
    """Apply an approved decision. Returns True if the workflow stayed on the current
    step (waiting for more quorum votes) and the caller should return early.

    Rev. 165: la etapa termina cuando TODAS sus ramas activas tienen su quórum
    (una etapa de un solo paso es el caso de siempre); después `avanzar`
    lleva a la siguiente etapa con algo que decidir, informando por el camino.
    """
    # import tardío: ciclo con app.services.approval_engine
    from app.services.approval_engine import pasos as _pasos
    if not _pasos.etapa_completa(req, _pasos.etapa(steps, req.current_step)):
        db.commit()
        db.refresh(req)
        return True

    if _pasos.avanzar(db, req, steps, req.current_step):
        db.commit()
    else:
        req.status = "approved"
        req.final_decision = "approved"
        req.completed_at = datetime.now(timezone.utc)
        db.commit()
        _notify_requester_approved(req, db)
        _apply_entity_final_decision(req, "approved", current_user, db)
        if wf is not None and wf.chain_on_approval_workflow_id:
            _trigger_chained_workflow(req, wf.chain_on_approval_workflow_id, current_user, db)
    return False

def _emit_decision_event(req, decision: str, note: Optional[str], current_user: User, db: Session) -> None:
    # import tardío: los tests sustituyen `emit`
    from app.core.events import emit, EventType
    event_type = (
        EventType.APPROVAL_APPROVED if req.final_decision == "approved"
        else EventType.APPROVAL_REJECTED if req.final_decision == "rejected"
        else EventType.APPROVAL_REQUESTED
    )
    emit(db, event_type,
         {"entity_type": req.entity_type, "entity_id": req.entity_id,
          "summary": req.entity_summary, "decision": decision, "note": note},
         resource_type="approval_request", resource_id=req.id,
         actor=current_user)

def decide_approval_request(
    request_id: str,
    decision: str,
    note: Optional[str],
    delegate_to: Optional[str],
    db: Session,
    current_user: User,
    attachment_url: Optional[str] = None,
):
    """
    Apply an approval decision (approved | rejected | delegated).
    Returns the updated ApprovalRequest ORM object.
    Raises HTTPException on validation failures.
    """
    req, wf, steps, step = _load_request_and_workflow_for_decision(request_id, db, current_user)
    # Rev. 165: en una etapa en paralelo, la rama que decide este usuario.
    # import tardío: ciclo con app.services.approval_engine
    from app.services.approval_engine import pasos as _pasos
    step = _pasos.rama_para(req, _pasos.etapa(steps, req.current_step), current_user, db) or step
    _validate_decision_authorization(req, step, decision, attachment_url, current_user, db)
    # import tardío: ciclo con app.services.approval_engine
    from app.services.approval_engine import fuentes
    fuentes.comprobar_antes(req, decision, db, current_user)
    _record_decision_row(req, decision, note, delegate_to, attachment_url, current_user, db, step_ref=step.id)

    if decision == "rejected":
        _apply_rejected_decision(req, note, current_user, db)
    elif decision == "delegated":
        _apply_delegated_decision(req, steps, note, delegate_to, db)
    elif decision == "approved":
        early_return = _apply_approved_decision(req, wf, steps, step, current_user, db)
        if early_return:
            return req

    db.commit()
    db.refresh(req)
    _emit_decision_event(req, decision, note, current_user, db)
    return req

def _precarga_de_la_bandeja(db: Session, pending: list, pasos: list) -> dict:
    """PENDIENTE 78 (13-12-2026): el responsable de cada solicitante y los grupos
    aprobadores de los pasos, leídos una vez para toda la bandeja (antes, una
    consulta por solicitud y paso: 1.154 para 365 solicitudes)."""
    ids_de_grupo = {s.approver_group_id for s in pasos if getattr(s, "approver_group_id", None)}
    grupos = ({g.id: g for g in db.query(ApprovalGroup).filter(ApprovalGroup.id.in_(ids_de_grupo)).all()}
              if ids_de_grupo else {})
    return {"responsables": {r.requested_by: r.requester.manager_id for r in pending if r.requester is not None},
            "grupos": grupos}


def get_pending_for_user(db: Session, current_user: User, entity_type: Optional[str] = None) -> list:
    """Return all pending ApprovalRequests where the current user is the step approver.

    `entity_type` (PENDIENTE 79): solo las de ese tipo, filtradas en la consulta (la bandeja de ausencias leía las
    1.108 pendientes de la demo ×10 con sus decisiones y pasos para quedarse con las `leave`)."""

    pending_q = db.query(ApprovalRequest).filter(
        ApprovalRequest.status == "pending"
    ).options(
        joinedload(ApprovalRequest.requester),
        joinedload(ApprovalRequest.decisions),
    )
    if entity_type:
        pending_q = pending_q.filter(ApprovalRequest.entity_type == entity_type)
    pending = scope_request_query(pending_q, db, current_user).all()
    if not pending:
        return []

    wf_ids = list({req.workflow_id for req in pending if req.workflow_id})
    workflows = {
        wf.id: wf
        for wf in db.query(ApprovalWorkflow).options(
            joinedload(ApprovalWorkflow.steps)
        ).filter(ApprovalWorkflow.id.in_(wf_ids)).all()
    }

    # Rev. 165: los pasos que el motor de políticas añadió, en UNA consulta.
    # import tardío: ciclo con app.services.approval_engine
    from app.services.approval_engine import pasos as _pasos
    propios: dict = {}
    for s in db.query(ApprovalRequestStep).filter(
            ApprovalRequestStep.request_id.in_([r.id for r in pending])).all():
        propios.setdefault(s.request_id, []).append(s)

    # import tardío: ciclo con app.services.approval_engine._base
    from app.services.approval_engine._base import PRECARGA
    pasos_todos = [s for wf in workflows.values() for s in wf.steps] + [s for l in propios.values() for s in l]
    db.info[PRECARGA] = _precarga_de_la_bandeja(db, pending, pasos_todos)
    try:
        result = []
        for req in pending:
            wf = workflows.get(req.workflow_id)
            if not wf and req.workflow_id:
                continue
            # Rev. 166: una solicitud sin flujo lleva solo los pasos de las políticas.
            todos = sorted(list(wf.steps if wf else []) + propios.get(req.id, []), key=lambda s: (s.step_order, str(s.id)))
            rama = _pasos.rama_para(req, _pasos.etapa(todos, req.current_step), current_user, db)
            if rama is not None:
                result.append((req, rama))
    finally:
        db.info.pop(PRECARGA, None)

    return result

def list_approval_requests(
    db: Session,
    current_user: User,
    status: Optional[str] = None,
    entity_type: Optional[str] = None,
    mine: bool = True,
):
    q = db.query(ApprovalRequest).options(
        joinedload(ApprovalRequest.requester),
        joinedload(ApprovalRequest.decisions),
    )
    q = scope_request_query(q, db, current_user)
    if status:
        q = q.filter(ApprovalRequest.status == status)
    if entity_type:
        q = q.filter(ApprovalRequest.entity_type == entity_type)
    if mine:
        q = q.filter(ApprovalRequest.requested_by == current_user.id)
    return q.order_by(ApprovalRequest.created_at.desc()).limit(100).all()

def cancel_approval_request(db: Session, request_id: str, current_user: User):
    _bloquear_solicitud(request_id, db)
    req = scope_request_query(
        db.query(ApprovalRequest), db, current_user
    ).filter(ApprovalRequest.id == request_id).populate_existing().first()
    if not req:
        raise ErrorDeDominio(404)
    if req.requested_by != current_user.id and current_user.role not in (UserRole.admin, UserRole.pm):
        raise ErrorDeDominio(403)
    if req.status != "pending":   # PENDIENTE 217: una ya decidida es evidencia; no se cancela
        raise error(400, "solicitud_ya_en_estado", estado=req.status)
    req.status = "cancelled"
    req.completed_at = datetime.now(timezone.utc)
    log_financial_approval_event(
        db=db,
        request_id=req.id,
        entity_type=req.entity_type,
        entity_id=req.entity_id,
        action="cancelled",
        actor_user_id=current_user.id,
        step_order=req.current_step,
    )
    db.commit()
    # import tardío: los tests sustituyen `emit`
    from app.core.events import emit, EventType
    emit(db, EventType.APPROVAL_REJECTED,
         {"entity_type": req.entity_type, "entity_id": req.entity_id,
          "summary": req.entity_summary, "action": "cancelled"},
         resource_type="approval_request", resource_id=req.id,
         actor=current_user)
    return req

# ── Condiciones de aprobacion ────────────────────────────────────────────────
#
# Auditoria 2026-08 (hallazgo 18). `_check_auto_approval` era complejidad 18 y
# decide si una solicitud se aprueba SIN REVISION HUMANA. No tenia un solo test.
#
# Las MISMAS cuatro condiciones estaban escritas dos veces —aqui y en
# `_step_condition_met`— con manejo de error OPUESTO, y esa asimetria es
# correcta y deliberada. Las dos fallan hacia «hace falta aprobacion humana»:
#
#   · en la auto-aprobacion, un importe que no se puede leer hace que la regla
#     NO aplique, asi que no se auto-aprueba;
#   · en la condicion de un paso, un importe que no se puede leer deja el paso
#     ACTIVO, asi que se exige la aprobacion de ese paso.
#
# Ahora la tabla es una y el sentido del fallo es un parametro con nombre
# (`si_no_se_puede_evaluar`), para que la asimetria se vea en la llamada en vez
# de estar escondida en dos copias.

# Paso 2 de FLUJOS_EN_BPM (P2, 30-11-2026): las condiciones (`amount_lt` y `amount_gt`
# estrictas —un importe igual al umbral no cumple ninguna—, `department` y `category` por
# igualdad exacta) se leen con el adaptador del lenguaje común
# (`flujos_comunes.condiciones.desde_aprobacion`). Un importe que falta o no se lee deja la
# condición INDETERMINADA y `si_no_se_puede_evaluar` decide hacia dónde falla.


def _condiciones_cumplidas(
    conds: dict, ctx: dict, *, si_no_se_puede_evaluar: bool, donde: str
) -> bool:
    """Evalua las condiciones presentes en `conds` contra el contexto `ctx`.

    Solo se evaluan las claves que estan en `conds`: una condicion ausente no
    restringe nada. `si_no_se_puede_evaluar` dice que significa un importe
    ilegible —ver la nota de cabecera—. Una condicion que falla manda sobre
    una que no se pudo evaluar (logica de tres valores del lenguaje comun).
    """
    resultado, traza = C.evaluar(C.desde_aprobacion(conds, disparo=False), ctx or {})
    if resultado is None:
        logger.debug("%s: no se pudo evaluar con ctx=%r (%s)", donde, ctx,
                     [p.get("nota") for p in traza if p.get("nota")])
        return si_no_se_puede_evaluar
    return resultado

class _ContextoDeReglas:
    """Lo único que `_check_auto_approval` lee de la solicitud: su contexto (C1)."""

    def __init__(self, context: dict):
        self.context = context


def _check_auto_approval(wf, payload) -> Optional[str]:
    """Return rule label if auto-approval applies, else None.

    Decide si se salta la revision humana, asi que todo lo dudoso cuenta como
    «no aplica»: sin reglas, con reglas ilegibles o con una regla SIN
    condiciones, se devuelve None y la solicitud sigue el flujo normal. Lo
    ultimo importa: una regla vacia auto-aprobaria todo, y aqui no aprueba nada.
    """
    if not wf.auto_approval_rules:
        return None
    # Audit #61: validate via Pydantic with BC fallback. Historic rows that
    # don't match the schema are returned as raw dicts so the engine keeps
    # working while the data is migrated.
    rules = parse_auto_approval_rules(wf.auto_approval_rules)
    if not rules:
        return None

    # `payload.context` es un campo declarado del esquema, asi que el
    # `hasattr` que habia aqui siempre era verdadero: octava instancia del
    # patron de acceso tolerante que la auditoria viene retirando. El
    # `isinstance` es el control que de verdad hace falta — un contexto que no
    # sea un diccionario se trata como vacio.
    ctx = payload.context if isinstance(payload.context, dict) else {}

    for rule in rules:
        if rule.get("action") != "auto_approve":
            continue
        conds = rule.get("conditions", {})
        if not conds:
            continue
        if _condiciones_cumplidas(
            conds, ctx, si_no_se_puede_evaluar=False, donde="auto_approve"
        ):
            return rule.get("label", "auto-rule")
    return None


def _first_active_step(steps, req):
    """Return first step whose condition is met (or first step if no conditions)."""
    ordered = sorted(steps, key=lambda s: s.step_order)
    for s in ordered:
        if not s.is_optional and _step_condition_met(s, req):
            return s
    return ordered[0] if ordered else None

def _step_condition_met(step, req) -> bool:
    """Evaluate step.step_condition JSON against the request context.

    Todo lo dudoso cuenta como «el paso esta activo», que es el sentido seguro:
    un paso activo exige aprobacion. Sin condicion, con condicion ilegible o con
    un importe que no se puede leer, se devuelve True.

    Es el sentido OPUESTO al de la auto-aprobacion, y es correcto: alli lo
    dudoso significa «no auto-aprobar». Las dos fallan hacia pedir una firma
    humana. Ver la nota de `_condiciones_cumplidas`.
    """
    if not step.step_condition:
        return True
    try:
        cond = json.loads(step.step_condition)
    except Exception:
        logger.warning(
            "Failed to parse approval step_condition for step=%s",
            getattr(step, "id", None), exc_info=True,
        )
        return True
    if isinstance(cond, dict) and "arbol" in cond:
        # Rev. 165: rama del diseñador gráfico, con el catálogo del dominio.
        return condicion_de_rama(cond, req)
    ctx = {}
    try:
        ctx = json.loads(getattr(req, "contexto", None) or req.entity_summary or "{}")
    except Exception:  # motivo: resumen no JSON: se muestra tal cual
        logger.debug(
            "Approval request entity_summary not JSON for req=%s",
            getattr(req, "id", None), exc_info=True,
        )
    return _condiciones_cumplidas(
        cond, ctx,
        si_no_se_puede_evaluar=True,
        donde=f"step_condition step={getattr(step, 'id', None)}",
    )


def _trigger_chained_workflow(req, chain_wf_id: str, actor, db: Session) -> None:
    """Create a new approval request for the chained workflow."""
    try:
        chain_wf = db.query(ApprovalWorkflow).filter(ApprovalWorkflow.id == chain_wf_id).first()
        if not chain_wf or not chain_wf.is_active:
            return
        chained = ApprovalRequest(
            id=str(uuid.uuid4()),
            workflow_id=chain_wf_id,
            entity_type=req.entity_type,
            entity_id=req.entity_id,
            # Sin ids a la vista (30-11-2026): el flujo de origen por su nombre, no por el id.
            entity_summary=f"[{getattr(db.query(ApprovalWorkflow.name).filter(ApprovalWorkflow.id == req.workflow_id).first(), 'name', None) or '…'} →] {req.entity_summary or ''}",
            requested_by=req.requested_by,
            current_step=1,
            status="pending",
            step_started_at=datetime.now(timezone.utc),
        )
        chained.contexto = getattr(req, "contexto", None)
        db.add(chained)
        db.flush()
        from app.services.approval_engine import pasos as _pasos
        _pasos.avanzar(db, chained, _pasos.pasos_de(db, chained, chain_wf), 0)
        db.commit()
    except Exception:
        logger.warning("_trigger_chained_workflow failed", exc_info=True)
