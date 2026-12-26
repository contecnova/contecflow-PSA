"""
Costs metrics: cost_by_project, cost_by_person, cost_by_month, budget_consumption,
cost_vs_budget, margin_by_project, margin_evolution, revenue_by_client.

CRITICAL: margin_by_project debe usar GROUP BY + JOIN para evitar N+1.
"""
from collections import defaultdict
from datetime import date, timedelta
from typing import Optional
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.db.resumen_de_imputaciones import mes_de, mes_siguiente
from app.models.imputation import Imputation
from app.models.project import Project
from app.models.user import User
from ._registro import register_metric
from app.models.clients import Client
from app.core.umbrales import SALUD, tono_de
from app.services.rotulos import etiqueta_de_mes


def _month_label(d) -> str:
    """El mes en el idioma de la petición (01-12-2026: antes abreviaturas castellanas fijas)."""
    return etiqueta_de_mes(d)


def _proyectos(db: Session, ids: Optional[list[str]]) -> list:
    q = db.query(Project)
    return (q.filter(Project.id.in_(ids)) if ids is not None else q).all()


@register_metric("cost_by_project")
def metric_cost_by_project(
    db: Session,
    d_from: date,
    d_to: date,
    top_n: int,
    project_id: Optional[str] = None,
    user_id: Optional[str] = None,
    project_ids: Optional[list[str]] = None,
    **kwargs
) -> tuple[list[dict], dict]:
    """Coste interno acumulado por proyecto en rango de fechas."""
    q = db.query(
        Project.name,
        Project.code,
        func.sum(Imputation.cost_amount).label("value")
    ).join(
        Imputation,
        Imputation.project_id == Project.id,
    ).filter(Imputation.date.between(d_from, d_to))

    if project_ids is not None:
        q = q.filter(Project.id.in_(project_ids))

    rows = [
        {"label": f"{r.code} {r.name}", "value": round(r.value or 0, 2)}
        for r in q.group_by(Project.name, Project.code)
        .order_by(func.sum(Imputation.cost_amount).desc())
        .limit(top_n)
        .all()
    ]
    return rows, {}


@register_metric("cost_by_person")
def metric_cost_by_person(
    db: Session,
    d_from: date,
    d_to: date,
    top_n: int,
    project_id: Optional[str] = None,
    user_id: Optional[str] = None,
    project_ids: Optional[list[str]] = None,
    **kwargs
) -> tuple[list[dict], dict]:
    """Coste acumulado por persona."""
    q = db.query(
        User.full_name,
        func.sum(Imputation.cost_amount).label("value")
    ).join(
        Imputation,
        Imputation.user_id == User.id
    ).filter(Imputation.date.between(d_from, d_to))

    if project_ids is not None:
        q = q.filter(Imputation.project_id.in_(project_ids))

    if project_id:
        q = q.filter(Imputation.project_id == project_id)

    rows = [
        {"label": r.full_name, "value": round(r.value or 0, 2)}
        for r in q.group_by(User.full_name)
        .order_by(func.sum(Imputation.cost_amount).desc())
        .limit(top_n)
        .all()
    ]
    return rows, {}


@register_metric("cost_by_month")
def metric_cost_by_month(
    db: Session,
    d_from: date,
    d_to: date,
    top_n: int,
    project_id: Optional[str] = None,
    user_id: Optional[str] = None,
    project_ids: Optional[list[str]] = None,
    **kwargs
) -> tuple[list[dict], dict]:
    """Evolución mensual de costes."""
    q = db.query(
        func.date_trunc('month', Imputation.date).label('month_start'),
        func.sum(Imputation.cost_amount).label('value')
    ).filter(Imputation.date.between(d_from, d_to))

    if project_ids is not None:
        q = q.filter(Imputation.project_id.in_(project_ids))

    if project_id:
        q = q.filter(Imputation.project_id == project_id)

    q = q.group_by(func.date_trunc('month', Imputation.date)).order_by(func.date_trunc('month', Imputation.date))
    rows = [
        {"label": _month_label(r.month_start), "value": round(r.value or 0, 2)}
        for r in q.all()
    ]
    return rows, {}


@register_metric("budget_consumption")
def metric_budget_consumption(
    db: Session,
    d_from: date,
    d_to: date,
    top_n: int,
    project_id: Optional[str] = None,
    user_id: Optional[str] = None,
    project_ids: Optional[list[str]] = None,
    **kwargs
) -> tuple[list[dict], dict]:
    """Porcentaje de presupuesto consumido por proyecto."""
    # Optimized: Get all project costs in one query via GROUP BY
    project_costs_q = db.query(
        Imputation.project_id,
        func.sum(Imputation.cost_amount).label("total_cost")
    ).filter(
        Imputation.date.between(d_from, d_to)
    )
    if project_ids is not None:
        project_costs_q = project_costs_q.filter(Imputation.project_id.in_(project_ids))
    project_costs = project_costs_q.group_by(Imputation.project_id).all()

    cost_by_project = {pc.project_id: pc.total_cost or 0 for pc in project_costs}

    projects = db.query(Project).filter(
        Project.budget_amount.isnot(None),
        Project.budget_amount > 0
    )
    if project_ids is not None:
        projects = projects.filter(Project.id.in_(project_ids))
    projects = projects.limit(top_n).all()

    rows = []
    for p in projects:
        cost = cost_by_project.get(p.id, 0)
        pct = round(cost / p.budget_amount * 100, 1) if p.budget_amount > 0 else 0
        rows.append({
            "label": p.code,
            "value": pct,
            "cost": round(cost, 0),
            "budget": p.budget_amount,
            # 19-11-2026: UMBRAL_PRESUPUESTO_* de la empresa (antes 100/85 fijos).
            "status": SALUD[tono_de("presupuesto", pct, db, registro=p)]
        })

    rows.sort(key=lambda x: x["value"], reverse=True)
    return rows, {}


@register_metric("cost_vs_budget")
def metric_cost_vs_budget(
    db: Session,
    d_from: date,
    d_to: date,
    top_n: int,
    project_id: Optional[str] = None,
    user_id: Optional[str] = None,
    project_ids: Optional[list[str]] = None,
    **kwargs
) -> tuple[list[dict], dict]:
    """Comparativa coste vs presupuesto."""
    # Optimized: single query with GROUP BY
    project_costs_q = db.query(
        Imputation.project_id,
        func.sum(Imputation.cost_amount).label("total_cost")
    )
    if project_ids is not None:
        project_costs_q = project_costs_q.filter(Imputation.project_id.in_(project_ids))
    project_costs = project_costs_q.group_by(Imputation.project_id).all()

    cost_by_project = {pc.project_id: pc.total_cost or 0 for pc in project_costs}

    projects = db.query(Project).filter(
        Project.budget_amount.isnot(None)
    )
    if project_ids is not None:
        projects = projects.filter(Project.id.in_(project_ids))
    projects = projects.limit(top_n).all()

    rows = []
    for p in projects:
        cost = cost_by_project.get(p.id, 0)
        rows.append({
            "label": p.code,
            "budget": p.budget_amount or 0,
            "cost": round(cost, 0),
            "value": round(cost, 0)
        })

    rows.sort(key=lambda x: x["cost"], reverse=True)
    return rows, {}


@register_metric("margin_by_project")
def metric_margin_by_project(
    db: Session,
    d_from: date,
    d_to: date,
    top_n: int,
    project_id: Optional[str] = None,
    user_id: Optional[str] = None,
    project_ids: Optional[list[str]] = None,
    **kwargs
) -> tuple[list[dict], dict]:
    """Margen por proyecto: (ingreso − coste) / ingreso.

    Auditoría 22-11-2026 (§7.2): el cálculo ÚNICO y en bloque
    (`margen_de_proyectos.margen_en_bloque`), el mismo que rentabilidad, el
    panel, la evolución del margen y el EVM. Antes era horas × `billing_rate`
    contra `cost_amount` sin convertir, sin gastos, subcontrata ni ALM.
    """
    # import tardío: los tests sustituyen `margen_en_bloque`
    from app.services.margen_de_proyectos import margen_en_bloque
    q = db.query(Project)
    if project_ids is not None:
        q = q.filter(Project.id.in_(project_ids))
    if project_id:
        q = q.filter(Project.id == project_id)
    proyectos = q.all()
    cifras = margen_en_bloque(db, proyectos, d_from, d_to)
    rows = []
    for p in proyectos:
        c = cifras[p.id]
        if c["revenue"] <= 0:
            continue
        rows.append({
            "label": f"{p.code}",
            "revenue": round(c["revenue"], 0),
            "cost": round(c["total_cost"], 0),
            "margin": c["margin_pct"],
            "value": c["margin_pct"],
        })
    rows.sort(key=lambda x: x["value"], reverse=True)
    return rows[:top_n], {"fx_warnings": next(iter(cifras.values()))["fx_warnings"] if cifras else []}


@register_metric("margin_evolution")
def metric_margin_evolution(
    db: Session,
    d_from: date,
    d_to: date,
    top_n: int,
    project_id: Optional[str] = None,
    user_id: Optional[str] = None,
    project_ids: Optional[list[str]] = None,
    **kwargs
) -> tuple[list[dict], dict]:
    """Evolución mensual del margen, con el cálculo único (`margen_de_proyectos`; PENDIENTE 173: era horas × tarifa)."""
    from app.services.margen_de_proyectos import CAMPOS, cerrar, cifras_por_tramo
    proyectos = _proyectos(db, project_ids)
    meses, dia = [], d_from
    while dia <= d_to:
        siguiente = mes_siguiente(dia)
        meses.append((mes_de(dia), dia, min(d_to, siguiente - timedelta(days=1))))
        dia = siguiente
    datos, _, _ = cifras_por_tramo(db, proyectos, d_from, d_to, clave=mes_de, tramos=meses, por_meses=True)
    rows = []
    for mes, _, _ in meses:
        c = cerrar({k: sum(datos[p.id][mes][k] for p in proyectos) for k in CAMPOS})
        if not (c["revenue"] or c["total_cost"]):
            continue
        rows.append({"label": _month_label(mes), "revenue": round(c["revenue"], 0), "cost": round(c["total_cost"], 0),
                     "margin": c["margin_pct"] or 0, "value": c["margin_pct"] or 0})
    return rows, {}


@register_metric("revenue_by_client")
def metric_revenue_by_client(
    db: Session,
    d_from: date,
    d_to: date,
    top_n: int,
    project_id: Optional[str] = None,
    user_id: Optional[str] = None,
    project_ids: Optional[list[str]] = None,
    **kwargs
) -> tuple[list[dict], dict]:
    """Ingresos por cliente, con el cálculo único (`margen_de_proyectos`; PENDIENTE 173: era horas × tarifa)."""
    from app.services.margen_de_proyectos import margen_en_bloque
    proyectos = [p for p in _proyectos(db, project_ids) if p.client_id]
    cifras = margen_en_bloque(db, proyectos, d_from, d_to)
    por_cliente: dict = defaultdict(float)
    for p in proyectos:
        por_cliente[p.client_id] += cifras[p.id]["revenue"]
    nombres = dict(db.query(Client.id, Client.name).filter(Client.id.in_(list(por_cliente))).all())
    filas = sorted(((c, v) for c, v in por_cliente.items() if v > 0), key=lambda f: f[1], reverse=True)[:top_n]
    return [{"label": nombres.get(c, "—"), "value": round(v, 0)} for c, v in filas], {}
