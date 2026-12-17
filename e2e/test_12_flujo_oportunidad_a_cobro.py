"""Flujo de negocio: oportunidad ganada → proyecto y contrato → horas imputadas y aprobadas → factura → cobro →
rectificativa y devolución.

Los datos se encadenan por la API con la sesión de cada persona (sus permisos reales) y cada resultado se comprueba en
la pantalla donde esa persona lo mira.
"""
import uuid
from datetime import date

import pytest
from playwright.sync_api import expect

from conftest import URL, datos, rechazado

TARIFA, HORAS = 80, 4


@pytest.mark.uat("UAT-CLI-058", "UAT-CLI-063", "UAT-CLI-068", "UAT-CLI-076", "UAT-CLI-077", "UAT-CLI-078", "UAT-CLI-086",
                 "UAT-CLI-150")
def test_de_la_oportunidad_al_cobro(como, api):
    pm, empleado = api("pm"), api("employee")
    marca = uuid.uuid4().hex[:6]
    nombre, hoy = f"Portal de ventas {marca}", date.today().isoformat()
    luis = datos(empleado.get("/api/v1/auth/me"))["id"]

    # 1. La PM registra la oportunidad y la ve en el embudo.
    op = datos(pm.post("/api/v1/pipeline", data={
        "name": nombre, "client_name": f"Cliente {marca}", "stage": "proposal", "expected_revenue": 12000,
        "hourly_rate": TARIFA, "contract_type": "time_material", "expected_start_date": hoy}))
    pagina = como("pm")
    pagina.goto(f"{URL}/pipeline")
    expect(pagina.get_by_text(nombre).first).to_be_visible(timeout=20_000)

    # 2. La gana: nace el proyecto, una sola vez, y su contrato.
    proyecto = datos(pm.post(f"/api/v1/pipeline/{op['id']}/convert"))["project_id"]
    rechazado(pm.post(f"/api/v1/pipeline/{op['id']}/convert"), 400)
    datos(pm.patch(f"/api/v1/projects/{proyecto}", data={"status": "active"}))
    datos(pm.post(f"/api/v1/projects/{proyecto}/members", data={"user_id": luis, "role": "developer", "allocation_pct": 50}))
    datos(pm.post("/api/v1/contracts", data={
        "name": f"Contrato {marca}", "project_id": proyecto, "client_name": f"Cliente {marca}",
        "contract_type": "time_material", "hourly_rate": TARIFA, "start_date": hoy}))
    pagina.goto(f"{URL}/contracts")
    expect(pagina.get_by_text(f"Contrato {marca}").first).to_be_visible(timeout=20_000)

    # 3. La persona imputa horas facturables; no se las aprueba ella.
    horas = datos(empleado.post("/api/v1/imputations", data={
        "project_id": proyecto, "date": hoy, "hours": HORAS, "description": "Análisis", "is_billable": True}))
    rechazado(empleado.post(f"/api/v1/imputations/{horas['id']}/approve"), 403)
    periodo = {"project_id": proyecto, "date_from": hoy, "date_to": hoy}
    assert datos(pm.post("/api/v1/invoices/from-timesheets", data=periodo))["lines"] == []   # sin aprobar no se factura
    datos(pm.post(f"/api/v1/imputations/{horas['id']}/approve"))

    # 4. Factura con esas horas, sin poder facturarlas dos veces.
    previa = datos(pm.post("/api/v1/invoices/from-timesheets", data=periodo))
    assert sum(li["quantity"] for li in previa["lines"]) == HORAS and previa["subtotal"] > 0, previa
    factura = datos(pm.post("/api/v1/invoices", data={
        "project_id": proyecto, "client_name": previa["client_name"], "issue_date": hoy, "lines": previa["lines"]}))
    assert float(factura["total"]) == previa["total"]
    assert datos(pm.post("/api/v1/invoices/from-timesheets", data=periodo))["lines"] == []
    datos(pm.patch(f"/api/v1/billing-reports/invoices/{factura['id']}/status", data={"status": "sent"}))

    # 5. Cobro parcial y resto: la factura queda cobrada y así se ve. Más de lo pendiente no se admite.
    cobros = f"/api/v1/invoices/{factura['id']}/cobros"
    rechazado(pm.post(cobros, data={"importe": str(previa["total"] + 1)}), 400, 409, 422)
    datos(pm.post(cobros, data={"importe": "100.00"}))
    datos(pm.post(cobros, data={"importe": f"{previa['total'] - 100:.2f}"}))
    assert datos(pm.get(f"/api/v1/invoices/{factura['id']}"))["status"] == "paid"
    pagina.goto(f"{URL}/invoices")
    expect(pagina.get_by_text(f"Cliente {marca}").first).to_be_visible(timeout=20_000)

    # 6. Se rectifica en pantalla una factura ya cobrada: queda por devolver y se apunta la devolución.
    pagina.goto(f"{URL}/invoices?id={factura['id']}")
    pagina.get_by_role("button", name="Rectificar", exact=True).click()
    pagina.get_by_label("Motivo").select_option(label="Devolución")
    pagina.get_by_role("button", name="Crear borrador").click()
    ficha = pagina.get_by_role("dialog")
    expect(ficha.get_by_text("Rectifica a")).to_be_visible(timeout=20_000)
    ficha.get_by_role("button", name="Enviar", exact=True).click()
    ficha.get_by_role("button", name="Registrar devolución").click(timeout=20_000)
    ficha.get_by_role("button", name="Guardar devolución").click()
    expect(ficha.get_by_text("Saldada").first).to_be_visible(timeout=20_000)
    original = datos(pm.get(f"/api/v1/invoices/{factura['id']}"))
    assert original["importe_rectificado"] == previa["total"] and original["rectificable"] is False, original
    rectificativa = datos(pm.get(f"/api/v1/invoices/{original['rectificativas'][0]['id']}"))
    assert (rectificativa["total"], rectificativa["status"]) == (-previa["total"], "paid")
    rechazado(pm.post(f"/api/v1/invoices/{factura['id']}/rectificar", data={"motivo": "otro"}), 409)

    # 7. Quien imputa no ve la facturación.
    rechazado(empleado.get("/api/v1/invoices"), 403)
