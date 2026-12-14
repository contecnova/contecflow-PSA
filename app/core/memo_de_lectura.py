"""Memoria de lecturas repetidas DENTRO de un cálculo de solo lectura (PENDIENTE 79, 13-12-2026).

Una pantalla que calcula lo mismo para muchas filas (la bandeja de ausencias: el horario, el cuadrante y el saldo de
cada petición) relee una y otra vez las mismas tablas pequeñas con los mismos parámetros: la lista de turnos, los
festivos de un rango, los externos de una persona. Con `leyendo(db)` alrededor del cálculo, `memo(db, clave, cargar)`
lee cada clave una sola vez; fuera de él, `memo` llama siempre a `cargar` (el comportamiento de siempre).

Solo para cálculos que no escriben: la memoria vive en `db.info` mientras dura el `with` y se borra al salir. Lo
devuelto se comparte entre las filas: quien lo use no debe modificarlo.

**Ámbito** (`declarar_ambito(db, personas, desde, hasta)` dentro de `leyendo`): quien sabe de antemano a qué
personas y fechas va a preguntar (la bandeja: las personas de las peticiones y los periodos de sus saldos) lo
declara, y las lecturas por persona y rango (cuadrante, festivos, externos, personas) cargan UNA vez lo de todo el
ámbito y filtran en memoria (`ambito(db, ids, desde, hasta)`). Lo que cae fuera del ámbito se lee como siempre: el ámbito solo ahorra consultas,
nunca cambia el resultado.
"""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date
from typing import Callable, Hashable, Iterable, Iterator, Optional, TypeVar

from sqlalchemy.orm import Session

CLAVE = "_memo_de_lectura"
CLAVE_AMBITO = "_ambito_de_lectura"
T = TypeVar("T")


@dataclass(frozen=True)
class Ambito:
    """Las personas y el rango de fechas que un cálculo de solo lectura va a consultar."""
    personas: frozenset
    desde: date
    hasta: date

    def cubre(self, ids: Optional[Iterable[str]], desde: Optional[date], hasta: Optional[date]) -> bool:
        if (desde is not None and desde < self.desde) or (hasta is not None and hasta > self.hasta):
            return False
        return ids is None or set(ids) <= self.personas


@contextmanager
def leyendo(db: Session) -> Iterator[None]:
    """Activa la memoria durante el bloque (anidado: usa la de fuera)."""
    if CLAVE in db.info:
        yield
        return
    db.info[CLAVE] = {}
    try:
        yield
    finally:
        db.info.pop(CLAVE, None)
        db.info.pop(CLAVE_AMBITO, None)


def declarar_ambito(db: Session, personas: Iterable[str], desde: Optional[date], hasta: Optional[date]) -> None:
    """Dentro de `leyendo(db)`, el ámbito (ver arriba); dura lo que el `with`. Sin fechas o fuera de `leyendo`, nada."""
    if CLAVE in db.info and desde is not None and hasta is not None and desde <= hasta:
        db.info[CLAVE_AMBITO] = Ambito(frozenset(p for p in personas if p), desde, hasta)


def ambito(db: Session, ids: Optional[Iterable[str]], desde: Optional[date] = None,
           hasta: Optional[date] = None) -> Optional[Ambito]:
    """El ámbito declarado si cubre esas personas y fechas (`None`: no importa quién o cuándo); si no, `None`."""
    a = db.info.get(CLAVE_AMBITO) if db is not None and hasattr(db, "info") else None
    return a if a is not None and a.cubre(ids, desde, hasta) else None


def guardar(db: Session, clave: Hashable, valor) -> None:
    """Deja `valor` en la memoria con esa clave (quien ya lo leyó de otra forma); fuera de `leyendo`, nada."""
    memoria = db.info.get(CLAVE) if db is not None and hasattr(db, "info") else None
    if memoria is not None:
        memoria[clave] = valor


def leido(db: Session, clave: Hashable):
    """Lo guardado con esa clave dentro de `leyendo`, o `None`."""
    memoria = db.info.get(CLAVE) if db is not None and hasattr(db, "info") else None
    return None if memoria is None else memoria.get(clave)


def memo(db: Session, clave: Hashable, cargar: Callable[[], T]) -> T:
    """`cargar()` una vez por `clave` dentro de `leyendo(db)`; fuera, siempre."""
    memoria = db.info.get(CLAVE) if db is not None and hasattr(db, "info") else None
    if memoria is None:
        return cargar()
    if clave not in memoria:
        memoria[clave] = cargar()
    return memoria[clave]
