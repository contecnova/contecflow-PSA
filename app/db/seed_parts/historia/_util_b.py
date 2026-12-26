"""Utilidades de los módulos p10-p50 de la historia (organización, personas, clientes y
proyectos, finanzas, aprobaciones/BPM). Complementan `_contexto.Contexto` sin tocarlo.

- `Recuento`: valida que cada fila use SOLO columnas reales del modelo (falla pronto y claro
  si un campo no existe) y lleva el recuento de filas por tabla que devuelve `sembrar`.
- Calendario: Pascua, festivos nacionales/autonómicos, días laborables sin festivos.
- `ipc(anio)`: factor acumulado de precios (salarios, tarifas y precios suben cada año).
- `plantilla(db, ctx)`: la plantilla con sus periodos de alta y baja, leída de la BASE (no del
  registro del contexto) para que un módulo funcione aunque el anterior se sembrara en otra
  ejecución (idempotencia por módulo de `sembrar_historia`).
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone
from typing import Any, Optional

from sqlalchemy import select
import app.models  # noqa: F401 (registra todos los modelos)
import uuid
from app.db.base import Base
from app.models.user import User
from app.models.user_cost import UserCostProfile
from sqlalchemy import func

#: Inflación anual aproximada usada para subir salarios, tarifas y precios (demo).
IPC_ANUAL = {2016: -0.002, 2017: 0.02, 2018: 0.017, 2019: 0.007, 2020: -0.003, 2021: 0.031,
             2022: 0.084, 2023: 0.035, 2024: 0.028, 2025: 0.027, 2026: 0.024, 2027: 0.02}


_MODELOS: dict[str, Any] = {}


def M(tabla: str):
    """El modelo ORM de la tabla `tabla` (los modelos están repartidos en muchos ficheros)."""
    if not _MODELOS:
        # Solo la clase base de cada tabla: las subclases de herencia de tabla única (p. ej. las alertas de
        # monitorización sobre `notifications`) filtran sus consultas por discriminador.
        for m in Base.registry.mappers:
            if m.inherits is None:
                _MODELOS.setdefault(m.class_.__table__.name, m.class_)
        for nombre, t in Base.metadata.tables.items():   # tablas de enlace sin clase
            _MODELOS.setdefault(nombre, t)
    return _MODELOS[tabla]


def js(valor: Any) -> str:
    return json.dumps(valor, ensure_ascii=False, default=str)


def utc(d: date, hora: int = 9, minuto: int = 0) -> datetime:
    return datetime.combine(d, time(hora % 24, minuto % 60), tzinfo=timezone.utc)


def ipc(anio: int, base: int) -> float:
    """Factor acumulado de precios de `base` a `anio` (1.0 en `base`)."""
    f = 1.0
    for a in range(base + 1, anio + 1):
        f *= 1 + IPC_ANUAL.get(a, 0.02)
    return f


def pascua(anio: int) -> date:
    """Domingo de Pascua (algoritmo anónimo gregoriano)."""
    a, b, c = anio % 19, anio // 100, anio % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    m = (32 + 2 * e + 2 * i - h - k) % 7
    n = (a + 11 * h + 22 * m) // 451
    mes = (h + m - 7 * n + 114) // 31
    dia = ((h + m - 7 * n + 114) % 31) + 1
    return date(anio, mes, dia)


def festivos_nacionales(anio: int) -> list[tuple[date, str]]:
    p = pascua(anio)
    return [(date(anio, 1, 1), "Año Nuevo"), (date(anio, 1, 6), "Epifanía del Señor"),
            (p - timedelta(days=3), "Jueves Santo"), (p - timedelta(days=2), "Viernes Santo"),
            (date(anio, 5, 1), "Fiesta del Trabajo"), (date(anio, 8, 15), "Asunción de la Virgen"),
            (date(anio, 10, 12), "Fiesta Nacional de España"), (date(anio, 11, 1), "Todos los Santos"),
            (date(anio, 12, 6), "Día de la Constitución"), (date(anio, 12, 8), "Inmaculada Concepción"),
            (date(anio, 12, 25), "Navidad")]


@dataclass
class Recuento:
    """Inserta validando columnas y cuenta filas por tabla."""
    db: Any
    ctx: Any
    filas: dict = field(default_factory=dict)

    def insertar(self, modelo, filas: list[dict]) -> list:
        if not filas:
            return []
        tabla = getattr(modelo, "__table__", modelo)
        columnas = set(tabla.c.keys())
        sobran = set().union(*(f.keys() for f in filas)) - columnas
        if sobran:
            raise KeyError(f"{tabla.name}: columnas inexistentes {sorted(sobran)}")
        ids = self.ctx.insertar_masivo(self.db, modelo, filas)
        self.filas[tabla.name] = self.filas.get(tabla.name, 0) + len(filas)
        return ids

    def sumar(self, tabla: str, n: int) -> None:
        self.filas[tabla] = self.filas.get(tabla, 0) + n


class Lote:
    """Filas en memoria por tabla, con el id puesto al crearlas (se enlazan antes de insertar).

    `volcar(r, orden)` las inserta tabla a tabla en el orden de las claves foráneas."""

    def __init__(self):
        self.tablas: dict[str, list[dict]] = {}

    def add(self, tabla: str, **campos) -> str:
        if "id" in getattr(M(tabla), "__table__", M(tabla)).c:
            campos.setdefault("id", str(uuid.uuid4()))
        self.tablas.setdefault(tabla, []).append(campos)
        return campos.get("id")

    def volcar(self, r: "Recuento", orden: list[str]) -> None:
        for tabla in orden + [t for t in self.tablas if t not in orden]:
            filas = self.tablas.pop(tabla, [])
            if filas:
                r.insertar(M(tabla), filas)


@dataclass
class Persona:
    id: str
    nombre: str
    rol: str
    departamento: Optional[str]
    manager_id: Optional[str]
    grado: Optional[str]
    alta: date
    baja: Optional[date]
    tarifa: float
    coste_hora: float
    capacidad: float

    def activa_en(self, d: date) -> bool:
        return self.alta <= d and (self.baja is None or d <= self.baja)


#: Unidades de cada moneda por euro con las que se siembran los salarios de cada país.
CAMBIO_DE_SALARIOS = {"EUR": 1.0, "MXN": 20.5, "GBP": 0.86}


def en_euros(coste, moneda: str) -> float:
    """El coste por hora de un perfil en la moneda de la empresa demo, como lo guarda una imputación (PENDIENTE 172)."""
    return round(float(coste or 0) / CAMBIO_DE_SALARIOS[moneda], 2)


def plantilla(db, ctx) -> list[Persona]:
    """Las personas de la empresa demo con su periodo de empleo (alta = `hire_date`; baja = fin del
    último perfil de coste si la persona está inactiva)."""
    fin = dict(db.execute(select(UserCostProfile.user_id, func.max(UserCostProfile.valid_to))
                          .where(UserCostProfile.organization_id == ctx.org_id)
                          .group_by(UserCostProfile.user_id)).all())
    coste = {f.user_id: en_euros(f.cost_per_hour, f.currency) for f in db.execute(
        select(UserCostProfile.user_id, UserCostProfile.cost_per_hour, UserCostProfile.currency)
        .where(UserCostProfile.organization_id == ctx.org_id, UserCostProfile.valid_to.is_(None)))}
    filas = db.execute(select(User.id, User.full_name, User.role, User.department, User.manager_id, User.grade,
                              User.hire_date, User.is_active, User.hourly_rate, User.weekly_capacity_hours,
                              User.is_superadmin, User.username)
                       .where(User.organization_id == ctx.org_id).order_by(User.username)).all()
    personas = []
    for f in filas:
        if f.is_superadmin and f.username == "admin":
            continue
        alta = f.hire_date or ctx.inicio
        baja = None if f.is_active else (fin.get(f.id) or ctx.hoy)
        tarifa = float(f.hourly_rate or 60)
        personas.append(Persona(f.id, f.full_name, str(f.role or "employee"), f.department, f.manager_id, f.grade,
                                alta, baja, tarifa, float(coste.get(f.id) or tarifa * 0.55),
                                float(f.weekly_capacity_hours or 40)))
    return personas


def activas(personas: list[Persona], d: date) -> list[Persona]:
    return [p for p in personas if p.activa_en(d)]


def usuario_admin(db, ctx):
    """Un usuario administrador de la empresa demo (para servicios que piden `usuario`)."""
    return db.query(User).filter(User.organization_id == ctx.org_id, User.role == "admin",
                                 User.is_active.is_(True)).order_by(User.created_at).first()


def meses(desde: date, hasta: date):
    """Primer día de cada mes entre `desde` y `hasta`."""
    d = desde.replace(day=1)
    while d <= hasta:
        yield d
        d = (d.replace(day=28) + timedelta(days=4)).replace(day=1)


def fin_de_mes(d: date) -> date:
    return (d.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
