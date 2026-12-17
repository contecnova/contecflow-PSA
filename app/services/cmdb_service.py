"""
CMDB Service — Business logic extracted from cmdb.py router.
Covers: wiki tags, internal comments, CMDB CRUD + changelog,
agent dashboard, wiki export, kanban, sprint planning, SLA calendars.
"""
from datetime import date
from typing import Optional, List
import json
import logging

from sqlalchemy.orm import Session, joinedload, selectinload
from sqlalchemy import func

from app.models.service_desk._enums import ESTADOS_DE_TICKET_CERRADOS
from app.models.project import Project
from app.models.task import Task
from app.models.epics import WikiSpace, WikiPage
from app.models.cmdb import (
    KanbanConfig, KanbanColumn,
    SprintPlan, SprintPlanTask,
    SLACalendar, V21SLAHoliday,
)
from app.models.sprints import SprintTask
from app.core.codigos_de_error import error
from app.services.textos_de_salida import texto

logger = logging.getLogger(__name__)

# §5 (auditoría 22-11-2026): `_CI_SPECIFIC` (lista sin uso) retirada.


#: Baja (auditoría 22-11-2026): la entidad del 404 es la que falta (antes
#: siempre «tipo de incidencia»: «Etiqueta no encontrada» salía como «tipo de
#: incidencia no encontrado»).
_QUE = {"Espacio": "espacio", "Etiqueta": "etiqueta", "Proyecto": "proyecto", "Plan": "plan",
        "Columna": "columna"}


def _404(m):
    raise error(404, "no_encontrado", detail=f"{m} no encontrado", que=_QUE.get(m, "elemento"))


# ──────────────────────────────────────────────────────────────────────────────
# WIKI TAGS
# ──────────────────────────────────────────────────────────────────────────────

# D-26 (01-12-2026, migración 244): el catálogo de cada espacio es la etiqueta común con
# `ambito = "espacio"` y cada página etiquetada un enlace (`app/services/etiquetas.py`). Las rutas
# y sus respuestas no cambian.

def _etiqueta_de_wiki(db: Session, tag_id: str):
    from app.services import etiquetas
    t = etiquetas.obtener(db, tag_id, ambito="espacio", contexto="wiki")
    if t is None:
        _404("Etiqueta")
    return t


def list_wiki_tags(space_id: str, db: Session) -> list:
    from app.services import etiquetas
    tags = etiquetas.de_espacio(db, space_id)
    counts = etiquetas.usos(db, [t.id for t in tags])
    return [{"id": t.id, "name": t.nombre, "color": t.color,
             "page_count": counts.get(t.id, 0)} for t in tags]


def create_wiki_tag(space_id: str, name: str, color: str, user_id: str, db: Session) -> dict:
    from app.services import etiquetas
    espacio = db.query(WikiSpace).filter(WikiSpace.id == space_id).first()
    if not espacio:
        _404("Espacio")
    t = etiquetas.crear(db, ambito="espacio", contexto="wiki", nombre=name, color=color, space_id=space_id,
                        organization_id=getattr(espacio, "organization_id", None), created_by=user_id)
    db.commit(); db.refresh(t)
    return {"id": t.id, "name": t.nombre, "color": t.color}


def update_wiki_tag(tag_id: str, name: str, color: str, db: Session) -> dict:
    from app.services import etiquetas
    t = _etiqueta_de_wiki(db, tag_id)
    etiquetas.cambiar(db, t, nombre=name, color=color)
    db.commit(); db.refresh(t)
    return {"id": t.id, "name": t.nombre, "color": t.color}


def delete_wiki_tag(tag_id: str, db: Session) -> dict:
    from app.services import etiquetas
    t = _etiqueta_de_wiki(db, tag_id)
    etiquetas.dar_de_baja(db, t)
    db.commit()
    return {"ok": True, "message": texto("ok.etiqueta_eliminada")}


def add_page_tag(page_id: str, tag_id: str, db: Session) -> dict:
    """D-26: la etiqueta y la página deben existir (antes, un id inexistente daba un 500 de la base)."""
    from app.services import etiquetas
    t = _etiqueta_de_wiki(db, tag_id)
    if not db.query(WikiPage.id).filter(WikiPage.id == page_id).first():
        raise error(404, "no_encontrado", que="pagina")
    etiquetas.enlazar(db, t, "wiki_page", page_id)
    db.commit()
    return {"linked": True}


def remove_page_tag(page_id: str, tag_id: str, db: Session) -> dict:
    from app.services import etiquetas
    if etiquetas.desenlazar(db, tag_id, "wiki_page", page_id):
        db.commit()
    return {"unlinked": True}


def get_page_tags(page_id: str, db: Session) -> list:
    from app.services import etiquetas
    return [{"id": en.etiqueta.id, "name": en.etiqueta.nombre, "color": en.etiqueta.color}
            for en in etiquetas.enlaces_de(db, "wiki_page", page_id)
            if en.etiqueta is not None and en.etiqueta.is_active and en.etiqueta.ambito == "espacio"]


def get_pages_by_tag(space_id: str, tag_id: str, db: Session) -> list:
    from app.services import etiquetas
    _etiqueta_de_wiki(db, tag_id)
    page_ids = etiquetas.objetos_con(db, tag_id, "wiki_page")
    pages = db.query(WikiPage).filter(
        WikiPage.id.in_(page_ids), WikiPage.space_id == space_id).all()
    return [{"id": p.id, "title": p.title, "slug": p.slug} for p in pages]


# ──────────────────────────────────────────────────────────────────────────────
# INTERNAL TICKET COMMENTS
# ──────────────────────────────────────────────────────────────────────────────









# ──────────────────────────────────────────────────────────────────────────────
# AGENT DASHBOARD
# ──────────────────────────────────────────────────────────────────────────────

def get_agent_dashboard(agent_id: str, p, db: Session) -> dict:
    """Rendimiento del agente calculado sobre sus tickets.

    Auditoria 2026-11: leia `agent_metric_snapshots`, que solo escribia un boton
    con `open_tickets` y ceros en todo lo demas; ningun job la alimentaba, y el
    panel ensenaba 0 resueltos, 0 h, 0 % de SLA y sin CSAT. Los tickets ya
    guardan todo: quien los tiene, cuando se resolvieron, cuanto tardaron, si
    incumplieron el SLA y la valoracion.

    Periodo libre (16-11-2026): ``p`` (``app.core.periodo.Periodo``) en vez de
    ``days``: cuentan los tickets resueltos en ``[p.desde, p.hasta)`` y la
    tendencia va por ``p.granularidad`` en la zona del periodo (antes, siempre
    por dia). Los abiertos son siempre los de ahora.
    """
    from app.core.periodo import filtro_de_periodo
    from app.models.service_desk import Ticket

    abiertos = db.query(func.count(Ticket.id)).filter(
        Ticket.assigned_to_user_id == agent_id,
        Ticket.status.notin_(ESTADOS_DE_TICKET_CERRADOS),
    ).scalar() or 0
    resueltos = db.query(Ticket).filter(
        Ticket.assigned_to_user_id == agent_id,
        Ticket.resolved_at.isnot(None),
        filtro_de_periodo(Ticket.resolved_at, p),
    ).all()

    por_tramo: dict = {}
    horas = []
    for t in resueltos:
        if not p.contiene(t.resolved_at):
            continue
        d = por_tramo.setdefault(p.clave(t.resolved_at), {"resolved": 0, "sla_ok": 0, "sla_fail": 0, "csat": []})
        d["resolved"] += 1
        d["sla_fail" if t.sla_resolution_breached else "sla_ok"] += 1
        if t.csat_score is not None:
            d["csat"].append(t.csat_score)
        if t.resolution_minutes is not None:
            horas.append(t.resolution_minutes / 60)

    total = sum(d["resolved"] for d in por_tramo.values())
    ok = sum(d["sla_ok"] for d in por_tramo.values())
    csat = [c for d in por_tramo.values() for c in d["csat"]]
    tramos = {
        k: {"resolved": d["resolved"], "sla_ok": d["sla_ok"], "sla_fail": d["sla_fail"],
            "csat": round(sum(d["csat"]) / len(d["csat"]), 2) if d["csat"] else None}
        for k, d in por_tramo.items()
    }
    trend = p.rellenar(tramos, vacio={"resolved": 0, "sla_ok": 0, "sla_fail": 0, "csat": None})
    for punto in trend:
        punto["date"] = punto["clave"][:10]  # compatibilidad: el dia del tramo
    return {
        "agent_id": agent_id,
        "period_days": p.dias_enteros,
        "periodo": p.a_dict(),
        "current": {"open_tickets": abiertos},
        "kpis": {
            "total_resolved": total,
            "avg_resolution_hours": round(sum(horas) / len(horas), 1) if horas else 0,
            "sla_compliance_pct": round(ok / total * 100) if total else 0,
            "avg_csat": round(sum(csat) / len(csat), 2) if csat else None,
        },
        "trend": trend,
    }


# ──────────────────────────────────────────────────────────────────────────────
# WIKI EXPORT
# ──────────────────────────────────────────────────────────────────────────────

# Auditoría 22-11-2026 (M108): `create_wiki_export_job` retirada (filas que nadie procesaba).


# ──────────────────────────────────────────────────────────────────────────────
# KANBAN
# ──────────────────────────────────────────────────────────────────────────────

def get_kanban_config(project_id: str, db: Session) -> dict:
    cfg = db.query(KanbanConfig).options(
        joinedload(KanbanConfig.columns)
    ).filter(KanbanConfig.project_id == project_id).first()
    if not cfg:
        return {"project_id": project_id, "swimlane_by": "none",
                "show_subtasks": True, "card_fields": ["priority", "assignee"],
                "columns": [], "configured": False}
    return {
        "id": cfg.id, "project_id": cfg.project_id,
        "swimlane_by": cfg.swimlane_by, "show_subtasks": cfg.show_subtasks,
        "card_fields": json.loads(cfg.card_fields) if cfg.card_fields else [],
        "configured": True,
        "columns": [
            {"id": col.id, "status": col.status, "label": col.label,
             "wip_limit": col.wip_limit, "color": col.color, "sort_order": col.sort_order}
            for col in (cfg.columns or []) if col.is_active
        ],
    }


def upsert_kanban_config(
    project_id: str, swimlane_by: str, show_subtasks: bool,
    card_fields: Optional[List[str]], db: Session,
) -> dict:
    if not db.query(Project).filter(Project.id == project_id).first():
        _404("Proyecto")
    cfg = db.query(KanbanConfig).filter(KanbanConfig.project_id == project_id).first()
    if cfg:
        cfg.swimlane_by = swimlane_by
        cfg.show_subtasks = show_subtasks
        cfg.card_fields = json.dumps(card_fields or [])
    else:
        cfg = KanbanConfig(
            project_id=project_id, swimlane_by=swimlane_by,
            show_subtasks=show_subtasks, card_fields=json.dumps(card_fields or []),
        )
        db.add(cfg)
    db.commit(); db.refresh(cfg)
    return {"id": cfg.id, "project_id": project_id, "swimlane_by": cfg.swimlane_by}


def add_kanban_column(
    project_id: str, status: str, label: Optional[str],
    wip_limit: Optional[int], color: Optional[str], sort_order: int, db: Session,
) -> dict:
    cfg = db.query(KanbanConfig).filter(KanbanConfig.project_id == project_id).first()
    if not cfg: raise error(400, "kanban_sin_configurar")
    existing = db.query(KanbanColumn).filter(
        KanbanColumn.config_id == cfg.id,
        KanbanColumn.status == status,
        KanbanColumn.is_active == True,
    ).first()
    if existing:
        raise error(400, "kanban_estado_con_columna", detail=f"El estado '{status}' ya tiene columna", estado=status)
    col = KanbanColumn(config_id=cfg.id, status=status, label=label,
                       wip_limit=wip_limit, color=color, sort_order=sort_order)
    db.add(col); db.commit(); db.refresh(col)
    return {"id": col.id, "status": col.status, "wip_limit": col.wip_limit}


def update_kanban_column(
    column_id: str, label: Optional[str], wip_limit: Optional[int],
    color: Optional[str], sort_order: int, db: Session,
) -> dict:
    col = db.query(KanbanColumn).filter(KanbanColumn.id == column_id, KanbanColumn.is_active == True).first()
    if not col: _404("Columna")
    col.label = label; col.wip_limit = wip_limit
    col.color = color; col.sort_order = sort_order
    db.commit(); db.refresh(col)
    return {"id": col.id, "status": col.status, "wip_limit": col.wip_limit}


def delete_kanban_column(column_id: str, db: Session) -> dict:
    col = db.query(KanbanColumn).filter(KanbanColumn.id == column_id, KanbanColumn.is_active == True).first()
    if not col: _404("Columna")
    tasks_using_column = db.query(func.count(Task.id)).filter(
        Task.project_id == col.config.project_id,
        Task.status == col.status,
    ).scalar() or 0
    if tasks_using_column > 0:
        raise error(400, "kanban_columna_en_uso", n=tasks_using_column)
    col.is_active = False
    db.commit()
    return {"ok": True, "message": texto("ok.columna_eliminada")}


def get_kanban_board(
    project_id: str, sprint_id: Optional[str],
    swimlane_value: Optional[str], db: Session,
) -> dict:
    cfg = db.query(KanbanConfig).options(joinedload(KanbanConfig.columns)).filter(
        KanbanConfig.project_id == project_id).first()
    cols = [c for c in cfg.columns if c.is_active] if cfg else []
    statuses = [c.status for c in cols] if cols else []

    q = db.query(Task).filter(Task.project_id == project_id)
    if sprint_id:
        sids = {st.task_id for st in db.query(SprintTask).filter(
            SprintTask.sprint_id == sprint_id).all()}
        q = q.filter(Task.id.in_(sids))
    tasks = q.all()

    wip = {}
    for col in cols:
        col_tasks = [t for t in tasks if t.status == col.status]
        wip[col.status] = {
            "count": len(col_tasks), "limit": col.wip_limit,
            "over_limit": col.wip_limit and len(col_tasks) > col.wip_limit,
        }

    by_status: dict = {}
    for t in tasks:
        by_status.setdefault(t.status, []).append({
            "id": t.id, "title": t.title, "status": t.status,
            "priority": t.priority, "story_points": t.story_points,
            "issue_type": t.issue_type, "assigned_to": t.assignee_id,
        })

    return {
        "project_id": project_id,
        "config": {
            "swimlane_by": cfg.swimlane_by if cfg else "none",
            "show_subtasks": cfg.show_subtasks if cfg else True,
        },
        "columns": [
            {"status": c.status, "label": c.label or c.status,
             "wip_limit": c.wip_limit, "color": c.color,
             "tasks": by_status.get(c.status, []),
             "wip": wip.get(c.status, {})}
            for c in cols
        ],
        "unconfigured_tasks": {s: ts for s, ts in by_status.items()
                               if s not in statuses} if statuses else by_status,
    }


# ──────────────────────────────────────────────────────────────────────────────
# SPRINT PLANNING
# ──────────────────────────────────────────────────────────────────────────────

def generate_sprint_plan(
    project_id: str, sprint_id: Optional[str], name: str,
    team_capacity: int, priorities: List[str], user_id: str, db: Session,
) -> dict:
    backlog_raw = db.query(Task).filter(
        Task.project_id == project_id,
        Task.status == "todo",
    ).all()

    if not backlog_raw:
        raise error(400, "proyecto_sin_tareas_pendientes", detail="No hay tareas en estado 'todo' en este proyecto")

    # Revisión 2026-11: la estimación por defecto vive sólo en el plan; antes
    # se escribía `story_points = 1` en cada tarea sin estimar y se guardaba.
    unestimated_ids = {t.id for t in backlog_raw if t.story_points is None}
    puntos = {t.id: (1 if t.story_points is None else t.story_points) for t in backlog_raw}

    PRIORITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3}
    # Revisión 2026-11: primero la prioridad y, dentro de ella, lo pequeño (caben más). Antes se
    # ordenaba por puntos de mayor a menor: una tarea grande y baja entraba antes que una crítica.
    backlog = sorted(
        backlog_raw,
        key=lambda t: (PRIORITY_ORDER.get(t.priority or "low", 3), puntos[t.id])
    )

    from app.services.formato_regional import idioma_de_salida
    from app.services.textos_de_salida import texto as _tx
    _id = idioma_de_salida(db, user_id=user_id)
    selected = []; total = 0; reasoning_parts = []
    must_include = {tid for tid in (priorities or [])}

    for t in backlog:
        if t.id in must_include:
            selected.append(t); total += puntos[t.id]
            est_note = _tx("plan_sprint.sin_estimar_incluida", _id) if t.id in unestimated_ids else ""
            reasoning_parts.append(_tx("plan_sprint.manual", _id, titulo=t.title, pts=puntos[t.id], nota=est_note))

    for t in backlog:
        if t.id in {s.id for s in selected}:
            continue
        pts = puntos[t.id]
        est_note = _tx("plan_sprint.sin_estimar", _id) if t.id in unestimated_ids else ""
        if total + pts <= team_capacity:
            selected.append(t); total += pts
            reasoning_parts.append(_tx("plan_sprint.incluida", _id, titulo=t.title, pts=pts,
                                       prioridad=t.priority or _tx("plan_sprint.prioridad_normal", _id), nota=est_note))
        else:
            reason = _tx("plan_sprint.capacidad_alcanzada", _id) if total >= team_capacity * 0.7 else \
                     _tx("plan_sprint.superaria", _id, pts=pts, capacidad=team_capacity)
            reasoning_parts.append(_tx("plan_sprint.excluida", _id, titulo=t.title, pts=pts, motivo=reason))

    unestimated_count = len([t for t in selected if t.id in unestimated_ids])
    unestimated_note = (
        "\n" + _tx("plan_sprint.aviso_sin_estimar", _id, n=unestimated_count)
        if unestimated_count else ""
    )
    reasoning = (
        _tx("plan_sprint.cabecera", _id, capacidad=team_capacity, n=len(selected), total=total)
        + f"{unestimated_note}\n\n" + "\n".join(reasoning_parts)
    )

    plan = SprintPlan(
        project_id=project_id, sprint_id=sprint_id, name=name,
        total_points=total, team_capacity=team_capacity,
        ai_reasoning=reasoning, status="draft", created_by=user_id,
    )
    db.add(plan); db.flush()
    for i, t in enumerate(selected):
        db.add(SprintPlanTask(plan_id=plan.id, task_id=t.id, priority=i,
                              ai_note=f"{puntos[t.id]}p · {t.priority or _tx('plan_sprint.prioridad_normal', _id)}"))
    db.commit(); db.refresh(plan)
    db.expire_all()

    return {
        "id": plan.id, "name": plan.name, "status": plan.status,
        "total_points": total, "team_capacity": team_capacity,
        "utilization_pct": round(total / team_capacity * 100) if team_capacity else 0,
        "task_count": len(selected),
        "ai_reasoning": reasoning,
        # Baja (auditoría 22-11-2026): el plan es un reparto voraz por prioridad
        # (no un modelo de IA); se dice explícitamente para que la pantalla no
        # lo presente como «IA». Las columnas `ai_*` las renombraría una migración.
        "method": "greedy_by_priority",
        "unestimated_count": unestimated_count,
        "tasks": [{"task_id": t.id, "title": t.title,
                   "story_points": puntos[t.id], "priority": t.priority,
                   "unestimated": t.id in unestimated_ids}
                  for t in selected],
    }


def list_sprint_plans(project_id: str, db: Session) -> list:
    plans = db.query(SprintPlan).filter(
        SprintPlan.project_id == project_id,
        SprintPlan.is_active == True,
    ).options(selectinload(SprintPlan.tasks)).order_by(SprintPlan.created_at.desc()).limit(100).all()
    # PENDIENTE 88: el plan guardado enseña lo mismo que al generarlo (sus tareas y por qué).
    ids = {pt.task_id for p in plans for pt in p.tasks}
    tareas = {t.id: t for t in db.query(Task).filter(Task.id.in_(ids))} if ids else {}
    return [{"id": p.id, "name": p.name, "status": p.status,
             "total_points": p.total_points, "team_capacity": p.team_capacity,
             "task_count": len(p.tasks),
             "ai_reasoning": (texto(p.ai_reasoning, **p.ai_reasoning_params)
                              if p.ai_reasoning and p.ai_reasoning_params else p.ai_reasoning),
             "tasks": [{"task_id": t.id, "code": t.code, "title": t.title, "story_points": t.story_points,
                        "priority": t.priority, "unestimated": not t.story_points}
                       for t in (tareas.get(pt.task_id) for pt in sorted(p.tasks, key=lambda x: x.priority or 0)) if t],
             "created_at": p.created_at.isoformat() if p.created_at else None}
            for p in plans]


def update_sprint_plan_status(plan_id: str, status: str, db: Session) -> dict:
    if status not in ("draft", "accepted", "rejected"):
        raise error(400, "plan_estado_no_valido")
    plan = db.query(SprintPlan).filter(SprintPlan.id == plan_id, SprintPlan.is_active == True).first()
    if not plan: _404("Plan")
    anadidas = 0
    if status == "accepted" and plan.status != "accepted":
        # Revisión 2026-11: aceptar mete las tareas del plan en su sprint (antes sólo cambiaba el estado).
        if not plan.sprint_id:
            raise error(400, "plan_sin_sprint")
        from app.services.sprint_service import add_tasks_to_sprint
        anadidas = add_tasks_to_sprint(db, plan.sprint_id, plan.project_id, [pt.task_id for pt in plan.tasks])
    plan.status = status; db.commit()
    return {"id": plan.id, "status": plan.status, "tareas_anadidas": anadidas}


def delete_sprint_plan(plan_id: str, db: Session) -> dict:
    plan = db.query(SprintPlan).filter(SprintPlan.id == plan_id, SprintPlan.is_active == True).first()
    if not plan: _404("Plan")
    if plan.status == "accepted":
        raise error(400, "plan_aceptado_no_eliminable")
    plan.is_active = False
    db.commit()
    return {"ok": True, "message": texto("ok.plan_eliminado")}


# ──────────────────────────────────────────────────────────────────────────────
# SLA CALENDARS
# ──────────────────────────────────────────────────────────────────────────────

def list_sla_calendars(db: Session) -> list:
    cals = db.query(SLACalendar).options(joinedload(SLACalendar.holidays)).filter(SLACalendar.is_active == True).all()
    return [{"id": c.id, "name": c.name, "timezone": c.timezone,
             "work_start": c.work_start, "work_end": c.work_end,
             "work_days": c.work_days, "applies_to_all": bool(c.applies_to_all),
             "is_default": bool(getattr(c, "is_default", False)),   # D-04 (venía de `sla_schedules`)
             # D-04 residual (migración 232): cuenta los festivos de la empresa (`holidays`).
             "cuenta_festivos_empresa": getattr(c, "cuenta_festivos_empresa", True) is not False,
             "holiday_count": len([h for h in c.holidays if h.is_active])} for c in cals]


def create_sla_calendar(
    name: str, timezone: str, work_start: str, work_end: str, work_days: str, db: Session,
    applies_to_all: bool = False,
    cuenta_festivos_empresa: bool = True,
) -> dict:
    c = SLACalendar(name=name, timezone=timezone,
                    work_start=work_start, work_end=work_end, work_days=work_days,
                    applies_to_all=bool(applies_to_all),
                    cuenta_festivos_empresa=bool(cuenta_festivos_empresa))
    db.add(c); db.commit(); db.refresh(c)
    return {"id": c.id, "name": c.name}


def update_sla_calendar(cal_id: str, payload, db: Session) -> dict:
    c = db.query(SLACalendar).filter(SLACalendar.id == cal_id, SLACalendar.is_active == True).first()
    if not c: _404("Calendario")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(c, k, v)
    db.commit(); db.refresh(c)
    return {"id": c.id, "name": c.name}


def delete_sla_calendar(cal_id: str, db: Session) -> dict:
    c = db.query(SLACalendar).filter(SLACalendar.id == cal_id, SLACalendar.is_active == True).first()
    if not c: _404("Calendario")
    holiday_count = db.query(func.count(V21SLAHoliday.id)).filter(
        V21SLAHoliday.calendar_id == cal_id,
        V21SLAHoliday.is_active == True,
    ).scalar() or 0
    if holiday_count > 0:
        raise error(400, "calendario_con_festivos", detail=f"No se puede eliminar: el calendario tiene {holiday_count} festivo(s) activos", n=holiday_count)
    from app.models.service_desk import SLAPolicy
    en_uso = db.query(SLAPolicy.name).filter(
        SLAPolicy.calendar_id == cal_id, SLAPolicy.is_active == True,  # noqa: E712
    ).all()
    if en_uso:
        nombres = ", ".join(n for (n,) in en_uso)
        raise error(400, "en_uso_por_politicas", detail="No se puede eliminar: lo usan las políticas SLA " + nombres,
                    politicas=nombres)
    c.is_active = False
    db.commit()
    return {"ok": True, "message": texto("ok.calendario_eliminado")}


def list_sla_holidays(cal_id: str, db: Session) -> list:
    hs = db.query(V21SLAHoliday).filter(
        V21SLAHoliday.calendar_id == cal_id,
        V21SLAHoliday.is_active == True,
    ).order_by(V21SLAHoliday.holiday_date).all()
    return [{"id": h.id, "holiday_date": h.holiday_date, "name": h.name, "sla_policy_id": h.sla_policy_id,
             "country": getattr(h, "country", None)} for h in hs]   # D-04: país (venía de `sla_holidays`)


def add_sla_holiday(cal_id: str, holiday_date: str, name: Optional[str], db: Session,
                    sla_policy_id: Optional[str] = None) -> dict:
    if not db.query(SLACalendar).filter(SLACalendar.id == cal_id, SLACalendar.is_active == True).first():
        _404("Calendario")
    _exigir_politica(db, sla_policy_id)
    h = V21SLAHoliday(calendar_id=cal_id, holiday_date=holiday_date, name=name, sla_policy_id=sla_policy_id or None)
    db.add(h); db.commit(); db.refresh(h)
    return {"id": h.id, "holiday_date": h.holiday_date, "name": h.name, "sla_policy_id": h.sla_policy_id}


def _exigir_politica(db: Session, sla_policy_id: Optional[str]) -> None:
    if not sla_policy_id:
        return
    from app.models.service_desk import SLAPolicy
    if db.query(SLAPolicy.id).filter(SLAPolicy.id == sla_policy_id).first() is None:
        _404("Política SLA")


def update_sla_holiday(
    cal_id: str, holiday_id: str, holiday_date: str, name: Optional[str], db: Session,
    sla_policy_id: Optional[str] = None,
) -> dict:
    h = db.query(V21SLAHoliday).filter(
        V21SLAHoliday.id == holiday_id,
        V21SLAHoliday.calendar_id == cal_id,
        V21SLAHoliday.is_active == True,
    ).first()
    if not h: _404("Festivo")
    h.holiday_date = holiday_date
    if name is not None:
        h.name = name
    _exigir_politica(db, sla_policy_id)
    h.sla_policy_id = sla_policy_id or None
    db.commit(); db.refresh(h)
    return {"id": h.id, "holiday_date": h.holiday_date, "name": h.name, "sla_policy_id": h.sla_policy_id}


def delete_sla_holiday(cal_id: str, holiday_id: str, db: Session) -> dict:
    h = db.query(V21SLAHoliday).filter(
        V21SLAHoliday.id == holiday_id,
        V21SLAHoliday.calendar_id == cal_id,
        V21SLAHoliday.is_active == True,
    ).first()
    if not h: _404("Festivo")
    h.is_active = False
    db.commit()
    return {"ok": True, "message": texto("ok.festivo_eliminado")}


def check_is_business_day(cal_id: str, check_date: str, db: Session) -> dict:
    c = db.query(SLACalendar).filter(SLACalendar.id == cal_id, SLACalendar.is_active == True).first()
    if not c: _404("Calendario")
    try:
        d = date.fromisoformat(check_date)
    except ValueError:
        raise error(400, "fecha_no_valida_formato", detail="Formato de fecha inválido. Usa YYYY-MM-DD")
    work_days = set(int(x) for x in c.work_days.split(",") if x.strip())
    dow = d.isoweekday()
    is_weekend  = dow not in work_days
    holiday_obj = db.query(V21SLAHoliday).filter(
        V21SLAHoliday.calendar_id == cal_id,
        V21SLAHoliday.holiday_date == check_date,
        V21SLAHoliday.is_active == True,
    ).first()
    is_holiday   = holiday_obj is not None
    holiday_name = holiday_obj.name if holiday_obj else None
    # D-04 residual (30-11-2026): con la opción activa (por defecto) también los festivos de la
    # empresa (`holidays` de toda ella), los mismos que cuenta el motor SLA.
    es_de_empresa = False
    if not is_holiday and getattr(c, "cuenta_festivos_empresa", True) is not False and c.organization_id:
        from app.models.settings import Holiday
        fest = db.query(Holiday).filter(Holiday.organization_id == c.organization_id, Holiday.date == d).all()
        fest = [h for h in fest if not (h.applies_to or "").strip() and not h.office_id]
        if fest:
            is_holiday, holiday_name, es_de_empresa = True, fest[0].name, True

    return {
        "date": check_date,
        "is_business_day": not is_weekend and not is_holiday,
        "is_weekend": is_weekend,
        "is_holiday": is_holiday,
        "holiday_name": holiday_name,
        "company_holiday": es_de_empresa,
        "day_of_week": d.strftime("%A"),
    }
