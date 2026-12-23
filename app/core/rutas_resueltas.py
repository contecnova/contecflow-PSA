"""Resolución de rutas recordada para el límite de peticiones y las métricas (PENDIENTE 72).

Medido el 11-12-2026 en Docker (cProfile, 30 peticiones a `/settings/menu-default/mine`): antes de que el router de
la aplicación eligiera la ruta, `SlowAPIMiddleware` (`slowapi._find_route_handler`) y el middleware de
`prometheus_fastapi_instrumentator` (`routing.get_route_name`) recorrían, cada uno, TODAS las rutas de la API
(~1 170) en cada petición: ~12 ms de CPU por petición con el GIL tomado, y por eso las ~20 peticiones con que se abre
una pantalla se encolaban (p50 de 30-70 ms cada una sola; 300-500 ms juntas).

La ruta que casa depende solo del método, la ruta concreta y el `root_path`, y las rutas se registran al arrancar:
aquí se recuerda el resultado de LAS MISMAS funciones de cada biblioteca (misma semántica, sin reescribirla), en una
caché LRU acotada (`RUTAS_RESUELTAS_EN_CACHE`). Si cambia la lista de rutas (otra app, rutas añadidas), cambia la
clave y se vuelve a resolver.
"""
from __future__ import annotations

from collections import OrderedDict
from threading import Lock
from typing import Any, Callable, Hashable

from slowapi.middleware import SlowAPIMiddleware, _find_route_handler, _should_exempt, sync_check_limits
from starlette.requests import Request
from starlette.responses import Response

from prometheus_fastapi_instrumentator.middleware import PrometheusInstrumentatorMiddleware
from prometheus_fastapi_instrumentator.routing import _get_route_name

from app.core.indice_de_rutas import candidatas

_SIN_VALOR = object()


class _CacheAcotada:
    """LRU con tope, segura entre hilos (los endpoints síncronos corren en el pool de hilos)."""

    def __init__(self) -> None:
        self._datos: OrderedDict[Hashable, Any] = OrderedDict()
        self._cerrojo = Lock()

    def obtener(self, clave: Hashable, calcular: Callable[[], Any]) -> Any:
        with self._cerrojo:
            valor = self._datos.get(clave, _SIN_VALOR)
            if valor is not _SIN_VALOR:
                self._datos.move_to_end(clave)
                return valor
        valor = calcular()
        from app.core.config import settings
        with self._cerrojo:
            self._datos[clave] = valor
            self._datos.move_to_end(clave)
            while len(self._datos) > max(1, settings.RUTAS_RESUELTAS_EN_CACHE):
                self._datos.popitem(last=False)
        return valor

    def vaciar(self) -> None:
        with self._cerrojo:
            self._datos.clear()

    def __len__(self) -> int:
        return len(self._datos)


manejadores = _CacheAcotada()
plantillas = _CacheAcotada()


def clave_de(scope: dict, rutas) -> tuple:
    return (id(rutas), len(rutas), scope.get("method"), scope.get("root_path", ""), scope.get("path"))


class LimiteConRutasRecordadas(SlowAPIMiddleware):
    """`SlowAPIMiddleware.dispatch` (slowapi 0.1.9) con el manejador recordado; el resto, idéntico."""

    async def dispatch(self, request: Request, call_next) -> Response:
        app = request.app
        limiter = app.state.limiter
        if not limiter.enabled:
            return await call_next(request)
        rutas = app.routes
        # PENDIENTE 120: solo las rutas que pueden casar (índice por prefijo); misma «última que casa».
        handler = manejadores.obtener(clave_de(request.scope, rutas),
                                      lambda: _find_route_handler(candidatas(rutas, request.scope), request.scope))
        if _should_exempt(limiter, handler):
            return await call_next(request)
        error_response, should_inject_headers = sync_check_limits(limiter, request, handler, app)
        if error_response is not None:
            return error_response
        response = await call_next(request)
        if should_inject_headers:
            response = limiter._inject_headers(response, request.state.view_rate_limit)
        return response


class MetricasConRutasRecordadas(PrometheusInstrumentatorMiddleware):
    """El middleware del instrumentador con `_get_handler` recordado (mismo resultado, una vez por ruta)."""

    def _get_handler(self, request: Request):
        rutas = getattr(request.scope.get("app"), "routes", None) or ()
        return plantillas.obtener(clave_de(request.scope, rutas), lambda: self._resolver(request, rutas))

    def _resolver(self, request: Request, rutas):
        """PENDIENTE 120: `get_route_name` sobre las candidatas del índice; si ninguna casa (404, barra final), la
        función de la biblioteca entera, que además mira la redirección por barra."""
        nombre = _get_route_name(request.scope, candidatas(rutas, request.scope)) if rutas else None
        if nombre is None:
            return super()._get_handler(request)
        if self.should_include_root_path:
            raiz = getattr(request.scope.get("app"), "root_path", "") or ""
            if raiz:
                nombre = raiz.rstrip("/") + nombre
        return nombre, True


def usar_en_metricas(app) -> bool:
    """Cambia el middleware que `Instrumentator.instrument(app)` acaba de registrar por el que recuerda rutas.

    Se hace antes de que la app construya su pila de middlewares (primera petición). Devuelve si lo encontró."""
    for mw in app.user_middleware:
        if mw.cls is PrometheusInstrumentatorMiddleware:
            mw.cls = MetricasConRutasRecordadas
            return True
    return False
