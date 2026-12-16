"""Tareas del Gantt en una petición (16-12-2026).

Antes la pantalla pedía `/tasks` página a página (13 seguidas con los datos de la demo) y después el plan de cada
proyecto (hasta 30 cálculos del camino crítico a la vez). Aquí van solo las columnas que se pintan, con la holgura y
la ruta crítica que dejó guardadas el último cálculo (`servicio._guardar`), en un número fijo de consultas.
"""
from __future__ import annotations

from datetime import date
from typing import Optional

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.project import Project
from app.models.task import Task
from app.models.user import User


def _iso(valor) -> Optional[str]:
    return valor.isoformat() if valor is not None else None


def tareas_del_gantt(db: Session, user, project_id: Optional[str] = None, desde: Optional[date] = None,
                     hasta: Optional[date] = None) -> dict:
    """``{items, total}``: las de un proyecto, o las que vencen en la ventana de fechas. Tope `GANTT_MAX_TASKS`."""
    from app.services.baselines_service import fechas_de_lineas_base
    from app.services.tasks.queries import task_query_for_user
    q = task_query_for_user(db, user)
    if project_id:
        q = q.filter(Task.project_id == project_id)
    if desde:
        q = q.filter(Task.due_date >= desde)
    if hasta:
        q = q.filter(Task.due_date <= hasta)
    total = q.count()
    filas = (q.outerjoin(User, User.id == Task.assignee_id)
             .with_entities(Task.id, Task.code, Task.title, Task.project_id, Task.status, Task.start_date, Task.due_date,
                            Task.created_at, Task.progress_pct, Task.story_points, Task.is_critical,
                            Task.total_float_days, User.full_name.label("assignee_name"))
             .order_by(Project.code, Task.start_date, Task.due_date, Task.code)
             .limit(max(1, int(settings.GANTT_MAX_TASKS))).all())
    base = fechas_de_lineas_base(db, {f.project_id for f in filas}, [f.id for f in filas])
    items = []
    for f in filas:
        b = base.get(f.id) or (None, None)
        items.append({
            "id": f.id, "code": f.code, "title": f.title, "project_id": f.project_id,
            "status": str(getattr(f.status, "value", f.status)), "start_date": _iso(f.start_date),
            "due_date": _iso(f.due_date), "created_at": _iso(f.created_at), "progress_pct": f.progress_pct,
            "story_points": f.story_points, "is_critical": bool(f.is_critical), "total_float_days": f.total_float_days,
            "assignee_name": f.assignee_name, "baseline_start": _iso(b[0]), "baseline_end": _iso(b[1]),
        })
    return {"items": items, "total": total}
