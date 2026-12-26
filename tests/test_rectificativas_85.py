"""Facturas rectificativas (PENDIENTE 85, docs/FACTURACION_COBROS.md §Rectificativas)."""
from __future__ import annotations

import io
import json
from datetime import date, timedelta

import pytest

from tests.conftest import auth

B = "/api/v1/invoices"
HOY = date(2026, 6, 15)  # el día que fija `reloj_fijo`
pytestmark = pytest.mark.usefixtures("reloj_fijo")


@pytest.fixture
def api(client, admin_token):
    """`api(metodo, ruta, json)` → (código HTTP, cuerpo)."""
    def llamar(metodo: str, ruta: str = "", cuerpo=None):
        r = client.request(metodo, f"{B}{ruta}", headers=auth(admin_token), json=cuerpo)
        return r.status_code, r.json()
    return llamar


@pytest.fixture
def factura(db):
    """Una factura enviada de 1.000 + 21 % en dos líneas (6 h × 100 y 4 h × 100)."""
    from app.models.billing_reports import Invoice, InvoiceLine, InvoiceStatus
    inv = Invoice(organization_id="1", number="FV-R-0001", client_name="Cliente de prueba", client_vat="B00000000",
                  subtotal=1000, tax_rate=21, tax_amount=210, total=1210, currency="EUR",
                  issue_date=HOY - timedelta(days=40), due_date=HOY + timedelta(days=30), status=InvoiceStatus.sent)
    db.add(inv)
    db.flush()
    for orden, horas in enumerate((6, 4)):
        db.add(InvoiceLine(invoice_id=inv.id, organization_id="1", order=orden, description=f"Trabajo {orden}",
                           quantity=horas, unit="h", unit_price=100, amount=horas * 100))
    db.commit()
    return inv


def _rectificar(api, inv, **datos):
    estado, r = api("POST", f"/{inv.id}/rectificar", {"motivo": "importe_erroneo", **datos})
    assert estado == 201, r
    return r["data"]


def _emitir(client, token, fid):
    return client.patch(f"/api/v1/billing-reports/invoices/{fid}/status", headers=auth(token), json={"status": "sent"})


def test_entera_sin_cobrar_se_compensa_y_el_neto_es_cero(client, db, api, admin_token, factura):
    r = _rectificar(api, factura)
    assert r["status"] == "draft" and r["number"].startswith("REC-") and r["rectifica_numero"] == factura.number
    assert (r["subtotal"], r["tax_amount"], r["total"]) == (-1000, -210, -1210)
    assert [l["quantity"] for l in r["lines"]] == [-6, -4]
    antes = api("GET", "/summary")[1]["data"]
    assert _emitir(client, admin_token, r["id"]).status_code == 200
    original, rectificativa = api("GET", f"/{factura.id}")[1]["data"], api("GET", f"/{r['id']}")[1]["data"]
    assert (original["status"], original["importe_rectificado"], original["rectificable"]) == ("paid", 1210, False)
    assert [x["number"] for x in original["rectificativas"]] == [r["number"]]
    assert rectificativa["status"] == "paid"
    despues = api("GET", "/summary")[1]["data"]
    # El borrador contaba en lo facturado pero no en lo pendiente; emitida, no queda nada por cobrar ni cobrado.
    assert (antes["total_pending"], despues["total_pending"], despues["total_paid"], despues["total_invoiced"]) == (1210, 0, 0, 0)
    # La compensación es de las dos facturas a la vez: ni se quita ni se concilia.
    cobro = api("GET", f"/{factura.id}/cobros")[1]["data"]["cobros"][0]
    assert cobro["medio"] == "compensacion" and cobro["referencia"] == r["number"]
    for metodo, ruta, cuerpo in (("DELETE", "", None), ("POST", "/conciliar", {"conciliado": True})):
        estado, d = api(metodo, f"/{factura.id}/cobros/{cobro['id']}{ruta}", cuerpo)
        assert (estado, d["code"]) == (409, "cobro_de_rectificativa")


def test_parcial_de_una_factura_ya_cobrada_deja_una_devolucion(client, api, admin_token, factura):
    assert api("POST", f"/{factura.id}/cobros", {"importe": 1210})[0] == 201
    r = _rectificar(api, factura, motivo="devolucion")
    lineas = [{**r["lines"][0], "quantity": -1}]
    estado, d = api("PATCH", f"/{r['id']}", {"lines": lineas, "tax_rate": 0, "due_date": str(HOY)})
    assert estado == 200, d
    assert d["data"]["total"] == -121 and d["data"]["tax_rate"] == 21   # el impuesto es el de la original
    assert _emitir(client, admin_token, r["id"]).status_code == 200
    d = api("GET", f"/{r['id']}/cobros")[1]["data"]
    assert (d["saldo"], d["devolucion"], d["cobrable"], d["estado_cobro"]) == (-121, True, True, "pendiente")
    assert api("POST", f"/{r['id']}/cobros", {"importe": 122})[1]["code"] == "cobro_supera_saldo"
    d = api("POST", f"/{r['id']}/cobros", {"importe": 121})[1]["data"]
    assert (d["cobrado"], d["saldo"], d["estado_cobro"]) == (-121, 0, "cobrada")
    assert api("GET", f"/{r['id']}")[1]["data"]["status"] == "paid"
    # Lo que queda por rectificar: 5 h de la primera línea y las 4 de la segunda.
    otra = _rectificar(api, factura)
    assert [l["quantity"] for l in otra["lines"]] == [-5, -4] and otra["total"] == -1089


def test_cobrada_en_parte_compensa_lo_pendiente_y_devuelve_el_resto(client, api, admin_token, factura):
    cobro = api("POST", f"/{factura.id}/cobros", {"importe": 500})[1]["data"]["cobros"][0]
    r = _rectificar(api, factura)
    assert _emitir(client, admin_token, r["id"]).status_code == 200
    assert api("GET", f"/{r['id']}/cobros")[1]["data"]["saldo"] == -500
    # El cobro de 500 estaba mal apuntado: al quitarlo ya no hay nada que devolver.
    assert api("DELETE", f"/{factura.id}/cobros/{cobro['id']}")[0] == 200
    assert api("GET", f"/{r['id']}/cobros")[1]["data"]["saldo"] == 0
    assert api("GET", f"/{factura.id}/cobros")[1]["data"]["saldo"] == 0


def test_reglas(client, db, api, admin_token, factura):
    def codigo(metodo, ruta, cuerpo=None):
        return api(metodo, ruta, cuerpo)[1].get("code")
    ruta = f"/{factura.id}/rectificar"
    assert codigo("POST", ruta, {"motivo": "porque_si"}) == "rectificativa_motivo_no_valido"
    assert codigo("POST", ruta, {"motivo": "otro", "issue_date": str(HOY + timedelta(days=1))}) == "rectificativa_fecha_no_valida"
    r = _rectificar(api, factura)
    assert codigo("POST", ruta, {"motivo": "otro"}) == "rectificativa_ya_en_borrador"
    linea = r["lines"][0]
    assert codigo("PATCH", f"/{r['id']}", {"lines": [{**linea, "quantity": -60}]}) == "rectificativa_supera_original"
    assert codigo("PATCH", f"/{r['id']}", {"lines": [{**linea, "quantity": 1}]}) == "rectificativa_en_negativo"
    assert api("GET", f"/{r['id']}")[1]["data"]["total"] == -1210   # lo rechazado no se guarda
    assert _emitir(client, admin_token, r["id"]).status_code == 200
    anular = client.patch(f"/api/v1/billing-reports/invoices/{r['id']}/status", headers=auth(admin_token), json={"status": "cancelled"})
    assert anular.status_code in (400, 409)
    assert codigo("POST", f"/{r['id']}/rectificar", {"motivo": "otro"}) == "factura_no_rectificable"
    assert codigo("POST", ruta, {"motivo": "otro"}) == "factura_no_rectificable"
    # Una factura normal sigue sin admitir cantidades negativas.
    from app.models.billing_reports import InvoiceStatus
    factura.status, factura.importe_rectificado = InvoiceStatus.draft, 0
    db.commit()
    assert codigo("PATCH", f"/{factura.id}", {"lines": [{"description": "x", "quantity": -1, "unit_price": 1}]}) == "factura_cantidad_negativa"


def test_volver_a_facturar_libera_las_horas(client, db, api, admin_token, factura, monkeypatch):
    liberadas = []
    monkeypatch.setattr("app.services.billing_reports_service.facturas.liberar_lo_facturado", lambda _db, inv: liberadas.append(inv.number))
    r = _rectificar(api, factura, volver_a_facturar=True)
    assert liberadas == []
    assert _emitir(client, admin_token, r["id"]).status_code == 200
    assert liberadas == [factura.number]


def test_aprobada_en_la_bandeja_tambien_compensa(db, api, factura):
    from types import SimpleNamespace

    from app.models.billing_reports import Invoice
    from app.services.approval_engine.fuentes import _aplicar_factura
    r = _rectificar(api, factura)
    _aplicar_factura(SimpleNamespace(entity_id=r["id"], contexto='{"amount": 1210}'), "approve", True, None, None, db)
    db.expire_all()
    assert db.get(Invoice, r["id"]).status.value == "paid" and float(db.get(Invoice, factura.id).importe_rectificado) == 1210


@pytest.mark.parametrize("idioma,titulo", [("es", "RECTIFICATIVA"), ("en", "CREDIT NOTE")])
def test_pdf_dice_a_cual_rectifica_y_por_que(db, api, factura, monkeypatch, idioma, titulo):
    from pypdf import PdfReader

    from app.models.billing_reports import Invoice
    from app.services import invoice_pdf
    monkeypatch.setattr(invoice_pdf, "idioma_de_la_factura", lambda *a, **k: idioma)
    r = _rectificar(api, factura)
    texto = PdfReader(io.BytesIO(invoice_pdf.pdf_de_factura(db, db.get(Invoice, r["id"])))).pages[0].extract_text()
    assert titulo in texto and factura.number in texto and r["number"] in texto
    assert invoice_pdf.RECTIFICATIVA[idioma]["motivo_importe_erroneo"] in texto


def test_a_contabilidad_va_como_nota_de_abono_en_positivo(monkeypatch):
    from app.services import integrations
    enviado = {}
    monkeypatch.setattr(integrations, "_xero_request", lambda cfg, metodo, ruta, cuerpo=None: enviado.update(ruta=ruta, cuerpo=cuerpo)
                        or {"ok": True, "data": {"CreditNotes": [{"CreditNoteID": "X"}]}})
    r = integrations.push_invoice_to_xero({}, {"number": "REC-1", "client_name": "C", "currency": "EUR", "rectificativa": True,
                                              "lines": [{"description": "a", "quantity": -2, "unit_price": 10}]})
    nota = enviado["cuerpo"]["CreditNotes"][0]
    assert r == {"ok": True, "xero_invoice_id": "X"} and enviado["ruta"] == "/CreditNotes"
    assert nota["Type"] == "ACCRECCREDIT" and nota["CreditNoteNumber"] == "REC-1" and nota["LineItems"][0]["Quantity"] == 2
    assert "-" not in json.dumps([l["Quantity"] for l in nota["LineItems"]])


def test_con_el_mes_cerrado_se_cobra_y_se_rectifica_pero_no_se_toca_la_factura(client, db, api, admin_token, factura):
    from app.models.cierre_de_periodos import PeriodoCerrado
    emitida = factura.issue_date
    db.add(PeriodoCerrado(organization_id="1", ambito="facturas", anio=emitida.year, mes=emitida.month))
    db.commit()
    assert api("POST", f"/{factura.id}/cobros", {"importe": 210})[0] == 201
    r = _rectificar(api, factura)
    assert _emitir(client, admin_token, r["id"]).status_code == 200
    d = api("GET", f"/{factura.id}")[1]["data"]
    assert (d["status"], d["importe_rectificado"], d["importe_cobrado"]) == ("paid", 1210, 1210)
    # El contenido fiscal sigue cerrado, y no se puede fechar una rectificativa dentro del mes cerrado.
    from app.core.errores import ErrorDeDominio
    factura.total = 1
    with pytest.raises(ErrorDeDominio):
        db.commit()
    db.rollback()
