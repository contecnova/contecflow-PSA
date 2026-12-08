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


