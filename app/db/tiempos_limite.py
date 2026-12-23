"""Tiempos límite de PostgreSQL por conexión (PENDIENTE 100, 22-12-2026).

Medido en la auditoría del 22-12-2026: `SHOW statement_timeout` y `SHOW idle_in_transaction_session_timeout`
devolvían 0 y nada en `app/db`, `app/core` ni `docker-compose.yml` los fijaba (solo la analítica ponía el suyo con
`set_config(..., true)` en `app/services/analitica/sql/sesion.py`). Una consulta desbocada o una transacción que alguien
dejó abierta retenían su conexión del pool para siempre, y con el pool por proceso eso es un hueco menos para todos.

Cómo:

- Cada conexión nueva de los motores de la aplicación (principal, analítica y réplica de lectura) se abre con
  `options=-c statement_timeout=N -c idle_in_transaction_session_timeout=M` en el paquete de arranque (evento
  `do_connect`: sin consulta de más y leído en el momento de conectar, así vale el perfil vigente).
- Dos perfiles: **api** (por defecto: `DB_STATEMENT_TIMEOUT_MS`, `DB_IDLE_IN_TRANSACTION_TIMEOUT_MS`) y **tareas**
  (`DB_TAREAS_*`, más largos). El worker de Celery pasa a «tareas» al arrancar (`app/worker.py`, señal
  `worker_init`) y descarta las conexiones ya abiertas para que las nuevas lleven sus tiempos.
- Una sesión `worker_db_session()` que corra dentro de la API (modo sin Celery o en línea), o cualquier sesión abierta
  por una tarea de Celery que se ejecute en la API (`como_tareas`, desde `TareaDeSistema`), fija en cada transacción
  los tiempos de tareas con `set_config(..., true)` (solo vive lo que la transacción; una consulta más por transacción
  y solo en ese caso: en el worker la conexión ya los trae).
- Lo que fija su propio tiempo en la transacción (la analítica, `ANALITICA_TIEMPO_MAX_MS`) sigue mandando: un
  `SET LOCAL` pisa al de la conexión.
- Las migraciones de Alembic (`alembic/env.py`, `scripts/migrar.py`) crean su propio motor sin esto: un
  `CREATE INDEX CONCURRENTLY` largo no hereda el límite de la API. El servicio `migrate` de Docker pone además
  0 en los ajustes para lo que corre tras migrar.
- 0 = la aplicación no fija ese tiempo: vale el del servidor o el del rol. Con PgBouncer en modo transaction,
  que no admite `options` en el arranque, se ponen a 0 y se fijan en la base (`ALTER ROLE app SET ...`).

Solo PostgreSQL: en SQLite (tests) no se instala nada.
"""
from __future__ import annotations

import contextvars
import logging
from contextlib import contextmanager

from sqlalchemy import event, text

from app.core.config import settings

logger = logging.getLogger(__name__)

API = "api"
TAREAS = "tareas"
#: Clave de `Session.info` con el perfil de la sesión (lo pone `worker_db_session`).
MARCA_DE_SESION = "tiempos_limite"

_perfil = API
_motores: list = []
#: Trabajo de tareas en curso en este hilo/contexto (`como_tareas`): una tarea de Celery llamada en la API.
_en_tareas: contextvars.ContextVar[bool] = contextvars.ContextVar("tiempos_limite_en_tareas", default=False)

_SQL_TAREAS = text("SELECT set_config('statement_timeout', :st, true), "
                   "set_config('idle_in_transaction_session_timeout', :idle, true)")


def perfil() -> str:
    """El perfil de tiempos del proceso: `api` o `tareas`."""
    return _perfil


def limites(de: str | None = None) -> tuple[int, int]:
    """(statement_timeout, idle_in_transaction_session_timeout) en ms del perfil (el del proceso si no se dice)."""
    if (de or _perfil) == TAREAS:
        return (int(settings.DB_TAREAS_STATEMENT_TIMEOUT_MS or 0),
                int(settings.DB_TAREAS_IDLE_IN_TRANSACTION_TIMEOUT_MS or 0))
    return int(settings.DB_STATEMENT_TIMEOUT_MS or 0), int(settings.DB_IDLE_IN_TRANSACTION_TIMEOUT_MS or 0)


def opciones(de: str | None = None) -> str:
    """El `options` de libpq con los tiempos del perfil; vacío si los dos son 0."""
    sentencia, inactiva = limites(de)
    partes = []
    if sentencia > 0:
        partes.append(f"-c statement_timeout={sentencia}")
    if inactiva > 0:
        partes.append(f"-c idle_in_transaction_session_timeout={inactiva}")
    return " ".join(partes)


def _al_conectar(_dialecto, _registro, _cargs, cparams) -> None:
    """`do_connect`: añade los tiempos a las `options` que ya trajera la URL (las nuestras, detrás, mandan).

    A través de PgBouncer (PENDIENTE 118) el perfil «api» no manda nada: PgBouncer rechaza `options` y fija los
    mismos tiempos con su `connect_query`. El perfil «tareas» conecta directo a PostgreSQL y sí los manda.
    """
    if settings.DB_A_TRAVES_DE_PGBOUNCER and _perfil == API:
        return
    extra = opciones()
    if extra:
        previas = str(cparams.get("options") or "").strip()
        cparams["options"] = f"{previas} {extra}".strip()


def instalar(motor) -> None:
    """Pone los tiempos en cada conexión nueva del motor (solo PostgreSQL)."""
    if motor.dialect.name != "postgresql":
        return
    event.listen(motor, "do_connect", _al_conectar)
    _motores.append(motor)


def fijar_perfil(nuevo: str) -> None:
    """Cambia el perfil del proceso y descarta las conexiones abiertas (las nuevas salen con los tiempos nuevos)."""
    global _perfil
    if nuevo not in (API, TAREAS):
        raise ValueError(f"perfil de tiempos desconocido: {nuevo}")
    if nuevo == _perfil:
        return
    _perfil = nuevo
    for motor in _motores:
        motor.dispose()
    logger.info("Tiempos límite de PostgreSQL: perfil %s (%s)", nuevo, opciones() or "sin límite de la aplicación")


@contextmanager
def como_tareas():
    """Lo que corra dentro (una tarea de Celery ejecutada en la API: APScheduler o en línea) usa los tiempos de tareas."""
    marca = _en_tareas.set(True)
    try:
        yield
    finally:
        _en_tareas.reset(marca)


def en_transaccion(sesion, conexion) -> None:
    """`after_begin`: una sesión de tareas en un proceso «api» fija los tiempos de tareas en su transacción."""
    if _perfil == TAREAS or not (sesion.info.get(MARCA_DE_SESION) == TAREAS or _en_tareas.get()):
        return
    if conexion.dialect.name != "postgresql":
        return
    sentencia, inactiva = limites(TAREAS)
    conexion.execute(_SQL_TAREAS, {"st": str(sentencia), "idle": str(inactiva)})
