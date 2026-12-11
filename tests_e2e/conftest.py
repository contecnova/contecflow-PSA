"""
Fixtures de Playwright E2E para Contecflow PSA.

Uso:
  pip install playwright pytest-playwright
  playwright install chromium
  BASE_URL=http://localhost:8000 ADMIN_PASS=... pytest tests_e2e/ -v

Variables de entorno (todas obligatorias para que los E2E corran):
    BASE_URL       URL del frontend (default: http://localhost:3000)
    ADMIN_USER     Usuario admin (default: admin)
    ADMIN_PASS     Contraseña admin (si falta, SUPERADMIN_PASSWORD; `admin` es el superadmin)
    HEADLESS       Modo headless (default: true)
    E2E_ORG        Empresa que elige el superadmin tras entrar (id o slug; default: la primera
                   activa). 30-11-2026 (docs/seguridad/multitenant.md §7): el superadmin solo ve
                   datos de una empresa elegida, con motivo; sin ella, cada pantalla da 409.
    E2E_MOTIVO     Motivo de esa elección (queda en la auditoría de la empresa)
"""
import functools
import json
import os
import subprocess
import time
from pathlib import Path
import pytest
from playwright.sync_api import Page

BASE_URL   = os.getenv("BASE_URL",   "http://localhost:3000")
ADMIN_USER = os.getenv("ADMIN_USER", "admin")
# Sin fallback hardcoded — si no se setea, los tests E2E se skipean.
# 09-12-2026 (PENDIENTE 48): `admin` es el superadmin y entra con SUPERADMIN_PASSWORD, no con la contraseña demo.
ADMIN_PASS = os.getenv("ADMIN_PASS") or os.getenv("SUPERADMIN_PASSWORD")
E2E_ORG    = os.getenv("E2E_ORG") or None
E2E_MOTIVO = os.getenv("E2E_MOTIVO", "Pruebas E2E automáticas")
# 09-12-2026 (PENDIENTE 48): tras recorrer las ~120 pantallas en el mismo contexto, la navegación siguiente se quedaba
# a veces sin respuesta 30 s (`GET` del documento y su `fetch` en el service worker `sw.js` pendientes). Se reproduce 3 de 3 con «all_pages + approvals». Las pruebas van sin service worker (lo habitual en
# E2E: el SW sirve de caché y oculta respuestas al vigilante); E2E_SERVICE_WORKERS=allow lo vuelve a activar para
# reproducirlo. Causa y arreglo: PENDIENTE 55 [A5] (docs/auditoria/55_SERVICE_WORKER.md): `/chat` registraba otro SW con
# el mismo ámbito (la petición sí llegaba a nginx). test_e2e_service_worker.py lo prueba con el SW activo.
SERVICE_WORKERS = "allow" if os.getenv("E2E_SERVICE_WORKERS", "").lower() == "allow" else "block"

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


# Espera máxima ante el límite de intentos de login (429): la ventana del limitador es de un minuto.
_ESPERA_MAXIMA_429_S = 65


def enviar_login(page: Page, boton=None, campo=None) -> int:
    """Envía el formulario de login y devuelve el estado de `POST /auth/login`.

    09-12-2026 (PENDIENTE 48): la API limita los intentos de login por origen (429 con `Retry-After`). Repetir la suite
    o un fichero seguido lo alcanza y antes salía como «el login no funciona». Ahora se respeta `Retry-After` (hasta
    `_ESPERA_MAXIMA_429_S`) y se reintenta una vez."""
    for intento in range(2):
        with page.expect_response(lambda r: "/auth/login" in r.url and r.request.method == "POST",
                                  timeout=20000) as respuesta:
            (boton.click() if boton is not None else campo.press("Enter"))
        estado = respuesta.value.status
        if estado != 429 or intento:
            return estado
        espera = min(int(respuesta.value.headers.get("retry-after") or 60), _ESPERA_MAXIMA_429_S)
        page.wait_for_timeout(espera * 1000)
    return estado


def _try_login(page: Page) -> bool:
    """Best-effort login compatible with localized/variant login UIs."""
    page.goto(f"{BASE_URL}/login")
    page.wait_for_load_state("domcontentloaded")

    user_input = page.locator(
        # 09-12-2026 (PENDIENTE 48): ids actuales del login. Nada de `input[type="text"]`: el primero del
        # formulario es el campo trampa anti-bots (oculto) y rellenarlo hace que el servidor rechace la entrada.
        '#login_username, input[autocomplete="username"]'
    ).first
    pass_input = page.locator(
        '#login_password, input[autocomplete="current-password"]'
    ).first
    submit_btn = page.locator(
        'button[type="submit"], button:has-text("Iniciar"), button:has-text("Login"), '
        'button:has-text("Entrar"), button:has-text("Sign in")'
    ).first

    try:
        # La pantalla la pinta React después de `domcontentloaded`: `count()` no espera y daba 0.
        user_input.wait_for(state="visible", timeout=15000)
    except Exception:  # noqa: BLE001 - sin formulario de login: lo informa quien llama
        return False
    if pass_input.count() == 0:
        return False

    user_input.fill(ADMIN_USER)
    pass_input.fill(ADMIN_PASS)
    enviar_login(page, submit_btn if submit_btn.count() > 0 else None, pass_input)

    try:
        page.wait_for_url(lambda url: "/login" not in url, timeout=10000)
    except Exception:  # noqa: BLE001 - se informa abajo: sigue en /login
        pass
    return "/login" not in page.url


@pytest.fixture(scope="session")
def browser_type_launch_args(browser_type_launch_args):
    """`E2E_CHROMIUM`: ejecutable de Chromium si el de Playwright no está (antes solo en el test de SSO, que abría
    su propio Playwright y chocaba con el de la sesión al ir en la tanda completa; 11-12-2026, PENDIENTE 62)."""
    ruta = os.getenv("E2E_CHROMIUM")
    return {**browser_type_launch_args, "executable_path": ruta} if ruta else browser_type_launch_args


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
        service_workers=SERVICE_WORKERS,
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
    context = browser.new_context(viewport={"width": 1280, "height": 800}, service_workers=SERVICE_WORKERS)
    page = context.new_page()
    yield page
    context.close()


# ── Vigilante del navegador (09-12-2026, PENDIENTE 48) ───────────────────────
# Recoge, en cada pantalla recorrida, los errores de consola, las excepciones de la página y las
# respuestas 4xx/5xx de la propia aplicación (mismo origen que BASE_URL). Las extensiones del
# navegador no cuentan (chrome-extension://). Ruido conocido y sin efecto: favicon y el aviso
# «ResizeObserver loop» de Chromium.
_RUIDO_DE_CONSOLA = ("favicon", "resizeobserver loop", "chrome-extension://")
# «Failed to load resource» repite en consola una respuesta que ya se anota con su URL abajo.
_ECO_DE_RESPUESTA = "failed to load resource: the server responded with a status of"


class Vigilante:
    """Engancha una página y acumula problemas por pantalla (`pantalla(ruta)` cambia la etiqueta)."""

    def __init__(self, page: Page):
        self.page = page
        self.ruta = "(inicio)"
        self.problemas: list[str] = []
        self.pendientes: dict = {}
        page.on("console", self._consola)
        page.on("pageerror", self._excepcion)
        page.on("response", self._respuesta)
        # En todo el contexto (otras pestañas abiertas y service workers comparten el límite de conexiones por host).
        contexto = page.context
        contexto.on("request", lambda r: self.pendientes.__setitem__(id(r), (time.time(), r.method, r.url, r.resource_type)))
        contexto.on("requestfinished", lambda r: self.pendientes.pop(id(r), None))
        contexto.on("requestfailed", lambda r: self.pendientes.pop(id(r), None))

    def colgadas(self) -> list[str]:
        """Peticiones sin terminar (para explicar una navegación que no acaba)."""
        ahora = time.time()
        return [f"{ahora - t:.0f}s {m} {u[len(BASE_URL):][:150]} ({tipo})" for t, m, u, tipo in self.pendientes.values()]

    def pantalla(self, ruta: str) -> None:
        self.ruta = ruta

    def _consola(self, msg) -> None:
        if msg.type != "error":
            return
        texto = (msg.text or "").strip()
        bajo = texto.lower()
        if any(r in bajo for r in _RUIDO_DE_CONSOLA) or _ECO_DE_RESPUESTA in bajo:
            return
        self.problemas.append(f"{self.ruta}: consola -> {texto[:300]}")

    def _excepcion(self, exc) -> None:
        self.problemas.append(f"{self.ruta}: excepción -> {str(exc)[:300]}")

    def _respuesta(self, res) -> None:
        url = res.url or ""
        if res.status >= 400 and url.startswith(BASE_URL):
            self.problemas.append(f"{self.ruta}: {res.status} {res.request.method} {url[len(BASE_URL):][:200]}")

    def comprobar(self) -> None:
        assert not self.problemas, "Problemas en el navegador:\n" + "\n".join(self.problemas)


@pytest.fixture
def vigilante(page):
    """Vigilante enganchado a la página autenticada del test (ver `Vigilante`)."""
    return Vigilante(page)


def abrir(page: Page, ruta: str, vigilante: "Vigilante | None" = None, espera_ms: int = 1200) -> None:
    """Navega a `ruta`, espera a que la pantalla pinte y la etiqueta en el vigilante."""
    if vigilante is not None:
        vigilante.pantalla(ruta)
    try:
        page.goto(f"{BASE_URL}{ruta}")
    except Exception as exc:  # noqa: BLE001 - se re-lanza con lo que seguía pendiente
        detalle = vigilante.colgadas() if vigilante is not None else []
        raise AssertionError(f"{ruta}: la navegación no terminó ({exc.__class__.__name__}); pendientes: {detalle}") from exc
    page.wait_for_load_state("domcontentloaded")
    try:
        page.wait_for_load_state("networkidle", timeout=8000)
    except Exception:  # noqa: BLE001 - pantallas con sondeo continuo no llegan a «networkidle»
        pass
    page.wait_for_timeout(espera_ms)


# La API con la sesión del navegador (09-12-2026, PENDIENTE 48): desde el 2026-11 el login ya no devuelve
# `access_token` (sesión en cookies httpOnly + CSRF de doble envío); los tests que preparaban datos con
# `Authorization: Bearer` daban 401. Se llama desde la propia página, como hace el cliente.
_JS_API = """async ({metodo, ruta, cuerpo}) => {
  const csrf = (document.cookie.match(/(?:^|; )csrf_token=([^;]*)/) || [])[1];
  const cab = {'Content-Type': 'application/json', ...(csrf ? {'X-CSRF-Token': decodeURIComponent(csrf)} : {})};
  const r = await fetch('/api/v1' + ruta, {method: metodo, credentials: 'include', headers: cab,
                                          body: cuerpo === null ? undefined : JSON.stringify(cuerpo)});
  let datos = null;
  try { datos = await r.json(); } catch (e) { datos = null; }
  return {status: r.status, datos};
}"""


def api(page: Page, metodo: str, ruta: str, cuerpo=None) -> dict:
    """`{status, datos}` de una llamada a `/api/v1<ruta>` con la sesión de `page` (debe estar en BASE_URL)."""
    return page.evaluate(_JS_API, {"metodo": metodo, "ruta": ruta, "cuerpo": cuerpo})


# Textos de la interfaz desde los diccionarios del frontend (09-12-2026, PENDIENTE 48): los tests de los módulos
# nuevos comprueban títulos en es/en/zh sin copiar los textos al test (nada fijo: si cambia la traducción, cambia
# aquí solo). Se leen una vez con Node (el mismo que construye el frontend).
_DICCIONARIOS = Path(__file__).resolve().parents[1] / "frontend" / "src" / "i18n" / "langs"
_JS_VOLCAR = """const salida = {};
for (const l of ['es', 'en', 'zh']) salida[l] = (await import(new URL(l + '.mjs', process.argv[1] + '/'))).default;
process.stdout.write(JSON.stringify(salida));"""


@functools.lru_cache(maxsize=1)
def _diccionarios() -> dict:
    # 10-12-2026: URL `file:///` (en Windows `import()` no acepta `C:\\...`) y UTF-8 (hay chino; no cp1252).
    r = subprocess.run(["node", "--input-type=module", "-e", _JS_VOLCAR, _DICCIONARIOS.resolve().as_uri()],
                       capture_output=True, text=True, encoding="utf-8", timeout=120, check=True)
    return json.loads(r.stdout)


def texto(clave: str, idioma: str = "es") -> str:
    """Texto de `clave` («modulo.clave») en `idioma`, tal como lo pinta la interfaz."""
    valor = _diccionarios()[idioma]
    for parte in clave.split("."):
        valor = valor[parte]
    assert isinstance(valor, str), f"{clave} no es un texto en {idioma}"
    return valor


# ── Perfil: idioma y tema (09-12-2026, PENDIENTE 48) ─────────────────────────
# El panel se abre con el botón de la barra superior cuyo `title` es el nombre completo de quien entró
# (Layout.tsx); dentro, pestañas `[role=tab][data-tab-id=profile|appearance|language|security|notifications]`.
IDIOMAS = {"es": "Español", "en": "English", "zh": "中文"}   # frontend/src/i18n/appTranslations.mjs


def abrir_perfil(page: Page, pestaña: str | None = None):
    """Abre el panel de perfil (y la pestaña pedida). Devuelve el panel (`role=dialog`)."""
    yo = api(page, "GET", "/auth/me")["datos"] or {}
    nombre = (yo.get("data") or yo).get("full_name")
    assert nombre, f"/auth/me sin nombre: {yo}"
    page.locator(f'button[title="{nombre}"]').first.click()
    panel = page.locator('[role=dialog]').filter(has=page.locator('[role=tab][data-tab-id=language]')).first
    panel.wait_for(state="visible", timeout=10000)
    if pestaña:
        panel.locator(f'[role=tab][data-tab-id={pestaña}]').click()
    return panel


def idioma_actual(page: Page) -> str:
    return page.evaluate("document.documentElement.lang") or "es"


def cambiar_idioma(page: Page, idioma: str) -> None:
    """Cambia el idioma desde el panel de perfil (lo guarda en el servidor, como el usuario)."""
    actual = idioma_actual(page)
    if actual == idioma:
        return
    panel = abrir_perfil(page, "language")
    panel.get_by_role("button", name=IDIOMAS[idioma]).click()
    # Se guarda en el servidor (`PATCH /users/me/preferences`); navegar antes de que responda lo perdía.
    with page.expect_response(lambda r: "/users/me/preferences" in r.url and r.request.method == "PATCH"):
        panel.get_by_role("button", name=texto("userprofilepanel.guardar_idioma", actual)).click()
    page.wait_for_function("l => document.documentElement.lang === l", arg=idioma, timeout=10000)
    page.keyboard.press("Escape")


def cambiar_tema(page: Page, tema: str, guardar: bool = False) -> None:
    """Elige el tema `tema` (id: light, dark, freight…) en Apariencia; se aplica al momento en `html[data-theme]`."""
    panel = abrir_perfil(page, "appearance")
    panel.get_by_role("button", name=texto(f"userprofilepanel.tema_{tema}", idioma_actual(page))).first.click()
    page.wait_for_function("t => document.documentElement.getAttribute('data-theme') === t", arg=tema, timeout=5000)
    if guardar:
        with page.expect_response(lambda r: "/users/me/preferences" in r.url and r.request.method == "PATCH"):
            panel.get_by_role("button", name=texto("userprofilepanel.guardar_apariencia", idioma_actual(page))).click()
    page.keyboard.press("Escape")


_PORTAL = _DICCIONARIOS.parent / "portal"


@functools.lru_cache(maxsize=8)
def _diccionario_portal(idioma: str) -> dict:
    js = "const m = await import(process.argv[1]); process.stdout.write(JSON.stringify(m.default));"
    r = subprocess.run(["node", "--no-warnings", "--input-type=module", "-e", js,
                        (_PORTAL / f"{idioma}.ts").resolve().as_uri()],
                       capture_output=True, text=True, encoding="utf-8", timeout=120, check=True)
    return json.loads(r.stdout)


def texto_portal(clave: str, idioma: str = "es") -> str:
    """Texto del portal de clientes (frontend/src/i18n/portal/<idioma>.ts; claves planas, 8 idiomas)."""
    return _diccionario_portal(idioma)[clave]
