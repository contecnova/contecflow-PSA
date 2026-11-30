"""Versionado de conjuntos de datos de BI: instantáneas de lo sincronizado y diff entre ellas.

30-11-2026 (D4, una sola pieza por función): es EL versionado de datasets. El de
`/bi/platform/versioning/*` (instantáneas de un JSON que mandaba el cliente, sin datos) se retiró y
la pantalla de Plataforma de datos llama aquí. No es el versionado de métricas: ese es la huella
`version` y el historial auditado de cada métrica del catálogo (docs/MOTOR_ANALITICO.md §4 y §14.5).

Permisos (30-11-2026): las cuatro rutas piden `bi.administrar`, como leer lo que trajo un conector
(`/bi/etl/data/{id}`): una instantánea ES una copia de esos datos. Antes leer bastaba con la sesión.
Crear una instantánea deja `bi.versioning.snapshot` en la auditoría (sin las filas).
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.core.deps import requiere_capacidad
from app.core.responses import APIResponse
from app.models.user import User
from app.services import bi_data_versioning_service as svc

router = APIRouter(prefix="/bi/versioning", tags=["BI Data Versioning"])


class SnapshotIn(BaseModel):
    dataset_key: str = Field(..., min_length=1, max_length=120, description="Conector ETL, p. ej. «hubspot»")
    description: str = Field("", max_length=500)


def _org(current_user: User) -> str:
    return str(current_user.organization_id or "global")


@router.post("/snapshots", summary="Crear una instantánea versionada de un conjunto de datos", status_code=201)
def create_snapshot(
    payload: SnapshotIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("bi.administrar")),
):
    """Copia lo último que sincronizó el conector `dataset_key` como versión inmutable (máx. 50)."""
    from app.services.audit import audit_log

    entrada = svc.create_version_snapshot(
        db,
        org_id=_org(current_user),
        dataset_key=payload.dataset_key,
        description=payload.description,
        created_by=str(current_user.id),
    )
    audit_log(db, current_user, "CREATE", "bi_dataset_version", entrada.get("version_id"), payload.dataset_key,
              metadata={"evento": "bi.versioning.snapshot", "filas": entrada.get("record_count", 0)})
    db.commit()
    return APIResponse.ok(data=entrada)


@router.get("/snapshots", summary="Listar las versiones de un conjunto de datos")
def list_snapshots(
    dataset_key: str = Query(..., min_length=1, max_length=120),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("bi.administrar")),
):
    versions = svc.list_versions(db, org_id=_org(current_user), dataset_key=dataset_key)
    return APIResponse.ok(data={"dataset_key": dataset_key, "versions": versions, "count": len(versions)})


@router.get("/snapshots/{version_id}", summary="Datos de una versión concreta")
def get_snapshot(
    version_id: str,
    dataset_key: str = Query(..., min_length=1, max_length=120),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("bi.administrar")),
):
    return APIResponse.ok(data=svc.get_version_data(db, org_id=_org(current_user), dataset_key=dataset_key,
                                                    version_id=version_id))


@router.get("/diff", summary="Comparar dos versiones de un conjunto de datos")
def diff_versions(
    dataset_key: str = Query(..., min_length=1, max_length=120),
    v1: str = Query(..., description="version_id de la versión base"),
    v2: str = Query(..., description="version_id de la versión comparada"),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("bi.administrar")),
):
    return APIResponse.ok(data=svc.diff_versions(db, org_id=_org(current_user), dataset_key=dataset_key,
                                                 version_id_a=v1, version_id_b=v2))
