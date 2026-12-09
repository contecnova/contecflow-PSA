"""E2E: Gestión de proyectos — lista, alta y búsqueda en el navegador.

09-12-2026 (PENDIENTE 48): puesto al día con el formulario actual (nombre y tipo obligatorios, cliente con su
selector) y con los textos de los diccionarios; antes buscaba `input[name=name]` y aserciones siempre verdaderas
(`count() >= 0`). El proyecto creado se borra al acabar.
"""
from uuid import uuid4

from conftest import abrir, api, texto


def test_navegar_a_proyectos(page, vigilante):
    abrir(page, "/projects", vigilante)
    assert page.get_by_role("heading", level=1).first.is_visible()
    assert page.get_by_role("button", name=texto("projects.nuevo_proyecto")).first.is_visible()
    vigilante.comprobar()


def test_crear_proyecto_flujo_completo(page, vigilante):
    nombre = f"Proyecto E2E {uuid4().hex[:8]}"
    abrir(page, "/projects", vigilante)
    page.get_by_role("button", name=texto("projects.nuevo_proyecto")).first.click()
    dialogo = page.get_by_role("dialog")
    dialogo.locator('input[id$="-nombre"]').fill(nombre)
    tipo = dialogo.get_by_label(texto("proyectos_ui.tipo_req"))
    tipo.select_option(index=1)
    cliente = dialogo.get_by_label(texto("proyectos_ui.cliente"))
    if cliente.evaluate("e => e.tagName") == "SELECT":
        cliente.select_option(index=1)
    with page.expect_response(lambda r: r.url.rstrip("/").endswith("/api/v1/projects") and r.request.method == "POST") as alta:
        dialogo.get_by_role("button", name=texto("projects.btn_create")).click()
    assert alta.value.status in (200, 201), alta.value.text()
    creado = alta.value.json()
    creado = creado.get("data", creado)
    page.get_by_text(nombre).first.wait_for(state="visible", timeout=10000)
    vigilante.comprobar()
    assert api(page, "DELETE", f"/projects/{creado['id']}")["status"] in (200, 204)


def test_lista_proyectos_muestra_datos(page, vigilante):
    """La demo trae proyectos: la lista pinta al menos uno de los que devuelve la API."""
    abrir(page, "/projects", vigilante)
    datos = api(page, "GET", "/projects?page=1&page_size=5")["datos"]
    lista = datos.get("data", datos)
    lista = lista.get("items", lista) if isinstance(lista, dict) else lista
    assert lista, datos
    page.get_by_text(lista[0]["name"]).first.wait_for(state="visible", timeout=10000)
    vigilante.comprobar()
