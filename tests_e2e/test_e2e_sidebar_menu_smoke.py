"""Smoke E2E: rutas del menú lateral en sesión autenticada.

09-12-2026 (PENDIENTE 48): leía `Layout.jsx` y filtraba por roles en el propio menú; hoy el menú
vive en `menuLateral.tsx` y lo que ve cada persona lo decide la matriz de permisos. Por eso se
recorren los enlaces que el menú PINTA para el usuario de la prueba (lo que de verdad ve), y en
cada uno se vigilan errores de consola, excepciones y respuestas 4xx/5xx (`conftest.Vigilante`).
"""

from __future__ import annotations

from conftest import abrir

_JS_ENLACES_DEL_MENU = """() => {
  const enlaces = document.querySelectorAll('aside a[href^="/"], nav a[href^="/"]');
  return [...new Set([...enlaces].map(a => a.getAttribute('href').split('?')[0]))];
}"""


def _rutas_del_menu(page) -> list[str]:
    """Abre cada categoría del menú y junta los enlaces internos visibles."""
    abrir(page, "/work-dashboard")
    rutas: list[str] = list(page.evaluate(_JS_ENLACES_DEL_MENU))
    pestañas = page.locator("aside [role=tab], aside button[data-grupo], aside button[aria-controls]")
    for i in range(pestañas.count()):
        try:
            pestañas.nth(i).click(timeout=1500)
            page.wait_for_timeout(150)
        except Exception:  # noqa: BLE001 - pestaña no clicable (oculta por la matriz de permisos)
            continue
        for ruta in page.evaluate(_JS_ENLACES_DEL_MENU):
            if ruta not in rutas:
                rutas.append(ruta)
    return [r for r in rutas if r not in ("/", "/login")]


def test_sidebar_admin_routes_smoke(page, vigilante):
    rutas = _rutas_del_menu(page)
    assert len(rutas) >= 10, f"El menú lateral apenas tiene enlaces: {rutas}"
    failures: list[str] = []
    for route in rutas:
        abrir(page, route, vigilante, espera_ms=800)
        title = page.title()
        body = page.locator("body").inner_text()
        has_main = page.locator("main, #main-content").count() > 0
        if "404" in title or not body.strip() or not has_main:
            failures.append(f"{route}: UI inválida (title={title!r}, has_main={has_main})")
    vigilante.comprobar()
    assert not failures, "\n" + "\n".join(failures)
