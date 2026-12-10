"""BI Platform endpoints.

Platform-scale APIs: connector marketplace, custom connector
framework and governance lineage (dataset versioning: `/bi/versioning/*`).
"""
from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, requiere_capacidad
from app.core.responses import APIListResponse, APIResponse
from app.db.session import get_db
from app.models.user import User
from app.core.abac_enforce import enforce_abac
from app.services import bi_platform_service as svc
from app.core.codigos_de_error import error_http, desde_valor
from app.core.topes_de_texto import TextoCodigo

router = APIRouter()






class LineageEdgeIn(BaseModel):
    source_table: str = Field(..., min_length=2, max_length=120)
    target_table: str = Field(..., min_length=2, max_length=120)
    transformation_sql: str = Field(..., min_length=2, max_length=4000)


class AccessAuditIn(BaseModel):
    entity_type: str = Field(..., min_length=2, max_length=40)
    entity_id: str = Field(..., min_length=1, max_length=120)
    action: str = Field(..., min_length=2, max_length=40)
    extra: Optional[dict[str, Any]] = None


class FieldSensitivityIn(BaseModel):
    dataset_id: str = Field(..., min_length=1, max_length=120)
    field_name: str = Field(..., min_length=1, max_length=120)
    sensitivity_level: TextoCodigo = Field(..., pattern="^(public|internal|confidential|restricted)$")
    pii_types: Optional[list[TextoCodigo]] = Field(default_factory=list)
    requires_approval: bool = False














@router.get("/bi/platform/governance/lineage", summary="Lineage + auditoría BI Platform")
def phase3_governance_lineage(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    org_id = getattr(current_user, "organization_id", None)
    return APIResponse.ok(data=svc.get_lineage(db, organization_id=org_id))


@router.post("/bi/platform/governance/lineage/edges", summary="Crear/actualizar edge de lineage")
def phase3_upsert_lineage_edge(
    payload: LineageEdgeIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("bi.administrar")),  # auditoria 2026-09: sensible: plataforma de datos
):
    org_id = getattr(current_user, "organization_id", None)
    return APIResponse.ok(data=svc.upsert_lineage_edge(
        db,
        organization_id=org_id,
        source_table=payload.source_table,
        target_table=payload.target_table,
        transformation_sql=payload.transformation_sql,
        current_user=current_user,
    ))


@router.post("/bi/platform/governance/audit/access", summary="Registrar acceso en auditoría BI")
def phase3_log_access(
    payload: AccessAuditIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("bi.administrar")),  # auditoria 2026-09: sensible: plataforma de datos
):
    org_id = getattr(current_user, "organization_id", None)
    return APIResponse.ok(data=svc.log_access_event(
        db,
        organization_id=org_id,
        current_user=current_user,
        entity_type=payload.entity_type,
        entity_id=payload.entity_id,
        action=payload.action,
        extra=payload.extra,
    ))


# 30-11-2026 (D4): retiradas `/bi/platform/versioning/{dataset_key}/snapshots|diff` (3 rutas). El versionado
# de conjuntos de datos es uno: `/bi/versioning/*` (`bi_data_versioning`).


# ── Field-level sensitivity ───────────────────────────────────────────────────

@router.get("/bi/platform/governance/field-sensitivity", summary="Listar clasificación de sensibilidad de campos BI")
def phase3_list_field_sensitivity(
    dataset_id: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    org_id = getattr(current_user, "organization_id", None)
    items = svc.list_field_sensitivity(db, organization_id=org_id, dataset_id=dataset_id)
    return APIListResponse.ok(items=items)


@router.put("/bi/platform/governance/field-sensitivity", summary="Crear/actualizar clasificación de sensibilidad de campo")
def phase3_upsert_field_sensitivity(
    payload: FieldSensitivityIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("bi.administrar")),  # auditoria 2026-09: sensible: plataforma de datos
):
    org_id = getattr(current_user, "organization_id", None)
    try:
        row = svc.upsert_field_sensitivity(
            db,
            organization_id=org_id,
            dataset_id=payload.dataset_id,
            field_name=payload.field_name,
            sensitivity_level=payload.sensitivity_level,
            pii_types=payload.pii_types,
            requires_approval=payload.requires_approval,
            current_user=current_user,
        )
    except ValueError as e:
        raise desde_valor(400, e)
    return APIResponse.ok(data={"ok": True, "field": row})


@router.delete("/bi/platform/governance/field-sensitivity/{sensitivity_id}", summary="Eliminar clasificación de sensibilidad de campo")
def phase3_delete_field_sensitivity(
    sensitivity_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("bi.administrar")),  # auditoria 2026-09: sensible: plataforma de datos
):
    enforce_abac(db, current_user, "bi_field_sensitivity", sensitivity_id, action="delete")
    org_id = getattr(current_user, "organization_id", None)
    deleted = svc.delete_field_sensitivity(db, organization_id=org_id, sensitivity_id=sensitivity_id)
    if not deleted:
        raise error_http(404, "no_encontrado", detail="Clasificación de campo no encontrada", que="clasificacion_de_campo")
    return APIResponse.ok(data={"ok": True})


@router.get("/bi/platform/governance/field-sensitivity/summary", summary="Resumen de clasificación de sensibilidad BI")
def phase3_field_sensitivity_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    org_id = getattr(current_user, "organization_id", None)
    return APIResponse.ok(data=svc.get_sensitivity_summary(db, organization_id=org_id))
