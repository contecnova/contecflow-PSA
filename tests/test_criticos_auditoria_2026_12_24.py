"""Los críticos de la auditoría del 24-12-2026 (PENDIENTE 167 a 171, 173 y 217): cada test reproduce el fallo.

Los demás van con los suyos: el coste convertido dos veces (172) en `test_margen_unico_2026_11_23.py`, y el pago por
quien aprobó (175) en `test_cobros_p74.py`. Que dos decisiones a la vez no entren las dos (174) necesita PostgreSQL: en
SQLite no hay bloqueo de filas; aquí se comprueba que la segunda no vale."""
from __future__ import annotations

import json
import uuid
from datetime import date, timedelta

import pytest

from app.models.billing_reports import ApprovalRequest, Invoice, InvoiceLine, InvoiceStatus
from app.models.cierre_de_periodos import PeriodoCerrado
from app.models.imputation import Imputation
from app.models.project import Project, ProjectStatus, ProjectType
from app.models.user import User
from tests.conftest import auth
from tests.test_aprobaciones_cambios_facturas_caducidad import _enviar, _flujo
from tests.test_bandeja_gastos_horas_ausencias import _bandeja

HOY = date(2026, 6, 15)  # el día que fija `reloj_fijo`
B = "/api/v1/invoices"
pytestmark = pytest.mark.usefixtures("reloj_fijo")


# ── 167: previsiones con tope ─────────────────────────────────────────────────

@pytest.mark.parametrize("ruta", [
    "/api/v1/revenue-recognition/dashboard?months=100000000", "/api/v1/revenue-recognition/dashboard?year=99999999",
    "/api/v1/pipeline/forecast?months=100000000", "/api/v1/revenue-forecast?months_ahead=100000000"])
def test_un_numero_enorme_de_meses_se_rechaza(client, admin_token, ruta):
    metodo = "POST" if "revenue-forecast" in ruta else "GET"
    assert client.request(metodo, ruta, headers=auth(admin_token)).status_code == 422


@pytest.mark.parametrize("ruta", ["/api/v1/revenue-recognition/dashboard", "/api/v1/revenue-forecast"])
def test_los_ingresos_de_la_empresa_no_los_ve_cualquiera(client, dev_token, ruta):
    metodo = "POST" if "revenue-forecast" in ruta else "GET"
    assert client.request(metodo, ruta, headers=auth(dev_token)).status_code == 403


# ── 168: rectificar una parte no libera el resto ──────────────────────────────

@pytest.fixture
def con_horas(db):
    """Factura enviada de dos líneas, cada una con su imputación."""
    db.add(Project(id="p-crit", code="P-CRIT", name="Críticos", status=ProjectStatus.active,
                   project_type=ProjectType.development, organization_id="1"))
    inv = Invoice(id="f-crit", organization_id="1", number="FV-C-1", client_name="Acme", subtotal=1000, tax_rate=21,
                  tax_amount=210, total=1210, currency="EUR", issue_date=HOY - timedelta(days=40), project_id="p-crit",
                  status=InvoiceStatus.sent)
    db.add(inv)
    db.flush()
    dev = db.query(User).filter(User.username == "dev_test").one()
    for i, horas in enumerate((6, 4)):
        db.add(Imputation(id=f"i-crit-{i}", user_id=dev.id, project_id="p-crit", date=HOY - timedelta(days=45 + i),
                          hours=horas, organization_id="1", is_billable=True, is_invoiced=True, invoiced_invoice_id=inv.id))
        db.add(InvoiceLine(invoice_id=inv.id, organization_id="1", order=i, description=f"Trabajo {i}", quantity=horas,
                           unit="h", unit_price=100, amount=horas * 100, source_type="timesheet",
                           source_ids=json.dumps([f"i-crit-{i}"])))
    db.commit()
    return inv


def _facturadas(db) -> list:
    db.expire_all()
    return [db.get(Imputation, f"i-crit-{i}").is_invoiced for i in (0, 1)]


def _rectificar(client, token, fid, lineas=lambda ls: ls):
    r = client.post(f"{B}/{fid}/rectificar", headers=auth(token),
                    json={"motivo": "importe_erroneo", "volver_a_facturar": True})
    assert r.status_code == 201, r.text
    borrador = r.json()["data"]
    r = client.patch(f"{B}/{borrador['id']}", headers=auth(token), json={"lines": lineas(borrador["lines"])})
    assert r.status_code == 200, r.text
    assert _enviar(client, token, borrador["id"]).status_code == 200


def test_rectificar_una_parte_solo_libera_las_lineas_enteras(client, db, admin_token, con_horas):
    # 1 h de la primera línea: a medias, no se libera nada.
    _rectificar(client, admin_token, con_horas.id, lambda ls: [{**ls[0], "quantity": -1}])
    assert _facturadas(db) == [True, True]
    # Las 5 que quedaban de la primera: ya está entera. La segunda sigue facturada.
    _rectificar(client, admin_token, con_horas.id, lambda ls: ls[:1])
    assert _facturadas(db) == [False, True]
    _rectificar(client, admin_token, con_horas.id)
    assert _facturadas(db) == [False, False]


# ── 169: se emite lo que se aprobó ────────────────────────────────────────────

@pytest.fixture
def pendiente(client, db, admin_token, pm_token):
    """Una factura de 121 € que espera la aprobación de un PM: (factura, solicitud)."""
    _flujo(client, admin_token, "invoice", approver_role="pm")
    r = client.post(B, headers=auth(admin_token), json={
        "client_name": "Acme", "issue_date": str(HOY), "tax_rate": 21,
        "lines": [{"description": "Trabajo", "quantity": 1, "unit_price": 100}]})
    assert r.status_code in (200, 201), r.text
    fid = r.json()["data"]["id"]
    assert _enviar(client, admin_token, fid).status_code == 409
    return fid, next(p["id"] for p in _bandeja(client, pm_token) if p["entity_id"] == fid)


def _aprobar(client, token, sid):
    return client.post(f"/api/v1/approvals/requests/{sid}/decide", json={"decision": "approved"}, headers=auth(token))


def test_mientras_espera_aprobacion_no_se_cambia(client, admin_token, pm_token, pendiente, db):
    fid, sid = pendiente
    r = client.patch(f"{B}/{fid}", headers=auth(admin_token),
                     json={"lines": [{"description": "Trabajo", "quantity": 1, "unit_price": 9000}]})
    assert (r.status_code, r.json()["code"]) == (409, "factura_en_aprobacion_no_editable")
    assert _aprobar(client, pm_token, sid).status_code == 200
    db.expire_all()
    assert (db.get(Invoice, fid).status.value, float(db.get(Invoice, fid).total)) == ("sent", 121.0)


def test_si_el_importe_ya_no_es_el_aprobado_no_se_emite(client, db, admin_token, pm_token, pendiente):
    fid, sid = pendiente
    db.get(Invoice, fid).total = 9000
    db.commit()
    r = _aprobar(client, pm_token, sid)
    assert (r.status_code, r.json()["code"]) == (409, "factura_cambiada_tras_pedir_aprobacion")
    db.expire_all()
    assert db.get(Invoice, fid).status.value == "draft"
    assert db.get(ApprovalRequest, sid).status == "pending"
    # Una aprobación antigua no vale para el importe nuevo: se pide otra.
    db.get(ApprovalRequest, sid).status = "approved"
    db.commit()
    assert _enviar(client, admin_token, fid).status_code == 409
    assert db.query(ApprovalRequest).filter(ApprovalRequest.entity_id == fid).count() == 2


def test_una_solicitud_decidida_ni_se_decide_otra_vez_ni_se_cancela(client, admin_token, pm_token, pendiente):
    _, sid = pendiente
    assert _aprobar(client, pm_token, sid).status_code == 200
    assert _aprobar(client, pm_token, sid).status_code == 400
    r = client.post(f"/api/v1/approvals/requests/{sid}/cancel", headers=auth(admin_token))
    assert r.status_code == 400, r.text


# ── 170: con el mes cerrado ni se emite ni se anula ───────────────────────────

def _cerrar(db, dia: date) -> None:
    db.add(PeriodoCerrado(organization_id="1", ambito="facturas", anio=dia.year, mes=dia.month))
    db.commit()


def test_con_el_mes_cerrado_no_se_anula_una_emitida_ni_se_emite_un_borrador(client, db, admin_token, con_horas):
    db.add(Invoice(id="f-borrador", organization_id="1", number="FV-C-2", client_name="Acme", subtotal=1, tax_rate=0,
                   tax_amount=0, total=1, currency="EUR", issue_date=con_horas.issue_date, status=InvoiceStatus.draft))
    db.commit()
    _cerrar(db, con_horas.issue_date)

    def estado(fid, nuevo):
        r = client.patch(f"/api/v1/billing-reports/invoices/{fid}/status", headers=auth(admin_token), json={"status": nuevo})
        return r.status_code, r.json().get("code")
    assert estado(con_horas.id, "cancelled") == (409, "periodo_cerrado")
    assert _facturadas(db) == [True, True]
    assert estado("f-borrador", "sent") == (409, "periodo_cerrado")
    assert estado(con_horas.id, "paid")[0] == 200      # cobrarla, sí


def test_en_un_mes_cerrado_no_se_aprueba_su_emision(client, db, pm_token, pendiente):
    fid, sid = pendiente
    _cerrar(db, HOY)
    r = _aprobar(client, pm_token, sid)
    assert (r.status_code, r.json()["code"]) == (409, "periodo_cerrado")
    db.expire_all()
    assert (db.get(Invoice, fid).status.value, db.get(ApprovalRequest, sid).status) == ("draft", "pending")


# ── 171: facturas de cuota ────────────────────────────────────────────────────

def test_la_factura_de_cuota_lleva_linea_impuesto_y_vencimiento_y_no_sale_de_proyectos_terminados(db):
    from app.services.trabajos_de_fondo import generar_facturas_de_retainer
    for estado in ("active", "completed", "closed", "cancelled", "archived"):
        db.add(Project(id=str(uuid.uuid4()), code=f"RET-{estado}", name=estado, status=ProjectStatus(estado),
                       project_type=ProjectType.development, organization_id="1", billing_type="recurring_retainer",
                       retainer_amount=1500, retainer_day=1, is_billable=True, currency="EUR"))
    db.commit()
    db.info["organization_id"] = "1"
    assert generar_facturas_de_retainer(db, "1")["generated"] == ["RET-active"]
    inv = db.query(Invoice).one()
    assert (float(inv.subtotal), float(inv.tax_amount), float(inv.total)) == (1500, 315, 1815)
    assert inv.due_date == inv.issue_date + timedelta(days=30)
    linea = db.query(InvoiceLine).filter(InvoiceLine.invoice_id == inv.id).one()
    assert (float(linea.quantity), float(linea.amount), linea.organization_id) == (1, 1500, "1") and linea.description
    assert generar_facturas_de_retainer(db, "1")["count"] == 0      # una por mes


# ── 173: el ingreso de precio cerrado y cuota sale del contrato ───────────────

def _proyecto_de_contrato(db, pid, **campos):
    p = Project(id=pid, code=pid.upper(), name=pid, status=ProjectStatus.active, project_type=ProjectType.development,
                organization_id="1", is_billable=True, billing_rate=100,
                **{"currency": "EUR", "start_date": date(2026, 4, 10), **campos})
    db.add(p)
    db.flush()
    for i, (dia, horas) in enumerate(((date(2026, 4, 15), 60), (date(2026, 5, 15), 40))):
        db.add(Imputation(id=f"{pid}-{i}", user_id="dev-test-id", project_id=pid, date=dia, hours=horas, cost_amount=horas * 20,
                          is_billable=True, organization_id="1"))
    db.commit()
    return p


def _tareas(db, pid, hechas, por_hacer):
    from app.models.task import Task, TaskStatus
    for i in range(hechas + por_hacer):
        db.add(Task(id=f"t-{pid}-{i}", code=f"{pid}-{i}", title=f"T{i}", project_id=pid, organization_id="1",
                    status=TaskStatus.done if i < hechas else TaskStatus.todo))
    db.commit()


def _ingreso(db, p, desde=None, hasta=None):
    from app.services.margen_de_proyectos import margen_en_bloque
    return margen_en_bloque(db, [p], desde, hasta)[p.id]["revenue"]


def test_a_precio_cerrado_se_gana_el_contrato_por_el_avance(db):
    p = _proyecto_de_contrato(db, "p-cerrado", billing_type="fixed_price", contract_amount=5000)
    _tareas(db, p.id, 1, 1)
    assert _ingreso(db, p) == 2500                                          # 50 % de 5.000; por horas serían 10.000
    assert _ingreso(db, p, date(2026, 4, 1), date(2026, 4, 30)) == 1500     # repartido por horas: 60 de 100
    assert _ingreso(db, p, date(2026, 5, 1), date(2026, 5, 31)) == 1000
    p.status = ProjectStatus.completed
    db.commit()
    assert _ingreso(db, p) == 5000                                          # entregado: el contrato, nunca más


def test_a_precio_cerrado_el_margen_final_se_mide_contra_el_contrato(db):
    from app.services.profitability_service import calc_project_profitability
    p = _proyecto_de_contrato(db, "p-final", billing_type="fixed_price", contract_amount=5000, budget_amount=4000)
    _tareas(db, p.id, 1, 1)
    r = calc_project_profitability(p, db)
    assert r["margin_at_completion"] == round((5000 - r["eac"]) / 5000 * 100, 1)


def test_el_margen_final_convierte_el_contrato_a_la_moneda_de_la_empresa(db, monkeypatch):
    from app.services import currency_rates_service, profitability_service
    monkeypatch.setattr(currency_rates_service, "tipo_o_aviso", lambda _db, de, a, *_: 1.0 if de == a else 0.5)
    p = _proyecto_de_contrato(db, "p-usd", billing_type="fixed_price", contract_amount=5000, budget_amount=4000,
                              currency="USD")
    _tareas(db, p.id, 1, 1)
    r = profitability_service.calc_project_profitability(p, db)
    assert r["billing_revenue"] == 1250                                     # la mitad de 5.000 USD, a 0,5
    assert r["margin_at_completion"] == round((2500 - r["eac"]) / 2500 * 100, 1)


def test_sin_contrato_o_sin_tareas_valen_los_hitos_facturados(db):
    from app.models.financial import ProjectMilestone
    sin_tareas = _proyecto_de_contrato(db, "p-sin-tareas", billing_type="fixed_price", contract_amount=5000)
    sin_contrato = _proyecto_de_contrato(db, "p-sin-contrato", billing_type="fixed_price")
    _tareas(db, sin_contrato.id, 1, 0)
    for p in (sin_tareas, sin_contrato):
        db.add(ProjectMilestone(project_id=p.id, organization_id="1", name="Hito", billing_amount=700, is_billed=True,
                                billed_at=date(2026, 5, 20)))
    db.commit()
    assert (_ingreso(db, sin_tareas), _ingreso(db, sin_contrato)) == (700, 700)


def test_con_cuota_cuenta_la_de_cada_mes_hasta_hoy_o_hasta_su_fin(db):
    p = _proyecto_de_contrato(db, "p-cuota", billing_type="recurring_retainer", retainer_amount=1000)
    assert _ingreso(db, p) == 3000                                          # abril, mayo y junio (hoy es el 15)
    assert _ingreso(db, p, date(2026, 4, 1), date(2026, 4, 30)) == 1000     # empezó el 10: la cuota va entera
    p.end_date_real = date(2026, 5, 31)
    db.commit()
    assert _ingreso(db, p) == 2000
    sin_cuota = _proyecto_de_contrato(db, "p-sin-cuota", billing_type="recurring_retainer", contract_amount=6000,
                                      end_date_planned=date(2026, 9, 30))
    assert _ingreso(db, sin_cuota) == 3000                                  # 6.000 en 6 meses, van 3


def test_las_metricas_y_la_prevision_dan_el_mismo_ingreso(db):
    from app.models.clients import Client
    from app.services.bi_intelligence_service import _month_series
    from app.services.metrics.costs import metric_margin_evolution, metric_revenue_by_client
    db.add(Client(id="c-173", name="Acme", organization_id="1"))
    db.commit()
    p = _proyecto_de_contrato(db, "p-bi", billing_type="fixed_price", contract_amount=5000, client_id="c-173")
    _tareas(db, p.id, 1, 1)
    rango = (date(2026, 4, 1), date(2026, 6, 15), 10)
    assert [f["revenue"] for f in metric_margin_evolution(db, *rango, project_ids=[p.id])[0]] == [1500, 1000]
    assert metric_revenue_by_client(db, *rango, project_ids=[p.id])[0] == [{"label": "Acme", "value": 2500}]
    serie = {f["month"]: f["revenue"] for f in _month_series(db, "1", 3)}
    assert serie == {"2026-04": 1500, "2026-05": 1000, "2026-06": 0}


@pytest.mark.parametrize("mes,meses", [(date(2026, 1, 31), 3), (date(2025, 11, 5), 5)])
def test_los_meses_de_una_cuota_cruzan_el_anio(mes, meses):
    from app.services.ingreso_por_contrato import _meses
    dias = _meses(mes, date(2026, 3, 1))
    assert len(dias) == meses and dias[0] == mes and dias[-1] == date(2026, 3, 1)
