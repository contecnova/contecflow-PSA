"""Índice de rutas por prefijo (PENDIENTE 120, 22-12-2026).

Medido el 22-12-2026 (`app.router.routes`, Windows, una petición): la API tiene 3 499 rutas y Starlette las prueba
una a una hasta que una casa. Una ruta del final de la lista (`/health`) o una que no existe cuesta ~10 ms de CPU
con el GIL tomado; `/api/v1/tasks/{id}` (posición 91) 0,19 ms. Además, ANTES del router, el límite de peticiones
(slowapi `_find_route_handler`) recorre SIEMPRE la lista entera (se queda con la última que casa) y las métricas
(`get_route_name`) otra vez. Las cachés de PENDIENTE 72 (`rutas_resueltas.py`) usan la URL concreta como clave:
con ids en la URL casi nunca aciertan.

Aquí cada ruta se clasifica por los primeros `SEGMENTOS` tramos LITERALES de su plantilla (`/api/v1/tasks/{id}` →
`api/v1/tasks`). Una petición solo puede casar con las rutas de su clave y con las que no tienen tantos tramos
literales (pocas, «siempre»). Las candidatas conservan el ORDEN original: primera que casa, parcial (405) y «la
última que casa» de slowapi dan exactamente lo mismo que recorriendo la lista entera, porque una ruta descartada no
puede casar (su expresión empieza por ese literal). El índice se rehace solo si cambia la lista (otra lista o
rutas añadidas).
"""
from __future__ import annotations

from threading import Lock
from typing import Sequence

from starlette.routing import get_route_path
import types
from starlette.datastructures import URL
from starlette.responses import RedirectResponse
from starlette.routing import Match

#: Tramos literales que forman la clave: `/api/v1/<recurso>`.
SEGMENTOS = 3


def _clave_de_plantilla(plantilla: str) -> tuple[str, ...] | None:
    """Los primeros tramos literales completos de la plantilla, o None si no tiene `SEGMENTOS`."""
    literal, con_parametro, _ = plantilla.partition("{")
    tramos = literal.split("/")[1:]
    if con_parametro:
        tramos = tramos[:-1]          # el último está a medias (o vacío) antes del parámetro
    if len(tramos) < SEGMENTOS:
        return None
    return tuple(tramos[:SEGMENTOS])


def _clave_de_ruta(path: str) -> tuple[str, ...] | None:
    tramos = path.split("/")[1:SEGMENTOS + 1]
    return tuple(tramos) if len(tramos) == SEGMENTOS else None


class IndiceDeRutas:
    def __init__(self, rutas: Sequence) -> None:
        siempre: list[tuple[int, object]] = []
        por_clave: dict[tuple[str, ...], list[tuple[int, object]]] = {}
        for i, ruta in enumerate(rutas):
            plantilla = getattr(ruta, "path", None)
            clave = _clave_de_plantilla(plantilla) if isinstance(plantilla, str) and plantilla.startswith("/") else None
            (siempre if clave is None else por_clave.setdefault(clave, [])).append((i, ruta))
        self.siempre: list = [r for _, r in siempre]
        self.por_clave: dict[tuple[str, ...], list] = {
            clave: [r for _, r in sorted(siempre + propias, key=lambda par: par[0])]
            for clave, propias in por_clave.items()
        }

    def candidatas(self, path: str) -> list:
        clave = _clave_de_ruta(path)
        return self.por_clave.get(clave, self.siempre) if clave is not None else self.siempre


_indices: dict[tuple[int, int], IndiceDeRutas] = {}
_cerrojo = Lock()


def indice(rutas: Sequence) -> IndiceDeRutas:
    clave = (id(rutas), len(rutas))
    encontrado = _indices.get(clave)
    if encontrado is None:
        with _cerrojo:
            encontrado = _indices.get(clave)
            if encontrado is None:
                encontrado = IndiceDeRutas(rutas)
                if len(_indices) > 16:        # listas de pruebas o apps montadas: no crece sin fin
                    _indices.clear()
                _indices[clave] = encontrado
    return encontrado


def candidatas(rutas: Sequence, scope: dict) -> list:
    """Las rutas de `rutas` que pueden casar con `scope`, en su orden original."""
    if scope.get("type") not in ("http", "websocket"):
        return list(rutas)
    return indice(rutas).candidatas(get_route_path(scope))


def _ruta_que_casa(rutas: Sequence, scope: dict):
    """(ruta, scope hijo) de la primera candidata que casa entera o, si no, de la primera parcial; (None, None)."""
    partial = partial_scope = None
    for route in candidatas(rutas, scope):
        match, child_scope = route.matches(scope)
        if match == Match.FULL:
            return route, child_scope
        if match == Match.PARTIAL and partial is None:
            partial, partial_scope = route, child_scope
    return partial, partial_scope


async def _redirigir_con_barra(router, scope, receive, send) -> bool:
    """`redirect_slashes` de Starlette: si la ruta casa con (o sin) la barra final, redirige y devuelve True."""
    route_path = get_route_path(scope)
    if scope["type"] != "http" or not router.redirect_slashes or route_path == "/":
        return False
    redirect_scope = dict(scope)
    if route_path.endswith("/"):
        redirect_scope["path"] = redirect_scope["path"].rstrip("/")
    else:
        redirect_scope["path"] = redirect_scope["path"] + "/"
    for route in candidatas(router.routes, redirect_scope):
        match, _ = route.matches(redirect_scope)
        if match != Match.NONE:
            response = RedirectResponse(url=str(URL(scope=redirect_scope)))
            await response(scope, receive, send)
            return True
    return False


async def _app_con_indice(self, scope, receive, send) -> None:
    """`Router.app` de Starlette 1.3.1 recorriendo solo las candidatas (mismo orden y mismo resultado)."""
    assert scope["type"] in ("http", "websocket", "lifespan")  # noqa: S101  igual que Starlette
    if "router" not in scope:
        scope["router"] = self
    if scope["type"] == "lifespan":
        await self.lifespan(scope, receive, send)
        return
    route, child_scope = _ruta_que_casa(self.routes, scope)
    if route is not None:
        scope.update(child_scope)
        await route.handle(scope, receive, send)
        return
    if await _redirigir_con_barra(self, scope, receive, send):
        return
    await self.default(scope, receive, send)


def instalar_en_router(router) -> None:
    """El router recorre solo las candidatas. Es `Router.app` de Starlette 1.3.1 con `candidatas(...)` en los dos
    recorridos (rehecho en tres piezas: no tiene punto de extensión). `test_indice_de_rutas_120.py` vigila la huella
    de la versión instalada: si Starlette cambia, el test lo dice antes de que el comportamiento diverja."""
    metodo = types.MethodType(_app_con_indice, router)
    router.app = metodo
    router.middleware_stack = metodo
