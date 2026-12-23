"""Control de admisión y errores de carga de la base (PENDIENTE 100 y 101, 22-12-2026).

Medido en la auditoría del 22-12-2026: con 60 peticiones a la vez contra un worker de uvicorn (pool 10+20,
`DB_POOL_TIMEOUT` 10 s) el p95 fue de 19 s y salían 500 por `sqlalchemy.exc.TimeoutError: QueuePool limit ...
reached`. Sin control de admisión cada petición de más entra igual, espera su conexión hasta 10 s ocupando un hilo y
acaba en 500: la API se hunde en vez de degradar.

Tres piezas:

1. `ControlDeAdmision`, middleware ASGI puro (no `BaseHTTPMiddleware`): como mucho `ADMISION_MAX_PETICIONES`
   peticiones dentro a la vez por proceso (0 = `DB_POOL_SIZE + DB_MAX_OVERFLOW`, las conexiones que el proceso puede
   tener). La que no cabe espera hasta `ADMISION_ESPERA_MAX_MS` y, si sigue sin hueco, 503 `servidor_ocupado` con
   `Retry-After` (`ADMISION_REINTENTAR_TRAS_S`). El hueco se libera al empezar la respuesta (lo caro, el endpoint y su
   base, ya pasó): un flujo SSE o una descarga lenta no lo retienen. Fuera del control: WebSocket, `lifespan` y
   `ADMISION_RUTAS_EXCLUIDAS` (sondas, métricas y estáticos).
2. `pool_agotado`: el pool agotado pese a todo (`sqlalchemy.exc.TimeoutError`) da el mismo 503 con `Retry-After`,
   no un 500.
3. `operacion_de_base`: una consulta cortada por `statement_timeout` (SQLSTATE 57014) o una conexión cerrada por
   `idle_in_transaction_session_timeout` (25P03) da 503 `operacion_demasiado_larga`, traducible, no un 500.

Cada rechazo cuenta en `contecflow_peticiones_rechazadas_por_carga_total{motivo}` y deja un aviso en el log como mucho
cada `ADMISION_AVISO_CADA_S` por motivo (con cuántos hubo): bajo carga, un aviso por petición sería otro problema.

`ajustar_hilos()` (al arrancar) deja el threadpool de anyio, donde corren los endpoints `def`, coherente con el
límite: `API_HILOS` o, si es 0, el mayor entre los 40 de anyio y el límite de admisión.
"""
from __future__ import annotations

import asyncio
import json
import logging
import threading
import time
import weakref

from app.core.config import settings
from app.core.codigos_de_error import texto
from app.core.metricas_empresa import anotar_codigo_de_error
from fastapi.responses import JSONResponse

logger = logging.getLogger(__name__)

OCUPADO = "servidor_ocupado"
DEMASIADO_LARGA = "operacion_demasiado_larga"
#: SQLSTATE de PostgreSQL: consulta cancelada (statement_timeout) y sesión cortada por transacción inactiva.
_SQLSTATE_TIEMPO = frozenset({"57014", "25P03"})

_avisos: dict[str, list] = {}   # motivo -> [instante del último aviso, rechazos sin avisar]
_avisos_cerrojo = threading.Lock()


def limite() -> int:
    """Peticiones a la vez por proceso: `ADMISION_MAX_PETICIONES` o, si es 0, el tamaño total del pool."""
    propio = int(settings.ADMISION_MAX_PETICIONES or 0)
    return propio if propio > 0 else int(settings.DB_POOL_SIZE) + int(settings.DB_MAX_OVERFLOW)


def _excluida(ruta: str) -> bool:
    """`/health` excluye `/health` y `/health/...`; `/static/` excluye todo lo que empieza así."""
    for entrada in str(settings.ADMISION_RUTAS_EXCLUIDAS or "").split(","):
        entrada = entrada.strip()
        if not entrada:
            continue
        base = entrada.rstrip("/")
        if ruta == base or ruta.startswith(base + "/"):
            return True
    return False


def _reintentar_tras() -> str:
    return str(int(settings.ADMISION_REINTENTAR_TRAS_S))


def _cuerpo(codigo: str, params: dict) -> dict:
    return {"detail": texto(codigo, params), "code": codigo, "params": params}


def registrar_rechazo(motivo: str, ruta: str) -> None:
    """Métrica y aviso agrupado en el log (uno cada `ADMISION_AVISO_CADA_S` por motivo)."""
    try:
        from app.core.metrics import peticiones_rechazadas_por_carga_total
        peticiones_rechazadas_por_carga_total.labels(motivo=motivo).inc()
    except Exception:  # motivo: la métrica es un extra: rechazar la petición no depende de anotarla
        logger.debug("peticiones_rechazadas_por_carga_total: no anotada", exc_info=True)
    ahora = time.monotonic()
    with _avisos_cerrojo:
        ultimo, pendientes = _avisos.get(motivo, (None, 0))
        pendientes += 1
        cada = float(settings.ADMISION_AVISO_CADA_S or 0)
        if ultimo is not None and ahora - ultimo < cada:
            _avisos[motivo] = [ultimo, pendientes]
            return
        _avisos[motivo] = [ahora, 0]
    logger.warning("Carga: %d petición(es) rechazada(s) con 503 por %s (última: %s; límite %d por proceso)",
                   pendientes, motivo, ruta, limite())


# ── 1. Middleware ─────────────────────────────────────────────────────────────

async def _entrar(semaforo: asyncio.Semaphore) -> bool:
    if not semaforo.locked():
        await semaforo.acquire()
        return True
    espera = int(settings.ADMISION_ESPERA_MAX_MS or 0) / 1000
    if espera <= 0:
        return False
    try:
        await asyncio.wait_for(semaforo.acquire(), espera)
    except asyncio.TimeoutError:
        return False
    return True


async def _responder_503(send) -> None:
    cuerpo = json.dumps(_cuerpo(OCUPADO, {"segundos": int(settings.ADMISION_REINTENTAR_TRAS_S)})).encode()
    await send({"type": "http.response.start", "status": 503,
                "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(cuerpo)).encode()),
                            (b"retry-after", _reintentar_tras().encode()), (b"cache-control", b"no-store")]})
    await send({"type": "http.response.body", "body": cuerpo})


class _Hueco:
    """El hueco del semáforo de una petición: se suelta una sola vez, al empezar la respuesta o al terminar."""

    def __init__(self, semaforo: asyncio.Semaphore, send):
        self._semaforo = semaforo
        self._send = send
        self._suelto = False

    def soltar(self) -> None:
        if not self._suelto:
            self._suelto = True
            self._semaforo.release()

    async def send(self, mensaje) -> None:
        if mensaje.get("type") == "http.response.start":
            self.soltar()
        await self._send(mensaje)


class ControlDeAdmision:
    """Middleware ASGI: como mucho `limite()` peticiones HTTP dentro a la vez en este proceso."""

    def __init__(self, app):
        self.app = app
        # Un semáforo por bucle de eventos (en producción hay uno; los tests abren varios).
        self._semaforos: weakref.WeakKeyDictionary = weakref.WeakKeyDictionary()

    def _semaforo(self) -> asyncio.Semaphore:
        bucle = asyncio.get_running_loop()
        semaforo = self._semaforos.get(bucle)
        if semaforo is None:
            semaforo = self._semaforos[bucle] = asyncio.Semaphore(limite())
        return semaforo

    async def __call__(self, scope, receive, send):
        if scope.get("type") != "http" or not settings.ADMISION_ACTIVA or _excluida(scope.get("path") or ""):
            return await self.app(scope, receive, send)
        semaforo = self._semaforo()
        if not await _entrar(semaforo):
            registrar_rechazo("admision", scope.get("path") or "")
            await _responder_503(send)
            return
        hueco = _Hueco(semaforo, send)
        try:
            await self.app(scope, receive, hueco.send)
        finally:
            hueco.soltar()


# ── 2 y 3. Manejadores de excepciones ─────────────────────────────────────────

async def pool_agotado(request, exc):
    """`sqlalchemy.exc.TimeoutError` (pool sin conexiones en `DB_POOL_TIMEOUT`): 503 con `Retry-After`."""
    registrar_rechazo("pool", request.url.path)
    anotar_codigo_de_error(request, OCUPADO)
    return JSONResponse(status_code=503, content=_cuerpo(OCUPADO, {"segundos": int(settings.ADMISION_REINTENTAR_TRAS_S)}),
                        headers={"Retry-After": _reintentar_tras(), "Cache-Control": "no-store"})


def es_tiempo_agotado(exc) -> bool:
    """¿La excepción de SQLAlchemy viene de `statement_timeout` o `idle_in_transaction_session_timeout`?"""
    original = getattr(exc, "orig", None)
    codigo = getattr(original, "pgcode", None) or getattr(original, "sqlstate", None)
    return codigo in _SQLSTATE_TIEMPO


async def operacion_de_base(request, exc):
    """`OperationalError`: si es un tiempo límite de PostgreSQL, 503 traducible; si no, sigue como hasta ahora (500)."""
    if not es_tiempo_agotado(exc):
        raise exc
    registrar_rechazo("tiempo_limite", request.url.path)
    anotar_codigo_de_error(request, DEMASIADO_LARGA)
    # Sin `Retry-After`: repetir la misma operación tardaría lo mismo.
    return JSONResponse(status_code=503, content=_cuerpo(DEMASIADO_LARGA, {}), headers={"Cache-Control": "no-store"})


# ── Threadpool ────────────────────────────────────────────────────────────────

def hilos_deseados(actuales: int) -> int:
    propio = int(settings.API_HILOS or 0)
    return propio if propio > 0 else max(int(actuales), limite())


def ajustar_hilos() -> int:
    """Fija los hilos del threadpool de anyio del bucle en curso (llamar dentro del `lifespan`)."""
    # import tardío: anyio.to_thread no se carga al arrancar
    import anyio.to_thread
    limitador = anyio.to_thread.current_default_thread_limiter()
    deseados = hilos_deseados(limitador.total_tokens)
    if deseados != limitador.total_tokens:
        limitador.total_tokens = deseados
    logger.info("Admisión: %s peticiones a la vez por proceso; %d hilos para los endpoints",
                limite() if settings.ADMISION_ACTIVA else "sin límite de", deseados)
    return deseados
