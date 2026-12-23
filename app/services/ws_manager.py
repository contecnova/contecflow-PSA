"""WebSocket connection manager — extraído de `app/api/v1/endpoints/ws.py`
para romper la dependencia inversa `services → endpoints`.

Tanto el endpoint `ws.py` como otros servicios (`notifications.py`)
deben importar la instancia singleton `manager` desde aquí.

PENDIENTE 135 (22-12-2026):
- Cada envío tiene plazo (`WS_ENVIO_PLAZO_S`, `asyncio.wait_for`) y las sesiones de un usuario se atienden a la
  vez: un cliente que no lee (red lenta, pestaña congelada) se desconecta en vez de retener el reparto a todos.
- El suscriptor de Redis que cae se reinicia solo con espera creciente acotada (`WS_SUSCRIPTOR_ESPERA_INICIAL_S`,
  doble en cada fallo seguido, hasta `WS_SUSCRIPTOR_ESPERA_MAX_S`); antes esperaba 30 s fijos y solo volvía a
  arrancar cuando se conectaba alguien nuevo, así que los ya conectados se quedaban sin avisos de otros workers.
Test: `tests/test_ws_manager_plazo_y_suscriptor_135.py` (sin red).
"""
from __future__ import annotations

import asyncio
import json
import logging
from typing import Dict, List, Optional

from app.core.config import settings

log = logging.getLogger(__name__)

_REDIS_URL: str = settings.REDIS_URL or ""



def canal_de_usuario(user_id: str) -> str:
    """El canal Redis por el que llega a un usuario lo que se le empuja por WS."""
    return f"contecflow:ws:{user_id}"


# ── Redis client (perezoso) ──────────────────────────────────────────────────
_redis_client = None
_redis_client_lock: Optional[asyncio.Lock] = None


async def _get_redis():
    """Return the module-level shared Redis client, creating it once."""
    global _redis_client, _redis_client_lock
    if _redis_client_lock is None:
        _redis_client_lock = asyncio.Lock()
    async with _redis_client_lock:
        if _redis_client is None:
            import redis.asyncio as aioredis
            _redis_client = aioredis.from_url(_REDIS_URL, decode_responses=True)
    return _redis_client


# ── Connection Manager ───────────────────────────────────────────────────────
class ConnectionManager:
    """Manages local WebSocket connections for this worker process.

    When Redis is available, uses Pub/Sub to forward messages published by
    any worker to all connected clients regardless of which worker they hit.
    Without Redis, messages only reach clients on the same worker (dev mode).
    """

    def __init__(self) -> None:
        self.connections: Dict[str, List] = {}   # user_id → [WebSocket, ...]
        self._redis_sub_task: Optional[asyncio.Task] = None
        self._suscripcion_establecida = False

    async def connect(self, websocket, user_id: str) -> None:
        await websocket.accept()
        if user_id not in self.connections:
            self.connections[user_id] = []
        self.connections[user_id].append(websocket)
        log.info("WS: %s conectado (%s sesiones)", user_id, len(self.connections[user_id]))
        if _REDIS_URL and (self._redis_sub_task is None or self._redis_sub_task.done()):
            self._redis_sub_task = asyncio.create_task(self._redis_subscriber())

    def disconnect(self, websocket, user_id: str) -> None:
        if user_id in self.connections:
            self.connections[user_id] = [ws for ws in self.connections[user_id] if ws != websocket]
            if not self.connections[user_id]:
                del self.connections[user_id]
        log.info("WS: %s desconectado", user_id)

    async def _enviar(self, ws, texto: str, plazo: float, user_id: str) -> bool:
        """Envía con plazo. `False` si no se pudo (error o cliente lento): esa sesión se da por muerta."""
        try:
            await asyncio.wait_for(ws.send_text(texto), timeout=plazo)
            return True
        except asyncio.TimeoutError:
            log.info("WS: cliente lento de %s (más de %ss sin leer); se desconecta", user_id, plazo)
        except Exception:  # motivo: conexión muerta: se cierra y se quita, el aviso llega por el respaldo del navegador
            log.debug("WS send_text failed for user=%s; marking connection dead", user_id, exc_info=True)
        try:
            await asyncio.wait_for(ws.close(code=1011), timeout=plazo)
        except Exception:  # motivo: la conexión ya estaba rota: cerrarla es limpieza
            log.debug("WS: cierre de la sesión de %s fallido", user_id, exc_info=True)
        return False

    async def send_to_user(self, user_id: str, message: dict) -> None:
        """Send a message to all active sessions of a user on this worker (a la vez y con plazo)."""
        sesiones = list(self.connections.get(user_id) or ())
        if not sesiones:
            return
        texto = json.dumps(message)
        plazo = float(settings.WS_ENVIO_PLAZO_S)
        resultados = await asyncio.gather(*(self._enviar(ws, texto, plazo, user_id) for ws in sesiones))
        for ws, ok in zip(sesiones, resultados, strict=True):
            if not ok:
                self.disconnect(ws, user_id)

    async def publish(self, user_id: str, message: dict) -> None:
        """Publish a message for a user.

        With Redis: publishes to the shared channel so ALL workers deliver it.
        Without Redis: delivers locally (dev / single-worker).
        """
        if _REDIS_URL:
            try:
                r = await _get_redis()
                await r.publish(canal_de_usuario(user_id), json.dumps(message))
                return
            except Exception as exc:
                log.warning("Redis publish failed, falling back to local: %s", exc)
        await self.send_to_user(user_id, message)

    async def broadcast(self, message: dict) -> None:
        """Send to all locally connected users."""
        for user_id in list(self.connections.keys()):
            await self.send_to_user(user_id, message)

    async def _escuchar_redis(self) -> None:
        """Una sesión de suscripción: vuelve (o lanza) cuando se corta la conexión con Redis."""
        r = await _get_redis()
        pubsub = r.pubsub()
        try:
            await pubsub.psubscribe("contecflow:ws:*")
            log.info("WS: Redis Pub/Sub subscriber started (pattern=contecflow:ws:*)")
            self._suscripcion_establecida = True
            async for raw in pubsub.listen():
                if raw["type"] != "pmessage":
                    continue
                channel: str = raw.get("channel", "")
                user_id = channel.removeprefix("contecflow:ws:")
                if not user_id or user_id not in self.connections:
                    continue
                try:
                    msg = json.loads(raw["data"])
                except Exception as exc:  # motivo: mensaje malformado del bus: se descarta
                    log.debug("WS Redis subscriber parse error: %s", exc)
                    continue
                await self.send_to_user(user_id, msg)
        finally:
            try:
                await pubsub.aclose()
            except Exception:  # motivo: cierre del pubsub al salir: limpieza
                log.debug("WS: cierre del pubsub fallido", exc_info=True)

    async def _redis_subscriber(self) -> None:
        """Tarea de fondo: escucha Redis y, si cae, se reinicia sola con espera creciente acotada.

        La espera vuelve a la inicial en cuanto una suscripción llega a establecerse. Sigue mientras haya
        sesiones abiertas en este worker; sin ninguna, termina y la arranca la siguiente conexión.
        """
        espera = float(settings.WS_SUSCRIPTOR_ESPERA_INICIAL_S)
        while True:
            self._suscripcion_establecida = False
            try:
                await self._escuchar_redis()
                motivo = "la conexión se cerró"
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                motivo = str(exc) or type(exc).__name__
                log.debug("WS: el suscriptor de Redis se cortó", exc_info=True)
            if self._suscripcion_establecida:   # llegó a funcionar: la espera vuelve a empezar
                espera = float(settings.WS_SUSCRIPTOR_ESPERA_INICIAL_S)
            if not self.connections:
                log.info("WS: suscriptor de Redis parado (%s) y sin sesiones; arrancará con la siguiente", motivo)
                self._redis_sub_task = None
                return
            log.warning("WS Redis subscriber caído (%s). Reintentando en %.1fs", motivo, espera)
            await asyncio.sleep(espera)
            espera = min(espera * 2, float(settings.WS_SUSCRIPTOR_ESPERA_MAX_S))

    def connected_users(self) -> List[str]:
        return list(self.connections.keys())

    def total_connections(self) -> int:
        return sum(len(v) for v in self.connections.values())


# Singleton compartido a nivel de proceso
manager = ConnectionManager()
