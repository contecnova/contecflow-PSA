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

from fastapi import APIRouter, Body, Depends, Query
from app.core.constantes import MAX_TAMANO_DE_PAGINA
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
    # PENDIENTE 78 (13-12-2026): el lote se calcula de verdad en bloque (`ml_trainer.predict_projects`) y devuelve
    # `lote_max`: el cliente reparte lo que no cupo en lotes de ese tamaño (antes, una petición por proyecto).
    ids = body.get("project_ids") if isinstance(body, dict) else None
    if isinstance(ids, list):
        from app.core.config import settings
        tope = max(1, int(settings.PREDICTIONS_BATCH_MAX))
        unicos = list(dict.fromkeys(str(i) for i in ids if i))[:tope]
        return APIResponse.ok(data={"items": _predicciones(db, current_user, unicos), "lote_max": tope})

    project_id = body.get("project_id") if isinstance(body, dict) else None

    if not project_id:
        return APIResponse.ok(data={
            "error": "Missing project_id in request body",
            "risk_level": "unknown",
            "can_predict": False,
        })

    # Con error, 200 con la marca en vez de 422 (evita avisos en bucle en la pantalla).
    return APIResponse.ok(data=_predicciones(db, current_user, [str(project_id)])[str(project_id)])


def _predicciones(db: Session, current_user: User, project_ids: list) -> dict:
    """``{project_id: lo que devuelve la petición de ese proyecto}`` (también el «no se puede predecir»).

    PENDIENTE 78 (13-12-2026): cada predicción pasa por la caché común (`app.core.cache_compartida`) durante
    `PREDICCIONES_CACHE_TTL_S`; lo que falta se calcula EN BLOQUE (`ml_trainer.predict_projects`). La clave lleva la
    empresa que ve la sesión (`rls.tenant_de`), la del usuario (su modelo) y si es superadmin (la comprobación de
    ámbito), además del proyecto.
    """
    from app.core import cache_compartida as cache
    from app.core.config import settings
    from app.db.rls import tenant_de

    superadmin = bool(getattr(current_user, "is_superadmin", False))
    ttl = int(settings.PREDICCIONES_CACHE_TTL_S or 0)
    vista = tenant_de(db.info) or None

    def partes(pid: str) -> dict:
        return {"p": pid, "org": current_user.organization_id, "su": superadmin}

    salida = {pid: cache.obtener(_CACHE_PREDICCION, vista, partes(pid)) for pid in project_ids} if ttl > 0 else {}
    faltan = [pid for pid in project_ids if salida.get(pid) is None]
    if faltan:
        resultados = ml_trainer.predict_projects(db, faltan, current_user.organization_id, is_superadmin=superadmin)
        for pid, r in resultados.items():
            valor = ({"project_id": pid, "error": r["error"], "risk_level": "unknown", "can_predict": False}
                     if "error" in r else r)
            if ttl > 0:
                cache.guardar(_CACHE_PREDICCION, vista, valor, ttl_s=ttl, partes=partes(pid))
            salida[pid] = valor
    return {pid: salida[pid] for pid in project_ids}


_CACHE_PREDICCION = "predicciones.riesgo"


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
    limit: int = Query(50, ge=1, le=MAX_TAMANO_DE_PAGINA),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return APIListResponse.ok(items=ml_trainer.get_prediction_logs(db, current_user.organization_id, project_id=project_id, limit=limit))
