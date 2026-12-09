"""Smoke E2E de informes: las plantillas del catálogo se abren y se ejecutan sin errores.

09-12-2026 (PENDIENTE 48): puesto al día con la pantalla actual (pestañas `[role=tab][data-tab-id]`; la de
plantillas es `presets`) y con el vigilante común (consola, excepciones y respuestas 4xx/5xx). Antes buscaba el
botón «⚡ Plantillas», que ya no existe, y daba por buenas las respuestas de error («failed to load resource»).
"""
from __future__ import annotations

from conftest import abrir, texto

_TARJETAS = "button[data-plantilla]"   # ReportsPage.tsx: tarjetas del catálogo de plantillas


def test_dashboard_and_reporting_smoke(page, vigilante):
    abrir(page, "/tasks", vigilante)
    assert page.get_by_role("heading", level=1).first.is_visible()

    abrir(page, "/reports", vigilante)
    page.locator("[role=tab][data-tab-id=presets]").click()
    page.locator(_TARJETAS).first.wait_for(state="visible", timeout=10000)
    total = page.locator(_TARJETAS).count()
    assert total > 0, "catálogo de plantillas vacío"
    no_disponibles = []
    for i in range(min(8, total)):
        page.locator("[role=tab][data-tab-id=presets]").click()
        tarjeta = page.locator(_TARJETAS).nth(i)
        etiqueta = tarjeta.inner_text().strip().splitlines()[0]
        vigilante.pantalla(f"/reports · plantilla «{etiqueta}»")
        tarjeta.click()
        page.wait_for_timeout(1400)
        if page.get_by_text(texto("reports.plantilla_no_disponible")).count():
            no_disponibles.append(etiqueta)
    vigilante.comprobar()
    assert not no_disponibles, f"plantillas no disponibles: {no_disponibles}"
