"""Facturas: alta, edicion, estados, resumen y enlace de cobro.

Parte de `app.services.billing_reports_service` (auditoria 2026-11, #24): se partio por responsabilidad
sin cambiar el codigo. El paquete reexporta todos los nombres.
"""
from __future__ import annotations

import enum
import json
from sqlalchemy.orm import Session, joinedload, selectinload
from sqlalchemy.exc import OperationalError
from app.core.config import settings
from app.services.settings_service.por_empresa import iva_de_empresa, moneda_de_empresa
from app.models.user import User
from app.models.imputation import Imputation
from app.models.billing_reports import Invoice, InvoiceLine
from app.services.audit import audit_log
from app.services.numbering import next_numbered_code
from app.schemas.billing_reports import InvoiceOut, InvoiceLineOut
from app.models.billing_reports import InvoiceLine as _InvoiceLine
from app.db.session import is_postgres
from app.core import dinero, timeutil
from app.core.errores import ErrorDeDominio

from app.services.billing_reports_service._comun import (
    _is_serialization_failure,
    _lock_project_for_update,
    _logger,
    _scope_invoice_query,
    _set_serializable_if_postgres,
    _tenant_org_id,
)
from app.core.codigos_de_error import error
from app.services.textos_guardados import pintar_campo
from app.models.billing_reports import InvoiceStatus
from app.models.financial import ProjectMilestone
from app.models.project import Project
from app.services.approval_engine._base import elegir_flujo
from app.services.currency_rates_service import tipo_exacto


# Obtener una factura por ID
def get_invoice_by_id(db: Session, invoice_id: str):
    return _scope_invoice_query(db).filter(Invoice.id == invoice_id).first()


def crear_enlace_de_pago(db: Session, invoice_id: str) -> dict:
    """Enlace de cobro de Stripe para la factura; lo guarda en ella y confirma.

    Reutiliza el enlace ya generado (idempotente de cara al usuario).
    """
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.cobros_service import por_cobrar
    from app.services import stripe_service  # import tardío: ídem

    invoice = get_invoice_by_id(db, invoice_id)
    if not invoice:
        raise error(404, "no_encontrado", detail="Invoice not found", que="factura")
    org_factura = getattr(invoice, "organization_id", None)
    # 23-11-2026 (A-RZ6): la cuenta de Stripe de la empresa de la factura.
    if not stripe_service.is_configured(db, org_factura):
        # Honesto: la funcionalidad no está disponible hasta configurar Stripe,
        # en vez de un 503 que sugiere un fallo transitorio.
        raise error(501, "integracion_no_configurada", detail="El cobro con Stripe no está disponible: configura STRIPE_SECRET_KEY.", nombre="Stripe")
    if invoice.status == InvoiceStatus.paid:
        raise error(409, "factura_ya_pagada")
    pendiente = por_cobrar(invoice)   # Decimal: con cobros a cuenta o rectificada en parte, solo lo que falta
    if pendiente <= 0:
        raise error(409, "factura_sin_nada_por_cobrar")
    moneda_factura = invoice.currency or moneda_de_empresa(db, registro=invoice)
    # 23-11-2026 (A-RZ6): solo si la sesion sigue abierta y cobra el total actual.
    if invoice.stripe_payment_link_url and stripe_service.sesion_reutilizable(
            invoice.stripe_payment_link_id, amount=pendiente, currency=moneda_factura,
            db=db, org_id=org_factura):
        return {"url": invoice.stripe_payment_link_url, "id": invoice.stripe_payment_link_id, "reused": True}
    try:
        session = stripe_service.create_checkout_session(
            invoice_id=invoice.id,
            invoice_number=invoice.number,
            amount=pendiente,
            currency=invoice.currency or moneda_de_empresa(db, registro=invoice),  # 18-11-2026: la de su empresa
            success_url=f"{settings.FRONTEND_URL}/invoices?id={invoice.id}&paid=1",
            cancel_url=f"{settings.FRONTEND_URL}/invoices?id={invoice.id}&canceled=1",
            customer_email=invoice.client_email,
            db=db,
            org_id=org_factura,
        )
    except stripe_service.StripeError as e:
        import logging
        logging.getLogger(__name__).warning("Stripe: no se pudo crear el enlace de pago: %s", e)
        raise error(502, "servicio_externo_fallo", servicio="Stripe")
    invoice.stripe_payment_link_url = session["url"]
    invoice.stripe_payment_link_id = session["id"]
    if session.get("payment_intent"):
        invoice.stripe_payment_intent_id = session["payment_intent"]
    db.commit()
    return {"url": session["url"], "id": session["id"], "reused": False}


# Devuelve un query filtrable y el total para paginación de facturas
def query_invoices(db: Session, project_id=None, status=None):
    # Segunda auditoria 2026-11 (N+1): `invoice_out` lee el proyecto y las
    # lineas de cada factura; sin cargarlos aqui eran consultas por fila.
    q = _scope_invoice_query(db).options(joinedload(Invoice.project), joinedload(Invoice.rectificada),
                                             selectinload(Invoice.lines))
    if project_id:
        q = q.filter(Invoice.project_id == project_id)
    if status:
        q = q.filter(Invoice.status == status)
    total = q.count()
    return q.order_by(Invoice.issue_date.desc()), total


# ═══════════════════════════════════════════════════════════════════════════════
# INVOICE HELPERS
# ═══════════════════════════════════════════════════════════════════════════════

def next_invoice_number(db: Session) -> str:
    return next_numbered_code(
        db,
        "invoice",
        prefix="INV",
        padding=4,
        include_year=True,
        reset_yearly=True,
        year_separator="-",
    )


def invoice_out(inv: Invoice) -> dict:
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.rectificativas_service import se_puede_rectificar
    return InvoiceOut(
        id=inv.id,
        number=inv.number,
        project_id=inv.project_id,
        client_id=inv.client_id,
        project_name=inv.project.name if inv.project else None,
        project_code=inv.project.code if inv.project else None,
        client_name=inv.client_name,
        client_email=inv.client_email,
        client_vat=inv.client_vat,
        client_address=inv.client_address,
        subtotal=inv.subtotal,
        tax_rate=inv.tax_rate,
        tax_amount=inv.tax_amount,
        total=inv.total,
        currency=inv.currency,
        issue_date=inv.issue_date,
        due_date=inv.due_date,
        paid_date=inv.paid_date,
        status=inv.status,
        importe_cobrado=inv.importe_cobrado or 0,
        estado_cobro=_estado_de_cobro_vigente(inv),
        rectifica_id=inv.rectifica_id,
        rectifica_numero=inv.rectificada.number if inv.rectificada else None,
        motivo_rectificacion=inv.motivo_rectificacion,
        volver_a_facturar=bool(inv.rectificacion_libera),
        importe_rectificado=inv.importe_rectificado or 0,
        rectificable=se_puede_rectificar(inv),
        notes=pintar_campo(inv, "notes"),
        po_reference=inv.po_reference,
        period_from=inv.period_from,
        period_to=inv.period_to,
        lines=[
            InvoiceLineOut(
                id=l.id, order=l.order, description=l.description,
                quantity=l.quantity, unit=l.unit,
                unit_price=l.unit_price, discount_pct=l.discount_pct,
                amount=l.amount, source_type=l.source_type, source_ids=l.source_ids,
            )
            for l in inv.lines
        ],
        created_at=inv.created_at.date() if inv.created_at else None,
    ).model_dump()


def _estado_de_cobro_vigente(inv: Invoice):
    """El estado de cobro a hoy (lo guardado puede haber vencido desde el último cobro)."""
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.cobros_service import estado_de_cobro
    if _estado(inv) in ("draft", "cancelled"):
        return None
    return estado_de_cobro(inv.total, inv.importe_cobrado or 0, inv.due_date)


# ═══════════════════════════════════════════════════════════════════════════════
# INVOICE CRUD
# ═══════════════════════════════════════════════════════════════════════════════

def create_invoice(payload, current_user: User, db: Session) -> dict:
    _set_serializable_if_postgres(db)
    project = None
    if payload.project_id:
        project = _lock_project_for_update(db, payload.project_id)
        if not project:
            raise error(404, "no_encontrado", detail="Proyecto no encontrado o no accesible", que="proyecto")

    # Auditoría 22-11-2026 (hardcode): sin cliente queda vacío (el PDF pinta «—»);
    # antes se GUARDABA «Sin cliente» en castellano en la factura.
    client_name = payload.client_name or (project.client_name if project else None) or None
    # Revisión 2026-11: el importe de cada línea lo calcula el servidor (antes se
    # aceptaba el `amount` que mandara el navegador).
    for l in payload.lines:
        l["amount"] = importe_de_linea(l)
    org_id = (getattr(current_user, "organization_id", None) if not getattr(current_user, "is_superadmin", False) else getattr(project, "organization_id", None))
    # 18-11-2026: sin IVA ni moneda en la petición, los de la empresa de la factura
    # (antes el esquema ponía `settings.DEFAULT_TAX_RATE`/`DEFAULT_CURRENCY` globales).
    tax_rate = payload.tax_rate if payload.tax_rate is not None else iva_de_empresa(db, org_id)
    currency = payload.currency or getattr(project, "currency", None) or moneda_de_empresa(db, org_id)
    # PENDIENTE 105: en Decimal, un solo redondeo comercial por importe (antes float y `round`, que va al par).
    subtotal, tax_amount, total = dinero.totales((l["amount"] for l in payload.lines), tax_rate)

    inv = Invoice(
        number=next_invoice_number(db),
        organization_id=org_id,
        project_id=payload.project_id,
        contract_id=payload.contract_id,
        client_name=client_name,
        client_address=payload.client_address,
        client_vat=payload.client_vat,
        client_email=payload.client_email,
        issue_date=payload.issue_date,
        due_date=payload.due_date,
        tax_rate=tax_rate,
        tax_amount=tax_amount,
        subtotal=subtotal,
        total=total,
        currency=currency,
        notes=payload.notes,
        po_reference=payload.po_reference,
        period_from=payload.period_from,
        period_to=payload.period_to,
        created_by=current_user.id,
    )
    db.add(inv)
    db.flush()

    for i, line_data in enumerate(payload.lines):
        line = InvoiceLine(
            invoice_id=inv.id, order=i,
            description=line_data.get("description", ""),
            quantity=line_data.get("quantity", 1),
            unit=line_data.get("unit", "h"),
            unit_price=line_data.get("unit_price", 0),
            discount_pct=line_data.get("discount_pct", 0),
            amount=line_data.get("amount", 0),
            source_type=line_data.get("source_type"),
            source_ids=json.dumps(line_data.get("source_ids", [])),
        )
        db.add(line)

    marcar_imputaciones_facturadas(db, inv, _imputaciones_de(payload.lines))

    audit_log(db, current_user, "CREATE", "invoices", inv.id, inv.number)
    _commit_financiero(db)
    try:
        from app.core.metrics import invoices_created_total
        _status = getattr(inv, "status", None)
        from app.core.metricas_empresa import etiqueta_de_empresa
        # 22-11-2026: etiqueta de empresa acotada (antes el id crudo).
        invoices_created_total.labels(
            tenant_id=etiqueta_de_empresa(getattr(inv, "organization_id", None)),
            status=str(getattr(_status, "value", _status) or "draft"),
        ).inc()
    except Exception:  # motivo: metrica opcional; la factura ya esta creada
        _logger.debug("create_invoice: fallo best-effort ignorado", exc_info=True)
    inv = db.query(Invoice).options(
        joinedload(Invoice.project), joinedload(Invoice.lines)
    ).filter(Invoice.id == inv.id).first()
    return invoice_out(inv)


def importe_de_linea(linea: dict):
    """cantidad × precio × (1 − descuento %), en `Decimal` redondeado una vez al céntimo (`app/core/dinero.py`)."""
    try:
        return dinero.importe_de_linea(linea.get("quantity", 1) or 0, linea.get("unit_price", 0) or 0,
                                       linea.get("discount_pct", 0) or 0)
    except ValueError:
        raise error(422, "dem_valor_no_valido", campo="lines")


# ── Ficha, edición y borrado (revisión 2026-11) ─────────────────────────────
# La pantalla sólo dejaba enviar, marcar como pagada y bajar el PDF: no había
# forma de abrir una factura ni de corregir un borrador. Una factura ENVIADA no
# se modifica (es un documento emitido): se anula y se hace otra.

_CABECERA_EDITABLE = ("client_name", "client_address", "client_vat", "client_email", "issue_date", "due_date",
                      "tax_rate", "notes", "po_reference", "period_from", "period_to", "currency")


def _factura(db: Session, invoice_id: str, *, bloquear: bool = False) -> Invoice:
    q = _scope_invoice_query(db).options(joinedload(Invoice.project), joinedload(Invoice.lines)) \
        .filter(Invoice.id == invoice_id)
    if bloquear and is_postgres():
        q = q.with_for_update(of=Invoice)   # sólo la factura: las uniones externas no se pueden bloquear
    inv = q.first()
    if not inv:
        raise error(404, "no_encontrado", detail="Factura no encontrada", que="factura")
    return inv


def _exigir_borrador(inv: Invoice) -> None:
    if _estado(inv) != "draft":
        raise error(409, "factura_solo_borrador_editable")


def marcar_imputaciones_facturadas(db: Session, inv, imp_ids) -> None:
    """Marca como facturadas las imputaciones de las líneas de horas de `inv`.

    Auditoría 22-11-2026 (A12): era `query(Imputation).filter(id.in_(ids)).update(...)`,
    y un UPDATE masivo no pasa por el filtro de empresa de la sesión: se podían
    marcar imputaciones de otra empresa o volver a facturar las ya facturadas
    (doble facturación). Ahora el UPDATE se acota a las imputaciones ACTIVAS,
    NO facturadas, de la empresa de la factura (y de su proyecto si lo tiene), y
    si no se marcan todas las pedidas se rechaza la factura entera (409).
    """
    ids = {str(i) for i in (imp_ids or []) if i}
    if not ids:
        return
    q = db.query(Imputation).filter(
        Imputation.id.in_(ids),
        Imputation.is_active.is_(True),
        Imputation.is_invoiced.is_(False),
    )
    if inv.project_id:
        q = q.filter(Imputation.project_id == inv.project_id)
    if inv.organization_id:
        q = q.filter(Imputation.project_id.in_(
            db.query(Project.id).filter(Project.organization_id == inv.organization_id)))
    marcadas = q.update({"is_invoiced": True, "invoiced_invoice_id": inv.id}, synchronize_session=False)
    if int(marcadas or 0) != len(ids):
        db.rollback()
        raise error(409, "imputaciones_no_facturables", pedidas=len(ids), validas=int(marcadas or 0))


def _imputaciones_de(lineas: list) -> set:
    ids = set()
    for l in lineas:
        if l.get("source_type") == "timesheet":
            crudo = l.get("source_ids") or []
            ids |= set(json.loads(crudo) if isinstance(crudo, str) else crudo)
    return ids


def obtener_factura(db: Session, invoice_id: str) -> dict:
    from app.services import rectificativas_service as rectificativas
    inv = _factura(db, invoice_id)
    return {**invoice_out(inv), "rectificativas": [] if rectificativas.es_rectificativa(inv)
            else [rectificativas.resumen(r) for r in rectificativas.de_la_factura(db, inv)]}


def _exigir_sin_aprobacion_pendiente(db: Session, inv) -> None:
    """PENDIENTE 169 (25-12-2026): se aprobaba un importe y se emitía otro, cambiado mientras esperaba."""
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.approval_engine import fuentes
    if fuentes.estado(db, "invoice", inv.id) == "pending":
        raise error(409, "factura_en_aprobacion_no_editable")


def editar_factura(db: Session, current_user: User, invoice_id: str, datos: dict) -> dict:
    """Cabecera y/o líneas de un borrador; los totales se recalculan."""
    inv = _factura(db, invoice_id, bloquear=True)
    _exigir_borrador(inv)
    _exigir_sin_aprobacion_pendiente(db, inv)
    from app.services import rectificativas_service as rectificativas
    rectificativa = rectificativas.es_rectificativa(inv)
    if rectificativa:   # el impuesto y la moneda son los de la original, y no vence
        datos = {k: v for k, v in datos.items() if k not in ("tax_rate", "currency", "due_date")}
    elif any(float(l.get("quantity", 1) or 0) < 0 for l in datos.get("lines") or []):
        raise error(422, "factura_cantidad_negativa")
    antes = {"total": dinero.a_float(inv.total), "lines": len(inv.lines)}
    for campo in _CABECERA_EDITABLE:
        if campo in datos:
            setattr(inv, campo, datos[campo])
            if campo == "notes":   # migracion 200: la nota escrita a mano deja de ser la de serie
                inv.notes_key = inv.notes_params = None
    if "lines" in datos:
        nuevas = list(datos["lines"] or [])
        # Las horas que deja de facturar vuelven a estar libres; las nuevas se marcan.
        db.query(Imputation).filter(Imputation.invoiced_invoice_id == inv.id).update(
            {"is_invoiced": False, "invoiced_invoice_id": None}, synchronize_session=False)
        for l in list(inv.lines):
            db.delete(l)
        db.flush()
        for i, l in enumerate(nuevas):
            db.add(InvoiceLine(invoice_id=inv.id, order=i, description=l.get("description", ""),
                               quantity=l.get("quantity", 1), unit=l.get("unit", "h"),
                               unit_price=l.get("unit_price", 0), discount_pct=l.get("discount_pct", 0),
                               amount=importe_de_linea(l), source_type=l.get("source_type"),
                               source_ids=json.dumps(l.get("source_ids", []) if not isinstance(l.get("source_ids"), str)
                                                     else json.loads(l["source_ids"])),
                               organization_id=inv.organization_id))
        marcar_imputaciones_facturadas(db, inv, _imputaciones_de(nuevas))
        importes = [importe_de_linea(l) for l in nuevas]
    else:
        importes = [l.amount for l in inv.lines]
    inv.subtotal, inv.tax_amount, inv.total = dinero.totales(importes, inv.tax_rate or 0)
    if rectificativa:
        db.flush()
        db.expire(inv, ["lines"])
        rectificativas.validar_borrador(db, inv)
    audit_log(db, current_user, "UPDATE", "invoices", inv.id, inv.number, old_values=antes,
              new_values={"total": dinero.a_float(inv.total), "lines": len(datos.get("lines", inv.lines))})
    db.commit()
    db.expire_all()
    return obtener_factura(db, invoice_id)


def liberar_lo_facturado(db: Session, inv) -> None:
    """Devuelve a «por facturar» lo que esta factura había marcado.

    Revisión 2026-11. Medido antes: anular una factura no soltaba sus horas
    (`Imputation.is_invoiced`) ni sus hitos (`billing_status="invoiced"`), así
    que no se podían volver a facturar nunca; borrar un borrador soltaba las
    horas pero no los hitos. Ahora borrar y anular pasan por aquí.
    """
    db.query(Imputation).filter(Imputation.invoiced_invoice_id == inv.id).update(
        {"is_invoiced": False, "invoiced_invoice_id": None}, synchronize_session=False)
    db.query(ProjectMilestone).filter(ProjectMilestone.invoice_id == inv.id).update(
        {"invoice_id": None, "is_billed": False, "billed_at": None, "billing_status": "approved"},
        synchronize_session=False)


def liberar_lineas(db: Session, inv, lineas: list) -> None:
    """Como `liberar_lo_facturado`, solo con las horas y los hitos de esas líneas de la factura."""
    horas, hitos = (sorted({i for l in lineas if l.source_type == tipo for i in json.loads(l.source_ids or "[]")})
                    for tipo in ("timesheet", "milestone"))
    if horas:
        db.query(Imputation).filter(Imputation.invoiced_invoice_id == inv.id, Imputation.id.in_(horas)).update(
            {"is_invoiced": False, "invoiced_invoice_id": None}, synchronize_session=False)
    if hitos:
        db.query(ProjectMilestone).filter(ProjectMilestone.invoice_id == inv.id, ProjectMilestone.id.in_(hitos)).update(
            {"invoice_id": None, "is_billed": False, "billed_at": None, "billing_status": "approved"},
            synchronize_session=False)


def borrar_factura(db: Session, current_user: User, invoice_id: str) -> None:
    inv = _factura(db, invoice_id, bloquear=True)
    _exigir_borrador(inv)
    liberar_lo_facturado(db, inv)
    audit_log(db, current_user, "DELETE", "invoices", inv.id, inv.number, old_values={"total": dinero.a_float(inv.total)})
    db.delete(inv)
    db.commit()


def _aprobacion_antes_de_enviar(inv, current_user: User, db: Session) -> None:
    """Con un flujo por defecto para facturas, enviarla pasa por la bandeja.

    Auditoria 2026-11: el disenador ofrecia el tipo «factura» y nada abria la
    solicitud. Sin flujo, todo sigue igual. Con flujo: la primera vez se abre
    la solicitud y la factura se queda en borrador (409 con el motivo); al
    aprobarse en la bandeja pasa a enviada.
    """
    # Una rectificativa se aprueba por su importe, sin signo.
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.approval_engine import fuentes
    if not elegir_flujo(db, "invoice", {"amount": abs(dinero.a_float(inv.total)),
                                        "department": getattr(current_user, "department", None)}):
        return
    estado = fuentes.estado(db, "invoice", inv.id)
    # PENDIENTE 169: la aprobación vale para el importe que se aprobó; si ha cambiado, se pide otra.
    if estado == "approved" and fuentes.factura_como_se_pidio(db, inv):
        return
    if estado == "pending":
        raise error(409, "factura_pendiente_aprobacion")
    db.rollback()
    fuentes.abrir(db, "invoice", inv.id, f"Factura {inv.number} — {inv.client_name or ''}".strip(" —"),
                  current_user.id, {"amount": abs(dinero.a_float(inv.total)), "project_id": inv.project_id})
    raise error(409, "factura_enviada_a_aprobacion")


#: Estado actual → estados a los que puede pasar una factura.
TRANSICIONES_DE_FACTURA = {
    "draft":    ["sent", "cancelled"],
    "sent":     ["paid", "overdue", "cancelled"],
    "overdue":  ["paid", "cancelled"],
    "paid":     [],
    "cancelled": [],
}


def _estado(inv) -> str:
    """El estado de la factura como texto (sea enum o texto crudo)."""
    return inv.status.value if isinstance(inv.status, enum.Enum) else str(inv.status)


def _commit_financiero(db: Session) -> None:
    """Commit de un cambio financiero: un fallo de serialización es un 409 «reintente»."""
    try:
        db.commit()
    except OperationalError as exc:
        db.rollback()
        if _is_serialization_failure(exc):
            raise error(409, "conflicto_concurrente", detail="Concurrent financial update detected. Please retry.")
        raise


def _poner_estado(inv: Invoice, new_status: str) -> None:
    """Asigna el estado como enum si es uno válido; si no, como texto (y se avisa en el log)."""
    try:
        inv.status = InvoiceStatus(new_status)
    except Exception:
        _logger.warning("Estado de factura no es enum válido, usando string crudo: %s", new_status)
        inv.status = new_status


def update_invoice_status(invoice_id: str, payload: dict, current_user: User, db: Session) -> dict:
    _set_serializable_if_postgres(db)
    inv_q = _scope_invoice_query(db).filter(Invoice.id == invoice_id)
    if is_postgres():
        inv_q = inv_q.with_for_update()
    inv = inv_q.first()
    if not inv:
        raise ErrorDeDominio(404)
    old_status = _estado(inv)
    new_status = payload.get("status", old_status)
    if new_status == old_status:
        db.commit()
        return invoice_out(inv)
    if new_status not in TRANSICIONES_DE_FACTURA.get(old_status, []):
        raise error(400, "transicion_no_permitida", detail=f"Transición de estado no permitida: {old_status} → {new_status}", desde=old_status, hasta=new_status)
    _cambiar_estado(db, inv, old_status, new_status, current_user)
    audit_log(db, current_user, "UPDATE", "invoices", inv.id, inv.number,
              old_values={"status": old_status}, new_values={"status": _estado(inv)})
    _commit_financiero(db)
    return invoice_out(inv)


def _cambiar_estado(db: Session, inv: Invoice, old_status: str, new_status: str, current_user: User) -> None:
    """Aplica una transición ya permitida: rectificativas, aprobación al enviar, cobros y lo facturado. No confirma."""
    from app.services import rectificativas_service as rectificativas
    rectificativa = rectificativas.es_rectificativa(inv)
    if rectificativa and new_status == "cancelled" and old_status != "draft":
        raise error(409, "rectificativa_emitida_no_se_anula")
    if old_status == "draft" and new_status == "sent":
        if rectificativa:
            rectificativas.validar_borrador(db, inv)
        _aprobacion_antes_de_enviar(inv, current_user, db)
    # PENDIENTE 74: lo cobrado manda. «Pagada» sin detalle = un cobro por lo pendiente (queda en `cobros`);
    # una factura con cobros no se anula (se rectifica); el resto recalcula el estado de cobro.
    from app.services import cobros_service
    if new_status == "cancelled" and (inv.importe_cobrado or 0) > 0:
        raise error(409, "factura_con_cobros_no_se_anula")
    if new_status == "paid":
        cobros_service.cobro_de_sistema(db, inv, medio="otro", user=current_user)
    else:
        _poner_estado(inv, new_status)
        cobros_service.recalcular_factura(db, inv)
        if rectificativa and new_status == "sent":
            rectificativas.al_emitir(db, inv, current_user)
    if new_status == "cancelled" and not rectificativa:
        liberar_lo_facturado(db, inv)


def _a_moneda_base(db: Session, importe, moneda: str, base: str, fecha):
    """El importe (`Decimal`) en la moneda de la empresa con el tipo vigente en la fecha; None si no hay tipo.

    PENDIENTE 129 (22-12-2026): por el resolutor único (`tipo_exacto`, en `Decimal`); antes leía las filas por su
    cuenta (directo → inverso) y una moneda sin par directo con la base pero con EUR se quedaba sin convertir."""
    if not importe or (moneda or base) == base:
        return dinero.redondear(importe or 0)
    tipo = tipo_exacto(db, moneda, base, fecha)
    return dinero.convertir(importe, tipo) if tipo else None


def get_invoice_summary(db: Session) -> dict:
    """Totales por estado en la moneda de la empresa (`DEFAULT_CURRENCY`).

    Revisión 2026-11: antes se sumaban los importes tal cual, en la moneda de
    cada factura. Ahora cada una se convierte con el tipo de su fecha de emisión;
    la que no tiene tipo de cambio no se suma y se dice aparte, por moneda.
    PENDIENTE 105: las sumas y la proporción cobrada, en `Decimal`; a JSON, número.
    """
    org_id = _tenant_org_id(db)
    base = moneda_de_empresa(db, org_id)
    invoices = _scope_invoice_query(db).all()
    hoy = timeutil.today()
    by_status: dict = {}
    sin_tipo: dict = {}
    convertido: dict = {}
    for inv in invoices:
        v = _a_moneda_base(db, inv.total or 0, (inv.currency or base).upper(), base, inv.issue_date or hoy)
        if v is None:
            sin_tipo[inv.currency] = sin_tipo.get(inv.currency, dinero.CERO) + dinero.a_decimal(inv.total)
        convertido[inv.id] = v or dinero.CERO
        e = by_status.setdefault(inv.status, {"count": 0, "total": dinero.CERO})
        e["count"] += 1
        e["total"] += convertido[inv.id]

    # PENDIENTE 74: lo cobrado sale de los cobros (también los parciales); lo pendiente, del saldo. Una factura
    # cobrada cuenta entera aunque no tenga el detalle de sus cobros (datos importados o anteriores a la 350).
    def cobrado(i):
        if _estado(i) == "paid":
            return convertido[i.id]
        return dinero.proporcion(convertido[i.id], i.importe_cobrado or 0, i.total or 0)

    def suma(importes) -> float:
        return dinero.a_float(dinero.sumar(importes))
    abiertas = [i for i in invoices if _estado(i) in ("sent", "overdue")]
    overdue = [i for i in abiertas if i.due_date and i.due_date < hoy]
    return {
        "currency": base,
        "by_status": {k: {"count": v["count"], "total": dinero.a_float(v["total"])} for k, v in by_status.items()},
        "total_invoiced": suma(convertido[i.id] for i in invoices),
        "total_paid": suma(cobrado(i) for i in invoices if _estado(i) not in ("draft", "cancelled")),
        "total_pending": suma(convertido[i.id] - cobrado(i) for i in abiertas),
        "overdue_count": len(overdue),
        "overdue_amount": suma(convertido[i.id] - cobrado(i) for i in overdue),
        "sin_tipo_de_cambio": {m: dinero.a_float(v) for m, v in sin_tipo.items()},
    }


def list_invoices(project_id: str | None, status: str | None, db: Session) -> list:
    q = db.query(Invoice).options(joinedload(Invoice.project), joinedload(Invoice.lines))
    if project_id:
        q = q.filter(Invoice.project_id == project_id)
    if status:
        q = q.filter(Invoice.status == status)
    return [invoice_out(i) for i in q.order_by(Invoice.issue_date.desc()).all()]


def get_invoice_for_pdf(invoice_id: str, db: Session):
    inv = db.query(Invoice).filter(Invoice.id == invoice_id).first()
    if not inv:
        raise error(404, "no_encontrado", detail="Factura no encontrada", que="factura")
    lines = db.query(_InvoiceLine).filter(_InvoiceLine.invoice_id == invoice_id).order_by(_InvoiceLine.order).all()
    return inv, lines
