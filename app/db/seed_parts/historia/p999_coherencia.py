"""Historia · coherencia final: el estado de cada épica sale del avance de sus tareas.

ORDEN 1000: después de TODO (también del relleno `zz_relleno`, 999), porque las épicas y sus tareas las crean varios
módulos (p30, p62, p80, p90 y el relleno) y cada uno ponía el estado a su manera (al azar, `in_progress` fijo o `todo`,
que no es un estado de épica). Medido el 13-12-2026 en la demo: 71 épicas al 100 % «En progreso», 47 al 100 % en
`todo` y 409 «Hechas» con tareas pendientes. `SIEMPRE` e idempotente: solo cambia las que no cuadran.

Regla (la de `app/services/epics_service.py`: estados `open`, `in_progress`, `done`, `cancelled`):
- todas sus tareas hechas → `done`;
- alguna tarea empezada (ni `todo` ni `backlog`) o alguna hecha → `in_progress`;
- ninguna tarea, o ninguna empezada → `open`;
- `cancelled` se respeta.
"""
from __future__ import annotations

from sqlalchemy import case, func, select, update

ORDEN = 1000
SIEMPRE = True

ESTADOS_SIN_EMPEZAR = ("todo", "backlog")


def estado_por_avance(total: int, hechas: int, empezadas: int) -> str:
    if total and hechas == total:
        return "done"
    return "in_progress" if (empezadas or hechas) else "open"


def sembrar(db, ctx) -> dict[str, int]:
    from app.models.epics import Epic, EpicTask
    from app.models.task import Task
    empezada = Task.status.notin_(ESTADOS_SIN_EMPEZAR)
    filas = db.execute(
        select(Epic.id, Epic.status, func.count(Task.id),
               func.coalesce(func.sum(case((Task.status == "done", 1), else_=0)), 0),
               func.coalesce(func.sum(case((empezada, 1), else_=0)), 0))
        .join(EpicTask, (EpicTask.epic_id == Epic.id) & (EpicTask.is_active.is_(True)), isouter=True)
        .join(Task, Task.id == EpicTask.task_id, isouter=True)
        .where(Epic.organization_id == ctx.org_id, Epic.status != "cancelled")
        .group_by(Epic.id, Epic.status)).all()
    por_estado: dict[str, list] = {}
    for eid, actual, total, hechas, empezadas in filas:
        nuevo = estado_por_avance(int(total or 0), int(hechas or 0), int(empezadas or 0))
        if nuevo != actual:
            por_estado.setdefault(nuevo, []).append(eid)
    for estado, ids in por_estado.items():
        db.execute(update(Epic).where(Epic.id.in_(ids)).values(status=estado))
    return {"epics": sum(len(v) for v in por_estado.values())}
