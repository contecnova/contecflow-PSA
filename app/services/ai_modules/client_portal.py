"""ai_modules.client_portal — extracted from the former ai_modules_service god-file."""

from __future__ import annotations
import json
import logging
from datetime import timedelta
from app.core.constantes import NOMBRE_DEL_PRODUCTO
from app.core.timeutil import utcnow

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import verify_client_token
from app.models.ai_chat import (
    AIClientChatSession, AIClientChatMessage,
)
from app.models.imputation import Imputation
from app.models.project import Project

_log = logging.getLogger(__name__)


from app.services.textos_de_salida import texto
from app.services.ai_modules._base import (
    call_ai_unified, log_action,
)

_CLIENT_AI_SYSTEM = """Eres el asistente de IA del portal de cliente de """ + NOMBRE_DEL_PRODUCTO + """.
Ayudas a los clientes a entender el estado de sus proyectos de forma clara y profesional.
IMPORTANTE: Solo tienes acceso a los datos del proyecto del cliente. Nunca reveles información de otros clientes,
datos financieros internos (márgenes, costes internos) ni información confidencial del equipo.
Responde siempre en el idioma del cliente. Sé transparente y profesional.
Datos disponibles del proyecto:
{project_data}"""

def get_client_project_data(client_user, db: Session) -> dict:
    """Datos de SUS proyectos para el prompt del chat del portal.

    Revision 2026-11: antes se buscaban por `client_name ILIKE '%<empresa>%'`.
    Con la empresa vacia (el campo es opcional) casaba con todos los proyectos
    de la organizacion y el modelo recibia los de otros clientes. Ahora son los
    proyectos asignados al usuario del portal, como en el resto del portal.
    """
    ids = client_user.get_project_ids() if hasattr(client_user, "get_project_ids") else []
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

def client_demo_response(message: str, project_data: dict, idioma: str | None = None) -> str:
    """Respuesta sin IA para el cliente: su proyecto, sin instrucciones internas.

    Antes le decia al cliente que configurara un proveedor en «IA &
    Conectores», una pantalla que el no tiene.
    """
    projects = project_data.get("projects", [])
    if projects:
        p = projects[0]
        return texto("portal_ia.sin_asistente_con_resumen", idioma, nombre=p['name'],
                     pct=p['progress_pct'], abiertas=p['open_tasks'])
    return texto("portal_ia.sin_asistente", idioma)

def client_portal_chat(db: Session, payload: dict) -> dict:

    client_token = payload.get("client_token")
    message      = payload.get("message", "")
    session_id   = payload.get("session_id")

    if not client_token or not message:
        raise ValueError("missing_fields")

    try:
        client_user = verify_client_token(client_token, db)
    except Exception:
        _log.warning("Client portal chat: invalid client token presented", exc_info=True)
        raise ValueError("invalid_token")

    if not client_user:
        raise ValueError("invalid_token")

    return _client_portal_chat_for_user(db, client_user, message, session_id)

def client_portal_chat_authenticated(db: Session, client_user, message: str, session_id: str | None = None) -> dict:
    """Variante del chat del portal que recibe el ``client_user`` ya autenticado
    (vía cookie portal en el endpoint). Reusa toda la lógica de sesión, history
    y guardrails. Se añadió para I26 — el widget flotante en el portal usa
    autenticación por cookie httponly, que no es legible desde JS, así que no
    podemos pasar el JWT como ``client_token`` en el body.
    """
    if not message:
        raise ValueError("missing_fields")
    if not client_user:
        raise ValueError("invalid_token")
    # Revisión 2026-11: el interruptor «portal_ai» de Gobierno de IA no se comprobaba.
    from app.core.modulos_ia import comprobar_modulo
    comprobar_modulo(db, getattr(client_user, "organization_id", None), "portal_ai")
    return _client_portal_chat_for_user(db, client_user, message, session_id)


def _respuesta_de_la_ia(db: Session, client_user, session, message: str, messages: list, system: str,
                        project_data: dict) -> str:
    """La respuesta del modelo al cliente (o el aviso de tope, o la respuesta de demostración si falla)."""
    try:
        response_text = call_ai_unified(
            db, messages, system=system,
            module="client_portal", max_tokens=settings.AI_MEDIUM_ANSWER_MAX_TOKENS,
            # Auditoría 22-11-2026 (A8): con la empresa del cliente, para que se apliquen
            # los guardarraíles y políticas de IA de esa empresa (antes sin usuario ni
            # empresa: el portal quedaba fuera de la gobernanza).
            organization_id=getattr(client_user, "organization_id", None)
        )
    except Exception as exc:
        from app.services.ai_provider_service import PresupuestoDeIAAgotado
        if isinstance(exc, PresupuestoDeIAAgotado):
            # Revisión 2026-11: el tope diario de la empresa; se dice, no se inventa.
            # 16-11-2026: en el idioma de la ficha del cliente (8 idiomas del portal).
            from app.services.traduccion.textos_del_sistema import aviso
            response_text = aviso("ia_limite_de_uso", getattr(client_user, "language", None))
        else:
            _log.exception("Client portal chat AI call failed for session=%s", getattr(session, "id", None))
            response_text = client_demo_response(message, project_data, getattr(client_user, "language", None))
    return response_text


def _client_portal_chat_for_user(db: Session, client_user, message: str, session_id: str | None) -> dict:
    session = None
    if session_id:
        session = db.query(AIClientChatSession).filter(
            AIClientChatSession.id == session_id,
            AIClientChatSession.client_user_id == client_user.id,
        ).first()
    if not session:
        session = AIClientChatSession(client_user_id=client_user.id)
        db.add(session); db.flush()

    project_data = get_client_project_data(client_user, db)

    db.add(AIClientChatMessage(session_id=session.id, role="user", content=message))

    history = db.query(AIClientChatMessage).filter(
        AIClientChatMessage.session_id == session.id
    ).order_by(AIClientChatMessage.created_at.desc()).limit(8).all()
    history.reverse()

    messages = [{"role": m.role, "content": m.content} for m in history[:-1]]
    messages.append({"role": "user", "content": message})

    system = _CLIENT_AI_SYSTEM.format(project_data=json.dumps(project_data, ensure_ascii=False))
    # Revisión 2026-11: la base de conocimiento pública (antes no la miraba), y
    # la pregunta sin artículo queda en «Preguntas sin respuesta».
    from app.services.service_desk.kb_calidad import contexto as contexto_kb
    kb = contexto_kb(db, message, solo_publico=True, origen="portal_chat")
    system += kb["prompt"]

    # PENDIENTE 7b: el cliente con el tratamiento con IA limitado (o sin consentimiento) no pasa por el modelo.
    from app.services import rgpd_tratamiento as rt
    if rt.bloqueado(db, getattr(client_user, "organization_id", None), rt.IA, "ia/portal-chat",
                    email=getattr(client_user, "email", None)):
        from app.services.traduccion.textos_del_sistema import aviso
        response_text = aviso("ia_rgpd_excluida", getattr(client_user, "language", None))
    else:
        response_text = _respuesta_de_la_ia(db, client_user, session, message, messages, system, project_data)

    respuesta = AIClientChatMessage(session_id=session.id, role="assistant", content=response_text)
    db.add(respuesta)
    db.commit()

    return {"session_id": session.id, "response": response_text, "sources": kb["sources"],
            "message_id": respuesta.id}   # revisión 2026-11: para valorarla

def list_client_chat_messages(db: Session, client_user, session_id: str, limit: int = 50) -> list:
    """Lee historial de mensajes de una sesión, verificando ownership. Útil
    para que el widget muestre la conversación al reabrirlo."""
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
