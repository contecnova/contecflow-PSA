"""Alias `/bookings/sla-schedules*` sobre los calendarios del motor SLA (D-04).

Parte de `app.services.bookings_service` (auditoria 2026-11, #24).

D-04 (docs/propuestas/DUPLICADOS.md, 30-11-2026, migración 229): había dos calendarios SLA.
`sla_schedules` + `sla_holidays` (este módulo, sin pantalla: 0 llamadas del frontend) y
`sla_calendars` + `sla_calendar_holidays` (el del motor SLA, pantalla «Calendarios SLA»).
Un festivo dado de alta aquí no contaba en ningún SLA. Ahora solo existe el segundo: la
migración copió las filas con los mismos ids y estas funciones leen y escriben allí, con la
forma de respuesta de siempre (por si alguien externo las usa). El cálculo del vencimiento es
el del motor SLA (`sla_service.sumar_horas_sla`): respeta la zona horaria y los minutos de la
jornada, cosa que el cálculo propio de antes no hacía.

Equivalencias: `work_days` lista JSON ↔ CSV; `work_start`/`work_end` `time` ↔ «HH:MM» (sin
hora, la jornada era 9-17 y así se copió); festivo `date` ↔ `holiday_date` «YYYY-MM-DD»;
borrar un festivo es baja lógica (`is_active`), como en la pantalla.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from app.core.errores import ErrorDeDominio
from app.services.settings_service.por_empresa import jornada_de_empresa

#: Jornada que usaba `sla_schedules` cuando no tenía horas (y con la que se copió).
INICIO_SIN_HORA = "09:00"
FIN_SIN_HORA = "17:00"


def _dias(texto) -> list[int]:
    return [int(x) for x in str(texto or "1,2,3,4,5").split(",") if x.strip().isdigit()]


def _hora_larga(hhmm) -> str | None:
    """«HH:MM» → «HH:MM:SS» (la forma que devolvía `str(time)`)."""
    return f"{hhmm}:00" if hhmm and len(str(hhmm)) == 5 else (str(hhmm) if hhmm else None)


def _hhmm(valor, defecto: str) -> str:
    if not valor:
        return defecto
    partes = str(valor).strip().split(":")
    return f"{int(partes[0]):02d}:{int(partes[1]) if len(partes) > 1 else 0:02d}"


def serialize_schedule(c) -> dict:
    festivos = [h for h in (c.holidays or []) if h.is_active is not False]
    return {
        "id": c.id, "name": c.name, "timezone": c.timezone,
        "is_default": bool(getattr(c, "is_default", False)),
        "work_days": _dias(c.work_days),
        "work_start": _hora_larga(c.work_start),
        "work_end": _hora_larga(c.work_end),
        "holiday_count": len(festivos),
        "holidays": [{"id": h.id, "date": h.holiday_date, "name": h.name, "country": getattr(h, "country", None)}
                     for h in festivos],
    }


def _calendario(db, calendar_id: str):
    from sqlalchemy.orm import joinedload
    from app.models.cmdb import SLACalendar
    return (db.query(SLACalendar).options(joinedload(SLACalendar.holidays))
            .filter(SLACalendar.id == calendar_id, SLACalendar.is_active == True)  # noqa: E712
            .first())


# ── SLA Schedules (alias) ─────────────────────────────────────────────────────

def list_sla_schedules_records(db) -> list:
    from sqlalchemy.orm import joinedload
    from app.models.cmdb import SLACalendar
    filas = (db.query(SLACalendar).options(joinedload(SLACalendar.holidays))
             .filter(SLACalendar.is_active == True)  # noqa: E712
             .order_by(SLACalendar.name).all())
    return [serialize_schedule(c) for c in filas]


def create_sla_schedule_record(payload, db) -> dict:
    # Audit #C8: quitar el «por defecto» a los demás y dar de alta van juntos (`atomic`).
    from app.db.transactions import atomic
    from app.models.cmdb import SLACalendar

    with atomic(db):
        if payload.is_default:
            db.query(SLACalendar).filter(SLACalendar.is_default == True).update(  # noqa: E712
                {"is_default": False}, synchronize_session=False)
        c = SLACalendar(
            name=payload.name, timezone=payload.timezone, is_default=bool(payload.is_default),
            work_days=",".join(str(int(d)) for d in (payload.work_days or [1, 2, 3, 4, 5])),
            work_start=_hhmm(payload.work_start, INICIO_SIN_HORA),
            work_end=_hhmm(payload.work_end, FIN_SIN_HORA),
            is_active=True,
        )
        db.add(c)
    return serialize_schedule(_calendario(db, c.id))


def calculate_sla_deadline_record(payload: dict, db) -> dict:
    """Vencimiento con el calendario `schedule_id` (un calendario SLA), con el motor SLA."""
    from app.services import sla_service

    schedule_id = payload.get("schedule_id")
    start_dt = datetime.fromisoformat(payload.get("start", datetime.now(timezone.utc).isoformat()))
    if start_dt.tzinfo is None:
        start_dt = start_dt.replace(tzinfo=timezone.utc)
    # 18-11-2026: sin horas, una jornada de la empresa (antes 8 fijas).
    hours = float(payload["hours"]) if payload.get("hours") is not None else jornada_de_empresa(db)
    cal = _calendario(db, schedule_id) if schedule_id else None
    if cal is None:
        deadline = start_dt + timedelta(hours=hours)
        return {"deadline": deadline.isoformat(), "business_hours": False}
    festivos = set()
    for h in cal.holidays or []:
        if h.is_active is False:
            continue
        try:
            festivos.add(date.fromisoformat(h.holiday_date))
        except (TypeError, ValueError):
            continue
    reloj = sla_service.CalendarioSLA(
        zona=sla_service._zona(cal.timezone),
        inicio=sla_service.parse_hora(cal.work_start or INICIO_SIN_HORA),
        fin=sla_service.parse_hora(cal.work_end or FIN_SIN_HORA),
        dias=sla_service.parse_dias_laborables(cal.work_days),
        festivos=frozenset(festivos),
    )
    fin = sla_service.sumar_horas_sla(start_dt, hours, reloj)
    return {
        "deadline": fin.isoformat(),
        "business_hours": True,
        "schedule_name": cal.name,
        "timezone": cal.timezone,
    }


def add_holidays_record(schedule_id: str, payload: dict, db) -> dict:
    from app.models.cmdb import V21SLAHoliday
    if _calendario(db, schedule_id) is None:
        raise ErrorDeDominio(404)
    added = 0
    for h in payload.get("holidays", [payload]):
        if not h.get("date"):
            continue
        db.add(V21SLAHoliday(calendar_id=schedule_id, holiday_date=date.fromisoformat(h["date"]).isoformat(),
                             name=h.get("name"), country=h.get("country"), is_active=True))
        added += 1
    db.commit()
    return {"ok": True, "added": added}


def delete_holiday_record(schedule_id: str, holiday_id: str, db) -> dict:
    from app.models.cmdb import V21SLAHoliday
    h = db.query(V21SLAHoliday).filter(V21SLAHoliday.id == holiday_id, V21SLAHoliday.calendar_id == schedule_id,
                                       V21SLAHoliday.is_active == True).first()  # noqa: E712
    if not h:
        raise ErrorDeDominio(404)
    h.is_active = False
    db.commit()
    return {"ok": True}
