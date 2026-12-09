"""Entrada con Entra ID de extremo a extremo (PENDIENTE 63 [M4], 09-12-2026).

Proveedor OIDC emulado en Docker con claims tipo Entra ID (`tid`, `oid`, `preferred_username`, `groups`): Keycloak
con HTTPS (`scripts/e2e_sso_entra/levantar.sh`). La aplicación (backend + frontend) arrancada con `./setup.sh dev`
y en su `.env`: `MICROSOFT_OAUTH_BASE=https://localhost:8443/realms` (el «host de Microsoft» es el emulador) y
`OUTBOUND_PRIVATE_HOSTS_ALLOWED=localhost`; el backend confía en el certificado del emulador (`SSL_CERT_FILE`).

Comprueba en un navegador real (Playwright):
  1. una persona de la empresa entra en la aplicación con «Continuar con Microsoft» (alta automática JIT);
  2. al salir, se cierra también la sesión del proveedor (la siguiente entrada vuelve a pedir la contraseña);
  3. un operario de una planta entra en el PORTAL con «Entrar con Microsoft» y queda dado de alta en su unidad
     interna por su grupo de Entra;
  4. una cuenta de otro inquilino (tid ajeno) no entra (403 `sso_inquilino_no_permitido`);
  5. un correo que es de otra empresa en contecflow no entra (409 `correo_de_otra_empresa`);
  6. un id_token firmado por el mismo proveedor pero para OTRA aplicación (aud) se rechaza (validación contra las
     claves reales del emulador).

Variables: BASE_URL (frontend), SUPERADMIN_PASSWORD (o ADMIN_PASS), E2E_SSO_ENV (por defecto
scripts/e2e_sso_entra/.trabajo/e2e.env), E2E_CHROMIUM (ejecutable de Chromium si el de Playwright no está).
Sin el emulador levantado, se salta.
"""
from __future__ import annotations

import json
import os
import re
import urllib.parse
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
ENV_SSO = Path(os.getenv("E2E_SSO_ENV", RAIZ / "scripts/e2e_sso_entra/.trabajo/e2e.env"))
BASE_URL = os.getenv("BASE_URL", "http://localhost:3000").rstrip("/")
ADMIN_USER = os.getenv("ADMIN_USER", "admin")
ADMIN_PASS = os.getenv("ADMIN_PASS") or os.getenv("SUPERADMIN_PASSWORD")


def _leer_env(ruta: Path) -> dict:
    return {k: v for k, _, v in (l.partition("=") for l in ruta.read_text().splitlines()) if k and not k.startswith("#")}


pytestmark = pytest.mark.skipif(not ENV_SSO.exists() or not ADMIN_PASS,
                                reason="Sin emulador OIDC (scripts/e2e_sso_entra/levantar.sh) o sin SUPERADMIN_PASSWORD")
E = _leer_env(ENV_SSO) if ENV_SSO.exists() else {}
DISCOVERY = f"{E.get('E2E_KC', '')}/realms/contoso/.well-known/openid-configuration"


# ── Preparación por la API (como lo haría el administrador) ─────────────────

class Api:
    """Cliente HTTP con la sesión del superadmin: cookies, Origin y CSRF de doble envío como el navegador."""

    def __init__(self):
        import httpx
        self.c = httpx.Client(base_url=BASE_URL, headers={"Origin": BASE_URL}, timeout=60, trust_env=False)
        r = self.c.post("/api/v1/auth/login", json={"username": ADMIN_USER, "password": ADMIN_PASS})
        assert r.status_code == 200, r.text

    def _cab(self):
        return {"X-CSRF-Token": urllib.parse.unquote(self.c.cookies.get("csrf_token") or "")}

    def get(self, ruta, **k):
        return self.c.get(ruta, **k)

    def post(self, ruta, cuerpo):
        return self.c.post(ruta, json=cuerpo, headers=self._cab())

    def patch(self, ruta, cuerpo):
        return self.c.patch(ruta, json=cuerpo, headers=self._cab())


def _datos(r):
    j = r.json()
    return j.get("data", j) if isinstance(j, dict) else j


@pytest.fixture(scope="module")
def escenario():
    api = Api()
    nombre = "Contoso E2E"
    orgs = _datos(api.get("/api/v1/organizations"))
    orgs = orgs.get("items", orgs) if isinstance(orgs, dict) else orgs
    org = next((o for o in orgs if o.get("name") == nombre), None)
    if org is None:
        org = _datos(api.post("/api/v1/organizations", {"name": nombre, "slug": "contoso-e2e"}))
    otra = next((o for o in orgs if o.get("name") == "Otra E2E"), None) or _datos(
        api.post("/api/v1/organizations", {"name": "Otra E2E", "slug": "otra-e2e"}))
    # Cuenta de OTRA empresa con un correo del dominio de Contoso (caso «usuario de otra empresa»).
    _elegir(api, otra["id"])
    import secrets
    r = api.post("/api/v1/users", {"email": "ajeno@contoso.com", "full_name": "Ajeno E2E", "username": "ajeno-e2e",
                                   "role": "employee", "password": "Aa1!" + secrets.token_urlsafe(16)})
    assert r.status_code in (200, 201) or "ya_existe" in r.text, r.text   # repetible
    # El superadmin trabaja dentro de la empresa elegida (con motivo, queda en su auditoría).
    _elegir(api, org["id"])
    # Unidad interna (planta) a la que van los operarios del grupo de Entra.
    clientes = _datos(api.get("/api/v1/clients", params={"search": "Planta Norte E2E"}))
    clientes = clientes.get("items", clientes) if isinstance(clientes, dict) else clientes
    planta = next((c for c in clientes if c.get("name") == "Planta Norte E2E"), None) or _datos(
        api.post("/api/v1/clients", {"name": "Planta Norte E2E", "kind": "interno"}))
    comun = {"provider": "azure_ad", "name": "Microsoft", "oidc_client_id": E["E2E_APP_ID"],
             "oidc_client_secret": E["E2E_SECRETO_APP"], "oidc_discovery_url": DISCOVERY,
             "entra_tenant_ids": E["E2E_TID_CONTOSO"], "organization_id": org["id"],
             "allowed_domains": "contoso.com,fabrikam.com", "auto_create_users": True, "is_active": True}
    existentes = _datos(api.get("/api/v1/enterprise/sso"))
    existentes = existentes.get("items", existentes) if isinstance(existentes, dict) else existentes
    for s in existentes or []:
        if s.get("organization_id") == org["id"]:
            api.c.delete(f"/api/v1/enterprise/sso/{s['id']}", headers=api._cab())
    app_sso = _datos(api.post("/api/v1/enterprise/sso", comun))
    portal_sso = _datos(api.post("/api/v1/enterprise/sso", {**comun, "ambito": "portal",
                                                             "asignacion_de_clientes": {"grupos": {E["E2E_GRUPO_PLANTA"]: planta["id"]}}}))
    assert app_sso.get("id") and portal_sso.get("id"), (app_sso, portal_sso)
    prueba = _datos(api.post(f"/api/v1/enterprise/sso/{app_sso['id']}/test", {}))
    assert prueba["valid"], prueba
    return {"api": api, "org": org, "planta": planta, "app_sso": app_sso, "portal_sso": portal_sso}


def _elegir(api: Api, org_id: str) -> None:
    r = api.post("/api/v1/plataforma/acceso-empresa", {"organization_id": org_id, "motivo": "E2E SSO Entra ID"})
    assert r.status_code == 200, r.text


# ── Navegador ────────────────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def navegador():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=os.getenv("E2E_CHROMIUM") or None)
        yield b
        b.close()


@pytest.fixture
def pagina(navegador):
    # El certificado del emulador es propio (como el de un proxy corporativo): el navegador lo acepta en la prueba.
    ctx = navegador.new_context(ignore_https_errors=True, locale="es-ES", service_workers="block")
    page = ctx.new_page()
    respuestas = []
    page.on("response", lambda r: respuestas.append((r.status, r.url)) if "/sso/" in r.url else None)
    page.respuestas = respuestas
    yield page
    ctx.close()


def _credenciales_en_el_proveedor(page, usuario: str) -> None:
    page.wait_for_url(re.compile(r"https://localhost:\d+/realms/contoso/"), timeout=30000)
    page.fill("#username", usuario)
    page.fill("#password", E["E2E_CLAVE_IDP"])
    page.click("#kc-login")


def _yo(page, ruta="/api/v1/auth/me"):
    return page.evaluate("async (r) => { const x = await fetch(r, {credentials: 'include'}); "
                         "return {status: x.status, body: x.ok ? await x.json() : null} }", ruta)


def _entrar_en_la_app(page, correo: str, usuario: str) -> None:
    page.goto(f"{BASE_URL}/login")
    campo = page.locator("input[type=email], input[autocomplete=username], input[name=username]").first
    campo.fill(correo)
    page.get_by_role("button", name=re.compile("Microsoft")).first.click(timeout=15000)
    _credenciales_en_el_proveedor(page, usuario)


def _codigo_de_rechazo(page) -> int:
    page.wait_for_timeout(1500)
    finales = [s for s, u in page.respuestas if u.endswith("/callback")]
    return finales[-1] if finales else 0


def test_1_y_2_persona_de_la_empresa_entra_en_la_app_y_al_salir_se_cierra_en_el_proveedor(escenario, pagina):
    _entrar_en_la_app(pagina, "ana@contoso.com", "ana")
    pagina.wait_for_url(lambda u: "/login" not in u, timeout=30000)
    yo = _yo(pagina)
    assert yo["status"] == 200, yo
    datos = yo["body"].get("data", yo["body"])
    assert datos["email"] == "ana@contoso.com" and datos.get("sso_provider") == "azure_ad"
    # El frontend recuerda el proveedor para cerrar también allí la sesión al salir (AuthContext.logout).
    assert pagina.evaluate("() => localStorage.getItem('cf_sso_sesion')") == escenario["app_sso"]["id"]
    # Salir: la aplicación cierra su sesión y luego la del proveedor (end_session_endpoint).
    cerrar = pagina.evaluate("""async () => {
      const csrf = decodeURIComponent((document.cookie.match(/(?:^|; )csrf_token=([^;]*)/) || [])[1] || '');
      const r = await fetch('/api/v1/auth/logout', {method: 'POST', credentials: 'include', headers: {'X-CSRF-Token': csrf}});
      return r.status }""")
    assert cerrar == 200
    assert _yo(pagina)["status"] in (401, 403)
    logout = escenario["api"].get(f"/api/v1/auth/sso/{escenario['app_sso']['id']}/logout",
                                  params={"post_logout_redirect_uri": f"{BASE_URL}/login"})
    url = logout.json()["logout_url"]
    assert url.startswith(E["E2E_KC"]) and "post_logout_redirect_uri" in url
    pagina.goto(url)
    if pagina.locator("#kc-logout").count():
        pagina.click("#kc-logout")
    pagina.wait_for_url(re.compile(re.escape(BASE_URL) + "/login"), timeout=30000)
    # La siguiente entrada vuelve a pedir la contraseña en el proveedor (la sesión de allí se cerró).
    _entrar_en_la_app(pagina, "ana@contoso.com", "ana")
    pagina.wait_for_url(lambda u: "/login" not in u, timeout=30000)


def test_3_operario_de_planta_entra_en_el_portal_y_queda_en_su_unidad(escenario, pagina):
    pagina.goto(f"{BASE_URL}/portal")
    pagina.locator("input[type=email]").first.fill("operario@contoso.com")
    pagina.get_by_role("button", name=re.compile("Microsoft")).first.click(timeout=15000)
    _credenciales_en_el_proveedor(pagina, "operario")
    pagina.wait_for_url(re.compile(re.escape(BASE_URL) + "/portal"), timeout=30000)
    pagina.wait_for_timeout(1500)
    yo = _yo(pagina, "/api/v1/portal/auth/me")
    assert yo["status"] == 200, (yo, pagina.respuestas)
    datos = yo["body"].get("data", yo["body"])
    assert datos["email"] == "operario@contoso.com"
    # No abre sesión de personal: solo la del portal.
    assert _yo(pagina)["status"] in (401, 403)
    # Alta JIT en la unidad interna de su grupo de Entra (lo ve el administrador).
    usuarios = _datos(escenario["api"].get("/api/v1/portal/clients", params={"search": "operario"}))
    usuarios = usuarios.get("items", usuarios) if isinstance(usuarios, dict) else usuarios
    fila = next(u for u in usuarios if u.get("email") == "operario@contoso.com")
    assert fila.get("client_org_id") == escenario["planta"]["id"] or escenario["planta"]["name"] in json.dumps(fila)


def test_4_cuenta_de_otro_inquilino_no_entra(escenario, pagina):
    _entrar_en_la_app(pagina, "intrusa@fabrikam.com", "intrusa")
    pagina.wait_for_url(re.compile(re.escape(BASE_URL) + "/login"), timeout=30000)
    assert _codigo_de_rechazo(pagina) == 403
    assert pagina.get_by_text(re.compile("otra organización", re.I)).first.is_visible()
    assert _yo(pagina)["status"] in (401, 403)


def test_5_correo_de_otra_empresa_no_entra(escenario, pagina):
    _entrar_en_la_app(pagina, "ajeno@contoso.com", "ajeno")
    pagina.wait_for_url(re.compile(re.escape(BASE_URL) + "/login"), timeout=30000)
    assert _codigo_de_rechazo(pagina) == 409
    assert _yo(pagina)["status"] in (401, 403)


def test_6_id_token_para_otra_aplicacion_se_rechaza(escenario):
    """Token real del emulador (firma válida, mismo inquilino) pero emitido para otra aplicación: `aud` ajena."""
    import httpx
    from types import SimpleNamespace
    ca = E["E2E_CA"]
    r = httpx.post(f"{E['E2E_KC']}/realms/contoso/protocol/openid-connect/token", verify=ca, trust_env=False, data={
        "grant_type": "password", "client_id": E["E2E_OTRA_APP_ID"], "client_secret": E["E2E_SECRETO_OTRA"],
        "username": "ana", "password": E["E2E_CLAVE_IDP"], "scope": "openid"})
    id_token = r.json()["id_token"]
    from dotenv import load_dotenv
    load_dotenv(RAIZ / ".env")
    os.environ.setdefault("SSL_CERT_FILE", ca)
    from app.api.v1.routers import auth_sso
    config = SimpleNamespace(id="e2e", provider="azure_ad", oidc_discovery_url=DISCOVERY, oidc_client_id=E["E2E_APP_ID"],
                             entra_tenant_ids=E["E2E_TID_CONTOSO"], saml_attribute_email=None, saml_attribute_name=None)
    from fastapi import HTTPException
    with pytest.raises(HTTPException) as fallo:
        auth_sso._validar_id_token_y_extraer_identidad(config, {"id_token": id_token}, None, "e2e")
    assert fallo.value.status_code == 502 and "Audience" in str(fallo.value.detail)
    # Control: el mismo flujo con la aplicación correcta como audiencia pasa (no es un fallo de red ni de firma).
    bueno = SimpleNamespace(**{**vars(config), "oidc_client_id": E["E2E_OTRA_APP_ID"]})
    claims, email, _ = auth_sso._validar_id_token_y_extraer_identidad(bueno, {"id_token": id_token}, None, "e2e")
    assert claims["tid"] == E["E2E_TID_CONTOSO"] and email == "ana@contoso.com"
