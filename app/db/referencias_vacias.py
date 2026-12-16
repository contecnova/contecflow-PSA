"""Una referencia en blanco es «sin referencia», nunca la fila de identificador vacío.

Docs: docs/auditoria/PENDIENTE.md (punto 82). Los formularios mandan `''` cuando la persona no elige nada en un desplegable opcional
(la tarea de unas horas, el cliente de un proyecto). PostgreSQL lo rechaza por la clave ajena; SQLite lo deja pasar,
y por eso las pruebas no lo veían. Se normaliza aquí, al guardar, para todos los modelos y todas las vías de entrada.
"""
from __future__ import annotations

from functools import lru_cache

from sqlalchemy import event


@lru_cache(maxsize=None)
def _referencias(mapper) -> tuple[str, ...]:
    """Los atributos del modelo que son clave ajena y admiten no tener valor."""
    return tuple(mapper.get_property_by_column(c).key for c in mapper.columns if c.foreign_keys and c.nullable)


def _vaciar(mapper, _conexion, fila) -> None:
    for atributo in _referencias(mapper):
        if fila.__dict__.get(atributo) == "":
            setattr(fila, atributo, None)


def registrar(base) -> None:
    for momento in ("before_insert", "before_update"):
        event.listen(base, momento, _vaciar, propagate=True)
