"""Compresión gzip de las respuestas de texto de la API y su `Cache-Control` por defecto (PENDIENTE 78, 13-12-2026).

Medido con la demo de 10 años: `GET /projects?page_size=200` son 91 kB de JSON sin comprimir; con gzip nivel 5 quedan
15,7 kB (-83 %) en 1,5 ms. En el stack Docker comprime nginx (una vez, en el borde, en C y fuera del bucle de eventos):
allí `docker-compose.yml` pone `RESPUESTA_GZIP_MIN_BYTES=0` y este middleware no hace nada. Sirve cuando la API se
sirve sin nginx delante (modo programador con Vite, o un proxy que no comprime).

Diferencias con `starlette.middleware.gzip.GZipMiddleware` (que comprimía cualquier tipo):

- Solo tipos de texto (`RESPUESTA_GZIP_TIPOS`): ni PDF, ni imágenes, ni ZIP (ya comprimidos: CPU para nada).
- Nunca respuestas parciales (206 / `Content-Range`) ni las que piden no almacenarse en el proxy
  (`X-Accel-Buffering: no`, los flujos de IA y analítica): gzip las retendría hasta llenar su búfer.

`Cache-Control`: los datos de la API son privados y cambian con cada escritura. Sin cabecera, un proxy de delante o la
caché del navegador podían guardar una respuesta con datos de una persona. Se pone `no-store` a las respuestas de
`/api/` que no traen la suya (las que sí, como el cuaderno con `private, max-age=300`, se respetan).
"""
from __future__ import annotations

from starlette.datastructures import Headers, MutableHeaders
from starlette.middleware.gzip import GZipResponder, IdentityResponder
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.config import settings


def _tipos_comprimibles() -> tuple[str, ...]:
    return tuple(t.strip().lower() for t in (settings.RESPUESTA_GZIP_TIPOS or "").split(",") if t.strip())


def _no_comprimir(cabeceras: Headers, estado: int, tipos: tuple[str, ...]) -> bool:
    tipo = cabeceras.get("content-type", "").lower()
    return (estado == 206 or "content-range" in cabeceras
            or cabeceras.get("x-accel-buffering", "").lower() == "no"
            or not tipo.startswith(tipos))


class _GzipSoloTexto(GZipResponder):
    def __init__(self, app: ASGIApp, minimo: int, nivel: int, tipos: tuple[str, ...]) -> None:
        super().__init__(app, minimo, compresslevel=nivel)
        self._tipos = tipos

    async def send_with_compression(self, message: Message) -> None:
        await super().send_with_compression(message)
        if message["type"] == "http.response.start":
            # Tras la decisión de Starlette (solo excluye text/event-stream), la nuestra: lo no comprimible pasa tal cual.
            if _no_comprimir(Headers(raw=message["headers"]), message.get("status", 200), self._tipos):
                self.content_type_is_excluded = True


class CompresionYCacheMiddleware:
    """Gzip de respuestas de texto grandes y `Cache-Control: no-store` por defecto en `/api/`."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        es_api = scope.get("path", "").startswith("/api/")
        cache_por_defecto = settings.RESPUESTA_API_CACHE_CONTROL

        async def con_cache(message: Message) -> None:
            if message["type"] == "http.response.start" and es_api and cache_por_defecto:
                cabeceras = MutableHeaders(scope=message)
                if "cache-control" not in cabeceras:
                    cabeceras["Cache-Control"] = cache_por_defecto
            await send(message)

        minimo = settings.RESPUESTA_GZIP_MIN_BYTES
        if minimo > 0 and "gzip" in Headers(scope=scope).get("accept-encoding", "").lower():
            respondedor: IdentityResponder = _GzipSoloTexto(self.app, minimo, settings.RESPUESTA_GZIP_NIVEL,
                                                            _tipos_comprimibles())
            await respondedor(scope, receive, con_cache)
            return
        await self.app(scope, receive, con_cache)
