"""Conflictos de reservas.

Auditoria 2026-08 (hallazgo 22). Este codigo vivia en `v238_service.py`, un
fichero de 784 lineas nombrado por NUMERO DE VERSION y con SEIS dominios sin
relacion dentro: etapas del embudo, planificacion de capacidad, analitica
ad-hoc, pagos, instantaneas de colaboracion y SCIM.

Agrupar por version en lugar de por dominio tiene un coste concreto: nadie sabe
donde buscar, y un fichero con seis dominios no tiene revisor natural — quien
entra a tocar los pagos no revisa la analitica que hay 300 lineas mas abajo. Fue
esa misma mala ubicacion la que oculto el P0 numero 1 de la auditoria, escondido
en un fichero llamado `mfa_service`.

El reparto se pudo hacer mecanicamente porque los seis dominios nunca estuvieron
acoplados, solo apilados: se comprobo por AST que no habia ni una llamada entre
grupos ni un solo ciclo. Los cuerpos se movieron verbatim.

18-11-2026: la jornada (capacidad diaria y horas de una reserva sin
`hours_per_day`) es la de la empresa de la reserva (`jornada_de_empresa`), no
`settings.DEFAULT_WORKING_HOURS_PER_DAY` global.

01-12-2026 (DUPLICADOS.md D-11): el nivelado de reservas (`get_gantt_leveling`,
`/bookings/gantt-leveling`) se retiro: la nivelacion de la herramienta es la del
planificador (`planificador/nivelacion`). Nota en docs/integraciones/RUTAS_OBSOLETAS.md.
"""

from datetime import date, timedelta
from typing import Optional
from sqlalchemy.orm import Session
from app.services.settings_service.por_empresa import jornada_de_empresa
from app.models.user import User
from app.models.bookings import ResourceBooking as Booking
from collections import defaultdict


def get_booking_conflicts(
    user_id: Optional[str],
    start_date: Optional[date],
    end_date: Optional[date],
    threshold_pct: float,
    db: Session,
) -> dict:

    q = db.query(Booking)
    if user_id:
        q = q.filter(Booking.user_id == user_id)
    if start_date:
        q = q.filter(Booking.end_date >= start_date)
    if end_date:
        q = q.filter(Booking.start_date <= end_date)

    bookings = q.all()
    user_bookings: dict = defaultdict(list)
    for b in bookings:
        user_bookings[b.user_id].append(b)

    conflicts = []

    # PENDIENTE 89: el horario y el nombre de todas las personas de una vez (antes, unas veinte consultas por persona),
    # y solo de los días que se piden.
    horarios = _horarios_de_reservas(db, bookings, start_date, end_date)
    nombres = dict(db.query(User.id, User.full_name).filter(User.id.in_(list(user_bookings)))) if bookings else {}
    jornadas: dict = {}

    for uid, user_bks in user_bookings.items():
        empresa = user_bks[0].organization_id
        if empresa not in jornadas:
            jornadas[empresa] = jornada_de_empresa(db, registro=user_bks[0])
        capacidad = _capacidad_por_dia(horarios.get(uid), user_bks, jornadas[empresa], start_date, end_date)
        overloaded_days = _dias_sobrecargados(user_bks, capacidad, threshold_pct)
        if overloaded_days:
            conflicts.append({
                "user_id": uid,
                "user_name": nombres.get(uid, uid),
                "overloaded_days": sorted(overloaded_days, key=lambda x: x["date"]),
                "max_utilization_pct": max(d["utilization_pct"] for d in overloaded_days),
                "bookings_count": len(user_bks),
            })

    return {
        "threshold_pct": threshold_pct,
        "conflicts_count": len(conflicts),
        "conflicts": sorted(conflicts, key=lambda x: x["max_utilization_pct"], reverse=True),
    }


def _dias_sobrecargados(reservas, capacidad: dict, umbral_pct: float) -> list[dict]:
    """Los días en que las reservas de una persona superan el umbral de su horario."""
    horas: dict = defaultdict(float)
    for r in reservas:
        d = r.start_date
        while d <= r.end_date:
            # M35 (auditoría 22-11-2026): solo días que la persona trabaja
            # (su horario: sin fines de semana, festivos ni ausencias).
            if capacidad.get(d, 0) > 0:
                horas[d] += (r.hours_per_day or capacidad[d])
            d += timedelta(days=1)
    return [{"date": str(d), "hours": round(h, 1), "utilization_pct": round(h / capacidad[d] * 100, 1)}
            for d, h in horas.items() if h / capacidad[d] * 100 > umbral_pct]


def _horarios_de_reservas(db: Session, reservas: list, inicio: Optional[date], fin: Optional[date]) -> dict:
    """{persona: {día: horario}} de todas las personas con reservas, por tramos de `MAX_DIAS` (el tope de `horarios`)."""
    from app.services.horario import efectivo as hor
    if not reservas:
        return {}
    desde = max(filter(None, (inicio, min(r.start_date for r in reservas))))
    hasta = min(filter(None, (fin, max(r.end_date for r in reservas))))
    salida: dict = {}
    while desde <= hasta:
        tope = min(hasta, desde + timedelta(days=hor.MAX_DIAS - 1))
        personas = {r.user_id for r in reservas if r.start_date <= tope and r.end_date >= desde}
        for uid, dias in hor.horarios(db, personas, desde, tope).items():
            salida.setdefault(uid, {}).update(dias)
        desde = tope + timedelta(days=1)
    return salida


def _capacidad_por_dia(dias: Optional[dict], reservas, defecto: float, inicio: Optional[date] = None,
                       fin: Optional[date] = None) -> dict:
    """{día: horas disponibles} de la persona en el rango de sus reservas, por su
    horario efectivo (horario, festivos de empresa y sede, contrato, ausencias).
    M35: antes contaban sábados, domingos y festivos y se dividía por la jornada."""
    desde = max(filter(None, (inicio, min(r.start_date for r in reservas))))
    hasta = min(filter(None, (fin, max(r.end_date for r in reservas))))
    if not dias:   # sin horario calculable: lunes a viernes con la jornada de la empresa
        salida, d = {}, desde
        while d <= hasta:
            salida[d] = defecto if d.weekday() < 5 else 0.0
            d += timedelta(days=1)
        return salida
    return {d: float(x.horas or 0) for d, x in dias.items() if desde <= d <= hasta}
