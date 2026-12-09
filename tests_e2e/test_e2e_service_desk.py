"""E2E: Service Desk — bandeja y alta de ticket.

09-12-2026 (PENDIENTE 48): el alta se saltaba sola («creación no verificable visualmente») y el filtro pasaba siempre
(`or True`). Ahora el alta rellena el formulario actual (`CreateTicketModal`: título y descripción obligatorios), espera
la respuesta del servidor y busca el ticket en la bandeja; textos desde los diccionarios.
"""
from uuid import uuid4

from conftest import abrir, texto


def test_service_desk_carga(page, vigilante):
    abrir(page, "/service-desk", vigilante)
    assert page.get_by_role("button", name=texto("service_desk.new_ticket")).first.is_visible()
    vigilante.comprobar()


def test_crear_ticket_flujo(page, vigilante):
    titulo = f"Ticket E2E {uuid4().hex[:8]}"
    abrir(page, "/service-desk", vigilante)
    page.get_by_role("button", name=texto("service_desk.new_ticket")).first.click()
    dialogo = page.get_by_role("dialog")
    dialogo.locator('input[id$="-title"]').fill(titulo)
    dialogo.locator('textarea[id$="-description"]').fill("Ticket creado por la prueba de extremo a extremo.")
    with page.expect_response(lambda r: "/sd/tickets" in r.url and r.request.method == "POST", timeout=20000) as alta:
        dialogo.get_by_role("button", name=texto("service_desk.ticket_create_btn")).click()
    assert alta.value.status in (200, 201), alta.value.text()
    abrir(page, "/service-desk", vigilante)
    page.locator("[role=tab][data-tab-id=all]").click()        # «Mi cola» es lo asignado a mí; está en «Todos»
    page.get_by_text(titulo).first.wait_for(state="visible", timeout=15000)
    vigilante.comprobar()
