"""
accounting_hub.py — Integración contable bidireccional.
Soporta Xero y QuickBooks Online.

Endpoints:
  POST /accounting/xero/test          — Verificar conexión Xero
  POST /accounting/qb/test            — Verificar conexión QuickBooks
  POST /accounting/push-invoice       — Enviar factura a Xero/QB
  POST /accounting/push-invoices-bulk — Enviar facturas pendientes en lote
  GET  /accounting/xero/contacts      — Ver los contactos de Xero
  POST /accounting/xero/contacts/import — Importarlos como clientes (PENDIENTE 55 [A2]: antes con el GET)
  GET  /accounting/sync-status        — Estado de sincronización
"""
from fastapi import APIRouter, Depends, Body
from sqlalchemy.orm import Session
import logging

from app.services.settings_service import por_empresa as _pe
from app.core import dinero
from app.db.session import get_db
from app.core.deps import requiere_capacidad
from app.core.responses import APIResponse
from app.models.user import User
from app.services import accounting_hub_service
from app.core.codigos_de_error import error_http
from app.services.integrations import test_quickbooks_connection, test_xero_connection

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/accounting", tags=["accounting"])


def _get_cfg(integration_type: str, db: Session) -> dict:
    """Return config dict for the active integration, raise 404 if missing."""
    cfg = accounting_hub_service.get_accounting_config(db, integration_type)
    if not cfg:
        raise error_http(404, "integracion_no_configurada", detail=f"Integración '{integration_type}' no configurada o inactiva. "
            "Configúrala en Enterprise → Integraciones.", nombre=integration_type)
    # D-16 resto (01-12-2026): los secretos de la configuración están en el almacén común.
    # PENDIENTE 47: con quién guarda los tokens que Xero/QuickBooks rotan al renovar.
    return accounting_hub_service.config_contable(db, cfg)


# ── Test de conexión ───────────────────────────────────────────────────────────

@router.post("/xero/test", summary="Verificar conexión con Xero")
def test_xero(
    payload: dict = Body(default={}),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("finanzas.responsables")),
):

    cfg = payload if payload.get("access_token") else _get_cfg("xero", db)
    result = test_xero_connection(cfg)
    if not result["ok"]:
        raise error_http(400, "servicio_externo_fallo", detail=f"Error Xero: {result.get('error')}", servicio="Xero")
    return APIResponse.ok(data=result)


@router.post("/qb/test", summary="Verificar conexión con QuickBooks")
def test_qb(
    payload: dict = Body(default={}),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("finanzas.responsables")),
):

    cfg = payload if payload.get("access_token") else _get_cfg("quickbooks", db)
    result = test_quickbooks_connection(cfg)
    if not result["ok"]:
        raise error_http(400, "servicio_externo_fallo", detail=f"Error QuickBooks: {result.get('error')}", servicio="QuickBooks")
    return APIResponse.ok(data=result)


# ── Push de facturas ───────────────────────────────────────────────────────────

@router.post("/push-invoice", summary="Enviar una factura a Xero o QuickBooks")
def push_invoice(
    payload: dict = Body(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("finanzas.responsables")),
):
    """
    Envía una factura de Contecflow al sistema contable configurado.
    payload: { invoice_id, provider: "xero"|"quickbooks" }
    """
    # import tardío: los tests sustituyen `push_invoice_to_xero`
    from app.services.integrations import push_invoice_to_xero, push_invoice_to_quickbooks

    invoice_id = payload.get("invoice_id")
    provider   = payload.get("provider", "xero")

    inv, lines = accounting_hub_service.get_invoice_with_lines(db, invoice_id)
    if not inv:
        raise error_http(404, "no_encontrado", detail="Factura no encontrada", que="factura")

    inv_data = {
        "number":       inv.number,
        "client_name":  inv.client_name or "Cliente",
        "client_email": inv.client_email or "",
        "issue_date":   str(inv.issue_date) if inv.issue_date else "",
        "due_date":     str(inv.due_date)   if inv.due_date   else "",
        "subtotal":     dinero.a_float(inv.subtotal),   # PENDIENTE 105: Decimal → número JSON
        # 18-11-2026: 0 % es un IVA válido; sin él, el de la empresa de la factura.
        "tax_rate":     inv.tax_rate if inv.tax_rate is not None else _pe.iva_de_empresa(db, registro=inv),
        "total":        dinero.a_float(inv.total),
        "notes":        inv.notes     or "",
        "rectificativa": bool(inv.motivo_rectificacion),
        "lines": [
            {
                "description": l.description,
                "quantity":    l.quantity or 1,
                "unit_price":  dinero.a_float(l.unit_price),
            }
            for l in lines
        ] if lines else [],
    }

    cfg = _get_cfg(provider, db)

    if provider == "xero":
        result = push_invoice_to_xero(cfg, inv_data)
    elif provider in ("quickbooks", "qbo"):
        result = push_invoice_to_quickbooks(cfg, inv_data)
    else:
        raise error_http(400, "proveedor_no_soportado", detail=f"Proveedor '{provider}' no soportado. Usa 'xero' o 'quickbooks'.", proveedor=provider)

    if not result["ok"]:
        raise error_http(400, "servicio_externo_fallo", detail=f"Error al sincronizar: {result.get('error')}", servicio="contabilidad")

    sync_id = result.get("xero_invoice_id") or result.get("qb_invoice_id", "")
    accounting_hub_service.mark_invoice_synced(db, inv, provider, sync_id)

    return APIResponse.ok(data={
        "ok":             True,
        "provider":       provider,
        "invoice_id":     invoice_id,
        "invoice_number": inv.number,
        **result,
    })


@router.post("/push-invoices-bulk", summary="Sincronizar facturas pendientes en lote")
def push_invoices_bulk(
    payload: dict = Body(default={}),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("finanzas.responsables")),
):
    """
    Envía todas las facturas en estado 'sent' que no han sido sincronizadas aún.
    """
    provider = payload.get("provider", "xero")
    limit    = int(payload.get("limit", 50))
    cfg      = _get_cfg(provider, db)
    results  = accounting_hub_service.enviar_facturas_pendientes(db, provider, cfg, limit)

    synced = sum(1 for r in results if r["status"] == "synced")
    return APIResponse.ok(data={
        "ok":      True,
        "provider": provider,
        "total":   len(results),
        "synced":  synced,
        "errors":  sum(1 for r in results if r["status"] == "error"),
        "results": results,
    })


# ── Pull de contactos ──────────────────────────────────────────────────────────

@router.get("/xero/contacts", summary="Ver los contactos/clientes de Xero")
def pull_xero_contacts(
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("finanzas.responsables")),
):
    """Obtiene los contactos de Xero (solo lectura)."""
    return APIResponse.ok(data=_contactos_de_xero(db))


@router.post("/xero/contacts/import", summary="Importar los contactos de Xero como clientes")
def import_xero_contacts(
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("finanzas.responsables")),
):
    """PENDIENTE 55 [A2]: antes `GET /xero/contacts?import_to_contecflow=true` creaba clientes con un GET (sin la
    comprobación CSRF y repetible con un simple enlace)."""
    result = _contactos_de_xero(db)
    result["imported_to_contecflow"] = accounting_hub_service.import_xero_contacts(db, result["contacts"], actor=current_user)
    return APIResponse.ok(data=result)


def _contactos_de_xero(db: Session) -> dict:
    # import tardío: los tests sustituyen `pull_contacts_from_xero`
    from app.services.integrations import pull_contacts_from_xero
    result = pull_contacts_from_xero(_get_cfg("xero", db))
    if not result["ok"]:
        raise error_http(400, "servicio_externo_fallo", detail=f"Error Xero: {result.get('error')}", servicio="Xero")
    return result


# ── Estado de sincronización ───────────────────────────────────────────────────

@router.get("/sync-status", summary="Estado de sincronización contable")
def sync_status(
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("finanzas.responsables")),
):
    return APIResponse.ok(data=accounting_hub_service.get_sync_status(db))
