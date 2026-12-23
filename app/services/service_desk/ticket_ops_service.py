import logging
from typing import Optional
import json

from sqlalchemy.orm import Session

from app.models.service_desk import Ticket, TicketComment, TicketStatus, TicketTimeLog
from app.services.sla_service import log_history as _log_history
from app.core.errores import ErrorDeDominio


# La guarda vive en `scoping.py`, junto a `scope_ticket_query`, de la que
# depende. Se reexporta con el mismo nombre para que ningun sitio de llamada
# cambie: estaba copiada literalmente en este modulo y en dos mas.
from app.services.service_desk.scoping import (  # noqa: F401
    get_scoped_ticket_or_404,
)
from app.services.textos_de_salida import texto
import logging as _logging
from app.core.codigos_de_error import error
from app.models.service_desk import TicketHoldSnapshot
from app.schemas.imputations import ImputationCreate
from app.services.service_desk.sla_del_ticket import _reanudar_sla_pausado, cambiar_prioridad
from app.services.traduccion.textos_del_sistema import comentario, idioma_para_comentario
from datetime import datetime, timezone
from sqlalchemy.orm import joinedload


def _to_minutes(value: int, unit: str, horas_por_dia: float = 8.0) -> int:
    unit_l = (unit or "minutes").strip().lower()
    if unit_l in {"minute", "minutes", "min", "m"}:
        return max(0, int(value))
    if unit_l in {"hour", "hours", "h"}:
        return max(0, int(value) * 60)
    if unit_l in {"day", "days", "d"}:
        # La jornada es un ajuste (DEFAULT_WORKING_HOURS_PER_DAY), no 8 fijas.
        return max(0, int(round(value * 60 * horas_por_dia)))
    return max(0, int(value))


def add_ticket_time(
    db: Session,
    ticket: Ticket,
    ticket_id: str,
    user,
    minutes: int,
    description: Optional[str] = None,
    unit: str = "minutes",
    billable: bool = False,
) -> dict:
    """Registra tiempo en el ticket y, si tiene proyecto, en los partes del agente.

    Auditoria 2026-11: `billable` venia en el formulario y no se pasaba (todo
    quedaba no facturable), y el tiempo de ticket no llegaba ni a partes ni a
    factura: el PSA no sabia del Service Desk.
    """
    from app.services import settings_service as _ss

    horas_dia = _ss.get_runtime_float(db, "DEFAULT_WORKING_HOURS_PER_DAY", ticket.organization_id) or 8.0
    minutes_norm = _to_minutes(minutes, unit, horas_dia)
    time_log = TicketTimeLog(ticket_id=ticket_id, user_id=user.id, minutes=minutes_norm,
                             description=description, billable=billable)
    db.add(time_log)
    ticket.time_spent_minutes = (ticket.time_spent_minutes or 0) + minutes_norm
    db.flush()
    partes = _a_partes(db, ticket, user, minutes_norm, description, billable)
    if partes.get("imputation_id"):
        time_log.imputation_id = partes["imputation_id"]
    return {"ok": True, "total_minutes": ticket.time_spent_minutes, "logged_minutes": minutes_norm, **partes}


def list_ticket_time(db: Session, ticket: Ticket, current_user) -> list[dict]:
    """Quién ha dedicado tiempo al ticket, cuándo y cuánto; `puede_corregir` dice si quien mira puede tocarlo."""
    # import tardío: los tests sustituyen `tiene`
    from app.core.capacidades import tiene
    admin = tiene(db, current_user, "sd.administrar")
    filas = db.query(TicketTimeLog).options(joinedload(TicketTimeLog.user)).filter(
        TicketTimeLog.ticket_id == ticket.id).order_by(TicketTimeLog.logged_at.desc()).limit(500).all()
    return [{"id": f.id, "user_id": f.user_id, "user_name": f.user.full_name if f.user else None,
             "minutes": f.minutes, "description": f.description, "billable": bool(f.billable),
             "logged_at": f.logged_at.isoformat() if f.logged_at else None,
             "en_partes": bool(f.imputation_id),
             "puede_corregir": not f.imputation_id and (admin or f.user_id == current_user.id)} for f in filas]


def _tiempo_corregible(db: Session, ticket: Ticket, log_id: str, usuario) -> TicketTimeLog:
    """El apunte, si lo corrige su autor o quien administra el Service Desk y no está ya en los partes."""
    # import tardío: los tests sustituyen `tiene`
    from app.core.capacidades import tiene
    fila = db.query(TicketTimeLog).filter(TicketTimeLog.id == log_id, TicketTimeLog.ticket_id == ticket.id).first()
    if not fila:
        raise ErrorDeDominio(404)
    if fila.imputation_id:
        raise error(409, "tiempo_en_partes")
    if fila.user_id != usuario.id and not tiene(db, usuario, "sd.administrar"):
        raise error(403, "tiempo_de_otro")
    return fila


def update_ticket_time(db: Session, ticket: Ticket, log_id: str, usuario, cambios: dict) -> dict:
    """Corrige un apunte de tiempo que no ha pasado a los partes y ajusta el total del ticket."""
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    fila = _tiempo_corregible(db, ticket, log_id, usuario)
    antes = {k: getattr(fila, k) for k, v in cambios.items() if getattr(fila, k) != v}
    for k in antes:
        setattr(fila, k, cambios[k])
    diferencia = fila.minutes - antes.get("minutes", fila.minutes)
    ticket.time_spent_minutes = max(0, (ticket.time_spent_minutes or 0) + diferencia)
    if antes:
        audit_log(db, usuario, "UPDATE", "sd_ticket_time_logs", fila.id, ticket.number,
                  old_values=antes, new_values={k: cambios[k] for k in antes})
    return {"ok": True, "total_minutes": ticket.time_spent_minutes}


def delete_ticket_time(db: Session, ticket: Ticket, log_id: str, usuario) -> dict:
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    fila = _tiempo_corregible(db, ticket, log_id, usuario)
    ticket.time_spent_minutes = max(0, (ticket.time_spent_minutes or 0) - fila.minutes)
    audit_log(db, usuario, "DELETE", "sd_ticket_time_logs", fila.id, ticket.number,
              old_values={"minutes": fila.minutes, "description": fila.description, "user_id": fila.user_id})
    db.delete(fila)
    return {"ok": True, "total_minutes": ticket.time_spent_minutes}


def _a_partes(db: Session, ticket: Ticket, user, minutos: int, descripcion: Optional[str],
              facturable: bool) -> dict:
    """Lleva el tiempo a los partes del agente si el ticket tiene proyecto.

    Por `validate_and_create_imputation`, con todas sus reglas (pertenecer al
    proyecto, fechas bloqueadas, topes, redondeo a medias horas). Si una lo
    impide, el tiempo se queda en el ticket y se dice por que.
    """
    from app.core import timeutil
    from app.services import settings_service as _ss
    # import tardío: ciclo con app.services.imputation_service
    from app.services.imputation_service import validate_and_create_imputation

    if not _ss.get_runtime_bool(db, "SD_TIME_TO_TIMESHEET", ticket.organization_id):
        return {"timesheet": "off"}
    if not ticket.project_id:
        return {"timesheet": "skipped", "reason": texto("parte.ticket.sin_proyecto")}
    horas = round(minutos / 60 * 2) / 2
    if horas <= 0:
        return {"timesheet": "skipped", "reason": texto("parte.ticket.minimo")}
    entrada = ImputationCreate(project_id=ticket.project_id, date=timeutil.today(), hours=horas,
                               description=f"{ticket.number} · {descripcion or ticket.title}"[:2000],
                               is_billable=facturable)
    try:
        imputacion = validate_and_create_imputation(entrada, user, db)
    except ErrorDeDominio as exc:
        return {"timesheet": "skipped", "reason": str(exc.detail)}
    return {"timesheet": "created", "imputation_id": imputacion.id, "hours": imputacion.hours}


def save_pending_snapshot(db: Session, ticket: Ticket) -> None:
    """Foto del ticket al ponerlo en espera (migracion 200: `sd_ticket_hold_snapshots`).

    Antes era una clave de `AppSetting` por ticket (`sd.ticket.pending_snapshot.<id>`)
    que nunca se borraba; ahora una fila por ticket que se borra al reanudar.
    """
    snapshot = {
        "status": str(ticket.status.value) if hasattr(ticket.status, "value") else str(ticket.status),
        "assigned_to_user_id": ticket.assigned_to_user_id,
        "assigned_group_id": ticket.assigned_group_id,
        "support_level": str(ticket.support_level.value) if hasattr(ticket.support_level, "value") else str(ticket.support_level),
        "priority": str(ticket.priority.value) if hasattr(ticket.priority, "value") else str(ticket.priority),
    }
    serialized = json.dumps(snapshot, ensure_ascii=False)
    row = db.get(TicketHoldSnapshot, ticket.id)
    if row:
        row.snapshot_json = serialized
    elif ticket.organization_id:
        db.add(TicketHoldSnapshot(ticket_id=ticket.id, organization_id=ticket.organization_id,
                                  snapshot_json=serialized))


def restore_pending_snapshot(db: Session, ticket: Ticket, current_user_id: str) -> dict:
    row = db.get(TicketHoldSnapshot, ticket.id)
    if not row or not row.snapshot_json:
        return {"ok": False, "restored": False, "detail": "No pending snapshot"}

    try:
        snap = json.loads(row.snapshot_json)
    except Exception:
        logging.getLogger(__name__).debug("restore_pending_snapshot: excepcion ignorada", exc_info=True)
        snap = {}

    old_status = str(ticket.status.value) if hasattr(ticket.status, "value") else str(ticket.status)
    # Auditoria 2026-11-22 (§6): el estado del enum, no el texto.
    ticket.status = snap.get("status") or TicketStatus.in_progress.value
    ticket.assigned_to_user_id = snap.get("assigned_to_user_id")
    ticket.assigned_group_id = snap.get("assigned_group_id")
    ticket.support_level = snap.get("support_level") or ticket.support_level
    # Auditoria 2026-11: antes se ponia `sla_paused_at = None` sin sumar los
    # minutos en pausa, y ese tiempo contaba contra el SLA. Y si la prioridad
    # vuelve a otra, sus vencimientos tambien.
    _reanudar_sla_pausado(ticket, datetime.now(timezone.utc))
    cambiar_prioridad(db, ticket, snap.get("priority") or ticket.priority)
    _log_history(db, ticket.id, "status", old_status, str(ticket.status), current_user_id)

    db.delete(row)
    return {"ok": True, "restored": True, "status": str(ticket.status)}


def escalate_ticket_level(
    db: Session,
    ticket: Ticket,
    ticket_id: str,
    to_level: str,
    reason: Optional[str],
    current_user_id: str,
) -> dict:
    old_level = ticket.support_level
    ticket.support_level = to_level
    _log_history(db, ticket_id, "support_level", old_level, to_level, current_user_id)
    if reason:
        # 16-11-2026: plantilla del sistema (`textos_del_sistema.COMENTARIOS`),
        # guardada en el idioma de la empresa y con sus datos para pintarla en
        # el de quien la lea.
        db.add(
            TicketComment(
                ticket_id=ticket_id,
                organization_id=ticket.organization_id,
                is_public=False,
                author_user_id=current_user_id,
                **comentario("escalado", {"level": to_level, "reason": reason},
                             idioma_para_comentario(db, ticket, publico=False)),
            )
        )
    return {"ok": True, "from": old_level, "to": to_level}


# ── Transaction helper ─────────────────────────────────────────────────────────

def commit_or_rollback(db, detail: str = "Error de transacción") -> None:
    _logger = _logging.getLogger(__name__)
    try:
        db.commit()
    except Exception:
        db.rollback()
        _logger.exception("Database transaction failed in service_desk")
        from app.core.codigos_de_error import error
        raise error(500, "error_interno", detail=detail)
