"""Caliente y frío: lo archivado sale de las listas por defecto (PENDIENTE 79, pieza 4 de
`docs/propuestas/ESCALA_20_ANIOS.md`; medidas en `docs/RENDIMIENTO.md`, «Caliente y frío»).

**Archivado** = terminado hace más de `ARCHIVADO_TRAS_ANIOS` años (ajuste; `0` = nada se archiva, como antes):

| Qué | Terminado | Desde |
|---|---|---|
| Proyecto | `completed`, `closed`, `cancelled`, `archived` | `end_date_real` (sin ella, `updated_at`) |
| Tarea | `done`, `cancelled` | `completed_at` (sin ella, `updated_at`, `created_at`) |
| Ticket | `resolved`, `closed`, `cancelled` | `closed_at` (sin ella, `resolved_at`, `updated_at`, `created_at`) |
| Aviso | leído | `read_at` (sin ella, `created_at`) |

Nada se borra ni se mueve: es un filtro. Cada lista acepta `archivo=activos|archivados|todos` (el filtro
«Archivado» del kit, `FiltroArchivado`, que manda siempre el valor). **Sin `archivo`** la lista general enseña
solo lo activo; si la petición ya acota a un elemento padre (proyecto, sprint, fase), a una búsqueda o a una
ventana de fechas, lo incluye todo (`acotada=True`): la ficha de un proyecto cerrado hace años sigue enseñando sus
tareas y sus tickets, y el buscador global encuentra lo antiguo.
"""
from __future__ import annotations

import enum
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import and_, func, or_

from app.core.config import settings


class Archivo(str, enum.Enum):
    activos = "activos"
    archivados = "archivados"
    todos = "todos"


def corte(ahora: Optional[datetime] = None) -> Optional[datetime]:
    """Instante antes del cual lo terminado se archiva; None si el ajuste vale 0 (nada archivado)."""
    anios = int(settings.ARCHIVADO_TRAS_ANIOS or 0)
    if anios <= 0:
        return None
    ahora = ahora or datetime.now(timezone.utc)
    try:
        return ahora.replace(year=ahora.year - anios)
    except ValueError:  # 29 de febrero
        return ahora.replace(year=ahora.year - anios, day=28)


def resolver(archivo: Optional[Archivo], acotada: bool = False) -> Archivo:
    """El valor pedido o, sin él, `activos` en la lista general y `todos` si la petición ya está acotada."""
    if archivo is not None:
        return Archivo(archivo)
    return Archivo.todos if acotada else Archivo.activos


def _terminado_antes(terminado, fecha, limite: datetime):
    """`terminado` y `fecha` < `limite`; nunca NULL (sin fecha no está archivado), para que su negación sea exacta."""
    return and_(terminado, fecha.isnot(None), fecha < limite)


def _condicion(modelo, limite: datetime):
    """Expresión SQL «está archivado» del modelo, o None si el modelo no se archiva."""
    nombre = modelo.__tablename__
    if nombre == "projects":
        from app.models.project import ProjectStatus
        terminados = (ProjectStatus.completed, ProjectStatus.closed, ProjectStatus.cancelled, ProjectStatus.archived)
        return and_(modelo.status.in_(terminados), or_(
            and_(modelo.end_date_real.isnot(None), modelo.end_date_real < limite.date()),
            and_(modelo.end_date_real.is_(None), modelo.updated_at.isnot(None), modelo.updated_at < limite),
        ))
    if nombre == "tasks":
        from app.models.task import ESTADOS_DE_TAREA_TERMINADOS
        return _terminado_antes(modelo.status.in_(ESTADOS_DE_TAREA_TERMINADOS),
                                func.coalesce(modelo.completed_at, modelo.updated_at, modelo.created_at), limite)
    if nombre == "sd_tickets":
        from app.models.service_desk._enums import ESTADOS_DE_TICKET_CERRADOS
        return _terminado_antes(modelo.status.in_(ESTADOS_DE_TICKET_CERRADOS),
                                func.coalesce(modelo.closed_at, modelo.resolved_at, modelo.updated_at, modelo.created_at),
                                limite)
    if nombre == "notifications":
        return _terminado_antes(modelo.is_read.is_(True), func.coalesce(modelo.read_at, modelo.created_at), limite)
    raise ValueError(f"{nombre} no se archiva")


def filtrar(q, modelo, archivo: Optional[Archivo], acotada: bool = False, ahora: Optional[datetime] = None):
    """Aplica el filtro «Archivado» a la consulta `q` de `modelo`."""
    valor = resolver(archivo, acotada)
    limite = corte(ahora)
    if valor is Archivo.todos:
        return q
    if limite is None:  # nada archivado
        return q if valor is Archivo.activos else q.filter(False)
    condicion = _condicion(modelo, limite)
    return q.filter(condicion) if valor is Archivo.archivados else q.filter(~condicion)
