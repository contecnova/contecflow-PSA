"""approval_engine._base — extracted from the former 1827-LOC god-file."""

from __future__ import annotations
import json
import logging
import uuid
from typing import Optional
from sqlalchemy.orm import Session, joinedload
from app.models.user import User
from app.models.billing_reports import ApprovalRequest
from app.models.billing_reports import ApprovalWorkflow
from app.models.billing_reports import ApprovalGroup
from app.core.errores import ErrorDeDominio
from app.core.codigos_de_error import error
from app.db.session import _miembros_de
from app.models.enterprise import AuditLog
from app.services.audit import metadatos
from app.services.flujos_comunes import condiciones as C


logger = logging.getLogger(__name__)

_FINANCIAL_ENTITY_TYPES = {
    "timesheet", "expense", "milestone", "purchase", "invoice",
    "contract", "budget", "leave", "deliverable", "proposal",
    "subcontractor", "scope_change", "hire", "price_change",
    "overtime",   # horas extra (18-11-2026): se pagan o van a la bolsa; escalados incluidos
    "supplier_statement",  # estados de cuenta / facturas de proveedor (migración 191)
    "internal_charge",     # cargos internos que exceden el presupuesto de la unidad (rev. 193)
}

_WORKFLOW_TEMPLATES = [
    {
        "id": "legal_strict_v1",
        "name": "Legal - Strict Review",
        "description": "Aprobacion legal multi-nivel para documentos sensibles.",
        "entity_type": "document",
        "trigger_conditions": {"category": "legal", "amount_gt": 0},
        "steps": [
            {"step_order": 1, "name": "Legal Lead", "approver_type": "role", "approver_role": "pm", "timeout_hours": 48, "on_timeout": "escalate"},
            {"step_order": 2, "name": "Finance Review", "approver_type": "role", "approver_role": "admin", "timeout_hours": 48, "on_timeout": "escalate"},
        ],
    },
    {
        "id": "engineering_delivery_v1",
        "name": "Engineering Deliverable",
        "description": "Flujo para entregables de ingenieria con validacion tecnica y de negocio.",
        "entity_type": "document",
        "trigger_conditions": {"category": "deliverable"},
        "steps": [
            {"step_order": 1, "name": "Team Lead", "approver_type": "role", "approver_role": "team_lead", "timeout_hours": 36, "on_timeout": "escalate"},
            {"step_order": 2, "name": "Project Manager", "approver_type": "role", "approver_role": "pm", "timeout_hours": 36, "on_timeout": "escalate"},
        ],
    },
    {
        "id": "expense_high_amount_v1",
        "name": "Expense - High Amount",
        "description": "Aprobacion escalonada para gastos altos.",
        "entity_type": "expense",
        "trigger_conditions": {"amount_gt": 1000},
        "steps": [
            {"step_order": 1, "name": "Direct Manager", "approver_type": "manager", "timeout_hours": 24, "on_timeout": "escalate"},
            {"step_order": 2, "name": "Finance", "approver_type": "role", "approver_role": "admin", "timeout_hours": 24, "on_timeout": "escalate"},
        ],
    },
]

def scope_request_query(q, db: Session, current_user: User):
    if current_user.is_superadmin or not current_user.organization_id:
        return q
    org_user_ids = db.query(User.id).filter(
        User.organization_id == current_user.organization_id
    ).scalar_subquery()
    return q.filter(ApprovalRequest.requested_by.in_(org_user_ids))

# D-15 (30-11-2026, migración 243): la línea de tiempo de las aprobaciones con impacto financiero
# (SOX/ISAE 3402) es una serie de entradas de la auditoría común encadenada (`audit_logs`) y no de
# `financial_approval_audit_logs` (retirada). `resource` = RECURSO_APROBACION_FINANCIERA,
# `resource_id` = la solicitud, `action` = requested | approved | rejected | delegated | cancelled |
# timeout (literal), `resource_name` = tipo de entidad y en `metadata`: entity_type, entity_id,
# decision, step_order, note y el `metadata` propio del evento.
RECURSO_APROBACION_FINANCIERA = "approval.financial"


class EntradaFinanciera:
    """Un evento de la línea de tiempo leído de `audit_logs` (atributos de la fila antigua)."""

    def __init__(self, entrada):
        meta = metadatos(entrada)
        self.id = entrada.id
        self.organization_id = entrada.organization_id
        self.request_id = entrada.resource_id
        self.entity_type = meta.get("entity_type") or entrada.resource_name
        self.entity_id = meta.get("entity_id")
        self.action = entrada.action
        self.decision = meta.get("decision")
        self.actor_user_id = entrada.user_id
        self.step_order = meta.get("step_order")
        self.note = meta.get("note")
        self.metadata_ = meta.get("metadata")
        self.created_at = entrada.created_at


def entradas_financieras(db: Session, request_id: str, action: Optional[str] = None) -> list:
    """Línea de tiempo de una solicitud, en orden de creación (y de cadena)."""
    q = db.query(AuditLog).filter(AuditLog.resource == RECURSO_APROBACION_FINANCIERA,
                                  AuditLog.resource_id == request_id)
    if action:
        q = q.filter(AuditLog.action == action)
    return [EntradaFinanciera(e) for e in q.order_by(AuditLog.created_at.asc(), AuditLog.seq.asc()).all()]


def log_financial_approval_event(
    db: Session,
    request_id: str,
    entity_type: str,
    entity_id: str,
    action: str,
    actor_user_id: Optional[str],
    step_order: Optional[int] = None,
    decision: Optional[str] = None,
    note: Optional[str] = None,
    metadata_: Optional[str] = None,
    *,
    organization_id: Optional[str] = None,
) -> None:
    if entity_type not in _FINANCIAL_ENTITY_TYPES:
        return
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    actor = db.get(User, actor_user_id) if actor_user_id else None
    audit_log(
        db, actor, action, RECURSO_APROBACION_FINANCIERA, request_id, entity_type,
        metadata={"entity_type": entity_type, "entity_id": entity_id, "decision": decision,
                  "step_order": step_order, "note": note, "metadata": metadata_},
        organization_id=organization_id, user_id=actor_user_id, action_literal=True,
    )

def notify_approver(
    request,
    step,
    db: Session,
    explicit_user_id: Optional[str] = None,
) -> None:
    """Avisa a TODOS los que pueden decidir el paso: en la aplicacion y por correo.

    Revision 2026-11: antes solo en la aplicacion, y solo a un usuario concreto
    o al *primero* del rol; con aprobador grupo, departamento o responsable no
    se avisaba a nadie.
    """
    if step is not None and step.approver_type == "cliente" and not explicit_user_id:
        # PENDIENTE 76: aprobador externo; el aviso va a la campana del portal del cliente.
        # import tardío: ciclo con app.services.approval_engine.externo
        from app.services.approval_engine.externo import avisar_al_cliente_aprobador
        avisar_al_cliente_aprobador(request, step, db)
        return
    try:
        from app.models.enterprise import Notification, NotificationType
        ids = {explicit_user_id} if explicit_user_id else aprobadores_del_paso(request, step, db)
        # Fuera de la oficina: el aviso tambien va a su delegado.
        for ausente in db.query(User).filter(User.id.in_(ids), User.away_delegate_id.isnot(None)).all():
            if ausente_hoy(ausente):
                ids = ids | {ausente.away_delegate_id}
        # 30-11-2026: el respaldo también sale del catálogo (antes castellano fijo).
        from app.services.textos_de_salida import texto
        titulo = texto("aviso.aprobacion_requerida.titulo", tipo=request.entity_type)
        cuerpo = texto("aviso.aprobacion_requerida.cuerpo", resumen=request.entity_summary or request.entity_id,
                       paso_n=step.step_order, paso=step.name)
        # 18-11-2026: cada aprobador lo lee en su idioma (`textos_de_salida`);
        # `titulo`/`cuerpo` en castellano quedan de respaldo.
        from app.services.notifications import texto_de_aviso
        aviso = {"titulo": "aviso.aprobacion_requerida.titulo", "cuerpo": "aviso.aprobacion_requerida.cuerpo",
                 "params": {"tipo": request.entity_type, "resumen": request.entity_summary or request.entity_id,
                            "paso_n": step.step_order, "paso": step.name}}
        for approver_id in sorted(i for i in ids if i and i != request.requested_by):
            titulo_i, cuerpo_i = texto_de_aviso(db, approver_id, aviso, titulo, cuerpo)
            db.add(Notification(
                id=str(uuid.uuid4()), user_id=approver_id, type=NotificationType.approval_requested,
                title=titulo_i, body=cuerpo_i, resource="approval_request", resource_id=request.id,
            ))
            _correo_de_aprobacion(db, approver_id, titulo_i, cuerpo_i, request)
        if not explicit_user_id:
            _aviso_al_canal(db, request, step)
    except Exception:
        logger.warning("Failed to create approval notification", exc_info=True)


def _aviso_al_canal(db: Session, request, step) -> None:
    """Una vez por paso, al canal de Slack/Teams configurado (si escucha el evento)."""
    try:
        from app.services.integrations import notify_event
        solicitante = db.query(User.full_name).filter(User.id == request.requested_by).first()
        # Auditoria 2026-11 (#29): al canal de la organizacion de la aprobacion.
        notify_event("approval.required", {
            "id": request.id, "title": request.entity_summary or request.entity_id,
            "entity_type": request.entity_type, "step": f"{step.step_order} · {step.name}",
            "requester": solicitante[0] if solicitante else "—",
        }, db, organization_id=getattr(request, "organization_id", None))
    except Exception:
        logger.warning("No se pudo avisar al canal de la aprobacion %s", request.id, exc_info=True)


def aprobadores_del_paso(request, step, db: Session) -> set:
    """Ids de los usuarios activos que pueden decidir el paso."""
    if step is None:
        return set()
    q = db.query(User.id).filter(User.is_active == True)
    # Auditoria 2026-11 (#29): en un job o con sesion de superadmin no hay
    # filtro de tenant, y «aprueba el rol admin» avisaba a los admin de todas
    # las organizaciones. Se acota a la de la solicitud.
    org_de_la_solicitud = getattr(request, "organization_id", None)
    if org_de_la_solicitud:
        q = q.filter(_miembros_de(User, org_de_la_solicitud))
    ids = _aprobadores_por_tipo(request, step, db, q)
    if step.approver_group_id:
        ids |= _miembros_del_grupo(step, db)
    return ids


def _aprobadores_por_tipo(request, step, db: Session, q) -> set:
    """Los del tipo de aprobador del paso (`q`: usuarios activos de la organización de la solicitud)."""
    tipo = step.approver_type or ""
    if tipo == "user" and step.approver_user_id:
        return {step.approver_user_id}
    if tipo == "role" and step.approver_role:
        return {u for (u,) in q.filter(User.role == step.approver_role).all()}
    if tipo == "any_in_department" and step.approver_department:
        return {u for (u,) in q.filter(User.department == step.approver_department).all()}
    if tipo == "manager":
        fila = db.query(User.manager_id).filter(User.id == request.requested_by).first()
        return {fila[0]} if fila and fila[0] else set()
    if tipo == "manager_level":
        jefe = responsable_de_nivel(db, request.requested_by, int(getattr(step, "approver_level", None) or 1))
        return {jefe} if jefe else set()
    return set()


def _miembros_del_grupo(step, db: Session) -> set:
    grupo = db.query(ApprovalGroup).filter(ApprovalGroup.id == step.approver_group_id).first()
    try:
        return set(json.loads(grupo.member_ids or "[]")) if grupo else set()
    except ValueError:
        # §5 (auditoría 22-11-2026): grupo con miembros ilegibles → se anota
        # (antes `pass` mudo: el paso se quedaba sin aprobadores sin rastro).
        logger.warning("grupo de aprobación %s con member_ids ilegible", step.approver_group_id)
        return set()


def _correo_de_aprobacion(db: Session, user_id: str, titulo: str, cuerpo: str, request) -> None:
    from app.core.config import settings as _cfg
    # import tardío: los tests sustituyen `quiere`
    from app.services.preferencias_de_aviso import quiere
    if not quiere(db, user_id, "approval_requested", "email"):
        return
    # import tardío: los tests sustituyen `encolar`
    from app.core.segundo_plano import encolar
    # import tardío: los tests sustituyen `send_email_notification`
    from app.services.notification_service import send_email_notification
    fila = db.query(User.email).filter(User.id == user_id).first()
    if not fila or not fila[0]:
        return
    # import tardío: ciclo con app.services.approval_engine.por_correo
    from app.services.approval_engine.por_correo import crear_enlace
    bandeja = f"{_cfg.FRONTEND_URL.rstrip('/')}/approvals?request={request.id}"
    encolar(  # auditoria 2026-11: el SMTP fuera de la peticion
        send_email_notification,
        fila[0], titulo,
        f"{cuerpo}\n\nAprobar o rechazar desde aquí (sin entrar): {crear_enlace(db, request, user_id)}"
        f"\n\nO en la bandeja: {bandeja}")

def find_default_workflow(entity_type: str, db: Session, category: Optional[str] = None):
    """Find the best-matching workflow for an entity type.

    For documents, first tries a category-specific workflow (trigger_conditions contains
    the category key), then falls back to the generic document default.
    """
    if entity_type == "document" and category:
        # Look for workflows whose trigger_conditions specify this category
        candidates = db.query(ApprovalWorkflow).filter(
            ApprovalWorkflow.entity_type == "document",
            ApprovalWorkflow.is_active == True,
        ).all()
        for wf in sorted(candidates, key=lambda w: (not w.is_default)):
            try:
                conditions = json.loads(wf.trigger_conditions or "{}")
            # intentional: best-effort fallback, log noise outweighs diagnostic value
            except (ValueError, TypeError):
                conditions = {}
            if conditions.get("category") == category:
                return wf

    return db.query(ApprovalWorkflow).filter(
        ApprovalWorkflow.entity_type == entity_type,
        ApprovalWorkflow.is_default == True,
        ApprovalWorkflow.is_active == True,
    ).first()

def elegir_flujo(db: Session, entity_type: str, context: Optional[dict] = None):
    """El flujo que aplica a una solicitud: el mas especifico cuyas condiciones encajan.

    Revision 2026-11: las condiciones del flujo (`trigger_conditions`, p. ej.
    `{"amount_gt": 1000}`) solo las usaba la simulacion; crear una solicitud
    cogia siempre el flujo por defecto, asi que «facturas de mas de 10.000 €
    van a direccion» no se cumplia. Sin ninguna que encaje, el por defecto.
    """
    context = context or {}
    especificos = []
    for wf in db.query(ApprovalWorkflow).filter(ApprovalWorkflow.entity_type == entity_type,
                                                ApprovalWorkflow.is_active == True).all():
        cond = _parse_trigger_conditions(wf.trigger_conditions)
        if cond and _matches_conditions(cond, context):
            especificos.append((len(cond), bool(wf.is_default), wf))
    if especificos:
        especificos.sort(key=lambda x: (-x[0], not x[1]))
        return especificos[0][2]
    return find_default_workflow(entity_type, db, category=context.get("category"))


def _esta_en_el_grupo(step, current_user: User, db: Session) -> bool:
    """Si el usuario pertenece al grupo aprobador del paso.

    El JSON malformado se registra y cuenta como «no pertenece»: un grupo
    corrupto no puede autorizar, y tampoco puede tumbar la aprobación entera.
    """
    if not step.approver_group_id:
        return False
    precarga = db.info.get(PRECARGA)
    if precarga is not None and step.approver_group_id in precarga["grupos"]:
        grupo = precarga["grupos"][step.approver_group_id]
    else:
        grupo = db.query(ApprovalGroup).filter(ApprovalGroup.id == step.approver_group_id).first()
    if not grupo:
        return False
    try:
        return current_user.id in json.loads(grupo.member_ids or "[]")
    except Exception:
        logger.warning(
            "Failed to parse approval group member_ids for group=%s", grupo.id, exc_info=True,
        )
        return False


#: Cómo autoriza cada tipo de aprobador. Auditoría 2026-09 (hallazgo 18): eran
#: cinco `if` seguidos. Como tabla se ve la lista cerrada de formas de aprobar,
#: y que **no hay ninguna que dé paso a un administrador por serlo** — eso es
#: deliberado: quien aprueba tiene que estar configurado explícitamente.
_APROBADORES = {
    "user": lambda step, u, requested_by, db: step.approver_user_id == u.id,
    "role": lambda step, u, requested_by, db: u.role == step.approver_role,
    "any_in_department": lambda step, u, requested_by, db: (
        u.department == step.approver_department
    ),
    "manager": lambda step, u, requested_by, db: _es_su_responsable(u, requested_by, db),
    # Rev. 165 (motor de politicas): el N-esimo responsable en la cadena.
    "manager_level": lambda step, u, requested_by, db: (
        responsable_de_nivel(db, requested_by, int(getattr(step, "approver_level", None) or 1)) == u.id),
}


def responsable_de_nivel(db: Session, usuario_id: str, nivel: int) -> Optional[str]:
    """El responsable de nivel `nivel` (1 = directo) de un usuario, o None si la
    cadena es mas corta. Se corta ante un ciclo en la jerarquia."""
    actual, vistos = usuario_id, {usuario_id}
    for _ in range(max(1, nivel)):
        jefe = _responsable_directo(db, actual)
        if not jefe or jefe in vistos:
            return None
        actual = jefe
        vistos.add(actual)
    return actual


#: PENDIENTE 78 (13-12-2026): lo que la bandeja de «pendientes de mí» ya ha
#: leído en lote (responsables y grupos), en `db.info` solo mientras dura esa
#: consulta. Antes, cada solicitud pendiente volvía a leer la ficha de quien
#: pidió y su grupo aprobador: 1.154 consultas para 365 solicitudes.
PRECARGA = "_precarga_de_aprobaciones"


def _responsable_directo(db: Session, usuario_id: str) -> Optional[str]:
    """El `manager_id` de un usuario (None si no existe o no tiene), de la precarga si está."""
    precarga = db.info.get(PRECARGA)
    if precarga is not None and usuario_id in precarga["responsables"]:
        return precarga["responsables"][usuario_id]
    fila = db.query(User.manager_id).filter(User.id == usuario_id).first()
    jefe = fila[0] if fila else None
    if precarga is not None:
        precarga["responsables"][usuario_id] = jefe
    return jefe


def _es_su_responsable(current_user: User, requested_by: str, db: Session) -> bool:
    """Si quien aprueba es el responsable directo de quien pidió."""
    jefe = _responsable_directo(db, requested_by)
    return bool(jefe and jefe == current_user.id)


def _is_authorized(step, current_user: User, requested_by: str, db: Session, req=None) -> bool:
    """Si este usuario puede resolver el paso: directamente o como delegado de un ausente.

    La delegacion por ausencia mira un solo nivel (el ausente se comprueba sin
    sus propios delegados): A en B y B en A no da un bucle.
    """
    if _autorizado_directo(step, current_user, requested_by, db, req):
        return True
    return any(_autorizado_directo(step, ausente, requested_by, db, req)
               for ausente in _ausentes_que_me_delegan(current_user, db))


def _autorizado_directo(step, current_user: User, requested_by: str, db: Session, req=None) -> bool:
    """Si este usuario puede resolver este paso de aprobación.

    La pertenencia al grupo se mira **siempre** que el paso tenga grupo, aunque
    el tipo de aprobador sea otro: un paso puede declarar un grupo y además un
    rol, y estar en el grupo basta.
    """
    if _esta_en_el_grupo(step, current_user, db):
        return True
    # Auditoria 2026-11: la persona de escalado del paso tambien puede
    # resolverlo (antes se le avisaba y la bandeja le negaba la decision).
    if step.escalate_to_user_id and step.escalate_to_user_id == current_user.id:
        return True
    # Revision 2026-11: a quien se delega el paso puede decidirlo (antes se le
    # avisaba y la bandeja le devolvia 403).
    if req is not None and any(
            d.decision == "delegated" and d.step_order == req.current_step
            and getattr(d, "delegate_to", None) == current_user.id for d in (req.decisions or [])):
        return True
    if step.approver_type == "group":
        # Ya se ha comprobado arriba; si no estaba en el grupo, no hay más vías.
        return False

    regla = _APROBADORES.get(step.approver_type or "")
    return bool(regla and regla(step, current_user, requested_by, db))


def ausente_hoy(usuario) -> bool:
    from app.core import timeutil
    hoy = timeutil.today()
    return bool(getattr(usuario, "away_delegate_id", None) and usuario.away_from and usuario.away_until
                and usuario.away_from <= hoy <= usuario.away_until)


def _ausentes_que_me_delegan(current_user, db: Session) -> list:
    """Usuarios ausentes hoy que han dejado sus aprobaciones a `current_user`.

    Se guarda en la sesion: la bandeja lo pregunta una vez por solicitud.
    """
    cache = db.info.setdefault("_ausentes_que_delegan", {})
    if current_user.id not in cache:
        candidatos = db.query(User).filter(User.away_delegate_id == current_user.id,
                                           User.is_active == True).all()
        cache[current_user.id] = [u for u in candidatos if ausente_hoy(u)]
    return cache[current_user.id]

def _parse_trigger_conditions(raw: Optional[str]) -> dict:
    if not raw:
        return {}
    try:
        return json.loads(raw)
    except Exception:
        logger.warning("Failed to parse approval trigger conditions JSON", exc_info=True)
        return {}

def _matches_conditions(conditions: dict, context: dict) -> bool:
    """¿Encaja la solicitud con las condiciones de activación del flujo?

    Paso 2 de FLUJOS_EN_BPM (P2, 30-11-2026): las condiciones (`category`, `department`,
    `policy_exceeded`, `project_id`, `amount_gt/gte/lt/lte`) se leen con su adaptador y
    se evalúan con el lenguaje común. Como antes, el importe que falta cuenta como 0 y un
    importe ilegible hace que el flujo no encaje.
    """
    if not conditions:
        return True
    ctx = dict(context or {})
    ctx["amount"] = ctx.get("amount") or 0
    resultado, traza = C.evaluar(C.desde_aprobacion(conditions, disparo=True), ctx)
    if resultado is None:
        logger.warning("Failed to evaluate amount conditions for approval (amount=%r)", ctx.get("amount"))
    return resultado is True

def serialize_step(s) -> dict:
    return {
        "id": s.id, "step_order": s.step_order, "name": s.name,
        "approver_type": s.approver_type, "approver_role": s.approver_role,
        "approver_user_id": s.approver_user_id,
        "approver_user_name": s.approver.full_name if s.approver else None,
        "approver_group_id": getattr(s, "approver_group_id", None),
        "approver_department": getattr(s, "approver_department", None),
        "is_optional": s.is_optional, "timeout_hours": s.timeout_hours,
        "on_timeout": s.on_timeout,
        # v2 enterprise
        "parallel_quorum": getattr(s, "parallel_quorum", False),
        "required_approvals": getattr(s, "required_approvals", 1),
        "step_condition": getattr(s, "step_condition", None),
        "requires_attachment": getattr(s, "requires_attachment", False),
        "reminder_hours": getattr(s, "reminder_hours", None),
        "kind": getattr(s, "kind", None) or "approve",
        "approver_level": getattr(s, "approver_level", None),
        "origen": getattr(s, "origen", None),
    }

def serialize_workflow(w, include_steps: bool = False) -> dict:
    d = {
        "id": w.id, "name": w.name, "description": w.description,
        "entity_type": w.entity_type, "is_active": w.is_active,
        "is_default": w.is_default,
        "trigger_conditions": w.trigger_conditions,
        "step_count": len(w.steps or []),
        "created_at": str(w.created_at)[:10] if w.created_at else None,
        # v2 enterprise
        "chain_on_approval_workflow_id": getattr(w, "chain_on_approval_workflow_id", None),
        "sla_block_on_breach": getattr(w, "sla_block_on_breach", False),
        "auto_approval_rules": getattr(w, "auto_approval_rules", None),
        "tiene_diagrama": bool(getattr(w, "diagrama", None)),
    }
    if include_steps:
        d["steps"] = [serialize_step(s) for s in (w.steps or [])]
    return d

def serialize_approval_request(r) -> dict:
    return {
        "id": r.id, "workflow_id": r.workflow_id,
        "entity_type": r.entity_type, "entity_id": r.entity_id,
        "entity_summary": r.entity_summary,
        "requested_by": r.requested_by,
        "requester_name": r.requester.full_name if r.requester else None,
        "current_step": r.current_step,
        "status": r.status,
        "final_decision": r.final_decision,
        "final_note": r.final_note,
        "completed_at": str(r.completed_at)[:16] if r.completed_at else None,
        "created_at": str(r.created_at)[:16] if r.created_at else None,
        "decisions": [
            {
                "step_order": d.step_order,
                "approver_id": d.approver_id,
                "approver_name": (d.approver.full_name if d.approver else
                                  d.approver_client.full_name if getattr(d, "approver_client", None) else None),
                "externo": bool(getattr(d, "approver_client_user_id", None)),
                "decision": d.decision,
                "note": d.note,
                "attachment_url": getattr(d, "attachment_url", None),
                "decided_at": str(d.decided_at)[:16] if d.decided_at else None,
            }
            for d in (r.decisions or [])
        ],
        "escalated": getattr(r, "escalated", False),
        "auto_approved": getattr(r, "auto_approved", False),
        "rejected": getattr(r, "rejected", False),
        # Rev. 166 (#27): el resumen de las políticas al abrirla (indicador de la bandeja).
        "politica": _resumen_de_politica(r),
    }


def _resumen_de_politica(r) -> Optional[dict]:
    raw = getattr(r, "contexto", None)
    if not raw:
        return None
    try:
        return (json.loads(raw) or {}).get("_politica")
    except (ValueError, AttributeError):
        return None

def _load_workflows_by_ids(db: Session, workflow_ids: list) -> dict:
    if not workflow_ids:
        return {}
    return {
        w.id: w
        for w in db.query(ApprovalWorkflow).options(joinedload(ApprovalWorkflow.steps)).filter(
            ApprovalWorkflow.id.in_(workflow_ids)
        ).all()
    }

def exigir_que_no_sea_suyo(db: Session, solicitante_id, usuario: User, modulo: str, entidad_id) -> None:
    """Quien pide no aprueba (segregación de funciones), también fuera de la bandeja.

    Revisión 2026-11. La bandeja de aprobaciones ya lo impedía, pero varias
    rutas aprueban directamente —ausencias, imputaciones, documentos sin flujo,
    peticiones de cambio de proyecto, cambios ITSM de emergencia y la decisión
    de un administrador fuera del CAB— y ninguna comparaba al que aprueba con
    el que pidió: un responsable podía aprobarse su propia ausencia. Lanza 403
    y deja la infracción registrada si hay una regla SoD para ese módulo.
    """
    if not solicitante_id or solicitante_id != usuario.id:
        return
    try:
        if db is None:  # sin sesion no hay donde registrar; la regla se aplica igual
            raise error(403, "sod_no_puedes_aprobar_lo_tuyo", detail="SoD: no puedes aprobar lo que has pedido tú (segregación de funciones)")
        # Revisión GRC 2026-11b: un solo registrador (grc_sod), con el módulo
        # GRC de la entidad (`absence` → `absences`) y la regla de SU empresa.
        # Antes se buscaba `module_a == "absence"` y ninguna regla por defecto
        # coincidía: el 403 se daba, la infracción no quedaba nunca.
        from app.services.grc_sod import record_self_approval_violation_for_request
        if record_self_approval_violation_for_request(
                db, modulo, str(entidad_id), solicitante_id, usuario.id, getattr(usuario.role, "value", usuario.role),
                organization_id=_empresa_de(db, usuario), context_type=modulo):
            db.commit()
    except ErrorDeDominio:
        raise
    except Exception:
        db.rollback()
        logger.warning("No se pudo registrar la infracción SoD de %s %s", modulo, entidad_id, exc_info=True)
    raise error(403, "sod_no_puedes_aprobar_lo_tuyo", detail="SoD: no puedes aprobar lo que has pedido tú (segregación de funciones)")


def _empresa_de(db: Session, usuario: User, entidad=None):
    """La empresa en la que se decide: la de la entidad, la de la sesión o la del usuario."""
    return (getattr(entidad, "organization_id", None)
            or (getattr(db, "info", None) or {}).get("organization_id")
            or getattr(usuario, "organization_id", None))


def _record_sod_violation(req, current_user: User, db: Session) -> None:
    """La bandeja: el solicitante intentó aprobar su solicitud (lo registra; el 403 lo da quien llama).

    Revisión GRC 2026-11b: sólo hacía `flush` y quien llama lanza el 403, así
    que la sesión se cerraba sin confirmar y la infracción se perdía. Ahora
    confirma, como `exigir_que_no_sea_suyo`, y usa el mismo registrador.
    """
    try:
        from app.services.grc_sod import record_self_approval_violation_for_request
        if record_self_approval_violation_for_request(
                db, req.entity_type, req.id, req.requested_by, current_user.id,
                getattr(current_user.role, "value", current_user.role),
                organization_id=_empresa_de(db, current_user, req)):
            db.commit()
    except Exception:
        db.rollback()
        logger.warning("Failed to record SoD violation for approval request=%s user=%s", req.id, current_user.id, exc_info=True)

def _notify_requester_approved(req, db: Session) -> None:
    try:
        from app.models.enterprise import Notification, NotificationType
        from app.services.notifications import texto_de_aviso
        # 18-11-2026: en el idioma de quien lo pidio; el castellano, de respaldo.
        titulo, cuerpo = texto_de_aviso(
            db, req.requested_by,
            {"titulo": "aviso.aprobacion_aprobada.titulo", "cuerpo": "aviso.aprobacion_aprobada.cuerpo",
             "params": {"resumen": req.entity_summary or req.entity_id}},
            "Solicitud aprobada", f"{req.entity_summary or req.entity_id} ha sido aprobada")
        db.add(Notification(
            id=str(uuid.uuid4()),
            user_id=req.requested_by,
            type=NotificationType.system,
            title=titulo,
            body=cuerpo,
            resource="approval_request",
            resource_id=req.id,
        ))
        db.commit()
    except Exception:
        logger.warning("Failed to notify requester of approved request=%s", req.id, exc_info=True)

def _apply_entity_final_decision(req, final_decision: str, actor, db: Session) -> None:
    """Propagate the final approval decision back to the source entity.

    Currently handles:
      - entity_type == "document": updates Document.approval_status, approved_by, approved_at
      - expense, timesheet, leave: la revision de su pantalla (`fuentes.aplicar`)
    """
    # import tardío: ciclo con app.services.approval_engine
    from app.services.approval_engine import fuentes
    if req.entity_type == "mcp_action":    # revisión 2026-11: escritura de un agente externo
        from app.services.mcp_service import aplicar_decision
        aplicar_decision(req.entity_id, final_decision, db)
        return
    if req.entity_type in fuentes.TIPOS:
        fuentes.aplicar(req, final_decision, actor, db)
        return
    if req.entity_type != "document":
        return
    try:
        from app.models.documents import Document
        doc = db.query(Document).filter(Document.id == req.entity_id).first()
        if not doc:
            return
        if final_decision in ("approved", "rejected"):
            # Gestor documental F1 (docs/DOCUMENTOS.md §5): además del estado del documento,
            # la versión en aprobación pasa a vigente (la anterior, obsoleta) o vuelve a borrador.
            from app.services.documentos.versiones import aplicar_decision
            aplicar_decision(db, doc, final_decision, actor)
        db.add(doc)
        db.commit()
    except Exception:
        logger.warning("_apply_entity_final_decision failed for document %s", req.entity_id, exc_info=True)
