"""Reglas de gobierno de paneles, comprobaciones y politica de cache.

Parte de `app.services.bi_collaboration_service` (auditoria 2026-11, #24): se partio por responsabilidad
sin cambiar el codigo. El paquete reexporta todos los nombres.
"""
from __future__ import annotations

from typing import Any, Optional
from sqlalchemy.orm import Session
from app.services.analytics_service import METRIC_CACHE_TTL
from app.services.scheduled_reports_compat import summarize_scheduled_reports

from app.services.bi_collaboration_service._comun import (
    CACHE_POLICY_KEY,
    LAST_RUN_KEY,
    RULES_KEY,
    _get_json,
    _iso_now,
    _set_json,
    logger,
)
from app.services.bi_collaboration_service.comentarios import list_comments
from app.services.textos_de_salida import texto


def default_governance_rules() -> dict[str, Any]:
    return {
        "olap_max_staleness_hours": 26,
        "max_error_reports": 0,
        "require_active_schedules": True,
    }


def get_governance_rules(db: Session, *, organization_id: Optional[str]) -> dict[str, Any]:
    return _get_json(db, RULES_KEY, organization_id, default=default_governance_rules())


def update_governance_rules(
    db: Session,
    *,
    organization_id: Optional[str],
    payload: dict[str, Any],
) -> dict[str, Any]:
    merged = {**default_governance_rules(), **(payload or {})}
    _set_json(
        db,
        RULES_KEY,
        organization_id,
        merged,
        description="BI Collaboration governance rules (JSON)",
    )
    return merged


def _estado_del_almacen(db: Session, organization_id: Optional[str]) -> dict[str, Any]:
    """Frescura del almacén DuckDB DE LA EMPRESA (motor analítico, D1).

    F4 del motor analítico (29-11-2026): antes miraba la fecha del fichero OLAP compartido
    entre empresas, ya retirado. Con el almacén apagado, las consultas van en directo a
    PostgreSQL: disponible y sin desfase.
    """
    vacio = {"path": None, "available": False, "staleness_hours": None, "almacen_activo": False}
    if not organization_id:
        return vacio
    try:
        from app.services.analitica.motor.almacen import estado_empresa
        estado = estado_empresa(db, organization_id)
    except Exception:  # noqa: BLE001  el resumen de gobierno no se cae por el almacén
        logger.warning("gobierno de BI: no se pudo leer el almacén de la empresa", exc_info=True)
        return vacio
    if not estado.get("activo"):
        return {**vacio, "available": True, "staleness_hours": 0.0, "en_directo": True}
    antiguedades = [e["antiguedad_min"] for e in estado.get("entidades") or [] if e.get("antiguedad_min") is not None]
    return {"path": None, "available": bool(estado.get("fichero")), "almacen_activo": True,
            "staleness_hours": round(max(antiguedades) / 60.0, 2) if antiguedades else None}


def governance_overview(db: Session, *, organization_id: Optional[str]) -> dict[str, Any]:
    almacen = _estado_del_almacen(db, organization_id)

    report_stats = summarize_scheduled_reports(db)
    active_scheduled_reports = int(report_stats.get("active", 0))
    error_scheduled_reports = int(report_stats.get("errored", 0))

    unresolved_comments = len(
        list_comments(db, organization_id=organization_id, include_resolved=False)
    )

    ttl_stats = {
        "metric_count": len(METRIC_CACHE_TTL),
        "default_ttl_seconds": 300,
        "min_ttl_seconds": min(METRIC_CACHE_TTL.values()) if METRIC_CACHE_TTL else 300,
        "max_ttl_seconds": max(METRIC_CACHE_TTL.values()) if METRIC_CACHE_TTL else 300,
    }

    return {
        "timestamp": _iso_now(),
        "olap": almacen,
        "scheduled_reports": {
            "active": active_scheduled_reports,
            "error": error_scheduled_reports,
        },
        "collaboration": {
            "unresolved_comments": unresolved_comments,
        },
        "cache_policy": ttl_stats,
    }


def run_governance_checks(db: Session, *, organization_id: Optional[str]) -> dict[str, Any]:
    rules = get_governance_rules(db, organization_id=organization_id)
    overview = governance_overview(db, organization_id=organization_id)

    findings: list[dict[str, Any]] = []

    olap_info = overview["olap"]
    if not olap_info.get("available"):
        findings.append({
            "code": "OLAP_UNAVAILABLE",
            "severity": "critical",
            "message": texto("bi.gobierno.olap_no_disponible"),
        })
    else:
        staleness_hours = olap_info.get("staleness_hours")
        max_staleness = float(rules.get("olap_max_staleness_hours", 26))
        if staleness_hours is not None and staleness_hours > max_staleness:
            findings.append({
                "code": "OLAP_STALE",
                "severity": "warning",
                "message": texto("bi.gobierno.olap_desfasado", horas=staleness_hours, maximo=max_staleness),
            })

    reports = overview["scheduled_reports"]
    max_error_reports = int(rules.get("max_error_reports", 0))
    if int(reports.get("error", 0)) > max_error_reports:
        findings.append({
            "code": "SCHEDULED_REPORT_ERRORS",
            "severity": "warning",
            "message": texto("bi.gobierno.informes_en_error"),
        })

    require_active = bool(rules.get("require_active_schedules", True))
    if require_active and int(reports.get("active", 0)) == 0:
        findings.append({
            "code": "NO_ACTIVE_SCHEDULES",
            "severity": "warning",
            "message": texto("bi.gobierno.sin_informes"),
        })

    status = "ok" if not findings else "attention"
    result = {
        "timestamp": _iso_now(),
        "status": status,
        "finding_count": len(findings),
        "findings": findings,
        "overview": overview,
        "rules": rules,
    }

    _set_json(
        db,
        LAST_RUN_KEY,
        organization_id,
        result,
        description="BI Collaboration governance latest run (JSON)",
    )
    return result


def get_last_governance_run(db: Session, *, organization_id: Optional[str]) -> dict[str, Any] | None:
    return _get_json(db, LAST_RUN_KEY, organization_id, default=None)


def get_cache_policy(db: Session, *, organization_id: Optional[str]) -> dict[str, Any]:
    default_policy = {
        "critical_refresh_seconds": 10,
        "normal_refresh_seconds": 60,
        "max_refresh_seconds": 300,
    }
    row = _get_json(db, CACHE_POLICY_KEY, organization_id, default={})
    return {**default_policy, **(row or {})}


def update_cache_policy(
    db: Session,
    *,
    organization_id: Optional[str],
    critical_refresh_seconds: Optional[int] = None,
) -> dict[str, Any]:
    policy = get_cache_policy(db, organization_id=organization_id)
    if critical_refresh_seconds is not None:
        policy["critical_refresh_seconds"] = max(5, min(10, int(critical_refresh_seconds)))
    _set_json(
        db,
        CACHE_POLICY_KEY,
        organization_id,
        policy,
        description="BI collaboration cache and realtime policy",
    )
    return policy
