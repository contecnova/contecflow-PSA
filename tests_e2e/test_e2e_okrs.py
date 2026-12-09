"""E2E: OKR — pantalla y alta de objetivo.

09-12-2026 (PENDIENTE 48): con el vigilante común y textos de los diccionarios; el alta ya no se salta si no ve el
botón (eso escondía fallos) y el «filtro por periodo» (que era `assert True`) sale: no comprobaba nada.
"""
from uuid import uuid4

from conftest import abrir, texto


def test_okrs_carga(page, vigilante):
    abrir(page, "/okrs", vigilante)
    assert page.get_by_role("heading", level=1).first.is_visible()
    vigilante.comprobar()


def test_crear_objetivo_desde_ui(page, vigilante):
    titulo = f"OKR E2E {uuid4().hex[:8]}"
    abrir(page, "/okrs", vigilante)
    page.get_by_role("button", name=texto("okrs.new_objective")).first.click()
    dialogo = page.get_by_role("dialog")
    dialogo.get_by_label(texto("okrs.titulo")).fill(titulo)
    with page.expect_response(lambda r: "/okrs" in r.url and r.request.method == "POST", timeout=20000) as alta:
        dialogo.get_by_role("button", name=texto("pagina_okr.crear_objetivo")).click()
    assert alta.value.status in (200, 201), alta.value.text()
    page.get_by_text(titulo).first.wait_for(state="visible", timeout=10000)
    vigilante.comprobar()
