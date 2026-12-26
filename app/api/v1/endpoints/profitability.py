from fastapi import APIRouter, Depends, Response, Query
from sqlalchemy.orm import Session
from typing import Optional
from datetime import date, timedelta

from app.db.lectura import sesion_de_lectura
from app.db.session import get_db
from app.core.deps import get_current_user, requiere_capacidad
from app.core.abac_enforce import enforce_abac
from app.core.periodo import SIN_HORA, Periodo, periodo
from app.core.invalidacion_por_tablas import vigilar
from app.core.responses import APIListResponse, APIResponse
from app.models.user import User
from app.services import profitability_service
from app.services.ingreso_por_contrato import va_por_contrato
from app.schemas.milestones import MilestoneIn, MilestoneUpdate
from app.core.codigos_de_error import error_http, desde_valor
from app.services.textos_de_salida import texto
from app.services.dashboard_service import con_cache_del_panel
from app.services.resumenes_precalculados import cartera_de_rentabilidad

router = APIRouter()

# PENDIENTE 86 (16-12-2026): la rentabilidad de la cartera recorre todo lo imputado desde el principio: va a la caché del
# panel (`PANEL_CACHE_TTL_S`), una sola entrada para las dos listas. Al confirmar un cambio en estas tablas se recalcula en
# el acto; las horas y el avance de las tareas, que se escriben sin parar, se ven al caducar. La ficha, siempre al día.
_CACHE = "rentabilidad.cartera"
vigilar(_CACHE, {"projects", "project_milestones", "expenses", "expense_allocations", "subcontractor_timelogs",
                 "alm_licenses", "alm_contracts", "rate_tables", "rate_entries", "rate_overrides", "exchange_rates"})

#: Imputaciones e hitos son por día de calendario: sin hora; totales, sin serie.
_PERIODO = periodo(dias_por_defecto=90, granularidades=SIN_HORA, serie=False,
                   alias_desde=("date_from",), alias_hasta=("date_to",))


def _fechas(p: Periodo):
    """Días inclusivos del periodo, o ``(None, None)`` si no se pidió ninguno (histórico)."""
    if p.origen == "defecto":
        return None, None
    return p.fecha_desde, p.fecha_hasta


def _milestone_out(m) -> dict:
    return {
        "id": m.id, "name": m.name, "description": m.description,
        "due_date": str(m.due_date) if m.due_date else None,
        "completed_date": str(m.completed_date) if m.completed_date else None,
        "billing_amount": m.billing_amount, "billing_pct": m.billing_pct,
        "is_billed": m.is_billed, "billed_at": str(m.billed_at) if m.billed_at else None,
        "is_completed": m.is_completed, "sort_order": m.sort_order,
    }


def _cartera(db: Session, usuario: User, status, client_kind, date_from, date_to, response: Response = None) -> list:
    """`_rentabilidad_de_todos` del resumen precalculado (PENDIENTE 147, `resumenes_precalculados`) si vale; si no, en
    vivo y guardado; sin resumen (apagado, sin Redis, vista de plataforma), desde la caché del panel. La hora del
    cálculo va en la cabecera `X-Calculado-En`."""
    from app.services import resumenes_precalculados as resumenes
    datos, calculado_en = resumenes.servir(
        db, "rentabilidad.cartera",
        {"estado": status, "tipo_de_cliente": client_kind, "desde": date_from, "hasta": date_to},
        lambda: con_cache_del_panel(
            _CACHE, db, getattr(usuario, "organization_id", None),
            lambda: _rentabilidad_de_todos(db, status, client_kind, date_from, date_to),
            estado=status, tipo_de_cliente=client_kind, desde=str(date_from), hasta=str(date_to)))
    if response is not None:
        response.headers.update(resumenes.cabecera(calculado_en))
    return datos


def _rentabilidad_de_todos(db: Session, status, client_kind, date_from, date_to) -> list:
    """Rentabilidad de cada proyecto (lista de dicts). PENDIENTE 79 (pieza 8): lectura pesada (el histórico entero
    sin periodo), en la réplica si la hay (app/db/lectura.py); no escribe nada. El cálculo vive en
    `resumenes_precalculados.cartera_de_rentabilidad` (PENDIENTE 147: también lo hace la tarea)."""
    with sesion_de_lectura(db, "profitability.summary") as lectura:
        return cartera_de_rentabilidad(lectura, status, client_kind, date_from, date_to)


@router.get("/summary", summary="Rentabilidad de todos los proyectos")
def get_profitability_summary(
    status: Optional[str] = None,
    client_kind: Optional[str] = Query(None, pattern="^(externo|interno)$"),  # rev. 193: clientes internos
    # Periodo libre (16-11-2026): `date_from`/`date_to` (inclusivos) siguen
    # valiendo. Sin periodo, el histórico completo (como antes).
    p: Periodo = Depends(_PERIODO),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("finanzas.gestionar")),  # auditoria 2026-11: las dos pantallas son de admin y PM,
    response: Response = None,
):
    date_from, date_to = _fechas(p)
    results = _cartera(db, current_user, status, client_kind, date_from, date_to, response)

    total_revenue = sum(r["billing_revenue"] for r in results)
    total_cost = sum(r["total_cost"] for r in results)
    total_margin = total_revenue - total_cost
    portfolio_margin_pct = (total_margin / total_revenue * 100) if total_revenue > 0 else 0

    return APIResponse.ok(data={
        "projects": sorted(results, key=lambda x: x["gross_margin"]),
        "portfolio": {
            "total_revenue": round(total_revenue, 2),
            "total_cost": round(total_cost, 2),
            "total_margin": round(total_margin, 2),
            "margin_pct": round(portfolio_margin_pct, 1),
            "project_count": len(results),
            "billable_projects": sum(1 for r in results if r["is_billable"]),
        },
        "periodo": None if date_from is None else p.a_dict(),
    })


@router.get("/projects", summary="Lista de proyectos con datos de rentabilidad (para dashboards)")
def get_profitability_projects(
    status: Optional[str] = None,
    client_kind: Optional[str] = Query(None, pattern="^(externo|interno)$"),  # rev. 193: clientes internos
    # Periodo libre (16-11-2026): `date_from`/`date_to` (inclusivos) siguen
    # valiendo. Sin periodo, el histórico completo (como antes).
    p: Periodo = Depends(_PERIODO),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("finanzas.gestionar")),  # auditoria 2026-11: margenes, no para cualquier empleado,
    response: Response = None,
):
    """Returns a flat list of projects with profitability metrics (margin_pct, revenue, cost, etc.)."""
    date_from, date_to = _fechas(p)
    results = _cartera(db, current_user, status, client_kind, date_from, date_to, response)

    return APIListResponse.ok(items=sorted(results, key=lambda x: -(x.get("gross_margin") or 0)))


@router.get("/{project_id}", summary="Rentabilidad detallada de un proyecto")
def get_project_profitability(
    project_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("finanzas.gestionar")),
    response: Response = None,
):

    project = profitability_service.get_project(db, project_id)
    if not project:
        raise error_http(404, "no_encontrado", detail="Proyecto no encontrado", que="proyecto")

    base = profitability_service.calc_project_profitability(project, db)

    by_person = profitability_service.get_imputations_by_person(db, project_id)
    by_day_rows = profitability_service.get_imputations_by_day(db, project_id)

    weekly: dict = {}
    for row in by_day_rows:
        d = row.date if hasattr(row, 'date') else row[0]
        if isinstance(d, str):
            d = date.fromisoformat(d)
        ws = d - timedelta(days=d.weekday())
        key = str(ws)
        if key not in weekly:
            weekly[key] = {"week": key, "hours": 0, "cost": 0}
        weekly[key]["hours"] += getattr(row, 'hours', 0) or 0
        weekly[key]["cost"] += getattr(row, 'cost', 0) or 0

    milestones = profitability_service.list_milestones(db, project_id)

    por_hora = (base["billing_revenue"] / base["total_hours"] if base["total_hours"] else 0.0) \
        if va_por_contrato(project) else float(project.billing_rate or 0)
    base["by_person"] = [{
        "user_id": r.user_id,
        "user_name": r.full_name,
        "hours": round(r.hours or 0, 1),
        "cost": round(r.cost or 0, 2),
        # PENDIENTE 173: a precio cerrado o con cuota, su parte del ingreso según sus horas.
        "billing": round((r.hours or 0) * por_hora, 2),
    } for r in by_person]

    base["by_week"] = sorted(weekly.values(), key=lambda x: x["week"])

    base["milestones"] = [{
        "id": m.id,
        "name": m.name,
        "due_date": str(m.due_date) if m.due_date else None,
        "completed_date": str(m.completed_date) if m.completed_date else None,
        "billing_amount": m.billing_amount,
        "billing_pct": m.billing_pct,
        "is_completed": m.is_completed,
        "is_billed": m.is_billed,
        "billed_at": str(m.billed_at) if m.billed_at else None,
    } for m in milestones]

    return APIResponse.ok(data=base)


# ── Milestones ────────────────────────────────────────────────────────────────

@router.get("/{project_id}/milestones", summary="Hitos de un proyecto")
def get_milestones(
    project_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("finanzas.gestionar")),
    response: Response = None,
):
    milestones = profitability_service.list_milestones(db, project_id)
    return APIListResponse.ok(items=[_milestone_out(m) for m in milestones])


@router.post("/{project_id}/milestones", summary="Crear hito")
def create_milestone(
    project_id: str,
    payload: MilestoneIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("finanzas.gestionar")),  # auditoria 2026-09: dominio: margenes e hitos de facturacion
):
    m = profitability_service.create_milestone(db, project_id, payload.model_dump())
    return APIResponse.ok(data=_milestone_out(m))


@router.patch("/{project_id}/milestones/{milestone_id}", summary="Actualizar hito")
def update_milestone(
    project_id: str,
    milestone_id: str,
    payload: MilestoneUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("finanzas.gestionar")),  # auditoria 2026-09: dominio: margenes e hitos de facturacion
):
    m = profitability_service.get_milestone(db, milestone_id, project_id)
    if not m:
        raise error_http(404, "no_encontrado", detail="Hito no encontrado", que="hito")
    cambios = payload.model_dump(exclude_unset=True)
    # Revisión 2026-11: un único flujo de facturación por hitos. Facturar sólo
    # lo hace la factura que genera Facturación por hitos; completar y reabrir
    # pasan por su servicio (estado de facturación e ingresos ASC 606).
    if "is_billed" in cambios or "billed_at" in cambios:
        raise error_http(400, "hito_se_factura_por_hitos")
    if "billing_amount" in cambios and m.billing_status in ("pending_approval", "approved", "invoiced"):
        raise error_http(400, "hito_importe_no_editable", estado=m.billing_status)
    completar = cambios.pop("is_completed", None)
    cambios.pop("completed_date", None)
    from app.services import milestone_service
    if completar is True and not m.is_completed:
        milestone_service.complete_milestone(m.id, current_user, db)
    elif completar is False and m.is_completed:
        milestone_service.uncomplete_milestone(m.id, current_user, db)
    if cambios:
        m = profitability_service.update_milestone(db, m, cambios)
    db.refresh(m)
    return APIResponse.ok(data=_milestone_out(m))


@router.delete("/{project_id}/milestones/{milestone_id}", summary="Eliminar hito")
def delete_milestone(
    project_id: str,
    milestone_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("finanzas.gestionar")),  # auditoria 2026-09: dominio: margenes e hitos de facturacion
):
    m = profitability_service.get_milestone(db, milestone_id, project_id)
    if not m:
        raise error_http(404, "no_encontrado", detail="Hito no encontrado", que="hito")
    enforce_abac(db, current_user, "project_milestone", milestone_id, action="delete")
    try:
        profitability_service.delete_milestone(db, m)
    except ValueError as e:
        raise desde_valor(400, e)
    return APIResponse.ok(data={"ok": True, "message": texto("ok.hito_eliminado")})
