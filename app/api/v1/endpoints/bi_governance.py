from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, requiere_capacidad
from app.core.periodo import CON_HORA, Periodo, periodo
from app.core.ratelimit import limiter
from app.core.config import settings
from app.core.responses import APIListResponse, APIResponse
from app.db.session import get_db
from app.models.user import User
from app.services import bi_governance_service as svc
from app.core.codigos_de_error import error_http
from app.core.topes_de_texto import TextoCodigo
from app.core.constantes import MAX_LISTA_COMPLETA
import uuid as _uuid

router = APIRouter()

GOVERNANCE_CONFIG_KEY = "bi.governance.config"
GOVERNANCE_POLICIES_KEY = "bi.governance.policies"

_DEFAULT_CONFIG = {
    "require_approval_for_publish": False,
    "data_retention_days": 90,
}


class GovernanceConfigIn(BaseModel):
    require_approval_for_publish: Optional[bool] = None
    data_retention_days: Optional[int] = Field(None, ge=1, le=3650)


class PolicyIn(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    resource_type: str = Field(..., min_length=1, max_length=60)
    resource_id: str = Field(..., min_length=1, max_length=120)
    allowed_roles: list[TextoCodigo] = Field(default_factory=list)
    deny_roles: list[TextoCodigo] = Field(default_factory=list)


@router.get('/bi/governance/config', summary='Leer configuración de governance BI')
@limiter.limit(settings.RATE_LIMIT_LECTURA)
def get_governance_config(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("bi.administrar")),
):
    org_id = getattr(current_user, 'organization_id', None)
    return APIResponse.ok(data=svc._get_json(db, GOVERNANCE_CONFIG_KEY, org_id, _DEFAULT_CONFIG))


@router.put('/bi/governance/config', summary='Actualizar configuración de governance BI')
@limiter.limit(settings.RATE_LIMIT_ESCRITURA)
def update_governance_config(
    payload: GovernanceConfigIn,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("bi.administrar")),  # auditoria 2026-09: sensible: gobierno del dato
):
    org_id = getattr(current_user, 'organization_id', None)
    current = svc._get_json(db, GOVERNANCE_CONFIG_KEY, org_id, dict(_DEFAULT_CONFIG))
    if payload.require_approval_for_publish is not None:
        current["require_approval_for_publish"] = payload.require_approval_for_publish
    if payload.data_retention_days is not None:
        current["data_retention_days"] = payload.data_retention_days
    svc._set_json(db, GOVERNANCE_CONFIG_KEY, org_id, current, "BI governance config")
    return APIResponse.ok(data=current)


@router.get('/bi/governance/policies', summary='Listar políticas de acceso BI')
@limiter.limit(settings.RATE_LIMIT_LECTURA)
def list_policies(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("bi.administrar")),
):
    org_id = getattr(current_user, 'organization_id', None)
    policies = svc._get_json(db, GOVERNANCE_POLICIES_KEY, org_id, [])
    return APIListResponse.ok(items=policies)


@router.post('/bi/governance/policies', summary='Crear política de acceso BI', status_code=201)
@limiter.limit(settings.RATE_LIMIT_ESCRITURA)
def create_policy(
    payload: PolicyIn,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("bi.administrar")),  # auditoria 2026-09: sensible: gobierno del dato
):
    org_id = getattr(current_user, 'organization_id', None)
    policies = svc._get_json(db, GOVERNANCE_POLICIES_KEY, org_id, [])
    new_policy = {
        "id": str(_uuid.uuid4()),
        "name": payload.name,
        "resource_type": payload.resource_type,
        "resource_id": payload.resource_id,
        "allowed_roles": payload.allowed_roles,
        "deny_roles": payload.deny_roles,
        "created_at": svc._iso_now(),
    }
    policies.append(new_policy)
    svc._set_json(db, GOVERNANCE_POLICIES_KEY, org_id, policies, "BI governance policies")
    return APIResponse.ok(data=new_policy)


@router.get('/bi/governance/audit-log', summary='Consultar log de auditoría BI governance')
@limiter.limit(settings.RATE_LIMIT_LECTURA)
def get_audit_log(
    request: Request,
    # Periodo libre (16-11-2026): `desde`/`hasta` con hora; `days` sigue valiendo.
    p: Periodo = Depends(periodo(dias_por_defecto=30, granularidades=CON_HORA, serie=False,
                                 dias_alias_max=90)),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("bi.administrar")),
):
    org_id = getattr(current_user, 'organization_id', None)
    items = svc.get_access_history(db, organization_id=org_id, desde=p.desde, hasta=p.hasta)
    return APIResponse.ok(data={"items": items, "count": len(items), "periodo": p.a_dict()})


class LineageIn(BaseModel):
    source_table: str = Field(..., min_length=2, max_length=120)
    target_table: str = Field(..., min_length=2, max_length=120)
    # Opcional: la pantalla registra el enlace origen → destino sin SQL (revisión 2026-11: daba 422).
    transformation_sql: Optional[str] = Field(None, max_length=5000)


class FieldSensitivityIn(BaseModel):
    dataset_id: str = Field(..., min_length=1, max_length=120)
    field_name: str = Field(..., min_length=1, max_length=120)
    sensitivity_level: TextoCodigo = Field(..., pattern="^(public|internal|confidential|restricted)$")
    pii_fields: list[TextoCodigo] = Field(default_factory=list)
    requires_approval: bool = False


# Revisión 2026-11: fuera `POST /bi/governance/audit/access`. Dejaba escribir
# eventos de auditoría a mano (la pantalla mandaba uno inventado); los accesos
# los registra el sistema al ejecutar o exportar informes y en el Data Explorer.


@router.get('/bi/governance/audit/access', summary='Consultar auditoria BI por ventana temporal')
@limiter.limit(settings.RATE_LIMIT_LECTURA)
def list_access_history(
    request: Request,
    # Periodo libre (16-11-2026): `desde`/`hasta` con hora; `days` sigue valiendo.
    p: Periodo = Depends(periodo(dias_por_defecto=30, granularidades=CON_HORA, serie=False,
                                 dias_alias_max=90)),
    user_id: Optional[str] = Query(None),
    entity_type: Optional[str] = Query(None),
    action: Optional[str] = Query(None),
    limit: int = Query(200, ge=1, le=MAX_LISTA_COMPLETA),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("bi.administrar")),
):
    org_id = getattr(current_user, 'organization_id', None)
    items = svc.get_access_history(
        db,
        organization_id=org_id,
        desde=p.desde,
        hasta=p.hasta,
        user_id=user_id,
        entity_type=entity_type,
        action=action,
        limit=limit,
    )
    return APIResponse.ok(data={'items': items, 'count': len(items), 'periodo': p.a_dict()})


@router.get('/bi/governance/lineage', summary='Listar data lineage BI')
@limiter.limit(settings.RATE_LIMIT_LECTURA)
def list_lineage(
    request: Request,
    target_table: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("bi.administrar")),
):
    org_id = getattr(current_user, 'organization_id', None)
    items = svc.list_lineage(db, organization_id=org_id, target_table=target_table)
    return APIResponse.ok(data={'items': items, 'count': len(items)})


@router.post('/bi/governance/lineage', summary='Registrar/actualizar data lineage BI')
@limiter.limit(settings.RATE_LIMIT_ESCRITURA)
def track_lineage(
    payload: LineageIn,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("bi.administrar")),  # auditoria 2026-09: sensible: gobierno del dato
):
    org_id = getattr(current_user, 'organization_id', None)
    row = svc.track_data_lineage(
        db,
        organization_id=org_id,
        current_user=current_user,
        source_table=payload.source_table,
        target_table=payload.target_table,
        transformation_sql=payload.transformation_sql,
    )
    return APIResponse.ok(data={'ok': True, 'edge': row})


@router.get('/bi/governance/field-sensitivity', summary='Listar sensibilidad de campos BI')
@limiter.limit(settings.RATE_LIMIT_LECTURA)
def list_fields(
    request: Request,
    dataset_id: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("bi.administrar")),
):
    org_id = getattr(current_user, 'organization_id', None)
    items = svc.list_field_sensitivity(db, organization_id=org_id, dataset_id=dataset_id)
    return APIResponse.ok(data={'items': items, 'count': len(items)})


@router.delete('/bi/governance/field-sensitivity/{sensitivity_id}', summary='Quitar la sensibilidad de un campo BI')
@limiter.limit(settings.RATE_LIMIT_ESCRITURA)
def delete_field(
    sensitivity_id: str,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("bi.administrar")),
):
    if not svc.delete_field_sensitivity(db, organization_id=current_user.organization_id, sensitivity_id=sensitivity_id, current_user=current_user):
        raise error_http(404, "no_encontrado", detail="Clasificación de campo no encontrada", que="clasificacion_de_campo")
    return APIResponse.ok(data={'ok': True})


@router.put('/bi/governance/field-sensitivity', summary='Crear/actualizar sensibilidad de campo BI')
@limiter.limit(settings.RATE_LIMIT_ESCRITURA)
def upsert_field(
    payload: FieldSensitivityIn,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("bi.administrar")),  # auditoria 2026-09: sensible: gobierno del dato
):
    org_id = getattr(current_user, 'organization_id', None)
    try:
        row = svc.upsert_field_sensitivity(
            db,
            organization_id=org_id,
            dataset_id=payload.dataset_id,
            field_name=payload.field_name,
            sensitivity_level=payload.sensitivity_level,
            pii_fields=payload.pii_fields,
            requires_approval=payload.requires_approval,
            current_user=current_user,
        )
    except ValueError:
        raise error_http(400, "campo_no_valido_opciones", detail="sensitivity_level invalido", campo="sensitivity_level", opciones="public, internal, confidential, restricted")
    return APIResponse.ok(data={'ok': True, 'field': row})
