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
from app.models.bpmn_process import BPMNInstance as I, BPMNInstanceStep as S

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
    # import tardío: los tests sustituyen `utcnow_aware`
    from app.core.timeutil import utcnow_aware  # PENDIENTE 146: un único reloj
    return utcnow_aware()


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


#: Pasos de una instancia que miden una espera o un trabajo (los instantáneos —compuertas que
#: reparten, inicio, fin— no tienen `wait_kind`).
_ESPERAS_MEDIBLES = ("task", "decision", "timer", "job", "retry", "incident", "approval", "message")


def de_instancias(db, org: str, tipo: str, origen_id: str, desde: datetime) -> tuple[int, list, dict]:
    """FLUJOS_EN_BPM P4: (ejecuciones, duraciones en horas de las terminadas, {paso: [horas de espera]})
    de las instancias BPMN de un flujo (`bpmn_instances.origen_tipo`/`origen_id`), las nuevas y las
    copiadas del motor viejo en la retirada (P6). Mismo criterio que antes: duración solo de las
    completadas y con fin posterior al inicio; la espera de un paso, hasta que se completó o hasta
    ahora si sigue pendiente."""
    insts = (db.query(I.id, I.status, I.started_at, I.ended_at)
             .filter(I.organization_id == org, I.origen_tipo == tipo, I.origen_id == str(origen_id),
                     I.started_at >= desde)
             .order_by(I.started_at.desc()).limit(LIMITE_FILAS).all())
    durs = [horas(i.started_at, i.ended_at) for i in insts
            if i.status == "completed" and i.ended_at and utc(i.ended_at) > utc(i.started_at)]
    esperas: dict = {}
    if insts:
        momento = ahora()
        ids = [i.id for i in insts]
        for k in range(0, len(ids), 500):
            for s in (db.query(S.name, S.element_id, S.status, S.created_at, S.completed_at, S.wait_kind)
                      .filter(S.organization_id == org, S.instance_id.in_(ids[k:k + 500]),
                              S.wait_kind.in_(_ESPERAS_MEDIBLES))):
                fin = s.completed_at or (momento if s.status == "active" else None)
                esperas.setdefault(s.name or s.element_id, []).append(horas(s.created_at, fin))
    return len(insts), durs, esperas
