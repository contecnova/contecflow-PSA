"""Uniones seguras de una métrica: cómo llegar de su entidad base a otra SIN falsear el número.

Regla única: solo se une siguiendo una relación n:1 DESDE la entidad que se mide HACIA la
que apunta (`imputaciones.proyecto_id → proyectos.id`: cada imputación tiene UN proyecto,
así que unir no multiplica filas). La dirección contraria duplicaría filas (un `COUNT(*)`
de proyectos pasaría a contar imputaciones) y se RECHAZA con su motivo.

`admite_nulos` decide LEFT o INNER: si la clave puede ser nula, un INNER JOIN se llevaría
las filas huérfanas y el total saldría más bajo sin error.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Optional

from app.services.analitica.catalogo.esquema import Esquema

MAX_SALTOS = 3


@dataclass(frozen=True)
class Salto:
    desde: str               # clave de entidad
    hasta: str
    columna_desde: str
    columna_hasta: str
    admite_nulos: bool = True


def camino(esquema: Esquema, base: str, destino: str, *, max_saltos: int = MAX_SALTOS) -> Optional[list[Salto]]:
    """El camino más corto de uniones seguras de `base` a `destino`, o None."""
    base, destino = base.lower(), destino.lower()
    if base == destino:
        return []
    visitadas = {base}
    cola: deque[tuple[str, list[Salto]]] = deque([(base, [])])
    while cola:
        actual, recorrido = cola.popleft()
        if len(recorrido) >= max_saltos:
            continue
        for r in esquema.relaciones:
            if r.origen.lower() != actual or r.destino.lower() in visitadas:
                continue
            ent = esquema.entidad(r.destino)
            if ent is None or not ent.activa:
                continue
            paso = Salto(r.origen, r.destino, r.columna_origen, r.columna_destino, r.admite_nulos)
            if r.destino.lower() == destino:
                return [*recorrido, paso]
            visitadas.add(r.destino.lower())
            cola.append((r.destino.lower(), [*recorrido, paso]))
    return None


def duplicaria_filas(esquema: Esquema, base: str, destino: str) -> bool:
    """¿Hay una relación de `destino` hacia `base`? Entonces unir MULTIPLICARÍA filas."""
    return any(r.origen.lower() == destino.lower() and r.destino.lower() == base.lower() for r in esquema.relaciones)


def alcanzables(esquema: Esquema, base: str) -> set[str]:
    return {base.lower()} | {e.clave for e in esquema.activas() if camino(esquema, base, e.clave) is not None}


def describir(saltos: list[Salto]) -> list[str]:
    """Las uniones en texto, para el recibo («cómo se ha calculado» sin leer SQL)."""
    return [f"{s.desde}.{s.columna_desde} = {s.hasta}.{s.columna_hasta} "
            f"({'puede no existir' if s.admite_nulos else 'siempre existe'})" for s in saltos]
