"""
Resource analytics service — calculations for availability, load scoring, skill matching, etc.
"""
from datetime import datetime, timedelta, date
from collections import defaultdict
from typing import List, Dict, Optional, Tuple
from sqlalchemy.orm import Session, joinedload, lazyload
from sqlalchemy import and_, func
import logging

from app.services.settings_service.por_empresa import capacidad_semanal, jornada_de_empresa
from app.models.user import User
from app.models.project import Project, ProjectMember
from app.models.financial import CapacityPlan
from app.models.imputation import Imputation
from app.models.resources import (
    UserSkill, ResourceAlert, ResourceUtilizationSnapshot
)
from app.models.bookings import ResourceBooking
from datetime import timezone
from sqlalchemy import func as sqlfunc
from sqlalchemy import case as sa_case
from app.core import timeutil
from app.core.codigos_de_error import error

logger = logging.getLogger(__name__)


class ResourceAnalyticsService:
    """Service for resource planning analytics and forecasting."""

    @staticmethod
    def get_week_iso(dt: date) -> str:
        """Get ISO week format (e.g., '2024-W15')."""
        if isinstance(dt, datetime):
            dt = dt.date()
        iso = dt.isocalendar()
        return f"{iso[0]}-W{iso[1]:02d}"

    @staticmethod
    def get_week_date_range(week_iso: str) -> Tuple[date, date]:
        """
        Convert ISO week string (e.g., '2026-W14') to start and end dates.

        Returns:
            (Monday, Sunday) of that week
        """
        try:
            year, week_num = week_iso.split('-W')
            year = int(year)
            week_num = int(week_num)

            # ISO 8601: Week 1 is the week with the first Thursday of the year
            # Monday of week 1
            jan_4 = date(year, 1, 4)
            week_1_monday = jan_4 - timedelta(days=jan_4.weekday())

            # Get Monday of target week
            target_monday = week_1_monday + timedelta(weeks=week_num - 1)
            target_sunday = target_monday + timedelta(days=6)

            return target_monday, target_sunday
        except (ValueError, AttributeError) as e:
            logger.error(f"Invalid week_iso format: {week_iso}. Error: {e}")
            # Return current week as fallback
            today = timeutil.today()
            monday = today - timedelta(days=today.weekday())
            return monday, monday + timedelta(days=6)

    @staticmethod
    def get_user_availability(db: Session, user_id: str, week_iso: str) -> Dict:
        """
        Get user availability for a specific week.

        Returns:
            {
                'user_id': str,
                'week_iso': str,
                'capacity_hours': float,
                'planned_hours': float,
                'actual_hours': float,
                'billable_hours': float,
                'load_pct': float,  # (planned + actual) / capacity * 100
                'available_hours': float,
            }
        """
        return ResourceAnalyticsService.get_users_availability(db, [user_id], week_iso).get(user_id)

    @staticmethod
    def get_users_availability(db: Session, user_ids: List[str], week_iso: str) -> Dict[str, Dict]:
        """{user_id: disponibilidad de la semana} de varias personas con cuatro consultas en total.

        PENDIENTE 55 (rendimiento, 09-12-2026): antes, cuatro consultas POR PERSONA y semana (la matriz de
        disponibilidad de 25 personas a 4 semanas hacía 412). Mismo cálculo: la foto de la semana si la hay; si no,
        lo planificado (CapacityPlan) más lo imputado de la semana ISO.
        """
        ids = list(dict.fromkeys(u for u in user_ids if u))
        if not ids:
            return {}
        usuarios = {u.id: u for u in db.query(User).filter(User.id.in_(ids)).all()}
        fotos: Dict[str, ResourceUtilizationSnapshot] = {}
        for f in db.query(ResourceUtilizationSnapshot).filter(
                ResourceUtilizationSnapshot.user_id.in_(list(usuarios)),
                ResourceUtilizationSnapshot.week_iso == week_iso).all():
            fotos.setdefault(f.user_id, f)   # como el .first() de antes
        sin_foto = [uid for uid in usuarios if uid not in fotos]
        planes: Dict[str, float] = {}
        imputado: Dict[str, Tuple[float, float]] = {}
        if sin_foto:
            week_start, week_end = ResourceAnalyticsService.get_week_date_range(week_iso)
            planes = dict(db.query(CapacityPlan.user_id, func.sum(CapacityPlan.planned_hours)).filter(
                CapacityPlan.user_id.in_(sin_foto),
                CapacityPlan.week_start >= week_start,
                CapacityPlan.week_start <= week_end,
            ).group_by(CapacityPlan.user_id).all())
            imputado = {uid: (h or 0.0, fact or 0.0) for uid, h, fact in db.query(
                Imputation.user_id,
                func.sum(Imputation.hours),
                func.sum(sa_case((Imputation.is_billable == True, Imputation.hours), else_=0)),
            ).filter(
                Imputation.user_id.in_(sin_foto),
                Imputation.date >= week_start,
                Imputation.date <= week_end,
            ).group_by(Imputation.user_id).all()}

        salida: Dict[str, Dict] = {}
        for user_id in ids:
            user = usuarios.get(user_id)
            if user is None:
                continue
            capacity_hours = capacidad_semanal(db, user)
            snapshot = fotos.get(user_id)
            if snapshot:
                planned = snapshot.planned_hours
                actual = snapshot.actual_hours
                billable = snapshot.billable_hours
            else:
                planned = planes.get(user_id) or 0.0
                actual, billable = imputado.get(user_id, (0.0, 0.0))

            load_pct = ((planned + actual) / capacity_hours * 100) if capacity_hours > 0 else 0.0
            available_hours = max(0, capacity_hours - planned - actual)

            salida[user_id] = {
                "user_id": user_id,
                "user_name": user.full_name,
                "week_iso": week_iso,
                "capacity_hours": capacity_hours,
                "planned_hours": float(planned),
                "actual_hours": float(actual),
                "billable_hours": float(billable),
                "load_pct": round(load_pct, 2),
                "available_hours": round(available_hours, 2),
            }
        return salida

    @staticmethod
    def get_team_availability(db: Session, team_user_ids: List[str], weeks_ahead: int = 4) -> List[Dict]:
        """
        Get team availability for next N weeks.

        Args:
            team_user_ids: List of user IDs
            weeks_ahead: Number of future weeks to return

        Returns:
            List of availability records per user per week
        """
        result = []
        today = timeutil.today()

        for i in range(weeks_ahead):
            week_start = today + timedelta(weeks=i)
            week_iso = ResourceAnalyticsService.get_week_iso(week_start)
            por_persona = ResourceAnalyticsService.get_users_availability(db, team_user_ids, week_iso)
            for user_id in team_user_ids:
                avail = por_persona.get(user_id)
                if avail:
                    result.append(avail)

        return result

    @staticmethod
    def get_load_scoring(db: Session, exclude_user_ids: Optional[List[str]] = None) -> List[Dict]:
        """
        Get all users ranked by current load percentage.

        Returns:
            List sorted by load_pct (descending)
        """
        users = db.query(User).filter(User.is_active == True)
        if exclude_user_ids:
            users = users.filter(~User.id.in_(exclude_user_ids))
        users = users.all()

        from app.core.umbrales import estado_de_carga
        scoring = []
        current_week = ResourceAnalyticsService.get_week_iso(timeutil.today())

        por_persona = ResourceAnalyticsService.get_users_availability(db, [u.id for u in users], current_week)
        for user in users:
            avail = por_persona.get(user.id)
            if avail:
                scoring.append({
                    "user_id": user.id,
                    "user_name": user.full_name,
                    "role": user.role,
                    "load_pct": avail["load_pct"],
                    "capacity_hours": avail["capacity_hours"],
                    "allocated_hours": avail["planned_hours"] + avail["actual_hours"],
                    "available_hours": avail["available_hours"],
                    # 19-11-2026: UMBRAL_CARGA_* de la empresa (antes 100/80 fijos).
                    "status": {"overloaded": "overloaded", "high": "at_capacity"}.get(
                        estado_de_carga(avail["load_pct"], db, registro=user), "underutilized"),
                })

        return sorted(scoring, key=lambda x: x["load_pct"], reverse=True)

    @staticmethod
    def get_skill_gaps(db: Session, project_id: str) -> List[Dict]:
        """
        Analyze skill gaps in a project.

        Returns required skills vs available team skills.
        """
        project = db.query(Project).filter(Project.id == project_id).first()
        if not project:
            return []

        # For now, this returns team skills
        # In a full implementation, you'd have ProjectSkillRequirement model
        team_members = db.query(ProjectMember).filter(
            ProjectMember.project_id == project_id
        ).all()

        user_ids = [m.user_id for m in team_members]
        available_skills = db.query(UserSkill).filter(
            UserSkill.user_id.in_(user_ids)
        ).all()

        skills_by_user = {}
        for skill in available_skills:
            if skill.user_id not in skills_by_user:
                skills_by_user[skill.user_id] = []
            skills_by_user[skill.user_id].append({
                "skill_id": skill.skill_id,
                "skill_name": skill.skill.name,
                "level": skill.level.value,
            })

        return [
            {
                "user_id": uid,
                "skills": skills,
            }
            for uid, skills in skills_by_user.items()
        ]

    @staticmethod
    def get_available_users_by_skill(db: Session, skill_id: str) -> List[Dict]:
        """
        Get all users with a specific skill, ranked by availability.

        Returns:
            List of users sorted by available_hours (descending)
        """
        user_skills = db.query(UserSkill).filter(
            UserSkill.skill_id == skill_id
        ).all()

        result = []
        current_week = ResourceAnalyticsService.get_week_iso(timeutil.today())

        por_persona = ResourceAnalyticsService.get_users_availability(db, [us.user_id for us in user_skills],
                                                                       current_week)
        for us in user_skills:
            avail = por_persona.get(us.user_id)
            if avail:
                result.append({
                    "user_id": avail["user_id"],
                    "user_name": avail["user_name"],
                    "level": us.level.value,
                    "available_hours": avail["available_hours"],
                    "load_pct": avail["load_pct"],
                })

        return sorted(result, key=lambda x: x["available_hours"], reverse=True)

    @staticmethod
    def update_utilization_snapshots(db: Session, week_iso: str) -> int:
        """
        Update resource utilization snapshots for a specific week.

        Returns: Number of snapshots updated
        """
        users = db.query(User).filter(User.is_active == True).all()
        count = 0

        for user in users:
            # Delete old snapshot if exists
            db.query(ResourceUtilizationSnapshot).filter(
                and_(
                    ResourceUtilizationSnapshot.user_id == user.id,
                    ResourceUtilizationSnapshot.week_iso == week_iso,
                )
            ).delete()

            avail = ResourceAnalyticsService.get_user_availability(db, user.id, week_iso)
            if avail:
                snapshot = ResourceUtilizationSnapshot(
                    user_id=user.id,
                    week_iso=week_iso,
                    planned_hours=avail["planned_hours"],
                    actual_hours=avail["actual_hours"],
                    billable_hours=avail["billable_hours"],
                    utilization_pct=avail["load_pct"],
                    billable_pct=(avail["billable_hours"] / avail["actual_hours"] * 100)
                    if avail["actual_hours"] > 0
                    else 0,
                )
                db.add(snapshot)
                count += 1

        if count > 0:
            db.commit()
            logger.info(f"Updated {count} utilization snapshots for week {week_iso}")

        return count


# Singleton instance
resource_analytics = ResourceAnalyticsService()


def get_team_user_ids(db: Session, current_user: User, project_id: Optional[str] = None) -> List[str]:
    """
    Devuelve los IDs de usuarios del equipo visibles para current_user.
    Si se proporciona project_id, filtra a los miembros de ese proyecto.
    """
    q = db.query(User.id).filter(User.is_active == True)

    if current_user.organization_id:
        q = q.filter(User.organization_id == current_user.organization_id)

    if project_id:
        member_user_ids = (
            db.query(ProjectMember.user_id)
            .filter(ProjectMember.project_id == project_id)
            .scalar_subquery()
        )
        q = q.filter(User.id.in_(member_user_ids))

    return [row[0] for row in q.all()]


def get_team_health_payload(db: Session) -> Dict:
    """Devuelve métricas de salud del equipo: cargas promedio, recuentos por estado."""
    scores = resource_analytics.get_load_scoring(db)
    total = len(scores)
    if total == 0:
        return {
            "avg_load_pct": 0.0,
            "overloaded_count": 0,
            "at_capacity_count": 0,
            "underutilized_count": 0,
            "total_users": 0,
            "billable_pct": 0.0,
        }
    # 19-11-2026: los mismos cortes que el estado de cada persona (UMBRAL_CARGA_*,
    # RESOURCE_UNDERUSE_PCT); antes 100/80/50 fijos.
    overloaded = sum(1 for s in scores if s.get("status") == "overloaded")
    at_capacity = sum(1 for s in scores if s.get("status") == "at_capacity")
    from app.core.umbrales import umbral as _umbral
    underutilized = sum(1 for s in scores if s.get("load_pct", 0) < _umbral("RESOURCE_UNDERUSE_PCT", db))
    avg_load = sum(s.get("load_pct", 0) for s in scores) / total

    # billable_pct: fraction of users whose billable_hours > 0
    billable_count = sum(1 for s in scores if s.get("billable_hours", 0) > 0)
    billable_pct = round((billable_count / total) * 100, 1)

    return {
        "avg_load_pct": round(avg_load, 1),
        "overloaded_count": overloaded,
        "at_capacity_count": at_capacity,
        "underutilized_count": underutilized,
        "total_users": total,
        "billable_pct": billable_pct,
    }


def get_utilization_history_records(
    db: Session,
    user_id: Optional[str] = None,
    weeks_back: int = 12,
) -> List:
    """Devuelve snapshots históricos de utilización."""

    # Calcular el week_iso más antiguo a incluir
    cutoff = timeutil.today() - timedelta(weeks=weeks_back)
    cutoff_iso = f"{cutoff.isocalendar()[0]}-W{cutoff.isocalendar()[1]:02d}"

    # PENDIENTE 88: la persona de cada semana en la misma consulta (antes, una por persona: 203 consultas).
    q = db.query(ResourceUtilizationSnapshot).options(
        joinedload(ResourceUtilizationSnapshot.user).load_only(User.id, User.full_name).lazyload("*"),
        lazyload("*"),
    ).filter(ResourceUtilizationSnapshot.week_iso >= cutoff_iso)
    if user_id:
        q = q.filter(ResourceUtilizationSnapshot.user_id == user_id)

    return q.order_by(ResourceUtilizationSnapshot.week_iso.desc()).all()


def get_alerts_records(
    db: Session,
    current_user: User,
    acknowledged: bool = False,
    alert_type=None,
) -> List:
    """Devuelve alertas de recursos filtradas por estado y tipo."""

    q = db.query(ResourceAlert)

    if current_user.organization_id:
        org_user_ids = (
            db.query(User.id)
            .filter(User.organization_id == current_user.organization_id)
            .scalar_subquery()
        )
        q = q.filter(ResourceAlert.user_id.in_(org_user_ids))

    if acknowledged:
        q = q.filter(ResourceAlert.acknowledged_at.isnot(None))
    else:
        q = q.filter(ResourceAlert.acknowledged_at.is_(None))

    if alert_type is not None:
        q = q.filter(ResourceAlert.alert_type == alert_type)

    return q.order_by(ResourceAlert.triggered_at.desc()).all()


def acknowledge_alert_record(db: Session, alert_id: str, current_user: User) -> Dict:
    """Marca una alerta como reconocida."""

    alert = db.query(ResourceAlert).filter(ResourceAlert.id == alert_id).first()
    if not alert:
        raise error(404, "no_encontrado", detail="Alerta no encontrada", que="alerta")

    alert.acknowledged_at = datetime.now(timezone.utc)
    alert.acknowledged_by = str(current_user.id)
    db.commit()
    return {"status": "acknowledged", "alert_id": alert_id}




def get_user_week_hours(db: Session, user_id: str, week_start: date) -> dict:
    """Horas comprometidas, de reservas, de capacidad, de ausencia y de festivo de una semana.

    Rev. 180: todo sale del HORARIO EFECTIVO de la persona
    (`app/services/horario`): `scheduled_hours` son las horas de su turno o
    jornada en esa semana (no las 40 fijas); `holiday_hours` las de los
    festivos de la empresa y de su sede que caen en día de trabajo;
    `absence_hours` las que quitan sus ausencias aprobadas (también por horas)
    más las de fuera de contrato de un externo; `available_hours` lo que queda.
    Una reserva ocupa sus horas/día en los días en que la persona trabaja.
    La capacidad de la semana es `capacidad_de_semana(hw)`.
    """
    cache = (getattr(db, "info", None) or {}).get(_CLAVE_PRECARGA)
    if cache is not None and (user_id, week_start) in cache:
        return cache[(user_id, week_start)]
    from app.services.horario import efectivo as hor

    week_end = week_start + timedelta(days=6)
    dias_semana = hor.horario(db, user_id, week_start, week_end)
    bookings = db.query(ResourceBooking).filter(
        ResourceBooking.user_id == user_id,
        ResourceBooking.start_date <= week_end,
        ResourceBooking.end_date >= week_start,
        # Auditoria 2026-11: borrar una reserva o un plan es un borrado logico,
        # y se seguian contando.
        ResourceBooking.is_active.isnot(False),
    ).all()
    cp = db.query(CapacityPlan).filter(
        CapacityPlan.user_id == user_id,
        CapacityPlan.week_start == week_start,
        CapacityPlan.is_active.isnot(False),
    ).all()
    return _horas_de_la_semana(db, week_start, dias_semana, bookings, cp)


_CLAVE_PRECARGA = "_horas_semana_precargadas"


def precargar_horas_semanas(db: Session, user_ids, weeks) -> None:
    """Calcula de una vez las horas de `get_user_week_hours` de varias personas y semanas (02-12-2026).

    Las pantallas de previsión llamaban a `get_user_week_hours` por persona y semana: un horario efectivo y dos
    consultas por casilla (13 semanas × N personas = cientos de consultas; 40 s o más). Aquí: un horario por lotes
    (`horarios`), una consulta de reservas y otra de planes para todo el periodo. Misma lógica
    (`_horas_de_la_semana`). Se guarda en `db.info` y vale para esta sesión (una petición de lectura); no se usa en
    caminos que escriben reservas.
    """
    from app.services.horario import efectivo as hor
    ids = [str(u) for u in dict.fromkeys(user_ids) if u]
    semanas = sorted({w for w in weeks if w})
    if not ids or not semanas:
        return
    ini, fin = semanas[0], semanas[-1] + timedelta(days=6)
    por_persona = hor.horarios(db, ids, ini, fin)
    # Como filas y no como objetos: el reparto lee cada una varias veces (PENDIENTE 89).
    reservas = db.query(
        ResourceBooking.user_id, ResourceBooking.organization_id, ResourceBooking.project_id,
        ResourceBooking.start_date, ResourceBooking.end_date, ResourceBooking.hours_per_day,
        ResourceBooking.booking_type).filter(
        ResourceBooking.user_id.in_(ids),
        ResourceBooking.start_date <= fin,
        ResourceBooking.end_date >= ini,
        ResourceBooking.is_active.isnot(False),
    ).all()
    planes = db.query(CapacityPlan.user_id, CapacityPlan.week_start, CapacityPlan.project_id,
                      CapacityPlan.planned_hours).filter(
        CapacityPlan.user_id.in_(ids),
        CapacityPlan.week_start.in_(semanas),
        CapacityPlan.is_active.isnot(False),
    ).all()
    reservas_de, planes_de = defaultdict(list), defaultdict(list)
    for b in reservas:
        reservas_de[str(b.user_id)].append(b)
    for c in planes:
        planes_de[(str(c.user_id), c.week_start)].append(c)
    cache = db.info.setdefault(_CLAVE_PRECARGA, {})
    vistos: dict = {}
    for uid in ids:
        dias = por_persona.get(uid, {})
        for w in semanas:
            we = w + timedelta(days=6)
            cache[(uid, w)] = _horas_de_la_semana(
                db, w, {d: dias[d] for d in (w + timedelta(days=i) for i in range(7)) if d in dias},
                [b for b in reservas_de[uid] if b.start_date <= we and b.end_date >= w], planes_de[(uid, w)], vistos)


def _desglose_del_dia(x, vistos: dict) -> dict:
    """`DiaEfectivo.desglose`, calculado una vez por horario distinto: la plantilla comparte pocas jornadas y con 200
    personas y medio año son 34.000 días casi todos iguales (PENDIENTE 89). Un día con ausencias, siempre aparte."""
    if x.ausencias:
        return x.desglose()
    clave = (x.tramos, x.pausa_minutos, x.fuera_de_contrato, x.es_festivo_no_trabajado)
    if clave not in vistos:
        vistos[clave] = x.desglose()
    return vistos[clave]


def _horas_de_la_semana(db: Session, week_start: date, dias_semana: dict, bookings, cp,
                        vistos: Optional[dict] = None) -> dict:
    """El cálculo de `get_user_week_hours` con los datos ya cargados. `vistos`: los desgloses ya calculados."""
    vistos = {} if vistos is None else vistos
    week_end = week_start + timedelta(days=6)
    desglose = {"teoricas": 0.0, "festivo": 0.0, "fuera_de_contrato": 0.0, "ausencia": 0.0, "disponibles": 0.0}
    # Días en que la reserva cuenta: los de su horario (laborables, no festivos ni fuera de contrato).
    trabaja = set()
    for d, x in dias_semana.items():
        del_dia = _desglose_del_dia(x, vistos)
        for k, v in del_dia.items():
            desglose[k] += v
        if del_dia["teoricas"] > 0 and not del_dia["festivo"] and not del_dia["fuera_de_contrato"]:
            trabaja.add(d)

    booking_hours = 0.0
    tentative_hours = 0.0
    booking_projects: dict = {}
    for b in bookings:
        overlap_start = max(b.start_date, week_start)
        overlap_end = min(b.end_date, week_end)
        days = max(0, (overlap_end - overlap_start).days + 1)
        work_days = sum(1 for i in range(days) if (overlap_start + timedelta(days=i)) in trabaja)
        h = work_days * (b.hours_per_day or jornada_de_empresa(db, registro=b))  # 18-11-2026: por empresa
        # Revisión 2026-11: una reserva `soft` (tentativa) se enseña aparte y no
        # ocupa capacidad; antes contaba igual que una firme.
        if str(getattr(b.booking_type, "value", b.booking_type)) == "soft":
            tentative_hours += h
            continue
        booking_hours += h
        pid = str(b.project_id) if b.project_id else "unassigned"
        booking_projects[pid] = booking_projects.get(pid, 0) + h

    capacity_hours = 0
    for c in cp:
        horas = c.planned_hours
        capacity_hours += horas
        pid = str(c.project_id or "unassigned")
        booking_projects[pid] = booking_projects.get(pid, 0) + horas

    total = booking_hours + capacity_hours
    out_of_contract_hours = desglose["fuera_de_contrato"]
    return {
        "committed_hours": round(total, 1),
        "booking_hours": round(booking_hours, 1),
        "capacity_hours": round(capacity_hours, 1),
        "scheduled_hours": round(desglose["teoricas"], 1),
        # Fuera de contrato cuenta como ausencia (todos los consumidores ya la restan) y se ve aparte.
        "absence_hours": round(desglose["ausencia"] + out_of_contract_hours, 1),
        "holiday_hours": round(desglose["festivo"], 1),
        "available_hours": round(desglose["disponibles"], 1),
        "tentative_hours": round(tentative_hours, 1),
        "out_of_contract_hours": round(out_of_contract_hours, 1),
        "working_days": len(trabaja),
        "projects": {k: round(h, 1) for k, h in booking_projects.items()},
    }


def capacidad_de_semana(hw: dict, base: Optional[float] = None) -> float:
    """La capacidad neta de una semana de `get_user_week_hours`: las horas de su
    horario menos ausencias y festivos (rev. 180). `base` solo si `hw` no trae
    `scheduled_hours` (respuestas antiguas)."""
    bruto = hw.get("scheduled_hours")
    if bruto is None:
        bruto = base or 0.0
    return max(0.0, float(bruto) - hw.get("absence_hours", 0.0) - hw.get("holiday_hours", 0.0))


def get_forecast_active_users(
    db: Session,
    department: Optional[str] = None,
    role: Optional[str] = None,
    user_id: Optional[str] = None,
) -> List:
    """Return active User objects, optionally filtered by department, role, or a specific user_id."""
    q = db.query(User).filter(User.is_active == True)
    if department:
        q = q.filter(User.department == department)
    if role:
        q = q.filter(User.role == role)
    if user_id:
        q = q.filter(User.id == user_id)
    return q.order_by(User.full_name).all()


def get_forecast_user_by_id(db: Session, user_id: str):
    """Return a single User by id, or None."""
    return db.query(User).filter(User.id == user_id).first()


def get_forecast_project_names(db: Session) -> Dict:
    """Return {str(project_id): project_name} for all projects."""
    return {str(p.id): p.name for p in db.query(Project).all()}


def get_forecast_past_imputations(
    db: Session, user_ids: List[str], date_from: date, date_to: date
) -> List:
    """
    Return aggregated imputation rows (user_id, date, hours) for the given
    users within [date_from, date_to).
    """

    return (
        db.query(
            Imputation.user_id,
            Imputation.date,
            sqlfunc.sum(Imputation.hours).label("hours"),
        )
        .filter(
            Imputation.user_id.in_(user_ids),
            Imputation.date >= date_from,
            Imputation.date < date_to,
        )
        .group_by(Imputation.user_id, Imputation.date)
        .all()
    )


# ── Date utility helpers ──────────────────────────────────────────────────────

def monday(d: "date") -> "date":
    """Return the Monday of the week containing *d*."""
    return d - timedelta(days=d.weekday())


def weeks_range(start: "date", n: int) -> list:
    """Return a list of *n* Monday dates starting from the week of *start*."""
    mon = monday(start)
    return [mon + timedelta(weeks=i) for i in range(n)]


#: Tope de semanas de un horizonte de previsión: cada semana calcula la carga
#: de cada persona (varias consultas), así que se mantiene el máximo histórico
#: de ``weeks`` (52) aunque el periodo libre admita más puntos semanales.
MAX_SEMANAS_DE_HORIZONTE = 52


def semanas_del_periodo(p, maximo: int = MAX_SEMANAS_DE_HORIZONTE) -> list:
    """Lunes de las semanas que toca el periodo (periodo libre, 16-11-2026).

    Desde el lunes de la semana de ``p.fecha_desde`` hasta la semana de
    ``p.fecha_hasta`` (incluida). Más de ``maximo`` semanas: 422
    ``periodo.demasiados_puntos``.
    """
    from app.core.periodo import SEMANA, ErrorDePeriodo

    inicio, fin = monday(p.fecha_desde), p.fecha_hasta
    n = max(1, (fin - inicio).days // 7 + 1)
    if n > maximo:
        raise ErrorDePeriodo("demasiados_puntos", f"{n} semanas; el máximo de un horizonte de previsión es {maximo}",
                             granularidad=SEMANA, puntos=n, maximo=maximo)
    return [inicio + timedelta(weeks=i) for i in range(n)]


def week_label(d: "date") -> str:
    """ISO week label, e.g. '2025-W22'."""
    return d.strftime("%Y-W%V")

