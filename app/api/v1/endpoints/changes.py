from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from typing import Optional, Any
from pydantic import BaseModel

from app.db.session import get_db
from app.core.deps import get_current_user, requiere_capacidad
from app.core.abac_enforce import enforce_abac
from app.core.responses import APIListResponse, APIResponse
from app.models.user import User
from app.models.resources import ChangeRequest
from app.services import change_service, politica_de_visibilidad
from app.services.cab_service import ventanas_de_cambio
from app.schemas.changes import CRIn, CRReview
from app.core.constantes import MAX_TAMANO_DE_PAGINA
from app.core.codigos_de_error import error_http, desde_valor
from app.services.textos_de_salida import texto

router = APIRouter()

# 30-11-2026: la etiqueta sale del catálogo (`cr.impacto.*`, `cr.estado.*`) en el idioma de la petición.
IMPACT_CFG = {
    "low":      {"color": "#00e5a0"},
    "medium":   {"color": "#00d4ff"},
    "high":     {"color": "#ffb800"},
    "critical": {"color": "#ff4757"},
}
STATUS_CFG = {
    "draft":         {"color": "#7a8aaa"},
    "submitted":     {"color": "#00d4ff"},
    "under_review":  {"color": "#ffb800"},
    "approved":      {"color": "#00e5a0"},
    "rejected":      {"color": "#ff4757"},
    "implemented":   {"color": "#7c3aed"},
}


class ChangeRequestOut(BaseModel):
    """Typed response schema — replaces the manual _cr_out() dict builder."""
    id: str
    code: str
    project_id: str
    title: str
    description: str
    justification: Optional[str] = None
    impact: str
    impact_label: str = ""
    impact_color: str = "#7a8aaa"
    cost_impact: Optional[float] = None
    schedule_impact_days: Optional[int] = None
    scope_impact: Optional[str] = None
    status: str
    status_label: str = ""
    status_color: str = "#7a8aaa"
    requested_by: Optional[str] = None
    requester_name: Optional[str] = None
    reviewed_by: Optional[str] = None
    approved_by: Optional[str] = None
    approver_name: Optional[str] = None
    submitted_at: Optional[str] = None
    approved_at: Optional[str] = None
    implemented_at: Optional[str] = None
    resolution_notes: Optional[str] = None
    created_at: Optional[str] = None
    project_name: Optional[str] = None
    project_code: Optional[str] = None

    @classmethod
    def from_orm_obj(cls, cr: "ChangeRequest", **extra: Any) -> "ChangeRequestOut":
        status_val = cr.status.value if hasattr(cr.status, "value") else cr.status
        impact_val = cr.impact.value if hasattr(cr.impact, "value") else cr.impact
        return cls(
            id=cr.id,
            code=cr.code,
            project_id=cr.project_id,
            title=cr.title,
            description=cr.description,
            justification=cr.justification,
            impact=impact_val,
            impact_label=texto(f"cr.impacto.{impact_val}") if impact_val in IMPACT_CFG else impact_val,
            impact_color=IMPACT_CFG.get(impact_val, {}).get("color", "#7a8aaa"),
            cost_impact=cr.cost_impact,
            schedule_impact_days=cr.schedule_impact_days,
            scope_impact=cr.scope_impact,
            status=status_val,
            status_label=texto(f"cr.estado.{status_val}") if status_val in STATUS_CFG else status_val,
            status_color=STATUS_CFG.get(status_val, {}).get("color", "#7a8aaa"),
            requested_by=cr.requested_by,
            requester_name=cr.requester.full_name if cr.requester else None,
            reviewed_by=cr.reviewed_by,
            approved_by=cr.approved_by,
            approver_name=cr.approver_user.full_name if cr.approver_user else None,
            submitted_at=str(cr.submitted_at) if cr.submitted_at else None,
            approved_at=str(cr.approved_at) if cr.approved_at else None,
            implemented_at=str(cr.implemented_at) if cr.implemented_at else None,
            resolution_notes=cr.resolution_notes,
            created_at=str(cr.created_at)[:10] if cr.created_at else None,
            **extra,
        )


@router.get("/all/pending", response_model=APIListResponse[ChangeRequestOut], summary="Todas las CRs pendientes")
def get_all_pending(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=MAX_TAMANO_DE_PAGINA),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("cambios.responsables")),
):
    crs = change_service.get_all_pending(db)
    result = [
        ChangeRequestOut.from_orm_obj(
            cr,
            project_name=cr.project.name if cr.project else "—",
            project_code=cr.project.code if cr.project else "—",
        ).model_dump()
        for cr in crs
    ]
    return APIListResponse.ok(items=result, page=page, page_size=page_size)



@router.get("/all/one/{cr_id}", summary="Una solicitud de cambio con su proyecto y sus ventanas")
def get_change_request(
    cr_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    cr = change_service.get_one(db, cr_id)
    if not cr:
        raise error_http(404, "no_encontrado", detail="CR no encontrada", que="solicitud_de_cambio")
    politica_de_visibilidad.exigir_proyecto_visible(db, current_user, cr.project_id)
    ficha = ChangeRequestOut.from_orm_obj(cr, project_name=cr.project.name if cr.project else None,
                                          project_code=cr.project.code if cr.project else None)
    return APIResponse.ok(data={**ficha.model_dump(), "windows": ventanas_de_cambio(db, cr.id)})


@router.get("/{project_id}", summary="Solicitudes de cambio de un proyecto")
def get_change_requests(
    project_id: str,
    status: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    crs = change_service.list_by_project(db, project_id, status=status)
    return APIResponse.ok(data={
        "change_requests": [ChangeRequestOut.from_orm_obj(cr).model_dump() for cr in crs],
        "summary": {
            "total": len(crs),
            "pending": sum(1 for cr in crs if cr.status in ["submitted", "under_review"]),
            "approved": sum(1 for cr in crs if cr.status == "approved"),
            "total_cost_impact": sum(cr.cost_impact or 0 for cr in crs if cr.status == "approved"),
            "total_schedule_impact": sum(cr.schedule_impact_days or 0 for cr in crs if cr.status == "approved"),
        }
    })


@router.post("/{project_id}", summary="Crear solicitud de cambio")
def create_change_request(
    project_id: str,
    payload: CRIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("cambios.responsables")),  # auditoria 2026-09: sus hermanas del fichero usan esa guarda
):
    cr = change_service.create_change_request(
        db,
        project_id=project_id,
        requested_by=current_user.id,
        **payload.model_dump(),
    )
    return APIResponse.ok(data=ChangeRequestOut.from_orm_obj(cr).model_dump())


@router.patch("/{project_id}/{cr_id}", summary="Actualizar CR")
def update_change_request(
    project_id: str,
    cr_id: str,
    payload: CRIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("cambios.responsables")),  # auditoria 2026-09: sus hermanas del fichero usan esa guarda
):
    cr = change_service.get_by_id(db, cr_id, project_id=project_id)
    if not cr:
        raise error_http(404, "no_encontrado", detail="CR no encontrada", que="solicitud_de_cambio")
    if cr.status not in ["draft", "submitted"]:
        raise error_http(400, "cr_solo_borrador_o_enviada", detail="Solo se pueden editar CRs en borrador o enviadas")
    cr = change_service.update_change_request(db, cr, **payload.model_dump(exclude_unset=True))
    return APIResponse.ok(data=ChangeRequestOut.from_orm_obj(cr).model_dump())


@router.post("/{project_id}/{cr_id}/submit", summary="Enviar CR para revisión")
def submit_cr(
    project_id: str,
    cr_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("cambios.responsables")),  # auditoria 2026-09: sus hermanas del fichero usan esa guarda
):
    cr = change_service.get_by_id(db, cr_id)
    if not cr:
        raise error_http(404, "no_encontrado", detail="CR no encontrada", que="solicitud_de_cambio")
    if cr.status != "draft":
        raise error_http(400, "cr_solo_borrador", detail="Solo se pueden enviar CRs en borrador")
    cr = change_service.submit_change_request(db, cr)
    return APIResponse.ok(data={"message": texto("cr.enviada"), "status": cr.status})


@router.post("/{project_id}/{cr_id}/review", summary="Aprobar o rechazar CR")
def review_cr(
    project_id: str,
    cr_id: str,
    payload: CRReview,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("cambios.responsables")),
):
    cr = change_service.get_by_id(db, cr_id)
    if not cr:
        raise error_http(404, "no_encontrado", detail="CR no encontrada", que="solicitud_de_cambio")
    if cr.status not in ["submitted", "under_review"]:
        raise error_http(400, "cr_solo_enviada", detail="Solo se pueden revisar CRs enviadas")
    from app.services.approval_engine._base import exigir_que_no_sea_suyo
    exigir_que_no_sea_suyo(db, cr.requested_by, current_user, "change_request", cr.id)
    cr = change_service.review_change_request(
        db, cr,
        approved=payload.approved,
        reviewer_id=current_user.id,
        resolution_notes=payload.resolution_notes,
    )
    return APIResponse.ok(data={"message": texto("ok.cr_aprobada") if payload.approved else texto("ok.cr_rechazada"), "status": cr.status})


@router.post("/{project_id}/{cr_id}/implement", summary="Marcar CR como implementada")
def implement_cr(
    project_id: str,
    cr_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("cambios.responsables")),
):
    cr = change_service.get_by_id(db, cr_id)
    if not cr:
        raise error_http(404, "no_encontrado", detail="CR no encontrada", que="solicitud_de_cambio")
    if cr.status != "approved":
        raise error_http(400, "cr_solo_aprobada", detail="Solo se pueden implementar CRs aprobadas")
    change_service.implement_change_request(db, cr)
    return APIResponse.ok(data={"message": "CR marcada como implementada"})


@router.delete("/{project_id}/{cr_id}", summary="Eliminar CR")
def delete_cr(
    project_id: str,
    cr_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("cambios.responsables")),
):
    cr = change_service.get_by_id(db, cr_id)
    if not cr:
        raise error_http(404, "no_encontrado", detail="CR no encontrada", que="solicitud_de_cambio")
    enforce_abac(db, current_user, "change_request", cr_id, action="delete")
    try:
        change_service.delete_change_request(db, cr)
    except ValueError as e:
        raise desde_valor(400, e)
    return APIResponse.ok(data={"ok": True, "message": texto("ok.cr_eliminada")})
