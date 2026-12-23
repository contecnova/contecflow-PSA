"""Idioma de la persona que hace la petición, para los textos que le devuelve el servidor (30-11-2026).

Regla (docs/GUIA_DE_DISENO.md, «Textos que devuelve el servidor»): todo texto que
el servidor devuelve a una persona sale de un catálogo (`app/services/textos_de_salida*.py`
o los códigos de error) en su idioma, nunca como frase fija en castellano.

Para las respuestas de una petición el idioma es el de la interfaz desde la que
se pide: la aplicación y el portal mandan `X-Idioma` en cada llamada
(`frontend/src/services/api/clienteBase.ts`); un cliente de la API sin esa
cabecera cae a `Accept-Language` (el primero admitido por preferencia), y sin ninguna, al de la
instalación (`DEFAULT_LANGUAGE`). Cadena completa: `formato_regional.resolver_idioma` (PENDIENTE 64).

Middleware ASGI puro (no `BaseHTTPMiddleware`): fija un `ContextVar` antes de
pasar la petición, así lo ven los endpoints `async`, los síncronos (el threadpool
copia el contexto) y los servicios a los que llaman. Fuera de una petición
(Celery, planificador) no hay idioma de petición: quien escribe para otra persona
usa `textos_de_salida.texto_para` con el idioma del destinatario.
"""
from __future__ import annotations
import logging

from contextlib import contextmanager
from contextvars import ContextVar
from typing import Optional

_IDIOMA: ContextVar[Optional[str]] = ContextVar("contecflow_idioma_de_la_peticion", default=None)


def actual() -> Optional[str]:
    """Código del idioma de la petición en curso (`None` fuera de una petición o si no lo dice)."""
    return _IDIOMA.get()


def fijar(idioma: Optional[str]):
    """Fija el idioma de la petición (devuelve el token para `restaurar`); para tareas y tests."""
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.traduccion.idiomas import normalizar
    return _IDIOMA.set(normalizar(idioma) if idioma else None)


def restaurar(token) -> None:
    _IDIOMA.reset(token)


@contextmanager
def en_idioma(idioma: Optional[str]):
    """Lo que se calcula dentro sale en `idioma` (PENDIENTE 35, 09-12-2026).

    Para quien genera textos fuera de una petición (informes programados, entregas, bots) o
    en un idioma distinto del de la petición (el PDF va en el de la empresa): los rótulos que
    pintan las métricas con `texto()` sin idioma salían en el de respaldo (castellano). Sin
    `idioma`, no cambia nada (se queda el de la petición).
    """
    if not idioma:
        yield
        return
    token = fijar(idioma)
    try:
        yield
    finally:
        restaurar(token)


def _de_las_cabeceras(headers) -> Optional[str]:
    """`X-Idioma` (idioma de la interfaz) → `Accept-Language` (primer idioma)."""
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.formato_regional import idiomas_del_navegador
    from app.services.traduccion.idiomas import normalizar  # import tardío: ídem
    valores = {}
    for nombre, valor in headers or []:
        if nombre in (b"x-idioma", b"accept-language") and nombre not in valores:
            try:
                valores[nombre] = valor.decode("latin-1")
            except Exception:  # pragma: no cover - cabecera ilegible: sin idioma
                logging.getLogger(__name__).debug("_de_las_cabeceras: excepcion ignorada", exc_info=True)
                continue
    propio = normalizar((valores.get(b"x-idioma") or "").strip())
    if propio:
        return propio
    # PENDIENTE 64: de `Accept-Language`, el primero admitido por orden de preferencia (`q`), no solo el primero.
    return next((c for c in map(normalizar, idiomas_del_navegador(valores.get(b"accept-language"))) if c), None)


class IdiomaDeLaPeticionMiddleware:
    """Publica el idioma de la petición (HTTP y WebSocket) en `actual()`."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope.get("type") not in ("http", "websocket"):
            return await self.app(scope, receive, send)
        token = _IDIOMA.set(_de_las_cabeceras(scope.get("headers")))
        try:
            return await self.app(scope, receive, send)
        finally:
            _IDIOMA.reset(token)
