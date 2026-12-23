"""Esquemas de salida que documentan una respuesta sin cambiar su JSON (PENDIENTE 149, 22-12-2026).

Medido el 22-12-2026 (recorriendo `app.routes`): 273 de 3.490 rutas (por método) declaraban `response_model`. El resto
salía en OpenAPI como «cualquier cosa» y nada comprobaba su forma. Poner un `response_model` a una ruta que ya existe
tiene dos riesgos que estos esquemas cierran:

1. **Perder campos**: un esquema cerrado tira lo que no declara. Aquí `extra="allow"`: lo no declarado sale igual.
2. **Cambiar cómo se codifica un valor**: sin `response_model`, FastAPI pasa el retorno por `jsonable_encoder`
   (`Decimal` → número, `datetime` con `+00:00`); con él, por el serializador de Pydantic (`Decimal` → texto,
   `datetime` con `Z`). Y si la ruta devolvía el sobre `APIResponse`/`APIListResponse`, lo que había dentro ya salía
   por Pydantic. Para no mover ni un carácter, cada esquema guarda el valor que recibió y, al pasar a JSON, lo codifica
   exactamente como se codificaba antes:

   * **`Salida`** — para lo que va dentro del sobre (`APIResponse[X]`, `APIListResponse[X]`), la norma de la API:
     codificación de Pydantic sobre el valor original, la misma que daba el sobre sin tipar.
   * **`SalidaSuelta`** — para rutas que devuelven un `dict`/lista sin sobre: `jsonable_encoder` sobre el valor original.

Los campos declarados se validan (si el servicio deja de dar `id`, la respuesta falla en vez de mentir al frontend) y
documentan la forma en OpenAPI; declarar solo lo que siempre viene y con su tipo real. Sin `from_attributes`: el
esquema nunca lee atributos de un objeto ORM, así que no dispara cargas perezosas (ninguna consulta extra).
"""
from __future__ import annotations

from typing import Any, ClassVar

from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel, ConfigDict, PrivateAttr, TypeAdapter, model_serializer, model_validator

_CUALQUIERA = TypeAdapter(Any)


class Salida(BaseModel):
    """Salida documentada dentro del sobre `APIResponse`/`APIListResponse`; su JSON es el de siempre."""

    model_config = ConfigDict(extra="allow")

    #: Cómo se codificaba el valor antes de tener esquema: "pydantic" (dentro del sobre) o "fastapi" (suelto).
    CODIFICACION: ClassVar[str] = "pydantic"

    _original: Any = PrivateAttr(default=None)

    @model_validator(mode="wrap")
    @classmethod
    def _guardar_original(cls, datos: Any, handler):
        objeto = handler(datos)
        if not isinstance(datos, Salida):
            objeto._original = datos
        return objeto

    @model_serializer(mode="wrap")
    def _codificar_como_antes(self, handler, info):
        if self._original is None or not info.mode_is_json():
            return handler(self)
        if self.CODIFICACION == "fastapi":
            return jsonable_encoder(self._original)
        return _CUALQUIERA.dump_python(self._original, mode="json")


class SalidaSuelta(Salida):
    """Salida documentada de una ruta que devuelve el `dict` sin sobre (codificación de `jsonable_encoder`)."""

    CODIFICACION: ClassVar[str] = "fastapi"
