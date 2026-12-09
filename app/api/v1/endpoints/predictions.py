"""
predictions.py — ML-powered project overrun predictions.

Prefix: /predictions  (set in delivery.py)

Routes:
  POST /overrun-risk           — predict single project
  GET  /portfolio-risk         — risk summary across all active projects
  POST /train                  — manually trigger model retraining
  GET  /models                 — list trained models for current org
  GET  /logs                   — recent prediction logs
"""
import logging

from fastapi import APIRouter, Body, Depends
from sqlalchemy.orm import Session
from typing import Optional, Dict, Any

from app.db.session import get_db
from app.core.deps import get_current_user, requiere_capacidad
from app.core.responses import APIListResponse, APIResponse
from app.models.user import User
from app.services import ml_trainer

logger = logging.getLogger(__name__)

router = APIRouter(tags=["AI Predictions"])


@router.post("/overrun-risk", summary="Predicción ML de sobrecosto/retraso por proyecto")
def overrun_risk(
    body: Dict[str, Any] = Body(default_factory=dict),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("analitica.usar")),  # auditoria 2026-09: excepcion revisada: calcula una prediccion
):
    # Audit #C7: endpoint converted from async→def. It only does DB work; the
    # previous async wrapper forced sync ORM calls onto the event loop. FastAPI
    # now runs this in the threadpool. Body is parsed by FastAPI/Pydantic.
    # PENDIENTE 55 (rendimiento): `project_ids` → {project_id: predicción} en una sola petición (la lista de
    # proyectos pedía una por tarjeta). Tope: PREDICTIONS_BATCH_MAX.
    ids = body.get("project_ids") if isinstance(body, dict) else None
    if isinstance(ids, list):
        from app.core.config import settings
        unicos = list(dict.fromkeys(str(i) for i in ids if i))[: max(1, int(settings.PREDICTIONS_BATCH_MAX))]
        return APIResponse.ok(data={"items": {pid: _prediccion(db, current_user, pid) for pid in unicos}})

    project_id = body.get("project_id") if isinstance(body, dict) else None

    if not project_id:
        return APIResponse.ok(data={
            "error": "Missing project_id in request body",
            "risk_level": "unknown",
            "can_predict": False,
        })

    # Con error, 200 con la marca en vez de 422 (evita avisos en bucle en la pantalla).
    return APIResponse.ok(data=_prediccion(db, current_user, project_id))


def _prediccion(db: Session, current_user: User, project_id: str) -> dict:
    """Lo mismo que devuelve la petición de un proyecto (también el «no se puede predecir»)."""
    result = ml_trainer.predict_project(
        db, project_id, current_user.organization_id,
        is_superadmin=bool(getattr(current_user, "is_superadmin", False)),
    )
    if "error" in result:
        return {"project_id": project_id, "error": result["error"], "risk_level": "unknown", "can_predict": False}
    return result


@router.get("/portfolio-risk", summary="Resumen de riesgo de toda la cartera de proyectos")
def portfolio_risk(
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("analitica.responsables")),
):
    return APIResponse.ok(data=ml_trainer.portfolio_risk_summary(
        db,
        current_user.organization_id,
        is_superadmin=bool(getattr(current_user, "is_superadmin", False)),
    ))


@router.post("/train", summary="Reentrenar modelo ML de predicción")
def train_model(
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("analitica.responsables")),
):
    result = ml_trainer.train_model(db, current_user.organization_id)
    return APIResponse.ok(data=result)


@router.get("/models", summary="Listar versiones del modelo ML")
def list_models(
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("analitica.responsables")),
):
    return APIListResponse.ok(items=ml_trainer.list_models(db, current_user.organization_id))


@router.get("/logs", summary="Historial de predicciones ML")
def prediction_logs(
    project_id: Optional[str] = None,
    limit: int = 50,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return APIListResponse.ok(items=ml_trainer.get_prediction_logs(db, current_user.organization_id, project_id=project_id, limit=limit))
