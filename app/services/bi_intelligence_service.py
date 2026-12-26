"""BI Intelligence service orchestration.

Advanced analytics layer focused on:
- ML forecasting and anomaly signals
- Third-party connector management (configuration + sync metadata)
- Scheduled delivery observability

The service persists Intelligence state in AppSetting JSON blobs scoped by org,
so it can evolve without immediate schema migrations.
"""
from __future__ import annotations

import json
import logging
import math
from collections import defaultdict
from datetime import date, datetime, timezone
from typing import Any, Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.imputation import Imputation
from app.models.project import FACTURACION_PRECIO_CERRADO, FACTURACION_RETAINER, Project
from app.models.settings import AppSetting
from app.core import timeutil

logger = logging.getLogger(__name__)
from app.services.scheduled_reports import execute_report_now, resumen_de_programas
from app.models.billing_reports import Invoice
from app.services.analitica.explicar.anomalias import puntuaciones_z
from app.services.analitica.explicar.proyeccion import proyectar_serie, tendencia
from app.services.ingreso_por_contrato import va_por_contrato
from app.services.margen_de_proyectos import cifras_por_tramo
from app.services.riesgo_de_proyecto import vigentes
from datetime import date as _date, timedelta as _td



def _iso_now() -> str:
    # import tardío: los tests sustituyen `utcnow_aware`
    from app.core.timeutil import utcnow_aware  # PENDIENTE 146: un único reloj
    return utcnow_aware().isoformat()


def _setting_row(db: Session, key: str, organization_id: Optional[str]) -> Optional[AppSetting]:
    q = db.query(AppSetting).filter(AppSetting.key == key)
    if organization_id:
        q = q.filter(AppSetting.organization_id == organization_id)
    else:
        q = q.filter(AppSetting.organization_id.is_(None))
    return q.first()


def _get_json(db: Session, key: str, organization_id: Optional[str], default: Any) -> Any:
    row = _setting_row(db, key, organization_id)
    if not row or not row.value:
        return default
    try:
        return json.loads(row.value)
    except Exception:
        logger.warning("Failed to decode JSON for AppSetting key=%s org=%s", key, organization_id, exc_info=True)
        return default


def _set_json(db: Session, key: str, organization_id: Optional[str], value: Any, description: str) -> None:
    payload = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    row = _setting_row(db, key, organization_id)
    if not row:
        row = AppSetting(
            key=key,
            organization_id=organization_id,
            description=description,
            value=payload,
        )
        db.add(row)
    else:
        row.value = payload
        if not row.description:
            row.description = description
    db.commit()


def _month_key(d: date) -> str:
    return f"{d.year:04d}-{d.month:02d}"


def _facturado_sin_tarifa(db: Session, organization_id: Optional[str], desde: date) -> list:
    """(fecha de emision, base imponible, proyecto) de las facturas de proyectos sin tarifa por hora."""
    q = (
        db.query(Invoice.issue_date, Invoice.subtotal, Invoice.project_id)
        .outerjoin(Project, Project.id == Invoice.project_id)
        .filter(Invoice.issue_date >= desde,
                Invoice.status.notin_(["draft", "cancelled"]),
                (Project.id.is_(None)) | (Project.billing_rate.is_(None)) | (Project.billing_rate == 0))
    )
    if organization_id:
        q = q.filter(Invoice.organization_id == organization_id)
    return [f for f in q.all() if f[0]]


def _ingreso_por_contrato(db: Session, organization_id: Optional[str], desde: date, hasta: date) -> dict:
    """``{proyecto: {mes: ingreso}}`` de los proyectos a precio cerrado y con cuota (los demás no están)."""
    q = db.query(Project).filter(Project.billing_type.in_([FACTURACION_PRECIO_CERRADO, FACTURACION_RETAINER]))
    if organization_id:
        q = q.filter(Project.organization_id == organization_id)
    proyectos = [p for p in q.all() if va_por_contrato(p)]
    datos, _, _ = cifras_por_tramo(db, proyectos, desde, hasta, clave=_month_key, tramos=[], por_meses=True)
    return {p.id: {mes: c["revenue"] for mes, c in datos[p.id].items()} for p in proyectos}


def _month_series(db: Session, organization_id: Optional[str], months_history: int = 12) -> list[dict[str, Any]]:
    today = timeutil.today()
    start_year = today.year - 1
    start = date(start_year, today.month, 1)

    q = (
        db.query(
            Imputation.date,
            func.sum(Imputation.hours),
            func.sum(Imputation.cost_amount),
            Imputation.is_billable,
            Project.billing_rate,
            Imputation.project_id,
        )
        .join(Project, Project.id == Imputation.project_id)
        .filter(Imputation.date >= start)
        .group_by(Imputation.date, Imputation.is_billable, Project.billing_rate, Imputation.project_id)     # PENDIENTE 89: suma la base
    )
    if organization_id:
        q = q.filter(Project.organization_id == organization_id)

    # PENDIENTE 173: el ingreso de los de precio cerrado y cuota sale de su contrato, no de horas × tarifa.
    por_contrato = _ingreso_por_contrato(db, organization_id, start, today)
    buckets: dict[str, dict[str, float]] = defaultdict(lambda: {"revenue": 0.0, "cost": 0.0, "hours": 0.0})

    for d, hours, cost_amount, is_billable, billing_rate, pid in q.all():
        if not d:
            continue
        key = _month_key(d)
        hrs = float(hours or 0)
        cost = float(cost_amount or 0)
        rate = float(billing_rate or 0)
        rev = hrs * rate if is_billable and pid not in por_contrato else 0.0
        buckets[key]["hours"] += hrs
        buckets[key]["cost"] += cost
        buckets[key]["revenue"] += rev

    # Auditoria 2026-11: el ingreso solo salia de horas x tarifa, y sin tarifa
    # (precio cerrado, o tarifa sin rellenar) era 0 siempre: la prevision de
    # ingresos, las anomalias y el margen del BI daban 0 con 26.499 € facturados.
    # Los proyectos sin tarifa por hora cuentan lo facturado, por mes de emision.
    for d, importe, pid in _facturado_sin_tarifa(db, organization_id, start):
        if pid not in por_contrato:
            buckets[_month_key(d)]["revenue"] += float(importe or 0)
    for meses in por_contrato.values():
        for mes, importe in meses.items():
            buckets[mes]["revenue"] += importe

    # Fill last N months in chronological order
    out: list[dict[str, Any]] = []
    year = today.year
    month = today.month
    for _ in range(months_history):
        key = f"{year:04d}-{month:02d}"
        b = buckets.get(key, {"revenue": 0.0, "cost": 0.0, "hours": 0.0})
        out.append(
            {
                "month": key,
                "revenue": round(float(b["revenue"]), 2),
                "cost": round(float(b["cost"]), 2),
                "hours": round(float(b["hours"]), 2),
            }
        )
        month -= 1
        if month == 0:
            month = 12
            year -= 1
    out.reverse()
    return out


def _linear_regression_forecast(values: list[float], points_ahead: int) -> list[float]:
    """Tendencia lineal con suelo 0: el cálculo único del motor (F4, `explicar/proyeccion.py`)."""
    return tendencia([float(v or 0) for v in values], points_ahead, minimo=0.0)


def _next_month_label(base: str, offset: int) -> str:
    year, month = base.split("-")
    y = int(year)
    m = int(month)
    for _ in range(offset):
        m += 1
        if m > 12:
            y += 1
            m = 1
    return f"{y:04d}-{m:02d}"


def ml_forecast_revenue(
    db: Session,
    *,
    organization_id: Optional[str],
    months_ahead: int = 6,
) -> dict[str, Any]:
    history = _month_series(db, organization_id, months_history=12)
    revenue_values = [float(m["revenue"] or 0) for m in history]

    pred = _linear_regression_forecast(revenue_values, max(1, months_ahead))

    # Basic confidence interval from residual stddev (if enough data)
    residual_std = 0.0
    if len(revenue_values) >= 3:
        residuals = [abs(revenue_values[i] - revenue_values[max(0, i - 1)]) for i in range(1, len(revenue_values))]
        if residuals:
            mu = sum(residuals) / len(residuals)
            var = sum((r - mu) ** 2 for r in residuals) / max(1, len(residuals) - 1)
            residual_std = math.sqrt(var)

    last_month = history[-1]["month"] if history else datetime.now(timezone.utc).strftime("%Y-%m")
    forecast = []
    for i, value in enumerate(pred, start=1):
        low = max(0.0, value - 1.64 * residual_std)
        high = value + 1.64 * residual_std
        forecast.append(
            {
                "month": _next_month_label(last_month, i),
                "predicted_revenue": round(value, 2),
                "lower_bound": round(low, 2),
                "upper_bound": round(high, 2),
            }
        )

    return {
        "generated_at": _iso_now(),
        "months_ahead": max(1, months_ahead),
        "history": history,
        "forecast": forecast,
    }


def ml_detect_revenue_anomalies(
    db: Session,
    *,
    organization_id: Optional[str],
    z_threshold: float = 2.0,
) -> dict[str, Any]:
    # F4 del motor analítico: el z-score es el cálculo único del motor (`explicar/anomalias.py`).
    history = _month_series(db, organization_id, months_history=12)
    values = [float(m["revenue"] or 0) for m in history]
    if len(values) < 3:
        return {"generated_at": _iso_now(), "items": [], "threshold": z_threshold}
    items = [{"month": row["month"], "revenue": row["revenue"], "z_score": round(z, 3),
              "direction": "up" if z > 0 else "down", "severity": "critical" if abs(z) >= 3 else "warning"}
             for row, z in zip(history, puntuaciones_z(values)) if abs(z) >= z_threshold]  # noqa: B905

    return {
        "generated_at": _iso_now(),
        "threshold": z_threshold,
        "items": items,
    }










# (24-11-2026, cierre de F5) Retirados `list_advanced_report_presets` y `preview_advanced_report`:
# sus tres presets son informes del generador único (`app/services/analitica/informes.py`).


# (29-11-2026, F4 del motor analítico) Retirado el constructor visual de consultas (esquema,
# vista previa y plantillas por persona en `bi.intelligence.query_builder.templates.*`): lo
# sustituye la consulta gobernada de métricas del motor analítico.


def delivery_overview(db: Session, *, organization_id: Optional[str]) -> dict[str, Any]:
    _ = organization_id
    stats = resumen_de_programas(db)

    return {
        "timestamp": _iso_now(),
        "total": int(stats.get("total", 0)),
        "active": int(stats.get("active", 0)),
        "with_slack": int(stats.get("with_slack", 0)),
        "errored": int(stats.get("errored", 0)),
        "by_frequency": stats.get("by_frequency", {}),
    }


def run_scheduled_delivery_now(db: Session, *, report_id: str) -> dict[str, Any]:
    return execute_report_now(report_id, db)


# ── BI Phase 2: ML enhancements ────────────────────────────────────────────────

ML_MODELS_KEY = "bi.phase2.ml_models"


def ml_forecast_prophet(
    db: Session,
    *,
    organization_id: Optional[str],
    metric_key: str = "revenue",
    periods: int = 6,
    frequency: str = "MS",
) -> dict[str, Any]:
    """Time-series forecast por el motor analítico (Prophet si está; si no, Holt). D-23.

    Args:
        metric_key: 'revenue' | 'cost' | 'hours'
        periods: number of future periods to forecast
        frequency: 'MS' = month start, 'W' = weekly, 'D' = daily
    """
    history = _month_series(db, organization_id, months_history=24)
    values = [float(m.get(metric_key, 0) or 0) for m in history]
    dates = [m["month"] + "-01" for m in history]
    last_month = history[-1]["month"] if history else datetime.now(timezone.utc).strftime("%Y-%m")

    # D-23 (DUPLICADOS.md, 30-11-2026): la previsión es la ÚNICA del motor analítico
    # (`analitica/explicar/proyeccion.proyectar_serie`, Prophet si está instalado y
    # ajusta; si no, Holt) con sus bandas comunes (±1,96·σ de los residuos). Antes
    # había aquí un Prophet propio (estacionalidad multiplicativa y bandas del
    # modelo) con respaldo de regresión lineal y bandas de ±15 %.
    def _etiqueta(n: int) -> str:
        if frequency in ("MS", "M"):
            return _next_month_label(last_month, n)
        base = _date.fromisoformat(dates[-1]) if dates else datetime.now(timezone.utc).date()
        return (base + _td(days=(7 if frequency.upper().startswith("W") else 1) * n)).isoformat()

    if len(values) >= 2:
        r = proyectar_serie(values, periods, metodo="prophet", fechas=dates, freq=frequency, suelo=0.0)
        result_periods = [{
            "period": _etiqueta(i),
            "predicted": round(max(0.0, p), 2),
            "lower_bound": round(max(0.0, lo), 2),
            "upper_bound": round(max(0.0, hi), 2),
        } for i, (p, lo, hi) in enumerate(zip(r["prevision"], r["inferior"], r["superior"]), start=1)]  # noqa: B905
        # «…_fallback» cuando no se pudo usar Prophet (lo lee la salud del modelo).
        engine = "prophet" if r["metodo"] == "prophet" else f"{r['metodo']}_fallback"
    else:
        # Sin historia suficiente para el motor: tendencia lineal común (suelo 0).
        pred = _linear_regression_forecast(values, periods)
        result_periods = [{
            "period": _etiqueta(i),
            "predicted": round(max(0.0, v), 2),
            "lower_bound": round(max(0.0, v * 0.85), 2),
            "upper_bound": round(max(0.0, v * 1.15), 2),
        } for i, v in enumerate(pred, start=1)]
        engine = "linear_regression_fallback"

    return {
        "generated_at": _iso_now(),
        "metric_key": metric_key,
        "periods": periods,
        "frequency": frequency,
        "engine": engine,
        "history_months": len(history),
        "forecast": result_periods,
    }


def ml_detect_anomalies_multivariate(
    db: Session,
    *,
    organization_id: Optional[str],
    contamination: float = 0.1,
) -> dict[str, Any]:
    """Multivariate anomaly detection using IsolationForest (sklearn).

    Analyzes revenue, cost, and hours simultaneously to find unusual months.
    """
    history = _month_series(db, organization_id, months_history=24)
    if len(history) < 6:
        return {
            "generated_at": _iso_now(),
            "engine": "isolation_forest",
            "items": [],
            "contamination": contamination,
            "note": "insufficient_data",
        }

    try:
        from sklearn.ensemble import IsolationForest  # type: ignore
        import numpy as np  # type: ignore

        X = np.array([[m["revenue"], m["cost"], m["hours"]] for m in history])
        clf = IsolationForest(contamination=contamination, random_state=42, n_estimators=100)
        clf.fit(X)
        scores = clf.decision_function(X)
        preds = clf.predict(X)

        items = []
        for i, (row, pred, score) in enumerate(zip(history, preds, scores)):  # noqa: B007, B905
            if pred == -1:
                items.append({
                    "month": row["month"],
                    "revenue": row["revenue"],
                    "cost": row["cost"],
                    "hours": row["hours"],
                    "anomaly_score": round(float(score), 4),
                    "severity": "critical" if score < -0.2 else "warning",
                })
        engine = "isolation_forest"
    except ImportError:
        # Fallback: Z-score on revenue only
        result = ml_detect_revenue_anomalies(db, organization_id=organization_id, z_threshold=2.0)
        items = result.get("items", [])
        engine = "z_score_fallback"

    return {
        "generated_at": _iso_now(),
        "engine": engine,
        "contamination": contamination,
        "history_months": len(history),
        "items": items,
    }


def ml_predict_project_overrun_lgbm(
    db: Session,
    *,
    organization_id: Optional[str],
) -> dict[str, Any]:
    """Riesgo de sobrecoste o retraso por proyecto (panel de BI).

    D-32 (01-12-2026, DUPLICADOS.md): antes era una TERCERA previsión propia (LightGBM entrenado en
    cada petición sobre una etiqueta inventada, o una heurística de avance y cola de tareas), distinta
    de la de la pantalla de riesgo. Ahora lee la fuente única del riesgo de proyecto
    (`riesgo_de_proyecto.vigente`): la probabilidad es la mayor de la previsión de coste y de plazo y
    el nivel, el de la previsión. `engine` dice de dónde sale (`modelo` entrenado de la empresa o
    `heuristica`), o `none` si el proyecto no tiene datos para preverlo.
    """

    q = db.query(Project).filter(Project.status == "active")
    if organization_id:
        q = q.filter(Project.organization_id == organization_id)
    proyectos = q.all()

    if not proyectos:
        return {"generated_at": _iso_now(), "engine": "none", "predictions": []}

    predicciones, motores = [], set()
    riesgos = vigentes(db, proyectos)
    for proyecto in proyectos:
        if isinstance(riesgos[proyecto.id], Exception):
            raise riesgos[proyecto.id]
        prevision = riesgos[proyecto.id].get("prevision") or {}
        if not prevision.get("nivel"):
            continue
        motores.add(prevision.get("motor") or "heuristica")
        probabilidad = max(float(prevision.get("coste_prob") or 0), float(prevision.get("plazo_prob") or 0))
        predicciones.append({
            "project_id": str(proyecto.id), "project_name": proyecto.name,
            "budget": float(proyecto.budget_amount or 0),
            "overrun_probability": round(probabilidad, 3),
            "risk_level": prevision["nivel"],
        })
    predicciones.sort(key=lambda p: p["overrun_probability"], reverse=True)

    return {
        "generated_at": _iso_now(),
        "engine": "modelo" if "modelo" in motores else ("heuristica" if motores else "none"),
        "predictions": predicciones,
    }










def instantanea_kpi(db: Session, organization_id: Optional[str]) -> dict[str, Any]:
    """El marco del flujo en tiempo real: el mismo desde el worker y desde el sondeo."""
    forecast = ml_forecast_revenue(db, organization_id=organization_id, months_ahead=3)
    anomalies = ml_detect_revenue_anomalies(db, organization_id=organization_id, z_threshold=2.0)
    return {
        "type": "bi_intelligence_snapshot",
        "timestamp": _iso_now(),
        "forecast_head": forecast.get("forecast", [])[:2],
        "anomaly_count": len(anomalies.get("items", [])),
        "delivery": delivery_overview(db, organization_id=organization_id),
    }


def publish_kpi_snapshot(organization_id: Optional[str], snapshot: dict[str, Any]) -> None:
    """Publish a KPI update to the Redis BI channel for WebSocket push delivery."""
    try:
        import redis as _redis  # type: ignore
        from app.core.config import settings  # type: ignore

        if not settings.REDIS_URL:
            return
        r = _redis.from_url(settings.REDIS_URL, decode_responses=True)
        import json as _json
        channel = f"contecflow:bi:kpi:{organization_id or 'global'}"
        r.publish(channel, _json.dumps(snapshot, ensure_ascii=False))
    except Exception:  # motivo: Redis no disponible: se omite la publicacion de KPI
        logger.debug("Skipped KPI snapshot publish — Redis unavailable", exc_info=True)
