"""Shared constants for BI Smart Alerts: setting keys and supported metrics."""
from __future__ import annotations

RULES_KEY = "bi.smart_alerts.rules"
LOG_KEY = "bi.smart_alerts.log"
CUSTOM_METRICS_KEY = "bi.custom_metrics"

# F5 del motor analítico (29-11-2026): las 133 métricas de alerta son métricas de SERIE del catálogo
# único (`app/data/analitica/metricas_series.yaml`, clave `serie_<clave>`, textos es/en/zh). Este
# diccionario (clave de alerta → etiqueta en castellano) se lee de ahí: mismas claves, mismo orden.
from app.services.analitica.catalogo.fichas import metricas_de_alerta as _metricas_de_alerta  # noqa: E402

SUPPORTED_METRICS = _metricas_de_alerta()

SUPPORTED_CONDITIONS = ["threshold_above", "threshold_below", "trend_up", "trend_down", "anomaly"]
