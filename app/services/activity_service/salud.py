"""Salud de proyecto: calculo, instantaneas y vista de cartera.

Parte de `app.services.activity_service` (auditoria 2026-11, #24): se partio por responsabilidad
sin cambiar el codigo. El paquete reexporta todos los nombres.
"""
from __future__ import annotations

import json
from sqlalchemy import and_, func
from sqlalchemy.orm import Session
from app.models.activity import ProjectHealthSnapshot
from app.models.imputation import Imputation
from app.models.mfa import Budget
from app.models.nps import ClientHealthSnapshot
from app.models.project import Project, ProjectStatus
from app.models.task import Task, TaskStatus
from app.core import timeutil
from app.core.errores import ErrorDeDominio


# ═══════════════════════════════════════════════════════════════════════════════
# PROJECT HEALTH
# ═══════════════════════════════════════════════════════════════════════════════

_PROJECT_HEALTH_KEYS = {
    "PROJECT_HEALTH_WEIGHT_SCHEDULE": "float",
    "PROJECT_HEALTH_WEIGHT_BUDGET": "float",
    "PROJECT_HEALTH_WEIGHT_QUALITY": "float",
    "PROJECT_HEALTH_WEIGHT_VELOCITY": "float",
    "PROJECT_HEALTH_WEIGHT_CLIENT": "float",
    "PROJECT_HEALTH_TRAFFIC_GREEN": "float",
    "PROJECT_HEALTH_TRAFFIC_YELLOW": "float",
    "PROJECT_HEALTH_BUDGET_RATIO_GOOD": "float",
    "PROJECT_HEALTH_BUDGET_RATIO_OK": "float",
    "PROJECT_HEALTH_BUDGET_RATIO_WARN": "float",
}


def compute_health(db: Session, project_id: str) -> dict:
    """Compute composite health score (0-100) from live signals."""
    proyecto = db.query(Project).filter(Project.id == project_id).first()
    return _salud_en_lote(db, [proyecto] if proyecto else [], ids=[project_id])[project_id]


def _salud_en_lote(db: Session, proyectos: list, ids: list | None = None) -> dict:
    """La salud de varios proyectos con un número fijo de consultas: `{project_id: salud}`.

    Punto 41 (09-12-2026, caso 4 de RENDIMIENTO): la cartera calculaba proyecto a proyecto (unas 9 consultas por
    proyecto: 78 con 14 proyectos). Ahora tareas, horas, presupuestos y NPS van en una consulta cada uno, con
    `GROUP BY project_id`, y el cálculo es el mismo para un proyecto y para la cartera.
    """
    from sqlalchemy import case
    from app.models.mfa import BudgetLine
    from app.services.settings_service import get_runtime_namespace

    today = timeutil.today()
    ids = ids if ids is not None else [p.id for p in proyectos]
    por_id = {p.id: p for p in proyectos}
    abierta = Task.status.not_in([TaskStatus.done, TaskStatus.cancelled])
    tareas = {r.pid: r for r in db.query(
        Task.project_id.label("pid"),
        func.count(Task.id).label("total"),
        func.sum(case((and_(Task.due_date < today, abierta), 1), else_=0)).label("vencidas"),
        func.sum(case((and_(Task.issue_type == "bug", abierta), 1), else_=0)).label("bugs"),
    ).filter(Task.project_id.in_(ids)).group_by(Task.project_id).all()} if ids else {}

    # El primer presupuesto de cada proyecto (como el `.first()` de antes) y la suma de sus partidas.
    presupuesto: dict = {}
    for bid, pid in (db.query(Budget.id, Budget.project_id).filter(Budget.project_id.in_(ids)).all() if ids else []):
        presupuesto.setdefault(pid, bid)
    con_partidas = {bid for bid, total in db.query(BudgetLine.budget_id, func.sum(BudgetLine.importe)).filter(
        BudgetLine.budget_id.in_(list(presupuesto.values()))).group_by(BudgetLine.budget_id).all() if total} \
        if presupuesto else set()
    con_importe = [pid for pid, bid in presupuesto.items() if bid in con_partidas]
    horas = dict(db.query(Imputation.project_id, func.sum(Imputation.hours)).filter(
        Imputation.project_id.in_(con_importe)).group_by(Imputation.project_id).all()) if con_importe else {}

    clientes = {p.client_id for p in proyectos if p.client_id}
    nps: dict = {}
    if clientes:
        for snap in db.query(ClientHealthSnapshot).filter(ClientHealthSnapshot.client_id.in_(clientes)).order_by(
                ClientHealthSnapshot.snapshot_at.desc()):
            nps.setdefault(snap.client_id, snap)

    ajustes: dict = {}
    salida = {}
    for pid in ids:
        proyecto = por_id.get(pid)
        org = getattr(proyecto, "organization_id", None) if proyecto else None
        if org not in ajustes:
            ajustes[org] = get_runtime_namespace(db, _PROJECT_HEALTH_KEYS, org_id=org)
        fila = tareas.get(pid)
        salida[pid] = _puntuar(
            ajustes[org], proyecto,
            total_tasks=(fila.total if fila else 0) or 0, overdue=(fila.vencidas if fila else 0) or 0,
            open_bugs=(fila.bugs if fila else 0) or 0, con_presupuesto=pid in con_importe,
            horas=horas.get(pid) or 0, nps=nps.get(proyecto.client_id) if proyecto and proyecto.client_id else None,
        )
    return salida


def _puntuar(_s, proyecto, *, total_tasks: int, overdue: int, open_bugs: int, con_presupuesto: bool, horas,
             nps) -> dict:
    """La puntuación compuesta (0-100) de un proyecto con sus señales ya leídas."""
    schedule_score = round(max(0, 100 - (overdue / max(total_tasks, 1)) * 100), 1)

    budget_score = 80.0
    # Revisión 2026-11: el total de un presupuesto es la suma de sus partidas (ya
    # no `total_amount`), y las horas previstas del proyecto son `budget_hours`
    # (`estimated_hours` no existe en el modelo: esta puntuación nunca se calculaba).
    if con_presupuesto:
        estimated_hours = proyecto.budget_hours if proyecto else None
        if estimated_hours and estimated_hours > 0:
            ratio = horas / estimated_hours
            if ratio <= _s.PROJECT_HEALTH_BUDGET_RATIO_GOOD:
                budget_score = 100.0
            elif ratio <= _s.PROJECT_HEALTH_BUDGET_RATIO_OK:
                budget_score = 80.0
            elif ratio <= _s.PROJECT_HEALTH_BUDGET_RATIO_WARN:
                budget_score = 50.0
            else:
                budget_score = 20.0

    quality_score = round(max(0, 100 - min(open_bugs * 10, 100)), 1)
    velocity_score = 70.0
    client_score = min(100.0, nps.health_score) if nps else 75.0

    composite = round(
        schedule_score * _s.PROJECT_HEALTH_WEIGHT_SCHEDULE +
        budget_score   * _s.PROJECT_HEALTH_WEIGHT_BUDGET +
        quality_score  * _s.PROJECT_HEALTH_WEIGHT_QUALITY +
        velocity_score * _s.PROJECT_HEALTH_WEIGHT_VELOCITY +
        client_score   * _s.PROJECT_HEALTH_WEIGHT_CLIENT,
        1
    )

    return {
        "score": composite,
        "schedule_score": schedule_score,
        "budget_score": budget_score,
        "quality_score": quality_score,
        "velocity_score": velocity_score,
        "client_score": client_score,
        "traffic_light": "green" if composite >= _s.PROJECT_HEALTH_TRAFFIC_GREEN else ("yellow" if composite >= _s.PROJECT_HEALTH_TRAFFIC_YELLOW else "red"),
        "overdue_tasks": overdue,
        "total_tasks": total_tasks,
        "open_bugs": open_bugs,
    }


def project_health_payload(db: Session, project_id: str) -> dict:
    from app.core.umbrales import SEMAFORO, tono_de
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise ErrorDeDominio(404)
    data = compute_health(db, project_id)
    history = db.query(ProjectHealthSnapshot).filter(
        ProjectHealthSnapshot.project_id == project_id
    ).order_by(ProjectHealthSnapshot.snapshot_at.desc()).limit(30).all()
    return {
        "project_id": project_id,
        "project_name": project.name,
        "current": data,
        "history": [{
            "score": h.score,
            # 19-11-2026: los mismos cortes que el valor actual (antes 70/45 fijos).
            "traffic_light": SEMAFORO.get(tono_de("salud_proyecto", h.score, db, registro=project)),
            "snapshot_at": h.snapshot_at.isoformat() if h.snapshot_at else None,
        } for h in history],
    }


def save_health_snapshot_record(db: Session, project_id: str) -> dict:
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise ErrorDeDominio(404)
    data = compute_health(db, project_id)
    snap = ProjectHealthSnapshot(
        project_id=project_id,
        score=data["score"],
        schedule_score=data["schedule_score"],
        budget_score=data["budget_score"],
        quality_score=data["quality_score"],
        velocity_score=data["velocity_score"],
        client_score=data["client_score"],
        detail=json.dumps({k: v for k, v in data.items() if k not in ("score",)}),
    )
    db.add(snap)
    db.commit()
    return {"id": snap.id, **data}


def portfolio_health_payload(db: Session) -> list:
    projects = db.query(Project).filter(
        Project.status.in_([ProjectStatus.active, ProjectStatus.planning])
    ).all()
    salud = _salud_en_lote(db, projects)
    result = []
    for p in projects:
        data = salud[p.id]
        result.append({
            "project_id": p.id,
            "project_code": p.code,
            "project_name": p.name,
            "score": data["score"],
            "traffic_light": data["traffic_light"],
            "overdue_tasks": data["overdue_tasks"],
        })
    result.sort(key=lambda x: x["score"])
    return result
