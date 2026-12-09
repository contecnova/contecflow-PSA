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


def test_portal_multi_project_selector_smoke(page, anon_page, vigilante):
    """Portal cliente: un usuario con 2 proyectos entra y ve el cambio de proyecto.

    09-12-2026 (PENDIENTE 48): los datos se preparan con la sesión del admin (cookies + CSRF, `conftest.api`); el
    login ya no devuelve `access_token` y el `Bearer` daba 401. Los dos proyectos se borran al
    acabar (el usuario del portal queda, como cualquier alta de prueba, desactivable desde Configuración).
    Con dos proyectos el portal pide elegir uno y, ya dentro, ofrece «Cambiar proyecto»."""
    from conftest import abrir, api, texto_portal
    abrir(page, "/projects")
    suffix = uuid.uuid4().hex[:6].upper()
    ids = []
    for letra in "AB":
        r = api(page, "POST", "/projects", {**PROJECT_PAYLOAD_BASE, "name": f"Proyecto Smoke {suffix}{letra}",
                                             "code": f"SMK-{suffix}{letra}"[:20]})
        assert r["status"] in (200, 201), r
        ids.append((r["datos"].get("data") or r["datos"])["id"])
    try:
        client_email = f"portal-smoke-{suffix.lower()}@example.com"
        clave = f"Zq7-{uuid.uuid4().hex[:12]}-Xk!"   # sin el nombre ni el correo (política del portal)
        r = api(page, "POST", "/portal/clients", {"full_name": "Portal Smoke QA", "email": client_email,
                                                   "password": clave, "project_ids": ids,
                                                   "can_view_team": True, "can_view_budget": True})
        assert r["status"] in (200, 201), r

        vigilante_portal = __import__("conftest").Vigilante(anon_page)
        vigilante_portal.pantalla("/portal")
        anon_page.goto(f"{BASE_URL}/portal")
        anon_page.locator('input[type="email"]').fill(client_email)
        anon_page.locator('input[type="password"]').fill(clave)
        anon_page.locator('button[type="submit"]').click()
        # Con dos proyectos, el portal pide elegir uno («Elige uno de tus 2 proyectos…») y enseña los dos.
        idioma = anon_page.evaluate("document.documentElement.lang") or "es"
        aviso = texto_portal("pdash_pick_project", idioma).replace("{{n}}", "2")
        anon_page.get_by_text(aviso).first.wait_for(state="visible", timeout=15000)
        for letra in "AB":
            assert anon_page.get_by_text(f"Proyecto Smoke {suffix}{letra}").count() >= 1
        anon_page.get_by_text(f"Proyecto Smoke {suffix}A").first.click()
        anon_page.get_by_role("button", name=texto_portal("portaldashboard.cambiar_proyecto", idioma)).first.wait_for(
            state="visible", timeout=15000)
        vigilante_portal.comprobar()
    finally:
        for pid in ids:
            api(page, "DELETE", f"/projects/{pid}")
