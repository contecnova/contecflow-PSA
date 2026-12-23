"""Fichas enlazables con documentos, descubiertas de los modelos (PENDIENTE 40, 09-12-2026).

Cada modelo que puede recibir documentos lo declara con `__ficha__ = Ficha(...)` (`app/models/fichas.py`); aquí se
recorren los modelos mapeados y se arma el registro, sin ninguna lista fija. Lo usan los enlaces documento ↔ ficha
(`enlaces.py`) y el selector de la pantalla:

- `registro()`: {clave: Entrada(modelo, ficha, columna de código, columna de nombre)}.
- `disponibles(db, usuario)`: las clases que el usuario puede buscar (tiene su capacidad), con su ruta de pantalla.
- `buscar(db, usuario, clave, q, limite)`: fichas de la empresa por código o nombre, con su etiqueta «código ·
  nombre» (nunca el id a la vista). 403 sin la capacidad de esa ficha.
- `etiquetas(db, org, clave, ids)`: etiqueta de las fichas enlazadas (para la lista de enlaces).

Multitenant: toda consulta filtra por `organization_id` además de la sesión con RLS.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from typing import Any, Optional

from app.core.codigos_de_error import error
from app.db.base import Base

_CODIGO = ("code", "codigo", "number", "numero")
_NOMBRE = ("name", "nombre", "title", "titulo", "description")


@dataclass(frozen=True)
class Entrada:
    modelo: Any
    ficha: Any
    codigo: Optional[str]
    nombre: str


def _columna(columnas: set, preferida: Optional[str], candidatas: tuple) -> Optional[str]:
    if preferida:
        return preferida
    return next((c for c in candidatas if c in columnas), None)


@lru_cache(maxsize=1)
def registro() -> dict[str, Entrada]:
    """Los modelos con `__ficha__` propio (no heredado) y columna `organization_id`."""
    # import tardío: ciclo con app.models
    import app.models  # noqa: F401  carga todos los modelos
    salida: dict[str, Entrada] = {}
    for mapper in Base.registry.mappers:
        cls = mapper.class_
        ficha = cls.__dict__.get("__ficha__")
        tabla = getattr(cls, "__table__", None)
        if ficha is None or tabla is None:
            continue
        columnas = {c.name for c in tabla.columns}
        nombre = _columna(columnas, ficha.nombre, _NOMBRE)
        if "organization_id" not in columnas or nombre is None:
            raise RuntimeError(f"ficha {ficha.clave}: {cls.__name__} sin organization_id o sin columna de nombre")
        if ficha.clave in salida:
            raise RuntimeError(f"ficha {ficha.clave} declarada dos veces")
        salida[ficha.clave] = Entrada(cls, ficha, _columna(columnas, ficha.codigo, _CODIGO), nombre)
    return salida


def entrada(clave: str) -> Entrada:
    e = registro().get(clave)
    if e is None:
        raise error(422, "documentos_entidad_no_valida", entidad=clave, validas=sorted(registro()))
    return e


def _puede(db, usuario, capacidad: str) -> bool:
    if getattr(usuario, "is_superadmin", False):
        return True
    from app.core import capacidades
    return capacidades.tiene(db, usuario, capacidad)


def disponibles(db, usuario) -> list[dict]:
    """Las clases de ficha que el usuario puede buscar en el selector, con su ruta de pantalla."""
    return [{"entidad": clave, "ruta": e.ficha.ruta} for clave, e in sorted(registro().items())
            if _puede(db, usuario, e.ficha.capacidad)]


def _etiqueta(codigo, nombre) -> Optional[str]:
    partes = [str(p) for p in (codigo, nombre) if p not in (None, "")]
    return " · ".join(partes) or None


def _columnas(e: Entrada):
    m = e.modelo
    return [m.id, getattr(m, e.nombre)] + ([getattr(m, e.codigo)] if e.codigo else [])


def buscar(db, usuario, clave: str, q: str = "", limite: int = 20) -> list[dict]:
    """Fichas de esa clase de la empresa del usuario cuyo código o nombre contiene `q`."""
    e = entrada(clave)
    if not _puede(db, usuario, e.ficha.capacidad):
        raise error(403, "capacidad_requerida", capacidad=e.ficha.capacidad)
    m = e.modelo
    consulta = db.query(*_columnas(e)).filter(m.organization_id == usuario.organization_id)
    texto = (q or "").strip()
    if texto:
        patron = f"%{texto}%"
        condicion = getattr(m, e.nombre).ilike(patron)
        if e.codigo:
            condicion = condicion | getattr(m, e.codigo).ilike(patron)
        consulta = consulta.filter(condicion)
    orden = getattr(m, e.codigo) if e.codigo else getattr(m, e.nombre)
    filas = consulta.order_by(orden).limit(max(1, limite)).all()
    return [{"id": str(f[0]), "etiqueta": _etiqueta(f[2] if e.codigo else None, f[1])} for f in filas]


def etiquetas(db, org, clave: str, ids) -> dict[str, str]:
    """{id: «código · nombre»} de las fichas de la empresa; las que no existen no salen. Nunca lanza."""
    e = registro().get(clave)
    limpios = sorted({str(i) for i in ids if i})
    if e is None or not limpios:
        return {}
    m = e.modelo
    filas = db.query(*_columnas(e)).filter(m.id.in_(limpios), m.organization_id == org).all()
    return {str(f[0]): _etiqueta(f[2] if e.codigo else None, f[1]) for f in filas}


def ruta(clave: str, ident: str) -> Optional[str]:
    """La ruta de pantalla de esa ficha, si la declara."""
    e = registro().get(clave)
    return e.ficha.ruta.replace("{id}", str(ident)) if e is not None and e.ficha.ruta else None
