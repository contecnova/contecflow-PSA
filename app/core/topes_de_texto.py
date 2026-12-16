"""Tope de longitud de todo texto de entrada (PENDIENTE 68, auditoría 55 [A3], 10-12-2026).

Antes, 1.717 de 2.702 campos `str` de los cuerpos de petición no tenían `max_length`: un texto más largo que su
columna `String(n)` llegaba a PostgreSQL y salía un 500 («value too long for type character varying») en vez de
un 422 con el campo señalado. El tope global del cuerpo (`MAX_REQUEST_BODY_MB`) evita el agotamiento, no eso.

Un solo criterio, en tres clases (vigilante: `tests/test_esquemas_con_max_length.py`):

a) **El campo va a una columna `String(n)`**: ``Field(..., max_length=largo_de_columna("tabla.columna"))``. El
   número sale de la propia columna (si la columna cambia, el tope cambia con ella); nunca se escribe a mano.
b) **Va a una columna sin longitud (`Text`, `JSON`)**: ``TextoLargo`` (prosa: descripciones, notas, comentarios),
   con el ajuste ``MAX_TEXT_FIELD_CHARS``; o ``TextoDocumento`` (contenidos enteros: XML de BPMN, HTML, CSV,
   transcripciones, imágenes en base64), acotado por el propio tope del cuerpo (`MAX_REQUEST_BODY_MB`).
c) **No va a ninguna columna** (identificadores, filtros, búsquedas, credenciales que se cifran, listas): el tipo
   anotado de su clase (``TextoId``, ``TextoCodigo``, ``TextoNombre``…), con su constante de aquí.

Los topes de la clase c) son reglas del producto (no ajustes de operador): valen lo mismo en todas partes y solo
se cambian aquí. Se leen al importar los esquemas: cambiar `MAX_TEXT_FIELD_CHARS` o `MAX_REQUEST_BODY_MB` exige
reiniciar (como el resto de `Settings`).
"""
from __future__ import annotations

import re
from functools import lru_cache
from typing import Annotated, Optional

from pydantic import StringConstraints

from app.core.config import settings

#: Identificadores (UUID de 36, o claves externas de otros sistemas) que no se guardan en una columna propia.
TOPE_ID = 64
#: Códigos, estados, tipos, claves, idiomas, monedas, fechas en texto y demás valores cortos de una lista cerrada.
TOPE_CODIGO = 100
#: Nombres, títulos, etiquetas, asuntos, rutas y elementos de listas de nombres.
TOPE_NOMBRE = 255
#: Direcciones de correo (RFC 5321: 64 + @ + 255).
TOPE_EMAIL = 320
#: URL (el límite práctico de los navegadores y proxies).
TOPE_URL = 2048
#: Texto de una búsqueda o de un filtro.
TOPE_BUSQUEDA = 1000
#: Contraseñas, secretos de cliente, claves de API (se cifran o se resumen antes de guardar).
TOPE_SECRETO = 4096
#: Tokens (JWT, OAuth, retos MFA/WebAuthn) y certificados PEM.
TOPE_TOKEN = 16384


def _tope_largo() -> int:
    return int(settings.MAX_TEXT_FIELD_CHARS)


def _tope_documento() -> Optional[int]:
    mb = int(getattr(settings, "MAX_REQUEST_BODY_MB", 0) or 0)
    # Un carácter ocupa al menos un byte: un texto más largo que el cuerpo entero no puede llegar.
    return mb * 1024 * 1024 if mb > 0 else None


#: Prosa sin columna con longitud (descripciones, notas, comentarios, mensajes).
TOPE_LARGO = _tope_largo()
#: Contenidos enteros (XML, HTML, CSV, transcripciones, base64): el tope del cuerpo; `None` si está desactivado.
TOPE_DOCUMENTO = _tope_documento()

TextoId = Annotated[str, StringConstraints(max_length=TOPE_ID)]
TextoCodigo = Annotated[str, StringConstraints(max_length=TOPE_CODIGO)]
TextoNombre = Annotated[str, StringConstraints(max_length=TOPE_NOMBRE)]
TextoEmail = Annotated[str, StringConstraints(max_length=TOPE_EMAIL)]
TextoUrl = Annotated[str, StringConstraints(max_length=TOPE_URL)]
TextoBusqueda = Annotated[str, StringConstraints(max_length=TOPE_BUSQUEDA)]
TextoSecreto = Annotated[str, StringConstraints(max_length=TOPE_SECRETO)]
TextoToken = Annotated[str, StringConstraints(max_length=TOPE_TOKEN)]
TextoLargo = Annotated[str, StringConstraints(max_length=TOPE_LARGO)]
TextoDocumento = Annotated[str, StringConstraints(max_length=TOPE_DOCUMENTO)]


@lru_cache(maxsize=None)
def largo_de_columna(ruta: str) -> int:
    """Longitud de la columna ``"tabla.columna"`` (``String(n)``). Falla al importar si no existe o no tiene longitud:
    así un esquema nunca promete un tope que la base no respeta."""
    import app.models  # noqa: F401  (registra todas las tablas en los metadatos)
    from app.db.base import Base

    tabla, _, nombre = ruta.partition(".")
    t = Base.metadata.tables.get(tabla)
    if t is None:
        raise LookupError(f"largo_de_columna: no existe la tabla {tabla!r}")
    col = t.c.get(nombre)
    if col is None:
        col = next((c for c in t.c if c.name == nombre), None)
    if col is None:
        raise LookupError(f"largo_de_columna: la tabla {tabla!r} no tiene la columna {nombre!r}")
    largo = getattr(col.type, "length", None)
    if not largo:
        raise LookupError(f"largo_de_columna: {ruta!r} no tiene longitud (¿Text/JSON? usa TextoLargo)")
    return int(largo)


_CORREO = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


def es_correo(texto: object) -> bool:
    """¿Tiene forma de dirección de correo? Un solo criterio (16-12-2026): admite dominios internos (`.local`)."""
    return isinstance(texto, str) and _CORREO.fullmatch(texto) is not None


__all__ = [
    "TOPE_ID", "TOPE_CODIGO", "TOPE_NOMBRE", "TOPE_EMAIL", "TOPE_URL", "TOPE_BUSQUEDA", "TOPE_SECRETO", "TOPE_TOKEN",
    "TOPE_LARGO", "TOPE_DOCUMENTO", "TextoId", "TextoCodigo", "TextoNombre", "TextoEmail", "TextoUrl",
    "TextoBusqueda", "TextoSecreto", "TextoToken", "TextoLargo", "TextoDocumento", "largo_de_columna", "es_correo",
]
