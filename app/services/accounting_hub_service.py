"""
accounting_hub_service.py — Service layer for accounting hub DB operations.
"""
from __future__ import annotations

import logging
import uuid as _uuid
from datetime import datetime, timezone

from sqlalchemy import and_, func, or_
from sqlalchemy.orm import Session
from app.core import dinero
from app.models.billing_reports import Invoice, InvoiceLine
from app.models.cab import IntegrationConfig
from app.models.clients import Client
from app.services.integration_credentials_service import config_de_conexion, guardar_config_de_conexion
from app.services.textos_de_salida import texto

logger = logging.getLogger(__name__)


def get_accounting_config(db: Session, integration_type: str):
    """Return the active IntegrationConfig row for the given type, or None."""

    return db.query(IntegrationConfig).filter(
        IntegrationConfig.integration_type == integration_type,
        IntegrationConfig.is_active == True,
    ).first()


def config_contable(db: Session, fila) -> dict:
    """La configuración de Xero o QuickBooks con sus secretos y con quién guarda los tokens renovados.

    PENDIENTE 47: Xero y QuickBooks **rotan** el refresh token en cada renovación; antes el
    nuevo se perdía (Xero) o no se renovaba (QuickBooks) y la integración dejaba de funcionar
    en la siguiente renovación. `_al_renovar` los guarda cifrados al momento (con su rastro
    en la cadena de auditoría, `guardar_secreto_de_conexion`) y confirma, para no perderlos
    aunque la operación que los pidió falle después.
    """
    cfg = config_de_conexion(db, fila)

    def al_renovar(tokens: dict) -> None:
        actual = config_de_conexion(db, fila)
        actual.update({k: v for k, v in tokens.items() if v})
        guardar_config_de_conexion(db, fila, actual)
        db.commit()
    cfg["_al_renovar"] = al_renovar
    return cfg


def get_invoice_with_lines(db: Session, invoice_id: str):
    """Return (Invoice, [InvoiceLine]) tuple; invoice is None if not found."""

    inv = db.query(Invoice).filter(Invoice.id == invoice_id).first()
    if inv is None:
        return None, []
    lines = db.query(InvoiceLine).filter(InvoiceLine.invoice_id == invoice_id).all()
    return inv, lines


def mark_invoice_synced(db: Session, inv, provider: str, sync_id: str = "") -> None:
    """Append a sync note to invoice.internal_notes and commit."""
    try:
        stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")
        inv.internal_notes = (
            (inv.internal_notes or "")
            + f"\n[{provider.upper()} sync {stamp}] ID: {sync_id}"
        )
        db.commit()
    except Exception:
        # 02-12-2026: sin deshacer, la sesión quedaba con la transacción fallida para lo que viniera después.
        db.rollback()
        logger.warning("Failed to update internal_notes after accounting sync", exc_info=True)


def get_unsent_invoices(db: Session, limit: int = 50):
    """Return sent invoices that may not yet have been pushed to accounting."""

    # PENDIENTE 85: una rectificativa compensada queda saldada al emitirse y también hay que enviarla.
    sin_enviar = or_(Invoice.internal_notes.is_(None), ~Invoice.internal_notes.like("% sync %"))
    return db.query(Invoice).filter(or_(
        Invoice.status == "sent",
        and_(Invoice.status == "paid", Invoice.motivo_rectificacion.isnot(None), sin_enviar))).limit(limit).all()


def append_bulk_sync_note(inv, provider: str) -> None:
    """Append a sync stamp to invoice.internal_notes (no commit — caller batches)."""
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")
    inv.internal_notes = (inv.internal_notes or "") + f"\n[{provider.upper()} sync {stamp}]"


def commit(db: Session) -> None:
    db.commit()


def import_xero_contacts(db: Session, contacts: list, actor=None) -> int:
    """Crea clientes desde contactos Xero; omite duplicados por nombre. Devuelve el número importado.

    PENDIENTE 55 [A2]: cada alta deja rastro en la cadena de auditoría (antes, ninguno)."""
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    imported = 0
    for c in contacts:
        existing = db.query(Client).filter(Client.name == c["name"]).first()
        if not existing:
            client = Client(
                id=str(_uuid.uuid4()),
                name=c["name"],
                # Un contacto de Xero es la EMPRESA (nombre, email y teléfono
                # generales), no una persona: van a los datos de empresa y no se
                # inventa un contacto principal (18-11-2026).
                email=c.get("email"),
                phone=c.get("phone"),
                tax_id=c.get("vat"),
                notes=texto("contabilidad.importado_de_xero"),
            )
            db.add(client)
            db.flush()
            audit_log(db, actor, "CREATE", "client", client.id, client.name,
                      new_values={"name": client.name},
                      # PENDIENTE 55 [A4]: el identificador de Xero queda en la cadena, no en la nota que se ve.
                      metadata={"origen": "xero", "xero_id": c.get("xero_id")})
            imported += 1
    db.commit()
    return imported


def get_sync_status(db: Session) -> dict:
    """Return aggregated sync-status metrics and active integration configs."""

    total_invoices = db.query(func.count(Invoice.id)).filter(
        Invoice.status == "sent"
    ).scalar() or 0

    synced_xero = db.query(func.count(Invoice.id)).filter(
        Invoice.status == "sent",
        Invoice.internal_notes.like("%[XERO sync%"),
    ).scalar() or 0

    synced_qb = db.query(func.count(Invoice.id)).filter(
        Invoice.status == "sent",
        Invoice.internal_notes.like("%[QUICKBOOKS sync%"),
    ).scalar() or 0

    active_integrations = db.query(IntegrationConfig).filter(
        IntegrationConfig.is_active == True,
        IntegrationConfig.integration_type.in_(["xero", "quickbooks"]),
    ).all()

    return {
        "invoices": {
            "total_sent": total_invoices,
            "synced_xero": synced_xero,
            "synced_qb": synced_qb,
            "pending_sync": total_invoices - max(synced_xero, synced_qb),
        },
        "active_integrations": [
            {
                "type": c.integration_type,
                "name": c.name,
                "last_sync": str(c.last_sync_at)[:16] if c.last_sync_at else None,
            }
            for c in active_integrations
        ],
    }


def enviar_facturas_pendientes(db: Session, provider: str, cfg: dict, limit: int = 50) -> list:
    """Envia a Xero/QuickBooks las facturas enviadas que aun no se han sincronizado.

    Lo usan el envio en lote de Contabilidad y el «Sync» de Enterprise →
    Integraciones (antes este ultimo solo contaba facturas y no enviaba nada).
    Devuelve una fila por factura: `synced`, `already_synced` o `error`.
    """
    # import tardío: los tests sustituyen `push_invoice_to_quickbooks`
    from app.services.integrations import push_invoice_to_quickbooks, push_invoice_to_xero
    push_fn = push_invoice_to_xero if provider == "xero" else push_invoice_to_quickbooks
    results = []
    for inv in get_unsent_invoices(db, limit):
        if inv.internal_notes and f"[{provider.upper()} sync" in inv.internal_notes:
            results.append({"invoice_number": inv.number, "status": "already_synced"})
            continue
        # M21 (auditoría 22-11-2026): las líneas reales de la factura (antes
        # `lines: []` y una sola línea por el subtotal) y sin cliente inventado:
        # una factura sin cliente no se envía (el proveedor la rechazaría o la
        # asignaría a «Cliente»). Moneda y correo para el alta del cliente.
        if not inv.client_name:
            results.append({"invoice_number": inv.number, "status": "error", "error": "sin_cliente"})
            continue
        lineas = db.query(InvoiceLine).filter(InvoiceLine.invoice_id == inv.id).order_by(InvoiceLine.order).all()
        inv_data = {
            "number":       inv.number,
            "client_name":  inv.client_name,
            "client_email": inv.client_email,
            "currency":     inv.currency,
            "issue_date":   str(inv.issue_date) if inv.issue_date else "",
            "due_date":     str(inv.due_date)   if inv.due_date   else "",
            "subtotal":     dinero.a_float(inv.subtotal),   # PENDIENTE 105: Decimal → número JSON
            "total":        dinero.a_float(inv.total),
            "notes":        inv.notes    or "",
            "rectificativa": bool(inv.motivo_rectificacion),
            "lines": [{"description": li.description, "quantity": li.quantity or 1,
                       "unit_price": dinero.a_float(dinero.proporcion(li.amount, 1, li.quantity or 1))
                       if li.amount is not None else dinero.a_float(li.unit_price)} for li in lineas],
        }
        r = push_fn(cfg, inv_data)
        if r.get("ok"):
            append_bulk_sync_note(inv, provider)
            results.append({"invoice_number": inv.number, "status": "synced"})
        else:
            results.append({"invoice_number": inv.number, "status": "error", "error": r.get("error")})
    db.commit()
    return results
