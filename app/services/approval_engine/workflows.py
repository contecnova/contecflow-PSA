"""approval_engine.workflows — extracted from the former 1827-LOC god-file."""

from __future__ import annotations
import json
import uuid
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy.orm import Session
from app.models.user import User
from app.models.billing_reports import ApprovalWorkflow
from app.models.billing_reports import ApprovalStep
from app.core.errores import ErrorDeDominio


from app.services.approval_engine._base import _WORKFLOW_TEMPLATES, _matches_conditions, _parse_trigger_conditions, find_default_workflow, serialize_workflow
from app.core.codigos_de_error import error
from app.services.formato_regional import IDIOMA_DE_RESPALDO, idioma_en_curso

def list_workflow_templates() -> list[dict]:
    return _WORKFLOW_TEMPLATES

def validate_workflow(db: Session, workflow_id: str) -> dict:
    w = get_workflow(db, workflow_id)
    if not w:
        raise error(404, "no_encontrado", detail="Flujo no encontrado", que="flujo")
    # 30-11-2026: avisos del validador en el idioma de quien valida (catálogo `aprob.validar.*`).
    from app.services.textos_de_salida import texto
    issues: list[str] = []
    warnings: list[str] = []
    steps = sorted(w.steps or [], key=lambda s: s.step_order)
    if not steps:
        issues.append(texto("aprob.validar.sin_pasos"))
    seen_orders = set()
    for s in steps:
        if s.step_order in seen_orders:
            issues.append(texto("aprob.validar.paso_duplicado", orden=s.step_order))
        seen_orders.add(s.step_order)
        if s.approver_type == "role" and not s.approver_role:
            issues.append(texto("aprob.validar.falta_rol", paso=s.name))
        if s.approver_type == "user" and not s.approver_user_id:
            issues.append(texto("aprob.validar.falta_persona", paso=s.name))
        if s.timeout_hours and s.timeout_hours > 168:
            warnings.append(texto("aprob.validar.timeout_alto", paso=s.name, horas=s.timeout_hours))

    cond = _parse_trigger_conditions(w.trigger_conditions)
    if cond and not isinstance(cond, dict):
        issues.append(texto("aprob.validar.condiciones_no_objeto"))
    if isinstance(cond, dict) and cond.get("category") and w.entity_type != "document":
        warnings.append(texto("aprob.validar.categoria_fuera_de_documentos"))

    return {
        "workflow_id": w.id,
        "valid": len(issues) == 0,
        "issues": issues,
        "warnings": warnings,
    }

def publish_workflow(db: Session, workflow_id: str) -> ApprovalWorkflow:
    check = validate_workflow(db, workflow_id)
    if not check["valid"]:
        from app.services.textos_de_salida import texto
        raise ErrorDeDominio(422, {"message": texto("aprob.flujo_no_publicable"), "issues": check["issues"]})
    w = get_workflow(db, workflow_id)
    if not w:
        raise error(404, "no_encontrado", detail="Flujo no encontrado", que="flujo")
    w.is_active = True
    db.commit()
    db.refresh(w)
    return w

def clone_workflow_as_version(db: Session, workflow_id: str, suffix: Optional[str] = None) -> ApprovalWorkflow:
    # Audit #C8: wraps the workflow + N child steps insertion in a single
    # transaction. Without atomic(), a failure inside the steps loop would
    # leave an orphan workflow with partial steps (no rollback was issued).
    from app.db.transactions import atomic

    w = get_workflow(db, workflow_id)
    if not w:
        raise error(404, "no_encontrado", detail="Flujo no encontrado", que="flujo")
    version_suffix = suffix or datetime.now(timezone.utc).strftime("v%Y%m%d%H%M")
    with atomic(db):
        cloned = ApprovalWorkflow(
            id=str(uuid.uuid4()),
            name=f"{w.name} ({version_suffix})",
            description=w.description,
            entity_type=w.entity_type,
            is_active=False,
            is_default=False,
            trigger_conditions=w.trigger_conditions,
        )
        db.add(cloned)
        db.flush()
        for s in sorted(w.steps or [], key=lambda st: st.step_order):
            db.add(ApprovalStep(
                id=str(uuid.uuid4()),
                workflow_id=cloned.id,
                step_order=s.step_order,
                name=s.name,
                approver_type=s.approver_type,
                approver_role=s.approver_role,
                approver_user_id=s.approver_user_id,
                approver_department=s.approver_department,
                is_optional=s.is_optional,
                timeout_hours=s.timeout_hours,
                on_timeout=s.on_timeout,
                escalate_to_user_id=s.escalate_to_user_id,
            ))
    db.refresh(cloned)
    return cloned

def create_workflow_from_template(db: Session, template_id: str, override_name: Optional[str] = None) -> ApprovalWorkflow:
    # Audit #C8: workflow + steps must succeed atomically.
    from app.db.transactions import atomic

    tpl = next((t for t in _WORKFLOW_TEMPLATES if t["id"] == template_id), None)
    if not tpl:
        raise error(404, "no_encontrado", detail="Plantilla no encontrada", que="plantilla")
    with atomic(db):
        w = ApprovalWorkflow(
            id=str(uuid.uuid4()),
            name=override_name or tpl["name"],
            description=tpl.get("description"),
            entity_type=tpl["entity_type"],
            is_active=False,
            is_default=False,
            trigger_conditions=json.dumps(tpl.get("trigger_conditions") or {}),
        )
        db.add(w)
        db.flush()
        for s in tpl.get("steps", []):
            db.add(ApprovalStep(id=str(uuid.uuid4()), workflow_id=w.id, **s))
    db.refresh(w)
    return w

def simulate_workflow(db: Session, entity_type: str, context: dict) -> dict:
    """Simulate workflow selection + step route without creating a request."""
    # El mismo elector que al crear la solicitud (antes la simulacion elegia
    # con otra regla y prometia un flujo que la solicitud real no usaba).
    from app.services.approval_engine._base import elegir_flujo
    from app.services.textos_de_salida import texto
    chosen = elegir_flujo(db, entity_type, context)

    if not chosen:
        return {
            "matched": False,
            "reason": texto("aprob.simulacion.sin_flujo"),
            "candidates": [],
        }

    steps = sorted(chosen.steps or [], key=lambda s: s.step_order)
    route = []
    total_timeout = 0
    for s in steps:
        resolved = _resolve_step_approver_preview(db, s, context)
        total_timeout += int(s.timeout_hours or 0)
        route.append({
            "step_order": s.step_order,
            "step_name": s.name,
            "approver_type": s.approver_type,
            "resolved_approver": resolved,
            "timeout_hours": s.timeout_hours,
            "on_timeout": s.on_timeout,
            "optional": s.is_optional,
        })

    return {
        "matched": True,
        "workflow": serialize_workflow(chosen, include_steps=False),
        "conditions": _parse_trigger_conditions(chosen.trigger_conditions),
        "estimated_total_timeout_hours": total_timeout,
        "route": route,
        # Auditoria 2026-11: `matches` no existia (NameError -> 500 al encajar).
        "candidate_count": _contar_candidatos(db, entity_type, context),
    }

def _contar_candidatos(db: Session, entity_type: str, context: dict) -> int:
    """Flujos activos cuyas condiciones encajan (los que `elegir_flujo` consideraria)."""
    n = 0
    for wf in db.query(ApprovalWorkflow).filter(ApprovalWorkflow.entity_type == entity_type,
                                                ApprovalWorkflow.is_active == True).all():  # noqa: E712
        cond = _parse_trigger_conditions(wf.trigger_conditions)
        if cond and _matches_conditions(cond, context or {}):
            n += 1
    return n or 1

def find_document_workflow(db: Session, category: str):
    """Convenience wrapper — returns best workflow for a document category or None."""
    return find_default_workflow("document", db, category=category)

def list_workflows(db: Session, entity_type: Optional[str] = None, include_inactive: bool = False):
    q = db.query(ApprovalWorkflow)
    if not include_inactive:
        q = q.filter(ApprovalWorkflow.is_active == True)
    if entity_type:
        q = q.filter(ApprovalWorkflow.entity_type == entity_type)
    return q.order_by(ApprovalWorkflow.entity_type).all()

def _validar_encadenado(db: Session, payload_dict: dict, propio_id: Optional[str] = None) -> None:
    """Flujo encadenado al aprobar (09-12-2026, PENDIENTE 48).

    El formulario manda `""` cuando no se encadena con nada y eso llegaba a la columna con clave foránea: 500
    («violates foreign key constraint approval_workflows_chain_on_approval_workflow_id_fkey») al crear cualquier
    flujo desde Configuración. Vacío = sin encadenar; un id que no es un flujo de la empresa (la consulta va con su
    contexto) o el propio flujo, 404 con código, nunca 500."""
    if "chain_on_approval_workflow_id" not in payload_dict:
        return
    destino = (payload_dict.get("chain_on_approval_workflow_id") or "").strip() or None
    payload_dict["chain_on_approval_workflow_id"] = destino
    if destino is None:
        return
    if destino == propio_id or not db.query(ApprovalWorkflow.id).filter(ApprovalWorkflow.id == destino).first():
        raise error(404, "no_encontrado", detail="Flujo encadenado no encontrado", que="flujo encadenado")


def create_workflow(db: Session, payload_dict: dict):
    _validar_encadenado(db, payload_dict)
    # Audit #61: validate auto_approval_rules JSON-as-Text on write.
    if payload_dict.get("auto_approval_rules"):
        from app.schemas.approvals import validate_auto_approval_rules
        try:
            payload_dict["auto_approval_rules"] = validate_auto_approval_rules(
                payload_dict["auto_approval_rules"]
            )
        except ValueError as exc:
            raise error(422, "reglas_autoaprobacion_no_validas", detail=f"auto_approval_rules inválido: {exc}") from exc
    if payload_dict.get("is_default"):
        db.query(ApprovalWorkflow).filter(
            ApprovalWorkflow.entity_type == payload_dict["entity_type"]
        ).update({"is_default": False})
    w = ApprovalWorkflow(id=str(uuid.uuid4()), **payload_dict)
    db.add(w)
    db.commit()
    db.refresh(w)
    return w

def get_workflow(db: Session, workflow_id: str, include_inactive: bool = False):
    q = db.query(ApprovalWorkflow).filter(ApprovalWorkflow.id == workflow_id)
    if not include_inactive:
        q = q.filter(ApprovalWorkflow.is_active == True)
    return q.first()

def update_workflow(db: Session, workflow_id: str, payload_dict: dict):
    w = db.query(ApprovalWorkflow).filter(ApprovalWorkflow.id == workflow_id).first()
    if not w:
        return None
    # Audit #61: validate auto_approval_rules JSON-as-Text on update too.
    if "auto_approval_rules" in payload_dict and payload_dict["auto_approval_rules"]:
        from app.schemas.approvals import validate_auto_approval_rules
        try:
            payload_dict["auto_approval_rules"] = validate_auto_approval_rules(
                payload_dict["auto_approval_rules"]
            )
        except ValueError as exc:
            raise error(422, "reglas_autoaprobacion_no_validas", detail=f"auto_approval_rules inválido: {exc}") from exc
    _validar_encadenado(db, payload_dict, propio_id=workflow_id)
    allowed = [
        "name", "description", "is_active", "is_default", "trigger_conditions",
        # audit #61: expose auto_approval_rules on update so it can be edited.
        "auto_approval_rules", "chain_on_approval_workflow_id", "sla_block_on_breach",
    ]
    if payload_dict.get("is_default") and not w.is_default:
        # Uno solo por defecto en cada tipo, como al crearlo.
        db.query(ApprovalWorkflow).filter(
            ApprovalWorkflow.entity_type == w.entity_type, ApprovalWorkflow.id != w.id,
        ).update({"is_default": False}, synchronize_session=False)
    for k, v in payload_dict.items():
        if k in allowed:
            setattr(w, k, v)
    db.commit()
    return w

def delete_workflow(db: Session, workflow_id: str) -> bool:
    """Soft-delete: marca el workflow como inactivo y rompe encadenamientos.

    Soft en lugar de hard porque ApprovalRequest histórico mantiene FK al
    workflow para auditoría/trazabilidad. Las queries que listan workflows
    activos ya filtran por `is_active=True`.
    """
    w = db.query(ApprovalWorkflow).filter(
        ApprovalWorkflow.id == workflow_id,
        ApprovalWorkflow.is_active == True,
    ).first()
    if not w:
        return False
    # Romper encadenamientos a este workflow para que otros workflows no
    # apunten a un workflow inactivo.
    db.query(ApprovalWorkflow).filter(
        ApprovalWorkflow.chain_on_approval_workflow_id == workflow_id
    ).update({"chain_on_approval_workflow_id": None}, synchronize_session=False)
    w.is_active = False
    db.commit()
    return True

def add_workflow_step(db: Session, workflow_id: str, payload_dict: dict):
    w = get_workflow(db, workflow_id)
    if not w:
        return None
    s = ApprovalStep(id=str(uuid.uuid4()), workflow_id=workflow_id, **payload_dict)
    db.add(s)
    db.commit()
    db.refresh(s)
    return s

def update_workflow_step(db: Session, workflow_id: str, step_id: str, payload_dict: dict):
    _fk_fields = {"approver_user_id", "escalate_to_user_id"}
    s = db.query(ApprovalStep).filter(
        ApprovalStep.id == step_id, ApprovalStep.workflow_id == workflow_id
    ).first()
    if not s:
        return None
    allowed = ["name", "approver_type", "approver_role", "approver_user_id",
               "is_optional", "timeout_hours", "on_timeout", "step_order", "escalate_to_user_id",
               # v2 enterprise
               "approver_group_id", "parallel_quorum", "required_approvals",
               "step_condition", "requires_attachment", "reminder_hours"]
    for k, v in payload_dict.items():
        if k in allowed:
            setattr(s, k, None if (k in _fk_fields and v == "") else v)
    db.commit()
    return s

def delete_workflow_step(db: Session, workflow_id: str, step_id: str):
    s = db.query(ApprovalStep).filter(
        ApprovalStep.id == step_id, ApprovalStep.workflow_id == workflow_id
    ).first()
    if not s:
        return None
    db.delete(s)
    db.commit()
    return s

def _resolve_step_approver_preview(db: Session, step: ApprovalStep, context: dict) -> Optional[str]:
    """Quién aprobaría el paso (para la simulación), en el idioma de la petición.

    01-12-2026 (cierre del 12d): cuando no había nadie devolvía `user:<id>`, `role:pm (sin usuario
    activo)`, `manager:<no asignado>`...: identificadores y códigos a la vista, en castellano fijo."""
    from app.services.textos_de_salida import texto
    if step.approver_type == "user":
        if not step.approver_user_id:
            return None
        u = db.query(User).filter(User.id == step.approver_user_id).first()
        return u.full_name if u else texto("aprob.vista.persona_no_disponible")
    if step.approver_type == "role":
        u = db.query(User).filter(User.role == step.approver_role, User.is_active == True).first()
        if u:
            return u.full_name
        from app.core.capacidades import ETIQUETAS_DE_ROL
        et = ETIQUETAS_DE_ROL.get(step.approver_role) or {}
        quien = et.get(idioma_en_curso()) or et.get(IDIOMA_DE_RESPALDO) or next(iter(et.values()), None)
        return texto("aprob.vista.sin_activo", quien=quien or step.approver_role)
    if step.approver_type == "manager":
        requester_id = context.get("requested_by_user_id")
        if not requester_id:
            return texto("aprob.vista.falta_solicitante")
        req_user = db.query(User).filter(User.id == requester_id).first()
        if not req_user or not req_user.manager_id:
            return texto("aprob.vista.sin_responsable")
        manager = db.query(User).filter(User.id == req_user.manager_id).first()
        return manager.full_name if manager else texto("aprob.vista.persona_no_disponible")
    if step.approver_type == "any_in_department":
        if not step.approver_department:
            return texto("aprob.vista.sin_departamento")
        u = db.query(User).filter(User.department == step.approver_department, User.is_active == True).first()
        return u.full_name if u else texto("aprob.vista.sin_activo", quien=step.approver_department)
    return None
