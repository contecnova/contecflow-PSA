from fastapi import APIRouter, Depends, Body, Query
from sqlalchemy.orm import Session
from typing import Optional
from datetime import date

from app.db.lectura import sesion_de_lectura
from app.db.session import get_db
from app.core.deps import get_current_user, requiere_capacidad
from app.core.periodo import SIN_HORA, Periodo, periodo
from app.core.responses import APIListResponse, APIResponse
from app.models.user import User
from app.schemas import DashboardKPIs, ProjectHealthItem, ResourceLoadItem
from app.services.dashboard_service import (
    get_global_kpis,
    get_projects_health as svc_get_projects_health,
    get_resource_load,
    get_profitability,
    get_team_productivity,
)

from app.api.v1.ruta_rgpd import RutaConRgpd
router = APIRouter(route_class=RutaConRgpd)  # PENDIENTE 7b: sin las personas fuera de la analítica

#: Periodo libre (16-11-2026): imputaciones por día de calendario (sin hora),
#: totales (sin serie). `date_from`/`date_to` (inclusivos) siguen valiendo.
_PERIODO = periodo(dias_por_defecto=30, granularidades=SIN_HORA, serie=False,
                   alias_desde=("date_from",), alias_hasta=("date_to",))


def _fechas(p: Periodo):
    """Días inclusivos, o ``(None, None)`` sin periodo pedido (el defecto de cada informe)."""
    if p.origen == "defecto":
        return None, None
    return p.fecha_desde, p.fecha_hasta


@router.get("/kpis", response_model=APIResponse[DashboardKPIs], summary="KPIs globales para dirección")
def get_kpis(
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("panel.administrar")),
):
    # PENDIENTE 79 (pieza 8): lecturas pesadas, en la réplica si la hay (app/db/lectura.py).
    with sesion_de_lectura(db, "dashboard.kpis") as lectura:
        return APIResponse.ok(data=get_global_kpis(lectura, current_user))


@router.get("/projects-health", response_model=APIListResponse[ProjectHealthItem], summary="Salud de todos los proyectos")
def projects_health_endpoint(
    client_kind: Optional[str] = Query(None, pattern="^(externo|interno)$"),  # rev. 193: clientes internos
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("panel.gestionar")),
):
    from app.services.clientes_internos.unidades import filtrar_por_proyecto
    with sesion_de_lectura(db, "dashboard.projects-health") as lectura:
        items = filtrar_por_proyecto(lectura, svc_get_projects_health(lectura, current_user), client_kind)
        return APIListResponse.ok(items=items, total=len(items))


@router.get("/resource-load", response_model=APIListResponse[ResourceLoadItem], summary="Carga detallada por recurso")
def get_resource_load_endpoint(
    week_start: Optional[date] = None,
    department: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("panel.gestionar")),
):
    with sesion_de_lectura(db, "dashboard.resource-load") as lectura:
        items = get_resource_load(week_start, department, lectura, current_user)
        return APIListResponse.ok(items=items, total=len(items))


@router.get("/profitability", summary="Rentabilidad por proyecto (solo admin)")
def get_profitability_endpoint(
    # Sin periodo: el histórico completo, como antes.
    p: Periodo = Depends(_PERIODO),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("panel.administrar")),
):
    date_from, date_to = _fechas(p)
    with sesion_de_lectura(db, "dashboard.profitability") as lectura:
        return APIResponse.ok(data=get_profitability(date_from, date_to, lectura, current_user))


@router.get("/productivity/team", summary="Productividad del equipo completo")
def get_team_productivity_endpoint(
    # Sin periodo: del día 1 del mes a hoy, como antes.
    p: Periodo = Depends(_PERIODO),
    department: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("panel.gestionar")),
):
    date_from, date_to = _fechas(p)
    datos = get_team_productivity(date_from, date_to, department, db, current_user)
    return APIResponse.ok(data={**datos, "periodo": None if date_from is None else p.a_dict()})


# ── Dashboard seed por rol ────────────────────────────────────────────────────

ROLE_DASHBOARD_SEEDS = {
    "admin": {
        "visible": ["kpis", "health", "team", "pipeline", "clients", "alerts", "hours", "activity", "tasks", "docs"],
        "order":   ["kpis", "health", "team", "pipeline", "clients", "alerts", "hours", "activity", "tasks", "docs"],
    },
    "pm": {
        "visible": ["kpis", "health", "tasks", "team", "hours", "activity", "alerts", "docs"],
        "order":   ["kpis", "health", "tasks", "team", "hours", "activity", "alerts", "docs"],
    },
    "hr": {
        "visible": ["team", "hours", "activity", "tasks"],
        "order":   ["team", "hours", "activity", "tasks"],
    },
    "employee": {
        "visible": ["tasks", "hours", "activity"],
        "order":   ["tasks", "hours", "activity"],
    },
    "team_lead": {
        "visible": ["kpis", "tasks", "team", "hours", "alerts", "activity"],
        "order":   ["kpis", "tasks", "team", "hours", "alerts", "activity"],
    },
}

@router.get("/seed-config")
def get_dashboard_seed(current_user: User = Depends(get_current_user)):
    role = getattr(current_user, "role", "employee")
    if hasattr(role, "value"):
        role = role.value
    seed = ROLE_DASHBOARD_SEEDS.get(role) or ROLE_DASHBOARD_SEEDS["employee"]
    return APIResponse.ok(data={"role": role, "config": seed})


_dashboard_widgets: dict = {}  # keyed by user_id for per-user isolation
_dashboard_widgets_lock = __import__("threading").Lock()


@router.post("/widgets", summary="Add dashboard widget", status_code=201)
def add_dashboard_widget(
    payload: dict = Body(...),
    current_user: User = Depends(get_current_user),
):
    with _dashboard_widgets_lock:
        user_widgets = _dashboard_widgets.setdefault(current_user.id, [])
        widget = {"id": len(user_widgets) + 1, **payload}
        user_widgets.append(widget)
    return APIResponse.ok(data=widget)


@router.patch("/widgets/reorder", summary="Reorder dashboard widgets")
def reorder_dashboard_widgets(
    payload: dict = Body(...),
    current_user: User = Depends(get_current_user),
):
    return APIResponse.ok(data={"ok": True, "order": payload.get("order", [])})
