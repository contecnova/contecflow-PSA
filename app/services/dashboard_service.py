"""
dashboard_service.py — Lógica de negocio para KPIs y analytics del dashboard.

Funciones exportadas:
  get_global_kpis(db) -> DashboardKPIs
  get_projects_health(db) -> list[ProjectHealthItem]
  get_resource_load(week_start, department, db) -> list[ResourceLoadItem]
  get_profitability(date_from, date_to, db) -> list[dict]
  get_team_productivity(date_from, date_to, department, db) -> dict
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from typing import Optional

from sqlalchemy import and_, case, func, literal, select, true
from sqlalchemy.orm import Session, lazyload

from app.services.settings_service.por_empresa import capacidad_semanal
from app.models.alert import Alert
from app.models.imputation import Imputation
from app.models.project import Project, ProjectStatus, ProjectRisk
from app.models.task import Task, TaskStatus
from app.models.user import User, UserStatus
from app.schemas import DashboardKPIs
from app.schemas import ProjectHealthItem
from app.schemas import ResourceLoadItem
from app.core import timeutil


def _org_id(current_user: Optional[User]) -> Optional[str]:
    """Return the organization_id to scope queries to, or None for superadmin/unscoped.

    A25 (auditoría 22-11-2026): un usuario SIN empresa que no es superadmin ya
    no cae en «sin filtro» (veía todas): devuelve una empresa imposible y las
    consultas salen vacías (falla cerrado).
    """
    if current_user is None:
        return None
    if getattr(current_user, "is_superadmin", False):
        return None
    return getattr(current_user, "organization_id", None) or _SIN_EMPRESA


#: A25: marcador de «ninguna empresa» (ningún id real coincide).
_SIN_EMPRESA = "__sin_empresa__"

# ── Caché del panel ────────────────────────────────────────────────────────────
# PENDIENTE 78 (13-12-2026): los KPIs (antes un `TTLCache` de 60 s por proceso: cada worker de Uvicorn calculaba el
# suyo) y la salud de proyectos van a la caché común (`app.core.cache_compartida`: Redis si está, memoria si no), por
# empresa y ámbito, con el TTL de `PANEL_CACHE_TTL_S` (0 = sin caché). Lo que cambia los datos se ve al caducar.
_CACHE_KPIS = "panel.kpis"
_CACHE_SALUD = "panel.salud_proyectos"


def _ambito(db: Session, org: Optional[str]) -> tuple:
    """(empresa de la clave, partes): lo que ve la sesión (la empresa de sus filtros, o todas en plataforma) y el día.

    La empresa sale del contexto de la sesión (`rls.tenant_de`), no del usuario: un superadmin con una empresa
    elegida ve esa empresa y comparte su entrada; sin elegir (libre), la de plataforma. El filtro `org` del cálculo
    va también en las partes (un usuario sin empresa calcula con `_SIN_EMPRESA`).
    """
    from app.db.rls import tenant_de
    vista = tenant_de(db.info) or None
    return vista, {"dia": timeutil.today().isoformat(), "filtro": org, "plataforma": vista is None}


def _ttl_del_panel() -> int:
    from app.core.config import settings
    return int(getattr(settings, "PANEL_CACHE_TTL_S", 60) or 0)


def con_cache_del_panel(nombre: str, db: Session, org: Optional[str], calcular, **filtros):
    """`calcular()` (JSON) desde la caché común del panel, o calculado y guardado hasta que cambie algo que leyó
    (`cache_hasta_que_cambie`: `PANEL_CACHE_TTL_S` sin mirar nada y, sin cambios, hasta `PANEL_CACHE_SIN_CAMBIOS_S`).

    `filtros`: lo que cambia el resultado además de la empresa y el día (periodo, proyecto, cliente…).
    """
    from app.core import cache_hasta_que_cambie as cache
    from app.core.config import settings
    ttl = _ttl_del_panel()
    if ttl <= 0:
        return calcular()
    vista, partes = _ambito(db, org)
    return cache.obtener_o_calcular(nombre, vista, calcular, fresco_s=ttl, maximo_s=settings.PANEL_CACHE_SIN_CAMBIOS_S,
                                    partes={**partes, **filtros})


def vaciar_cache_del_panel(org: Optional[str] = None) -> None:
    """Borra los KPIs y la salud en caché (de una empresa o de todas): pruebas y quien quiera forzar el recálculo."""
    from app.core import cache_compartida as cache
    cache.invalidar("panel.", org)


# ── KPIs ───────────────────────────────────────────────────────────────────────

def get_global_kpis(db: Session, current_user: Optional[User] = None):
    org = _org_id(current_user)
    # Revision multitenant 2026-11b: superadmin (todas) y usuario sin empresa
    # (ninguna) daban los dos `None` y compartian entrada (ahora: `_ambito`).
    datos = con_cache_del_panel(_CACHE_KPIS, db, org, lambda: _calcular_kpis(db, org).model_dump(mode="json"))
    return DashboardKPIs(**datos)


def _calcular_kpis(db: Session, org: Optional[str]) -> DashboardKPIs:
    today = timeutil.today()
    week_start = today - timedelta(days=today.weekday())

    proj_base = db.query(Project.id).filter(Project.status == ProjectStatus.active)
    if org:
        proj_base = proj_base.filter(Project.organization_id == org)

    active_project_ids = proj_base.scalar_subquery()

    org_proj_filters = [Project.organization_id == org] if org else []
    org_user_filters = [User.organization_id == org] if org else []

    # PENDIENTE 78 (13-12-2026): presupuesto, activos y en riesgo salen de la lista de proyectos activos que el coste
    # ya carga (antes tres consultas más sobre los mismos proyectos).
    # Sin las fases (`selectin` en el modelo): aquí no se usan.
    active_projects_list = db.query(Project).options(lazyload(Project.phases)).filter(
        Project.status == ProjectStatus.active,
        *org_proj_filters,
    ).all()
    presupuestos = [p.budget_amount for p in active_projects_list if p.budget_amount is not None]
    total_budget = sum(presupuestos) if presupuestos else 0.0
    projects_active = len(active_projects_list)
    projects_at_risk = sum(1 for p in active_projects_list if p.risk_level in (ProjectRisk.high, ProjectRisk.critical))

    # PENDIENTE 79 (13-12-2026): personas, sobrecargadas, horas de la semana, las tres cuentas de tareas y la
    # eficiencia en UNA consulta (antes seis), cada cifra con su subconsulta y las mismas condiciones de siempre.
    # La eficiencia, con resumen, lee los meses cerrados del acumulado mensual y suma en vivo solo desde la frontera.
    de_la_semana = (Imputation.date >= week_start, Imputation.is_active.is_(True),
                    *([Imputation.project_id.in_(active_project_ids)] if org else []))
    total_resources_q = select(func.count(User.id)).where(
        User.is_active == True, User.status == UserStatus.active, *org_user_filters).scalar_subquery()
    week_hours_q = select(Imputation.user_id, func.sum(Imputation.hours).label("total")).where(
        *de_la_semana).group_by(Imputation.user_id).subquery()
    overloaded_q = select(func.count(User.id)).join(week_hours_q, week_hours_q.c.user_id == User.id).where(
        User.is_active == True, week_hours_q.c.total >= User.weekly_capacity_hours,
        *org_user_filters).scalar_subquery()
    hours_this_week_q = select(func.sum(Imputation.hours)).where(*de_la_semana).scalar_subquery()

    def _contar(condicion):
        return func.coalesce(func.sum(case((condicion, 1), else_=0)), 0)

    tareas = select(
        _contar(Task.status.in_([TaskStatus.todo, TaskStatus.in_progress])).label("abiertas"),
        _contar(Task.status == TaskStatus.blocked).label("bloqueadas"),
        _contar(and_(Task.due_date < today, Task.status.not_in([TaskStatus.done, TaskStatus.cancelled])))
        .label("vencidas"),
    ).where(*([Task.project_id.in_(active_project_ids)] if org else [])).subquery()
    from app.services.resumen_de_imputaciones import empresa_con_resumen, eficiencia_sql
    org_resumen = empresa_con_resumen(db, [org])
    if org_resumen is not None:
        eficiencia = eficiencia_sql(db, active_project_ids, org_resumen)
    else:
        eficiencia = select(
            func.sum(Imputation.hours).label("real_hours"),
            func.sum(Task.estimated_hours).label("estimated_hours"),
        ).join(Task, Task.id == Imputation.task_id).where(
            Task.status == TaskStatus.done, Imputation.is_active.is_(True),
            Task.estimated_hours > 0,
            *([Task.project_id.in_(active_project_ids)] if org else []),
        ).subquery()
    fila = db.query(
        total_resources_q, overloaded_q, hours_this_week_q, tareas.c.abiertas, tareas.c.bloqueadas,
        tareas.c.vencidas, eficiencia.c.real_hours, eficiencia.c.estimated_hours,
    ).select_from(tareas).join(eficiencia, true()).one()
    total_resources = fila[0] or 0
    overloaded = fila[1] or 0
    hours_this_week = fila[2] or 0.0
    tasks_open, tasks_blocked, tasks_overdue = fila[3], fila[4], fila[5]
    efficiency_data = fila

    if efficiency_data and efficiency_data.real_hours and efficiency_data.estimated_hours:
        avg_efficiency = round(efficiency_data.estimated_hours / efficiency_data.real_hours, 2)
    else:
        avg_efficiency = 0.0

    # Auditoría 22-11-2026 (§7.2 / M8): el coste es el del cálculo único en
    # bloque (personal convertido + gastos + subcontrata + ALM; antes una
    # consulta por proyecto con borradas y sin convertir).
    # PENDIENTE 78 (13-12-2026): solo el coste (`costes_en_bloque`), sin calcular el ingreso que aquí no se usa.
    from app.services.margen_de_proyectos import costes_en_bloque
    costes = costes_en_bloque(db, active_projects_list)
    total_spent = round(sum(costes.values()), 2)
    budget_used_pct = round((total_spent / total_budget) * 100, 1) if total_budget > 0 else 0
    projects_over_budget = sum(
        1 for p in active_projects_list
        if p.budget_amount and p.budget_amount > 0 and costes[p.id] > p.budget_amount)

    result = DashboardKPIs(
        total_budget=total_budget,
        total_spent=total_spent,
        budget_used_pct=budget_used_pct,
        projects_active=projects_active,
        projects_at_risk=projects_at_risk,
        projects_over_budget=projects_over_budget,
        total_resources=total_resources,
        overloaded_resources=overloaded,
        avg_load_pct=0.0,
        tasks_open=tasks_open,
        tasks_blocked=tasks_blocked,
        tasks_overdue=tasks_overdue,
        avg_efficiency_ratio=avg_efficiency,
        hours_logged_this_week=hours_this_week,
    )
    return result


# ── Projects health ────────────────────────────────────────────────────────────

def _project_health_score(
    budget_used_pct: float,
    deviation_days: int,
    alerts_count: int,
    risk_level_value: str,
    progress_pct: float,
    cortes_presupuesto: tuple = (70.0, 90.0),
) -> int:
    # 19-11-2026: la penalización por presupuesto empieza en los cortes de la
    # empresa (UMBRAL_PRESUPUESTO_*, 70/90 por defecto); antes 80/100 fijos.
    aviso, critico = cortes_presupuesto
    score = 100
    if budget_used_pct > critico:
        score -= min(30, int(budget_used_pct - aviso))
    elif budget_used_pct > aviso:
        score -= int((budget_used_pct - aviso) * 0.8)
    if deviation_days > 30:
        score -= 25
    elif deviation_days > 14:
        score -= 15
    elif deviation_days > 7:
        score -= 10
    elif deviation_days > 0:
        score -= 5
    score -= min(20, alerts_count * 5)
    score -= {"critical": 15, "high": 8, "medium": 3, "low": 0}.get(risk_level_value, 0)
    if progress_pct >= 80:
        score += 5
    return max(0, min(100, score))


def get_projects_health(db: Session, current_user: Optional[User] = None) -> list:
    org = _org_id(current_user)
    datos = con_cache_del_panel(_CACHE_SALUD, db, org,
                                lambda: [i.model_dump(mode="json") for i in _calcular_salud(db, org)])
    return [ProjectHealthItem(**d) for d in datos]


def _calcular_salud(db: Session, org: Optional[str]) -> list:
    proj_q = db.query(Project).options(lazyload(Project.phases)).filter(Project.status == ProjectStatus.active)
    if org:
        proj_q = proj_q.filter(Project.organization_id == org)
    projects = proj_q.all()
    if not projects:
        return []

    project_ids = [p.id for p in projects]
    today = timeutil.today()
    from app.core.umbrales import cortes as _cortes, tono_con
    cortes_presupuesto = _cortes("presupuesto", db, org)

    # Auditoría 22-11-2026 (§7.2): el coste del cálculo único en bloque.
    # PENDIENTE 78 (13-12-2026): solo el coste (`costes_en_bloque`), sin calcular el ingreso que aquí no se usa.
    # El equipo (personas distintas con imputaciones activas) sale de la misma pasada que el coste de personal.
    from app.services.margen_de_proyectos import costes_y_equipos_en_bloque
    cost_by_pid, team_by_pid = costes_y_equipos_en_bloque(db, projects)

    # PENDIENTE 79 (13-12-2026): tareas, tareas hechas y alertas abiertas en una sola consulta (antes, tres).
    tareas = db.query(Task.project_id.label("pid"), func.count(Task.id).label("total"),
                      func.count(case((Task.status == TaskStatus.done, 1))).label("hechas"),
                      literal(0).label("alertas")).filter(
        Task.project_id.in_(project_ids)).group_by(Task.project_id)
    alertas = db.query(Alert.project_id.label("pid"), literal(0).label("total"),
                       literal(0).label("hechas"), func.count(Alert.id).label("alertas")).filter(
        Alert.project_id.in_(project_ids), Alert.is_resolved.is_(False)).group_by(Alert.project_id)
    task_total_by_pid, task_done_by_pid, alert_by_pid = defaultdict(int), defaultdict(int), defaultdict(int)
    for pid, total, hechas, abiertas in tareas.union_all(alertas).all():
        task_total_by_pid[pid] += total
        task_done_by_pid[pid] += hechas
        alert_by_pid[pid] += abiertas

    result = []
    for p in projects:
        total_cost = cost_by_pid.get(p.id, 0.0)
        tasks_total = task_total_by_pid.get(p.id, 0)
        tasks_done = task_done_by_pid.get(p.id, 0)
        team_size = team_by_pid.get(p.id, 0)
        alerts_count = alert_by_pid.get(p.id, 0)
        progress_pct = round((tasks_done / tasks_total) * 100, 1) if tasks_total > 0 else 0.0

        budget_used_pct = 0.0
        if p.budget_amount and p.budget_amount > 0:
            budget_used_pct = round((total_cost / p.budget_amount) * 100, 1)

        deviation_days = 0
        if p.end_date_planned and today > p.end_date_planned:
            deviation_days = (today - p.end_date_planned).days

        health_score = _project_health_score(
            budget_used_pct, deviation_days, alerts_count,
            p.risk_level.value if p.risk_level else "low",
            progress_pct, cortes_presupuesto,
        )

        result.append(ProjectHealthItem(
            project_id=p.id,
            project_name=p.name,
            project_code=p.code,
            budget_used_pct=budget_used_pct,
            schedule_deviation_days=deviation_days,
            risk_level=p.risk_level.value if p.risk_level else "low",
            status=p.status.value,
            team_size=team_size,
            alerts_count=alerts_count,
            tasks_total=tasks_total,
            tasks_done=tasks_done,
            progress_pct=progress_pct,
            health_score=health_score,
            budget_tone=tono_con("presupuesto", budget_used_pct, *cortes_presupuesto),
        ))

    return result


# ── Resource load ──────────────────────────────────────────────────────────────

def get_resource_load(
    week_start: Optional[date],
    department: Optional[str],
    db: Session,
    current_user: Optional[User] = None,
) -> list:
    """Carga de cada persona en la semana. Auditoría 22-11-2026 (M8): consultas
    agregadas (antes cuatro por persona), solo imputaciones activas y, sin horas
    esta semana, la media de las cuatro anteriores marcada con `estimated`."""
    org = _org_id(current_user)
    if org is None and current_user is not None and not getattr(current_user, "is_superadmin", False):
        return []
    if not week_start:
        today = timeutil.today()
        week_start = today - timedelta(days=today.weekday())
    week_end = week_start + timedelta(days=6)
    four_weeks_ago = week_start - timedelta(weeks=4)
    prev_week_end = week_start - timedelta(days=1)

    q = db.query(User).filter(User.is_active == True, User.status == UserStatus.active)
    if org:
        q = q.filter(User.organization_id == org)
    if department:
        q = q.filter(User.department == department)
    users = q.all()
    if not users:
        return []
    uids = [u.id for u in users]
    activa = Imputation.is_active.is_(True)

    def _suma(desde_, hasta_) -> dict:
        return dict(db.query(Imputation.user_id, func.sum(Imputation.hours)).filter(
            Imputation.user_id.in_(uids), activa, Imputation.date.between(desde_, hasta_),
        ).group_by(Imputation.user_id).all())

    semana = _suma(week_start, week_end)
    previas = _suma(four_weeks_ago, prev_week_end)
    proyectos = dict(db.query(Imputation.user_id, func.count(func.distinct(Imputation.project_id))).filter(
        Imputation.user_id.in_(uids), activa, Imputation.date >= week_start,
    ).group_by(Imputation.user_id).all())
    eficiencia = {r.user_id: r for r in db.query(
        Imputation.user_id,
        func.sum(Imputation.hours).label("real_h"),
        func.sum(Task.estimated_hours).label("est_h"),
    ).join(Task, Task.id == Imputation.task_id).filter(
        Imputation.user_id.in_(uids), activa,
        Task.status == TaskStatus.done,
        Task.estimated_hours > 0,
    ).group_by(Imputation.user_id).all()}

    result = []
    for user in users:
        hours_week = float(semana.get(user.id) or 0.0)
        estimada = False
        if hours_week == 0:
            hours_week = round(float(previas.get(user.id) or 0.0) / 4, 1)
            estimada = hours_week > 0
        capacity = capacidad_semanal(db, user)
        load_pct = round((hours_week / capacity) * 100, 1) if capacity else 0.0
        eff = eficiencia.get(user.id)
        efficiency = round(eff.est_h / eff.real_h, 2) if eff and eff.real_h and eff.est_h else 0.0
        result.append(ResourceLoadItem(
            user_id=user.id,
            user_name=user.full_name,
            department=user.department or "",
            load_pct=load_pct,
            hours_week=hours_week,
            active_projects=int(proyectos.get(user.id) or 0),
            efficiency=efficiency,
            estimated=estimada,
        ))

    return sorted(result, key=lambda x: x.load_pct, reverse=True)


# ── Profitability ──────────────────────────────────────────────────────────────

def get_profitability(
    date_from: Optional[date],
    date_to: Optional[date],
    db: Session,
    current_user: Optional[User] = None,
) -> list:
    """Rentabilidad por proyecto del panel.

    Auditoría 22-11-2026: (A25) sin empresa y sin ser superadmin, ninguna fila;
    (§7.2 / M8) las cifras son las del cálculo ÚNICO y en bloque
    (`margen_de_proyectos.margen_en_bloque`): personal convertido a la moneda de
    la empresa, gastos, subcontrata, licencias y equipos, ingreso por tarifas o
    hitos. Las mismas que rentabilidad, la evolución del margen, el EVM y el BI,
    con un número fijo de consultas sea cual sea el número de proyectos.
    """
    from app.services.margen_de_proyectos import margen_en_bloque
    org = _org_id(current_user)
    proj_q = db.query(Project).filter(
        Project.status.in_([ProjectStatus.active, ProjectStatus.closed])
    )
    if org:
        proj_q = proj_q.filter(Project.organization_id == org)
    elif current_user is not None and not getattr(current_user, "is_superadmin", False):
        return []
    projects = proj_q.options(lazyload(Project.phases)).all()
    cifras = margen_en_bloque(db, projects, date_from, date_to)

    result = []
    for p in projects:
        c = cifras[p.id]
        result.append({
            "project_id": p.id,
            "project_code": p.code,
            "project_name": p.name,
            "is_billable": p.is_billable,
            "budget_amount": p.budget_amount,
            "total_cost": c["total_cost"],
            "internal_cost": c["internal_cost"],
            "expenses_cost": c["expenses_cost"],
            "subcontract_cost": c["subcontract_cost"],
            "alm_cost": c["alm_cost"],
            "total_hours": c["hours"],
            "revenue": c["revenue"],
            "margin": c["margin"],
            "margin_pct": c["margin_pct"],
            "currency": c["currency"],
            "fx_warnings": c["fx_warnings"],
        })

    return sorted(result, key=lambda x: x["total_cost"], reverse=True)


# ── Team productivity ──────────────────────────────────────────────────────────

def get_team_productivity(
    date_from: Optional[date],
    date_to: Optional[date],
    department: Optional[str],
    db: Session,
    current_user: Optional[User] = None,
) -> dict:
    """Horas y tareas terminadas por persona EN EL PERIODO (auditoría 22-11-2026,
    M8: antes las tareas contaban de siempre y las horas incluían borradas; dos
    consultas por persona → dos agregadas)."""
    from datetime import datetime, time, timezone
    if not date_from:
        date_from = timeutil.today().replace(day=1)
    if not date_to:
        date_to = timeutil.today()

    org = _org_id(current_user)
    if org is None and current_user is not None and not getattr(current_user, "is_superadmin", False):
        return {"period_start": date_from, "period_end": date_to, "team_stats": []}
    q = db.query(User).filter(User.is_active == True)
    if org:
        q = q.filter(User.organization_id == org)
    if department:
        q = q.filter(User.department == department)
    users = q.all()
    uids = [u.id for u in users] or [""]

    horas = dict(db.query(Imputation.user_id, func.sum(Imputation.hours)).filter(
        Imputation.user_id.in_(uids), Imputation.is_active.is_(True),
        Imputation.date.between(date_from, date_to),
    ).group_by(Imputation.user_id).all())
    ini = datetime.combine(date_from, time.min, tzinfo=timezone.utc)
    fin = datetime.combine(date_to, time.max, tzinfo=timezone.utc)
    hechas = dict(db.query(Task.assignee_id, func.count(Task.id)).filter(
        Task.assignee_id.in_(uids), Task.status == TaskStatus.done,
        Task.completed_at.isnot(None), Task.completed_at >= ini, Task.completed_at <= fin,
    ).group_by(Task.assignee_id).all())

    result = [{
        "user_id": user.id,
        "user_name": user.full_name,
        "department": user.department,
        "job_title": user.job_title,
        "hours_logged": float(horas.get(user.id) or 0.0),
        "tasks_completed": int(hechas.get(user.id) or 0),
    } for user in users]

    return {"period_start": date_from, "period_end": date_to, "team_stats": result}
