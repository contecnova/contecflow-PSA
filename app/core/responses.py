"""Canonical API response wrapper — audit #67.

Para nuevos endpoints (y migración incremental de los viejos), envolver
las respuestas en APIResponse o APIListResponse:

    @router.get("/items")
    def list_items() -> APIListResponse[Item]:
        items = svc.list_items(...)
        return APIListResponse.ok(items=items, total=len(items))
"""
from typing import Generic, List, Optional, TypeVar
from pydantic import BaseModel, Field

T = TypeVar("T")


class ResponseMeta(BaseModel):
    total: Optional[int] = Field(None, description="Total de items (si está paginado)")
    page: Optional[int] = Field(None, description="Página actual")
    page_size: Optional[int] = Field(None, description="Tamaño de página")
    has_more: Optional[bool] = Field(None, description="Hay más páginas")


class APIResponse(BaseModel, Generic[T]):
    """Wrapper para respuestas single-object."""
    data: T
    meta: Optional[ResponseMeta] = None

    @classmethod
    def ok(cls, data: T, meta: Optional[ResponseMeta] = None) -> "APIResponse[T]":
        return cls(data=data, meta=meta)


class APIListResponse(BaseModel, Generic[T]):
    """Wrapper para respuestas de lista (paginada o no)."""
    items: List[T]
    meta: ResponseMeta

    @classmethod
    def ok(
        cls,
        items: List[T],
        total: Optional[int] = None,
        page: Optional[int] = None,
        page_size: Optional[int] = None,
        has_more: Optional[bool] = None,
    ) -> "APIListResponse[T]":
        return cls(
            items=items,
            meta=ResponseMeta(
                total=total if total is not None else len(items),
                page=page,
                page_size=page_size,
                has_more=has_more,
            ),
        )

    @classmethod
    def pagina(cls, items: List[T], page: Optional[int] = None,
               page_size: Optional[int] = None) -> "APIListResponse[T]":
        """La página pedida de una lista ya calculada, con el total real (PENDIENTE 116, 22-12-2026).

        Sin `page_size`, la lista entera hasta el tope del servidor (`LIST_MAX_ROWS`), como `paginacion`. Antes 24
        listados recibían `page`/`page_size`, devolvían todas las filas y `meta.total` era `len(items)`.
        """
        # import tardío: ciclo con app.core.paginacion
        from app.core.paginacion import Paginacion, paginar_lista
        corte = paginar_lista(items, Paginacion(page=page or 1, page_size=page_size), origen="listado")
        fin = corte.pagina.offset + len(corte.items)
        return cls.ok(items=corte.items, total=corte.total, page=page if page_size else None,
                      page_size=page_size, has_more=fin < corte.total)
