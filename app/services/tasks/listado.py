"""Lista de tareas en servidor: orden y cifras de cabecera (PENDIENTE 138).

Antes `/tasks` no tenía orden (cada página salía en el orden del montón de la base: una tarea podía repetirse o
faltar entre páginas) y el navegador ordenaba y contaba por estado solo las filas que había cargado (hasta 500 de
42 705 en la demo). Ahora el orden es una lista cerrada de claves con desempate por id, y el recuento por estado y
las vencidas salen de un ``count`` agrupado sobre TODAS las tareas con esos filtros.
"""
from __future__ import annotations

from typing import Optional

from sqlalchemy import case, func, select

from app.core import timeutil
from app.models.task import Task, TaskPriority, TaskStatus
from app.models.project import Project
from app.models.user import User

_ORDEN_DE_PRIORIDAD = case(
    {TaskPriority.low: 1, TaskPriority.medium: 2, TaskPriority.high: 3, TaskPriority.critical: 4},
    value=Task.priority, else_=0,
)


def _nombre_de_responsable():
    return select(User.full_name).where(User.id == Task.assignee_id).correlate(Task).scalar_subquery()


def _codigo_de_proyecto():
    return select(Project.code).where(Project.id == Task.project_id).correlate(Task).scalar_subquery()


#: Claves que acepta `sort` (con «-» delante, descendente). Las horas reales no están: salen de las imputaciones de
#: la página y ordenarlas obligaría a sumarlas para todas las tareas.
ORDENES = {
    "title": lambda: Task.title,
    "code": lambda: Task.code,
    "status": lambda: Task.status,
    "priority": lambda: _ORDEN_DE_PRIORIDAD,
    "estimated_hours": lambda: Task.estimated_hours,
    "due_date": lambda: Task.due_date,
    "created_at": lambda: Task.created_at,
    "project_id": _codigo_de_proyecto,
    "assignee.full_name": _nombre_de_responsable,
}

PATRON_DE_ORDEN = "^-?(" + "|".join(k.replace(".", r"\.") for k in ORDENES) + ")$"


def ordenar(q, sort: Optional[str]):
    """Orden pedido (o el de siempre: las más recientes primero) con desempate por id: páginas estables."""
    if not sort:
        return q.order_by(None).order_by(Task.created_at.desc(), Task.id)
    clave = sort.lstrip("-")
    expresion = ORDENES.get(clave, ORDENES["title"])()
    expresion = expresion.desc().nullslast() if sort.startswith("-") else expresion.asc().nullslast()
    return q.order_by(None).order_by(expresion, Task.id)


def resumen(q) -> dict:
    """``{total, por_estado, vencidas}`` de las tareas de `q` (ya filtrada). Dos consultas: un recuento agrupado por
    estado y el de vencidas (pasó la fecha y sigue viva, como el filtro `overdue_only`)."""
    base = q.order_by(None)
    por_estado = {str(getattr(estado, "value", estado)): int(n) for estado, n in
                  base.with_entities(Task.status, func.count(Task.id)).group_by(Task.status).all()}
    vencidas = base.filter(Task.due_date < timeutil.today(),
                           Task.status.notin_([TaskStatus.done, TaskStatus.cancelled])
                           ).with_entities(func.count(Task.id)).scalar() or 0
    return {"total": sum(por_estado.values()), "por_estado": por_estado, "vencidas": int(vencidas)}
