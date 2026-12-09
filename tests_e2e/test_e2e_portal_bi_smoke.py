"""Smoke E2E: portal multi-proyecto + BI click-to-filter."""
import uuid

import pytest

from conftest import BASE_URL, ADMIN_PASS, E2E_ORG, E2E_MOTIVO, _elegir_empresa_si_superadmin


PROJECT_PAYLOAD_BASE = {
    "name": "Proyecto Smoke",
    "code": "SMK",
    "description": "Proyecto de smoke e2e",
    "status": "planning",
    "billing_type": "time_material",
    "is_billable": True,
}


def _create_project(api, token: str, suffix: str) -> str:
    payload = {
        **PROJECT_PAYLOAD_BASE,
        "name": f"Proyecto Smoke {suffix}",
        "code": f"SMK-{suffix}"[:20],
    }
    res = api.post(
        f"{BASE_URL}/api/v1/projects",
        data=payload,
        headers={"Authorization": f"Bearer {token}"},
    )
    assert res.ok, res.text()
    data = res.json()
    return data["id"]


def _ensure_admin_user() -> None:
    """09-12-2026 (PENDIENTE 48): antes creaba o reescribía el admin (y su contraseña) directamente en la base, lo que
    exigía la base al alcance del navegador de pruebas (no lo está con `setup demo` en Docker) y tocaba datos sin
    rastro en la cadena de auditoría. El admin lo deja el setup con la contraseña del `.env`
    (scripts/sincronizar_contrasenas_demo.py): aquí solo se exige que esté configurada."""
    if not ADMIN_PASS:
        pytest.skip("ADMIN_PASS env var not configured for E2E smoke")


def _login_backoffice(page):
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

    user_input.wait_for(state="visible", timeout=15000)

    user_input.fill('admin')
    pass_input.fill(ADMIN_PASS)

    submit_btn = page.locator(
        'button[type="submit"], button:has-text("Iniciar"), button:has-text("Login"), '
        'button:has-text("Entrar"), button:has-text("Sign in")'
    ).first
    if submit_btn.count() > 0:
        submit_btn.click()
    else:
        pass_input.press("Enter")

    page.wait_for_timeout(900)
    if "/login" in page.url:
        pytest.skip("No se pudo autenticar en backoffice (credenciales o UI de login)")


def _elegir_empresa_con_token(api, token: str) -> None:
    """30-11-2026 (multitenant.md §7): si el token es de un superadmin, elige empresa
    (E2E_ORG o la primera activa) con motivo; sin ella, las rutas de datos dan 409."""
    cab = {"Authorization": f"Bearer {token}"}
    estado = api.get(f"{BASE_URL}/api/v1/plataforma/acceso-empresa", headers=cab)
    if estado.status == 403:
        return  # no es superadmin: trabaja en su empresa
    assert estado.ok, estado.text()
    if (estado.json().get("data") or {}).get("acceso"):
        return
    empresas = api.get(f"{BASE_URL}/api/v1/plataforma/acceso-empresa/empresas", headers=cab)
    assert empresas.ok, empresas.text()
    lista = empresas.json().get("data") or []
    elegida = next((e for e in lista if E2E_ORG in (e["id"], e["slug"])), None) if E2E_ORG else         (lista[0] if lista else None)
    assert elegida, "E2E: no hay empresa activa que elegir"
    r = api.post(f"{BASE_URL}/api/v1/plataforma/acceso-empresa", headers=cab,
                 data={"organization_id": elegida["id"], "motivo": E2E_MOTIVO})
    assert r.ok, r.text()


def test_bi_click_to_filter_smoke(anon_page):
    """BI: click en widgets aplica chips de filtro activos."""
    _ensure_admin_user()
    _login_backoffice(anon_page)
    _elegir_empresa_si_superadmin(anon_page)
    anon_page.goto(f"{BASE_URL}/bi")
    anon_page.wait_for_load_state("networkidle")
    anon_page.wait_for_timeout(1500)

    # Top clientes -> chip Cliente
    top_clients_clickables = anon_page.locator('#widget-top_clients div[style*="cursor: pointer"]')
    if top_clients_clickables.count() > 0:
        top_clients_clickables.first.click()
        anon_page.wait_for_timeout(500)
        assert anon_page.locator('text=Cliente:').count() > 0

    # Top margen -> chip Proyecto
    top_margin_clickables = anon_page.locator('#widget-top_margin div[style*="cursor: pointer"]')
    if top_margin_clickables.count() > 0:
        top_margin_clickables.first.click()
        anon_page.wait_for_timeout(500)
        assert anon_page.locator('text=Proyecto:').count() > 0


def test_portal_multi_project_selector_smoke(anon_page):
    """Portal cliente: usuario con 2 proyectos ve selector multi-proyecto."""
    _ensure_admin_user()
    api = anon_page.context.request

    login = api.post(
        f"{BASE_URL}/api/v1/auth/login",
        data={"username": "admin", "password": ADMIN_PASS},
    )
    assert login.ok, login.text()
    token = login.json()["access_token"]
    _elegir_empresa_con_token(api, token)

    suffix = uuid.uuid4().hex[:6].upper()
    pid1 = _create_project(api, token, f"{suffix}A")
    pid2 = _create_project(api, token, f"{suffix}B")

    client_email = f"portal-smoke-{suffix.lower()}@example.com"
    create_client = api.post(
        f"{BASE_URL}/api/v1/portal/clients",
        data={
            "full_name": "Portal Smoke QA",
            "email": client_email,
            "password": "PortalSmoke123!",
            "project_ids": [pid1, pid2],
            "can_view_team": True,
            "can_view_budget": True,
        },
        headers={"Authorization": f"Bearer {token}"},
    )
    assert create_client.ok, create_client.text()

    anon_page.goto(f"{BASE_URL}/portal")
    anon_page.fill('input[type="email"]', client_email)
    anon_page.fill('input[type="password"]', 'PortalSmoke123!')
    anon_page.click('button:has-text("Entrar")')
    anon_page.wait_for_load_state("networkidle")
    anon_page.wait_for_timeout(1200)

    assert anon_page.locator("text=Selecciona uno para continuar").count() > 0
    assert anon_page.locator('div[style*="cursor: pointer"]').count() >= 2
