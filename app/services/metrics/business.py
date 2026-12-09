"""Business metrics: pipeline_by_stage, pipeline_evolution, contracts_by_status,
win_rate_evolution, change_requests_status."""
from datetime import date
from typing import Optional
from sqlalchemy import func
from sqlalchemy.orm import Session

from ._registro import metrica_fallida, register_metric
from app.models.resources import ChangeRequest
from app.services.rotulos import Rotulos

# 01-12-2026 (cierre del 12d): eran tres diccionarios en castellano fijo; ahora el rótulo de cada
# código sale del catálogo (`etiqueta.*`, `cr.estado.*`) en el idioma de quien pide el informe.
STAGE_LABELS = Rotulos("etiqueta.oportunidad_etapa",
                       ("lead", "qualification", "proposal", "negotiation", "won", "lost", "cancelled"))
CONTRACT_STATUS_LABELS = Rotulos("etiqueta.contrato_estado", ("draft", "active", "expired", "completed", "cancelled"))
CR_STATUS_LABELS = Rotulos("cr.estado", ("draft", "submitted", "under_review", "approved", "rejected", "implemented"))


@register_metric("pipeline_by_stage")
def metric_pipeline_by_stage(
    db: Session,
    d_from: date,
    d_to: date,
    top_n: int,
    project_id: Optional[str] = None,
    user_id: Optional[str] = None,
    project_ids: Optional[list[str]] = None,
    **kwargs
) -> tuple[list[dict], dict]:
    """Pipeline por etapa comercial: valor ponderado por probabilidad."""
    try:
        from app.models.pipeline import Opportunity

        q = db.query(
            Opportunity.stage,
            func.count(Opportunity.id).label("count"),
            func.sum(Opportunity.expected_revenue).label("revenue"),
            func.avg(Opportunity.probability).label("avg_prob")
        ).group_by(Opportunity.stage)

        rows = []
        for r in q.all():
            weighted = (r.revenue or 0) * (r.avg_prob or 0) / 100
            rows.append({
                "label": STAGE_LABELS.get(r.stage, r.stage),
                "count": r.count,
                "revenue": round(r.revenue or 0, 0),
                "weighted": round(weighted, 0),
                "value": round(weighted, 0)
            })
    except Exception as exc:
        metrica_fallida(exc)

    return rows, {}


@register_metric("pipeline_evolution")
def metric_pipeline_evolution(
    db: Session,
    d_from: date,
    d_to: date,
    top_n: int,
    project_id: Optional[str] = None,
    user_id: Optional[str] = None,
    project_ids: Optional[list[str]] = None,
    **kwargs
) -> tuple[list[dict], dict]:
    """Evolución mensual del valor del pipeline."""
    try:
        from app.models.pipeline import ETAPA_CANCELADA, ETAPA_PERDIDA, Opportunity, etapa_de

        monthly = {}
        for opp in db.query(Opportunity).filter(Opportunity.created_at >= d_from).all():
            k = str(opp.created_at)[:7] if opp.created_at else "unknown"
            if k not in monthly:
                monthly[k] = 0
            # Auditoria 04b M9: perdidas y canceladas no aportan valor ponderado
            # aunque conserven una probabilidad manual.
            if etapa_de(opp.stage) in (ETAPA_PERDIDA, ETAPA_CANCELADA):
                continue
            weighted = (opp.expected_revenue or 0) * (opp.probability or 0) / 100
            monthly[k] += weighted

        rows = [
            {"label": k, "value": round(v, 0)}
            for k, v in sorted(monthly.items())[-12:]
        ]
    except Exception as exc:
        metrica_fallida(exc)

    return rows, {}


@register_metric("contracts_by_status")
def metric_contracts_by_status(
    db: Session,
    d_from: date,
    d_to: date,
    top_n: int,
    project_id: Optional[str] = None,
    user_id: Optional[str] = None,
    project_ids: Optional[list[str]] = None,
    **kwargs
) -> tuple[list[dict], dict]:
    """Contratos por estado: cantidad y valor total."""
    try:
        from app.models.pipeline import Contract

        rows_raw = db.query(
            Contract.status,
            func.count(Contract.id).label("n"),
            func.sum(Contract.total_amount).label("total")
        ).group_by(Contract.status).all()

        rows = [
            {
                "label": CONTRACT_STATUS_LABELS.get(r.status, r.status),
                "value": round(r.total or 0, 0),
                "count": r.n
            }
            for r in rows_raw
        ]
    except Exception as exc:
        metrica_fallida(exc)

    return rows, {}


@register_metric("win_rate_evolution")
def metric_win_rate_evolution(
    db: Session,
    d_from: date,
    d_to: date,
    top_n: int,
    project_id: Optional[str] = None,
    user_id: Optional[str] = None,
    project_ids: Optional[list[str]] = None,
    **kwargs
) -> tuple[list[dict], dict]:
    """Tasa de éxito comercial por mes: ganadas / (ganadas + perdidas).

    Auditoria 04b M9: las canceladas («sin decisión») no entran en la tasa; se
    dan aparte en ``cancelled``. Antes se comparaba ``str(opp.stage)`` con
    "won"/"Stage.won" y, como el enum es ``str, Enum``, ``str()`` devolvía
    "OpportunityStage.won": no contaba nunca nada y la tasa era siempre 0.
    """
    try:
        from app.models.pipeline import (
            ETAPA_CANCELADA, ETAPA_GANADA, ETAPA_PERDIDA, Opportunity, etapa_de,
        )

        monthly = {}
        for opp in db.query(Opportunity).filter(Opportunity.created_at >= d_from).all():
            k = str(opp.created_at)[:7] if opp.created_at else "unknown"
            if k not in monthly:
                monthly[k] = {"won": 0, "lost": 0, "cancelled": 0, "total": 0}
            monthly[k]["total"] += 1
            etapa = etapa_de(opp.stage)
            if etapa == ETAPA_GANADA:
                monthly[k]["won"] += 1
            elif etapa == ETAPA_PERDIDA:
                monthly[k]["lost"] += 1
            elif etapa == ETAPA_CANCELADA:
                monthly[k]["cancelled"] += 1

        rows = []
        for k in sorted(monthly.keys())[-12:]:
            m = monthly[k]
            closed = m["won"] + m["lost"]
            pct = round(m["won"] / closed * 100, 1) if closed > 0 else 0
            rows.append({
                "label": k,
                "value": pct,
                "won": m["won"],
                "lost": m["lost"],
                "cancelled": m["cancelled"],
                "total": m["total"]
            })
    except Exception as exc:
        metrica_fallida(exc)

    return rows, {}


@register_metric("change_requests_status")
def metric_change_requests_status(
    db: Session,
    d_from: date,
    d_to: date,
    top_n: int,
    project_id: Optional[str] = None,
    user_id: Optional[str] = None,
    project_ids: Optional[list[str]] = None,
    **kwargs
) -> tuple[list[dict], dict]:
    """Control de cambios: cantidad y impactos por estado."""

    q = db.query(
        ChangeRequest.status,
        func.count(ChangeRequest.id).label("count"),
        func.sum(ChangeRequest.cost_impact).label("cost"),
        func.sum(ChangeRequest.schedule_impact_days).label("days")
    ).group_by(ChangeRequest.status)

    if project_ids:
        q = q.filter(ChangeRequest.project_id.in_(project_ids))

    rows = [
        {
            "label": CR_STATUS_LABELS.get(r.status, r.status),
            "value": r.count,
            "cost_impact": round(r.cost or 0, 0),
            "days_impact": r.days or 0
        }
        for r in q.all()
    ]
    return rows, {}
