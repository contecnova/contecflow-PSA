"""PENDIENTE 84 (17-12-2026): lo que salió al escribir el manual.

Grupos de Entra elegidos de una lista, «Explicar acceso» preguntado por un permiso, entornos de CI con una sola clave,
la misma persona no se inscribe dos veces en un curso abierto y las condiciones de una automatización ofrecen sus
valores.
"""
from __future__ import annotations

import json
import urllib.error

import pytest

from app.core.capacidades import CAPACIDADES
from app.core.config import settings
from app.models.service_desk.cmdb import ConfigurationItem, entorno_de_ci
from app.models.user import User
from app.services.auth_service import entra_grupos
from tests.conftest import auth

TID = "11111111-2222-3333-4444-555555555555"
APP_ID = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
BASE = settings.MICROSOFT_OAUTH_BASE.rstrip("/")


def _proveedor(client, token, inquilino=TID, **extra):
    cuerpo = {"provider": "azure_ad", "name": "Microsoft", "oidc_client_id": APP_ID, "oidc_client_secret": "s3cr3t",
              "oidc_discovery_url": f"{BASE}/{inquilino}/v2.0/.well-known/openid-configuration",
              "is_active": True, "organization_id": "1", **extra}
    r = client.post("/api/v1/enterprise/sso", headers=auth(token), json=cuerpo)
    assert r.status_code in (200, 201), r.text
    return r.json()["data"]["id"]


class _Respuesta:
    def __init__(self, cuerpo): self.cuerpo = json.dumps(cuerpo).encode()
    def __enter__(self): return self
    def __exit__(self, *a): return False
    def read(self): return self.cuerpo


@pytest.fixture
def graph(monkeypatch):
    """Microsoft simulado: token de aplicación y dos páginas de grupos."""
    pedidas = []
    pagina2 = f"{settings.MICROSOFT_GRAPH_BASE}/v1.0/groups?$skiptoken=x"

    def abrir(req, timeout=None):
        pedidas.append(req)
        if req.full_url.endswith("/oauth2/v2.0/token"):
            return _Respuesta({"access_token": "tok"})
        if req.full_url == pagina2:
            return _Respuesta({"value": [{"id": "g-2", "displayName": "contabilidad"}]})
        return _Respuesta({"value": [{"id": "g-1", "displayName": "Planta Norte"}], "@odata.nextLink": pagina2})
    monkeypatch.setattr(entra_grupos, "abrir", abrir)
    return pedidas


def test_los_grupos_de_entra_se_eligen_por_su_nombre(client, admin_token, db, graph):
    cid = _proveedor(client, admin_token)
    r = client.get(f"/api/v1/enterprise/sso/{cid}/groups", headers=auth(admin_token))
    assert r.status_code == 200, r.text
    assert r.json()["data"] == {"items": [{"id": "g-2", "name": "contabilidad"}, {"id": "g-1", "name": "Planta Norte"}],
                                "truncated": False}
    token, *grupos = graph
    assert token.full_url == f"{BASE}/{TID}/oauth2/v2.0/token" and b"client_credentials" in token.data
    assert b"client_secret=s3cr3t" in token.data and "id%2CdisplayName" in grupos[0].full_url
    assert grupos[0].headers["Authorization"] == "Bearer tok"


def test_en_un_proveedor_multiinquilino_se_preguntan_al_inquilino_admitido(client, admin_token, db, graph):
    cid = _proveedor(client, admin_token, inquilino="organizations", entra_tenant_ids=TID)
    assert client.get(f"/api/v1/enterprise/sso/{cid}/groups", headers=auth(admin_token)).status_code == 200
    assert graph[0].full_url == f"{BASE}/{TID}/oauth2/v2.0/token"


def test_sin_permiso_en_entra_lo_dice_y_sin_inquilino_no_pregunta(client, admin_token, db, monkeypatch):
    def prohibido(req, timeout=None):
        if req.full_url.endswith("/token"):
            return _Respuesta({"access_token": "tok"})
        raise urllib.error.HTTPError(req.full_url, 403, "Forbidden", {}, None)
    monkeypatch.setattr(entra_grupos, "abrir", prohibido)
    cid = _proveedor(client, admin_token)
    r = client.get(f"/api/v1/enterprise/sso/{cid}/groups", headers=auth(admin_token))
    assert r.status_code == 409 and r.json()["code"] == "sso_grupos_sin_permiso"
    comun = _proveedor(client, admin_token, inquilino="common", is_active=False)
    r = client.get(f"/api/v1/enterprise/sso/{comun}/groups", headers=auth(admin_token))
    assert r.status_code == 409 and r.json()["code"] == "sso_grupos_sin_configurar"


def test_los_grupos_solo_los_ve_quien_administra_la_empresa(client, admin_token, dev_token, db, graph):
    cid = _proveedor(client, admin_token)
    assert client.get(f"/api/v1/enterprise/sso/{cid}/groups", headers=auth(dev_token)).status_code == 403
    assert client.get("/api/v1/enterprise/sso/no-existe/groups", headers=auth(admin_token)).status_code == 404


# ── Explicar acceso por permiso ──────────────────────────────────────────────

def test_explicar_acceso_se_pregunta_por_un_permiso(client, db, admin_token):
    permisos = client.get("/api/v1/grc/access-explainer/permissions", headers=auth(admin_token)).json()["data"]
    assert permisos == list(CAPACIDADES)
    dev = db.query(User).filter(User.username == "dev_test").first()
    admin = db.query(User).filter(User.username == "admin").first()

    def explicar(usuario, permiso):
        r = client.get("/api/v1/grc/access-explainer", headers=auth(admin_token),
                       params={"user_id": usuario.id, "permission": permiso})
        assert r.status_code == 200, r.text
        return r.json()["data"]
    no = explicar(dev, "org.administrar")
    assert no["verdict"] == "deny" and no["decided_by"] == "role" and no["permission"] == "org.administrar"
    assert explicar(admin, "org.administrar")["verdict"] in ("allow", "unknown")
    r = client.get("/api/v1/grc/access-explainer", headers=auth(admin_token), params={"user_id": dev.id, "permission": "no.existe"})
    assert r.status_code == 404
    r = client.get("/api/v1/grc/access-explainer", headers=auth(admin_token), params={"user_id": dev.id})
    assert r.status_code == 422


# ── Entornos de CI ───────────────────────────────────────────────────────────

@pytest.mark.parametrize("escrito,clave", [("Production", "production"), ("PRO", "production"), ("pre", "staging"),
                                            ("UAT", "staging"), ("QA", "test"), ("dev", "development"),
                                            ("disaster-recovery", "dr"), ("Laboratorio", "Laboratorio"), ("", None)])
def test_el_entorno_de_un_ci_se_guarda_con_una_sola_clave(escrito, clave):
    assert entorno_de_ci(escrito) == clave
    assert ConfigurationItem(environment=escrito).environment == clave


# ── Formación ────────────────────────────────────────────────────────────────

def test_no_se_inscribe_dos_veces_en_un_curso_sin_terminar(client, db, admin_token):
    curso = client.post("/api/v1/training/courses", headers=auth(admin_token), json={"title": "Prevención 2027"}).json()["data"]["id"]
    persona = db.query(User).filter(User.username == "dev_test").first().id
    alta = {"course_id": curso, "user_id": persona}
    primera = client.post("/api/v1/training/enrollments", headers=auth(admin_token), json=alta)
    assert primera.status_code == 201, primera.text
    otra = client.post("/api/v1/training/enrollments", headers=auth(admin_token), json=alta)
    assert otra.status_code == 409 and otra.json()["code"] == "formacion_ya_inscrita"
    client.patch(f"/api/v1/training/enrollments/{primera.json()['data']['id']}", headers=auth(admin_token),
                 json={**alta, "status": "completed"})
    assert client.post("/api/v1/training/enrollments", headers=auth(admin_token), json=alta).status_code == 201


# ── Automatizaciones ─────────────────────────────────────────────────────────

def test_las_condiciones_ofrecen_los_valores_de_cada_campo(client, admin_token):
    from app.models.service_desk._enums import TicketPriority
    from app.models.task import TaskStatus
    from app.services.automations_service.catalogo import CATALOGO_DISPARADORES, catalogo
    disparadores = {d["type"]: d for d in catalogo()["triggers"]}
    assert set(disparadores) == set(CATALOGO_DISPARADORES)
    for tipo, d in disparadores.items():
        assert set(d["values"]) <= set(d["fields"]), tipo           # solo campos que el disparador tiene
    tarea = next(d for d in disparadores.values() if d["category"] == "tasks" and "status" in d["fields"])
    assert tarea["values"]["status"] == [s.value for s in TaskStatus]
    ticket = next(d for d in disparadores.values() if d["category"] == "service_desk" and "priority" in d["fields"])
    assert ticket["values"]["priority"] == [p.value for p in TicketPriority]
