"""Esquema semántico de una empresa, en memoria y sin base de datos (docs/MOTOR_ANALITICO.md §3).

Es lo que consumen el compilador, las uniones y la política del SQL: entidades (con su
vista `ana_v_*`), columnas (con sensibilidad y visibilidad) y relaciones n:1. Puro: los
tests lo construyen a mano y `repositorio.esquema_de` lo construye desde las tablas
`analitica_*` de la empresa.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass(frozen=True)
class Columna:
    nombre: str
    tipo: str = "texto"
    sensibilidad: str = "interna"
    capacidad_requerida: Optional[str] = None
    visible: bool = True


@dataclass(frozen=True)
class Relacion:
    """De `origen.columna_origen` a `destino.columna_destino`: cada fila de origen tiene UNA de destino."""
    origen: str
    columna_origen: str
    destino: str
    columna_destino: str
    admite_nulos: bool = True


@dataclass(frozen=True)
class Entidad:
    clave: str
    vista: str
    columnas: tuple[Columna, ...]
    columna_fecha: Optional[str] = None
    columna_proyecto: Optional[str] = None
    columna_usuario: Optional[str] = None
    activa: bool = True
    #: Columnas con las que una fila se ENSEÑA (código y nombre; semilla `legibles`). Un id nunca sale al usuario.
    legibles: tuple[str, ...] = ()

    def columna(self, nombre: str) -> Optional[Columna]:
        nombre = (nombre or "").lower()
        return next((c for c in self.columnas if c.nombre.lower() == nombre), None)

    @property
    def nombres(self) -> list[str]:
        return [c.nombre for c in self.columnas]


@dataclass(frozen=True)
class Esquema:
    entidades: dict[str, Entidad] = field(default_factory=dict)
    relaciones: tuple[Relacion, ...] = ()
    #: Punto 41 (09-12-2026): las filas de catálogo de la empresa con que se construyó (`esquema_de`), para que el
    #: catálogo de etiquetas y el enrutador no las vuelvan a leer en la misma petición. Vacías desde la semilla.
    filas_entidades: tuple = field(default=(), compare=False, repr=False)
    filas_columnas: tuple = field(default=(), compare=False, repr=False)

    def entidad(self, clave: str) -> Optional[Entidad]:
        return self.entidades.get((clave or "").lower())

    def por_vista(self, vista: str) -> Optional[Entidad]:
        vista = (vista or "").lower()
        return next((e for e in self.entidades.values() if e.vista.lower() == vista), None)

    def activas(self) -> list[Entidad]:
        return [e for e in self.entidades.values() if e.activa]

    def destino_de_id(self, entidad: str, columna: str) -> Optional[Entidad]:
        """Si `entidad.columna` es un id técnico, la entidad a la que identifica; si no, None.

        Técnica = el `id` de su entidad o el origen de una relación n:1 (sale del catálogo, no del nombre).
        """
        e = self.entidad(entidad)
        col = (columna or "").lower()
        if e is None or not col:
            return None
        if col == "id":
            return e
        for r in self.relaciones:
            if r.origen.lower() == e.clave.lower() and r.columna_origen.lower() == col:
                return self.entidad(r.destino)
        return None


def desde_semilla(datos: dict) -> Esquema:
    """Esquema de la semilla de producto tal cual (tests y ensayo sin base)."""
    from app.services.analitica.catalogo.vistas import nombre_de_vista
    entidades = {}
    for e in datos.get("entidades") or []:
        cols = tuple(Columna(c["columna"], c.get("tipo", "texto"), c.get("sensibilidad", "interna"),
                             c.get("capacidad_requerida") or e.get("capacidad_requerida"), True)
                     for c in e.get("columnas") or [])
        entidades[e["clave"]] = Entidad(e["clave"], nombre_de_vista(e["clave"]), cols, e.get("columna_fecha"),
                                        e.get("columna_proyecto"), e.get("columna_usuario"), True,
                                        tuple(e.get("legibles") or ()))
    relaciones = tuple(Relacion(r["origen"], r["columna_origen"], r["destino"], r["columna_destino"],
                                bool(r.get("admite_nulos", True))) for r in datos.get("relaciones") or [])
    return Esquema(entidades, relaciones)
