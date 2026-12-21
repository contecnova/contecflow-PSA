"""Reservas de recursos: listado, mapa de calor y control de capacidad.

Parte de `app.services.bookings_service` (auditoria 2026-11, #24): se partio por responsabilidad
sin cambiar el codigo. El paquete reexporta todos los nombres.
"""
from __future__ import annotations

from datetime import timedelta
from app.services.settings_service.por_empresa import capacidad_semanal
from app.models.bookings import ResourceBooking
from app.models.bookings import BookingType
from app.models.user import User
from sqlalchemy.orm import joinedload
from app.core import timeutil
from app.core.errores import ErrorDeDominio
from app.core.codigos_de_error import error
from app.services.textos_de_salida import texto


# ── Serialisers ───────────────────────────────────────────────────────────────

def serialize_booking(b) -> dict:
    days = (b.end_date - b.start_date).days + 1
    return {
        "id": b.id,
        "user_id": b.user_id,
        "user_name": b.user.full_name if b.user else None,
        "project_id": b.project_id,
        "project_name": b.project.name if b.project else None,
        "project_code": b.project.code if b.project else None,
        "booking_type": b.booking_type,
        "start_date": str(b.start_date),
        "end_date": str(b.end_date),
        "hours_per_day": b.hours_per_day,
        "total_hours": round(days * b.hours_per_day, 1),
        "note": b.note,
    }
def list_bookings_records(user_id, project_id, start_date, end_date, booking_type, org_id, db,
                          date_from=None, date_to=None) -> list:
    """Reservas activas de la organizacion.

    `date_from`/`date_to` (date) acotan a las reservas que SOLAPAN con la
    ventana [date_from, date_to] en SQL: `end_date >= date_from` y
    `start_date <= date_to`. Una reserva que empieza antes de la ventana y
    acaba dentro, o la cruza entera, entra; asi el planificador pide solo lo
    visible. Cada limite es opcional. `start_date`/`end_date` (texto) hacen lo
    mismo y se conservan por compatibilidad; si vienen ambos pares se aplican
    los dos (AND).
    """
    q = db.query(ResourceBooking).options(
        joinedload(ResourceBooking.user),
        joinedload(ResourceBooking.project),
    ).filter(ResourceBooking.is_active == True)
    if org_id:
        org_user_ids = [r.id for r in db.query(User.id).filter(User.organization_id == org_id).all()]
        q = q.filter(ResourceBooking.user_id.in_(org_user_ids))
    if user_id:       q = q.filter(ResourceBooking.user_id == user_id)
    if project_id:    q = q.filter(ResourceBooking.project_id == project_id)
    if start_date:    q = q.filter(ResourceBooking.end_date >= start_date)
    if end_date:      q = q.filter(ResourceBooking.start_date <= end_date)
    if date_from:     q = q.filter(ResourceBooking.end_date >= date_from)
    if date_to:       q = q.filter(ResourceBooking.start_date <= date_to)
    if booking_type:  q = q.filter(ResourceBooking.booking_type == booking_type)
    return [serialize_booking(b) for b in q.order_by(ResourceBooking.start_date).all()]


def get_bookings_heatmap(weeks: int, org_id, db, semanas=None) -> dict:
    """``semanas``: lunes del horizonte pedido (periodo libre); sin ellos, las próximas ``weeks``."""
    from app.core.umbrales import estado_de_carga
    if semanas:
        monday, weeks = semanas[0], len(semanas)
    else:
        today = timeutil.today()
        monday = today - timedelta(days=today.weekday())
    users_q = db.query(User).filter(User.is_active == True)
    if org_id:
        users_q = users_q.filter(User.organization_id == org_id)
    users = users_q.order_by(User.full_name).all()
    heatmap_user_ids = [u.id for u in users]
    bookings = db.query(ResourceBooking).filter(
        ResourceBooking.is_active == True,
        ResourceBooking.start_date <= monday + timedelta(weeks=weeks),
        ResourceBooking.end_date >= monday,
        ResourceBooking.user_id.in_(heatmap_user_ids),
    ).all()
    # 19-11-2026: las horas de una reserva caen en los días que la persona trabaja
    # según su horario efectivo (jornada o turno, sin festivos); antes L-V fijo.
    from app.services.horario import efectivo as hor
    planes = hor.horarios(db, heatmap_user_ids, monday, monday + timedelta(weeks=weeks, days=-1),
                          estados_ausencia=None) if bookings else {}
    # 02-12-2026 (rendimiento): las horas de cada persona y semana, de una vez (antes una a una: ~2 s).
    from app.services.resource_analytics import precargar_horas_semanas
    precargar_horas_semanas(db, [u.id for u in users], [monday + timedelta(weeks=w) for w in range(weeks)])
    de_cada: dict = {}
    for b in bookings:
        de_cada.setdefault(b.user_id, []).append(b)
    from app.services.resource_analytics import capacidad_de_semana, get_user_week_hours
    result = []
    for user in users:
        trabaja = {d for d, x in (planes.get(user.id) or {}).items() if x.laborable}
        semanal = capacidad_semanal(db, user)
        weekly = []
        for w in range(weeks):
            week_start = monday + timedelta(weeks=w)
            # Revisión 2026-11: la capacidad de la semana descuenta ausencias aprobadas y festivos,
            # igual que la comprobación al reservar (antes el mapa no los veía).
            hw = get_user_week_hours(db, user.id, week_start)
            capacity = capacidad_de_semana(hw, semanal)
            hard_hours = 0
            soft_hours = 0
            for b in de_cada.get(user.id, []):
                hours = _horas_en_semana(b.start_date, b.end_date, b.hours_per_day or 0, week_start, trabaja)
                if hours:
                    if b.booking_type == BookingType.hard:
                        hard_hours += hours
                    else:
                        soft_hours += hours
            util_pct = round(hard_hours / capacity * 100, 0) if capacity > 0 else 0
            # 19-11-2026: UMBRAL_CARGA_* y RESOURCE_UNDERUSE_PCT (antes 100/85/20 fijos).
            status = estado_de_carga(util_pct, db, org_id, libre="free")
            weekly.append({
                "week": str(week_start),
                "week_label": f"{week_start.day}/{week_start.month}",
                "capacity": capacity,
                "hard_hours": round(hard_hours, 1),
                "soft_hours": round(soft_hours, 1),
                "available": round(max(capacity - hard_hours, 0), 1),
                "utilization_pct": util_pct,
                "status": status,
            })
        result.append({
            "user_id": user.id,
            "user_name": user.full_name,
            "role": user.role,
            "department": user.department,
            "capacity_per_week": semanal,
            "weeks": weekly,
            "avg_utilization": round(sum(w["utilization_pct"] for w in weekly) / weeks, 1),
        })
    return {
        "weeks": weeks,
        "start_date": str(monday),
        "users": result,
        "week_labels": [(monday + timedelta(weeks=w)).strftime("%d/%m") for w in range(weeks)],
    }


def _horas_en_semana(inicio, fin, horas_dia, lunes, trabaja=None) -> float:
    """Horas de una reserva en una semana. `trabaja` (rev. 180): los días en
    que la persona trabaja según su horario efectivo; sin él, de lunes a viernes."""
    from datetime import timedelta
    domingo = lunes + timedelta(days=6)
    a, b = max(inicio, lunes), min(fin, domingo)
    dias = [a + timedelta(days=i) for i in range(max(0, (b - a).days + 1))]
    return sum(1 for d in dias if (d in trabaja if trabaja is not None else d.weekday() < 5)) * horas_dia


def comprobar_capacidad(db, user_id, inicio, fin, horas_dia, tipo, excluir=None) -> None:
    """Una reserva firme no pasa de la capacidad de ninguna de sus semanas (400).

    Revisión 2026-11: crear y mover no comprobaban nada. La capacidad de la
    semana descuenta ausencias aprobadas y festivos; una reserva `soft` es
    tentativa y no bloquea. `excluir`: la propia reserva al editarla.
    """
    from datetime import timedelta
    from app.models.user import User
    from app.services.resource_analytics import get_user_week_hours
    # Externos (migracion 178): ni firme ni tentativa fuera de su ventana de
    # contrato ni por encima de sus horas contratadas restantes.
    from app.services.externos.disponibilidad import comprobar_reserva
    # Rev. 180: los días que cuentan son los de su horario efectivo (turnos, jornada, festivos de su sede).
    from app.services.horario import efectivo as hor
    d0 = min(inicio, excluir.start_date) if excluir is not None else inicio
    d1 = max(fin, excluir.end_date) if excluir is not None else fin
    trabaja = {d for d, x in hor.horario(db, user_id, d0 - timedelta(days=d0.weekday()),
                                          d1 + timedelta(days=6), estados_ausencia=None).items() if x.laborable}
    total = sum(1 for i in range(max(0, (fin - inicio).days + 1))
                if (inicio + timedelta(days=i)) in trabaja) * (horas_dia or 0)
    comprobar_reserva(db, user_id, inicio, fin, total)
    if str(getattr(tipo, "value", tipo)) == "soft":
        return
    usuario = db.query(User).filter(User.id == user_id).first()
    base = (capacidad_semanal(db, usuario))
    lunes = inicio - timedelta(days=inicio.weekday())
    while lunes <= fin:
        hw = get_user_week_hours(db, user_id, lunes)
        ya = hw["committed_hours"]
        if excluir is not None and str(getattr(excluir.booking_type, "value", excluir.booking_type)) != "soft":
            ya -= _horas_en_semana(excluir.start_date, excluir.end_date, excluir.hours_per_day or 0, lunes, trabaja)
        from app.services.resource_analytics import capacidad_de_semana
        capacidad = capacidad_de_semana(hw, base)
        nuevas = _horas_en_semana(inicio, fin, horas_dia, lunes, trabaja)
        if nuevas and ya + nuevas > capacidad + 1e-6:
            raise error(400, "reserva_supera_capacidad", semana=lunes, comprometidas=ya, reserva=nuevas, capacidad=capacidad)
        lunes += timedelta(days=7)


def create_booking_record(payload, current_user, db) -> dict:
    """Alta de una reserva de recurso. PENDIENTE 94 D (21-12-2026): deja su entrada en la cadena `audit_logs`."""
    # Only block exact duplicate: same user + same project already booked in overlapping dates
    if payload.project_id:
        duplicate = db.query(ResourceBooking).filter(
            ResourceBooking.is_active == True,
            ResourceBooking.user_id == payload.user_id,
            ResourceBooking.project_id == payload.project_id,
            ResourceBooking.start_date <= payload.end_date,
            ResourceBooking.end_date >= payload.start_date,
        ).first()
        if duplicate:
            raise error(400, "reserva_ya_existe")
    if payload.end_date < payload.start_date:
        raise error(400, "fecha_fin_anterior_a_inicio")
    comprobar_capacidad(db, payload.user_id, payload.start_date, payload.end_date,
                        payload.hours_per_day, payload.booking_type)
    days = (payload.end_date - payload.start_date).days + 1
    booking = ResourceBooking(
        user_id=payload.user_id,
        project_id=payload.project_id,
        task_id=payload.task_id,
        booking_type=payload.booking_type,
        start_date=payload.start_date,
        end_date=payload.end_date,
        hours_per_day=payload.hours_per_day,
        total_hours=days * payload.hours_per_day,
        note=payload.note,
        created_by=current_user.id,
    )
    db.add(booking)
    db.flush()
    from app.services.audit import audit_log
    datos = serialize_booking(booking)
    audit_log(db, current_user, "CREATE", "resource_bookings", booking.id, datos.get("user_name"), new_values=datos)
    db.commit()
    booking = db.query(ResourceBooking).options(
        joinedload(ResourceBooking.user), joinedload(ResourceBooking.project)
    ).filter(ResourceBooking.id == booking.id).first()
    return serialize_booking(booking)


def update_booking_record(booking_id: str, payload, db, current_user=None) -> dict:
    """Edición de una reserva; con `current_user`, deja su entrada en `audit_logs` (PENDIENTE 94)."""
    b = db.query(ResourceBooking).filter(
        ResourceBooking.id == booking_id,
        ResourceBooking.is_active == True,
    ).first()
    if not b: raise ErrorDeDominio(404)
    updates = payload.model_dump(exclude_unset=True)
    if "end_date" in updates and "start_date" in updates and updates["end_date"] < updates["start_date"]:
        raise error(400, "fecha_fin_anterior_a_inicio")
    if "end_date" in updates and "start_date" not in updates and updates["end_date"] < b.start_date:
        raise error(400, "fecha_fin_anterior_a_inicio")
    if "start_date" in updates and "end_date" not in updates and updates["start_date"] > b.end_date:
        raise error(400, "fecha_fin_anterior_a_inicio", detail="La fecha inicio no puede ser posterior al fin")
    comprobar_capacidad(db, updates.get("user_id", b.user_id), updates.get("start_date", b.start_date),
                        updates.get("end_date", b.end_date), updates.get("hours_per_day", b.hours_per_day),
                        updates.get("booking_type", b.booking_type), excluir=b)
    antes = serialize_booking(b)
    for k, v in updates.items():
        setattr(b, k, v)
    b.total_hours = ((b.end_date - b.start_date).days + 1) * (b.hours_per_day or 0)
    _auditar_reserva(db, current_user, "UPDATE", b, antes)
    db.commit()
    return serialize_booking(db.query(ResourceBooking).options(
        joinedload(ResourceBooking.user), joinedload(ResourceBooking.project)
    ).filter(
        ResourceBooking.id == booking_id,
        ResourceBooking.is_active == True,
    ).first())


def _auditar_reserva(db, current_user, accion: str, b, antes: dict) -> None:
    if current_user is None:
        return
    from app.services.audit import audit_log
    despues = serialize_booking(b)
    audit_log(db, current_user, accion, "resource_bookings", b.id, despues.get("user_name"),
              old_values=antes, new_values=despues)


def delete_booking_record(booking_id: str, db, current_user=None) -> dict:
    """Baja (lógica) de una reserva; con `current_user`, deja su entrada en `audit_logs` (PENDIENTE 94)."""
    b = db.query(ResourceBooking).filter(
        ResourceBooking.id == booking_id,
        ResourceBooking.is_active == True,
    ).first()
    if not b: raise ErrorDeDominio(404)
    antes = serialize_booking(b)
    b.is_active = False
    _auditar_reserva(db, current_user, "DELETE", b, antes)
    db.commit()
    return {"ok": True, "message": texto("ok.reserva_eliminada")}
