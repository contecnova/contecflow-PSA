"""Propuesta de gráfico con lista blanca (docs/MOTOR_ANALITICO.md §11.9).

Un gráfico mal elegido no da error: da una impresión equivocada. Por eso la propuesta (del
modelo, de la métrica o de la forma del resultado) se **comprueba contra los datos** y, si
no encaja, se cae a tabla:

- tarta/embudo: una serie, valores no negativos; la tarta como mucho 12 porciones; el
  embudo no crece;
- dispersión: eje X numérico;
- mapa de calor: dos dimensiones y un valor numérico;
- indicador (`kpi_card`): UNA fila;
- mapa de puntos: `lat` y `lon` dentro de su rango;
- cartesianos: el eje X y las series existen y las series son numéricas.

Salida: `{"tipo", "x", "y": [...], "z" (solo mapa de calor), "titulo", "origen"}` con
`origen` en `modelo`, `metrica`, `forma` o `tabla`. Los datos NO van aquí: la pantalla los
toma de `columnas`/`filas` de la respuesta.
"""
from __future__ import annotations

import re
from typing import Any, Optional

from app.services.analitica.metricas.modelo import GRAFICOS

CARTESIANOS = ("bar_chart", "line_chart", "timeseries_line", "area_chart", "scatter_chart", "combo_chart")
DE_REPARTO = ("pie_chart", "funnel_chart")
MAX_PORCIONES = 12
MAX_CELDAS_CALOR = 400
_FECHA = re.compile(r"^\d{4}-\d{2}(-\d{2})?([T ][\d:.]+)?([+-]\d{2}:?\d{2}|Z)?$")


def _numero(v: Any) -> Optional[float]:
    if isinstance(v, bool) or v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    try:
        return float(str(v))
    except ValueError:
        return None


def _perfil(columnas: list, filas: list) -> dict:
    """Por columna: numérica, fecha o categoría (mirando los valores no nulos)."""
    perfil = {}
    for i, nombre in enumerate(columnas):
        valores = [f[i] for f in filas if i < len(f) and f[i] is not None]
        if valores and all(_numero(v) is not None for v in valores):
            perfil[nombre] = "numero"
        elif valores and all(isinstance(v, str) and _FECHA.match(v) for v in valores):
            perfil[nombre] = "fecha"
        else:
            perfil[nombre] = "categoria"
    return perfil


def _valores(columnas: list, filas: list, nombre: str) -> list:
    i = columnas.index(nombre)
    return [f[i] for f in filas if i < len(f)]


def _encaja_mapa(columnas: list, filas: list) -> bool:
    """Mapa de puntos: `lat` y `lon` dentro de su rango."""
    if not {"lat", "lon"} <= set(columnas) or not filas:
        return False
    lat = [_numero(v) for v in _valores(columnas, filas, "lat")]
    lon = [_numero(v) for v in _valores(columnas, filas, "lon")]
    return all(v is not None and abs(v) <= 90 for v in lat) and all(v is not None and abs(v) <= 180 for v in lon)


def _ejes_numericos(x: Optional[str], y: list, columnas: list, perfil: dict) -> bool:
    """El eje X y las series existen y las series son numéricas."""
    if not x or x not in columnas or not y or any(c not in columnas for c in y):
        return False
    return all(perfil.get(c) == "numero" for c in y)


def _encaja_reparto(tipo: str, y: list, columnas: list, filas: list) -> bool:
    """Tarta/embudo: una serie, valores no negativos; la tarta como mucho 12 porciones; el embudo no crece."""
    if len(y) != 1:
        return False
    valores = [_numero(v) for v in _valores(columnas, filas, y[0])]
    if any(v is None or v < 0 for v in valores):
        return False
    if tipo == "pie_chart" and len(filas) > MAX_PORCIONES:
        return False
    return not (tipo == "funnel_chart" and any(a < b for a, b in zip(valores, valores[1:], strict=False)))


def _encaja_cartesiano(tipo: str, x: str, y: list, z: Optional[str], columnas: list, filas: list,
                       perfil: dict) -> bool:
    if tipo == "heatmap":
        return bool(z and z in columnas and perfil.get(z) != "numero" and len(y) == 1
                    and len(filas) <= MAX_CELDAS_CALOR)
    if tipo == "scatter_chart":
        return perfil.get(x) == "numero"
    if tipo == "timeseries_line":
        return perfil.get(x) == "fecha"
    return tipo in CARTESIANOS


def encaja(tipo: str, x: Optional[str], y: list, columnas: list, filas: list, z: Optional[str] = None) -> bool:
    """¿Los datos encajan con el tipo? (la comprobación que hace valer la lista blanca)."""
    if tipo not in GRAFICOS:
        return False
    if tipo == "table":
        return True
    perfil = _perfil(columnas, filas)
    if tipo == "kpi_card":
        return len(filas) == 1 and (not y or all(c in columnas for c in y))
    if tipo == "map_points":
        return _encaja_mapa(columnas, filas)
    if not _ejes_numericos(x, y, columnas, perfil):
        return False
    if tipo in DE_REPARTO:
        return _encaja_reparto(tipo, y, columnas, filas)
    return _encaja_cartesiano(tipo, x, y, z, columnas, filas, perfil)


def por_forma(columnas: list, filas: list) -> dict:
    """El gráfico que pide la forma del resultado (o tabla)."""
    perfil = _perfil(columnas, filas)
    numericas = [c for c in columnas if perfil[c] == "numero"]
    fechas = [c for c in columnas if perfil[c] == "fecha"]
    categorias = [c for c in columnas if perfil[c] == "categoria"]
    if not filas:
        return {"tipo": "table"}
    if len(filas) == 1 and len(numericas) >= 1 and len(columnas) <= 2:
        return {"tipo": "kpi_card", "y": [numericas[0]]}
    if fechas and numericas and len(filas) > 1:
        return {"tipo": "timeseries_line", "x": fechas[0], "y": numericas[:4]}
    if len(categorias) == 1 and numericas and len(filas) > 1:
        return {"tipo": "bar_chart", "x": categorias[0], "y": numericas[:3]}
    if len(categorias) == 2 and len(numericas) == 1 and len(filas) <= MAX_CELDAS_CALOR:
        return {"tipo": "heatmap", "x": categorias[0], "z": categorias[1], "y": numericas}
    if not categorias and not fechas and len(numericas) == 2 and len(filas) > 2:
        return {"tipo": "scatter_chart", "x": numericas[0], "y": [numericas[1]]}
    return {"tipo": "table"}


def proponer(columnas: list, filas: list, *, sugerencia: Optional[dict] = None,
             grafico_metrica: Optional[str] = None, titulo: str = "") -> dict:
    """La propuesta final: la del modelo si encaja, si no la de la métrica, si no la de la forma."""
    forma = por_forma(columnas, filas)
    candidatos = []
    if isinstance(sugerencia, dict) and sugerencia.get("tipo"):
        y = sugerencia.get("y") or []
        candidatos.append(("modelo", {"tipo": str(sugerencia.get("tipo")), "x": sugerencia.get("x"),
                                      "y": [str(c) for c in (y if isinstance(y, list) else [y])],
                                      "z": sugerencia.get("z")}))
    if grafico_metrica:
        candidatos.append(("metrica", {**forma, "tipo": grafico_metrica}))
    candidatos.append(("forma", forma))
    for origen, c in candidatos:
        if encaja(c["tipo"], c.get("x"), c.get("y") or [], columnas, filas, c.get("z")):
            salida = {"tipo": c["tipo"], "x": c.get("x"), "y": c.get("y") or [], "titulo": titulo[:200],
                      "origen": origen if c["tipo"] != "table" else "tabla"}
            if c.get("z"):
                salida["z"] = c["z"]
            return salida
    return {"tipo": "table", "x": None, "y": [], "titulo": titulo[:200], "origen": "tabla"}
