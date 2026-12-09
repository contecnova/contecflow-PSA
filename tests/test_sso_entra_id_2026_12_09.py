"""Entrada con Entra ID (Azure AD) en la aplicación y en el portal de clientes (PENDIENTE 63 [M4], 09-12-2026).

Proveedor simulado con una clave RSA real (la firma se verifica de verdad). La prueba de extremo a extremo con un
proveedor OIDC en Docker (Keycloak con claims tipo Entra) y Playwright está en `scripts/e2e_sso_entra/`.
"""
from __future__ import annotations

import time
from types import SimpleNamespace
from urllib.parse import parse_qs, urlparse

import jwt
import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

from app.api.v1.routers import auth_sso
from app.core.config import settings
from app.models.client_portal import ClientUser
from app.models.clients import Client
from app.models.user import User
from tests.conftest import auth

TID = "11111111-2222-3333-4444-555555555555"
TID_AJENO = "99999999-8888-7777-6666-555555555555"
APP_ID = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
BASE = settings.MICROSOFT_OAUTH_BASE.rstrip("/")
ORIGEN = settings.FRONTEND_URL.rstrip("/")
_CLAVE = rsa.generate_private_key(public_exponent=65537, key_size=2048)


def _discovery(inquilino: str) -> dict:
    """Como el de Entra: en `common` el issuer lleva `{tenantid}` sin rellenar."""
    iss = f"{BASE}/{{tenantid}}/v2.0" if inquilino in ("common", "organizations") else f"{BASE}/{inquilino}/v2.0"
    return {"issuer": iss, "authorization_endpoint": f"{BASE}/{inquilino}/oauth2/v2.0/authorize",
            "token_endpoint": f"{BASE}/{inquilino}/oauth2/v2.0/token", "jwks_uri": f"{BASE}/{inquilino}/keys",
            "end_session_endpoint": f"{BASE}/{inquilino}/oauth2/v2.0/logout"}


@pytest.fixture
def entra(monkeypatch):
    """Entra ID simulado: discovery por inquilino, JWKS con una clave real y el canje del código."""
    estado = {"claims": {}, "peticiones": []}
    monkeypatch.setattr(auth_sso, "_descubrimiento",
                        lambda config: _discovery(urlparse(config.oidc_discovery_url).path.strip("/").split("/")[0]))
    monkeypatch.setattr(auth_sso, "_cliente_jwks", lambda uri: SimpleNamespace(
        get_signing_key_from_jwt=lambda t: SimpleNamespace(key=_CLAVE.public_key())))
    real = auth_sso._intercambiar_codigo_por_tokens

    def _abrir(req, timeout=None):
        estado["peticiones"].append(parse_qs(req.data.decode()))
        ahora = int(time.time())
        tid = estado["claims"].get("tid", TID)
        claims = {"iss": f"{BASE}/{tid}/v2.0", "aud": APP_ID, "iat": ahora, "exp": ahora + 300,
                  "sub": "sub-ana", "oid": "oid-ana", "tid": tid, "nonce": estado["nonce"], **estado["claims"]}
        cuerpo = jwt.encode(claims, _CLAVE, algorithm="RS256")

        class _R:
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self): return ('{"id_token": "%s"}' % cuerpo).encode()
        return _R()
    monkeypatch.setattr(auth_sso, "abrir", _abrir)
    monkeypatch.setattr(auth_sso, "validate_outbound_url", lambda url, **k: url)
    estado["real"] = real
    return estado


def _proveedor(client, admin_token, inquilino=TID, **extra):
    cuerpo = {"provider": "azure_ad", "name": "Microsoft", "oidc_client_id": APP_ID, "oidc_client_secret": "s3cr3t",
              "oidc_discovery_url": f"{BASE}/{inquilino}/v2.0/.well-known/openid-configuration",
              "is_active": True, "organization_id": "1", **extra}
    r = client.post("/api/v1/enterprise/sso", headers=auth(admin_token), json=cuerpo)
    assert r.status_code in (200, 201), r.text
    return r.json()["data"]["id"]


def _entrar(client, cid, estado, portal=False, redirect=None, **claims):
    base = "/api/v1/portal/auth/sso" if portal else "/api/v1/auth/sso"
    redirect = redirect or f"{ORIGEN}/{'portal' if portal else 'login'}"
    r = client.get(f"{base}/{cid}/authorize", params={"redirect_uri": redirect})
    assert r.status_code == 200, r.text
    q = parse_qs(urlparse(r.json()["authorization_url"]).query)
    estado["nonce"] = q["nonce"][0]
    estado["claims"] = claims
    client.cookies.clear()
    return client.post(f"{base}/{cid}/callback", json={"code": "c0de", "state": q["state"][0], "redirect_uri": redirect})


# ── Aplicación: inquilino, emisor y audiencia ────────────────────────────────

def test_entra_de_un_inquilino_entra_con_su_tid_y_rechaza_otro(client, admin_token, entra, db):
    cid = _proveedor(client, admin_token)
    r = _entrar(client, cid, entra, email="ana@empresa.com", name="Ana")
    assert r.status_code == 200, r.text
    assert client.cookies.get("access_token")
    # Token de otro inquilino: su emisor ya no es el del discovery (firma válida, emisor ajeno) -> fuera.
    r = _entrar(client, cid, entra, email="intrusa@otra.com", tid=TID_AJENO)
    assert r.status_code == 502 and "sso_id_token_no_valido" in r.text
    # Y aunque el emisor fuera el propio, un `tid` ajeno no entra.
    r = _entrar(client, cid, entra, email="intrusa@otra.com", tid=TID_AJENO, iss=f"{BASE}/{TID}/v2.0")
    assert r.status_code == 403 and "sso_inquilino_no_permitido" in r.text


def test_common_sin_lista_de_inquilinos_no_deja_entrar_a_nadie(client, admin_token, entra, db):
    cid = _proveedor(client, admin_token, inquilino="common")
    r = _entrar(client, cid, entra, email="ana@empresa.com")
    assert r.status_code == 403 and "sso_inquilino_no_permitido" in r.text


def test_common_con_lista_comprueba_tid_y_emisor_con_ese_tid(client, admin_token, entra, db):
    cid = _proveedor(client, admin_token, inquilino="common", entra_tenant_ids=TID.upper())
    assert _entrar(client, cid, entra, email="ana@empresa.com").status_code == 200
    # El emisor de otro inquilino con el tid propio (token fabricado mezclando) no entra.
    r = _entrar(client, cid, entra, email="ana@empresa.com", iss=f"{BASE}/{TID_AJENO}/v2.0")
    assert r.status_code == 403 and "sso_emisor_no_valido" in r.text
    assert _entrar(client, cid, entra, email="b@otra.com", tid=TID_AJENO).status_code == 403


def test_un_token_para_otra_aplicacion_no_entra(client, admin_token, entra, db):
    cid = _proveedor(client, admin_token)
    r = _entrar(client, cid, entra, email="ana@empresa.com", aud="otra-aplicacion")
    assert r.status_code == 502 and "sso_id_token_no_valido" in r.text


def test_el_estado_de_un_proveedor_no_vale_en_otro(client, admin_token, entra, db):
    a = _proveedor(client, admin_token)
    b = _proveedor(client, admin_token, name="Otro")
    red = f"{ORIGEN}/login"
    q = parse_qs(urlparse(client.get(f"/api/v1/auth/sso/{a}/authorize", params={"redirect_uri": red})
                          .json()["authorization_url"]).query)
    r = client.post(f"/api/v1/auth/sso/{b}/callback", json={"code": "c", "state": q["state"][0], "redirect_uri": red})
    assert r.status_code == 400 and "sso_state_no_valido" in r.text


def test_tenant_ids_tienen_que_ser_guid(client, admin_token, db):
    r = client.post("/api/v1/enterprise/sso", headers=auth(admin_token), json={
        "provider": "azure_ad", "oidc_client_id": APP_ID, "entra_tenant_ids": "contoso", "organization_id": "1"})
    assert r.status_code == 422 and "sso_inquilino_no_valido" in r.text


# ── MFA delegada en Entra ────────────────────────────────────────────────────

def test_mfa_delegada_solo_si_el_ajuste_lo_permite_y_el_token_la_acredita(client, admin_token, entra, db, monkeypatch):
    import app.services.auth_service as svc
    monkeypatch.setattr(svc, "organizacion_exige_mfa", lambda *a, **k: True)
    cid = _proveedor(client, admin_token)
    r = _entrar(client, cid, entra, email="ana@empresa.com", amr=["pwd", "mfa"])
    assert r.status_code == 403 and "mfa_obligatorio_org" in r.text   # sin el ajuste, no se confía
    client.patch(f"/api/v1/enterprise/sso/{cid}", headers=auth(admin_token), json={"confiar_mfa_del_idp": True})
    assert _entrar(client, cid, entra, email="ana@empresa.com", amr=["pwd"]).status_code == 403
    r = _entrar(client, cid, entra, email="ana@empresa.com", amr=["pwd", "mfa"])
    assert r.status_code == 200 and r.json().get("access_token"), r.text


# ── Certificado de la aplicación (private_key_jwt) ───────────────────────────

def _certificado():
    clave = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    nombre = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "contecflow")])
    import datetime as dt
    ahora = dt.datetime.now(dt.timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(nombre).issuer_name(nombre).public_key(clave.public_key())
            .serial_number(1).not_valid_before(ahora).not_valid_after(ahora + dt.timedelta(days=30))
            .sign(clave, hashes.SHA256()))
    pem_cert = cert.public_bytes(serialization.Encoding.PEM).decode()
    pem_clave = clave.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                    serialization.NoEncryption()).decode()
    return cert, pem_cert, pem_clave, clave


def test_con_certificado_se_manda_una_asercion_firmada_y_no_el_secreto(client, admin_token, entra, db):
    cert, pem_cert, pem_clave, clave = _certificado()
    cid = _proveedor(client, admin_token, oidc_client_secret=None, oidc_client_certificate=pem_cert,
                     oidc_client_private_key=pem_clave)
    datos = client.get("/api/v1/enterprise/sso", headers=auth(admin_token)).json()
    texto = str(datos)
    assert "PRIVATE KEY" not in texto and "has_oidc_private_key" in texto   # la clave nunca vuelve
    fila = next(i for i in (datos.get("data") or datos.get("items") or []) if i["id"] == cid)
    assert fila["oidc_certificate_thumbprint"] == cert.fingerprint(hashes.SHA1()).hex().upper()  # noqa: S303 — huella x5t (estándar)
    assert _entrar(client, cid, entra, email="ana@empresa.com").status_code == 200
    pet = entra["peticiones"][-1]
    assert "client_secret" not in pet
    asercion = pet["client_assertion"][0]
    cuerpo = jwt.decode(asercion, clave.public_key(), algorithms=["RS256"], audience=_discovery(TID)["token_endpoint"])
    assert cuerpo["iss"] == cuerpo["sub"] == APP_ID
    assert jwt.get_unverified_header(asercion)["x5t"]
    # Y en la auditoría no queda la clave.
    from app.models.enterprise import AuditLog
    filas = db.query(AuditLog).filter(AuditLog.resource_id == cid).all()
    assert filas and all("PRIVATE KEY" not in str(f.new_values) for f in filas)


def test_una_clave_que_no_es_la_del_certificado_se_rechaza(client, admin_token, db):
    _, pem_cert, _, _ = _certificado()
    _, _, otra_clave, _ = _certificado()
    r = client.post("/api/v1/enterprise/sso", headers=auth(admin_token), json={
        "provider": "azure_ad", "oidc_client_id": APP_ID, "organization_id": "1",
        "oidc_client_certificate": pem_cert, "oidc_client_private_key": otra_clave})
    assert r.status_code == 422 and "sso_clave_no_casa_con_certificado" in r.text


# ── Portal de clientes ───────────────────────────────────────────────────────

@pytest.fixture
def clientes(db):
    db.add(Client(id="cli-ext", name="Cliente Externo", organization_id="1", is_active=True))
    db.add(Client(id="planta-1", name="Planta Norte", organization_id="1", is_active=True, kind="interno"))
    db.commit()


def test_portal_alta_automatica_por_grupo_y_por_dominio(client, admin_token, entra, db, clientes):
    cid = _proveedor(client, admin_token, ambito="portal", asignacion_de_clientes={
        "grupos": {"grp-planta-norte": "planta-1"}, "dominios": {"cliente.com": "cli-ext"}})
    r = _entrar(client, cid, entra, portal=True, email="op@empresa.com", name="Operario", groups=["grp-planta-norte"])
    assert r.status_code == 200, r.text
    assert client.cookies.get("portal_access_token") and not client.cookies.get("access_token")
    cu = db.query(ClientUser).filter(ClientUser.email == "op@empresa.com").one()
    assert cu.client_org_id == "planta-1" and cu.organization_id == "1" and cu.sso_subject == "sub-ana"
    assert cu.hashed_password is None
    assert client.get("/api/v1/portal/auth/me").status_code == 200
    r = _entrar(client, cid, entra, portal=True, email="Eva@Cliente.com", sub="sub-eva")
    assert r.status_code == 200, r.text
    assert db.query(ClientUser).filter(ClientUser.email == "eva@cliente.com").one().client_org_id == "cli-ext"
    from app.models.enterprise import AuditLog
    acciones = {a.action for a in db.query(AuditLog).filter(AuditLog.resource == "client_user").all()}
    assert {"CREATE", "LOGIN"} <= {getattr(a, "value", a) for a in acciones}


def test_portal_sin_asignacion_o_sin_autoalta_no_entra(client, admin_token, entra, db, clientes):
    cid = _proveedor(client, admin_token, ambito="portal", asignacion_de_clientes={"dominios": {"cliente.com": "cli-ext"}})
    r = _entrar(client, cid, entra, portal=True, email="nadie@empresa.com")
    assert r.status_code == 403 and "sso_portal_sin_cliente" in r.text
    client.patch(f"/api/v1/enterprise/sso/{cid}", headers=auth(admin_token), json={"auto_create_users": False})
    r = _entrar(client, cid, entra, portal=True, email="nuevo@cliente.com")
    assert r.status_code == 403 and "sso_sin_autoalta" in r.text
    # Solo usuarios existentes: el que ya tiene cuenta entra y queda ligado a su identidad.
    db.add(ClientUser(id="cu-1", organization_id="1", client_org_id="cli-ext", full_name="Existe",
                      email="existe@cliente.com", is_active=True))
    db.commit()
    assert _entrar(client, cid, entra, portal=True, email="existe@cliente.com", sub="sub-existe").status_code == 200
    r = _entrar(client, cid, entra, portal=True, email="existe@cliente.com", sub="sub-otro")
    assert r.status_code == 403 and "sso_identidad_distinta" in r.text


def test_portal_una_cuenta_de_otra_empresa_no_sirve(client, admin_token, entra, db, clientes):
    from tests.conftest import organizaciones
    organizaciones(db, "org-otra")
    db.add(Client(id="cli-otra", name="De otra", organization_id="org-otra", is_active=True))
    db.add(ClientUser(id="cu-otra", organization_id="org-otra", client_org_id="cli-otra", full_name="Otra",
                      email="x@cliente.com", is_active=True))
    db.commit()
    # Asignar un cliente de otra empresa se rechaza al configurar.
    r = client.post("/api/v1/enterprise/sso", headers=auth(admin_token), json={
        "provider": "azure_ad", "oidc_client_id": APP_ID, "organization_id": "1", "ambito": "portal",
        "asignacion_de_clientes": {"dominios": {"cliente.com": "cli-otra"}}})
    assert r.status_code == 422 and "sso_asignacion_no_valida" in r.text
    # Y la cuenta de otra empresa con el mismo correo no se usa: sin asignación propia, no entra.
    cid = _proveedor(client, admin_token, ambito="portal")
    r = _entrar(client, cid, entra, portal=True, email="x@cliente.com")
    assert r.status_code == 403 and "sso_portal_sin_cliente" in r.text
    assert db.query(ClientUser).filter(ClientUser.id == "cu-otra").one().sso_subject is None


def test_los_ambitos_no_se_mezclan(client, admin_token, entra, db, clientes):
    app_id = _proveedor(client, admin_token, allowed_domains="empresa.com")
    portal_id = _proveedor(client, admin_token, ambito="portal", allowed_domains="empresa.com")
    red = f"{ORIGEN}/login"
    assert client.get(f"/api/v1/auth/sso/{portal_id}/authorize", params={"redirect_uri": red}).status_code == 404
    assert client.get(f"/api/v1/portal/auth/sso/{app_id}/authorize", params={"redirect_uri": red}).status_code == 404
    app_lista = client.get("/api/v1/auth/sso/providers", params={"email": "a@empresa.com"}).json()
    portal_lista = client.get("/api/v1/portal/auth/sso/providers", params={"email": "a@empresa.com"}).json()
    assert [p["id"] for p in app_lista] == [app_id] and [p["id"] for p in portal_lista] == [portal_id]


# ── Cierre de sesión ─────────────────────────────────────────────────────────

def test_cierre_devuelve_la_url_del_proveedor_con_la_vuelta(client, admin_token, entra, db):
    cid = _proveedor(client, admin_token)
    r = client.get(f"/api/v1/auth/sso/{cid}/logout", params={"post_logout_redirect_uri": f"{ORIGEN}/login"})
    assert r.status_code == 200
    url = r.json()["logout_url"]
    assert url.startswith(_discovery(TID)["end_session_endpoint"]) and "post_logout_redirect_uri" in url
    r = client.get(f"/api/v1/auth/sso/{cid}/logout", params={"post_logout_redirect_uri": "https://evil.test/"})
    assert r.status_code == 400


# ── RGPD y migración ─────────────────────────────────────────────────────────

def test_la_supresion_borra_el_vinculo_con_la_identidad(db):
    from app.services.supresion_service import _seudonimizar_ficha
    u = User(id="u-sso", username="u-sso", email="sso@empresa.com", full_name="S", role="employee", status="active",
             is_active=True, organization_id="1", sso_provider="azure_ad", sso_subject="sub-x")
    db.add(u)
    db.commit()
    _seudonimizar_ficha(db, u, {})
    assert u.sso_subject is None and u.sso_provider is None


def test_migracion_308_ida_y_vuelta():
    import importlib.util
    import pathlib

    import sqlalchemy as sa
    from alembic.migration import MigrationContext
    from alembic.operations import Operations

    ruta = pathlib.Path(__file__).resolve().parents[1] / "alembic/versions/308_sso_entra_id_app_y_portal.py"
    spec = importlib.util.spec_from_file_location("m308", ruta)
    mig = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mig)
    motor = sa.create_engine("sqlite://")
    with motor.begin() as cx:
        cx.execute(sa.text("CREATE TABLE sso_configs (id VARCHAR(36) PRIMARY KEY)"))
        cx.execute(sa.text("CREATE TABLE client_users (id VARCHAR(36) PRIMARY KEY)"))
        cx.execute(sa.text("INSERT INTO sso_configs (id) VALUES ('s1')"))
        ctx = MigrationContext.configure(cx)
        with Operations.context(ctx):
            mig.upgrade()
            mig.upgrade()   # idempotente
            cols = {c["name"] for c in sa.inspect(cx).get_columns("sso_configs")}
            assert {"ambito", "entra_tenant_ids", "oidc_client_certificate", "confiar_mfa_del_idp",
                    "asignacion_de_clientes"} <= cols
            assert cx.execute(sa.text("SELECT ambito FROM sso_configs")).scalar() == "app"
            assert {"sso_subject", "sso_config_id"} <= {c["name"] for c in sa.inspect(cx).get_columns("client_users")}
            mig.downgrade()
            assert "ambito" not in {c["name"] for c in sa.inspect(cx).get_columns("sso_configs")}
            assert "sso_subject" not in {c["name"] for c in sa.inspect(cx).get_columns("client_users")}
