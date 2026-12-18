"""Facturas recurrentes: plantillas y generacion periodica.

Parte de `app.services.bookings_service` (auditoria 2026-11, #24): se partio por responsabilidad
sin cambiar el codigo. El paquete reexporta todos los nombres.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from app.models.billing_reports import Invoice, InvoiceLine
from app.models.bookings import RecurringFrequency, RecurringInvoice
from sqlalchemy.orm import joinedload
from app.core import timeutil
from app.core.asignacion import es_asignable
from app.core.errores import ErrorDeDominio

from app.services.bookings_service._comun import logger
from app.core.codigos_de_error import error


def _valor(v):
    return v.value if hasattr(v, "value") else v


def serialize_recurring(r) -> dict:
    return {
        "id": r.id, "name": r.name,
        "project_id": r.project_id,
        "project_code": r.project.code if r.project else None,
        "project_name": r.project.name if r.project else None,
        "contract_id": r.contract_id,
        "frequency": _valor(r.frequency),
        "next_date": str(r.next_date) if r.next_date else None,
        "end_date": str(r.end_date) if r.end_date else None,
        "is_active": r.is_active,
        "client_name": r.client_name,
        "client_email": r.client_email,
        "client_vat": r.client_vat,
        "amount": r.amount, "tax_rate": r.tax_rate,
        "total": round(r.amount * (1 + r.tax_rate / 100), 2),
        "currency": r.currency,
        "description": r.description,
        "payment_terms_days": r.payment_terms_days,
        "last_generated_at": str(r.last_generated_at)[:10] if r.last_generated_at else None,
        "total_generated": r.total_generated or 0,
    }


# ── Recurring Invoices ────────────────────────────────────────────────────────

def opciones_de_recurrentes(db) -> dict:
    """PENDIENTE 90: los valores cerrados de la pantalla los da el servidor (frecuencias del enumerado, monedas y
    valores por defecto de la empresa)."""
    from app.services.settings_service.por_empresa import iva_de_empresa, moneda_de_empresa
    from app.services.settings_service.runtime import monedas
    return {
        "frequencies": [f.value for f in RecurringFrequency],
        "currencies": monedas(db, db.info.get("organization_id")),
        "default_currency": moneda_de_empresa(db),
        "default_tax_rate": iva_de_empresa(db),
    }


def list_recurring_records(db) -> list:
    # Una consulta: la plantilla y su proyecto (código y nombre); la empresa la filtra la sesión.
    items = db.query(RecurringInvoice).options(joinedload(RecurringInvoice.project)).order_by(RecurringInvoice.next_date).all()
    return [serialize_recurring(r) for r in items]


def _validar(db, datos: dict) -> dict:
    """PENDIENTE 90: proyecto y contrato de la empresa (la sesión filtra: si no se ve, 404), moneda de las de la empresa
    y fin no anterior a la próxima emisión. Devuelve los datos con la moneda en mayúsculas."""
    from app.models.pipeline import Contract
    from app.models.project import Project
    from app.services.settings_service.runtime import monedas
    if datos.get("project_id") and not db.query(Project.id).filter(Project.id == datos["project_id"]).first():
        raise ErrorDeDominio(404)
    if datos.get("contract_id") and not db.query(Contract.id).filter(Contract.id == datos["contract_id"]).first():
        raise ErrorDeDominio(404)
    if datos.get("currency") is not None:
        datos["currency"] = str(datos["currency"]).strip().upper()
        admitidas = monedas(db, db.info.get("organization_id"))
        if datos["currency"] not in admitidas:
            raise error(400, "campo_no_valido_opciones", campo="currency", opciones=", ".join(admitidas))
    return datos


def _comprobar_fechas(r) -> None:
    if r.end_date and r.next_date and r.end_date < r.next_date:
        raise error(400, "fecha_fin_anterior_a_inicio")


def _para_auditoria(r) -> dict:
    return {"name": r.name, "project_id": r.project_id, "contract_id": r.contract_id,
            "frequency": _valor(r.frequency), "next_date": str(r.next_date) if r.next_date else None,
            "end_date": str(r.end_date) if r.end_date else None, "is_active": r.is_active,
            "client_name": r.client_name, "amount": float(r.amount or 0), "tax_rate": float(r.tax_rate or 0),
            "currency": r.currency, "payment_terms_days": r.payment_terms_days}


def create_recurring_record(payload, current_user, db) -> dict:
    datos = _validar(db, payload.model_dump())
    r = RecurringInvoice(created_by=current_user.id, **datos)
    _comprobar_fechas(r)
    db.add(r); db.flush()
    from app.services.audit import audit_log
    audit_log(db, current_user, "CREATE", "recurring_invoices", r.id, r.name, new_values=_para_auditoria(r))
    db.commit(); db.refresh(r)
    return serialize_recurring(r)


def update_recurring_record(rec_id: str, payload, current_user, db) -> dict:
    r = db.query(RecurringInvoice).options(joinedload(RecurringInvoice.project)).filter(RecurringInvoice.id == rec_id).first()
    if not r: raise ErrorDeDominio(404)
    datos = payload.model_dump(exclude_unset=True)
    # Lo obligatorio no se puede vaciar: un `null` en nombre, frecuencia, próxima fecha o importe se ignora.
    datos = {k: v for k, v in datos.items()
             if not (v is None and k in ("name", "frequency", "next_date", "amount", "tax_rate", "currency",
                                         "payment_terms_days", "is_active"))}
    _validar(db, datos)
    antes = _para_auditoria(r)
    for k, v in datos.items():
        if es_asignable(r, k): setattr(r, k, v)
    _comprobar_fechas(r)
    from app.services.audit import audit_log
    audit_log(db, current_user, "UPDATE", "recurring_invoices", r.id, r.name, old_values=antes, new_values=_para_auditoria(r))
    db.commit(); db.refresh(r)
    return serialize_recurring(r)


def delete_recurring_record(rec_id: str, current_user, db) -> dict:
    """PENDIENTE 90: borrar la plantilla (las facturas ya emitidas no dependen de ella y se quedan)."""
    r = db.query(RecurringInvoice).filter(RecurringInvoice.id == rec_id).first()
    if not r: raise ErrorDeDominio(404)
    from app.services.audit import audit_log
    audit_log(db, current_user, "DELETE", "recurring_invoices", r.id, r.name, old_values=_para_auditoria(r))
    db.delete(r); db.commit()
    return {"ok": True}


def process_due_recurring_records(db, current_user) -> dict:
    today = timeutil.today()
    due = db.query(RecurringInvoice).filter(
        RecurringInvoice.is_active == True,
        RecurringInvoice.next_date <= today,
    ).all()
    generated = []
    for r in due:
        try:
            generate_recurring_now_record(r.id, db, current_user, solo_si_toca=True)
            generated.append(r.id)
        except Exception as e:
            # M17 (auditoría 22-11-2026): sin rollback, un fallo dejaba la sesión
            # abortada y las siguientes plantillas fallaban todas.
            db.rollback()
            logger.warning(f"Failed to generate recurring item {r.id}: {e}", exc_info=True)
    return {"processed": len(due), "generated": len(generated)}


def _sumar_meses(fecha, meses: int):
    """`fecha` más `meses` meses; el día se recorta al último del mes de destino."""
    import calendar as _cal
    m = fecha.month + meses
    y = fecha.year + (m - 1) // 12
    m = ((m - 1) % 12) + 1
    day = min(fecha.day, _cal.monthrange(y, m)[1])
    return fecha.replace(year=y, month=m, day=day)


def _siguiente_fecha(fecha, freq: str):
    """La próxima fecha de la serie según su frecuencia (igual si la frecuencia no se conoce)."""
    if freq == "weekly":
        return fecha + timedelta(weeks=1)
    if freq == "monthly":
        return _sumar_meses(fecha, 1)
    if freq == "quarterly":
        return _sumar_meses(fecha, 3)
    if freq == "annually":
        return _sumar_meses(fecha, 12)
    return fecha


def generate_recurring_now_record(rec_id: str, db, current_user, solo_si_toca: bool = False) -> dict:
    from decimal import ROUND_HALF_UP, Decimal
    from app.db.session import is_postgres
    q = db.query(RecurringInvoice).options(joinedload(RecurringInvoice.project)).filter(RecurringInvoice.id == rec_id)
    # M17: la plantilla se bloquea mientras se genera: dos clics o dos workers no
    # sacan dos facturas del mismo periodo (el segundo ve la `next_date` ya movida).
    if is_postgres():
        q = q.with_for_update(of=RecurringInvoice)
    r = q.first()
    if not r: raise ErrorDeDominio(404)
    if not r.is_active: raise error(400, "factura_recurrente_inactiva")
    if solo_si_toca and r.next_date and r.next_date > timeutil.today():
        return {"ok": True, "skipped": True, "next_date": str(r.next_date)}
    # Auditoría 22-11-2026 (M17): la secuencia de facturas (`next_invoice_number`,
    # bloqueada); antes `max(INV-año)+1` ignoraba la secuencia y dos clics daban
    # el mismo número.
    from app.services.billing_reports_service.facturas import next_invoice_number
    inv_number = next_invoice_number(db)
    # M17: importes en céntimos exactos (Decimal, redondeo comercial), no float.
    _c = Decimal("0.01")
    sub_d      = Decimal(str(r.amount or 0)).quantize(_c, rounding=ROUND_HALF_UP)
    tax_d      = (sub_d * Decimal(str(r.tax_rate or 0)) / 100).quantize(_c, rounding=ROUND_HALF_UP)
    subtotal, tax_amount, total = float(sub_d), float(tax_d), float(sub_d + tax_d)
    inv = Invoice(
        number=inv_number, project_id=r.project_id, contract_id=r.contract_id,
        client_name=r.client_name or (r.project.client_name if r.project else None),
        client_email=r.client_email, client_vat=r.client_vat,
        issue_date=timeutil.today(),
        due_date=timeutil.today() + timedelta(days=r.payment_terms_days),
        tax_rate=r.tax_rate, tax_amount=tax_amount,
        subtotal=subtotal, total=total, currency=r.currency,
        notes=f"Generada automáticamente de serie: {r.name}",
        created_by=current_user.id,
    )
    db.add(inv); db.flush()
    if r.description:
        db.add(InvoiceLine(
            invoice_id=inv.id, order=0,
            description=r.description or r.name,
            quantity=1, unit="servicio",
            unit_price=subtotal, discount_pct=0, amount=subtotal,
            source_type="recurring",
        ))
    freq = r.frequency.value if hasattr(r.frequency, "value") else str(r.frequency)
    r.next_date = _siguiente_fecha(r.next_date, freq)
    if r.end_date and r.next_date > r.end_date:
        r.is_active = False
    r.last_generated_at = datetime.now(timezone.utc)
    r.total_generated   = (r.total_generated or 0) + 1
    db.commit()
    return {"ok": True, "invoice_id": inv.id, "invoice_number": inv_number, "next_date": str(r.next_date)}
