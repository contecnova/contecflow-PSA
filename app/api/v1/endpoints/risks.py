from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from typing import Optional

from app.db.session import get_db
from app.core.deps import get_current_user, requiere_capacidad
from app.core.abac_enforce import enforce_abac
from app.core.responses import APIResponse, APIListResponse
from app.models.user import User
from app.services import politica_de_visibilidad, risk_service
from app.services.risk_scoring import matriz_de_niveles, risk_level, risk_score
from app.services.risk_service import (
    serialize_risk as _risk_out,
)
from app.schemas.risks import RiskIn, RiskUpdate
from app.core.codigos_de_error import error_http
from app.services.textos_de_salida import texto

router = APIRouter()


@router.get("/all/portfolio", response_model=APIListResponse[dict], summary="Riesgos de toda la cartera")
def get_portfolio_risks(
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("proyectos.responsables")),
):
    risks = risk_service.get_portfolio_risks(db)
    result = []
    for r in risks:
        d = _risk_out(r)
        d["project_name"] = r.project.name if r.project else "—"
        d["project_code"] = r.project.code if r.project else "—"
        result.append(d)
    return APIListResponse.ok(items=result)



@router.get("/all/one/{risk_id}", response_model=APIResponse[dict], summary="Un riesgo por su id, con su proyecto")
def get_risk_anywhere(risk_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """PENDIENTE 88: los enlaces (`/risks?id=`) no saben de qué proyecto es. Se ve si se ve su proyecto."""
    risk = risk_service.get_risk_by_id(db, risk_id)
    if not risk:
        raise error_http(404, "no_encontrado", detail="Riesgo no encontrado", que="riesgo")
    politica_de_visibilidad.exigir_proyecto_visible(db, current_user, risk.project_id)
    return APIResponse.ok(data={**_risk_out(risk), "project_name": risk.project and risk.project.name,
                                "project_code": risk.project and risk.project.code})


@router.get("/all/scale", response_model=APIResponse[dict], summary="Escala de riesgos: nivel por probabilidad e impacto")
def get_risk_scale(_u: User = Depends(get_current_user)):
    return APIResponse.ok(data=matriz_de_niveles())


@router.get("/{project_id}", summary="Registro de riesgos de un proyecto")
def get_risks(
    project_id: str,
    status: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    risks = risk_service.get_risks_by_project(db, project_id, status=status)
    result = [_risk_out(r) for r in risks]

    # Summary
    by_level = {}
    for r in result:
        lvl = r["risk_level"]
        by_level[lvl] = by_level.get(lvl, 0) + 1

    return APIResponse.ok(data={
        "risks": result,
        "summary": {
            "total": len(result),
            "open": sum(1 for r in result if r["status"] not in ["closed", "materialized"]),
            "by_level": by_level,
            "critical_count": by_level.get("critical", 0),
            "high_count": by_level.get("high", 0),
        }
    })


@router.post("/{project_id}", summary="Crear riesgo")
def create_risk(
    project_id: str,
    payload: RiskIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("proyectos.dirigir")),  # auditoria 2026-09: dominio: riesgos de proyecto
):
    risk = risk_service.create_risk(
        db,
        project_id=project_id,
        identified_by=current_user.id,
        **payload.model_dump(),
    )
    return APIResponse.ok(data=_risk_out(risk))


@router.get("/{project_id}/{risk_id}", summary="Detalle de un riesgo")
def get_risk(
    project_id: str,
    risk_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Auditoria 2026-08 (hallazgo 37): esta ruta **no existia**.

    `risksApi` tiene listar, crear, actualizar y borrar; la lectura de uno era
    la unica sin ruta. `risk_service.get_risk(db, risk_id, project_id)` ya
    existia — la usan el `PATCH` y el `DELETE` de abajo — asi que aqui no se
    escribe consulta nueva.

    **Sin comprobacion de rol, a proposito.** Editar y borrar exigen admin o PM;
    leer, no: quien puede ver el registro de riesgos del proyecto
    (`GET /{project_id}`, que tampoco la tiene) puede ver uno de ellos. Anadir
    un rol aqui seria mas estricto que el listado y dejaria la lectura de uno
    por detras de la lectura de todos.
    """
    risk = risk_service.get_risk(db, risk_id, project_id)
    if not risk:
        raise error_http(404, "no_encontrado", detail="Riesgo no encontrado", que="riesgo")
    return APIResponse.ok(data=_risk_out(risk))


@router.patch("/{project_id}/{risk_id}", summary="Actualizar riesgo")
def update_risk(
    project_id: str,
    risk_id: str,
    payload: RiskUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("proyectos.dirigir")),  # auditoria 2026-09: dominio: riesgos de proyecto
):
    risk = risk_service.get_risk(db, risk_id, project_id)
    if not risk:
        raise error_http(404, "no_encontrado", detail="Riesgo no encontrado", que="riesgo")
    risk = risk_service.update_risk(db, risk, payload.model_dump(exclude_unset=True))
    return APIResponse.ok(data=_risk_out(risk))


@router.delete("/{project_id}/{risk_id}", summary="Eliminar riesgo")
def delete_risk(
    project_id: str,
    risk_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("proyectos.dirigir")),  # auditoria 2026-09: dominio: riesgos de proyecto
):
    risk = risk_service.get_risk(db, risk_id, project_id)
    if not risk:
        raise error_http(404, "no_encontrado", detail="Riesgo no encontrado", que="riesgo")
    enforce_abac(db, current_user, "risk", risk_id, action="delete")
    risk_service.delete_risk(db, risk)
    return APIResponse.ok(data={"ok": True, "message": texto("ok.riesgo_eliminado")})
_risk_level = risk_level
_risk_score = risk_score
