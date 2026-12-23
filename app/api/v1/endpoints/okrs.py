"""OKRs — Objectives & Key Results."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from typing import Optional

from app.db.session import get_db
from app.core.deps import get_current_user, requiere_capacidad
from app.core.abac_enforce import enforce_abac
from app.core.responses import APIListResponse, APIResponse
from app.models.user import User, UserRole
from app.services import okr_service
from app.services.okr_service import (
    serialize_kr as _ser_kr,
    serialize_objective as _ser_objective,
    sync_kr_from_tasks as _sync_kr_from_tasks,
)
from app.schemas.okrs import ObjectiveIn, KeyResultIn, ObjectiveUpdate, KeyResultUpdate, OKRCheckinIn as CheckinIn
from app.core import timeutil
from app.core.constantes import MAX_TAMANO_DE_PAGINA
from app.core.codigos_de_error import error_http

router = APIRouter(tags=["OKRs"])


# ── Objectives CRUD ───────────────────────────────────────────────────────────
@router.get("", response_model=APIListResponse[dict], summary="Listar objetivos")
def list_objectives(
    year: int = Query(default=None),
    period: Optional[str] = None,
    status: Optional[str] = None,
    owner_id: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int | None = Query(None, ge=1, le=MAX_TAMANO_DE_PAGINA),
    db: Session = Depends(get_db),
    cu: User = Depends(get_current_user),
):
    objectives = okr_service.list_objectives(
        db,
        year=year or timeutil.today().year,   # PENDIENTE 114: el año de quien pide
        period=period,
        status=status,
        owner_id=owner_id,
        is_superadmin=cu.is_superadmin,
        organization_id=cu.organization_id,
    )
    items = [_ser_objective(o) for o in objectives]
    return APIListResponse.pagina(items, page, page_size)


@router.post("", summary="Crear objetivo", status_code=201)
def create_objective(payload: ObjectiveIn, db: Session = Depends(get_db),
                     cu: User = Depends(requiere_capacidad("okr.gestionar"))):
    obj = okr_service.create_objective(db, payload.model_dump())
    return APIResponse.ok(data={"id": obj.id, "title": obj.title})


@router.patch("/{obj_id}", summary="Actualizar objetivo")
def update_objective(obj_id: str, payload: ObjectiveUpdate,
                     db: Session = Depends(get_db), cu: User = Depends(requiere_capacidad("okr.gestionar"))):
    obj = okr_service.get_objective(db, obj_id)
    if not obj:
        raise error_http(404, "no_encontrado", detail="Objetivo no encontrado", que="objetivo")
    obj = okr_service.update_objective(db, obj, payload.model_dump(exclude_unset=True))
    return APIResponse.ok(data={"id": obj.id})


@router.delete("/{obj_id}", summary="Eliminar objetivo (soft delete)")
def delete_objective(obj_id: str, db: Session = Depends(get_db),
                     cu: User = Depends(requiere_capacidad("okr.gestionar"))):
    """Delete (soft) an OKR objective. Blocked if active Key Results exist."""
    enforce_abac(db, cu, "okr", obj_id, action="delete")
    obj = okr_service.get_objective(db, obj_id)
    if not obj:
        raise error_http(404, "no_encontrado", detail="Objetivo no encontrado", que="objetivo")
    result = okr_service.delete_objective(db, obj)
    if not result["ok"]:
        raise error_http(400, "no_se_puede_eliminar", detail=result["message"], motivo=result["message"])
    return APIResponse.ok(data=result)


# ── Key Results CRUD ──────────────────────────────────────────────────────────
@router.post("/key-results", summary="Añadir Key Result", status_code=201)
def create_kr(payload: KeyResultIn, db: Session = Depends(get_db),
              cu: User = Depends(requiere_capacidad("okr.gestionar"))):
    obj = okr_service.get_objective(db, payload.objective_id)
    if not obj:
        raise error_http(404, "no_encontrado", detail="Objetivo no encontrado", que="objetivo")
    kr = okr_service.create_kr(db, payload.model_dump())
    return APIResponse.ok(data=_ser_kr(kr))


@router.patch("/key-results/{kr_id}", summary="Actualizar Key Result")
def update_kr(kr_id: str, payload: KeyResultUpdate,
              db: Session = Depends(get_db), cu: User = Depends(requiere_capacidad("okr.gestionar"))):
    kr = okr_service.get_key_result(db, kr_id)
    if not kr:
        raise error_http(404, "no_encontrado", detail="KR no encontrado", que="resultado_clave")
    kr = okr_service.update_kr(db, kr, payload.model_dump(exclude_unset=True))
    return APIResponse.ok(data=_ser_kr(kr))


@router.delete("/key-results/{kr_id}", summary="Eliminar Key Result (soft delete)")
def delete_kr(kr_id: str, db: Session = Depends(get_db),
              cu: User = Depends(requiere_capacidad("okr.gestionar"))):
    """Delete (soft) a Key Result from its objective."""
    enforce_abac(db, cu, "kr", kr_id, action="delete")
    kr = okr_service.get_key_result(db, kr_id)
    if not kr:
        raise error_http(404, "no_encontrado", detail="KR no encontrado", que="resultado_clave")
    result = okr_service.delete_kr(db, kr)
    return APIResponse.ok(data=result)


# ── Check-ins ─────────────────────────────────────────────────────────────────
@router.post("/key-results/{kr_id}/checkin", summary="Registrar progreso", status_code=201)
def checkin_kr(kr_id: str, payload: CheckinIn,
    _rol: User = Depends(requiere_capacidad("okr.usar")),  # auditoria 2026-09: excepcion revisada: avance del propio KR
               db: Session = Depends(get_db), cu: User = Depends(get_current_user)):
    kr = okr_service.get_key_result(db, kr_id)
    if not kr:
        raise error_http(404, "no_encontrado", detail="KR no encontrado", que="resultado_clave")
    # Revisión 2026-11: avanza el KR su responsable, el del objetivo o un gestor.
    duenos = {kr.owner_id, getattr(kr.objective, "owner_id", None)}
    if cu.id not in duenos and cu.role not in (UserRole.admin, UserRole.pm, UserRole.team_lead):
        raise error_http(403, "okr_solo_responsable", detail="Sólo el responsable del KR o de su objetivo registra su avance")
    kr = okr_service.checkin_kr(db, kr, payload.value, payload.note, cu.id)
    return APIResponse.ok(data={"progress": kr.progress, "current_value": kr.current_value})


# ── Project→Task cascade sync ─────────────────────────────────────────────────
@router.post(
    "/key-results/{kr_id}/sync-from-tasks",
    summary="Sincronizar KR con progreso de tareas del proyecto vinculado",
    status_code=200,
)
def sync_kr_from_tasks(
    kr_id: str,
    db: Session = Depends(get_db),
    cu: User = Depends(requiere_capacidad("okr.gestionar")),
):
    return APIResponse.ok(data=_sync_kr_from_tasks(kr_id, cu.id, db))
