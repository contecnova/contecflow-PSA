"""Proyección de series: el ÚNICO cálculo de previsión del producto (F4 del motor analítico).

Docs: docs/MOTOR_ANALITICO.md §13.4. Antes había varias copias de la misma aritmética
(tendencia lineal en `bi_intelligence_service`, Holt/ARIMA/Prophet en
`bi_forecasting_service`…); ahora todas llaman aquí. Métodos:

- `tendencia` (mínimos cuadrados), `media_movil`, `holt` (doble exponencial, defecto);
- `arima` (ARIMA(1,1,1) con statsmodels) y `prophet` si están instalados; si no, o si el
  ajuste falla, Holt (y se dice en `metodo`).

Bandas: ±1,96·σ de los residuos de Holt a un paso (aproximación honesta, no un intervalo
del modelo). Sin datos de nadie: recibe números y devuelve números; la serie de una
métrica la obtiene `servicio.proyectar()` por el camino gobernado (auditado, con recibo).
"""
from __future__ import annotations

import logging
import math
from typing import Optional

logger = logging.getLogger("contecflow.analitica.proyeccion")

from app.core.perezoso import instalado, modulo

# PENDIENTE 72: se sabe si están sin importarlos (prophet arrastra pandas y matplotlib: ≈4 s y su memoria en cada
# worker); se importan la primera vez que se usan (`app/core/perezoso.py`).
PROPHET_DISPONIBLE = instalado("prophet", "pandas")
ARIMA_DISPONIBLE = instalado("statsmodels")

METODOS = ("holt", "tendencia", "media_movil", "arima", "prophet")
#: Nombres de antes (`bi_forecasting_service`) → los de aquí.
ALIAS = {"linear_trend": "tendencia", "moving_average": "media_movil"}
HORIZONTE_MAX = 36


def tendencia(valores: list[float], horizonte: int, minimo: Optional[float] = None) -> list[float]:
    """Regresión lineal por mínimos cuadrados extrapolada (`minimo`: suelo opcional, p. ej. 0)."""
    n = len(valores)
    if n == 0:
        return [0.0] * horizonte
    if n == 1:
        return [float(valores[0])] * horizonte
    media_x, media_y = (n - 1) / 2, sum(valores) / n
    num = sum((x - media_x) * (y - media_y) for x, y in enumerate(valores))
    den = sum((x - media_x) ** 2 for x in range(n)) or 1
    pendiente = num / den
    origen = media_y - pendiente * media_x
    salida = [origen + pendiente * (n + i) for i in range(horizonte)]
    return [max(minimo, v) for v in salida] if minimo is not None else salida


def media_movil(valores: list[float], horizonte: int, ventana: int = 3) -> list[float]:
    if not valores:
        return [0.0] * horizonte
    tramo = valores[-max(1, ventana):]
    return [sum(tramo) / len(tramo)] * horizonte


def holt(valores: list[float], horizonte: int, alfa: float = 0.3, beta: float = 0.1) -> list[float]:
    """Suavizado exponencial doble de Holt (nivel + tendencia)."""
    if not valores:
        return [0.0] * horizonte
    if len(valores) < 2:
        return [float(valores[-1])] * horizonte
    nivel, pendiente = valores[0], valores[1] - valores[0]
    for v in valores[1:]:
        anterior = nivel
        nivel = alfa * v + (1 - alfa) * (nivel + pendiente)
        pendiente = beta * (nivel - anterior) + (1 - beta) * pendiente
    return [nivel + (i + 1) * pendiente for i in range(horizonte)]


def arima(valores: list[float], horizonte: int) -> tuple[list[float], str]:
    if not ARIMA_DISPONIBLE or len(valores) < 6:
        return holt(valores, horizonte), "holt"
    mod = modulo("statsmodels.tsa.arima.model")
    if mod is None:
        return holt(valores, horizonte), "holt"
    try:
        return [float(v) for v in mod.ARIMA(valores, order=(1, 1, 1)).fit().forecast(steps=horizonte)], "arima"
    except Exception:  # noqa: BLE001  el ajuste puede no converger: Holt
        logger.debug("proyeccion: ARIMA no ajustó", exc_info=True)
        return holt(valores, horizonte), "holt"


#: Con menos de 100 puntos Prophet ajusta por Newton: con una serie mensual corta tardaba de 30 a 40 s y calcaba la
#: historia (error 0, sobreajuste). L-BFGS tarda 1 s y no la calca; la previsión puede variar entre los dos
#: (PENDIENTE 89). Pasado el límite de segundos, sale por Holt.
AJUSTE_DE_PROPHET = {"algorithm": "LBFGS", "iter": 2000, "timeout": 10}


def prophet(fechas: list[str], valores: list[float], horizonte: int, freq: str = "M") -> tuple[list[float], str]:
    if not PROPHET_DISPONIBLE or len(fechas) != len(valores):
        return holt(valores, horizonte), "holt"
    mod, pd = modulo("prophet"), modulo("pandas")
    if mod is None or pd is None:
        return holt(valores, horizonte), "holt"
    try:
        modelo = mod.Prophet(yearly_seasonality=True, weekly_seasonality=False, daily_seasonality=False)
        modelo.fit(pd.DataFrame({"ds": pd.to_datetime(fechas), "y": valores}), **AJUSTE_DE_PROPHET)
        futuro = modelo.make_future_dataframe(periods=horizonte, freq=freq)
        return list(modelo.predict(futuro)["yhat"].tail(horizonte)), "prophet"
    except Exception:  # noqa: BLE001
        logger.debug("proyeccion: Prophet no ajustó", exc_info=True)
        return holt(valores, horizonte), "holt"


def _desviacion_de_residuos(valores: list[float]) -> float:
    residuos = [abs(holt(valores[:i], 1)[0] - valores[i]) for i in range(1, len(valores))]
    return math.sqrt(sum(r ** 2 for r in residuos) / len(residuos)) if residuos else 0.0


def proyectar_serie(valores: list[float], horizonte: int = 6, metodo: str = "holt",
                    fechas: Optional[list[str]] = None, freq: str = "M", suelo: Optional[float] = 0.0) -> dict:
    """La previsión de una serie (más antigua primero) con bandas.

    Devuelve `metodo` (el que se usó de verdad), `pedido`, `horizonte`, `historia`,
    `prevision`, `inferior` y `superior`. `suelo` recorta la banda inferior (None = sin suelo).
    """
    pedido = ALIAS.get(metodo, metodo)
    if pedido not in METODOS:
        from app.core.codigos_de_error import ErrorConCodigo
        raise ErrorConCodigo("metodo_no_soportado", detail=f"Unsupported method '{metodo}'", metodo=metodo,
                             opciones=list(METODOS))
    if len(valores) < 2:
        from app.core.codigos_de_error import ErrorConCodigo
        raise ErrorConCodigo("prevision_pocos_datos", detail="At least 2 historical values required")
    horizonte = max(1, min(int(horizonte), HORIZONTE_MAX))
    valores = [float(v or 0) for v in valores]
    usado = pedido
    if pedido == "tendencia":
        prevision = tendencia(valores, horizonte)
    elif pedido == "media_movil":
        prevision = media_movil(valores, horizonte)
    elif pedido == "arima":
        prevision, usado = arima(valores, horizonte)
    elif pedido == "prophet":
        prevision, usado = prophet(fechas or [], valores, horizonte, freq)
    else:
        prevision = holt(valores, horizonte)
    sigma = _desviacion_de_residuos(valores)
    inferior = [p - 1.96 * sigma for p in prevision]
    if suelo is not None:
        inferior = [max(suelo, v) for v in inferior]
    return {"metodo": usado, "pedido": pedido, "horizonte": horizonte, "historia": [round(v, 4) for v in valores],
            "prevision": [round(p, 4) for p in prevision], "inferior": [round(v, 4) for v in inferior],
            "superior": [round(p + 1.96 * sigma, 4) for p in prevision], "prophet_disponible": PROPHET_DISPONIBLE,
            "arima_disponible": ARIMA_DISPONIBLE}
