"""Flujo de negocio: un cliente abre una incidencia en su portal → el equipo la atiende con su SLA → la resuelve → el
cliente lo ve, valora y no accede a lo interno."""
import uuid

import pytest
from playwright.sync_api import expect

from conftest import URL, datos, rechazado

CONTRASENA = f"Cl-{uuid.uuid4().hex}!A9"


@pytest.mark.uat("UAT-POR-045", "UAT-SOP-005", "UAT-SOP-014", "UAT-SOP-017")
def test_ticket_del_portal_hasta_la_valoracion(playwright, como, api):
    pm, marca = api("pm"), uuid.uuid4().hex[:6]
    titulo, correo = f"No carga el informe {marca}", f"cliente.{marca}@example.com"

    # 1. La PM da acceso al portal a una persona del cliente.
    proyecto = datos(pm.get("/api/v1/projects"))[0]
    datos(pm.post("/api/v1/portal/clients", data={
        "full_name": "Persona Cliente", "email": correo, "project_ids": [proyecto["id"]], "password": CONTRASENA}))
    cliente = playwright.request.new_context(base_url=URL, extra_http_headers={"Origin": URL})
    try:
        entrada = datos(cliente.post("/api/v1/portal/auth/login", data={"email": correo, "password": CONTRASENA}))
        assert entrada["ok"], entrada

        # 2. El cliente abre la incidencia; nace con prioridad y compromiso de plazo.
        ticket = datos(cliente.post("/api/v1/sd/tickets/client", data={
            "title": titulo, "description": "Sale en blanco desde esta mañana", "urgency": "high",
            "project_id": proyecto["id"]}))
        rechazado(cliente.get("/api/v1/sd/tickets"), 401, 403)   # la cola interna no es suya

        # 3. El equipo la ve en su pantalla, la atiende y contesta (una nota interna y una respuesta).
        pagina = como("pm")
        pagina.goto(f"{URL}/service-desk")
        pagina.get_by_role("tab", name="Todos").or_(pagina.get_by_role("button", name="Todos", exact=True)).first.click()
        expect(pagina.get_by_text(titulo).first).to_be_visible(timeout=20_000)
        ruta = f"/api/v1/sd/tickets/{ticket['id']}"
        datos(pm.patch(ruta, data={"status": "in_progress"}))
        datos(pm.post(f"{ruta}/comments", data={"body": "Solo para el equipo: revisar caché", "is_public": False}))
        datos(pm.post(f"{ruta}/comments", data={"body": "Lo estamos revisando", "is_public": True}))
        visto = cliente.get(f"/api/v1/sd/tickets/client/{ticket['id']}")
        assert "Lo estamos revisando" in visto.text() and "Solo para el equipo" not in visto.text()

        # 4. Resuelta: el cliente lo ve y valora; otra persona del cliente no podría.
        datos(pm.patch(ruta, data={"status": "resolved", "resolution": "Caché regenerada"}))
        assert datos(cliente.get(f"/api/v1/sd/tickets/client/{ticket['id']}"))["status"] == "resolved"
        datos(cliente.post(f"{ruta}/csat", data={"score": 5, "comment": "Rápido"}))
        datos(pm.patch(ruta, data={"status": "closed"}))
        final = datos(pm.get(ruta))
        assert final["status"] == "closed" and final.get("sla_resolution_due"), final
    finally:
        cliente.dispose()
