"""Cargar de una vez las filas que después se piden una a una (PENDIENTE 86, 16-12-2026).

Docs: docs/RENDIMIENTO.md. Para listas cuyo serializador hace `db.get(Modelo, id)` por fila."""
from __future__ import annotations

from typing import Iterable, Optional

from sqlalchemy.orm import Session


def precargar(db: Session, modelo, ids: Iterable[Optional[str]], *opciones) -> list:
    """Las filas de `ids`, en una consulta. Mientras quien llama guarde la lista, los `db.get` del serializador las
    encuentran en la sesión en vez de ir a la base. `opciones`: las de carga (`query.options`)."""
    ids = {i for i in ids if i}
    return db.query(modelo).options(*opciones).filter(modelo.id.in_(ids)).all() if ids else []
