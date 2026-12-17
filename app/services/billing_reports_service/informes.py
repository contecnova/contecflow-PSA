"""Informes programados (CRUD y serialización). Los informes del sistema y las definiciones pasaron
al generador único (`analitica/informes.py`, 24-11-2026).

Parte de `app.services.billing_reports_service` (auditoria 2026-11, #24): se partio por responsabilidad
sin cambiar el codigo. El paquete reexporta todos los nombres.
"""
from __future__ import annotations

import json
from sqlalchemy.orm import Session
from app.models.user import User
from app.models.billing_reports import ScheduledReport
from app.core.errores import ErrorDeDominio
from app.core.codigos_de_error import error
from app.core.topes_de_texto import es_correo


# (24-11-2026, cierre de F5) Retirados los `run_*_report` y `run_system_report` del catálogo de
# informes de facturación (y sus rutas `/billing-reports/report-catalog/*`): los informes salen del
# generador único sobre el catálogo del motor (`app/services/analitica/informes.py`).


# ═══════════════════════════════════════════════════════════════════════════════
# SCHEDULED REPORTS CRUD
# ═══════════════════════════════════════════════════════════════════════════════

def _destinatarios(correos) -> str:
    """La lista para guardar, sin huecos. 16-12-2026: se aceptaba cualquier texto y el envío fallaba en silencio."""
    limpios = [str(c or "").strip() for c in correos or []]
    malos = [c for c in limpios if c and not es_correo(c)]
    if malos:
        raise error(422, "informe_destinatarios_no_validos", destinatarios=", ".join(malos[:5]))
    return json.dumps([c for c in limpios if c])


def create_scheduled_report(payload, current_user: User, db: Session) -> dict:
    from app.services.scheduled_reports import proxima_ejecucion
    r = ScheduledReport(
        name=payload.name,
        metric=payload.metric,
        frequency=payload.frequency,
        recipients=_destinatarios(payload.recipients),
        include_pdf=payload.include_pdf,
        filters_json=payload.filters_json or "{}",
        report_type=payload.report_type or "custom",
        include_narrative=payload.include_narrative,
        day_of_week=payload.day_of_week,
        day_of_month=payload.day_of_month,
        send_hour=8 if payload.send_hour is None else payload.send_hour,
        recipients_extra=_destinatarios(payload.recipients_extra),
        created_by=current_user.id,
    )
    r.next_run_at = proxima_ejecucion(r)
    db.add(r)
    db.commit()
    db.refresh(r)
    return {"ok": True, "id": r.id}


# Lo que se puede cambiar de un informe programado. Auditoria 2026-11: se
# copiaba cualquier campo del cuerpo, `organization_id` y `created_by` incluidos.
CAMPOS_EDITABLES_INFORME = {
    "name", "metric", "frequency", "recipients", "is_active", "include_pdf", "filters_json",
    "report_type", "include_narrative", "day_of_week", "day_of_month", "send_hour", "recipients_extra",
}


def update_scheduled_report(report_id: str, payload: dict, db: Session) -> dict:
    r = db.query(ScheduledReport).filter(ScheduledReport.id == report_id).first()
    if not r:
        raise error(404, "no_encontrado", detail="Informe no encontrado", que="informe")
    ajenos = sorted(set(payload) - CAMPOS_EDITABLES_INFORME)
    if ajenos:
        raise error(422, "campos_no_editables", detail=f"Campos no editables: {', '.join(ajenos)}", campos=', '.join(ajenos))
    for k, v in payload.items():
        if k in ("recipients", "recipients_extra"):
            setattr(r, k, _destinatarios(v))
        else:
            setattr(r, k, v)
    if {"frequency", "send_hour", "day_of_week", "day_of_month"} & set(payload):
        from app.services.scheduled_reports import proxima_ejecucion
        r.next_run_at = proxima_ejecucion(r)
    db.commit()
    return serialize_scheduled_report(r)


def delete_scheduled_report(report_id: str, db: Session) -> dict:
    r = db.query(ScheduledReport).filter(ScheduledReport.id == report_id).first()
    if not r:
        raise ErrorDeDominio(404)
    db.delete(r)
    db.commit()
    return {"ok": True}


def list_scheduled_reports(db: Session) -> list:
    reports = db.query(ScheduledReport).order_by(ScheduledReport.created_at.desc()).all()
    return [serialize_scheduled_report(r) for r in reports]


def get_scheduled_report_by_id(report_id: str, db: Session):
    r = db.query(ScheduledReport).filter(ScheduledReport.id == report_id).first()
    if not r:
        raise ErrorDeDominio(404)
    return r


def serialize_scheduled_report(r) -> dict:
    return {
        "id": r.id,
        "name": r.name,
        "report_type": getattr(r, "report_type", None),
        "informe_clave": getattr(r, "informe_clave", None),
        "metric": r.metric,
        "frequency": r.frequency,
        "recipients": json.loads(r.recipients or "[]"),
        "recipients_extra": json.loads(r.recipients_extra or "[]"),
        "include_pdf": r.include_pdf,
        "include_narrative": bool(r.include_narrative),
        "day_of_week": r.day_of_week,
        "day_of_month": r.day_of_month,
        "send_hour": r.send_hour,
        "is_active": r.is_active,
        "last_run_at": str(r.last_run_at)[:16] if r.last_run_at else None,
        "last_status": r.last_status,
        "last_error": r.last_error,
        "next_run_at": str(r.next_run_at)[:16] if r.next_run_at else None,
        "created_at": str(r.created_at)[:16] if r.created_at else None,
    }
