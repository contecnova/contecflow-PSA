"""
AI Governance Admin API — manage guardrail policies, view audit log, analytics.

Endpoints:
  POST   /ai-governance/policies                   — create policy
  GET    /ai-governance/policies                   — list policies
  GET    /ai-governance/policies/{id}              — get policy
  PATCH  /ai-governance/policies/{id}              — update policy
  DELETE /ai-governance/policies/{id}              — deactivate policy
  GET    /ai-governance/audit-log                  — paginated audit log
  GET    /ai-governance/audit-log/stats            — PII/block stats
  POST   /ai-governance/check/prompt               — test a prompt against policies
  POST   /ai-governance/check/output               — test output against policies
  GET    /ai-governance/pii-types                  — list supported PII entity types

Periodo libre (16-11-2026): `audit-log` y `audit-log/stats` aceptan
`desde`/`hasta` (con hora) ademas de los historicos `hours` y `days`.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, get_db, requiere_capacidad
from app.core.periodo import CON_HORA, Periodo, periodo
from app.core.responses import APIListResponse, APIResponse
from app.models.user import User
from app.core.abac_enforce import enforce_abac
from app.services.ai_governance import (
    check_prompt, check_output, _PII_PATTERNS,
    create_policy as svc_create_policy,
    list_policies as svc_list_policies,
    get_policy as svc_get_policy,
    update_policy as svc_update_policy,
    deactivate_policy as svc_deactivate_policy,
    get_audit_log as svc_get_audit_log,
    get_audit_stats as svc_get_audit_stats,
    get_org_id as _org,
)
from app.core.constantes import MAX_TAMANO_DE_PAGINA
from app.core.codigos_de_error import error_http
from app.core.topes_de_texto import TextoCodigo, TextoLargo, TextoNombre, largo_de_columna


# Auditoría 22-11-2026 (M9): `_permiso_de_gobierno` (guarda a mano: admin o superadmin)
# pasa a la capacidad `ia.administrar` (mismos roles), en la firma y LA PRIMERA,
# para que el 403 salga antes que el 422 del periodo (16-11-2026).

router = APIRouter(tags=["AI Governance"])


# _org delegated to ai_governance.get_org_id (see import above)


# ── Pydantic schemas ──────────────────────────────────────────────────────────

class PolicyIn(BaseModel):
    name: str = Field(max_length=largo_de_columna("ai_guardrail_policies.name"))
    description: Optional[TextoLargo] = None
    applies_to_modules: List[TextoNombre] = Field(default_factory=lambda: ["*"])
    applies_to_roles:   List[TextoCodigo] = Field(default_factory=lambda: ["*"])
    scope: str = Field("both", max_length=largo_de_columna("ai_guardrail_policies.scope"))
    action: str = Field("redact", max_length=largo_de_columna("ai_guardrail_policies.action"))
    pii_entity_types:   List[TextoCodigo] = Field(default_factory=list)
    redact_strategy: str = Field("mask", max_length=largo_de_columna("ai_guardrail_policies.redact_strategy"))
    forbidden_keywords: List[TextoNombre] = Field(default_factory=list)
    max_prompt_tokens: int = 0
    priority: int = 0
    is_active: bool = True


class PolicyUpdate(BaseModel):
    """All fields optional for partial PATCH updates."""
    name: Optional[str] = Field(None, max_length=largo_de_columna("ai_guardrail_policies.name"))
    description: Optional[TextoLargo] = None
    applies_to_modules: Optional[List[TextoNombre]] = None
    applies_to_roles:   Optional[List[TextoCodigo]] = None
    scope: Optional[str] = Field(None, max_length=largo_de_columna("ai_guardrail_policies.scope"))
    action: Optional[str] = Field(None, max_length=largo_de_columna("ai_guardrail_policies.action"))
    pii_entity_types:   Optional[List[TextoCodigo]] = None
    redact_strategy: Optional[str] = Field(None, max_length=largo_de_columna("ai_guardrail_policies.redact_strategy"))
    forbidden_keywords: Optional[List[TextoNombre]] = None
    max_prompt_tokens: Optional[int] = None
    priority: Optional[int] = None
    is_active: Optional[bool] = None


class PolicyOut(BaseModel):
    id: str
    name: str
    description: Optional[str] = None
    applies_to_modules: List[str]
    applies_to_roles:   List[str]
    scope: str
    action: str
    pii_entity_types:   List[str]
    redact_strategy: str
    forbidden_keywords: List[str]
    max_prompt_tokens: int
    priority: int
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True


class AuditLogOut(BaseModel):
    id: str
    user_id: Optional[str] = None
    module: str
    scope: str
    policy_id: Optional[str] = None
    action_taken: str
    pii_types_found: List[str]
    was_blocked: bool
    blocked_reason: Optional[str] = None
    original_length: int
    warnings: List[str]
    evaluated_at: datetime

    class Config:
        from_attributes = True


class CheckRequest(BaseModel):
    text: TextoLargo
    module: TextoCodigo = "nexusassist"


# ── Policy CRUD ───────────────────────────────────────────────────────────────

@router.post("/policies", response_model=APIResponse[PolicyOut], status_code=status.HTTP_201_CREATED)
def create_policy(
    body: PolicyIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("ia.administrar")),  # auditoria 2026-09: sensible: politicas y guardrails de IA
):
    _validate_policy(body)
    policy = svc_create_policy(
        db,
        org_id              = _org(current_user),
        created_by          = str(current_user.id),
        name                = body.name,
        description         = body.description,
        applies_to_modules  = body.applies_to_modules,
        applies_to_roles    = body.applies_to_roles,
        scope               = body.scope,
        action              = body.action,
        pii_entity_types    = body.pii_entity_types,
        redact_strategy     = body.redact_strategy,
        forbidden_keywords  = body.forbidden_keywords,
        max_prompt_tokens   = body.max_prompt_tokens,
        priority            = body.priority,
        is_active           = body.is_active,
        actor               = current_user,
    )
    return APIResponse.ok(data=PolicyOut.model_validate(policy))


@router.get("/policies", response_model=APIListResponse[PolicyOut])
def list_policies(
    active_only: bool = Query(False),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("ia.administrar")),
):
    policies = svc_list_policies(db, org_id=_org(current_user), active_only=active_only)
    items = [PolicyOut.model_validate(p) for p in policies]
    return APIListResponse.ok(items=items, total=len(items))


@router.get("/policies/{policy_id}", response_model=APIResponse[PolicyOut])
def get_policy(
    policy_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("ia.administrar")),
):
    p = svc_get_policy(db, policy_id=policy_id, org_id=_org(current_user))
    if not p:
        raise error_http(404, "no_encontrado", detail="Policy not found", que="politica")
    return APIResponse.ok(data=PolicyOut.model_validate(p))


@router.patch("/policies/{policy_id}", response_model=APIResponse[PolicyOut])
def update_policy(
    policy_id: str,
    body: PolicyUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("ia.administrar")),  # auditoria 2026-09: sensible: politicas y guardrails de IA
):
    p = svc_get_policy(db, policy_id=policy_id, org_id=_org(current_user))
    if not p:
        raise error_http(404, "no_encontrado", detail="Policy not found", que="politica")
    _validate_policy(body)
    p = svc_update_policy(db, p, {k: v for k, v in body.model_dump(exclude_unset=True).items()
                                  if v is not None or k == "description"}, actor=current_user)
    return APIResponse.ok(data=PolicyOut.model_validate(p))


@router.delete("/policies/{policy_id}")
def deactivate_policy(
    policy_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("ia.administrar")),  # auditoria 2026-09: sensible: politicas y guardrails de IA
):
    enforce_abac(db, current_user, "ai_governance_policy", policy_id, action="delete")
    p = svc_get_policy(db, policy_id=policy_id, org_id=_org(current_user))
    if not p:
        raise error_http(404, "no_encontrado", detail="Policy not found", que="politica")
    svc_deactivate_policy(db, p, actor=current_user)
    return APIResponse.ok(data={"ok": True, "deactivated": policy_id})


# ── Audit log ─────────────────────────────────────────────────────────────────

@router.get("/audit-log", response_model=APIListResponse[Dict[str, Any]])
def get_audit_log(
    _permiso: User = Depends(requiere_capacidad("ia.administrar")),
    module:       Optional[str] = Query(None),
    scope:        Optional[str] = Query(None),
    action_taken: Optional[str] = Query(None),
    was_blocked:  Optional[bool] = Query(None),
    user_id:      Optional[str] = Query(None),
    p: Periodo = Depends(periodo(dias_por_defecto=7, granularidades=CON_HORA, serie=False,
                                 alias_horas=("hours",))),
    page:         int = Query(1, ge=1),
    page_size:    int = Query(50, ge=1, le=MAX_TAMANO_DE_PAGINA),
    db: Session        = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    total, items = svc_get_audit_log(
        db, org_id=_org(current_user), since=p.desde, until=p.hasta,
        module=module, scope=scope, action_taken=action_taken,
        was_blocked=was_blocked, user_id=user_id,
        page=page, page_size=page_size,
    )
    personas = {i for i in (r.user_id for r in items) if i}
    nombres = dict(db.query(User.id, User.full_name).filter(User.id.in_(personas)).all()) if personas else {}
    return APIListResponse.ok(
        items=[{**AuditLogOut.model_validate(r).model_dump(), "user_name": nombres.get(r.user_id)} for r in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/audit-log/stats", summary="PII detection & blocking statistics")
def audit_stats(
    _permiso: User = Depends(requiere_capacidad("ia.administrar")),
    p: Periodo = Depends(periodo(dias_por_defecto=30, granularidades=CON_HORA, serie=False,
                                 dias_alias_max=365)),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    stats = svc_get_audit_stats(db, org_id=_org(current_user), since=p.desde, until=p.hasta)
    total = stats["total"]
    return APIResponse.ok(data={
        "periodo":            p.a_dict(),
        "window_days":        round(p.dias, 4),
        "total_evaluations":  total,
        "total_blocked":      stats["total_blocked"],
        "total_redacted":     stats["total_redacted"],
        "total_warned":       stats["total_warned"],
        "block_rate":         round(stats["total_blocked"] / total, 4) if total else 0,
        "by_module":          stats["by_module"],
        "top_pii_types":      [{"type": t, "count": c} for t, c in stats["top_pii"]],
    })


# ── Interactive check (admin test tool) ──────────────────────────────────────

@router.post("/check/prompt", summary="Test a prompt against active policies")
def test_prompt(
    body: CheckRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("ia.administrar")),  # auditoria 2026-09: sensible: politicas y guardrails de IA
):
    result = check_prompt(body.text, current_user, body.module, db)
    return APIResponse.ok(data={
        "allowed":      result.allowed,
        "action_taken": result.action_taken,
        "redacted_text":result.redacted_text,
        "pii_found":    [{"type": m.entity_type, "value_masked": f"{m.value[:2]}***"} for m in result.pii_found],
        "warnings":     result.warnings,
        "blocked_by":   result.blocked_by,
    })


@router.post("/check/output", summary="Test AI output against active policies")
def test_output(
    body: CheckRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("ia.administrar")),  # auditoria 2026-09: sensible: politicas y guardrails de IA
):
    result = check_output(body.text, current_user, body.module, db)
    return APIResponse.ok(data={
        "allowed":      result.allowed,
        "action_taken": result.action_taken,
        "redacted_text":result.redacted_text,
        "pii_found":    [{"type": m.entity_type, "value_masked": f"{m.value[:2]}***"} for m in result.pii_found],
        "warnings":     result.warnings,
        "blocked_by":   result.blocked_by,
    })


# ── PII type reference ────────────────────────────────────────────────────────

@router.get("/pii-types", summary="List supported PII entity types")
def pii_types():
    return APIResponse.ok(data={"pii_types": [label for label, _ in _PII_PATTERNS]})


# ── Validation helper ─────────────────────────────────────────────────────────

def _validate_policy(body: PolicyIn | PolicyUpdate) -> None:
    """Valores admitidos; en un cambio parcial, lo que no viene no se mira."""
    valid_scopes   = {"prompt", "output", "both"}
    valid_actions  = {"block", "redact", "warn", "log"}
    valid_strats   = {"mask", "hash", "partial", "remove"}
    valid_pii      = {label for label, _ in _PII_PATTERNS}

    if body.scope is not None and body.scope not in valid_scopes:
        raise error_http(422, "campo_no_valido_opciones", detail=f"scope must be one of {valid_scopes}", campo="scope", opciones=valid_scopes)
    if body.action is not None and body.action not in valid_actions:
        raise error_http(422, "campo_no_valido_opciones", detail=f"action must be one of {valid_actions}", campo="action", opciones=valid_actions)
    if body.redact_strategy is not None and body.redact_strategy not in valid_strats:
        raise error_http(422, "campo_no_valido_opciones", detail=f"redact_strategy must be one of {valid_strats}", campo="redact_strategy", opciones=valid_strats)
    for et in body.pii_entity_types or []:
        if et not in valid_pii:
            raise error_http(422, "ia_gobierno_pii_desconocido", detail=f"Unknown PII entity type: '{et}'", tipo=et)
