"""
Analytics service — business logic extracted from analytics.py endpoint.
Covers: caching utilities, filter helpers, hours-by-week, advanced utilization, metric breaches.
"""
from __future__ import annotations

import json
import time
import logging
from datetime import date, datetime, timedelta
from threading import Lock
from typing import Optional

from sqlalchemy.orm import Session, selectinload
from sqlalchemy import and_

from app.services.settings_service.por_empresa import capacidad_semanal
from app.core.config import settings
from app.models.bookings import ResourceBooking, BookingType
from app.models.clients import Client
from app.models.documents import Document
from app.models.imputation import Imputation
from app.models.project import Project
from app.models.resources import ResourceUtilizationSnapshot
from app.models.user import User
from app.services.metrics import METRICS_REGISTRY as MODULAR_METRICS_REGISTRY
from sqlalchemy import func
from app.core import timeutil
from app.models.user import UserRole
from app.core.codigos_de_error import error

logger = logging.getLogger(__name__)

# ── In-process cache ──────────────────────────────────────────────────────────

_ANALYTICS_CACHE: dict[str, tuple[float, dict]] = {}
_ANALYTICS_CACHE_LOCK = Lock()
_ANALYTICS_CACHE_TTL_SECONDS = 60
_REDIS_CACHE_CLIENT = None
_REDIS_CACHE_INIT_ATTEMPTED = False

METRIC_CACHE_TTL = {
    "margin_by_project": 300, "margin_evolution": 300, "cost_by_project": 300,
    "cost_by_person": 300, "cost_by_month": 300, "cost_vs_budget": 300,
    "budget_consumption": 300, "revenue_by_client": 300,
    "tickets_by_status": 60, "tickets_by_type": 60, "tickets_by_agent": 60,
    "tickets_by_priority": 60, "tasks_by_status": 60, "tasks_by_project": 60,
    "projects_by_status": 60, "projects_by_type": 60, "tasks_blocked_by_project": 60, "tasks_overdue": 60,
    "hours_by_person": 120, "hours_by_week": 120, "hours_by_month": 120,
    "hours_by_department": 120, "load_by_week": 120, "productivity_by_person": 120,
    "license_cost_by_vendor": 3600, "license_utilization": 3600,
    "license_expiry_timeline": 3600, "assets_by_type": 3600,
}


def get_metric_cache_ttl(metric_id: str) -> int:
    return METRIC_CACHE_TTL.get(metric_id, 300)


def _get_redis_client():
    global _REDIS_CACHE_CLIENT, _REDIS_CACHE_INIT_ATTEMPTED
    if _REDIS_CACHE_CLIENT is not None:
        return _REDIS_CACHE_CLIENT
    if _REDIS_CACHE_INIT_ATTEMPTED or not settings.REDIS_URL:
        return None
    _REDIS_CACHE_INIT_ATTEMPTED = True
    try:
        import redis
        _REDIS_CACHE_CLIENT = redis.from_url(settings.REDIS_URL, decode_responses=True)
        _REDIS_CACHE_CLIENT.ping()
        return _REDIS_CACHE_CLIENT
    except Exception as exc:
        logger.warning("Analytics cache: Redis unavailable (%s), using in-memory fallback", exc)
        _REDIS_CACHE_CLIENT = None
        return None


def cache_get(key: str) -> Optional[dict]:
    redis_client = _get_redis_client()
    if redis_client is not None:
        try:
            value = redis_client.get(key)
            if value:
                return json.loads(value)
        except Exception as exc:
            logger.warning("Analytics cache get failed on Redis: %s", exc)
    now = time.time()
    with _ANALYTICS_CACHE_LOCK:
        hit = _ANALYTICS_CACHE.get(key)
        if not hit:
            return None
        expires_at, value = hit
        if expires_at < now:
            _ANALYTICS_CACHE.pop(key, None)
            return None
        return value


def cache_set(key: str, value: dict, ttl_seconds: int = None) -> None:
    if ttl_seconds is None:
        ttl_seconds = _ANALYTICS_CACHE_TTL_SECONDS
    redis_client = _get_redis_client()
    if redis_client is not None:
        try:
            redis_client.setex(key, ttl_seconds, json.dumps(value, default=str, separators=(",", ":")))
        except Exception as exc:
            logger.warning("Analytics cache set failed on Redis: %s", exc)
    with _ANALYTICS_CACHE_LOCK:
        _ANALYTICS_CACHE[key] = (time.time() + ttl_seconds, value)


def build_cache_key(namespace: str, current_user, payload: dict) -> str:
    serialized = json.dumps(payload, sort_keys=True, default=str, separators=(",", ":"))
    # Revision multitenant 2026-11b: un superadmin calcula sin filtro de tenant
    # (todas las empresas) y lo guardaba bajo la clave de SU empresa: sus
    # usuarios recibian despues las cifras de toda la plataforma. Su ambito es
    # otro, y su clave tambien.
    if getattr(current_user, "is_superadmin", False):
        ambito = "plataforma"
    else:
        ambito = getattr(current_user, "organization_id", None) or f"u-{current_user.id}"
    # PENDIENTE 35 (09-12-2026): los rótulos de las filas salen en el idioma de la petición; sin el
    # idioma en la clave, quien pedía después en otro idioma recibía los de quien llenó la caché.
    from app.core.idioma_de_la_peticion import actual
    from app.services.formato_regional import IDIOMA_DE_RESPALDO
    return f"{namespace}:{ambito}:{actual() or IDIOMA_DE_RESPALDO}:{serialized}"


# ── Date helpers ──────────────────────────────────────────────────────────────

def parse_date_range(date_from: Optional[str], date_to: Optional[str]):
    d_from = date.fromisoformat(date_from) if date_from else timeutil.today().replace(day=1) - timedelta(days=90)
    d_to   = date.fromisoformat(date_to)   if date_to   else timeutil.today()
    return d_from, d_to


def month_label(d) -> str:
    """El mes en el idioma de la petición (01-12-2026, cierre del 12d: antes abreviaturas castellanas fijas)."""
    from app.services.rotulos import etiqueta_de_mes
    return etiqueta_de_mes(d)


def week_label(d) -> str:
    if hasattr(d, 'strftime'):
        return d.strftime('%d/%m')
    return str(d)[:10]


# ── Project filter helper ─────────────────────────────────────────────────────

def get_filtered_project_ids(db, current_user, *, project_id=None, project_type=None, client_id=None):
    if not current_user.organization_id:
        return None  # None = no org filter (super-admin / unscoped user sees all)
    scoped_q = db.query(Project.id).filter(Project.organization_id == current_user.organization_id)
    if project_id:
        proj = db.query(Project).filter(
            Project.id == project_id,
            Project.organization_id == current_user.organization_id,
        ).first()
        if not proj:
            return []
        return [project_id]
    q = scoped_q
    if project_type:
        q = q.filter(Project.project_type == project_type)
    if client_id:
        q = q.filter(Project.client_id == client_id)
    return [r.id for r in q.all()]


# ── Compute summary ───────────────────────────────────────────────────────────

def compute_summary(rows: list) -> dict:
    if not rows:
        return {}
    values = [r.get("value", 0) for r in rows if isinstance(r.get("value"), (int, float))]
    if not values:
        return {}
    return {
        "total": round(sum(values), 2),
        "max":   round(max(values), 2),
        "min":   round(min(values), 2),
        "avg":   round(sum(values) / len(values), 2),
        "count": len(values),
    }


# ── Hours by week ─────────────────────────────────────────────────────────────

def get_hours_by_week(weeks: int, current_user, db) -> dict:
    """Horas imputadas por semana (las `weeks` últimas, de lunes a domingo).

    Punto 41 (09-12-2026, caso 7 de RENDIMIENTO): una consulta con la semana como `CASE` y `GROUP BY`
    (antes, una consulta por semana: 12 con el valor por defecto de la pantalla).
    """
    from sqlalchemy import case
    today = timeutil.today()
    semanas = []
    for i in range(weeks - 1, -1, -1):
        week_start = today - timedelta(days=today.weekday()) - timedelta(weeks=i)
        semanas.append((week_start, week_start + timedelta(days=6)))
    semana = case(*[(and_(Imputation.date >= ini, Imputation.date <= fin), n)
                    for n, (ini, fin) in enumerate(semanas)], else_=None).label("semana")
    q = db.query(semana, func.sum(Imputation.hours)).join(
        Project, Project.id == Imputation.project_id,
    ).filter(Imputation.date >= semanas[0][0], Imputation.date <= semanas[-1][1])
    if current_user.organization_id:
        q = q.filter(Project.organization_id == current_user.organization_id)
    if current_user.role not in [UserRole.admin, UserRole.pm, UserRole.hr, UserRole.team_lead]:
        q = q.filter(Imputation.user_id == current_user.id)
    por_semana = {n: h for n, h in q.group_by(semana).all()}
    result = [{
        "week": ini.strftime("S%V"),
        "week_start": str(ini),
        "week_end": str(fin),
        "hours": round(float(por_semana.get(n) or 0), 1),
    } for n, (ini, fin) in enumerate(semanas)]
    return {"data": result, "weeks": weeks}


# ── Advanced utilization ──────────────────────────────────────────────────────

def _reservas_firmes(db: Session, user_ids: list, desde, hasta, project_ids) -> dict:
    """Las reservas **firmes** de varias personas que tocan `[desde, hasta]`, por persona (una consulta).

    Punto 41 (09-12-2026, caso 8 de RENDIMIENTO): antes, una consulta por persona y por semana
    (`_horas_reservadas`): 1 + 4 consultas por persona con 4 semanas de proyección.
    Sólo cuentan las reservas `hard`: las blandas son intenciones, no compromiso de capacidad.
    """
    if not user_ids:
        return {}
    q = db.query(ResourceBooking.user_id, ResourceBooking.start_date, ResourceBooking.end_date,
                 ResourceBooking.hours_per_day).filter(
        ResourceBooking.user_id.in_(user_ids),
        ResourceBooking.booking_type == BookingType.hard,
        ResourceBooking.start_date <= hasta,
        ResourceBooking.end_date >= desde,
    )
    # Auditoría 22-11-2026 (A11): `[]` (proyecto ajeno o inexistente) es «ninguno», no «todos».
    if project_ids is not None:
        q = q.filter(ResourceBooking.project_id.in_(project_ids))
    por_persona: dict = {}
    for r in q.all():
        por_persona.setdefault(r.user_id, []).append(r)
    return por_persona


def _horas_reservadas(reservas: list, desde, hasta) -> float:
    """Horas de las `reservas` de una persona que caen dentro de la ventana `[desde, hasta]`.

    Auditoría 2026-09 (hallazgo 18): la aritmética de solapamiento, una sola vez. El `+1` es porque los
    dos extremos del rango están incluidos: una reserva de lunes a lunes es un día, no cero.
    """
    horas = 0.0
    for reserva in reservas:
        if reserva.start_date > hasta or reserva.end_date < desde:
            continue
        dias = (min(hasta, reserva.end_date) - max(desde, reserva.start_date)).days + 1
        if dias > 0:
            horas += dias * float(reserva.hours_per_day or 0)
    return horas


def _porcentaje(parte: float, total: float) -> float:
    """Porcentaje redondeado, y 0 cuando no hay base sobre la que calcularlo."""
    return round(parte / total * 100, 1) if total > 0 else 0


def _fila_de_utilizacion(db: Session, usuario, *, period_start, period_end,
                         weeks_ahead: int, horas_reales: float, reservas: list) -> dict:
    """La utilización de una persona: la semana en curso y las proyectadas (sin consultas por semana)."""
    capacidad = float(capacidad_semanal(db, usuario))
    reservadas = _horas_reservadas(reservas, period_start, period_end)

    proyectadas = []
    for i in range(1, weeks_ahead + 1):
        inicio = period_start + timedelta(days=7 * i)
        fin = inicio + timedelta(days=6)
        semana = _horas_reservadas(reservas, inicio, fin)
        proyectadas.append({
            "week_start": str(inicio),
            "booked_hours": round(semana, 1),
            "capacity_hours": round(capacidad, 1),
            "utilization_pct": _porcentaje(semana, capacidad),
        })

    return {
        "user_id": usuario.id,
        "full_name": usuario.full_name,
        "department": usuario.department,
        "capacity_hours": round(capacidad, 1),
        "actual_hours": round(horas_reales, 1),
        "booked_hours": round(reservadas, 1),
        "actual_utilization_pct": _porcentaje(horas_reales, capacidad),
        "booked_utilization_pct": _porcentaje(reservadas, capacidad),
        "projected": proyectadas,
    }


def _horas_imputadas_por_persona(db: Session, user_ids: list, desde, hasta, project_ids) -> dict:
    """Horas imputadas de cada persona en `[desde, hasta]` (una consulta `GROUP BY user_id`)."""
    if not user_ids:
        return {}
    q = db.query(Imputation.user_id, func.sum(Imputation.hours)).filter(
        Imputation.user_id.in_(user_ids),
        Imputation.date >= desde,
        Imputation.date <= hasta,
    )
    if project_ids is not None:   # A11
        q = q.filter(Imputation.project_id.in_(project_ids))
    return {uid: float(h or 0.0) for uid, h in q.group_by(Imputation.user_id).all()}


def get_advanced_utilization(weeks_ahead: int, project_id, project_type, client_id,
                             current_user, db) -> dict:
    """Utilización del equipo: horas reales frente a reservadas, con proyección."""
    hoy = timeutil.today()
    period_start = hoy - timedelta(days=hoy.weekday())
    period_end = period_start + timedelta(days=6)

    project_ids = get_filtered_project_ids(
        db, current_user,
        project_id=project_id, project_type=project_type, client_id=client_id,
    )
    if project_id and project_ids == []:
        raise error(403, "sin_acceso_proyecto_operador")

    ventana = {"week_start": str(period_start), "week_end": str(period_end),
               "weeks_ahead": weeks_ahead}
    filtros = {"project_id": project_id, "project_type": project_type, "client_id": client_id}

    if project_ids == []:
        return {
            "window": ventana,
            "filters": filtros,
            "summary": {"capacity_hours": 0, "actual_hours": 0, "booked_hours": 0,
                        "actual_utilization_pct": 0, "booked_utilization_pct": 0},
            "team": [],
        }

    usuarios_q = db.query(User).filter(User.is_active == True)  # noqa: E712
    if current_user.organization_id:
        usuarios_q = usuarios_q.filter(User.organization_id == current_user.organization_id)

    usuarios = usuarios_q.all()
    ids = [u.id for u in usuarios]
    # Punto 41 (caso 8): dos consultas para todo el equipo en vez de 2 + semanas por persona.
    horas = _horas_imputadas_por_persona(db, ids, period_start, period_end, project_ids)
    reservas = _reservas_firmes(db, ids, period_start, period_end + timedelta(days=7 * weeks_ahead), project_ids)
    filas = [
        _fila_de_utilizacion(
            db, u, period_start=period_start, period_end=period_end, weeks_ahead=weeks_ahead,
            horas_reales=horas.get(u.id, 0.0), reservas=reservas.get(u.id, []),
        )
        for u in usuarios
    ]
    filas.sort(key=lambda f: f["actual_utilization_pct"], reverse=True)

    capacidad = sum(f["capacity_hours"] for f in filas)
    reales = sum(f["actual_hours"] for f in filas)
    reservadas = sum(f["booked_hours"] for f in filas)

    return {
        "window": ventana,
        "filters": filtros,
        "summary": {
            "capacity_hours": round(capacidad, 1),
            "actual_hours": round(reales, 1),
            "booked_hours": round(reservadas, 1),
            "actual_utilization_pct": _porcentaje(reales, capacidad),
            "booked_utilization_pct": _porcentaje(reservadas, capacidad),
        },
        "team": filas,
    }


# ── Metric breaches ───────────────────────────────────────────────────────────

def get_metric_breaches(margin_threshold_pct: float, top_n: int, current_user, db) -> dict:
    from app.services.textos_de_salida import texto
    d_from, d_to = parse_date_range(None, None)
    rows = []
    if "margin_by_project" in MODULAR_METRICS_REGISTRY:
        handler = MODULAR_METRICS_REGISTRY["margin_by_project"]
        result = handler(
            db=db, d_from=d_from, d_to=d_to, top_n=top_n,
            project_ids=get_filtered_project_ids(db, current_user, project_id=None, project_type=None, client_id=None),
            user_id=None,
        )
        rows = result[0] if isinstance(result, tuple) else result
    breaches = [
        {
            "project_code": r.get("label"),
            "margin_pct": r.get("margin", 0),
            "margin":  r.get("margin", 0),
            "revenue": r.get("revenue", 0),
            "cost":    r.get("cost", 0),
            "severity": "critical" if r.get("margin", 0) < 0 else "warning",
            "title": texto("analitica.margen_bajo.titulo", proyecto=r.get("label")),
            "description": texto("analitica.margen_bajo.descripcion", margen=r.get("margin", 0), umbral=margin_threshold_pct),
        }
        for r in rows if r.get("margin", 0) < margin_threshold_pct
    ]
    breaches.sort(key=lambda x: x["margin_pct"])
    return {"threshold": margin_threshold_pct, "total": len(breaches), "items": breaches}


# ── Filter options ────────────────────────────────────────────────────────────

def get_filter_options_data(current_user, db) -> dict:
    projects = db.query(Project.id, Project.name, Project.code, Project.project_type, Project.client_id).filter(
        Project.status.in_(["active", "closed"]),
        Project.organization_id == current_user.organization_id,
    ).order_by(Project.name).all()
    users = db.query(User.id, User.full_name, User.department).filter(
        User.is_active == True,
        User.organization_id == current_user.organization_id,
    ).order_by(User.full_name).all()
    departments = db.query(User.department).filter(
        User.department.isnot(None),
        User.organization_id == current_user.organization_id,
    ).distinct().all()
    tenant_client_ids = {p.client_id for p in projects if p.client_id}
    clients_q = db.query(Client.id, Client.name).filter(Client.is_active == True)
    if tenant_client_ids:
        clients_q = clients_q.filter(Client.id.in_(tenant_client_ids))
    else:
        clients_q = clients_q.filter(False)
    clients = clients_q.order_by(Client.name).all()
    project_types = sorted({str(p.project_type).replace("ProjectType.", "") for p in projects if p.project_type})
    return {
        "projects": [{"id": p.id, "label": f"{p.code} — {p.name}",
                      "project_type": str(p.project_type).replace("ProjectType.", "") if p.project_type else None,
                      "client_id": p.client_id} for p in projects],
        "users": [{"id": u.id, "label": u.full_name, "department": u.department} for u in users],
        "departments": [d.department for d in departments if d.department],
        "project_types": project_types,
        "clients": [{"id": c.id, "label": c.name} for c in clients],
    }


# ── analytics_extended service functions ─────────────────────────────────────

def get_imputations_for_analytics(db: Session, user_id: str, cutoff_date: date,
                                  until_date: Optional[date] = None):
    """Imputaciones de un usuario desde ``cutoff_date`` (y hasta ``until_date``, incluido)."""
    q = db.query(Imputation).filter(and_(Imputation.user_id == user_id, Imputation.date >= cutoff_date))
    if until_date is not None:
        q = q.filter(Imputation.date <= until_date)
    return q.all()


def get_documents_for_analytics(db: Session, cutoff_dt: datetime, until_dt: Optional[datetime] = None):
    """Documentos no archivados creados desde ``cutoff_dt`` (y antes de ``until_dt``)."""
    # D-27: solo los del gestor (los de un módulo, como los adjuntos de un chat, no son su actividad).
    q = db.query(Document).filter(Document.created_at >= cutoff_dt, Document.is_archived == False,
                                  Document.modulo.is_(None))
    if until_dt is not None:
        q = q.filter(Document.created_at < until_dt)
    return q.all()


def get_active_users(db: Session):
    """Return all active users."""
    return db.query(User).filter(User.is_active == True).all()


def get_resource_snapshots_for_user(db: Session, user_id: str, limit: int):
    """Return ordered resource utilization snapshots for a user up to limit rows."""
    return (
        db.query(ResourceUtilizationSnapshot)
        .filter(ResourceUtilizationSnapshot.user_id == user_id)
        .order_by(ResourceUtilizationSnapshot.week_iso)
        .limit(limit)
        .all()
    )


def get_imputations_for_export(
    db: Session, user_id: Optional[str], date_from: Optional[date], date_to: Optional[date]
):
    """Imputaciones para exportar; sin `user_id`, las de todos (la sesión acota la empresa)."""
    # 14-12-2026: usuario, proyecto y tarea en tres consultas, no tres por fila (eran 4.245 en un año).
    q = db.query(Imputation).options(
        selectinload(Imputation.user), selectinload(Imputation.project), selectinload(Imputation.task))
    if user_id:
        q = q.filter(Imputation.user_id == user_id)
    if date_from:
        q = q.filter(Imputation.date >= date_from)
    if date_to:
        q = q.filter(Imputation.date <= date_to)
    return q.order_by(Imputation.date.desc()).all()


def get_all_resource_snapshots(db: Session):
    """Return all resource utilization snapshots ordered by week descending."""
    return (
        db.query(ResourceUtilizationSnapshot)
        .order_by(ResourceUtilizationSnapshot.week_iso.desc())
        .all()
    )
