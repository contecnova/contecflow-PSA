"""
Fixtures de Playwright E2E para Contecflow PSA.

Uso:
  pip install playwright pytest-playwright
  playwright install chromium
  BASE_URL=http://localhost:8000 ADMIN_PASS=... pytest tests_e2e/ -v

Variables de entorno (todas obligatorias para que los E2E corran):
    BASE_URL       URL del frontend (default: http://localhost:3000)
    ADMIN_USER     Usuario admin (default: admin)
    ADMIN_PASS     Contraseña admin — sin default, se exige por env var
    HEADLESS       Modo headless (default: true)
    E2E_ORG        Empresa que elige el superadmin tras entrar (id o slug; default: la primera
                   activa). 30-11-2026 (docs/seguridad/multitenant.md §7): el superadmin solo ve
                   datos de una empresa elegida, con motivo; sin ella, cada pantalla da 409.
    E2E_MOTIVO     Motivo de esa elección (queda en la auditoría de la empresa)
"""
import os
import pytest
from playwright.sync_api import Page

BASE_URL   = os.getenv("BASE_URL",   "http://localhost:3000")
ADMIN_USER = os.getenv("ADMIN_USER", "admin")
# Sin fallback hardcoded — si no se setea, los tests E2E se skipean.
ADMIN_PASS = os.getenv("ADMIN_PASS") or os.getenv("DEFAULT_USER_PASSWORD")
E2E_ORG    = os.getenv("E2E_ORG") or None
E2E_MOTIVO = os.getenv("E2E_MOTIVO", "Pruebas E2E automáticas")

# Corre en la página ya autenticada (cookies, Origin y CSRF de doble envío como el cliente).
# Devuelve {superadmin: false} si quien entró no es superadmin (403 en /plataforma).
_JS_ELEGIR_EMPRESA = """async ({org, motivo}) => {
  const base = '/api/v1/plataforma/acceso-empresa';
  const csrf = (document.cookie.match(/(?:^|; )csrf_token=([^;]*)/) || [])[1];
  const cab = {'Content-Type': 'application/json', ...(csrf ? {'X-CSRF-Token': decodeURIComponent(csrf)} : {})};
  const estado = await fetch(base, {credentials: 'include'});
  if (estado.status === 403) return {superadmin: false};
  if (!estado.ok) return {error: 'estado ' + estado.status};
  const actual = ((await estado.json()).data || {}).acceso;
  if (actual && (!org || actual.organization_id === org || actual.organization_slug === org)) {
    return {superadmin: true, elegida: actual.organization_id};
  }
  const lista = await fetch(base + '/empresas', {credentials: 'include'});
  if (!lista.ok) return {error: 'empresas ' + lista.status};
  const empresas = (await lista.json()).data || [];
  const elegida = org ? empresas.find(e => e.id === org || e.slug === org) : empresas[0];
  if (!elegida) return {error: 'sin empresa activa que elegir'};
  const r = await fetch(base, {method: 'POST', credentials: 'include', headers: cab,
                               body: JSON.stringify({organization_id: elegida.id, motivo})});
  return r.ok ? {superadmin: true, elegida: elegida.id} : {error: 'elegir ' + r.status};
}"""


def _elegir_empresa_si_superadmin(page: Page) -> None:
    """Si quien entró es superadmin, elige empresa (E2E_ORG o la primera activa) con motivo.

    30-11-2026 (decisión B2, docs/seguridad/multitenant.md §7): sin empresa elegida, las
    rutas de datos responden 409 `empresa_requerida` y la interfaz abre el selector.
    Un administrador de empresa (no superadmin) no hace nada aquí.
    """
    resultado = page.evaluate(_JS_ELEGIR_EMPRESA, {"org": E2E_ORG, "motivo": E2E_MOTIVO})
    if resultado.get("error"):
        pytest.fail(f"E2E: el superadmin no pudo elegir empresa ({resultado['error']})")
    if resultado.get("superadmin"):
        page.reload()
        page.wait_for_load_state("domcontentloaded")


def _try_login(page: Page) -> bool:
    """Best-effort login compatible with localized/variant login UIs."""
    page.goto(f"{BASE_URL}/login")
    page.wait_for_load_state("domcontentloaded")

    user_input = page.locator(
        '#login-user, input[name="username"], input[autocomplete="username"], '
        'input[type="text"], input[type="email"]'
    ).first
    pass_input = page.locator(
        '#login-pass, input[name="password"], input[autocomplete="current-password"], input[type="password"]'
    ).first
    submit_btn = page.locator(
        'button[type="submit"], button:has-text("Iniciar"), button:has-text("Login"), '
        'button:has-text("Entrar"), button:has-text("Sign in")'
    ).first

    if user_input.count() == 0 or pass_input.count() == 0:
        return False

    user_input.fill(ADMIN_USER)
    pass_input.fill(ADMIN_PASS)

    if submit_btn.count() > 0:
        submit_btn.click()
    else:
        pass_input.press("Enter")

    page.wait_for_timeout(900)
    return "/login" not in page.url


@pytest.fixture(scope="session")
def browser_context_args(browser_context_args):
    return {
        **browser_context_args,
        "viewport":    {"width": 1280, "height": 800},
        "locale":      "es-ES",
        "timezone_id": "Europe/Madrid",
    }


@pytest.fixture(scope="session")
def logged_in_context(browser):
    """Contexto de navegador ya autenticado como admin (reusado en toda la sesión)."""
    if not ADMIN_PASS:
        pytest.skip("E2E password not configured — set ADMIN_PASS env var to run E2E suite")
    context = browser.new_context(
        viewport={"width": 1280, "height": 800},
        locale="es-ES",
    )
    page = context.new_page()
    if not _try_login(page):
        context.close()
        # Auditoría 05 (C.3), 23-11-2026: con contraseña configurada, un login roto es un
        # fallo, no un salto silencioso de toda la suite.
        pytest.fail("E2E: el login no funciona (frontend no arrancado o selectores cambiados)")
    _elegir_empresa_si_superadmin(page)
    yield context
    context.close()


@pytest.fixture
def page(logged_in_context):
    """Página fresca autenticada para cada test."""
    page = logged_in_context.new_page()
    yield page
    page.close()


@pytest.fixture
def anon_page(browser):
    """Página sin autenticar para tests de acceso anónimo."""
    context = browser.new_context(viewport={"width": 1280, "height": 800})
    page = context.new_page()
    yield page
    context.close()
