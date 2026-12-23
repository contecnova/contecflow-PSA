from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import json
from typing import Optional

from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.core import dinero
from app.services.settings_service import por_empresa as _pe
from app.services.settings_service.por_empresa import capacidad_semanal
from app.models.task import ESTADOS_DE_TAREA_TERMINADOS
from app.models.financial import CapacityPlan, Timesheet, TimesheetStatus
from app.models.imputation import Imputation
from app.models.project import Project
from app.models.resources import Absence, AbsenceStatus
from app.models.sprints import Sprint, SprintStatus, SprintTask
from app.models.user import User, UserRole
from app.services.notifications import notify_user
from app.services.textos_de_salida import aviso_de, texto_para
import logging
from app.core import timeutil
from app.core.codigos_de_error import error
from app.services.approval_engine._base import exigir_que_no_sea_suyo
from app.services.rate_card_service import tarifa_de_facturacion

logger = logging.getLogger(__name__)


def _assert_can_review_imputation(db: Session, imp: Imputation, current_user: User) -> None:
    exigir_que_no_sea_suyo(db, imp.user_id, current_user, "imputation", imp.id)
    if current_user.role in [UserRole.admin, UserRole.hr]:
        return
    if not imp.project_id:
        raise error(403, "imputacion_sin_permiso_revisar", detail="No tienes permiso para revisar esta imputacion")
    project = db.query(Project).filter(Project.id == imp.project_id).first()
    if not project or project.pm_id != current_user.id:
        raise error(403, "imputacion_sin_permiso_revisar", detail="No tienes permiso para revisar esta imputacion")


def approve_imputation_flow(db: Session, imputation_id: str, current_user: User) -> Imputation:
    imp = db.query(Imputation).filter(Imputation.id == imputation_id).first()
    if not imp:
        raise error(404, "no_encontrado", detail="Imputacion no encontrada", que="imputacion")

    _assert_can_review_imputation(db, imp, current_user)

    imp.is_approved = True
    imp.approved_by = current_user.id
    imp.approved_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(imp)
    sync_timesheet_from_imputations_flow(db, imp.user_id, imp.date - timedelta(days=imp.date.weekday()))
    return imp


def reject_imputation_flow(db: Session, imputation_id: str, current_user: User) -> Imputation:
    imp = db.query(Imputation).filter(Imputation.id == imputation_id).first()
    if not imp:
        raise error(404, "no_encontrado", detail="Imputacion no encontrada", que="imputacion")

    _assert_can_review_imputation(db, imp, current_user)

    imp.is_approved = False
    imp.approved_by = None
    imp.approved_at = None

    if imp.user_id and imp.user_id != current_user.id:
        notify_user(
            db,
            imp.user_id,
            "system",
            **aviso_de(db, imp.user_id, "psa.imputacion_rechazada.titulo", "psa.imputacion_rechazada.cuerpo"),
            resource="imputations",
            resource_id=imp.id,
            action_url="/time",
        )

    db.commit()
    db.refresh(imp)
    sync_timesheet_from_imputations_flow(db, imp.user_id, imp.date - timedelta(days=imp.date.weekday()))
    return imp


def review_timesheet_flow(
    db: Session,
    timesheet_id: str,
    current_user: User,
    approved: bool,
    notes: Optional[str],
) -> Timesheet:
    ts = db.query(Timesheet).filter(Timesheet.id == timesheet_id).first()
    if not ts:
        raise error(404, "no_encontrado", detail="Timesheet no encontrado", que="imputacion")
    if ts.status != TimesheetStatus.submitted:
        raise error(400, "imputacion_solo_enviadas", detail="Solo se pueden revisar timesheets enviados")

    # Auditoria 2026-11-22 (A-MP9): un manager se aprobaba su propio parte y,
    # al aprobar, marcaba TODAS las imputaciones de la semana de cualquier
    # proyecto (lo que alimenta la facturacion). Ahora: nadie decide su parte
    # (SoD); administracion, RR. HH. o el responsable directo de la persona
    # deciden el parte entero; un jefe de proyecto solo las imputaciones de
    # SUS proyectos, y el parte queda aprobado cuando no queda ninguna sin
    # aprobar.
    exigir_que_no_sea_suyo(db, ts.user_id, current_user, "timesheet", ts.id)
    week_end = ts.week_start + timedelta(days=6)
    de_la_semana = db.query(Imputation).filter(
        Imputation.user_id == ts.user_id,
        Imputation.date >= ts.week_start,
        Imputation.date <= week_end,
    )
    persona = db.get(User, ts.user_id)
    revisa_todo = (current_user.role in [UserRole.admin, UserRole.hr]
                   or (persona is not None and persona.manager_id == current_user.id))
    if not revisa_todo:
        mis_proyectos = db.query(Project.id).filter(Project.pm_id == current_user.id).scalar_subquery()
        de_la_semana = de_la_semana.filter(Imputation.project_id.in_(mis_proyectos))
        if de_la_semana.count() == 0:
            raise error(403, "imputacion_sin_permiso_revisar",
                        detail="No tienes permiso para revisar este parte de horas")

    ahora = datetime.now(timezone.utc)
    if approved:
        de_la_semana.update({"is_approved": True, "approved_by": current_user.id, "approved_at": ahora},
                            synchronize_session=False)
        pendientes = db.query(Imputation.id).filter(
            Imputation.user_id == ts.user_id,
            Imputation.date >= ts.week_start,
            Imputation.date <= week_end,
            Imputation.is_approved.isnot(True),
        ).count()
        decidido = pendientes == 0
    else:
        decidido = True

    if decidido:
        ts.status = TimesheetStatus.approved if approved else TimesheetStatus.rejected
        # import tardío: ciclo con app.services.approval_engine.fuentes
        from app.services.approval_engine import fuentes
        fuentes.cerrar(db, "timesheet", ts.id, "approved" if approved else "rejected",
                       texto_para(db, "psa.parte.decidido", user_id=current_user.id, quien=current_user.full_name))
    ts.reviewed_by = current_user.id
    ts.reviewed_at = ahora
    ts.review_notes = notes
    ts.review_notes_key = ts.review_notes_params = None   # migracion 200: nota libre del revisor

    db.commit()
    db.refresh(ts)
    return ts


def sync_timesheet_from_imputations_flow(db: Session, user_id: str, week_start: date) -> Timesheet:
    week_end = week_start + timedelta(days=6)

    ts = db.query(Timesheet).filter(
        Timesheet.user_id == user_id,
        Timesheet.week_start == week_start,
    ).first()

    imps = db.query(Imputation).filter(
        Imputation.user_id == user_id,
        Imputation.date >= week_start,
        Imputation.date <= week_end,
        # Excluir imputaciones soft-deleted: si no, al borrar una imputación
        # (is_active=False) sus horas seguían sumando en el timesheet.
        Imputation.is_active == True,
    ).all()

    total = sum(i.hours for i in imps)
    billable = sum(i.hours for i in imps if i.is_billable)
    cost = sum(i.cost_amount or 0 for i in imps)

    if not ts:
        ts = Timesheet(
            user_id=user_id,
            week_start=week_start,
            week_end=week_end,
            total_hours=total,
            billable_hours=billable,
            total_cost=cost,
        )
        db.add(ts)
    else:
        previous_total = ts.total_hours or 0
        previous_billable = ts.billable_hours or 0
        previous_cost = ts.total_cost or 0

        # Always keep totals current regardless of status.
        # This ensures new imputations added after submission/approval are always visible.
        ts.total_hours = total
        ts.billable_hours = billable
        ts.total_cost = cost

        # If an approved timesheet changes, its approval is no longer valid.
        if ts.status == TimesheetStatus.approved:
            has_pending = any(not i.is_approved for i in imps)
            totals_changed = any(
                round(old_value, 2) != round(new_value, 2)
                for old_value, new_value in (
                    (previous_total, total),
                    (previous_billable, billable),
                    (previous_cost, cost),
                )
            )
            if has_pending or totals_changed:
                ts.status = TimesheetStatus.draft
                ts.submitted_at = None
                ts.reviewed_by = None
                ts.reviewed_at = None
                ts.review_notes = None
                ts.review_notes_key = ts.review_notes_params = None

    db.commit()
    db.refresh(ts)
    return ts


def _aplicar_totales(ts: Timesheet, total, billable, cost, has_pending: bool) -> bool:
    """Lo mismo que hace `sync_timesheet_from_imputations_flow` con una hoja que ya existe; True si cambia algo
    (si no, no toca el objeto: nada que escribir)."""
    previous = (ts.total_hours or 0, ts.billable_hours or 0, ts.total_cost or 0)
    # El coste se guarda con 2 decimales (`Money`): comparado sin redondear, una suma con decimales binarios
    # escribiría en cada lectura.
    cambia = (ts.total_hours, ts.billable_hours) != (total, billable) or \
        ts.total_cost is None or round(ts.total_cost, 2) != round(cost, 2)
    totals_changed = any(round(old, 2) != round(new, 2) for old, new in zip(previous, (total, billable, cost), strict=True))
    reabrir = ts.status == TimesheetStatus.approved and (has_pending or totals_changed)
    if cambia:
        ts.total_hours, ts.billable_hours, ts.total_cost = total, billable, cost
    if reabrir:
        ts.status = TimesheetStatus.draft
        ts.submitted_at = ts.reviewed_by = ts.reviewed_at = ts.review_notes = None
        ts.review_notes_key = ts.review_notes_params = None
    return cambia or reabrir


def sync_timesheets_of_weeks(db: Session, user_id: str, week_starts: list[date]) -> list[Timesheet]:
    """Varias semanas de una persona de una vez, con el mismo resultado que `sync_timesheet_from_imputations_flow`
    semana a semana (PENDIENTE 79: `GET /timesheets/my` hacía ~7 consultas y un `commit` por semana aunque no
    cambiara nada). Dos lecturas (las hojas y las imputaciones de todo el rango) y solo escribe si alguna hoja es
    nueva o cambia; si no, no hay `commit`."""
    if not week_starts:
        return []
    hojas = {ts.week_start: ts for ts in db.query(Timesheet).filter(
        Timesheet.user_id == user_id, Timesheet.week_start.in_(week_starts)).all()}
    por_semana: dict = {ws: [] for ws in week_starts}
    for fila in db.query(Imputation.date, Imputation.hours, Imputation.is_billable, Imputation.cost_amount,
                         Imputation.is_approved).filter(
            Imputation.user_id == user_id, Imputation.date >= min(week_starts),
            Imputation.date <= max(week_starts) + timedelta(days=6), Imputation.is_active == True).all():
        ws = fila.date - timedelta(days=fila.date.weekday())
        if ws in por_semana:
            por_semana[ws].append(fila)
    cambiadas = []
    for ws in week_starts:
        imps = por_semana[ws]
        total = sum(i.hours for i in imps)
        billable = sum(i.hours for i in imps if i.is_billable)
        cost = sum(i.cost_amount or 0 for i in imps)
        ts = hojas.get(ws)
        if ts is None:
            ts = Timesheet(user_id=user_id, week_start=ws, week_end=ws + timedelta(days=6), total_hours=total,
                           billable_hours=billable, total_cost=cost)
            db.add(ts)
            hojas[ws] = ts
            cambiadas.append(ts)
        elif _aplicar_totales(ts, total, billable, cost, any(not i.is_approved for i in imps)):
            cambiadas.append(ts)
    if cambiadas:
        db.commit()
        for ts in cambiadas:
            db.refresh(ts)
    return [hojas[ws] for ws in week_starts]


def submit_timesheet_flow(db: Session, user_id: str, week_start: date) -> Timesheet:
    ts = sync_timesheet_from_imputations_flow(db, user_id, week_start)
    if ts.status not in [TimesheetStatus.draft, TimesheetStatus.rejected]:
        raise error(400, "imputacion_solo_borrador_o_rechazada", detail="Solo se pueden enviar timesheets en borrador o rechazados")
    if ts.total_hours == 0:
        raise error(400, "imputacion_vacia", detail="No puedes enviar un timesheet vacío")

    ts.status = TimesheetStatus.submitted
    ts.submitted_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(ts)
    # import tardío: ciclo con app.services.approval_engine.fuentes
    from app.services.approval_engine import fuentes
    fuentes.abrir(db, "timesheet", ts.id, texto_para(db, "psa.parte.abrir", user_id=user_id, semana=ts.week_start, horas=ts.total_hours),
                  user_id, {"hours": ts.total_hours, "billable_hours": ts.billable_hours})
    return ts


def send_back_timesheet_flow(db: Session, timesheet_id: str, current_user: User, notes: str = "") -> Timesheet:
    ts = db.query(Timesheet).filter(Timesheet.id == timesheet_id).first()
    if not ts:
        raise error(404, "no_encontrado", detail="Timesheet no encontrado", que="imputacion")
    if ts.status != TimesheetStatus.submitted:
        raise error(400, "imputacion_devolver_solo_enviadas", detail="Solo se pueden devolver timesheets en estado enviado")

    ts.status = TimesheetStatus.rejected
    # import tardío: ciclo con app.services.approval_engine.fuentes
    from app.services.approval_engine import fuentes
    fuentes.cerrar(db, "timesheet", ts.id, "rejected", texto_para(db, "psa.parte.devuelto", user_id=current_user.id, quien=current_user.full_name))
    ts.reviewed_by = current_user.id
    ts.reviewed_at = datetime.now(timezone.utc)
    note_prefix = texto_para(db, "psa.parte.prefijo_devuelto", user_id=current_user.id)
    ts.review_notes = f"{note_prefix} {notes}".strip()
    # Migracion 200: solo es texto de serie si el revisor no escribio nada.
    ts.review_notes_key = None if notes else "psa.parte.prefijo_devuelto"
    ts.review_notes_params = None

    db.commit()
    db.refresh(ts)
    return ts


def build_invoice_preview_from_timesheets_flow(
    db: Session,
    project_id: str,
    date_from: Optional[date],
    date_to: Optional[date],
    tax_rate: Optional[float],
) -> dict:
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise error(404, "no_encontrado", detail="Proyecto no encontrado", que="proyecto")

    imps_q = db.query(Imputation).options(joinedload(Imputation.user)).filter(
        Imputation.project_id == project_id,
        Imputation.is_billable == True,
        Imputation.is_approved == True,
        Imputation.is_invoiced != True,
    )
    if date_from:
        imps_q = imps_q.filter(Imputation.date >= date_from)
    if date_to:
        imps_q = imps_q.filter(Imputation.date <= date_to)
    imps = imps_q.all()

    # Revisión 2026-11: la tarifa sale de las tablas de tarifas (perfil de la persona,
    # excepción de proyecto o cliente, vigencia y escalado), y si no, la del proyecto.
    moneda = project.currency or _pe.moneda_de_empresa(db, registro=project)
    cache: dict = {}
    by_profile = {}
    for imp in imps:
        rate = tarifa_de_facturacion(db, imp.user, project, imp.date, cache) if imp.user else float(project.billing_rate or 0)
        profile = imp.user.job_title or imp.user.role if imp.user else "Consultor"
        key = f"{profile}___{rate}"
        if key not in by_profile:
            by_profile[key] = {
                "description": f"{profile} ({rate:g} {moneda}/h)",
                "hours": 0,
                "rate": rate,
                "ids": [],
            }
        by_profile[key]["hours"] += imp.hours
        by_profile[key]["ids"].append(imp.id)

    lines = []
    for i, data in enumerate(by_profile.values()):
        cantidad = round(data["hours"], 2)
        # PENDIENTE 105: el mismo cálculo (Decimal) que hará la factura al crearse con esta línea.
        amount = dinero.a_float(dinero.importe_de_linea(cantidad, data["rate"]))
        lines.append(
            {
                "order": i,
                "description": data["description"],
                "quantity": cantidad,
                "unit": "h",
                "unit_price": data["rate"],
                "discount_pct": 0,
                "amount": amount,
                "source_type": "timesheet",
                "source_ids": json.dumps(data["ids"]),
            }
        )

    # 18-11-2026: sin IVA explícito, el de la empresa del proyecto (antes el global).
    safe_tax_rate = tax_rate if tax_rate is not None else _pe.iva_de_empresa(db, registro=project)
    subtotal, tax_amount, total = dinero.totales((ln["amount"] for ln in lines), safe_tax_rate)

    return {
        "preview": True,
        "project_name": project.name,
        "client_name": project.client_name,
        "period_from": str(date_from) if date_from else None,
        "period_to": str(date_to) if date_to else None,
        "lines": lines,
        "subtotal": dinero.a_float(subtotal),
        "tax_rate": safe_tax_rate,
        "tax_amount": dinero.a_float(tax_amount),
        "total": dinero.a_float(total),
        "currency": project.currency or _pe.moneda_de_empresa(db, registro=project),
        "imputation_count": len(imps),
    }


def close_sprint_flow(db: Session, project_id: str, sprint_id: str) -> dict:
    sprint = (
        db.query(Sprint)
        .options(joinedload(Sprint.sprint_tasks).joinedload(SprintTask.task))
        .filter(Sprint.id == sprint_id, Sprint.project_id == project_id)
        .first()
    )
    if not sprint:
        raise error(404, "no_encontrado", detail="Sprint no encontrado", que="sprint")
    # Revisión 2026-11: sólo se cierra el que está en marcha.
    if sprint.status != SprintStatus.active:
        raise error(400, "sprint_solo_activo", detail=f"Sólo se cierra un sprint activo; este está «{sprint.status.value}»", estado=sprint.status.value)

    sprint.status = SprintStatus.completed
    sprint.closed_at = datetime.now(timezone.utc)
    if not sprint.end_date:
        sprint.end_date = timeutil.today()

    # Sólo las tareas que siguen en el sprint (revisión 2026-11: también contaba
    # las quitadas, en los puntos y en lo que vuelve al backlog).
    en_el_sprint = [st for st in sprint.sprint_tasks if st.task and st.is_active is not False]
    sprint.completed_points = sum(
        st.task.story_points or 0
        for st in en_el_sprint
        if st.task.status == "done"
    )
    duration_weeks = max((sprint.end_date - sprint.start_date).days / 7, 0.5) if sprint.start_date else 1
    sprint.velocity = round(sprint.completed_points / duration_weeks, 1)

    # Lo que queda sin terminar vuelve al backlog; una cancelada sigue cancelada
    # (revisión 2026-11: antes también la reabría).
    incomplete = [st for st in en_el_sprint
                  if str(getattr(st.task.status, "value", st.task.status)) not in ESTADOS_DE_TAREA_TERMINADOS]
    for st in incomplete:
        st.task.status = "backlog"

    db.commit()
    return {
        "ok": True,
        "completed_points": sprint.completed_points,
        "velocity": sprint.velocity,
        "incomplete_tasks": len(incomplete),
    }


def comprobar_plan_de_capacidad(db: Session, user_id: str, week_start: date, new_hours: float,
                                excluir_id: Optional[str] = None) -> None:
    """Sobrecapacidad (400) y ausencia aprobada (409) para un plan semanal.

    Revisión 2026-11: la usan crear y mover/editar; antes mover un plan por
    arrastre se saltaba las dos. `excluir_id`: el propio plan al editarlo.
    """
    existing_hours = (
        db.query(func.sum(CapacityPlan.planned_hours))
        .filter(
            CapacityPlan.user_id == user_id,
            CapacityPlan.week_start == week_start,
            CapacityPlan.is_active == True,
            CapacityPlan.id != (excluir_id or ""),
        )
        .scalar()
        or 0.0
    )
    user_obj = db.query(User).filter(User.id == user_id).first()
    weekly_capacity = capacidad_semanal(db, user_obj)
    if existing_hours + new_hours > weekly_capacity:
        raise error(400, "sobreasignacion_semana", detail=f"Sobreasignacion: el usuario ya tiene {existing_hours}h planificadas esta semana "
                f"y anadir {new_hours}h supera la capacidad de {weekly_capacity}h.", planificadas=existing_hours, nuevas=new_hours, capacidad=weekly_capacity)

    week_end = week_start + timedelta(days=6)
    conflict = db.query(Absence).filter(
        Absence.user_id == user_id,
        Absence.status == AbsenceStatus.approved,
        Absence.start_date <= week_end,
        Absence.end_date >= week_start,
    ).first()
    if conflict:
        raise error(409, "conflicto_ausencia", desde=conflict.start_date, hasta=conflict.end_date)


def create_capacity_plan_flow(
    db: Session,
    current_user: User,
    user_id: str,
    week_start: date,
    new_hours: float,
    project_id: Optional[str],
    notes: Optional[str],
) -> CapacityPlan:
    project_filter = (
        CapacityPlan.project_id == project_id
        if project_id is not None
        else CapacityPlan.project_id.is_(None)
    )

    comprobar_plan_de_capacidad(db, user_id, week_start, new_hours)

    inactive_same_slot = (
        db.query(CapacityPlan)
        .filter(
            CapacityPlan.user_id == user_id,
            CapacityPlan.week_start == week_start,
            project_filter,
            CapacityPlan.is_active == False,
        )
        .order_by(CapacityPlan.created_at.desc())
        .first()
    )
    if inactive_same_slot:
        inactive_same_slot.is_active = True
        inactive_same_slot.planned_hours = new_hours
        inactive_same_slot.notes = notes
        inactive_same_slot.created_by = current_user.id
        db.commit()
        db.refresh(inactive_same_slot)
        return inactive_same_slot

    plan = CapacityPlan(
        user_id=user_id,
        project_id=project_id,
        week_start=week_start,
        planned_hours=new_hours,
        notes=notes,
        created_by=current_user.id,
    )
    db.add(plan)
    db.commit()
    db.refresh(plan)
    return plan
