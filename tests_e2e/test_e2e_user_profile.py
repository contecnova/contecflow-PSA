"""E2E: Panel de perfil de usuario — apariencia, idioma, seguridad.

09-12-2026 (PENDIENTE 48): puesto al día con el panel actual (botón de la barra superior con el nombre
completo, pestañas `[role=tab][data-tab-id=…]`) y con los textos sacados de los diccionarios (`conftest.texto`).
Antes buscaba «aside button» y textos fijos con emojis que ya no existen.
"""
from conftest import abrir, abrir_perfil, cambiar_tema, idioma_actual, texto, IDIOMAS


def test_panel_perfil_abre(page, vigilante):
    abrir(page, "/work-dashboard", vigilante)
    panel = abrir_perfil(page)
    for pestaña in ("profile", "appearance", "language", "security", "notifications"):
        assert panel.locator(f"[role=tab][data-tab-id={pestaña}]").count() == 1
    vigilante.comprobar()


def test_tab_apariencia_muestra_temas(page, vigilante):
    abrir(page, "/work-dashboard", vigilante)
    panel = abrir_perfil(page, "appearance")
    idioma = idioma_actual(page)
    for tema in ("freight", "dark", "light", "high_contrast"):
        assert panel.get_by_role("button", name=texto(f"userprofilepanel.tema_{tema}", idioma)).count() >= 1
    vigilante.comprobar()


def test_cambiar_tema_claro_y_oscuro(page, vigilante):
    """El tema se aplica al momento en `html[data-theme]` (sin guardar: no cambia las preferencias)."""
    abrir(page, "/work-dashboard", vigilante)
    cambiar_tema(page, "light")
    assert page.evaluate("document.documentElement.getAttribute('data-theme')") == "light"
    cambiar_tema(page, "dark")
    assert page.evaluate("document.documentElement.getAttribute('data-theme')") == "dark"
    vigilante.comprobar()


def test_tab_idioma_muestra_opciones(page, vigilante):
    """Los tres idiomas de operador (es, en, zh)."""
    abrir(page, "/work-dashboard", vigilante)
    panel = abrir_perfil(page, "language")
    for nombre in IDIOMAS.values():
        assert panel.get_by_role("button", name=nombre).count() == 1
    vigilante.comprobar()


def test_tab_seguridad_visible(page, vigilante):
    abrir(page, "/work-dashboard", vigilante)
    panel = abrir_perfil(page, "security")
    assert panel.locator("[role=tab][data-tab-id=security][aria-selected=true]").count() == 1
    assert panel.locator("input[type=password]").count() >= 2     # actual + nueva (+ confirmar)
    vigilante.comprobar()
