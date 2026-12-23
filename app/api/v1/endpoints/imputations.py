from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session
from typing import Optional
from datetime import date

from app.db.session import get_db
from app.core.deps import get_current_user, requiere_capacidad
from app.core.abac_enforce import enforce_abac
from app.core.paginacion import Paginacion, lista_paginada, paginacion
from app.core.responses import APIListResponse, APIResponse
from app.models.user import User
from app.schemas import ImputationCreate, ImputationUpdate, ImputationOut, WeekSummary
from app.schemas.time_tracking import TimerSessionOut, TimerStartPayload, TimerStopPayload, ImputationAlertOut, LockoutStatusOut
from app.services.psa_flows import approve_imputation_flow, reject_imputation_flow
from app.services.imputation_service import (
    validate_and_create_imputation,
    validate_imputation_edit_allowed,
    update_imputation_fields,
    start_timer_session,
    pause_timer_session,
    resume_timer_session,
    cancel_timer_session,
    stop_timer_session,
    timer_out,
    get_current_timer_record,
    get_week_summary,
    lockout_status_payload,
    list_alerts_payload,
    dismiss_alert_record,
    list_imputations_query,
    get_imputation_by_id,
    delete_imputation_record,
)
from app.core.codigos_de_error import error_http
from app.services.textos_de_salida import texto
from app.core.constantes import MAX_LISTA_LARGA

router = APIRouter()


@router.get("", response_model=APIListResponse[ImputationOut], summary="Listar imputaciones con filtros")
def list_imputations(
    user_id: Optional[str] = None,
    project_id: Optional[str] = None,
    task_id: Optional[str] = None,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(100, ge=1, le=MAX_LISTA_LARGA),
    only_timer: bool = Query(False, description="Solo las que vienen del temporizador (historial de /timer)"),
    response: Response = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    total, items = list_imputations_query(db, current_user, user_id, project_id, task_id, date_from, date_to, page, page_size,
                                          solo_temporizador=only_timer)
    # Permiso por proyecto `can_see_rates = false`: las imputaciones ajenas de ese proyecto, sin coste.
    from app.core.permisos_de_proyecto import proyectos_sin_tarifas
    ocultos = proyectos_sin_tarifas(db, current_user)
    if ocultos:
        items = [ImputationOut.model_validate(i, from_attributes=True) for i in items]
        for i in items:
            if i.project and i.project.id in ocultos and i.user.id != current_user.id:
                i.cost_amount = None
    if response is not None:
        response.headers["X-Total-Count"] = str(total)
        response.headers["X-Page"] = str(page)
        response.headers["X-Page-Size"] = str(page_size)
    return APIListResponse.ok(items=items, total=total, page=page, page_size=page_size)


@router.get("/my/week", response_model=APIResponse[WeekSummary], summary="Resumen semanal del usuario actual")
def get_my_week(
    week_start: Optional[date] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return APIResponse.ok(data=get_week_summary(week_start, current_user, db))


@router.post("", response_model=APIResponse[ImputationOut], summary="Registrar horas (imputar)")
def create_imputation(
    payload: ImputationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return APIResponse.ok(data=validate_and_create_imputation(payload, current_user, db))


@router.patch("/{imputation_id}", response_model=APIResponse[ImputationOut], summary="Editar imputación")
def update_imputation(
    imputation_id: str,
    payload: ImputationUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    imp = get_imputation_by_id(db, imputation_id, current_user)
    if not imp:
        raise error_http(404, "no_encontrado", detail="Imputación no encontrada", que="imputacion")

    validate_imputation_edit_allowed(imp, current_user, db)
    return APIResponse.ok(data=update_imputation_fields(imp, payload, db, current_user))


@router.delete("/{imputation_id}", summary="Eliminar imputación (soft delete)")
def delete_imputation(
    imputation_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    imp = get_imputation_by_id(db, imputation_id, current_user)
    if not imp:
        raise error_http(404, "no_encontrado", detail="Imputación no encontrada", que="imputacion")

    validate_imputation_edit_allowed(imp, current_user, db)
    enforce_abac(db, current_user, "imputation", imputation_id, action="delete")

    delete_imputation_record(db, imp)
    return APIResponse.ok(data={"ok": True, "message": texto("imp.eliminada")})


@router.post("/{imputation_id}/approve", summary="Aprobar imputación (manager)")
def approve_imputation(
    imputation_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("partes.gestionar")),
):
    approve_imputation_flow(db, imputation_id, current_user)
    return APIResponse.ok(data={"message": texto("imp.aprobada")})


@router.post("/{imputation_id}/reject", summary="Rechazar imputación (manager)")
def reject_imputation(
    imputation_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("partes.gestionar")),
):
    reject_imputation_flow(db, imputation_id, current_user)
    return APIResponse.ok(data={"message": texto("imp.rechazada")})


# ── Timer Endpoints ────────────────────────────────────────────────────────

@router.post("/timer/start", response_model=APIResponse[TimerSessionOut], summary="Start work timer")
def start_timer(
    payload: TimerStartPayload,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Start timer for current user on a task."""
    timer = start_timer_session(payload, current_user, db)
    return APIResponse.ok(data=timer_out(timer))


@router.post("/timer/pause", response_model=APIResponse[TimerSessionOut], summary="Pause timer")
def pause_timer(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    timer = pause_timer_session(current_user, db)
    return APIResponse.ok(data=timer_out(timer))


@router.post("/timer/resume", response_model=APIResponse[TimerSessionOut], summary="Resume timer")
def resume_timer(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    timer = resume_timer_session(current_user, db)
    return APIResponse.ok(data=timer_out(timer))


@router.post("/timer/stop", response_model=APIResponse[ImputationOut], summary="Stop timer and create imputation")
def stop_timer(
    payload: TimerStopPayload,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return APIResponse.ok(data=stop_timer_session(payload, current_user, db))


@router.post("/timer/cancel", summary="Cancel active timer without creating imputation")
def cancel_timer(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return APIResponse.ok(data=cancel_timer_session(current_user, db))


@router.get("/timer/current", response_model=APIResponse[Optional[TimerSessionOut]], summary="Get active timer")
def get_current_timer(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    timer = get_current_timer_record(db, current_user)
    if not timer:
        return APIResponse.ok(data=None)
    return APIResponse.ok(data=timer_out(timer))


# ── Lockout Status Endpoints ───────────────────────────────────────────────

@router.get("/lockout-status", response_model=APIResponse[LockoutStatusOut], summary="Get imputation lockout status")
def get_lockout_status(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return APIResponse.ok(data=lockout_status_payload(current_user, db))


# ── Imputation Alerts ──────────────────────────────────────────────────────

@router.get("/alerts", response_model=APIListResponse[ImputationAlertOut], summary="Get missing imputation alerts")
def get_imputation_alerts(
    acknowledged: bool = False,
    response: Response = None,
    pagina: Paginacion = Depends(paginacion),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get alerts for missing/incomplete imputations."""
    return lista_paginada(response, list_alerts_payload(db, current_user, acknowledged, pagina))


@router.post("/alerts/{alert_id}/dismiss", summary="Dismiss imputation alert")
def dismiss_alert(
    alert_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Dismiss/snooze an imputation alert."""
    return APIResponse.ok(data=dismiss_alert_record(db, alert_id, current_user))
