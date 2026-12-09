"""Router de dominio que no construye rutas: apunta las inclusiones y las hace UNA vez, al final (PENDIENTE 55).

Medido el 09-12-2026: la API tardaba ~22 s en importar y cada worker de uvicorn ocupaba ~1 GB nada más arrancar. Con
`APIRouter.include_router` anidado (endpoint → dominio → `api_router` → app), FastAPI vuelve a crear cada `APIRoute`
—con su análisis de dependencias y sus modelos de Pydantic— en cada nivel, y las copias intermedias se quedan vivas:
3.241 rutas, 26.676 análisis de dependencias. Este agregador conserva la organización por dominios (los ficheros de
`app/api/v1/routers/` no cambian de forma) pero la app incluye cada router de endpoint directamente, con el prefijo y
las etiquetas compuestos y en el mismo orden: mismas rutas, misma OpenAPI (lo comprueba
`tests/test_router_agregado.py`).
"""
from __future__ import annotations

from typing import Any, Iterator, Optional, Sequence, Union

from fastapi import APIRouter


class RouterAgregado:
    """Lo que un router de dominio hace con `include_router(router, prefix=..., tags=[...])`, sin construir nada."""

    def __init__(self) -> None:
        self._inclusiones: list[tuple[Union[APIRouter, "RouterAgregado"], str, list]] = []

    def include_router(self, router: Union[APIRouter, "RouterAgregado"], *, prefix: str = "",
                       tags: Optional[Sequence[Any]] = None) -> None:
        self._inclusiones.append((router, prefix, list(tags or [])))

    def hojas(self, prefijo: str = "", etiquetas: Optional[list] = None) -> Iterator[tuple[APIRouter, str, list]]:
        """(router de endpoint, prefijo compuesto, etiquetas compuestas), en el orden de inclusión."""
        for router, prefix, tags in self._inclusiones:
            compuesto, juntas = prefijo + prefix, [*(etiquetas or []), *tags]
            if isinstance(router, RouterAgregado):
                yield from router.hojas(compuesto, juntas)
            else:
                yield router, compuesto, juntas

    def incluir_en(self, destino, *, prefix: str = "", dependencies: Optional[Sequence[Any]] = None) -> None:
        """Incluye cada router de endpoint en `destino` (la app) una sola vez. Las dependencias de `destino` van
        delante de las de cada ruta, como con `include_router` anidado."""
        for router, compuesto, tags in self.hojas(prefix):
            destino.include_router(router, prefix=compuesto, tags=tags or None, dependencies=dependencies)
