"""Flujo de negocio: una persona registra y envía un gasto, la PM lo revisa en su ficha de aprobación (qué se aprueba
y el circuito) y lo aprueba; la persona lo ve aprobado.

La empresa tiene un flujo de aprobación de gastos de un paso (PM). Se crea por la API como lo haría la dirección
en Configuración > Flujos de aprobación; el resto es por pantalla.
"""
import re
import uuid
from datetime import date

import pytest
from playwright.sync_api import expect

from conftest import URL


def _flujo_de_gastos(api):
    r = api("direccion").post("/api/v1/approvals/workflows", data={
        "name": "Gastos E2E", "entity_type": "expense", "is_default": True})
    assert r.ok, r.text()
    wf = r.json()["data"]["id"]
    r = api("direccion").post(f"/api/v1/approvals/workflows/{wf}/steps", data={
        "step_order": 1, "name": "Revisión de la PM", "approver_type": "role", "approver_role": "pm", "timeout_hours": 48})
    assert r.ok, r.text()


@pytest.mark.uat("UAT-MIT-206", "UAT-MIT-247", "UAT-MIT-218")
def test_gasto_enviado_revisado_en_su_ficha_y_aprobado(como, api):
    _flujo_de_gastos(api)
    concepto = f"Taxi cliente {uuid.uuid4().hex[:6]}"

    # 1. La persona registra el gasto.
    empleado = como("employee")
    empleado.goto(f"{URL}/expenses")
    empleado.get_by_role("button", name="Nuevo gasto").first.click()
    dialogo = empleado.get_by_role("dialog")
    dialogo.get_by_label("Descripción", exact=False).first.fill(concepto)
    dialogo.get_by_label("Importe *").fill("37.50")
    fecha = dialogo.get_by_label("Fecha del gasto", exact=False).first
    fecha.fill(date.today().strftime("%d/%m/%Y"))
    fecha.press("Tab")
    dialogo.get_by_role("button", name="Crear gasto").click()
    expect(dialogo).to_be_hidden(timeout=15_000)

    # 2. Lo envía (vista previa de las políticas y confirmación).
    fila = empleado.get_by_role("row").filter(has_text=concepto).first
    expect(fila).to_be_visible(timeout=15_000)
    fila.get_by_role("button", name="Enviar").click()
    confirmar = empleado.get_by_role("dialog").get_by_role("button", name=re.compile(r"^Enviar"))
    expect(confirmar).to_be_enabled(timeout=15_000)
    confirmar.click()

    # 3. La PM abre la solicitud en su bandeja y ve la ficha: qué se aprueba y el circuito.
    pm = como("pm")
    pm.goto(f"{URL}/approvals")
    titulo = pm.get_by_role("button", name=re.compile(re.escape(concepto))).first
    expect(titulo).to_be_visible(timeout=20_000)
    titulo.click()
    ficha = pm.get_by_role("dialog", name="Solicitud de aprobación")
    expect(ficha).to_be_visible()
    expect(ficha.get_by_text("Qué se aprueba")).to_be_visible(timeout=15_000)
    expect(ficha).to_contain_text("37,50")
    expect(ficha).to_contain_text("Revisión de la PM")
    expect(ficha.get_by_role("list", name="Circuito de aprobación")).to_be_visible()
    expect(ficha).not_to_contain_text(re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-"))  # ningún identificador

    # 4. Aprueba desde la ficha con una nota.
    ficha.get_by_label("Nota (opcional)").fill("Conforme con la política")
    ficha.get_by_role("button", name="Aprobar").click()
    expect(ficha).to_be_hidden(timeout=15_000)
    expect(pm.get_by_role("button", name=re.compile(re.escape(concepto)))).to_have_count(0, timeout=15_000)

    # 5. La persona lo ve aprobado.
    empleado.goto(f"{URL}/expenses")
    expect(empleado.get_by_role("row").filter(has_text=concepto).first).to_contain_text(re.compile("Aprobad"), timeout=20_000)
