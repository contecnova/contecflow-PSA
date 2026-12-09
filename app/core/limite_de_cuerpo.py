"""Límite global del tamaño del cuerpo de las peticiones (auditoría 22-11-2026, 01 M4).

En la aplicación no había ningún tope: solo nginx en Docker
(`client_max_body_size`). En local, uvicorn escucha sin límite y un cliente
podía mandar gigas que Starlette volcaba a disco/memoria al parsear el
formulario, antes de que ningún endpoint validara nada (también en los portales
de usuarios externos: demanda y proveedores).

Middleware ASGI puro (no `BaseHTTPMiddleware`, que leería el cuerpo):

- si `Content-Length` declara más que el tope → 413 sin leer nada;
- si no lo declara (chunked) o miente → cuenta los bytes según llegan y corta
  con 413 en cuanto se pasa (el endpoint recibe `http.disconnect`).

El tope es `settings.MAX_REQUEST_BODY_MB` (0 = sin comprobar). Los perfiles de
`app/core/uploads.py` acotan además por tipo de subida.
"""
from __future__ import annotations

import json
import logging

logger = logging.getLogger(__name__)


def _tope_en_bytes() -> int:
    from app.core.config import settings

    mb = int(getattr(settings, "MAX_REQUEST_BODY_MB", 0) or 0)
    return mb * 1024 * 1024 if mb > 0 else 0


def _respuesta_413(tope: int) -> tuple[dict, dict]:
    from app.core.codigos_de_error import texto

    mb = tope // (1024 * 1024)
    cuerpo = json.dumps({
        "detail": texto("cuerpo_demasiado_grande", {"max": mb}),
        "code": "cuerpo_demasiado_grande",
        "params": {"max": mb},
    }).encode()
    inicio = {"type": "http.response.start", "status": 413,
              "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(cuerpo)).encode()),
                          (b"connection", b"close")]}
    return inicio, {"type": "http.response.body", "body": cuerpo}


def _tamano_declarado(scope) -> int:
    """El primer `Content-Length` de la petición (0 si no lo hay o no es un número)."""
    for nombre, valor in scope.get("headers") or []:
        if nombre == b"content-length":
            try:
                return int(valor)
            except ValueError:
                return 0
    return 0


async def _responder_413(send, tope: int) -> None:
    inicio, cuerpo = _respuesta_413(tope)
    await send(inicio)
    await send(cuerpo)


class _CuerpoContado:
    """`receive` y `send` de la app con el cuerpo contado según llega.

    Al pasarse del tope se le dice a la app que el cliente se ha ido (Starlette aborta el parseo con
    ClientDisconnect sin bufferizar más) y lo que conteste ya no se envía: va el 413."""

    def __init__(self, receive, send, tope: int):
        self._receive = receive
        self._send = send
        self._tope = tope
        self.recibido = 0
        self.excedido = False
        self.respondido = False

    async def receive(self):
        if self.excedido:
            return {"type": "http.disconnect"}
        mensaje = await self._receive()
        if mensaje.get("type") == "http.request":
            self.recibido += len(mensaje.get("body") or b"")
            if self.recibido > self._tope:
                self.excedido = True
                return {"type": "http.disconnect"}
        return mensaje

    async def send(self, mensaje):
        if self.excedido:
            return  # lo que la app conteste ya no vale: va el 413
        if mensaje.get("type") == "http.response.start":
            self.respondido = True
        await self._send(mensaje)


class LimiteDeCuerpoMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope.get("type") != "http":
            return await self.app(scope, receive, send)
        tope = _tope_en_bytes()
        if not tope:
            return await self.app(scope, receive, send)

        declarado = _tamano_declarado(scope)
        if declarado > tope:
            logger.warning("Cuerpo rechazado por tamaño declarado (%s bytes > %s) en %s",
                           declarado, tope, scope.get("path"))
            await _responder_413(send, tope)
            return

        cuerpo = _CuerpoContado(receive, send, tope)
        try:
            await self.app(scope, cuerpo.receive, cuerpo.send)
        except Exception:
            if not cuerpo.excedido:
                raise
        if cuerpo.excedido and not cuerpo.respondido:
            logger.warning("Cuerpo rechazado al superar %s bytes en %s", tope, scope.get("path"))
            await _responder_413(send, tope)
