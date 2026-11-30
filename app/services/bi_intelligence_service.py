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

from sqlalchemy.orm import Session

from app.models.imputation import Imputation
from app.models.project import Project
from app.models.settings import AppSetting
from app.core import timeutil

logger = logging.getLogger(__name__)
from app.services.scheduled_reports import execute_report_now
from app.services.scheduled_reports_compat import summarize_scheduled_reports



def _iso_now() -> str:
    return datetime.now(timezone.utc).isoformat()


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
    """(fecha de emision, base imponible) de las facturas de proyectos sin tarifa por hora."""
    from app.models.billing_reports import Invoice
    q = (
        db.query(Invoice.issue_date, Invoice.subtotal)
        .outerjoin(Project, Project.id == Invoice.project_id)
        .filter(Invoice.issue_date >= desde,
                Invoice.status.notin_(["draft", "cancelled"]),
                (Project.id.is_(None)) | (Project.billing_rate.is_(None)) | (Project.billing_rate == 0))
    )
    if organization_id:
        q = q.filter(Invoice.organization_id == organization_id)
    return [(d, imp) for d, imp in q.all() if d]


def _month_series(db: Session, organization_id: Optional[str], months_history: int = 12) -> list[dict[str, Any]]:
    today = timeutil.today()
    start_year = today.year - 1
    start = date(start_year, today.month, 1)

    q = (
        db.query(
            Imputation.date,
            Imputation.hours,
            Imputation.cost_amount,
            Imputation.is_billable,
            Project.billing_rate,
        )
        .join(Project, Project.id == Imputation.project_id)
        .filter(Imputation.date >= start)
    )
    if organization_id:
        q = q.filter(Project.organization_id == organization_id)

    rows = q.all()
    buckets: dict[str, dict[str, float]] = defaultdict(lambda: {"revenue": 0.0, "cost": 0.0, "hours": 0.0})

    for d, hours, cost_amount, is_billable, billing_rate in rows:
        if not d:
            continue
        key = _month_key(d)
        hrs = float(hours or 0)
        cost = float(cost_amount or 0)
        rate = float(billing_rate or 0)
        rev = hrs * rate if is_billable else 0.0
        buckets[key]["hours"] += hrs
        buckets[key]["cost"] += cost
        buckets[key]["revenue"] += rev

    # Auditoria 2026-11: el ingreso solo salia de horas x tarifa, y sin tarifa
    # (precio cerrado, o tarifa sin rellenar) era 0 siempre: la prevision de
    # ingresos, las anomalias y el margen del BI daban 0 con 26.499 € facturados.
    # Los proyectos sin tarifa por hora cuentan lo facturado, por mes de emision.
    for d, importe in _facturado_sin_tarifa(db, organization_id, start):
        buckets[_month_key(d)]["revenue"] += float(importe or 0)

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
    from app.services.analitica.explicar.proyeccion import tendencia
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
    from app.services.analitica.explicar.anomalias import puntuaciones_z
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
    stats = summarize_scheduled_reports(db)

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
    """Time-series forecast using Prophet (falls back to linear regression if Prophet unavailable).

    Args:
        metric_key: 'revenue' | 'cost' | 'hours'
        periods: number of future periods to forecast
        frequency: 'MS' = month start, 'W' = weekly, 'D' = daily
    """
    history = _month_series(db, organization_id, months_history=24)
    values = [float(m.get(metric_key, 0) or 0) for m in history]
    dates = [m["month"] + "-01" for m in history]

    try:
        from prophet import Prophet  # type: ignore
        import pandas as pd  # type: ignore

        df = pd.DataFrame({"ds": pd.to_datetime(dates), "y": values})
        # Suppress Prophet console output
        import logging
        logging.getLogger("prophet").setLevel(logging.WARNING)
        logging.getLogger("cmdstanpy").setLevel(logging.WARNING)

        model = Prophet(seasonality_mode="multiplicative", yearly_seasonality=True, weekly_seasonality=False)
        model.fit(df)
        future = model.make_future_dataframe(periods=periods, freq=frequency)
        forecast = model.predict(future)
        tail = forecast.tail(periods)[["ds", "yhat", "yhat_lower", "yhat_upper"]]

        result_periods = []
        for _, row in tail.iterrows():
            result_periods.append({
                "period": str(row["ds"])[:10][:7],
                "predicted": round(max(0.0, float(row["yhat"])), 2),
                "lower_bound": round(max(0.0, float(row["yhat_lower"])), 2),
                "upper_bound": round(max(0.0, float(row["yhat_upper"])), 2),
            })
        engine = "prophet"
    except Exception:
        # Auditoria 2026-11: solo se cubria ImportError; un Prophet instalado sin
        # backend de Stan (AttributeError 'stan_backend') daba 500 en vez de usar
        # el respaldo. Cualquier fallo del motor cae a la regresion lineal.
        logging.getLogger(__name__).warning("Prophet no disponible; regresion lineal", exc_info=True)
        # Fallback: enhanced linear regression
        pred = _linear_regression_forecast(values, periods)
        result_periods = []
        last_month = history[-1]["month"] if history else datetime.now(timezone.utc).strftime("%Y-%m")
        for i, v in enumerate(pred, start=1):
            result_periods.append({
                "period": _next_month_label(last_month, i),
                "predicted": round(max(0.0, v), 2),
                "lower_bound": round(max(0.0, v * 0.85), 2),
                "upper_bound": round(max(0.0, v * 1.15), 2),
            })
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


#: Índices de las características dentro del vector, para no leer `f[3]` a
#: ciegas. Auditoría 2026-09 (hallazgo 18): el cálculo del riesgo usaba
#: posiciones numéricas sueltas en tres sitios distintos.
_F_PRESUPUESTO, _F_TARIFA, _F_DURACION, _F_AVANCE, _F_TAREAS = range(5)


def _rasgos_del_proyecto(db: Session, proyecto, hoy) -> tuple[list, dict]:
    """El vector de características de un proyecto y sus datos de cabecera.

    Auditoría 2026-09: aquí había **código muerto** — dos expresiones de la
    forma `x = ... if hasattr(start, "days") or True else 30`, cuyo `or True`
    hace la condición siempre cierta, y cuyo resultado se pisaba dos líneas más
    abajo dentro de un `try`. Se quedan sólo los `try`, que es lo que corría.

    Sin fechas, la duración por defecto es de 30 días y el avance cero: un
    proyecto sin plazo declarado no puede ir tarde.
    """
    from app.models.task import Task

    inicio = getattr(proyecto, "start_date", None) or hoy
    fin = getattr(proyecto, "end_date", None) or hoy

    try:
        duracion = max(1, (fin - inicio).days)
    except Exception:
        logger.debug(
            "Project %s duration_days fallback (start=%r end=%r)",
            proyecto.id, inicio, fin, exc_info=True,
        )
        duracion = 30

    try:
        transcurridos = max(0, (hoy - inicio).days)
    except Exception:
        logger.debug(
            "Project %s elapsed_days fallback (start=%r)", proyecto.id, inicio, exc_info=True,
        )
        transcurridos = 0

    abiertas = db.query(Task).filter(
        Task.project_id == proyecto.id,
        Task.status.notin_(["done"]),
    ).count()

    presupuesto = float(proyecto.budget_amount or 0)
    return (
        [
            presupuesto,
            float(proyecto.billing_rate or 0),
            duracion,
            min(1.0, transcurridos / duracion),
            abiertas,
        ],
        {
            "project_id": str(proyecto.id),
            "project_name": proyecto.name,
            "budget": presupuesto,
        },
    )


def _riesgo_heuristico(rasgos: list[list]) -> list[float]:
    """Riesgo sin modelo: avance del plazo pesa más que la cola de tareas.

    Veinte tareas abiertas se toman como saturación. No es un modelo, y por eso
    el motor se devuelve como `heuristic_fallback` y no como una predicción.
    """
    return [
        min(1.0, f[_F_AVANCE] * 0.6 + min(1.0, f[_F_TAREAS] / 20.0) * 0.4)
        for f in rasgos
    ]


def _riesgo_con_lightgbm(rasgos: list[list]) -> list[float]:
    """Riesgo con LightGBM sobre una etiqueta aproximada.

    La etiqueta es heurística —«va tarde y con cola, o casi sin plazo»— porque
    no hay histórico etiquetado de sobrecostes. Si no hay al menos dos
    proyectos de cada clase no se entrena: un modelo con una sola clase
    devuelve la misma probabilidad para todo y sería peor que la heurística.
    """
    import lightgbm as lgb  # type: ignore
    import numpy as np  # type: ignore

    etiquetas = [
        1 if (f[_F_AVANCE] > 0.8 and f[_F_TAREAS] > 5) or (f[_F_AVANCE] > 0.9) else 0
        for f in rasgos
    ]
    if sum(etiquetas) < 2 or len(etiquetas) - sum(etiquetas) < 2:
        raise ImportError("insufficient_class_diversity")

    modelo = lgb.LGBMClassifier(
        n_estimators=50, learning_rate=0.1, random_state=42, verbose=-1,
    )
    modelo.fit(np.array(rasgos), etiquetas)
    return modelo.predict_proba(np.array(rasgos))[:, 1]


def ml_predict_project_overrun_lgbm(
    db: Session,
    *,
    organization_id: Optional[str],
) -> dict[str, Any]:
    """Riesgo de sobrecoste o retraso por proyecto, con LightGBM o heurística.

    Características: presupuesto, tarifa, duración planificada, porcentaje de
    plazo consumido y tareas abiertas.
    """
    from app.models.project import Project

    q = db.query(Project).filter(Project.status == "active")
    if organization_id:
        q = q.filter(Project.organization_id == organization_id)
    proyectos = q.all()

    if not proyectos:
        return {"generated_at": _iso_now(), "engine": "none", "predictions": []}

    hoy = timeutil.today()
    rasgos, cabeceras = [], []
    for proyecto in proyectos:
        vector, cabecera = _rasgos_del_proyecto(db, proyecto, hoy)
        rasgos.append(vector)
        cabeceras.append(cabecera)

    try:
        probabilidades = _riesgo_con_lightgbm(rasgos)
        motor = "lightgbm"
    except (ImportError, Exception):
        probabilidades = _riesgo_heuristico(rasgos)
        motor = "heuristic_fallback"

    from app.core.escalas import nivel_por_probabilidad

    predicciones = [
        {
            **cabecera,
            "overrun_probability": round(float(riesgo), 3),
            # Hallazgo 17 (2026-11): era 0,7/0,4 sin «medium»; ahora la escala común.
            "risk_level": nivel_por_probabilidad(float(riesgo), db=db, org_id=organization_id),
        }
        for cabecera, riesgo in zip(cabeceras, probabilidades)  # noqa: B905
    ]
    predicciones.sort(key=lambda p: p["overrun_probability"], reverse=True)

    return {
        "generated_at": _iso_now(),
        "engine": motor,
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
    except Exception:
        logger.debug("Skipped KPI snapshot publish — Redis unavailable", exc_info=True)
