"""Flujos de automatizacion: alta, edicion, listado y serializacion.

Parte de `app.services.billing_reports_service` (auditoria 2026-11, #24): se partio por responsabilidad
sin cambiar el codigo. El paquete reexporta todos los nombres.
"""
from __future__ import annotations

import json
from sqlalchemy.orm import Session, joinedload
from app.models.user import User
from app.models.billing_reports import AutomationWorkflow, WorkflowStep, WorkflowStatus
from app.core.asignacion import es_asignable
from app.core.errores import ErrorDeDominio
from app.core.codigos_de_error import error
from app.models.webhooks_entrantes import WebhookEntrante
from app.services.bookings_service.cola_de_flujos import execute_workflow_now_record


def _valor(estado) -> str | None:
    return getattr(estado, "value", estado)


# ═══════════════════════════════════════════════════════════════════════════════
# WORKFLOW CRUD
# ═══════════════════════════════════════════════════════════════════════════════

def create_workflow(payload, current_user: User, db: Session) -> dict:
    wf = AutomationWorkflow(
        name=payload.name, description=payload.description,
        project_id=payload.project_id, is_global=payload.is_global,
        trigger_type=payload.trigger_type,
        trigger_conditions=json.dumps(payload.trigger_conditions) if payload.trigger_conditions else None,
        status=WorkflowStatus.draft,
        created_by=current_user.id,
    )
    db.add(wf)
    db.flush()

    for i, step_data in enumerate(payload.steps):
        step = WorkflowStep(
            workflow_id=wf.id, order=i,
            step_type=step_data.get("step_type", "action"),
            name=step_data.get("name"),
            config=json.dumps(step_data.get("config", {})),
            next_step_yes=step_data.get("next_step_yes"),
            next_step_no=step_data.get("next_step_no"),
        )
        db.add(step)

    db.commit()
    wf = db.query(AutomationWorkflow).options(
        joinedload(AutomationWorkflow.steps), joinedload(AutomationWorkflow.project)
    ).filter(AutomationWorkflow.id == wf.id).first()
    return serialize_workflow(wf)


#: Lo que cuenta el motor al ejecutar: nunca del cuerpo (PENDIENTE 90, 18-12-2026: se podía poner a mano).
CONTADORES_DEL_FLUJO = ("run_count", "success_count", "error_count", "last_run_at")


def update_workflow(wf_id: str, payload: dict, db: Session, usuario: User | None = None) -> dict:
    wf = db.query(AutomationWorkflow).filter(AutomationWorkflow.id == wf_id).first()
    if not wf:
        raise ErrorDeDominio(404)
    # PENDIENTE 90 (18-12-2026): el estado se validaba contra nada (500 al guardar uno inventado)
    # y la edición no dejaba rastro en la cadena de auditoría.
    if "status" in payload and payload["status"] not in {e.value for e in WorkflowStatus}:
        raise error(422, "valor_no_valido", valor=str(payload["status"])[:40])
    anterior = {"name": wf.name, "description": wf.description, "status": _valor(wf.status), "is_global": wf.is_global}
    for k, v in payload.items():
        if k == "trigger_conditions" and v is not None:
            v = json.dumps(v)
        if es_asignable(wf, k, CONTADORES_DEL_FLUJO):
            setattr(wf, k, v)
    if "steps" in payload:
        for s in wf.steps:
            db.delete(s)
        db.flush()
        for i, step_data in enumerate(payload["steps"]):
            step = WorkflowStep(
                workflow_id=wf.id, order=i,
                step_type=step_data.get("step_type", "action"),
                name=step_data.get("name"),
                config=json.dumps(step_data.get("config", {})),
                next_step_yes=step_data.get("next_step_yes"),
                next_step_no=step_data.get("next_step_no"),
            )
            db.add(step)
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    audit_log(db, usuario, "UPDATE", "automation_workflows", wf.id, wf.name, old_values=anterior,
              new_values={"name": wf.name, "description": wf.description, "status": _valor(wf.status),
                          "is_global": wf.is_global, "pasos": "steps" in payload})
    db.commit()
    wf = db.query(AutomationWorkflow).options(
        joinedload(AutomationWorkflow.steps), joinedload(AutomationWorkflow.project)
    ).filter(AutomationWorkflow.id == wf_id).first()
    return serialize_workflow(wf)


def list_workflows_all(db: Session) -> list:
    """Todos los flujos de la empresa (el filtro de empresa de la sesión los acota).

    PENDIENTE 90 (18-12-2026): cada flujo lleva el nombre de los webhooks entrantes que lo disparan
    (`webhooks`), sacados en una sola consulta más para toda la lista (sin N+1)."""
    workflows = db.query(AutomationWorkflow).options(
        joinedload(AutomationWorkflow.steps),
        joinedload(AutomationWorkflow.project),
    ).order_by(AutomationWorkflow.created_at.desc()).all()
    disparadores: dict[str, list[str]] = {}
    if workflows:
        filas = db.query(WebhookEntrante.workflow_id, WebhookEntrante.name).filter(
            WebhookEntrante.workflow_id.in_([w.id for w in workflows]),
        ).order_by(WebhookEntrante.name).all()
        for wf_id, nombre in filas:
            disparadores.setdefault(wf_id, []).append(nombre)
    return [{**serialize_workflow(w), "webhooks": disparadores.get(w.id, [])} for w in workflows]


def exigir_flujo(db: Session, wf_id: str) -> AutomationWorkflow:
    """El flujo de la empresa o 404 (el filtro de empresa de la sesión deja fuera los de otra)."""
    wf = db.query(AutomationWorkflow).filter(AutomationWorkflow.id == wf_id).first()
    if not wf:
        raise error(404, "no_encontrado", que="flujo")
    return wf


def delete_workflow(wf_id: str, db: Session, usuario: User | None = None) -> dict:
    wf = exigir_flujo(db, wf_id)
    # PENDIENTE 90 (18-12-2026): el borrado no dejaba rastro en la cadena de auditoría.
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    audit_log(db, usuario, "DELETE", "automation_workflows", wf.id, wf.name,
              old_values={"name": wf.name, "status": _valor(wf.status), "pasos": len(wf.steps)})
    db.delete(wf)
    db.commit()
    return {"ok": True}


def ejecutar_flujo_ahora(wf_id: str, context: dict, usuario: User, db: Session) -> dict:
    """Ejecuta el flujo ya (cola + proceso) y lo deja en la auditoría (PENDIENTE 90, 18-12-2026)."""
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    wf = exigir_flujo(db, wf_id)
    nombre = wf.name
    resultado = execute_workflow_now_record(wf_id, context, usuario.id, db)
    audit_log(db, usuario, "EXECUTE", "automation_workflows", wf_id, nombre,
              new_values={"procesados": resultado.get("processed", 0), "errores": resultado.get("errors", 0)})
    db.commit()
    return resultado


# ═══════════════════════════════════════════════════════════════════════════════
# SERIALIZERS
# ═══════════════════════════════════════════════════════════════════════════════

def serialize_workflow(w: AutomationWorkflow) -> dict:
    return {
        "id": w.id, "name": w.name, "description": w.description,
        "project_id": w.project_id,
        "project_name": w.project.name if w.project else None,
        "is_global": w.is_global, "status": w.status,
        "trigger_type": w.trigger_type,
        "trigger_conditions": json.loads(w.trigger_conditions) if w.trigger_conditions else None,
        "steps": [{
            "id": s.id, "order": s.order, "step_type": s.step_type,
            "name": s.name,
            "config": json.loads(s.config) if s.config else {},
            "next_step_yes": s.next_step_yes,
            "next_step_no": s.next_step_no,
        } for s in w.steps],
        "run_count": w.run_count or 0,
        "success_count": w.success_count or 0,
        "error_count": w.error_count or 0,
        "last_run_at": str(w.last_run_at)[:16] if w.last_run_at else None,
    }
