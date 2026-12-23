"""Puntuacion de riesgo de proyecto (plazo, presupuesto, alcance, recursos) y su cache.

Parte de `app.services.cab_service` (auditoria 2026-11, #24): se partio por responsabilidad
sin cambiar el codigo. El paquete reexporta todos los nombres.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timezone
from types import SimpleNamespace
from sqlalchemy import case, func
from sqlalchemy.orm import Session
from app.core.config import settings
from app.models.project import Project
from app.models.resources import ChangeRequest
from app.models.task import Task
from app.models.pipeline import Risk
from app.models.cab import ProjectRiskScore
from app.core import timeutil
from app.core.codigos_de_error import ErrorConCodigo
from app.services.ml_features import carga_del_equipo_en_bloque, costes_reales
from app.services.settings_service import get_runtime_namespace
from app.services.textos_de_salida import texto


# ─── Project risk scoring ─────────────────────────────────────────────────────

_CLAVES_DE_RIESGO = {
    "RISK_WEIGHT_SCHEDULE": "float", "RISK_WEIGHT_BUDGET": "float",
    "RISK_WEIGHT_SCOPE": "float", "RISK_WEIGHT_RESOURCE": "float",
    "RISK_LEVEL_CRITICAL": "float", "RISK_LEVEL_HIGH": "float", "RISK_LEVEL_MEDIUM": "float",
    "RISK_SCHEDULE_FACTOR": "float", "RISK_BUDGET_WARN_PCT": "float",
    "RISK_BUDGET_WARN_FACTOR": "float", "RISK_BUDGET_OVER_FACTOR": "float",
    "RISK_POINTS_PER_OPEN_CR": "float", "RISK_POINTS_PER_HIGH_RISK": "float",
    "RISK_DELAY_FACTOR": "float", "RISK_DELAY_MAX_PCT": "float", "RISK_DELAY_PCT_PER_WEEK": "float",
    "RISK_CACHE_MINUTES": "int", "RISK_HISTORY_POINTS": "int",
}


def _ajustes_de_riesgo(db: Session, org_id=None) -> SimpleNamespace:
    """Pesos y umbrales de la puntuacion (Admin → Ajustes → risk; si no, `.env`).

    Revision 2026-11: estaban escritos en las funciones de abajo. Se leen una
    vez por calculo, no una por regla.
    """
    leidos = get_runtime_namespace(db, _CLAVES_DE_RIESGO, org_id)
    return SimpleNamespace(**{
        k: (getattr(leidos, k, None) if getattr(leidos, k, None) is not None else getattr(settings, k))
        for k in _CLAVES_DE_RIESGO})


@dataclass
class DatosDeRiesgo:
    """Lo que la puntuación lee de cada proyecto, por proyecto, cargado de una vez para una lista."""

    tareas: dict        # {pid: (total, terminadas)}
    costes: dict        # {pid: coste interno real}
    cambios: dict       # {pid: peticiones de cambio abiertas}
    riesgos: dict       # {pid: riesgos vivos de probabilidad alta}
    cargas: dict        # {pid: `carga_del_equipo`}
    ajustes: dict       # {empresa: pesos y umbrales}


def datos_de_riesgo(db: Session, proyectos: list, today: date | None = None) -> DatosDeRiesgo:
    """15-12-2026: un número FIJO de consultas para uno o cien proyectos. La lista de riesgos puntuaba proyecto a
    proyecto: 880 consultas y 6,4 s con los 113 de la demo."""
    ids = [p.id for p in proyectos]
    tareas = {pid: (total, int(hechas or 0)) for pid, total, hechas in db.query(
        Task.project_id, func.count(Task.id), func.sum(case((Task.status == "done", 1), else_=0)))
        .filter(Task.project_id.in_(ids)).group_by(Task.project_id)}
    cambios = {pid: n for pid, n in db.query(ChangeRequest.project_id, func.count(ChangeRequest.id)).filter(
        ChangeRequest.project_id.in_(ids), ChangeRequest.status.in_(["submitted", "under_review"]))
        .group_by(ChangeRequest.project_id)}
    riesgos = {pid: n for pid, n in db.query(Risk.project_id, func.count(Risk.id)).filter(
        Risk.project_id.in_(ids), Risk.status.in_(["identified", "analyzing", "mitigating", "monitoring"]),
        Risk.probability.in_(["high", "very_high"])).group_by(Risk.project_id)}
    return DatosDeRiesgo(
        tareas=tareas, costes=costes_reales(db, ids), cambios=cambios, riesgos=riesgos,
        cargas=carga_del_equipo_en_bloque(db, proyectos, today or timeutil.today()),
        ajustes={org: _ajustes_de_riesgo(db, org) for org in {p.organization_id for p in proyectos}})


def _risk_schedule(project: Project, today: date, datos: DatosDeRiesgo, aj) -> float:
    """Compute schedule risk component (0-100)."""
    if not (project.start_date and project.end_date_planned):
        return 0.0
    total_days = (project.end_date_planned - project.start_date).days
    elapsed_days = (today - project.start_date).days
    if total_days <= 0:
        return 0.0
    time_pct = elapsed_days / total_days * 100
    total_tasks, done_tasks = datos.tareas.get(project.id, (1, 0))
    completion_pct = done_tasks / total_tasks * 100
    behind_pct = max(time_pct - completion_pct, 0)
    return min(behind_pct * aj.RISK_SCHEDULE_FACTOR, 100)


def _risk_budget(project: Project, datos: DatosDeRiesgo, aj) -> float:
    """Compute budget risk component (0-100)."""
    if not (project.budget_amount and project.budget_amount > 0):
        return 0.0
    # Coste interno real (antes horas × 80 €/h escrito aqui).
    budget_pct = datos.costes.get(project.id, 0.0) / project.budget_amount * 100
    if budget_pct > 100:
        return min((budget_pct - 100) * aj.RISK_BUDGET_OVER_FACTOR, 100)
    if budget_pct > aj.RISK_BUDGET_WARN_PCT:
        return min((budget_pct - aj.RISK_BUDGET_WARN_PCT) * aj.RISK_BUDGET_WARN_FACTOR, 100)
    return 0.0


def _risk_scope(project: Project, datos: DatosDeRiesgo, aj) -> float:
    """Compute scope risk (open CRs)."""
    return min(datos.cambios.get(project.id, 0) * aj.RISK_POINTS_PER_OPEN_CR, 100)


def _risk_resource(project: Project, datos: DatosDeRiesgo, aj) -> float:
    """Compute resource risk (open high-priority risks)."""
    return min(datos.riesgos.get(project.id, 0) * aj.RISK_POINTS_PER_HIGH_RISK, 100)


def _risk_recommendation(level: str) -> str:
    """Recomendación para un nivel de riesgo, del catálogo en el idioma de la petición (30-11-2026)."""
    return texto(f"riesgo.recomendacion.{level if level in ('critical', 'high', 'medium') else 'low'}")


def compute_risk_score(db: Session, project: Project, datos: DatosDeRiesgo | None = None) -> dict:
    """Rule-based risk scoring. Returns score components and overall risk level.

    `datos` (de `datos_de_riesgo`): para puntuar una lista sin consultas por proyecto."""
    today = timeutil.today()
    datos = datos or datos_de_riesgo(db, [project], today)
    aj = datos.ajustes[project.organization_id]
    score = {
        "schedule_risk": round(_risk_schedule(project, today, datos, aj), 1),
        "budget_risk": round(_risk_budget(project, datos, aj), 1),
        "scope_risk": _risk_scope(project, datos, aj),
        "resource_risk": _risk_resource(project, datos, aj),
        # Antes siempre 0: quienes imputan al proyecto y pasan de su capacidad.
        "overloaded_members": datos.cargas[project.id]["overloaded_members"],
    }

    overall = (
        score["schedule_risk"] * aj.RISK_WEIGHT_SCHEDULE +
        score["budget_risk"] * aj.RISK_WEIGHT_BUDGET +
        score["scope_risk"] * aj.RISK_WEIGHT_SCOPE +
        score["resource_risk"] * aj.RISK_WEIGHT_RESOURCE
    )
    score["overall_score"] = round(overall, 1)

    level = ("critical" if overall >= aj.RISK_LEVEL_CRITICAL else "high" if overall >= aj.RISK_LEVEL_HIGH
             else "medium" if overall >= aj.RISK_LEVEL_MEDIUM else "low")
    score["level"] = level

    delay_prob = min(overall * aj.RISK_DELAY_FACTOR, aj.RISK_DELAY_MAX_PCT)
    por_semana = aj.RISK_DELAY_PCT_PER_WEEK or 1
    score["delay_probability_pct"] = round(delay_prob, 1)
    score["predicted_delay_weeks"] = round(delay_prob / por_semana, 1) if delay_prob > por_semana else None
    score["recommendation"] = _risk_recommendation(level)

    return score


# ─── Risk scores ──────────────────────────────────────────────────────────────

# D-32 (01-12-2026): la fila de `project_risk_scores` la escribe y la lee la fuente única
# (`app.services.riesgo_de_proyecto.guardar` / `de_fila`).


def _is_risk_cache_fresh(cached, ttl_minutes: int = 60) -> bool:
    """Return True if the cached risk score is younger than ttl_minutes."""
    if not (cached and cached.computed_at):
        return False
    computed_at = cached.computed_at
    if computed_at.tzinfo is None:
        computed_at = computed_at.replace(tzinfo=timezone.utc)
    age_minutes = (datetime.now(timezone.utc) - computed_at).total_seconds() / 60
    return age_minutes < ttl_minutes


def get_risk_scores(refresh: bool, db: Session) -> dict:
    """D-32 (01-12-2026): la lista sale de la fuente única (`riesgo_de_proyecto.vigente`), con los dos
    componentes (estado actual y previsión) y el semáforo único `nivel`."""
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.riesgo_de_proyecto import vigentes
    projects = db.query(Project).filter(
        Project.status.in_(["active", "planning"])
    ).all()
    riesgos = vigentes(db, projects, refrescar=refresh, confirmar=False)
    results = []
    for project in projects:
        if isinstance(riesgos[project.id], Exception):
            raise riesgos[project.id]
        results.append({
            "project_id": project.id,
            "project_name": project.name,
            "project_code": project.code,
            **riesgos[project.id],
        })
    db.commit()
    results.sort(key=lambda x: -(x.get("overall_score") or 0))
    return {
        "projects": results,
        "summary": {
            "critical": sum(1 for r in results if (r.get("nivel") or r.get("level")) == "critical"),
            "high": sum(1 for r in results if (r.get("nivel") or r.get("level")) == "high"),
            "medium": sum(1 for r in results if (r.get("nivel") or r.get("level")) == "medium"),
            "low": sum(1 for r in results if (r.get("nivel") or r.get("level")) == "low"),
        }
    }


def get_project_risk_score(project_id: str, db: Session) -> dict:
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.riesgo_de_proyecto import calcular
    from app.services.riesgo_de_proyecto import guardar  # import tardío: ídem
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise ErrorConCodigo("no_encontrado", detail="Proyecto no encontrado", que="proyecto")
    # D-32 (01-12-2026): los dos componentes y el semáforo único de la fuente común.
    score_data = calcular(db, project)
    aj = _ajustes_de_riesgo(db, project.organization_id)
    previas = db.query(ProjectRiskScore).filter(
        ProjectRiskScore.project_id == project_id,
    ).order_by(ProjectRiskScore.computed_at.desc()).limit(max(1, aj.RISK_HISTORY_POINTS)).all()
    # Antes cada apertura del detalle insertaba una fila. Ahora solo si la
    # puntuacion cambia o la ultima ya ha caducado: el historial es de cambios.
    ultima = previas[0] if previas else None
    if not (ultima and ultima.overall_score == score_data["overall_score"]
            and ultima.nivel == score_data["nivel"]
            and _is_risk_cache_fresh(ultima, aj.RISK_CACHE_MINUTES)):
        guardar(db, project, score_data)
        db.commit()
    historial = [{"computed_at": str(r.computed_at)[:16], "overall_score": r.overall_score, "level": r.level,
                  "nivel": r.nivel or r.level}
                 for r in reversed(previas)]
    return {
        "project_id": project_id,
        "project_name": project.name,
        "project_code": project.code,
        "client_name": project.client_name,
        **score_data,
        "history": historial,
    }
