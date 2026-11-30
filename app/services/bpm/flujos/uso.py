"""Cifras de uso MEDIDAS de un flujo (docs/BPM.md §12.4): nunca se inventan.

Cada adaptador lee las ejecuciones de su propio motor (solicitudes de aprobación, ejecuciones de
automatizaciones, expedientes de demanda, tareas, ejecuciones del diseñador, evaluaciones de
políticas, tickets) y devuelve un `Uso`. Lo que no se puede medir va como `None` y la pantalla
dice «sin datos»: un `0` solo sale cuando hay tabla de ejecuciones y en el periodo no hubo ninguna.

- `ejecuciones`: cuántas empezaron en el periodo (`dias`, por defecto 90; máximo 365).
- `duracion_media_horas` / `duracion_p90_horas`: de las terminadas en el periodo.
- `atasco`: el paso (o estado, o fase) con más espera media, con cuántos casos se midió.
- Se leen como mucho `LIMITE_FILAS` ejecuciones (las más recientes), como las métricas del motor BPM.
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Iterable, Optional

LIMITE_FILAS = 5000
DIAS_POR_DEFECTO = 90
DIAS_MAXIMO = 365


@dataclass
class Atasco:
    paso: object              # texto, o {es, en, zh} si el origen lo guarda así
    espera_media_horas: float
    casos: int


@dataclass
class Uso:
    #: `True` si el tipo de flujo registra ejecuciones; `False`: todo es «sin datos».
    con_ejecuciones: bool
    fuente: Optional[str] = None
    ejecuciones: Optional[int] = None
    terminadas: Optional[int] = None
    duracion_media_horas: Optional[float] = None
    duracion_p90_horas: Optional[float] = None
    atasco: Optional[Atasco] = None
    extra: dict = field(default_factory=dict)

    def a_dict(self, dias: int) -> dict:
        d = asdict(self)
        d["dias"] = dias
        d["limite_filas"] = LIMITE_FILAS
        return d


def ahora() -> datetime:
    return datetime.now(timezone.utc)


def utc(momento: Optional[datetime]) -> Optional[datetime]:
    """SQLite devuelve fechas sin zona: se leen como UTC."""
    if momento is None:
        return None
    return momento if momento.tzinfo else momento.replace(tzinfo=timezone.utc)


def horas(desde: Optional[datetime], hasta: Optional[datetime]) -> Optional[float]:
    a, b = utc(desde), utc(hasta)
    if a is None or b is None or b < a:
        return None
    return (b - a).total_seconds() / 3600.0


def p90(valores: list[float]) -> Optional[float]:
    """Percentil 90 por rango más cercano (el mismo criterio que las métricas del motor BPM)."""
    if not valores:
        return None
    orden = sorted(valores)
    return orden[max(0, math.ceil(0.9 * len(orden)) - 1)]


def media(valores: list[float]) -> Optional[float]:
    return sum(valores) / len(valores) if valores else None


def redondear(v: Optional[float]) -> Optional[float]:
    return None if v is None else round(v, 2)


def duraciones(uso: Uso, valores: Iterable[Optional[float]]) -> Uso:
    lista = [v for v in valores if v is not None]
    uso.terminadas = len(lista)
    uso.duracion_media_horas = redondear(media(lista))
    uso.duracion_p90_horas = redondear(p90(lista))
    return uso


def atasco_de(esperas: dict, nombres: Optional[dict] = None) -> Optional[Atasco]:
    """`esperas`: {paso: [horas, …]} → el paso con más espera media (a igualdad, más casos)."""
    mejor = None
    for paso, lista in esperas.items():
        lista = [v for v in lista if v is not None]
        if not lista:
            continue
        m = media(lista)
        clave = (m, len(lista))
        if mejor is None or clave > mejor[0]:
            mejor = (clave, paso, m, len(lista))
    if mejor is None:
        return None
    _c, paso, m, n = mejor
    return Atasco(paso=(nombres or {}).get(paso, paso), espera_media_horas=round(m, 2), casos=n)


def sin_ejecuciones(fuente: Optional[str] = None, **extra) -> Uso:
    """El tipo no registra ejecuciones medibles: todo «sin datos»."""
    return Uso(con_ejecuciones=False, fuente=fuente, extra=extra)
