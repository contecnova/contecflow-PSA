"""ai_modules.client_portal — extracted from the former ai_modules_service god-file.

PENDIENTE 91 (18-12-2026): el chat IA del portal se retiró (lo sirve el asistente único, `/portal/asistente`); aquí
quedan los datos de sus proyectos (`get_client_project_data`, herramienta `cuenta_proyectos`) y la lectura de su
conversación (`list_client_chat_messages`)."""

from __future__ import annotations
import json
import logging
from datetime import timedelta
from app.core.timeutil import utcnow

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.ai_chat import (
    AIClientChatSession, AIClientChatMessage,
)
from app.models.imputation import Imputation
from app.models.project import Project

_log = logging.getLogger(__name__)


from app.services.ai_modules._base import log_action

def get_client_project_data(client_user, db: Session) -> dict:
    """Datos de SUS proyectos (herramienta `cuenta_proyectos` del asistente único del portal).

    Revision 2026-11: antes se buscaban por `client_name ILIKE '%<empresa>%'`.
    Con la empresa vacia (el campo es opcional) casaba con todos los proyectos
    de la organizacion y el modelo recibia los de otros clientes. Ahora son los
    proyectos asignados al usuario del portal, como en el resto del portal.
    """
    from app.services.portal_valor.comun import ids_de_proyectos
    ids = ids_de_proyectos(db, client_user) if hasattr(client_user, "get_project_ids") else []
    # Punto 41 (09-12-2026, casos 4 y 5 de RENDIMIENTO): los proyectos por sus columnas y las tareas contadas con un
    # `GROUP BY` (antes, las tareas enteras de cada proyecto, con sus imputaciones y comentarios: 3 consultas por
    # proyecto, y los proyectos otra vez con sus fases).
    projects = db.query(Project.id, Project.name, Project.status, Project.start_date, Project.end_date_planned) \
        .filter(Project.id.in_(ids)).limit(5).all() if ids else []
    from app.services.project_service import contar_tareas
    cuentas = contar_tareas(db, [p.id for p in projects])

    result = []
    for p in projects:
        c = cuentas.get(p.id, {})
        total, done = c.get("total", 0), c.get("hechas", 0)
        result.append({
            "name": p.name, "status": getattr(p.status, "value", p.status),
            "progress_pct": round(done / max(total, 1) * 100),
            "start_date": str(p.start_date) if p.start_date else None,
            "end_date": str(p.end_date_planned) if p.end_date_planned else None,
            "open_tasks": total - done,
        })
    return {"projects": result}

def list_client_chat_messages(db: Session, client_user, session_id: str, limit: int = 50) -> list:
    """Lee historial de mensajes de una sesión, verificando ownership. Lo usa el asistente único del portal
    (PENDIENTE 91, `app/services/portal_valor/asistente_unico.py`) para enseñar la conversación al reabrirlo."""
    session = db.query(AIClientChatSession).filter(
        AIClientChatSession.id == session_id,
        AIClientChatSession.client_user_id == client_user.id,
    ).first()
    if not session:
        return []
    msgs = db.query(AIClientChatMessage).filter(
        AIClientChatMessage.session_id == session.id
    ).order_by(AIClientChatMessage.created_at.asc()).limit(limit).all()
    return [{
        "id": m.id,
        "role": m.role,
        "content": m.content,
        "created_at": str(m.created_at)[:16],
    } for m in msgs]

def revenue_forecast(db: Session, months_ahead: int = 3) -> dict:
    """Revenue forecast con regresión lineal OLS sobre facturas históricas.

    Bug histórico corregido:
      - El import era ``app.models.invoicing.Invoice`` (módulo inexistente)
        → siempre caía al except y usaba ``hours × 85€`` hardcoded como
        proxy. Ahora importa desde ``app.models.billing_reports``.
      - ``func.date_trunc('month', ...)`` solo funciona en Postgres. En
        SQLite el query rompía. Sustituido por extracción YYYY-MM en
        Python para compatibilidad dialect-agnóstica.
    """
    from app.models.billing_reports import Invoice

    now   = utcnow()
    start = (now.replace(day=1) - timedelta(days=365)).replace(day=1)
    history: list[dict] = []

    try:
        invoices = (
            db.query(Invoice.issue_date, Invoice.total)
            .filter(Invoice.issue_date >= start.date(),
                    Invoice.status != "cancelled")
            .all()
        )
        # Agrupar por YYYY-MM en Python (dialect-agnóstico)
        agg: dict[str, float] = {}
        for issue_date, total in invoices:
            if not issue_date:
                continue
            key = issue_date.strftime("%Y-%m") if hasattr(issue_date, "strftime") else str(issue_date)[:7]
            agg[key] = agg.get(key, 0.0) + float(total or 0)
        history = [{"month": k, "amount": v} for k, v in sorted(agg.items())]
    except Exception as exc:
        _log.warning("Invoice-based revenue forecast unavailable (%s); using hours fallback", exc)
        db.rollback()   # M14 (auditoría 22-11-2026): tras un error SQL la transacción queda abortada
        # Fallback: usa imputaciones × tarifa horaria como proxy. NOTA: la
        # tarifa 85 €/h es una estimación grosera. Si tu empresa tiene
        # tarifa distinta, configurar AI_REVENUE_HOURLY_RATE_FALLBACK.
        imp_rows = (
            db.query(Imputation.date, Imputation.hours)
            .filter(Imputation.date >= start.date(), Imputation.is_active.is_(True))
            .all()
        )
        rate = float(getattr(settings, "AI_REVENUE_HOURLY_RATE_FALLBACK", 85.0) or 85.0)
        agg = {}
        for imp_date, hours in imp_rows:
            if not imp_date:
                continue
            key = imp_date.strftime("%Y-%m") if hasattr(imp_date, "strftime") else str(imp_date)[:7]
            agg[key] = agg.get(key, 0.0) + float(hours or 0) * rate
        history = [{"month": k, "amount": v} for k, v in sorted(agg.items())]

    if len(history) < 3:
        return {"error": "Insufficient data", "message": "Need at least 3 months of data", "history": history}

    n   = len(history)
    xs  = list(range(n))
    ys  = [h["amount"] for h in history]
    sx  = sum(xs);      sy  = sum(ys)
    sxy = sum(x * y for x, y in zip(xs, ys))  # noqa: B905
    sxx = sum(x * x for x in xs)
    denom = n * sxx - sx * sx
    if denom == 0:
        return {"error": "Degenerate data", "history": history}
    b = (n * sxy - sx * sy) / denom
    a = (sy - b * sx) / n

    y_mean = sy / n
    ss_tot = sum((y - y_mean) ** 2 for y in ys)
    ss_res = sum((y - (a + b * x)) ** 2 for x, y in zip(xs, ys))  # noqa: B905
    r2     = 1 - ss_res / ss_tot if ss_tot > 0 else 1.0

    forecast = []
    last_month_str = history[-1]["month"]
    lm_year, lm_mon = int(last_month_str[:4]), int(last_month_str[5:7])
    for i in range(1, months_ahead + 1):
        xi    = n - 1 + i
        pred  = max(0.0, a + b * xi)
        fm    = lm_mon + i
        fy    = lm_year + (fm - 1) // 12
        fm    = (fm - 1) % 12 + 1
        label = f"{fy}-{fm:02d}"
        res_std = (ss_res / max(n - 2, 1)) ** 0.5
        ci    = 1.28 * res_std
        forecast.append({"month": label, "amount": round(pred, 2),
                          "ci_low": round(max(0, pred - ci), 2),
                          "ci_high": round(pred + ci, 2)})

    return {
        "history": history, "forecast": forecast, "r2": round(r2, 4),
        "trend_monthly": round(b, 2),
        "model": "OLS linear regression (pure Python)",
    }

def smart_schedule(db: Session, payload, current_user) -> dict:
    """Auto-planificar tareas sin fecha (19-11-2026: motor determinista).

    Antes lo decidía un modelo de IA (lento, sin dependencias, festivos,
    ausencias ni carga real, y con plan vacío silencioso si el proveedor
    fallaba). Ahora lo calcula `app/services/planificador/sin_fecha.py` con el
    horario efectivo y la carga de cada responsable; la respuesta conserva la
    forma de siempre (`scheduled`, `unscheduled_count`) y el motivo va en datos.
    """
    from app.services.planificador import sin_fecha

    plan = sin_fecha.proponer(db, current_user, project_id=payload.project_id,
                              max_tareas=int(payload.max_tasks or 20))
    try:
        log_action(
            db, current_user.id, "smart_schedule", "suggest",
            input_s=f"tasks={plan['unscheduled_count']} project={payload.project_id or '-'}",
            output_s=json.dumps(plan["scheduled"], default=str)[:2000],
            status="success",
        )
    except Exception:
        _log.debug("Best-effort audit log_action failed for smart_schedule", exc_info=True)
    return plan
