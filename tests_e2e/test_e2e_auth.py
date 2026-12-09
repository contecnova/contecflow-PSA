"""E2E: Autenticación y sesión de usuario."""
from conftest import BASE_URL, ADMIN_USER, ADMIN_PASS, abrir, enviar_login


def test_login_correcto(anon_page):
    """El usuario puede hacer login con credenciales correctas."""
    anon_page.goto(f"{BASE_URL}/login")
    anon_page.fill('#login_username', ADMIN_USER)
    anon_page.fill('#login_password', ADMIN_PASS)
    assert enviar_login(anon_page, anon_page.locator('form button[type="submit"]').first) == 200
    # 09-12-2026 (PENDIENTE 48): `wait_for_url(BASE_URL/**)` ya casaba con /login y comprobaba antes de entrar.
    anon_page.wait_for_url(lambda url: "/login" not in url, timeout=10000)
    assert "/login" not in anon_page.url


def test_login_credenciales_incorrectas(anon_page):
    """Login con contraseña incorrecta muestra error."""
    anon_page.goto(f"{BASE_URL}/login")
    anon_page.fill('#login_username', ADMIN_USER)
    anon_page.fill('#login_password', "password_incorrecta")
    assert enviar_login(anon_page, anon_page.locator('form button[type="submit"]').first) == 401
    # Debe mostrar mensaje de error y quedarse en login
    anon_page.wait_for_timeout(2000)
    assert "/login" in anon_page.url


def test_dashboard_requiere_login(anon_page):
    """Acceder al dashboard sin sesión redirige al login."""
    anon_page.goto(f"{BASE_URL}/work-dashboard")
    anon_page.wait_for_url(lambda url: "/login" in url, timeout=10000)


def test_sidebar_visible_tras_login(page, vigilante):
    """El menú lateral (`aside` con su `nav`) se pinta tras autenticarse."""
    abrir(page, "/work-dashboard", vigilante)
    page.locator("aside nav").first.wait_for(state="visible", timeout=10000)
    assert page.locator("aside nav a[href]").count() > 5
    vigilante.comprobar()


def test_logout(browser):
    """Cerrar sesión (botón de la barra superior) lleva al login y deja de haber sesión.

    09-12-2026 (PENDIENTE 48): en un contexto propio, no en el compartido de la sesión de pruebas (si no,
    los tests siguientes se quedaban sin sesión), y sin el `if visible` que lo convertía en un test vacío."""
    from conftest import _elegir_empresa_si_superadmin, _try_login, idioma_actual, texto
    contexto = browser.new_context(viewport={"width": 1280, "height": 800}, locale="es-ES")
    try:
        pagina = contexto.new_page()
        assert _try_login(pagina)
        _elegir_empresa_si_superadmin(pagina)      # si no, el selector de empresa tapa la barra (superadmin)
        pagina.wait_for_load_state("domcontentloaded")
        pagina.get_by_role("button", name=texto("nav.logout", idioma_actual(pagina))).first.click()
        pagina.wait_for_url(lambda url: "/login" in url, timeout=10000)
        pagina.goto(f"{BASE_URL}/projects")
        pagina.wait_for_url(lambda url: "/login" in url, timeout=10000)
    finally:
        contexto.close()
