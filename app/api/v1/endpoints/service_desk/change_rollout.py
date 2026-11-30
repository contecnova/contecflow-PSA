"""
change_rollout.py — Advanced change rollout planning endpoints.

Routes:
  GET  /sd/changes/{cr_id}/rollout-plans            — list plans for a CR
  POST /sd/changes/{cr_id}/rollout-plans            — create rollout plan
  GET  /sd/changes/rollout-plans/{plan_id}          — get plan detail
  POST /sd/changes/rollout-plans/{plan_id}/approve  — approve plan
  POST /sd/changes/rollout-plans/{plan_id}/advance-phase — advance to next phase
  POST /sd/changes/rollout-plans/simulate           — what-if impact simulation
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, requiere_capacidad
from app.core.ratelimit import limiter
from app.core.responses import APIListResponse, APIResponse
from app.db.session import get_db
from app.models.user import User
from app.core.codigos_de_error import desde_valor
from app.services.service_desk.change_rollout_service import (
    create_rollout_plan,
    get_plan,
    list_plans,
    approve_plan,
    advance_phase,
    simulate_impact,
)

router = APIRouter(tags=["Service Desk - Change Rollout"])


class RolloutPhaseIn(BaseModel):
    name: str
    description: str = ""
    target_pct: int = Field(100, ge=1, le=100, description="% of users/services in this phase")
    gate_criteria: list[str] = Field(default_factory=list)
    duration_minutes: int = Field(30, ge=5)


class CommunicationItemIn(BaseModel):
    stakeholder_group: str
    channel: str = Field("email", description="email | slack | teams | sms | jira")
    message_template: str = ""
    send_at: Optional[str] = None


class TestChecklistItemIn(BaseModel):
    test_name: str
    required: bool = True
    automated: bool = False


class CreateRolloutPlanIn(BaseModel):
    title: str | None = Field(None, min_length=3, max_length=300)
    name: str | None = Field(None, min_length=1, max_length=300)
    rollout_phases: list[RolloutPhaseIn] = Field(default_factory=list, min_length=0, max_length=20)
    phases: list[dict] = Field(default_factory=list)
    rollback_steps: list[str] = Field(default_factory=list)
    rollback_plan: str | None = None
    testing_checklist: list[TestChecklistItemIn] = Field(default_factory=list)
    communication_plan: list[CommunicationItemIn] = Field(default_factory=list)
    maintenance_window_start: Optional[str] = None
    maintenance_window_end: Optional[str] = None


class AdvancePhaseIn(BaseModel):
    phase_notes: Optional[str] = None


class SimulateImpactIn(BaseModel):
    affected_services: list[str] = Field(default_factory=list)
    affected_users_count: int = Field(0, ge=0)
    change_type: str = Field("normal", pattern="^(standard|normal|emergency)$")
    rollout_phases: list[dict] = Field(default_factory=list)


# Auditoria 2026-08. Estas dos rutas de compatibilidad estaban DESPUES de
# `/changes/{cr_id}/rollout-plans`, que tapaba a `/changes/rollout-plans`
# con `cr_id="rollout-plans"`: la peticion acababa en el detalle de un CR y
# respondia **404 «Change request no encontrado»** — el endpoint era
# inalcanzable y el mensaje mandaba a buscar un CR que falta.
#
# Los segmentos literales van antes que los `{parametro}` de la misma
# posicion.
# D-08 (30-11-2026): alias obsoletos, fuera de OpenAPI (docs/integraciones/RUTAS_OBSOLETAS.md).
@router.get("/change/rollout-plans", summary="Listar planes de rollout (compat legacy)", deprecated=True, include_in_schema=False)
@router.get("/changes/rollout-plans", summary="Listar planes de rollout (compat)", deprecated=True, include_in_schema=False)
@limiter.limit("60/minute")
def list_rollout_plans_compat(
    request: Request,
    cr_id: Optional[str] = Query(None),
    change_request_id: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    org_id = getattr(current_user, "organization_id", None)
    target_cr = change_request_id or cr_id
    items = list_plans(db, org_id=org_id, change_request_id=target_cr)
    return APIListResponse.ok(items=items)


@router.get("/changes/{cr_id}/rollout-plans", summary="Listar planes de rollout de un CR")
@limiter.limit("60/minute")
def list_rollout_plans(
    request: Request,
    cr_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    org_id = getattr(current_user, "organization_id", None)
    items = list_plans(db, org_id=org_id, change_request_id=cr_id)
    return APIListResponse.ok(items=items)


@router.post("/changes/{cr_id}/rollout-plans", summary="Crear plan de rollout para CR", status_code=201)
@limiter.limit("20/minute")
def create_plan(
    request: Request,
    cr_id: str,
    body: CreateRolloutPlanIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("sd.gestionar")),  # auditoria 2026-09: dominio: gestion del cambio
):
    org_id = getattr(current_user, "organization_id", None)
    phases = [p.model_dump() for p in body.rollout_phases] if body.rollout_phases else list(body.phases or [])
    if not phases:
        phases = [{"name": "Deploy", "description": "Main rollout phase", "target_pct": 100, "steps": []}]

    rollback_steps = list(body.rollback_steps or [])
    if body.rollback_plan and not rollback_steps:
        rollback_steps = [line.strip() for line in body.rollback_plan.splitlines() if line.strip()]

    return APIResponse.ok(data=create_rollout_plan(
        db,
        org_id=org_id,
        change_request_id=cr_id,
        title=body.title or body.name or "Rollout plan",
        rollout_phases=phases,
        rollback_steps=rollback_steps,
        testing_checklist=[t.model_dump() for t in body.testing_checklist],
        communication_plan=[c.model_dump() for c in body.communication_plan],
        maintenance_window_start=body.maintenance_window_start,
        maintenance_window_end=body.maintenance_window_end,
        created_by=current_user.id,
    ))


@router.get("/changes/rollout-plans/{plan_id}", summary="Detalle de un plan de rollout")
@limiter.limit("60/minute")
def get_rollout_plan(
    request: Request,
    plan_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    org_id = getattr(current_user, "organization_id", None)
    try:
        return APIResponse.ok(data=get_plan(db, org_id=org_id, plan_id=plan_id))
    except ValueError as exc:
        raise desde_valor(404, exc)


@router.post("/changes/rollout-plans/{plan_id}/approve", summary="Aprobar plan de rollout")
@router.post("/changes/{cr_id}/rollout-plans/{plan_id}/approve", summary="Aprobar plan de rollout (compat)")
@limiter.limit("20/minute")
def approve_rollout_plan(
    request: Request,
    plan_id: str,
    cr_id: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("sd.gestionar")),  # auditoria 2026-09: dominio: gestion del cambio
):
    org_id = getattr(current_user, "organization_id", None)
    try:
        return APIResponse.ok(data=approve_plan(db, org_id=org_id, plan_id=plan_id, approver_user_id=current_user.id,
                                                  approver=current_user))
    except ValueError as exc:
        raise desde_valor(404, exc)


@router.post("/changes/rollout-plans/{plan_id}/advance-phase", summary="Avanzar al siguiente fase de rollout")
@router.post("/changes/{cr_id}/rollout-plans/{plan_id}/advance-phase", summary="Avanzar al siguiente fase de rollout (compat)")
@limiter.limit("20/minute")
def advance_rollout_phase(
    request: Request,
    plan_id: str,
    body: Optional[AdvancePhaseIn] = None,
    cr_id: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("sd.gestionar")),  # auditoria 2026-09: dominio: gestion del cambio
):
    org_id = getattr(current_user, "organization_id", None)
    try:
        return APIResponse.ok(data=advance_phase(db, org_id=org_id, plan_id=plan_id, phase_notes=body.phase_notes if body else None))
    except ValueError as exc:
        raise desde_valor(400, exc)


@router.post("/changes/rollout-plans/simulate", summary="Simulación de impacto de rollout (what-if)")
@router.post("/changes/{cr_id}/rollout-plans/{plan_id}/simulate", summary="Simulación de impacto de rollout (compat)")
@limiter.limit("30/minute")
def simulate_rollout_impact(
    request: Request,
    body: Optional[SimulateImpactIn] = None,
    cr_id: Optional[str] = None,
    plan_id: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("sd.gestionar")),  # auditoria 2026-09: dominio: gestion del cambio
):
    org_id = getattr(current_user, "organization_id", None)
    if body is None and plan_id:
        plan = get_plan(db, org_id=org_id, plan_id=plan_id)
        simulation = simulate_impact(
            affected_services=[phase.get("name", "phase") for phase in plan.get("rollout_phases", [])],
            affected_users_count=sum(int(phase.get("target_pct", 0)) for phase in plan.get("rollout_phases", [])) * 10,
            change_type="normal",
            rollout_phases=plan.get("rollout_phases", []),
        )
        plan["simulation"] = simulation
        from app.services.service_desk.change_rollout_service import _get, _set

        plans = _get(db, org_id)
        plans[plan_id] = plan
        _set(db, org_id, plans)
        return APIResponse.ok(data={"simulation": simulation, "impact": simulation, "plan_id": plan_id})

    payload = body or SimulateImpactIn()
    simulation = simulate_impact(
        affected_services=payload.affected_services,
        affected_users_count=payload.affected_users_count,
        change_type=payload.change_type,
        rollout_phases=payload.rollout_phases,
    )
    return APIResponse.ok(data={"simulation": simulation, "impact": simulation})
