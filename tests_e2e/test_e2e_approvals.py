"""E2E: Aprobaciones — bandeja operativa y CRUD de flujos desde la UI.

09-12-2026 (PENDIENTE 48): la definición de flujos salió de `/approvals` (que es la bandeja operativa) a
Configuración › Flujos de aprobación (`/settings/approval-workflows`). Textos desde los diccionarios
(`conftest.texto`), no copiados en el test.
"""
from uuid import uuid4

from conftest import abrir, texto


def test_bandeja_de_aprobaciones(page, vigilante):
    abrir(page, "/approvals", vigilante)
    assert page.get_by_role("heading", level=1, name=texto("approvals.title")).is_visible()
    vigilante.comprobar()


def test_approvals_workflow_crud(page, vigilante):
    """Crea un flujo, le añade un paso, lo ve en la lista y lo borra."""
    suffix = uuid4().hex[:8]
    workflow_name = f"Aprobacion E2E {suffix}"
    step_name = f"Paso E2E {suffix}"

    abrir(page, "/settings/approval-workflows", vigilante)
    # El de la cabecera (el del estado vacío solo sale si la empresa no tiene flujos).
    page.get_by_role("button", name=texto("approvals.new_workflow")).first.click()
    dialog = page.get_by_role("dialog")
    dialog.locator('input[id$="-name"]').fill(workflow_name)
    dialog.locator('select[id$="-entity-type"]').select_option("change_request")
    dialog.locator('input[id$="-description"]').fill("Workflow creado por regression e2e")
    dialog.get_by_role("button", name=texto("approvals.create_workflow")).click()

    page.get_by_text(workflow_name, exact=True).first.wait_for(state="visible", timeout=10000)
    page.get_by_role("button", name=texto("approvals.add_step")).first.click()
    step_dialog = page.get_by_role("dialog")
    step_dialog.locator('input[id$="-name"]').fill(step_name)
    step_dialog.locator('select[id$="-approver-role"]').select_option("admin")
    step_dialog.get_by_role("button", name=texto("approvals.add_step")).click()
    page.get_by_text(step_name, exact=True).first.wait_for(state="visible", timeout=10000)

    page.get_by_role("button", name=texto("approvals.back")).click()
    tarjeta = page.locator('[role="button"]').filter(has_text=workflow_name).first
    tarjeta.wait_for(state="visible", timeout=10000)
    tarjeta.get_by_role("button", name=texto("approvals.workflow_delete_aria").replace("{name}", workflow_name)).click()
    page.get_by_role("dialog").get_by_role("button", name=texto("common.confirm")).click()
    page.wait_for_timeout(1200)
    assert page.locator('[role="button"]').filter(has_text=workflow_name).count() == 0
    vigilante.comprobar()
