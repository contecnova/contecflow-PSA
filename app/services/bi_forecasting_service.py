"""
bi_forecasting_service.py — Time-series forecasting for BI dashboards.

Contrato de `/bi/forecasting/*`. Desde la F4 del motor analítico (29-11-2026) el cálculo
es el único del motor: `app/services/analitica/explicar/proyeccion.py` (Prophet y ARIMA si
están instalados; si no, Holt).

Supported methods:
  - linear_trend  : simple OLS trend extrapolation
  - holt           : Holt's double exponential smoothing
  - prophet_stub   : Prophet when available, fallback otherwise
"""
from __future__ import annotations

from typing import Any, Optional

from app.core.codigos_de_error import ErrorConCodigo
# F4 del motor analítico (29-11-2026): la aritmética de previsión es UNA, la del motor
# (`app/services/analitica/explicar/proyeccion.py`). Este módulo solo conserva el contrato
# de `/bi/forecasting/*` (métricas admitidas, nombres de método y forma de la respuesta).
from app.services.analitica.explicar import proyeccion as _proyeccion

_PROPHET_AVAILABLE = _proyeccion.PROPHET_DISPONIBLE
_STATSMODELS_AVAILABLE = _proyeccion.ARIMA_DISPONIBLE

SUPPORTED_METHODS = ["linear_trend", "holt", "arima", "prophet"]
SUPPORTED_METRICS = [
    "revenue", "margin", "tickets_open", "utilization",
    "tasks_overdue", "budget_used_pct", "active_projects",
]
_NOMBRE_DE_ANTES = {"tendencia": "linear_trend"}


def forecast(
    *,
    metric: str,
    values: list[float],
    timestamps: Optional[list[str]] = None,
    horizon: int = 6,
    method: str = "holt",
    freq: str = "M",
) -> dict[str, Any]:
    """Previsión de una serie con la forma de siempre (metric, method, horizon, history,
    forecast, lower_bound, upper_bound). El cálculo: `proyeccion.proyectar_serie`."""
    if metric not in SUPPORTED_METRICS:
        raise ErrorConCodigo("metrica_no_soportada", detail=f"Unsupported metric '{metric}'. Supported: {SUPPORTED_METRICS}", metrica=metric, opciones=SUPPORTED_METRICS)
    if method not in SUPPORTED_METHODS:
        raise ErrorConCodigo("metodo_no_soportado", detail=f"Unsupported method '{method}'. Supported: {SUPPORTED_METHODS}", metodo=method, opciones=SUPPORTED_METHODS)
    r = _proyeccion.proyectar_serie(values, horizon, method, fechas=timestamps, freq=freq, suelo=0.0)
    return {
        "metric": metric,
        "method": _NOMBRE_DE_ANTES.get(r["metodo"], r["metodo"]),
        "horizon": r["horizonte"],
        "freq": freq,
        "prophet_available": r["prophet_disponible"],
        "arima_available": r["arima_disponible"],
        "history": r["historia"],
        "forecast": r["prevision"],
        "lower_bound": r["inferior"],
        "upper_bound": r["superior"],
    }
