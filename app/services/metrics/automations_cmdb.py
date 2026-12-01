"""Automations, CMDB, Clients and Pipeline owner metrics:
automation_success_rate, automation_run_stats, cmdb_items_by_status,
cmdb_items_by_environment, cmdb_items_by_type, clients_by_industry,
opportunity_by_owner."""
import logging
from datetime import date
from typing import Optional
from sqlalchemy import func
from sqlalchemy.orm import Session

from ._registro import register_metric
from app.services.textos_de_salida_etiquetas import Rotulos, etiqueta_de_codigo, etiqueta_de_metrica  # noqa: F401 (12d)


@register_metric("automation_success_rate")
def metric_automation_success_rate(
    db: Session,
    d_from: date,
    d_to: date,
    top_n: int,
    project_id: Optional[str] = None,
    user_id: Optional[str] = None,
    project_ids: Optional[list[str]] = None,
    **kwargs
) -> tuple[list[dict], dict]:
    """Tasa de éxito de ejecuciones de automatización."""
    try:
        from app.models.automations import AutomationExecution

        q = db.query(
            AutomationExecution.success,
            func.count(AutomationExecution.id).label("cnt"),
        ).filter(
            AutomationExecution.executed_at >= d_from,
            AutomationExecution.executed_at <= d_to,
        ).group_by(AutomationExecution.success)

        rows = []
        for r in q.all():
            rows.append({
                "label": etiqueta_de_metrica("exitosa" if r.success else "fallida"),
                "value": r.cnt,
            })
    except Exception:
        logging.getLogger(__name__).warning("metric_automation_success_rate: excepcion ignorada", exc_info=True)
        rows = []
    return rows, {}


@register_metric("automation_run_stats")
def metric_automation_run_stats(
    db: Session,
    d_from: date,
    d_to: date,
    top_n: int,
    project_id: Optional[str] = None,
    user_id: Optional[str] = None,
    project_ids: Optional[list[str]] = None,
    **kwargs
) -> tuple[list[dict], dict]:
    """Estadísticas de ejecución (run_count, success_count, error_count) por regla de automatización."""
    try:
        from app.models.billing_reports import AutomationWorkflow

        q = db.query(AutomationWorkflow).filter(
            AutomationWorkflow.status == "active",
        ).order_by(AutomationWorkflow.run_count.desc()).limit(top_n)

        rows = []
        for aw in q.all():
            total = aw.run_count or 0
            success = aw.success_count or 0
            error = aw.error_count or 0
            rate = round(success / total * 100, 1) if total else 0
            rows.append({
                "label": aw.name,
                "value": total,
                "success": success,
                "errors": error,
                "success_rate": rate,
            })
    except Exception:
        logging.getLogger(__name__).warning("metric_automation_run_stats: excepcion ignorada", exc_info=True)
        rows = []
    return rows, {"y_label": "Ejecuciones totales"}


@register_metric("cmdb_items_by_status")
def metric_cmdb_items_by_status(
    db: Session,
    d_from: date,
    d_to: date,
    top_n: int,
    project_id: Optional[str] = None,
    user_id: Optional[str] = None,
    project_ids: Optional[list[str]] = None,
    **kwargs
) -> tuple[list[dict], dict]:
    """Distribución de ítems CMDB por estado."""
    try:
        from app.models.service_desk import ConfigurationItem as CI

        q = db.query(CI.status, func.count(CI.id).label("cnt")).filter(
            CI.is_active.is_(True)
        ).group_by(
            CI.status
        ).order_by(func.count(CI.id).desc())

        rows = [{"label": etiqueta_de_codigo("etiqueta.ci_estado", r.status), "code": getattr(r.status, "value", r.status),
                 "value": r.cnt} for r in q.all()]
    except Exception:
        logging.getLogger(__name__).warning("metric_cmdb_items_by_status: excepcion ignorada", exc_info=True)
        rows = []
    return rows, {}


@register_metric("cmdb_items_by_environment")
def metric_cmdb_items_by_environment(
    db: Session,
    d_from: date,
    d_to: date,
    top_n: int,
    project_id: Optional[str] = None,
    user_id: Optional[str] = None,
    project_ids: Optional[list[str]] = None,
    **kwargs
) -> tuple[list[dict], dict]:
    """Distribución de ítems CMDB por entorno (production, staging, etc.)."""
    try:
        from app.models.service_desk import ConfigurationItem as CI

        q = db.query(CI.environment, func.count(CI.id).label("cnt")).filter(
            CI.environment.isnot(None), CI.is_active.is_(True)
        ).group_by(CI.environment).order_by(func.count(CI.id).desc())

        rows = [{"label": etiqueta_de_codigo("etiqueta.entorno", r.environment, "sin_entorno"), "code": r.environment,
                 "value": r.cnt} for r in q.all()]
    except Exception:
        logging.getLogger(__name__).warning("metric_cmdb_items_by_environment: excepcion ignorada", exc_info=True)
        rows = []
    return rows, {}


@register_metric("cmdb_items_by_type")
def metric_cmdb_items_by_type(
    db: Session,
    d_from: date,
    d_to: date,
    top_n: int,
    project_id: Optional[str] = None,
    user_id: Optional[str] = None,
    project_ids: Optional[list[str]] = None,
    **kwargs
) -> tuple[list[dict], dict]:
    """Distribución de ítems CMDB por tipo de CI."""
    try:
        from app.models.service_desk import ConfigurationItem as CI

        q = db.query(CI.ci_type, func.count(CI.id).label("cnt")).filter(
            CI.is_active.is_(True)
        ).group_by(
            CI.ci_type
        ).order_by(func.count(CI.id).desc()).limit(top_n)

        rows = [{"label": etiqueta_de_codigo("etiqueta.ci_tipo", r.ci_type, "sin_tipo"),
                 "code": getattr(r.ci_type, "value", r.ci_type), "value": r.cnt} for r in q.all()]
    except Exception:
        logging.getLogger(__name__).warning("metric_cmdb_items_by_type: excepcion ignorada", exc_info=True)
        rows = []
    return rows, {}


@register_metric("clients_by_industry")
def metric_clients_by_industry(
    db: Session,
    d_from: date,
    d_to: date,
    top_n: int,
    project_id: Optional[str] = None,
    user_id: Optional[str] = None,
    project_ids: Optional[list[str]] = None,
    **kwargs
) -> tuple[list[dict], dict]:
    """Distribución de clientes activos por sector industrial."""
    try:
        from app.models.clients import Client

        q = db.query(Client.industry, func.count(Client.id).label("cnt")).filter(
            Client.is_active == True,
        ).group_by(Client.industry).order_by(func.count(Client.id).desc()).limit(top_n)

        rows = [{"label": r.industry or etiqueta_de_metrica("sin_sector"), "value": r.cnt} for r in q.all()]
    except Exception:
        logging.getLogger(__name__).warning("metric_clients_by_industry: excepcion ignorada", exc_info=True)
        rows = []
    return rows, {}


@register_metric("opportunity_by_owner")
def metric_opportunity_by_owner(
    db: Session,
    d_from: date,
    d_to: date,
    top_n: int,
    project_id: Optional[str] = None,
    user_id: Optional[str] = None,
    project_ids: Optional[list[str]] = None,
    **kwargs
) -> tuple[list[dict], dict]:
    """Pipeline comercial (valor ponderado) por propietario de la oportunidad."""
    try:
        from app.models.pipeline import ETAPAS_CERRADAS, Opportunity
        from app.models.user import User

        q = db.query(
            Opportunity.owner_id,
            func.count(Opportunity.id).label("cnt"),
            func.sum(Opportunity.expected_revenue).label("revenue"),
            func.avg(Opportunity.probability).label("avg_prob"),
        ).filter(
            Opportunity.stage.notin_(ETAPAS_CERRADAS),  # auditoria 04b M9: sin canceladas
        ).group_by(Opportunity.owner_id).order_by(func.sum(Opportunity.expected_revenue).desc()).limit(top_n)

        owner_ids = [r.owner_id for r in q.all() if r.owner_id]
        users_map = {u.id: u.full_name or u.email for u in db.query(User).filter(User.id.in_(owner_ids)).all()} if owner_ids else {}

        rows = []
        for r in q.all():
            weighted = (r.revenue or 0) * (r.avg_prob or 0) / 100
            rows.append({
                "label": users_map.get(r.owner_id, etiqueta_de_metrica("sin_propietario")),
                "value": round(float(weighted), 0),
                "opportunities": r.cnt,
                "total_revenue": round(float(r.revenue or 0), 0),
            })
    except Exception:
        logging.getLogger(__name__).warning("metric_opportunity_by_owner: excepcion ignorada", exc_info=True)
        rows = []
    return rows, {"y_label": "Pipeline ponderado (¤)"}
