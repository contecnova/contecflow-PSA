"""Flujo: presupuesto nuevo → cambia una partida → la lista, guardada en caché, enseña el importe nuevo en el acto; y los
perfiles de habilidades llegan en una sola petición (PENDIENTE 86)."""
import re
import uuid

import pytest
from playwright.sync_api import expect

from conftest import URL, datos

API = "/api/v1/budgets"


@pytest.mark.uat("UAT-CLI-106", "UAT-TRV-076")
def test_la_lista_de_presupuestos_ensena_el_cambio_en_el_acto(como, api):
    pm, nombre = api("pm"), f"Al día {uuid.uuid4().hex[:6]}"
    proyecto = pm.get("/api/v1/projects", params={"page_size": 1}).json()["items"][0]
    b = datos(pm.post(API, data={"name": nombre, "ambito": "proyecto", "project_id": proyecto["id"], "currency": "EUR",
                                 "periodo_desde": "2026-01-15", "periodo_hasta": "2026-12-31"}))
    ficha = datos(pm.post(f"{API}/{b['id']}/lines", data={"tipo": "personal", "descripcion": "Equipo", "importe": 4321}))

    page = como("pm")
    page.goto(f"{URL}/budgets")
    fila = page.locator(".bud-fila-btn", has_text=nombre)
    expect(fila).to_contain_text(re.compile(r"4\.?321"))
    expect(fila).to_have_count(1)

    r = pm.patch(f"{API}/{b['id']}/lines/{ficha['lineas'][0]['id']}", data={"importe": 8765})
    assert r.ok, r.text()
    page.reload()
    expect(page.locator(".bud-fila-btn", has_text=nombre)).to_contain_text(re.compile(r"8\.?765"))


@pytest.mark.uat("UAT-TRV-076")
def test_las_habilidades_de_todos_llegan_en_una_peticion(como):
    page, pedidas = como("pm"), []      # a quien no gestiona competencias se le abre en los perfiles
    page.on("request", lambda r: pedidas.append(r.url) if "/api/v1/skills/users" in r.url else None)
    page.goto(f"{URL}/skills")
    expect(page.locator(".skl-preview__pill").first).to_be_visible()
    page.wait_for_load_state("networkidle")
    assert [u.split("/api/v1")[1] for u in pedidas] == ["/skills/users"]
