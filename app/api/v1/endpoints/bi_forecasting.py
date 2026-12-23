"""
bi_forecasting.py — BI Forecasting REST endpoints.

Routes:
  POST /bi/forecast                 — run a forecast for a metric series
  GET  /bi/forecast/metrics         — list supported metrics and methods
  POST /bi/forecast/multi           — batch forecast (multiple metrics in one call)
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, requiere_capacidad
from app.core.ratelimit import limiter
from app.core.config import settings
from app.core.responses import APIResponse
from app.db.session import get_db
from app.models.user import User
from app.services import bi_forecasting_service as svc
from app.core import timeutil
from app.core.codigos_de_error import ErrorConCodigo, desde_valor
from app.core.topes_de_texto import TextoCodigo, TextoNombre
from app.core.resumen_de_error import resumen_de_error

router = APIRouter()


class ForecastIn(BaseModel):
    metric: TextoNombre = Field(..., description="Metric key to forecast")
    values: list[float] = Field(default_factory=list, min_length=0, max_length=120)
    timestamps: Optional[list[TextoCodigo]] = Field(None, description="ISO date strings (required for prophet method)")
    horizon: int = Field(6, ge=1, le=36)
    method: TextoCodigo = Field("holt", description="linear_trend | holt | prophet")
    freq: TextoCodigo = Field("M", description="M=monthly, W=weekly, D=daily")
    periods: Optional[int] = Field(None, ge=1, le=36)


class MultiForecastIn(BaseModel):
    forecasts: list[ForecastIn] = Field(default_factory=list, min_length=0, max_length=10)
    metrics: list[TextoCodigo] = Field(default_factory=list, min_length=0, max_length=10)
    method: Optional[TextoCodigo] = None
    periods: Optional[int] = None


@router.get("/bi/forecast/metrics", summary="Métricas y métodos de forecasting soportados")
@limiter.limit(settings.RATE_LIMIT_LECTURA)
def get_forecast_metrics(
    request: Request,
    current_user: User = Depends(get_current_user),
):
    return APIResponse.ok(data={
        "metrics": svc.SUPPORTED_METRICS,
        "methods": svc.SUPPORTED_METHODS,
        "prophet_available": svc._PROPHET_AVAILABLE,
        "arima_available": svc._STATSMODELS_AVAILABLE,
    })


@router.post("/bi/forecast", summary="Ejecutar forecast para una serie de métricas")
@limiter.limit(settings.RATE_LIMIT_IA_ANALISIS)
def run_forecast(
    request: Request,
    body: ForecastIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("bi.usar")),  # auditoria 2026-09: dominio: analitica interna
):
    try:
        return APIResponse.ok(data=_pronosticar(body, db, current_user))
    except ValueError as exc:
        raise desde_valor(422, exc)


def _pronosticar(body: ForecastIn, db: Session, current_user: User) -> dict:
    """Pronostico de una metrica. Un dato invalido lanza `ValueError`.

    Segunda auditoria 2026-11: el lote (`/bi/forecast/multi`) llamaba al
    endpoint `run_forecast`, que convierte `ValueError` en `HTTPException`
    422; el lote capturaba `ValueError`, asi que una metrica mala tiraba el
    lote entero. Ademas cada metrica gastaba un turno del limite de llamadas
    del endpoint individual. Ahora los dos usan esta funcion.
    """
    method = body.method
    if method == "linear":
        method = "linear_trend"

    metric = body.metric
    metric_aliases = {
        "tickets": "tickets_open",
        "hours": "utilization",
        "response_time": "budget_used_pct",
    }
    metric = metric_aliases.get(metric, metric)

    values = list(body.values or [])
    if not values:
        # import tardío: los tests sustituyen `_fetch_metric_series`
        from app.services.bi_smart_alerts_service import _fetch_metric_series

        org_id = getattr(current_user, "organization_id", None)
        values = _fetch_metric_series(db, metric, org_id)

    if len(values) < 2:
        raise ErrorConCodigo("prevision_pocos_datos", detail="At least 2 historical values required")

    horizon = body.periods or body.horizon
    timestamps = body.timestamps
    if method == "prophet" and not timestamps:
        # Synthesize monthly timestamps ending at the current month (handles
        # len(values) > 12 correctly, unlike a fixed-year/month formatting).
        _today = timeutil.today()
        _base = _today.year * 12 + (_today.month - 1)
        _n = len(values)
        timestamps = []
        for _i in range(_n):
            _idx = _base - (_n - 1 - _i)
            _y, _m = divmod(_idx, 12)
            timestamps.append(f"{_y:04d}-{_m + 1:02d}-01")

    result = svc.forecast(
        metric=metric,
        values=values,
        timestamps=timestamps,
        horizon=horizon,
        method=method,
        freq=body.freq,
    )
    return result


@router.post("/bi/forecast/multi", summary="Batch forecast para múltiples métricas")
@limiter.limit(settings.RATE_LIMIT_IA_PREGUNTA)
def run_multi_forecast(
    request: Request,
    body: MultiForecastIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("bi.usar")),  # auditoria 2026-09: dominio: analitica interna
):
    items = list(body.forecasts or [])
    if not items and body.metrics:
        items = [
            ForecastIn(metric=metric, method=body.method or "holt", periods=body.periods or 6)
            for metric in body.metrics
        ]

    results = []
    errors = []
    for item in items:
        try:
            results.append(_pronosticar(item, db, current_user))
        except ValueError as exc:
            errors.append({"metric": item.metric, **resumen_de_error(exc)})
    return APIResponse.ok(data={"results": results, "forecasts": results, "errors": errors, "total": len(results)})
