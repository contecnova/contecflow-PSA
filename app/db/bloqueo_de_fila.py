"""Bloquear una fila hasta el commit, sin perder lo que aún no se ha escrito.

La sesión no hace autoflush (`SessionLocal`): `db.refresh(fila, with_for_update=True)`
relee la fila de la base y **pisa los cambios pendientes** en memoria. Por eso el
bloqueo se pide siempre por aquí, que los escribe antes.
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.db.session import is_postgres


def bloquear_fila(db: Session, fila) -> None:
    """Escribe lo pendiente y bloquea (y relee) la fila. En SQLite no hay bloqueo de filas."""
    if is_postgres():
        db.flush()
        db.refresh(fila, with_for_update=True)
