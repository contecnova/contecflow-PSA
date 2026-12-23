from datetime import date
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.deps import (
    get_current_user,
    requiere_capacidad,
)
from app.db.session import get_db
from app.models.billing_reports import InvoiceStatus
from app.models.user import User
from app.services import currency_rates_service
from app.schemas.currency_rates import ExchangeRateCreate
from app.core.responses import APIListResponse, APIResponse
from app.core import dinero, timeutil
from app.core.codigos_de_error import error_http
from app.core.topes_de_texto import largo_de_columna
from app.schemas._fechas import FechaOpcional
from app.services.settings_service.por_empresa import moneda_de_empresa

router = APIRouter()


class ConvertCurrencyRequest(BaseModel):
    amount: float
    from_currency: str = Field(max_length=largo_de_columna("exchange_rates.from_currency"))
    to_currency: str = Field(max_length=largo_de_columna("exchange_rates.to_currency"))
    as_of_date: FechaOpcional = Field(default=None, alias="date")

    model_config = {
        "populate_by_name": True,
    }


def _validate_currency_code(code: str) -> str:
    normalized = (code or "").upper().strip()
    if len(normalized) != 3 or not normalized.isalpha():
        raise error_http(422, "moneda_codigo_no_valido", detail="Currency codes must be 3-letter ISO values")
    return normalized


@router.get("/currency/rates", summary="List exchange rates")
def list_exchange_rates(
    base_currency: Optional[str] = Query(None),
    target_currency: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rates = currency_rates_service.list_exchange_rates(db, base_currency, target_currency)
    from app.services.exchange_rate_service import es_propio
    items = [
        {
            "id": r.id,
            "own": es_propio(db, r),
            "from_currency": r.from_currency,
            "to_currency": r.to_currency,
            "rate": r.rate,
            "effective_date": str(r.effective_date),
            "source": r.source,
        }
        for r in rates
    ]
    return APIListResponse.ok(items=items, total=len(items))


@router.post("/currency/rates", summary="Create/update exchange rate", status_code=201)
def upsert_exchange_rate(
    payload: ExchangeRateCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("divisas.administrar")),
):
    from_c = _validate_currency_code(payload.from_currency)
    to_c = _validate_currency_code(payload.to_currency)
    if payload.rate <= 0:
        raise error_http(400, "tipo_cambio_no_positivo", detail="Rate must be positive")
    eff = payload.effective_date or timeutil.today()
    rate_obj, created = currency_rates_service.registrar_tipo_de_cambio(
        db,
        current_user,
        from_currency=from_c,
        to_currency=to_c,
        rate=payload.rate,
        effective_date=eff,
        source=payload.source or "manual",
    )
    if created:
        return APIResponse.ok(data={
            "id": rate_obj.id,
            "from_currency": rate_obj.from_currency,
            "to_currency": rate_obj.to_currency,
            "rate": rate_obj.rate,
            "effective_date": str(rate_obj.effective_date),
            "source": rate_obj.source,
            "created": True,
        })
    return APIResponse.ok(data={
        "id": rate_obj.id,
        "from_currency": rate_obj.from_currency,
        "to_currency": rate_obj.to_currency,
        "rate": rate_obj.rate,
        "effective_date": str(rate_obj.effective_date),
        "source": rate_obj.source,
        "updated": True,
    })


@router.delete("/currency/rates/{rate_id}", summary="Borrar un tipo de cambio propio de la empresa")
def delete_exchange_rate(
    rate_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("divisas.administrar")),
):
    currency_rates_service.borrar_tipo_de_cambio(db, current_user, rate_id)
    return APIResponse.ok(data={"ok": True})


def _convert_currency_impl(
    *,
    amount: float,
    from_currency: str,
    to_currency: str,
    as_of_date: Optional[date],
    db: Session,
    current_user: User,
):
    from_c = _validate_currency_code(from_currency)
    to_c = _validate_currency_code(to_currency)
    if amount < 0:
        raise error_http(422, "importe_negativo", detail="Amount must be non-negative")

    if from_c == to_c:
        return {
            "amount": amount,
            "from": from_c,
            "to": to_c,
            "rate": 1.0,
            "converted": amount,
            "converted_amount": amount,
        }

    ref_date = as_of_date or timeutil.today()
    snapshot = currency_rates_service.resolve_rate_with_snapshot(db, from_c, to_c, ref_date)
    if snapshot["source"] == "fallback":
        raise error_http(404, "tipo_cambio_no_encontrado", detail=f"No exchange rate found for {from_c}->{to_c}", origen=from_c, destino=to_c)

    converted = amount * snapshot["rate"]
    currency_rates_service.registrar_conversion(
        db,
        organization_id=getattr(current_user, "organization_id", None),
        entity_type="currency_conversion",
        entity_id=str(uuid.uuid4()),
        from_currency=from_c,
        to_currency=to_c,
        original_amount=amount,
        converted_amount=round(converted, 2),
        rate_used=float(snapshot["rate"]),
        rate_date=date.fromisoformat(snapshot["rate_date"]),
    )

    return {
        "amount": amount,
        "from": from_c,
        "to": to_c,
        "rate": round(float(snapshot["rate"]), 6),
        "converted": round(converted, 2),
        "converted_amount": round(converted, 2),
        "rate_date": snapshot["rate_date"],
        "source": snapshot["source"],
        "rate_id": snapshot["rate_id"],
    }


@router.get("/currency/convert", summary="Convert amount between currencies")
def convert_currency(
    amount: float = Query(...),
    from_currency: str = Query(...),
    to_currency: str = Query(...),
    as_of_date: Optional[date] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("divisas.usar")),  # PENDIENTE 55 [A2]: como el POST
):
    return APIResponse.ok(data=_convert_currency_impl(
        amount=amount,
        from_currency=from_currency,
        to_currency=to_currency,
        as_of_date=as_of_date,
        db=db,
        current_user=current_user,
    ))


@router.post("/currency/convert", summary="Convert amount between currencies (legacy POST)")
def convert_currency_post(
    payload: ConvertCurrencyRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("divisas.usar")),  # auditoria 2026-09: excepcion revisada: una conversion es un calculo
):
    return APIResponse.ok(data=_convert_currency_impl(
        amount=payload.amount,
        from_currency=payload.from_currency,
        to_currency=payload.to_currency,
        as_of_date=payload.as_of_date,
        db=db,
        current_user=current_user,
    ))


@router.get("/currency/report", summary="Multi-currency consolidated report")
def multicurrency_report(
    report_currency: Optional[str] = Query(default=None, description="Target currency for consolidation (default: the company's)"),
    as_of_date: Optional[date] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("divisas.gestionar")),
):
    ref_date = as_of_date or timeutil.today()
    # 18-11-2026: sin moneda pedida, la de la empresa (antes la global del entorno).
    target = (report_currency or moneda_de_empresa(db)).upper()

    # Auditoría 22-11-2026 (A41): sin tipo ya no es 1,0 en silencio; el par que
    # falta sale en `missing_rates` (y el importe se cuenta 1:1, avisado).
    def _get_rate(from_c: str) -> float:
        return currency_rates_service.tipo_o_aviso(db, from_c, target, ref_date)

    invoices, expenses = currency_rates_service.get_report_data(db, target, ref_date)
    faltan_ctx = currency_rates_service.TiposQueFaltan()
    faltan = faltan_ctx.__enter__()

    # PENDIENTE 105: cada importe convertido y redondeado en Decimal (`app/core/dinero.py`); las sumas, exactas.
    def _en_destino(importe, moneda):
        return dinero.convertir(importe or 0, _get_rate(moneda or target))

    inv_total = dinero.sumar(_en_destino(i.total, i.currency) for i in invoices)
    inv_paid = dinero.sumar(_en_destino(i.total, i.currency) for i in invoices if i.status == InvoiceStatus.paid)
    exp_total = dinero.sumar(_en_destino(e.amount, e.currency) for e in expenses if e.status in ("approved", "paid"))

    currencies_seen = set(i.currency for i in invoices if i.currency) | set(e.currency for e in expenses if e.currency)
    breakdown = []
    for curr in sorted(currencies_seen):
        rate = _get_rate(curr)
        breakdown.append(
            {
                "currency": curr,
                "rate_to_target": rate,
                "invoices_total": dinero.a_float(dinero.sumar(i.total for i in invoices if i.currency == curr)),
                "invoices_in_target": dinero.a_float(dinero.sumar(
                    dinero.convertir(i.total or 0, rate) for i in invoices if i.currency == curr)),
                "expenses_total": dinero.a_float(dinero.sumar(
                    e.amount for e in expenses if e.currency == curr and e.status in ("approved", "paid"))),
            }
        )

    faltan_ctx.__exit__(None, None, None)
    return APIResponse.ok(data={
        "report_currency": target,
        "as_of_date": str(ref_date),
        "consolidated": {
            "total_invoiced": dinero.a_float(inv_total),
            "total_paid": dinero.a_float(inv_paid),
            "total_outstanding": dinero.a_float(inv_total - inv_paid),
            "total_expenses": dinero.a_float(exp_total),
        },
        "by_currency": breakdown,
        "missing_rates": sorted(faltan),
    })
