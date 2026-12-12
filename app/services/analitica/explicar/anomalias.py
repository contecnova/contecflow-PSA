"""Anomalías de una serie: el ÚNICO cálculo del producto (F4 del motor analítico).

Docs: docs/MOTOR_ANALITICO.md §13.4. Antes había dos (z-score en `bi_intelligence_service`
y en `bi_anomaly_service`, este con Isolation Forest); ahora los dos llaman aquí.

- `zscore`: |valor − media| / σ ≥ umbral (σ poblacional; serie constante = sin anomalías);
- `isolation_forest` (scikit-learn, si está instalado; `contaminacion="auto"` por
  defecto: con una cifra fija siempre marcaba ese porcentaje, hubiera anomalías o no).

Recibe números y devuelve índices, puntuaciones y dirección; la serie de una métrica la
obtiene `servicio.anomalias()` por el camino gobernado (auditado, con recibo).
"""
from __future__ import annotations

import math
from typing import Any

from app.core.perezoso import instalado, modulo

# PENDIENTE 72: sklearn (con scipy) se importa la primera vez que se usa, no en cada worker al arrancar.
SKLEARN_DISPONIBLE = instalado("sklearn")

METODOS = ("auto", "zscore", "isolation_forest")
MIN_PUNTOS = 4


def puntuaciones_z(valores: list[float]) -> list[float]:
    """z de cada punto (0 en todos si la serie es constante o vacía)."""
    n = len(valores)
    if n == 0:
        return []
    media = sum(valores) / n
    sigma = math.sqrt(sum((v - media) ** 2 for v in valores) / n)
    return [0.0] * n if sigma == 0 else [(v - media) / sigma for v in valores]


def z_frente_a(base: list[float], valor: float) -> float:
    """z de `valor` respecto de una serie de referencia (σ poblacional; 0 si la base es constante
    o tiene menos de 2 puntos). D-23 (30-11-2026): el z de las alertas inteligentes de BI sale de aquí."""
    if len(base) < 2:
        return 0.0
    media = sum(base) / len(base)
    sigma = math.sqrt(sum((x - media) ** 2 for x in base) / len(base))
    return 0.0 if sigma == 0 else (valor - media) / sigma


def z_robusto_frente_a(base: list[float], valor: float) -> float:
    """z robusto (mediana y MAD, 0,6745·(x − mediana)/MAD) de `valor` frente a la base. D-23."""
    if not base:
        return 0.0
    ordenada = sorted(base)
    mediana = ordenada[len(ordenada) // 2]
    mad = sorted(abs(v - mediana) for v in base)[len(base) // 2] or 1.0
    return 0.6745 * (valor - mediana) / mad


def zscore(valores: list[float], umbral: float = 2.5) -> list[bool]:
    return [abs(z) >= umbral for z in puntuaciones_z(valores)]


def detectar(valores: list[float], metodo: str = "auto", umbral: float = 2.5, contaminacion: Any = "auto") -> dict:
    """Anomalías de una serie: `metodo` usado, `indices`, `puntuaciones`, `es_anomalia` y, por punto, la
    dirección (`up`/`down`) y la gravedad (`critical` si |z| ≥ 3, si no `warning`)."""
    if len(valores) < MIN_PUNTOS:
        from app.core.codigos_de_error import ErrorConCodigo
        raise ErrorConCodigo("anomalias_datos_insuficientes",
                             detail=f"At least {MIN_PUNTOS} data points required for anomaly detection")
    valores = [float(v or 0) for v in valores]
    z = puntuaciones_z(valores)
    ensemble = modulo("sklearn.ensemble") if SKLEARN_DISPONIBLE and metodo in ("auto", "isolation_forest") else None
    if ensemble is not None:
        if contaminacion != "auto":
            contaminacion = max(0.01, min(0.5, float(contaminacion)))
        x = [[v] for v in valores]
        modelo = ensemble.IsolationForest(contamination=contaminacion, random_state=42, n_estimators=100).fit(x)
        puntuaciones = [float(s) for s in modelo.decision_function(x)]
        es_anomalia = [bool(etiqueta == -1) for etiqueta in modelo.predict(x)]
        usado = "isolation_forest"
    else:
        puntuaciones = [round(v, 4) for v in z]
        es_anomalia = [abs(v) >= umbral for v in z]
        usado = "zscore"
    indices = [i for i, marca in enumerate(es_anomalia) if marca]
    return {
        "metodo": usado, "sklearn_disponible": SKLEARN_DISPONIBLE, "umbral": umbral, "total": len(valores),
        "indices": indices, "puntuaciones": [round(p, 4) for p in puntuaciones], "es_anomalia": es_anomalia,
        "detalle": [{"indice": i, "valor": valores[i], "z": round(z[i], 3), "direccion": "up" if z[i] > 0 else "down",
                     "gravedad": "critical" if abs(z[i]) >= 3 else "warning"} for i in indices],
    }
