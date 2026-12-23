"""Un trabajo de arranque lo hace UN proceso (16-12-2026).

La API arranca con varios procesos (`WEB_CONCURRENCY`) y todos ponían al día a la vez lo mismo en cada empresa
(procesos, roles, capa semántica…): uno ganaba y los demás chocaban con la clave única, dejaban una traza en el log
y repetían el trabajo. Con `solo_uno` el primero lo hace y los demás siguen arrancando sin esperarle.
"""
from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator

from sqlalchemy import text
from sqlalchemy import create_engine
from sqlalchemy.pool import NullPool


def _motor_directo():
    """PENDIENTE 118: con PgBouncer en modo transaction, el cerrojo y su liberación podrían caer en conexiones
    distintas del servidor (el cerrojo quedaría tomado). `DATABASE_DIRECT_URL` va directo a PostgreSQL; sin pool."""
    from app.core.config import settings
    url = (settings.DATABASE_DIRECT_URL or "").strip()
    if not url:
        return None
    return create_engine(url, poolclass=NullPool)


@contextmanager
def solo_uno(nombre: str) -> Iterator[bool]:
    """True si este proceso es quien hace `nombre`; False si ya lo está haciendo otro.

    El cerrojo vive en una conexión propia y se suelta al salir, también si el proceso muere. En SQLite (un solo
    proceso) siempre es True.
    """
    from app.db.session import engine
    if engine.dialect.name != "postgresql":
        yield True
        return
    motor = _motor_directo() or engine
    with motor.connect().execution_options(isolation_level="AUTOCOMMIT") as conexion:
        clave = {"k": f"solo_uno:{nombre}"}
        mio = bool(conexion.execute(text("SELECT pg_try_advisory_lock(hashtext(:k))"), clave).scalar())
        try:
            yield mio
        finally:
            if mio:
                conexion.execute(text("SELECT pg_advisory_unlock(hashtext(:k))"), clave)
