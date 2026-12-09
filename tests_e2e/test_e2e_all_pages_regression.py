"""Regresión E2E amplia de páginas autenticadas.

Recorre todas las rutas estáticas declaradas en `frontend/src/App.tsx` (sin parámetros) y, en
cada una, comprueba que pinta el contenedor principal y que el navegador no registra errores de
consola, excepciones ni respuestas 4xx/5xx de la propia aplicación (`conftest.Vigilante`).

09-12-2026 (PENDIENTE 48): leía `App.jsx`, que ya no existe (el frontend es TypeScript): el test
no recorría nada. Ahora lee `App.tsx` y vigila también las 4xx.
"""

from __future__ import annotations

import re
from pathlib import Path

from conftest import abrir

_APP_FILE = Path(__file__).resolve().parents[1] / "frontend" / "src" / "App.tsx"
_ROUTE_RE = re.compile(r'<Route\s+path="(?P<path>/[^"]*)"')

# Sin sesión de operador o que redirigen: las cubren test_e2e_auth y test_e2e_public_protected_regression.
_SKIP_ROUTES = {"/login", "/reset-password", "/portal", "/portal/reset-password", "/403", "/", "/approvals/decide"}


def _all_static_routes() -> list[str]:
    content = _APP_FILE.read_text(encoding="utf-8")
    routes: list[str] = []
    for m in _ROUTE_RE.finditer(content):
        path = m.group("path")
        if path in _SKIP_ROUTES or ":" in path or path in routes:
            continue
        routes.append(path)
    return routes


def test_hay_rutas_que_recorrer():
    """Si el patrón deja de casar con App.tsx, el recorrido quedaría vacío sin avisar."""
    assert len(_all_static_routes()) > 50


def test_all_static_pages_regression(page, vigilante):
    failures: list[str] = []
    for route in _all_static_routes():
        abrir(page, route, vigilante, espera_ms=800)
        body_text = page.locator("body").inner_text().strip()
        has_main = page.locator("main, #main-content").count() > 0
        if not body_text or not has_main:
            failures.append(f"{route}: vista vacía o sin contenedor principal")
    vigilante.comprobar()
    assert not failures, "\n" + "\n".join(failures)
