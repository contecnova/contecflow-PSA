"""Cobros de facturas y pagos a proveedores (PENDIENTE 74, docs/FACTURACION_COBROS.md).

Parcial → cobrada → quitar; saldo y estado de cobro; reglas (importe, fecha, saldo, borrador, conciliado);
«Pagada» sin detalle apunta un cobro; pagos con segregación; privilegios; rastro en la auditoría.
"""
from __future__ import annotations

from datetime import date, timedelta

import pytest

from app.core import timeutil
from tests.conftest import auth

pytestmark = pytest.mark.usefixtures("reloj_fijo")

B = "/api/v1/invoices"


def _factura(db, estado="sent", total=1210.0, vence_en=30, numero="FV-T-0001"):
    from app.models.billing_reports import Invoice, InvoiceStatus
    hoy = timeutil.today()
    inv = Invoice(organization_id="1", number=numero, client_name="Cliente de prueba", subtotal=1000, tax_rate=21,
                  tax_amount=210, total=total, currency="EUR", issue_date=hoy - timedelta(days=40),
                  due_date=hoy + timedelta(days=vence_en), status=InvoiceStatus(estado))
    db.add(inv)
    db.commit()
    return inv


def _cobrar(client, token, fid, importe, **extra):
    return client.post(f"{B}/{fid}/cobros", headers=auth(token), json={"importe": importe, **extra})


def test_parcial_cobrada_y_quitar(client, db, admin_token):
    inv = _factura(db)
    r = _cobrar(client, admin_token, inv.id, 500, medio="transferencia", referencia="TRF 1")
    assert r.status_code == 201, r.text
    d = r.json()["data"]
    assert (d["cobrado"], d["saldo"], d["estado_cobro"]) == (500.0, 710.0, "parcial")
    assert d["cobros"][0]["registrado_por"] and "-" not in d["cobros"][0]["registrado_por"][:9]   # nombre, no id
    db.refresh(inv)
    assert inv.status.value == "sent" and float(inv.importe_cobrado) == 500.0
    # Más de lo pendiente: no.
    r = _cobrar(client, admin_token, inv.id, 711)
    assert r.status_code == 422 and r.json()["code"] == "cobro_supera_saldo"
    d = _cobrar(client, admin_token, inv.id, 710).json()["data"]
    assert (d["saldo"], d["estado_cobro"], d["cobrable"]) == (0.0, "cobrada", False)
    db.refresh(inv)
    assert inv.status.value == "paid" and inv.paid_date == timeutil.today()
    # Conciliado no se quita; desconciliado sí, y la factura vuelve a «enviada».
    c1 = d["cobros"][1]["id"]
    assert client.post(f"{B}/{inv.id}/cobros/{c1}/conciliar", headers=auth(admin_token),
                       json={"conciliado": True}).json()["data"]["cobros"][1]["conciliado"] is True
    r = client.delete(f"{B}/{inv.id}/cobros/{c1}", headers=auth(admin_token))
    assert r.status_code == 409 and r.json()["code"] == "cobro_conciliado_no_se_quita"
    client.post(f"{B}/{inv.id}/cobros/{c1}/conciliar", headers=auth(admin_token), json={"conciliado": False})
    d = client.delete(f"{B}/{inv.id}/cobros/{c1}", headers=auth(admin_token)).json()["data"]
    assert (d["cobrado"], d["estado_cobro"]) == (500.0, "parcial")
    db.refresh(inv)
    assert inv.status.value == "sent" and inv.paid_date is None


def test_reglas_de_alta(client, db, admin_token):
    borrador = _factura(db, estado="draft", numero="FV-T-0002")
    r = _cobrar(client, admin_token, borrador.id, 10)
    assert r.status_code == 409 and r.json()["code"] == "cobro_factura_no_cobrable"
    inv = _factura(db, numero="FV-T-0003")
    assert _cobrar(client, admin_token, inv.id, 0).status_code == 422
    r = _cobrar(client, admin_token, inv.id, 10, fecha=str(timeutil.today() + timedelta(days=1)))
    assert r.json()["code"] == "cobro_fecha_no_valida"
    r = _cobrar(client, admin_token, inv.id, 10, fecha=str(timeutil.today() - timedelta(days=60)))
    assert r.json()["code"] == "cobro_fecha_no_valida"
    assert _cobrar(client, admin_token, inv.id, 10, medio="bitcoin").json()["code"] == "cobro_medio_no_valido"


def test_vencida_y_pagada_sin_detalle(client, db, admin_token):
    inv = _factura(db, vence_en=-5, numero="FV-T-0004")
    d = _cobrar(client, admin_token, inv.id, 100).json()["data"]
    assert d["estado_cobro"] == "vencida"
    db.refresh(inv)
    assert inv.status.value == "overdue"
    # «Pagada» desde la lista: un cobro automático por lo pendiente.
    r = client.patch(f"/api/v1/billing-reports/invoices/{inv.id}/status", headers=auth(admin_token),
                     json={"status": "paid"})
    assert r.status_code == 200, r.text
    d = client.get(f"{B}/{inv.id}/cobros", headers=auth(admin_token)).json()["data"]
    assert (len(d["cobros"]), d["saldo"], d["estado_cobro"]) == (2, 0.0, "cobrada")
    assert d["cobros"][1]["medio"] == "otro"
    # Una factura con cobros no se anula.
    otra = _factura(db, numero="FV-T-0005")
    _cobrar(client, admin_token, otra.id, 50)
    r = client.patch(f"/api/v1/billing-reports/invoices/{otra.id}/status", headers=auth(admin_token),
                     json={"status": "cancelled"})
    assert r.status_code == 409 and r.json()["code"] == "factura_con_cobros_no_se_anula"


def test_auditoria_y_privilegios(client, db, admin_token, dev_token):
    from app.models.enterprise import AuditLog
    inv = _factura(db, numero="FV-T-0006")
    assert client.get(f"{B}/{inv.id}/cobros", headers=auth(dev_token)).status_code == 403
    assert _cobrar(client, dev_token, inv.id, 10).status_code == 403
    _cobrar(client, admin_token, inv.id, 10)
    fila = db.query(AuditLog).filter(AuditLog.resource == "cobros", AuditLog.action == "CREATE").first()
    assert fila is not None and fila.resource_name == "FV-T-0006"


def test_pagos_a_proveedor_con_segregacion(client, db, admin_token):
    from app.models.enterprise import Subcontractor, SubcontractorInvoice
    from app.models.user import User
    admin = db.query(User).filter(User.username == "admin").first()
    otro = db.query(User).filter(User.username != "admin", User.organization_id == "1").first()
    sub = Subcontractor(organization_id="1", code="PRV-T1", name="Proveedor de prueba", is_active=True)
    db.add(sub)
    db.flush()
    hoy = timeutil.today()
    mia = SubcontractorInvoice(organization_id="1", subcontractor_id=sub.id, invoice_number="P-1", issue_date=hoy,
                               amount=100, total=121, status="approved", created_by=admin.id)
    ajena = SubcontractorInvoice(organization_id="1", subcontractor_id=sub.id, invoice_number="P-2", issue_date=hoy,
                                 amount=100, total=121, status="approved", created_by=otro.id)
    recibida = SubcontractorInvoice(organization_id="1", subcontractor_id=sub.id, invoice_number="P-3", issue_date=hoy,
                                    amount=100, total=121, status="received", created_by=otro.id)
    aprobada_por_mi = SubcontractorInvoice(organization_id="1", subcontractor_id=sub.id, invoice_number="P-4",
                                           issue_date=hoy, amount=100, total=121, status="approved", created_by=otro.id,
                                           approved_by=admin.id)
    db.add_all([mia, ajena, recibida, aprobada_por_mi])
    db.commit()
    base = f"/api/v1/enterprise/subcontractors/{sub.id}/invoices"
    r = client.post(f"{base}/{mia.id}/pagos", headers=auth(admin_token), json={"importe": 50})
    assert r.status_code == 403 and r.json()["code"] == "factura_subcontrata_misma_persona"
    # PENDIENTE 175: quien la aprobó tampoco la paga, ni con un pago ni marcándola como pagada.
    for r in (client.post(f"{base}/{aprobada_por_mi.id}/pagos", headers=auth(admin_token), json={"importe": 50}),
              client.patch(f"{base}/{aprobada_por_mi.id}", headers=auth(admin_token), json={"status": "paid"})):
        assert r.status_code == 403 and r.json()["code"] == "factura_subcontrata_aprobador_no_paga"
    r = client.post(f"{base}/{recibida.id}/pagos", headers=auth(admin_token), json={"importe": 50})
    assert r.status_code == 409 and r.json()["code"] == "pago_factura_no_pagable"
    d = client.post(f"{base}/{ajena.id}/pagos", headers=auth(admin_token), json={"importe": 21}).json()["data"]
    assert (d["pagado"], d["saldo"], d["pagable"]) == (21.0, 100.0, True)
    d = client.post(f"{base}/{ajena.id}/pagos", headers=auth(admin_token), json={"importe": 100}).json()["data"]
    assert (d["saldo"], d["pagable"]) == (0.0, False)
    db.refresh(ajena)
    assert ajena.status == "paid" and ajena.paid_date == hoy and float(ajena.importe_pagado) == 121.0


def test_estado_de_cobro():
    from app.services.cobros_service import estado_de_cobro
    hoy = date(2026, 12, 13)
    assert estado_de_cobro(100, 0, hoy + timedelta(days=1), hoy) == "pendiente"
    assert estado_de_cobro(100, 40, hoy + timedelta(days=1), hoy) == "parcial"
    assert estado_de_cobro(100, 40, hoy - timedelta(days=1), hoy) == "vencida"
    assert estado_de_cobro(100, 100, hoy - timedelta(days=1), hoy) == "cobrada"
    assert estado_de_cobro("100.005", "100.01", None, hoy) == "cobrada"     # céntimos exactos (Decimal)
