"""
async_db.py — helper para usar el ORM síncrono dentro de endpoints `async def`.

Audit #C7 — endpoints async con `Depends(get_db)` ejecutaban queries síncronas
en el event loop, bloqueando todas las requests concurrentes. La regla canónica
(documentada en `app/db/session.py:get_db`) es:

  • Si el endpoint NO necesita features async (await request.body(), httpx,
    websocket, SSE asíncrono), declárese como `def` y FastAPI lo correrá en el
    threadpool. Las queries síncronas son seguras allí.

  • Si el endpoint DEBE ser `async def` (webhook que necesita el body raw para
    HMAC, integración con httpx, streaming SSE), entonces toda operación que
    toque la BD síncrona se envuelve con `await run_db(callable, *args)`. Esto
    delega la ejecución al threadpool de Starlette en lugar del event loop.

Uso típico::

    @router.post("/webhooks/fire/{slug}")
    async def fire_webhook(slug: str, request: Request, db: Session = Depends(get_db)):
        body = await request.body()         # legítimamente async
        trigger = await run_db(_svc.get_active_webhook_trigger_by_slug, db, slug)
        await run_db(lambda: webhooks_entrantes.anotar(db, proveedor="disparador", webhook=trigger, ...))
        return {"ok": True}
"""
from __future__ import annotations

import logging
from typing import Any, Callable, TypeVar

from starlette.concurrency import run_in_threadpool

T = TypeVar("T")

log = logging.getLogger(__name__)


async def run_db(func: Callable[..., T], *args: Any, **kwargs: Any) -> T:
    """Run a synchronous DB-bound callable in the Starlette threadpool.

    Mirrors how FastAPI itself executes plain `def` endpoints. Use inside
    `async def` handlers so SQLAlchemy queries never run on the event loop.
    """
    return await run_in_threadpool(lambda: func(*args, **kwargs))


def soltar_transaccion(db) -> None:
    """Cierra la transacción abierta de una sesión de larga vida SIN caducar sus objetos.

    PENDIENTE 66 (10-12-2026, medido en Docker): los WebSocket (notificaciones, chat,
    cuaderno, documentos, portal) abren UNA `SessionLocal()` para toda la conexión.
    Tras su primera consulta la sesión quedaba «idle in transaction» con sus
    `AccessShareLock` durante horas. Cualquier DDL (una migración en caliente) se
    quedaba esperando ese bloqueo y TODAS las consultas posteriores a esas tablas
    se encolaban detrás: la aplicación entera colgada (504) hasta cerrar la pestaña.

    `commit()` de una transacción solo de lectura libera los bloqueos; con
    `expire_on_commit=False` el usuario y lo ya cargado se siguen pudiendo leer en el
    bucle de eventos sin volver a la base (que abriría otra transacción). Si el
    commit falla se deshace: la conexión sigue viva y la siguiente consulta abre otra.
    """
    if db is None:   # conexiones sin sesión (pruebas, `_ConexionColab(db=None)`)
        return
    previo = db.expire_on_commit
    db.expire_on_commit = False
    try:
        db.commit()
    except Exception:
        log.warning("soltar_transaccion: commit fallido; se deshace", exc_info=True)
        db.rollback()
    finally:
        db.expire_on_commit = previo


async def run_db_y_soltar(db, func: Callable[..., T], *args: Any, **kwargs: Any) -> T:
    """`run_db` para sesiones de larga vida: ejecuta y suelta la transacción en el mismo hilo."""
    def _llamar() -> T:
        try:
            return func(*args, **kwargs)
        finally:
            soltar_transaccion(db)
    return await run_in_threadpool(_llamar)


__all__ = ["run_db", "run_db_y_soltar", "soltar_transaccion"]
