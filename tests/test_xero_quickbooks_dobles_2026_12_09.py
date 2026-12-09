"""Xero y QuickBooks con dobles HTTP fieles (PENDIENTE 47).

El doble sustituye `integrations.abrir` (la única salida) y responde con la forma
documentada de cada API:
- Xero identity `POST /connect/token`: `{access_token, expires_in: 1800, token_type: Bearer,
  refresh_token, scope}` (el refresh token ROTA); `GET /Contacts?page=N&pageSize=M`; 429 con
  `Retry-After` (límite de 60 llamadas/min por empresa).
- Intuit `POST /oauth2/v1/tokens/bearer`: `{token_type: bearer, access_token, expires_in: 3600,
  refresh_token, x_refresh_token_expires_in}` (también rota); `GET /companyinfo/{realm}`.
"""
from __future__ import annotations

import io
import json
import urllib.error
from email.message import Message

import pytest


class _Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


def _http_error(url, code, cabeceras=None):
    m = Message()
    for k, v in (cabeceras or {}).items():
        m[k] = v
    return urllib.error.HTTPError(url, code, "error", m, io.BytesIO(b'{"Title":"Unauthorized"}'))


@pytest.fixture
def red(monkeypatch):
    from app.core import reintentos_http
    from app.services import integrations
    esperas, pedidas, guion = [], [], []
    monkeypatch.setattr(reintentos_http, "dormir", esperas.append)

    def abrir(req, timeout=None):
        pedidas.append(req)
        paso = guion.pop(0)
        if isinstance(paso, int):
            raise _http_error(req.full_url, paso, {"Retry-After": "3"} if paso == 429 else None)
        return _Resp(json.dumps(paso).encode())
    monkeypatch.setattr(integrations, "abrir", abrir)
    return pedidas, guion, esperas


TOKEN_XERO = {"id_token": "x", "access_token": "acceso-2", "expires_in": 1800, "token_type": "Bearer",
              "refresh_token": "refresco-2", "scope": "accounting.transactions offline_access"}


def test_xero_renueva_tras_401_y_entrega_el_refresh_token_rotado(red):
    from app.services import integrations
    pedidas, guion, _ = red
    guardados = []
    cfg = {"access_token": "acceso-1", "refresh_token": "refresco-1", "client_id": "cid", "client_secret": "sec",
           "tenant_id": "tenant-1", "_al_renovar": guardados.append}
    guion += [401, TOKEN_XERO, {"Organisations": [{"Name": "Demo Company (ES)", "OrganisationID": "o-1"}]}]
    r = integrations._xero_request(cfg, "GET", "/Organisation")
    assert r["ok"] is True and r["data"]["Organisations"][0]["Name"] == "Demo Company (ES)"
    assert guardados == [{"access_token": "acceso-2", "refresh_token": "refresco-2"}]
    token = pedidas[1]
    assert token.full_url.endswith("/connect/token") and b"grant_type=refresh_token" in token.data
    assert pedidas[2].get_header("Authorization") == "Bearer acceso-2"
    assert pedidas[2].get_header("Xero-tenant-id") == "tenant-1"


def test_xero_429_espera_retry_after_y_contactos_paginados(red, monkeypatch):
    from app.core.config import settings
    from app.services import integrations
    pedidas, guion, esperas = red
    monkeypatch.setattr(settings, "CONECTOR_TAM_PAGINA", 2)
    c = lambda n: {"ContactID": f"c-{n}", "Name": f"Cliente {n}", "EmailAddress": f"c{n}@x.test", "IsCustomer": True}
    guion += [429, {"Contacts": [c(1), c(2)]}, {"Contacts": [c(3)]}]
    r = integrations.pull_contacts_from_xero({"access_token": "a", "tenant_id": "t"})
    assert r["ok"] is True and r["total"] == 3 and esperas == [3.0]
    assert "page=2&pageSize=2" in pedidas[-1].full_url and "IsCustomer%3D%3Dtrue" in pedidas[-1].full_url


def test_quickbooks_renueva_tras_401(red):
    from app.services import integrations
    pedidas, guion, _ = red
    guardados = []
    cfg = {"access_token": "a-1", "refresh_token": "r-1", "client_id": "cid", "client_secret": "sec",
           "realm_id": "9130350", "_al_renovar": guardados.append}
    guion += [401, {"token_type": "bearer", "access_token": "a-2", "expires_in": 3600, "refresh_token": "r-2",
                    "x_refresh_token_expires_in": 8726400},
              {"CompanyInfo": {"CompanyName": "Sandbox Company_US_1", "Id": "1"}, "time": "2026-12-09T01:00:00-08:00"}]
    r = integrations.test_quickbooks_connection(cfg)
    assert r["ok"] is True, r
    assert guardados == [{"access_token": "a-2", "refresh_token": "r-2"}]
    assert "oauth2/v1/tokens/bearer" in pedidas[1].full_url
    assert "/9130350/companyinfo/9130350" in pedidas[2].full_url and "minorversion=" in pedidas[2].full_url
    assert pedidas[2].get_header("Authorization") == "Bearer a-2"


def test_quickbooks_sin_refresh_token_da_el_401(red):
    from app.services import integrations
    _, guion, _ = red
    guion += [401]
    r = integrations._qb_request({"access_token": "a", "realm_id": "1"}, "GET", "/companyinfo/1")
    assert r == {"ok": False, "error": "HTTP 401"}


def test_config_contable_guarda_los_tokens_rotados_cifrados(db):
    from app.models.cab import IntegrationConfig
    from app.services.accounting_hub_service import config_contable
    from app.services.integration_credentials_service import config_de_conexion, guardar_config_de_conexion
    fila = IntegrationConfig(name="Xero", integration_type="xero", is_active=True, organization_id="1")
    db.add(fila)
    db.flush()
    guardar_config_de_conexion(db, fila, {"tenant_id": "t", "access_token": "viejo", "refresh_token": "r-viejo"})
    db.commit()
    cfg = config_contable(db, fila)
    cfg["_al_renovar"]({"access_token": "nuevo", "refresh_token": "r-nuevo"})
    db.expire_all()
    leida = config_de_conexion(db, fila)
    assert leida["refresh_token"] == "r-nuevo" and leida["access_token"] == "nuevo" and leida["tenant_id"] == "t"
    assert "r-nuevo" not in (fila.config or ""), "los tokens no van en claro en la fila"
