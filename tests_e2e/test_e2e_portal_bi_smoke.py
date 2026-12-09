"""Smoke E2E: portal de clientes con varios proyectos.

09-12-2026 (PENDIENTE 48): sale `test_bi_click_to_filter_smoke`: el BI con sus widgets de «top clientes» se retiró
(`/bi` lleva al Panel ejecutivo, cubierto en test_e2e_dashboard) y el test pasaba sin comprobar nada. Salen también
sus ayudantes (alta del admin escribiendo en la base, login propio y elección de empresa con `Bearer`)."""
import uuid

from conftest import BASE_URL


PROJECT_PAYLOAD_BASE = {
    "name": "Proyecto Smoke",
    "code": "SMK",
    "description": "Proyecto de smoke e2e",
    "status": "planning",
    "billing_type": "time_material",
    "is_billable": True,
}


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
