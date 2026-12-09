"""E2E: cuadros de mando.

09-12-2026 (PENDIENTE 48): el BI antiguo (`/bi`, con botones «Configurar» y «Tema») se retiró; `/bi` lleva al Panel
ejecutivo (`/executive`, rutasAntiguas.ts) y cada área tiene su cuadro. Se comprueba que todos pintan sin errores de
consola ni respuestas 4xx/5xx; así salió el 500 de las métricas en una instalación nueva (vistas `ana_v_*`).
"""
import pytest

from conftest import BASE_URL, abrir, texto

CUADROS = ["/work-dashboard", "/projects-dashboard", "/support-dashboard", "/finance-dashboard", "/team-dashboard",
           "/executive"]


@pytest.mark.parametrize("ruta", CUADROS)
def test_cuadro_de_mando_carga(page, vigilante, ruta):
    abrir(page, ruta, vigilante)
    assert page.get_by_role("heading", level=1).first.is_visible()
    vigilante.comprobar()


def test_bi_antiguo_lleva_al_panel_ejecutivo(page, vigilante):
    abrir(page, "/bi", vigilante)
    assert page.url.startswith(f"{BASE_URL}/executive")
    assert page.get_by_role("heading", level=1, name=texto("nav.executive")).is_visible()
    vigilante.comprobar()
