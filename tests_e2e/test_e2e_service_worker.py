"""Service worker ACTIVO (PENDIENTE 55 [A5], docs/auditoria/55_SERVICE_WORKER.md).

El resto de la suite va sin service worker (`conftest.SERVICE_WORKERS`, para que el SW no oculte respuestas al
vigilante). Esta prueba abre su propio contexto con `service_workers="allow"` y repite el escenario que se colgaba
(PENDIENTE 48): pestaña del login abierta, otra que recorre todas las pantallas (entre ellas `/chat`) y, cerrada esa,
una tercera que navega. Antes la navegación de la tercera se quedaba 30 s sin respuesta: `/chat` registraba
`/collab-sw.js` con el mismo ámbito `/` que `/sw.js`, el registro cambiaba de script y la navegación esperaba a que
se activara la versión nueva. Comprueba que el registro sigue siendo `/sw.js`, que controla las pestañas y que
ninguna navegación supera el tope.
"""

from __future__ import annotations

import os
import time

import pytest

from conftest import ADMIN_PASS, BASE_URL, _elegir_empresa_si_superadmin, _try_login
from test_e2e_all_pages_regression import _all_static_routes

# Tope por navegación (s); la de la pestaña nueva tardaba 30 s (el `timeout` de Playwright) con el fallo.
LIMITE_S = float(os.getenv("E2E_SW_LIMITE_S", "15"))

# Scripts del registro '/' (activo, en espera e instalándose): con el fallo aparecía `/collab-sw.js`.
_JS_SCRIPTS_DEL_REGISTRO = """async () => {
  const reg = await navigator.serviceWorker.getRegistration('/');
  if (!reg) return [];
  return [...new Set([reg.active, reg.waiting, reg.installing].filter(Boolean).map(w => new URL(w.scriptURL).pathname))];
}"""
# Lo que esperaba `navigator.serviceWorker.ready`, pero sin colgarse: el registro '/' tiene un SW activo.
_JS_SW_ACTIVO = "async () => { const r = await navigator.serviceWorker.getRegistration('/'); return !!(r && r.active) }"
_JS_CONTROLADOR = "navigator.serviceWorker.controller ? new URL(navigator.serviceWorker.controller.scriptURL).pathname : null"


def _ir(page, ruta: str) -> float:
    t0 = time.monotonic()
    page.goto(f"{BASE_URL}{ruta}", timeout=LIMITE_S * 1000 * 2)
    page.wait_for_load_state("domcontentloaded")
    return time.monotonic() - t0


def test_service_worker_activo_no_cuelga_navegaciones(browser):
    if not ADMIN_PASS:
        pytest.skip("E2E password not configured — set ADMIN_PASS env var to run E2E suite")
    contexto = browser.new_context(viewport={"width": 1280, "height": 800}, locale="es-ES", service_workers="allow")
    try:
        login = contexto.new_page()
        assert _try_login(login), "E2E: el login no funciona"
        _elegir_empresa_si_superadmin(login)
        # Con tope: `main.tsx` solo registra el SW en una compilación de producción (`import.meta.env.PROD`); contra
        # Vite en modo dev (`./setup.sh dev`) `serviceWorker.ready` no se resuelve nunca y la prueba se colgaba sin
        # límite (11-12-2026, PENDIENTE 62). Se pasa contra la web construida (`./setup.sh demo`).
        fin = time.monotonic() + LIMITE_S * 2
        while not login.evaluate(_JS_SW_ACTIVO):
            if time.monotonic() > fin:
                pytest.fail(f"Sin service worker activo en {LIMITE_S * 2:.0f} s: la web no es una compilación de "
                            "producción (Vite en modo dev no lo registra); pásala contra `./setup.sh demo`")
            login.wait_for_timeout(500)

        lentas: list[str] = []
        recorrido = contexto.new_page()
        rutas = _all_static_routes()
        assert "/chat" in rutas, "el recorrido debe pasar por /chat (registraba otro service worker)"
        for ruta in rutas:
            dt = _ir(recorrido, ruta)
            recorrido.wait_for_timeout(300)
            if dt > LIMITE_S:
                lentas.append(f"{ruta}: {dt:.1f}s")
            if ruta == "/chat":
                # El registro del aviso push va en un efecto al montar el chat: se le da tiempo a hacerlo.
                try:
                    recorrido.wait_for_load_state("networkidle", timeout=8000)
                except Exception:  # noqa: BLE001 - el chat sondea y puede no llegar a «networkidle»
                    pass
                recorrido.wait_for_timeout(2000)
                assert recorrido.evaluate(_JS_SCRIPTS_DEL_REGISTRO) == ["/sw.js"], "/chat cambió el script del registro '/'"
        assert recorrido.evaluate(_JS_CONTROLADOR) == "/sw.js", "la pestaña no la controla /sw.js"
        assert recorrido.evaluate(_JS_SCRIPTS_DEL_REGISTRO) == ["/sw.js"], "el registro '/' cambió de script"
        recorrido.close()

        nueva = contexto.new_page()
        for ruta in ("/approvals", "/dashboard", "/approvals"):
            dt = _ir(nueva, ruta)
            if dt > LIMITE_S:
                lentas.append(f"pestaña nueva {ruta}: {dt:.1f}s")
        assert nueva.evaluate(_JS_CONTROLADOR) == "/sw.js"
        assert not lentas, f"navegaciones por encima de {LIMITE_S} s con el service worker activo: {lentas}"
    finally:
        contexto.close()
