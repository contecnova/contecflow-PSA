"""
ml_features.py — Feature engineering for project overrun prediction.

Feature vector (FEATURE_COLUMNS order must match ml_trainer.py):
  0  cpi                    — earned value / actual cost (>1 = under budget)
  1  spi                    — earned value / planned value (>1 = ahead)
  2  budget_used_pct        — actual cost / budget * 100
  3  elapsed_pct            — days elapsed / planned duration * 100
  4  task_completion_pct    — done tasks / total tasks * 100
  5  overdue_ratio          — overdue tasks / total tasks
  6  team_size              — number of assigned users
  7  budget_log             — log1p(budget_amount) — compressed budget scale
  8  duration_days          — planned duration in days (clamped 1–3650)

Label for training (binary):
  did_overrun = 1 if actual_cost > budget * 1.10  OR  end_date_real > end_date_planned
"""
from __future__ import annotations

import math
from datetime import date
from typing import Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.services.settings_service import por_empresa as _pe
from app.models.task import ESTADOS_DE_TAREA_TERMINADOS
from app.models.imputation import Imputation
from app.models.project import Project, ProjectStatus
from app.models.task import Task
from app.core import timeutil
from app.models.user import User
from app.services.evm_service import PESO_DE_PROGRESO_POR_ESTADO as peso
from datetime import timedelta

#: Un proyecto «se pasa» si su coste real supera el presupuesto por este factor
#: (ronda 2 auditoria 2026-11-22, §6 Umbrales: era `1.10` escrito en la regla;
#: ajuste `ML_FACTOR_DE_SOBRECOSTE`). Cambiarlo cambia las etiquetas: reentrenar.
def factor_de_sobrecoste() -> float:
    from app.core.config import settings
    return float(getattr(settings, "ML_FACTOR_DE_SOBRECOSTE", 1.10) or 1.10)

FEATURE_COLUMNS = [
    "cpi", "spi", "budget_used_pct", "elapsed_pct",
    "task_completion_pct", "overdue_ratio", "team_size",
    "budget_log", "duration_days",
]
MIN_TRAINING_SAMPLES = 5


def extract_project_features(db: Session, project_id: str, reference_date: Optional[date] = None) -> Optional[dict]:
    """
    Compute feature dict for a single project.
    Returns None if insufficient data (no tasks, no budget).

    PENDIENTE 78 (13-12-2026): es `features_en_bloque` con un proyecto (el mismo cálculo para uno y para cien).
    """
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        return None
    return features_en_bloque(db, [project], reference_date).get(project_id)


def _tareas_por_proyecto(db: Session, ids: list, today) -> dict:
    """``{pid: (total, terminadas, vencidas, avance ponderado %)}`` con UNA consulta agregada.

    Antes, por proyecto, todas sus tareas como objetos (y con ellas sus imputaciones y comentarios, que se cargan
    con `selectin`), dos veces. Vencida: con fecha anterior a `today` y sin terminar. El avance pondera cada estado
    como `evm_service.progresos_por_tareas` (`PESO_DE_PROGRESO_POR_ESTADO`).
    """

    vencida = Task.due_date < today
    filas = db.query(Task.project_id, Task.status, vencida, func.count(Task.id)).filter(
        Task.project_id.in_(ids)).group_by(Task.project_id, Task.status, vencida).all()
    acumulado: dict = {}
    for pid, estado, es_vencida, n in filas:
        total, hechas, vencidas, ponderado = acumulado.get(pid, (0, 0, 0, 0.0))
        terminada = estado in ESTADOS_DE_TAREA_TERMINADOS
        acumulado[pid] = (total + n, hechas + (n if terminada else 0),
                          vencidas + (n if es_vencida and not terminada else 0),
                          ponderado + peso.get(estado, 0.0) * n)
    return {pid: (t, h, v, (p / t) * 100) for pid, (t, h, v, p) in acumulado.items()}


def features_en_bloque(db: Session, proyectos: list, reference_date: Optional[date] = None) -> dict:
    """``{project_id: features o None}`` de varios proyectos con un número FIJO de consultas.

    PENDIENTE 78 (13-12-2026, rendimiento con la demo de 10 años): la insignia de riesgo de la lista de proyectos
    pedía cada proyecto por separado y cada uno costaba ~27 consultas y ~210 ms (sus tareas enteras dos veces, sus
    imputaciones enteras dos veces). Ahora: tareas agregadas (1) y coste real con el equipo (2-3), para todos.
    """
    if not proyectos:
        return {}
    today = reference_date or timeutil.today()
    ids = [p.id for p in proyectos]
    # import tardío: ciclo con app.services.ai_modules._base
    from app.services.ai_modules._base import _costes_internos_sumados
    tareas = _tareas_por_proyecto(db, ids, today)
    costes = _costes_internos_sumados(db, ids)
    return {p.id: _features(p, today, tareas.get(p.id), costes[p.id]["cost_eur"], costes[p.id]["personas"])
            for p in proyectos}


def _features(project, today, tareas: Optional[tuple], actual_cost: float, equipo: int) -> Optional[dict]:
    """Las features de un proyecto a partir de sus cifras ya agregadas (None sin tareas)."""
    if not tareas:
        return None
    total_tasks, done_tasks, overdue_tasks, avance = tareas

    task_completion_pct = done_tasks / total_tasks * 100
    overdue_ratio       = overdue_tasks / total_tasks

    budget = float(project.budget_amount or 0)
    # actual_cost en EUROS, imputacion a imputacion (ver `coste_real`). Antes,
    # si alguna traia `cost_amount`, se ignoraban las que no lo traian.
    budget_used_pct = (actual_cost / budget * 100) if budget > 0 else 0

    start = project.start_date
    end   = project.end_date_planned
    if start and end and end > start:
        total_days   = max((end - start).days, 1)
        elapsed_days = min((today - start).days, total_days)
        elapsed_pct  = elapsed_days / total_days * 100
        duration_days = float(total_days)
    else:
        elapsed_pct   = task_completion_pct
        duration_days = 90.0

    duration_days = max(1.0, min(duration_days, 3650.0))

    # Auditoria 2026-11: el valor ganado contaba solo tareas terminadas, asi
    # que un proyecto recien empezado (nada en «done») daba CPI 0 y SPI 0 y
    # salia «critico». Ahora el avance pondera cada estado, igual que la
    # rentabilidad y el EVM (`evm_service.progresos_por_tareas`).
    ev = budget * avance / 100 if budget > 0 else 0
    pv = budget * elapsed_pct / 100 if budget > 0 else 0
    ac = actual_cost

    cpi = ev / ac if ac > 0 else 1.0
    spi = ev / pv if pv > 0 else 1.0

    return {
        "project_id":             project.id,
        "cpi":                    round(min(cpi,  5.0), 4),
        "spi":                    round(min(spi,  5.0), 4),
        "budget_used_pct":        round(min(budget_used_pct, 200.0), 2),
        "elapsed_pct":            round(elapsed_pct, 2),
        "task_completion_pct":    round(task_completion_pct, 2),
        "overdue_ratio":          round(overdue_ratio, 4),
        # Team size: distinct users with imputations on this project
        "team_size":              float(equipo or 0),
        "budget_log":             round(math.log1p(budget), 4),
        "duration_days":          duration_days,
    }


def feature_vector(features: dict) -> list:
    """Convert feature dict to ordered list matching FEATURE_COLUMNS."""
    return [features[col] for col in FEATURE_COLUMNS]


def extract_training_dataset(db: Session, organization_id: Optional[str] = None):
    """
    Build (X, y) training data from completed projects.
    Returns (X: list[list[float]], y: list[int], project_ids: list[str])
    """
    q = db.query(Project).filter(Project.status == ProjectStatus.completed)
    if organization_id:
        q = q.filter(Project.organization_id == organization_id)
    completed = q.all()

    X, y, ids = [], [], []
    for proj in completed:
        # Use the real end date as reference to get final EVM snapshot
        ref = proj.end_date_real or proj.end_date_planned or timeutil.today()
        features = extract_project_features(db, proj.id, reference_date=ref)
        if features is None:
            continue

        # Label: overrun if actual cost > 110% of budget OR finished late.
        # Revision 2026-11: sin `cost_amount` se sumaban HORAS y se comparaban
        # con un presupuesto en euros. Ahora es el coste en euros de siempre.
        budget = proj.budget_amount or 0
        actual_cost = coste_real(db, proj.id)
        cost_overrun = (budget > 0) and (actual_cost > budget * factor_de_sobrecoste())
        late = (
            proj.end_date_real is not None
            and proj.end_date_planned is not None
            and proj.end_date_real > proj.end_date_planned
        )
        label = 1 if (cost_overrun or late) else 0

        X.append(feature_vector(features))
        y.append(label)
        ids.append(proj.id)

    return X, y, ids


def coste_real(db: Session, project_id: str) -> float:
    """Coste interno en euros: el mismo calculo que Oracle y la rentabilidad.

    `cost_amount` de cada imputacion, si no las horas por el perfil de coste de
    la persona en esa fecha, y como ultimo recurso la tarifa de respaldo.
    """
    return costes_reales(db, [project_id]).get(project_id, 0.0)


def costes_reales(db: Session, project_ids: list) -> dict:
    """``{pid: coste interno en euros}`` de varios proyectos (ver `_base._costes_internos_sumados`)."""
    # import tardío: ciclo con app.services.ai_modules._base
    from app.services.ai_modules._base import _costes_internos_sumados
    return {pid: c["cost_eur"] for pid, c in _costes_internos_sumados(db, project_ids).items()}


def carga_del_equipo(db: Session, project_id: str, hasta: Optional[date] = None,
                     semanas: int = 4) -> dict:
    """Carga real de quienes trabajan en el proyecto, en sus ultimas semanas.

    El equipo son las personas que han imputado al proyecto en ese periodo; su
    carga son TODAS sus horas (este y otros proyectos) frente a su capacidad.
    Antes se usaba un 85 % fijo y la regla «equipo sobrecargado» no podia saltar.
    Devuelve `{"load_pct", "overloaded_members", "team_size"}`; sin nadie
    imputando, `load_pct` es None (no hay de donde medir).
    """
    proyecto = db.get(Project, project_id)
    if proyecto is None:
        return dict(_SIN_CARGA)
    return carga_del_equipo_en_bloque(db, [proyecto], hasta, semanas)[project_id]


_SIN_CARGA = {"load_pct": None, "overloaded_members": 0, "team_size": 0}


def carga_del_equipo_en_bloque(db: Session, proyectos: list, hasta: Optional[date] = None,
                               semanas: int = 4) -> dict:
    """``{pid: carga}`` (ver `carga_del_equipo`) de varios proyectos con tres consultas en total.

    PENDIENTE 78 (13-12-2026): antes eran cuatro consultas por proyecto (equipo, horas, capacidad y ajuste).
    """

    hasta = hasta or timeutil.today()
    desde = hasta - timedelta(weeks=semanas)
    ids = [p.id for p in proyectos]
    if not ids:
        return {}
    en_periodo = (Imputation.date > desde, Imputation.date <= hasta)
    equipos: dict = {}
    for pid, uid in db.query(Imputation.project_id, Imputation.user_id).filter(
            Imputation.project_id.in_(ids), *en_periodo).distinct().all():
        if uid:
            equipos.setdefault(pid, []).append(uid)
    todos = sorted({u for miembros in equipos.values() for u in miembros})
    horas = dict(db.query(Imputation.user_id, func.sum(Imputation.hours)).filter(
        Imputation.user_id.in_(todos), *en_periodo).group_by(Imputation.user_id).all()) if todos else {}
    capacidad = dict(db.query(User.id, User.weekly_capacity_hours).filter(User.id.in_(todos)).all()) if todos else {}
    por_empresa: dict = {}
    salida = {}
    for proyecto in proyectos:
        equipo = equipos.get(proyecto.id)
        if not equipo:
            salida[proyecto.id] = dict(_SIN_CARGA)
            continue
        org = proyecto.organization_id
        if org not in por_empresa:
            por_empresa[org] = _pe.capacidad_semanal_de_empresa(db, registro=proyecto)  # 18-11-2026
        salida[proyecto.id] = _carga(equipo, horas, capacidad, por_empresa[org], semanas)
    return salida


def _carga(equipo: list, horas: dict, capacidad: dict, por_defecto: float, semanas: int) -> dict:
    """La carga de un equipo con sus horas y capacidades ya leídas."""
    total_h, total_cap, sobrecargados = 0.0, 0.0, 0
    for uid in equipo:
        cap = float(capacidad.get(uid) or por_defecto) * semanas
        h = float(horas.get(uid) or 0)
        total_h += h
        total_cap += cap
        if cap > 0 and h > cap:
            sobrecargados += 1
    return {"load_pct": round(total_h / total_cap * 100, 1) if total_cap else None,
            "overloaded_members": sobrecargados, "team_size": len(equipo)}
