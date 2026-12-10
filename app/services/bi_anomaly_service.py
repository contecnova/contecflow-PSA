"""
bi_anomaly_service.py — Anomaly detection using IsolationForest (sklearn).

When scikit-learn is not available, falls back to a Z-score approach.
LightGBM churn prediction is also provided in this module.

Anomaly detection (desde la F4 del motor analítico, el cálculo único del motor:
`app/services/analitica/explicar/anomalias.py`):
  - IsolationForest for univariate time series
  - Z-score fallback when sklearn unavailable

Churn prediction:
  - LightGBM binary classifier for client churn risk
  - Feature engineering from usage metrics
"""
from __future__ import annotations

import importlib
import math
from typing import Any

from app.core.escalas import nivel_de_abandono

# F4 del motor analítico (29-11-2026): la detección es UNA, la del motor
# (`app/services/analitica/explicar/anomalias.py`); aquí queda el contrato de siempre.
from app.services.analitica.explicar import anomalias as _anomalias  # noqa: E402

_SKLEARN_AVAILABLE = _anomalias.SKLEARN_DISPONIBLE

# ── Graceful LightGBM import ──────────────────────────────────────────────────
try:
    # Solo se comprueba que carga (también su librería nativa: por eso no basta
    # `find_spec`); el módulo no se usa aquí.
    importlib.import_module("lightgbm")
    _LGBM_AVAILABLE = True
except (ImportError, OSError):
    _LGBM_AVAILABLE = False


_CHURN_MODEL: Any | None = None
_CHURN_BASELINE: dict[str, float] = {}
_CHURN_SCALE: dict[str, float] = {}


# ── Anomaly detection ─────────────────────────────────────────────────────────

def _zscore_anomalies(values: list[float], threshold: float = 2.5) -> list[bool]:
    return _anomalias.zscore(values, threshold)


def detect_anomalies(
    *,
    values: list[float],
    contamination: Any = "auto",
    method: str = "auto",
) -> dict[str, Any]:
    """Anomalías de una serie univariante con la forma de siempre (method_used,
    anomaly_indices, anomaly_scores, is_anomaly, sklearn_available, total_points,
    anomaly_count). El cálculo: `anomalias.detectar` del motor (Isolation Forest con
    `contamination="auto"` si hay scikit-learn; si no, z-score ≥ 2,5)."""
    r = _anomalias.detectar(values, metodo=method, umbral=2.5, contaminacion=contamination)
    return {
        "method_used": r["metodo"],
        "sklearn_available": r["sklearn_disponible"],
        "total_points": r["total"],
        "anomaly_count": len(r["indices"]),
        "anomaly_indices": r["indices"],
        "anomaly_scores": r["puntuaciones"],
        "is_anomaly": r["es_anomalia"],
    }


# ── LightGBM churn prediction ─────────────────────────────────────────────────

# Feature schema for churn:
#   tickets_last_30d, response_time_avg_h, nps_score, contract_renewal_days,
#   support_escalations, last_login_days_ago, active_projects

CHURN_FEATURES = [
    "tickets_last_30d",
    "response_time_avg_h",
    "nps_score",
    "contract_renewal_days",
    "support_escalations",
    "last_login_days_ago",
    "active_projects",
]

# Simple rule-based scoring when LightGBM is not available
def _rule_based_churn(features: dict[str, float]) -> float:
    score = 0.0
    if features.get("nps_score", 7) < 5:
        score += 0.3
    if features.get("tickets_last_30d", 0) > 10:
        score += 0.2
    if features.get("support_escalations", 0) > 2:
        score += 0.15
    if features.get("last_login_days_ago", 0) > 30:
        score += 0.2
    if features.get("contract_renewal_days", 90) < 30:
        score += 0.15
    return min(1.0, score)


def _sigmoid(x: float) -> float:
    if x >= 0:
        z = math.exp(-x)
        return 1.0 / (1.0 + z)
    z = math.exp(x)
    return z / (1.0 + z)


def _prepare_churn_model() -> tuple[Any | None, str]:
    """Auditoría 22-11-2026 (A62): no hay modelo entrenado.

    Antes se entrenaba un LightGBM con 1.400 filas SINTÉTICAS (`random.Random(42)`)
    derivadas de una heurística fija y se presentaba como «lightgbm_synthetic»:
    probabilidades con aspecto de ML sin ninguna base real. No hay histórico de
    bajas de clientes con sus variables en el tiempo para entrenar uno de verdad,
    así que la predicción es la HEURÍSTICA transparente (`_rule_based_churn`)
    sobre los datos reales de cada cliente, y así se rotula (`rule_based`).
    """
    return None, "rule_based"


def _top_churn_factors(features: dict[str, float], model: Any | None) -> list[str]:
    if not model:
        candidates = [
            "support_escalations",
            "last_login_days_ago",
            "tickets_last_30d",
            "response_time_avg_h",
        ]
        out = [k for k in candidates if float(features.get(k, 0)) > 0]
        return out[:3]

    importances = [float(v) for v in getattr(model, "feature_importances_", [1.0] * len(CHURN_FEATURES))]
    scored: list[tuple[float, str]] = []
    for i, feature in enumerate(CHURN_FEATURES):
        value = float(features.get(feature, 0.0))
        base = float(_CHURN_BASELINE.get(feature, 0.0))
        sigma = float(_CHURN_SCALE.get(feature, 1.0))
        deviation = abs((value - base) / sigma)
        scored.append((deviation * max(1.0, importances[i]), feature))
    scored.sort(key=lambda item: item[0], reverse=True)
    return [name for _, name in scored[:3]]


def predict_churn(
    *,
    clients: list[dict[str, Any]],
) -> dict[str, Any]:
    """
    Predict churn probability for a list of clients.

    Each client dict should contain the CHURN_FEATURES keys.
    Returns per-client risk and an aggregate summary.
    """
    model, method_used = _prepare_churn_model()
    results = []
    for client in clients:
        feat = {k: float(client.get(k, 0)) for k in CHURN_FEATURES}
        if model is not None:
            vector = [feat[k] for k in CHURN_FEATURES]
            prob = float(model.predict_proba([vector])[0][1])
        else:
            prob = _rule_based_churn(feat)

        risk_level = nivel_de_abandono(prob)
        results.append({
            "client_id": client.get("client_id", "unknown"),
            "client_name": client.get("client_name", ""),
            "churn_probability": round(prob, 4),
            "risk_level": risk_level,
            "top_factors": _top_churn_factors(feat, model),
        })

    high_risk = [r for r in results if r["risk_level"] == "high"]
    return {
        "method_used": method_used if results else "rule_based",
        "lgbm_available": _LGBM_AVAILABLE,
        "total_clients": len(results),
        "high_risk_count": len(high_risk),
        "medium_risk_count": sum(1 for r in results if r["risk_level"] == "medium"),
        "low_risk_count": sum(1 for r in results if r["risk_level"] == "low"),
        "clients": results,
    }
