import logging
from datetime import date
from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.constantes import MAX_TAMANO_DE_PAGINA
from app.core.deps import get_db, requiere_capacidad
from app.core.responses import APIResponse
from app.models.user import User
from app.core.codigos_de_error import error_http

router = APIRouter(tags=["Currency"])


@router.post("/currency/sync-ecb", summary="Sync ECB daily exchange rates (admin)")
def sync_ecb_exchange_rates(
    force: bool = Query(default=False, description="Re-sync even if today's rates already exist"),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("divisas.administrar")),
):
    from app.services.exchange_rate_service import sync_ecb_rates

    # Segunda auditoria 2026-11 (n.º 20): la descarga del BCE va al worker. Con
    # cola: 202 `{status: "queued"}` (un fallo queda en el log del worker, ya no
    # es un 502). Sin cola, como siempre.
    from app.core.segundo_plano import EN_COLA, encolar, respuesta_en_cola
    from app.services.audit import audit_log
    audit_log(db, current_user, "SYNC", "exchange_rates", None, "BCE", new_values={"force": force})  # PENDIENTE 77
    db.commit()
    result = encolar(sync_ecb_rates, force=force, _sesion=db)
    if result is EN_COLA:
        return respuesta_en_cola()
    if not result.get("ok"):
        logging.getLogger(__name__).warning("Sync ECB: %s", result.get("error"))
        raise error_http(502, "servicio_externo_fallo", servicio="ECB")
    return APIResponse.ok(data=result)


@router.post("/currency/sync-openexchangerates", summary="Sync OpenExchangeRates (admin)")
def sync_openexchangerates(
    base: str = Query(default="USD"),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("divisas.administrar")),
):
    from app.services.integration_credentials_service import get_credential
    app_id = get_credential(db, "open_exchange_rates", "app_id", org_id=getattr(current_user, "organization_id", None))
    if not app_id:
        raise error_http(503, "currency_sin_app_id", detail="OPEN_EXCHANGE_RATES_APP_ID no configurado. Edita en Settings → Sistema → Credenciales → OpenExchangeRates, o defínelo en .env.")

    from app.services.exchange_rate_service import sync_openexchangerates as _sync

    result = _sync(db, app_id=app_id, base=base.upper())
    if not result.get("ok"):
        logging.getLogger(__name__).warning("Sync OpenExchangeRates: %s", result.get("error"))
        raise error_http(502, "servicio_externo_fallo", servicio="OpenExchangeRates")
    return APIResponse.ok(data=result)


# ── PENDIENTE 77: Configuración → Divisas (docs/PRESUPUESTOS_Y_DIVISAS.md) ─────────────────────────

@router.get("/currency/estado", summary="Estado de los tipos de cambio (última actualización, aviso de tipos antiguos)")
def estado_de_divisas(
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("divisas.usar")),
):
    from app.services.exchange_rate_service import estado
    return APIResponse.ok(data=estado(db))


@router.get("/currency/tipos", summary="Tabla de tipos de cambio con buscador y páginas")
def tabla_de_tipos(
    q: str = Query(default="", max_length=20),
    pagina: int = Query(default=1, ge=1),
    por_pagina: int = Query(default=50, ge=1, le=MAX_TAMANO_DE_PAGINA),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("divisas.usar")),
):
    from app.services.exchange_rate_service import buscar
    return APIResponse.ok(data=buscar(db, q, pagina, por_pagina))


@router.post("/currency/cargar-historico", summary="Cargar el histórico del BCE (idempotente)")
def cargar_historico(
    desde: Optional[date] = Query(default=None, description="Primer día (vacío: EXCHANGE_RATES_HISTORY_FROM)"),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("divisas.administrar")),
):
    from app.core.segundo_plano import EN_COLA, encolar, respuesta_en_cola
    from app.services.audit import audit_log
    from app.services.exchange_rate_service import cargar_historico_bce
    audit_log(db, current_user, "SYNC", "exchange_rates", None, "BCE histórico",
              new_values={"desde": str(desde) if desde else None})
    db.commit()
    result = encolar(cargar_historico_bce, desde=str(desde) if desde else None, _sesion=db)
    if result is EN_COLA:
        return respuesta_en_cola()
    if not result.get("ok"):
        logging.getLogger(__name__).warning("Histórico BCE: %s", result.get("error"))
        raise error_http(502, "servicio_externo_fallo", servicio="ECB")
    return APIResponse.ok(data=result)
