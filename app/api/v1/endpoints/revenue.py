"""
revenue.py — ASC 606 / IFRS 15 Revenue Recognition endpoints.

Prefix: /revenue-recognition  (set in delivery.py)

Routes:
  Contracts:
    GET    /contracts
    POST   /contracts
    GET    /contracts/{id}
    PATCH  /contracts/{id}
    DELETE /contracts/{id}

  Obligations (per contract):
    GET    /contracts/{id}/obligations
    POST   /contracts/{id}/obligations
    PATCH  /obligations/{id}
    DELETE /obligations/{id}

  Entries:
    GET    /entries
    POST   /entries/{id}/reverse

  Period Close:
    GET    /period-closes
    POST   /period-closes
    DELETE /period-closes/{year}/{month}

  Recognition:
    POST   /run-monthly          — manual trigger (normally run by Celery)

  Dashboard:
    GET    /dashboard
"""
from fastapi import APIRouter, Body, Depends, Query, Response
from sqlalchemy.orm import Session
from typing import Optional

from app.db.session import get_db
from app.core.deps import get_current_user, requiere_capacidad
from app.models.user import User
from app.schemas.revenue import ContratoDeIngresosEdicionIn
from app.core.abac_enforce import enforce_abac
from app.core.paginacion import Pagina, Paginacion, lista_paginada, paginacion
from app.core.responses import APIListResponse, APIResponse
from app.services import revenue_service as svc
from app.core import timeutil
from app.core.codigos_de_error import error_http
from app.services.textos_de_salida import texto as _texto

router = APIRouter(tags=["Revenue Recognition"])


# ── Contracts ──────────────────────────────────────────────────────────────────

@router.get("/contracts", summary="Listar contratos ASC 606")
def list_contracts(
    project_id: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    contracts = svc.list_contracts(db, project_id=project_id)
    return APIListResponse.ok(items=[svc._serialize_contract(c) for c in contracts])


@router.post("/contracts", summary="Crear contrato ASC 606")
def create_contract(
    payload: dict = Body(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("finanzas.responsables")),
):
    c = svc.create_contract(db, organization_id=current_user.organization_id, data=payload)
    return APIResponse.ok(data=svc._serialize_contract(c))


@router.get("/contracts/{contract_id}", summary="Detalle de contrato ASC 606")
def get_contract(
    contract_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    c = svc.get_contract(db, contract_id)
    return APIResponse.ok(data=svc._serialize_contract(c))


@router.patch("/contracts/{contract_id}", summary="Actualizar contrato ASC 606")
def update_contract(
    contract_id: str,
    payload: ContratoDeIngresosEdicionIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("finanzas.responsables")),
):
    c = svc.update_contract(db, contract_id, payload.model_dump(exclude_unset=True), current_user)
    return APIResponse.ok(data=svc._serialize_contract(c))


@router.delete("/contracts/{contract_id}", summary="Eliminar contrato ASC 606")
def delete_contract(
    contract_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("finanzas.responsables")),
):
    enforce_abac(db, current_user, "revenue_contract", contract_id, action="delete")
    svc.delete_contract(db, contract_id)
    return APIResponse.ok(data={"ok": True})


# ── Obligations ────────────────────────────────────────────────────────────────

@router.get("/contracts/{contract_id}/obligations", summary="Listar obligaciones de desempeño")
def list_obligations(
    contract_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    obs = svc.list_obligations(db, contract_id)
    return APIListResponse.ok(items=[svc._serialize_obligation(ob) for ob in obs])


@router.post("/contracts/{contract_id}/obligations", summary="Crear obligación de desempeño")
def create_obligation(
    contract_id: str,
    payload: dict = Body(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("finanzas.responsables")),
):
    ob = svc.create_obligation(db, contract_id, payload)
    return APIResponse.ok(data=svc._serialize_obligation(ob))


@router.patch("/obligations/{obligation_id}", summary="Actualizar obligación de desempeño")
def update_obligation(
    obligation_id: str,
    payload: dict = Body(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("finanzas.responsables")),
):
    ob = svc.update_obligation(db, obligation_id, payload, current_user)
    return APIResponse.ok(data=svc._serialize_obligation(ob))


@router.delete("/obligations/{obligation_id}", summary="Eliminar obligación de desempeño")
def delete_obligation(
    obligation_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("finanzas.responsables")),
):
    enforce_abac(db, current_user, "revenue_obligation", obligation_id, action="delete")
    svc.delete_obligation(db, obligation_id)
    return APIResponse.ok(data={"ok": True})


# ── Entries ────────────────────────────────────────────────────────────────────

@router.get("/entries", summary="Listar entradas contables de reconocimiento")
def list_entries(
    contract_id: Optional[str] = None,
    year: Optional[int] = None,
    month: Optional[int] = None,
    response: Response = None,
    pagina: Paginacion = Depends(paginacion),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    entries = svc.list_entries(db, contract_id=contract_id, year=year, month=month, pagina=pagina)
    return lista_paginada(response, Pagina(
        items=svc.serialize_entries(db, entries.items), total=entries.total, pagina=entries.pagina))


@router.post("/entries/{entry_id}/reverse", summary="Revertir entrada contable")
def reverse_entry(
    entry_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("finanzas.responsables")),
):
    rev = svc.reverse_entry(db, entry_id, current_user.id)
    return APIResponse.ok(data=svc._serialize_entry(rev))


# ── Period Close ───────────────────────────────────────────────────────────────

@router.get("/period-closes", summary="Listar cierres contables")
def list_period_closes(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    closes = svc.list_period_closes(db)
    return APIListResponse.ok(items=svc.serialize_period_closes(db, closes))


@router.post("/period-closes", summary="Cerrar período contable")
def close_period(
    payload: dict = Body(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("finanzas.responsables")),
):
    year = payload.get("year")
    month = payload.get("month")
    notes = payload.get("notes")
    if not year or not month:
        raise error_http(400, "campos_obligatorios", detail="Se requieren year y month", campos="year, month")
    pc = svc.close_period(db, current_user.organization_id, int(year), int(month), current_user.id, notes)
    return APIResponse.ok(data=svc._serialize_period_close(pc))


@router.delete("/period-closes/{year}/{month}", summary="Reabrir período contable")
def reopen_period(
    year: int,
    month: int,
    motivo: Optional[str] = Query(default=None, max_length=2000, description="Motivo de la reapertura (PENDIENTE 54)"),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("finanzas.responsables")),
):
    enforce_abac(db, current_user, "revenue_period_close", f"{year}-{month}", action="delete")
    # PENDIENTE 54 (docs/CIERRE_DE_PERIODOS.md): ya no se reabre directo; se pide la reapertura y la aprueba otra
    # persona con `cierre.aprobar` (SoD). Antes reabría quien lo pedía, sin segunda persona.
    from app.services import cierre_de_periodos
    pedida = cierre_de_periodos.pedir_reapertura(db, current_user, "ingresos", year, month,
                                                 motivo or _texto("cierre.motivo_desde_ingresos"))
    return APIResponse.ok(data={"ok": True, "pendiente": True, "reapertura": pedida["codigo"]})


# ── Manual recognition trigger ─────────────────────────────────────────────────

@router.post("/run-monthly", summary="Ejecutar reconocimiento mensual manualmente")
def run_monthly(
    payload: dict = Body(default={}),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("finanzas.responsables")),
):
    today = timeutil.today()
    year  = int(payload.get("year",  today.year))
    month = int(payload.get("month", today.month))
    result = svc.run_monthly_recognition(db, year, month, user_id=current_user.id)
    return APIResponse.ok(data=result)


# ── Dashboard ──────────────────────────────────────────────────────────────────

@router.get("/dashboard", summary="Dashboard ASC 606 — reconocido y diferido por mes")
def asc606_dashboard(
    year: Optional[int] = Query(None, ge=1900, le=9999),
    # PENDIENTE 167 (25-12-2026): con tope. Sin él, una petición con un número enorme agotaba la memoria de la API.
    months: int = Query(12, ge=1, le=12),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("finanzas.ver")),
):
    y = year or timeutil.today().year
    return APIResponse.ok(data=svc.get_asc606_dashboard(db, y, months))
