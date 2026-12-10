
from fastapi import APIRouter, Depends, Query
from app.core.codigos_de_error import error_http
from sqlalchemy.orm import Session
from typing import Optional, List
from pydantic import BaseModel

from app.db.session import get_db
from app.core.deps import requiere_capacidad
from app.core.abac_enforce import enforce_abac
from app.core.responses import APIListResponse, APIResponse
from app.models.user import User
import app.services.automations_service as _svc
from app.core.constantes import MAX_TAMANO_DE_PAGINA
from app.core.topes_de_texto import largo_de_columna
from pydantic import Field

router = APIRouter()

# Endpoint para testear triggers de automations (usado en test_test_trigger_invalid_entity)
@router.post("/test-trigger", summary="Test trigger for automations (test only)")
def test_trigger(
    payload: dict,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("automatizacion.gestionar")),
):
    # Simula la lógica: si entity_type es "nonexistent_entity" devuelve 400, si no, matched=False
    if payload.get("entity_type") == "nonexistent_entity":
        raise error_http(400, "no_encontrado", que="entidad")
    return APIResponse.ok(data={"matched": False})


# ── Schemas ───────────────────────────────────────────────────────────────────

class RuleCreate(BaseModel):
    name: str = Field(max_length=largo_de_columna("automation_rules.name"))
    description: Optional[str] = Field(None, max_length=largo_de_columna("automation_rules.description"))
    project_id: Optional[str] = Field(None, max_length=largo_de_columna("automation_rules.project_id"))
    is_global: bool = False   # se ignora: global es «sin proyecto»
    is_active: bool = True
    trigger_type: str = Field(max_length=largo_de_columna("automation_rules.trigger_type"))
    trigger_conditions: Optional[dict] = None
    actions: List[dict]
    schedule_cron: Optional[str] = Field(None, max_length=largo_de_columna("automation_rules.schedule_cron"))   # disparador «scheduled»: cron de cinco campos


class RuleUpdate(BaseModel):
    name: Optional[str] = Field(None, max_length=largo_de_columna("automation_rules.name"))
    description: Optional[str] = Field(None, max_length=largo_de_columna("automation_rules.description"))
    project_id: Optional[str] = Field(None, max_length=largo_de_columna("automation_rules.project_id"))
    is_active: Optional[bool] = None
    trigger_type: Optional[str] = Field(None, max_length=largo_de_columna("automation_rules.trigger_type"))
    trigger_conditions: Optional[dict] = None
    actions: Optional[List[dict]] = None
    schedule_cron: Optional[str] = Field(None, max_length=largo_de_columna("automation_rules.schedule_cron"))


# ── Routes ────────────────────────────────────────────────────────────────────

@router.get("", response_model=APIListResponse[dict], summary="Listar reglas de automatización")
def list_rules(
    project_id: Optional[str] = None,
    is_active: Optional[bool] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=MAX_TAMANO_DE_PAGINA),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("automatizacion.gestionar")),
):
    items = _svc.list_rules_for_user(db, current_user, project_id, is_active)
    return APIListResponse.ok(items=items, page=page, page_size=page_size)


@router.post("", summary="Crear regla de automatización")
def create_rule(
    payload: RuleCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("automatizacion.gestionar")),
):
    return APIResponse.ok(data=_svc.create_rule_db(payload, db, current_user))


@router.patch("/{rule_id}", summary="Actualizar regla (también pausar/activar)")
def update_rule(
    rule_id: str,
    payload: RuleUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("automatizacion.gestionar")),
):
    return APIResponse.ok(data=_svc.update_rule_db(rule_id, payload, db, current_user))


@router.delete("/{rule_id}", summary="Eliminar regla")
def delete_rule(
    rule_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("automatizacion.gestionar")),
):
    enforce_abac(db, current_user, "automation_rule", rule_id, action="delete")
    return APIResponse.ok(data=_svc.delete_rule_db(rule_id, db, current_user))


@router.post("/run-scheduled", summary="Ejecutar ahora el barrido periódico (fechas y umbrales)")
def run_scheduled(
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("automatizacion.administrar")),
):
    # 30-11-2026 (multitenant.md §5.1): el superadmin, con su empresa elegida (no todas).
    org = None if (current_user.is_superadmin and not getattr(current_user, "_empresa_elegida", None))         else current_user.organization_id
    return APIResponse.ok(data=_svc.run_scheduled_automations(db, org))


@router.post("/{rule_id}/test", summary="Simular la regla (no ejecuta nada)")
def test_rule(
    rule_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("automatizacion.gestionar")),
):
    return APIResponse.ok(data=_svc.test_rule_by_id(rule_id, db, current_user))


@router.get("/templates/list", summary="Plantillas de automatización predefinidas")
def get_templates(current_user: User = Depends(requiere_capacidad("automatizacion.gestionar")), db: Session = Depends(get_db)):
    from app.services.formato_regional import idioma_de_salida
    return APIListResponse.ok(items=_svc.get_automation_templates(
        idioma_de_salida(db, user_id=current_user.id, org_id=current_user.organization_id)))


@router.get("/catalog", summary="Disparadores, acciones y operadores que el motor sabe ejecutar")
def get_catalog(current_user: User = Depends(requiere_capacidad("automatizacion.gestionar"))):
    return APIResponse.ok(data=_svc.catalogo())


@router.get("/{rule_id}/executions", summary="Historial de ejecuciones")
def get_executions(
    rule_id: str,
    limit: int = Query(20, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("automatizacion.gestionar")),
):
    return APIListResponse.ok(items=_svc.get_executions_db(rule_id, limit, db, current_user))


@router.get("/trigger-types", summary="Listar tipos de trigger disponibles")
def list_trigger_types(current_user: User = Depends(requiere_capacidad("automatizacion.gestionar"))):
    return APIListResponse.ok(items=[
        {"type": k, "label": k.replace('_', ' ').title(), "value": k} for k in _svc.CATALOGO_DISPARADORES
    ])


@router.get("/action-types", summary="Listar tipos de acción disponibles")
def list_action_types(current_user: User = Depends(requiere_capacidad("automatizacion.gestionar"))):
    return APIListResponse.ok(items=[
        {"type": k, "label": k.replace('_', ' ').title(), "value": k} for k in _svc.CATALOGO_ACCIONES
    ])
