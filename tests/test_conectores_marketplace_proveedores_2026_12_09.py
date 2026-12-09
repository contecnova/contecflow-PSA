"""PENDIENTE 42 (segunda parte, 09-12-2026): los 7 conectores del marketplace, contra dobles HTTP.

Sin red ni credenciales reales (la prueba con credenciales reales es el punto 47). Por conector:
autenticación según su API oficial, paginación, traducción a `Registro`, renovación de tokens y
errores con código. Y el cliente común: reintentos, `Retry-After` y códigos de error.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from datetime import date
from urllib.parse import quote

import pytest

from app.services.conectores_marketplace.base import Contexto, ErrorDeConector
from app.services.conectores_marketplace.proveedores import SLUGS, modulo
from tests.conectores_dobles import Doble, Resp

HOY = date(2026, 12, 9)


def _ctx(config: dict, rutas: list, **kw) -> tuple:
    guardado: list = []
    http = Doble(rutas)
    ctx = Contexto(config=dict(config), http=http, guardar=guardado.append, max_paginas=kw.get("max_paginas", 5),
                   tam_pagina=kw.get("tam_pagina", 2), hoy=HOY)
    return ctx, http, guardado


# ── Cliente común ───────────────────────────────────────────────────────────

def test_reintenta_429_respetando_retry_after_con_tope():
    http = Doble([("GET", "x", [Resp(429, {}, {"Retry-After": "120"}), Resp(503, {}), Resp(200, {"ok": 1})])],
                 espera_maxima=7)
    assert http.get("https://api.example.com/x") == {"ok": 1}
    assert http.esperas == [7.0, 2.0]          # Retry-After 120 recortado a 7; luego exponencial (2**1)
    assert http.llamadas == 3


def test_errores_con_codigo_y_sin_reintentar_los_4xx():
    http = Doble([("GET", "/a$", Resp(401, {"error_description": "token caducado"})),
                  ("GET", "/b$", Resp(503, {}))], reintentos=1)
    with pytest.raises(ErrorDeConector) as e:
        http.get("https://api.example.com/a")
    assert (e.value.codigo, e.value.estado_http) == ("AUTH_FAILED", 401) and "token caducado" in e.value.mensaje
    assert http.llamadas == 1
    with pytest.raises(ErrorDeConector) as e:
        http.get("https://api.example.com/b")
    assert e.value.codigo == "SERVER_ERROR" and http.llamadas == 3   # 1 + 1 reintento


def test_reintenta_fallos_de_red():
    import httpx
    estado = {"n": 0}

    def cae(m, u, kw):
        estado["n"] += 1
        if estado["n"] == 1:
            raise httpx.ConnectError("caído")
        return Resp(200, {"v": 1})
    http = Doble([("GET", "x", cae)])
    assert http.get("https://api.example.com/x") == {"v": 1}


def test_todos_los_slugs_tienen_modulo_completo():
    for slug in SLUGS:
        m = modulo(slug)
        assert m.CAMPOS and m.ENTIDADES and callable(m.probar) and callable(m.leer)
        assert any(c.secreto for c in m.CAMPOS), slug        # alguna credencial va cifrada


# ── BambooHR ─────────────────────────────────────────────────────────────────

def test_bamboohr_lee_personas_y_ausencias_con_basic():
    directorio = {"employees": [{"id": "7", "displayName": "Ana Ruiz", "workEmail": "ana@ej.com", "jobTitle": "PM",
                                 "department": "Ops"}]}
    ausencias = [{"id": "90", "employeeId": "7", "name": "Ana Ruiz", "status": {"status": "approved"},
                  "start": "2026-12-20", "end": "2026-12-24", "type": {"name": "Vacation"},
                  "amount": {"unit": "days", "amount": "3"}}]
    ctx, http, _ = _ctx({"subdominio": "acme", "api_key": "k1"}, [
        ("GET", r"/acme/v1/employees/directory$", Resp(200, directorio)),
        ("GET", r"/acme/v1/time_off/requests/$", Resp(200, ausencias)),
        ("GET", r"/acme/v1/meta/fields$", Resp(200, [])),
    ])
    assert modulo("bamboohr").probar(ctx)["personas"] == 1
    personas = list(modulo("bamboohr").leer(ctx, "persona"))
    aus = list(modulo("bamboohr").leer(ctx, "ausencia"))
    assert personas[0].correo == "ana@ej.com" and personas[0].nombre == "Ana Ruiz"
    assert aus[0].correo == "ana@ej.com" and aus[0].inicio == date(2026, 12, 20) and aus[0].datos["cantidad"] == 3.0
    _, url, kw = http.llamadas_a("time_off")[0]
    assert kw["auth"] == ("k1", "x") and kw["params"]["status"] == "approved"
    assert kw["params"]["start"] == "2026-09-10"                 # hoy - CONECTOR_DIAS_ATRAS (90)
    assert len(http.llamadas_a("directory")) == 1               # el directorio se lee una vez


# ── Greenhouse ───────────────────────────────────────────────────────────────

def test_greenhouse_pagina_por_link_y_no_sigue_otro_origen():
    from app.core.config import settings
    base = settings.CONECTOR_GREENHOUSE_API_BASE
    p1 = [{"id": 1, "first_name": "Luis", "last_name": "Gil", "email_addresses": [{"value": "luis@x.com"}],
           "applications": [{"status": "active", "jobs": [{"name": "Dev"}]}], "created_at": "2026-11-01T10:00:00Z"}]
    p2 = [{"id": 2, "first_name": "Eva", "last_name": "", "email_addresses": [], "applications": []}]
    ctx, http, _ = _ctx({"api_key": "gh"}, [
        ("GET", r"/candidates\?page=2", Resp(200, p2, {"Link": '<https://malo.example/candidates?page=3>; rel="next"'})),
        ("GET", r"/candidates$", Resp(200, p1, {"Link": f'<{base}/candidates?page=2>; rel="next"'})),
    ])
    cand = list(modulo("greenhouse").leer(ctx, "candidato"))
    assert [c.id_externo for c in cand] == ["1", "2"]
    assert cand[0].correo == "luis@x.com" and cand[0].datos["vacantes"] == ["Dev"] and cand[1].correo is None
    assert not http.llamadas_a("malo.example")                  # la cabecera Link no decide adónde va la clave
    assert http.hechas[0][2]["auth"] == ("gh", "")


# ── Azure DevOps ─────────────────────────────────────────────────────────────

def test_azure_devops_wiql_por_lotes_y_repos():
    ctx, http, _ = _ctx({"organizacion": "contoso", "proyecto": "Web App", "pat": "p4t"}, [
        ("POST", r"/contoso/Web%20App/_apis/wit/wiql$", Resp(200, {"workItems": [{"id": 5}, {"id": 6}]})),
        ("POST", r"/_apis/wit/workitemsbatch$", Resp(200, {"value": [
            {"id": 5, "fields": {"System.Title": "Login", "System.State": "Active", "System.WorkItemType": "Bug",
                                 "System.AssignedTo": {"uniqueName": "ana@ej.com"}}}]})),
        ("GET", r"/_apis/git/repositories$", Resp(200, {"value": [{"id": "r1", "name": "web",
                                                                   "defaultBranch": "refs/heads/main"}]})),
        ("GET", r"/_apis/projects/Web%20App$", Resp(200, {"name": "Web App"})),
    ])
    assert modulo("azure_devops").probar(ctx)["proyecto"] == "Web App"
    wi = list(modulo("azure_devops").leer(ctx, "work_item"))
    assert wi[0].codigo == "#5" and wi[0].correo == "ana@ej.com" and wi[0].estado == "Active"
    _, _, kw = http.llamadas_a("workitemsbatch")[0]
    assert kw["json"]["ids"] == [5, 6] and kw["auth"] == ("", "p4t") and kw["params"]["api-version"]
    assert "@Today - 90" in http.llamadas_a("wiql")[0][2]["json"]["query"]
    repos = list(modulo("azure_devops").leer(ctx, "repositorio"))
    assert repos[0].nombre == "web" and repos[0].estado == "main"


# ── Workday ──────────────────────────────────────────────────────────────────

def test_workday_renueva_token_guarda_el_rotado_y_reintenta_tras_401():
    tokens = iter(["t1", "t2"])

    def token(m, u, kw):
        return Resp(200, {"access_token": next(tokens), "expires_in": 3600, "refresh_token": "rt-nuevo"})
    trabajadores = [Resp(401, {"error": "invalid_token"}),
                    Resp(200, {"total": 1, "data": [{"id": "w1", "descriptor": "Ana Ruiz",
                                                     "primaryWorkEmail": "ana@ej.com", "businessTitle": "PM"}]})]
    ctx, http, guardado = _ctx({"host": "https://wd2-impl-services1.workday.com", "tenant": "acme",
                                "client_id": "cid", "client_secret": "cs", "refresh_token": "rt"}, [
        ("POST", r"/ccx/oauth2/acme/token$", token),
        ("GET", r"/ccx/api/v1/acme/workers$", trabajadores),
        ("GET", r"/workers/w1/timeOffDetails$", Resp(200, {"data": [
            {"date": "2026-12-22", "quantity": 8, "unit": {"descriptor": "Hours"},
             "timeOffType": {"descriptor": "Vacaciones"}, "status": {"descriptor": "Approved"}}]})),
    ])
    personas = list(modulo("workday").leer(ctx, "persona"))
    assert personas[0].correo == "ana@ej.com"
    assert [g["access_token"] for g in guardado] == ["t1", "t2"]           # 401 -> renovado una vez
    assert guardado[-1]["refresh_token"] == "rt-nuevo"                      # rotado: se guarda
    _, _, kw = http.llamadas_a("oauth2")[0]
    assert kw["auth"] == ("cid", "cs") and kw["data"]["grant_type"] == "refresh_token"
    aus = list(modulo("workday").leer(ctx, "ausencia"))
    assert aus[0].inicio == date(2026, 12, 22) and aus[0].datos["tipo"] == "Vacaciones"
    assert aus[0].correo == "ana@ej.com"
    assert http.llamadas_a("timeOffDetails")[0][2]["headers"]["Authorization"] == "Bearer t2"


def test_workday_usa_el_token_guardado_vigente():
    ctx, http, guardado = _ctx({"host": "https://wd.example.com", "tenant": "t", "client_id": "c",
                                "client_secret": "s", "refresh_token": "r", "access_token": "vivo",
                                "token_caduca_en": time.time() + 3000},
                               [("GET", r"/workers$", Resp(200, {"total": 3, "data": []}))])
    assert modulo("workday").probar(ctx)["personas"] == 3
    assert not http.llamadas_a("oauth2") and not guardado


# ── SAP S/4HANA ─────────────────────────────────────────────────────────────

def test_sap_basica_odata_pagina_por_skip():
    p1 = {"d": {"results": [{"Customer": "1000", "CustomerName": "ACME", "VATRegistration": "ESB1"},
                            {"Customer": "1001", "CustomerName": "Beta", "DeletionIndicator": True}]}}
    p2 = {"d": {"results": [{"Customer": "1002", "CustomerFullName": "Gamma SL", "TaxNumber1": "B2"}]}}

    def clientes(m, u, kw):
        return Resp(200, p2 if kw["params"]["$skip"] == 2 else p1)
    ctx, http, _ = _ctx({"base_url": "https://my1.s4hana.ondemand.com", "usuario": "COMM", "contrasena": "pw",
                         "sap_client": "100"}, [("GET", "A_Customer$", clientes)])
    cl = list(modulo("sap_s4").leer(ctx, "cliente"))
    assert [(c.codigo, c.nombre, c.nif, c.estado) for c in cl] == [
        ("1000", "ACME", "ESB1", "activo"), ("1001", "Beta", None, "borrado"), ("1002", "Gamma SL", "B2", "activo")]
    _, _, kw = http.hechas[0]
    assert kw["auth"] == ("COMM", "pw") and kw["params"]["sap-client"] == "100" and kw["params"]["$format"] == "json"


def test_sap_oauth2_credenciales_de_cliente_y_asientos_en_la_ventana():
    ctx, http, guardado = _ctx({"base_url": "https://s4.example.com", "autenticacion": "oauth2",
                                "token_url": "https://auth.example.com/oauth/token", "client_id": "c",
                                "client_secret": "s"}, [
        ("POST", "oauth/token$", Resp(200, {"access_token": "sap-t", "expires_in": 600})),
        ("GET", "A_JournalEntryItemBasic$", Resp(200, {"d": {"results": [
            {"CompanyCode": "1010", "FiscalYear": "2026", "AccountingDocument": "100000001", "LedgerGLLineItem": "1",
             "PostingDate": "/Date(1765238400000)/", "AmountInCompanyCodeCurrency": "150.50",
             "CompanyCodeCurrency": "EUR", "GLAccount": "700000"}]}})),
    ])
    a = list(modulo("sap_s4").leer(ctx, "asiento"))
    assert a[0].id_externo == "1010/2026/100000001/1" and a[0].importe == 150.5 and a[0].inicio == date(2025, 12, 9)
    _, _, kw = http.llamadas_a("A_JournalEntryItemBasic")[0]
    assert kw["headers"]["Authorization"] == "Bearer sap-t"
    assert kw["params"]["$filter"] == "PostingDate ge datetime'2026-09-10T00:00:00'"
    assert http.llamadas_a("oauth/token")[0][2]["data"] == {"grant_type": "client_credentials"}
    assert guardado and guardado[0]["access_token"] == "sap-t"


# ── NetSuite ────────────────────────────────────────────────────────────────

def _firma_rfc5849(metodo, url, params, consumer_secret, token_secret) -> str:
    """Firma OAuth 1.0a escrita aquí aparte (RFC 5849 §3.4), con HMAC-SHA256 como pide NetSuite."""
    pe = lambda v: quote(str(v), safe="~")  # noqa: E731
    pares = sorted((pe(k), pe(v)) for k, v in params)
    base = f"{metodo}&{pe(url)}&{pe('&'.join(f'{k}={v}' for k, v in pares))}"
    clave = f"{pe(consumer_secret)}&{pe(token_secret)}"
    return base64.b64encode(hmac.new(clave.encode(), base.encode(), hashlib.sha256).digest()).decode()


def test_netsuite_tba_firma_la_query_y_pagina_suiteql():
    respuestas = [Resp(200, {"items": [{"id": "1", "entityid": "C-1", "companyname": "ACME", "vatregnumber": "ES1",
                                        "isinactive": "F"}], "hasMore": True}),
                  Resp(200, {"items": [{"id": "2", "entityid": "C-2", "isinactive": "T"}], "hasMore": False})]
    cfg = {"cuenta": "1234567_SB1", "consumer_key": "ck", "consumer_secret": "cs", "token_id": "tk",
           "token_secret": "ts"}
    ctx, http, _ = _ctx(cfg, [("POST", r"suiteql$", respuestas)])
    cl = list(modulo("netsuite").leer(ctx, "cliente"))
    assert [(c.codigo, c.nombre, c.estado) for c in cl] == [("C-1", "ACME", "activo"), ("C-2", "C-2", "inactivo")]
    metodo, url, kw = http.hechas[1]
    assert url == "https://1234567-sb1.suitetalk.api.netsuite.com/services/rest/query/v1/suiteql"
    assert kw["params"] == {"limit": 2, "offset": 2} and kw["headers"]["Prefer"] == "transient"
    cab = kw["headers"]["Authorization"]
    assert cab.startswith('OAuth realm="1234567_SB1"') and 'oauth_signature_method="HMAC-SHA256"' in cab
    campos = dict(p.split("=", 1) for p in cab[len("OAuth "):].split(", "))
    oauth_p = {k: __import__("urllib.parse").parse.unquote(v.strip('"')) for k, v in campos.items()
               if k.startswith("oauth_") and k != "oauth_signature"}
    esperada = _firma_rfc5849("POST", url, list(oauth_p.items()) + [("limit", 2), ("offset", 2)], "cs", "ts")
    assert __import__("urllib.parse").parse.unquote(campos["oauth_signature"].strip('"')) == esperada


def test_netsuite_oauth2_renueva_con_refresh_token():
    ctx, http, guardado = _ctx({"cuenta": "TSTDRV1", "autenticacion": "oauth2", "client_id": "c",
                                "client_secret": "s", "refresh_token": "r"}, [
        ("POST", r"/auth/oauth2/v1/token$", Resp(200, {"access_token": "ns-t", "expires_in": 3600,
                                                       "refresh_token": "r2"})),
        ("POST", r"suiteql$", Resp(200, {"items": [{"id": "1"}], "hasMore": False})),
    ])
    assert modulo("netsuite").probar(ctx)["ok"]
    assert http.llamadas_a("suiteql")[0][2]["headers"]["Authorization"] == "Bearer ns-t"
    assert guardado[0]["refresh_token"] == "r2"


# ── Google Workspace ────────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def cuenta_de_servicio():
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    clave = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pem = clave.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                              serialization.NoEncryption()).decode()
    return json.dumps({"client_email": "sa@proj.iam.gserviceaccount.com", "private_key": pem,
                       "token_uri": "https://oauth2.googleapis.com/token"}), clave.public_key()


def test_google_workspace_jwt_delegado_y_paginacion(cuenta_de_servicio):
    import jwt
    sa_json, publica = cuenta_de_servicio
    ctx, http, guardado = _ctx({"service_account_json": sa_json, "admin_email": "admin@ej.com"}, [
        ("POST", r"oauth2.googleapis.com/token$", Resp(200, {"access_token": "g-t", "expires_in": 3600})),
        ("GET", r"/users$", [Resp(200, {"users": [{"id": "u1", "primaryEmail": "ana@ej.com",
                                                    "name": {"fullName": "Ana Ruiz"}}], "nextPageToken": "p2"}),
                             Resp(200, {"users": [{"id": "u2", "primaryEmail": "luis@ej.com", "suspended": True,
                                                   "name": {"fullName": "Luis"}}]})]),
        ("GET", r"/calendars/admin@ej.com/events$", Resp(200, {"items": [
            {"id": "e1", "summary": "Kick-off", "start": {"dateTime": "2026-12-10T09:00:00+01:00"},
             "end": {"dateTime": "2026-12-10T10:00:00+01:00"}, "status": "confirmed"}]})),
        ("GET", r"/drive/v3/files$", Resp(200, {"files": [{"id": "f1", "name": "Plan.docx",
                                                           "mimeType": "application/vnd.google-apps.document",
                                                           "modifiedTime": "2026-12-01T08:00:00Z"}]})),
    ])
    us = list(modulo("google_workspace").leer(ctx, "usuario"))
    assert [(u.correo, u.estado) for u in us] == [("ana@ej.com", "activo"), ("luis@ej.com", "suspendido")]
    asercion = http.llamadas_a("oauth2.googleapis.com")[0][2]["data"]["assertion"]
    datos = jwt.decode(asercion, publica, algorithms=["RS256"], audience="https://oauth2.googleapis.com/token")
    assert datos["sub"] == "admin@ej.com" and "drive.metadata.readonly" in datos["scope"]
    assert "gmail" not in datos["scope"]                                 # solo lectura y solo lo necesario
    assert len(http.llamadas_a("oauth2.googleapis.com")) == 1             # el token se reutiliza
    assert http.llamadas_a("/users$")[1][2]["params"]["pageToken"] == "p2"
    ev = list(modulo("google_workspace").leer(ctx, "evento"))
    assert ev[0].inicio == date(2026, 12, 10) and ev[0].nombre == "Kick-off"
    ar = list(modulo("google_workspace").leer(ctx, "archivo"))
    assert ar[0].estado == "application/vnd.google-apps.document"
    assert "files(id,name" in http.llamadas_a("/files$")[0][2]["params"]["fields"]
    assert guardado[0]["access_token"] == "g-t"


def test_google_workspace_clave_ilegible_da_codigo():
    ctx, _, _ = _ctx({"service_account_json": "{no es json", "admin_email": "a@b.com"}, [])
    with pytest.raises(ErrorDeConector) as e:
        modulo("google_workspace").probar(ctx)
    assert e.value.codigo == "BAD_CREDENTIALS"


def test_falta_un_campo_obligatorio_da_codigo():
    ctx, _, _ = _ctx({}, [])
    with pytest.raises(ErrorDeConector) as e:
        modulo("bamboohr").probar(ctx)
    assert e.value.codigo == "BAD_CREDENTIALS"
