"""PENDIENTE 106 y 108 (22-12-2026): rutas con `sesion_de_sistema` y proyectos del usuario del portal.

106. Cada uso de `sesion_de_sistema(` en `app/api` tiene su fila en docs/seguridad/rutas_con_sesion_de_sistema.md
(cómo se resuelve la empresa y por qué es seguro); una ruta nueva sin fila, o una fila sin uso, rompe el vigilante.
Además, acceso cruzado en las rutas de más riesgo: la credencial de la empresa A con un id de la B no llega a nada.
Las de Git (`test_git_por_empresa_2026_11`) y Jira (`test_auditoria_2026_11_seguridad_2::test_14`) ya lo prueban.

108. `client_user_projects` lleva la empresa: alta y edición con un proyecto de otra empresa se rechazan, las filas
llevan la empresa del usuario del portal y la migración 383 sube y baja en SQLite.
"""
from __future__ import annotations

import ast
import hashlib
import hmac
import importlib.util
import re
from pathlib import Path

import pytest

from app.core import timeutil
from tests.conftest import auth
from tests.test_auditorias_f2 import _plantilla_publicada, _preparar
from tests.test_auditorias_f5 import _auditor, _auditoria, _enlace, _org
from tests.test_certificaciones import (
    _otra_empresa,
    _programa,
    _usuario,
    contenido,  # noqa: F401 - fixture del contenido de certificaciones
)

pytestmark = pytest.mark.usefixtures("reloj_fijo")

RAIZ = Path(__file__).resolve().parents[1]
API = RAIZ / "app" / "api"
V1 = API / "v1"
DOC = RAIZ / "docs" / "seguridad" / "rutas_con_sesion_de_sistema.md"
FILA = re.compile(r"^\| \d+ \| `([^`]+)` \| `([A-Z]+ [^`]+)` \| (.+?) \| (.+?) \| (.+?) \|\s*$")
ORG_B = "org-cert-b"


# ── 106: inventario estático ─────────────────────────────────────────────────

def _es_sesion_de_sistema(nodo) -> bool:
    if not isinstance(nodo, ast.Call):
        return False
    f = nodo.func
    return (isinstance(f, ast.Name) and f.id == "sesion_de_sistema") or (
        isinstance(f, ast.Attribute) and f.attr == "sesion_de_sistema")


def _usa_nombre(funcion, nombre: str) -> bool:
    return any(isinstance(n, ast.Name) and n.id == nombre for n in ast.walk(funcion.args))


def _claves_del_fichero(ruta: Path) -> list[str]:
    """`fichero::función` de cada uso. Si la sesión se guarda en una variable del módulo, cuenta cada ruta
    (función con decorador) que la usa en sus parámetros."""
    arbol = ast.parse(ruta.read_text(encoding="utf-8"))
    base = ruta.relative_to(V1 if V1 in ruta.parents else API).as_posix()
    funciones = [n for n in ast.walk(arbol) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
    claves = []
    for f in funciones:
        if any(_es_sesion_de_sistema(n) for n in ast.walk(f.args)) or any(
                _es_sesion_de_sistema(n) for s in f.body for n in ast.walk(s)):
            claves.append(f"{base}::{f.name}")
    for nodo in arbol.body:
        if isinstance(nodo, ast.Assign) and _es_sesion_de_sistema(nodo.value):
            for objetivo in (t.id for t in nodo.targets if isinstance(t, ast.Name)):
                claves += [f"{base}::{f.name}" for f in funciones if f.decorator_list and _usa_nombre(f, objetivo)]
    return claves


def _usos() -> list[str]:
    claves = []
    for ruta in sorted(API.rglob("*.py")):
        if "sesion_de_sistema(" in ruta.read_text(encoding="utf-8"):
            claves += _claves_del_fichero(ruta)
    return claves


def _filas() -> dict:
    filas = {}
    for linea in DOC.read_text(encoding="utf-8").splitlines():
        m = FILA.match(linea)
        if m:
            assert m.group(1) not in filas, f"fila repetida: {m.group(1)}"
            filas[m.group(1)] = m.groups()[1:]
    return filas


def test_cada_uso_en_app_api_tiene_su_fila_y_no_sobran_filas():
    usos, filas = _usos(), _filas()
    assert usos, "el vigilante no encuentra ningún uso: se ha roto la búsqueda"
    assert len(usos) == len(set(usos)), "dos usos en la misma función: una fila por uso no basta"
    sin_fila = sorted(set(usos) - set(filas))
    sobran = sorted(set(filas) - set(usos))
    assert not sin_fila, f"rutas con sesion_de_sistema sin fila en {DOC.name}: {sin_fila}"
    assert not sobran, f"filas de {DOC.name} sin uso (borrarlas): {sobran}"


def test_cada_fila_explica_la_empresa_y_por_que_es_segura():
    for clave, (_ruta, credencial, cambio, motivo) in _filas().items():
        assert len(credencial.strip()) >= 15, f"{clave}: falta cómo se resuelve la empresa"
        assert cambio.strip(), f"{clave}: falta qué se ha cambiado (o «Sin cambio»)"
        assert len(motivo.strip()) >= 20, f"{clave}: falta por qué es seguro"


def test_la_ruta_de_cada_fila_existe():
    from app.main import app
    montadas = {f"{m} {r.path}" for r in app.routes for m in (getattr(r, "methods", None) or ())}
    faltan = sorted(ruta for ruta, *_ in _filas().values() if ruta not in montadas)
    assert not faltan, f"rutas de la tabla que ya no existen: {faltan}"


# ── 106: acceso cruzado (credencial de A, id de B) ───────────────────────────

def _mover(db, modelo, ident, org):
    from app.db.session import sin_filtro_de_tenant
    with sin_filtro_de_tenant(db):
        fila = db.get(modelo, ident)
        fila.organization_id = org
        db.commit()


def _tipo_tambien_en_b(db, aid):
    """La auditoría apunta a su tipo por `(empresa, clave)`: para moverla, B necesita el mismo tipo."""
    from app.db.session import sin_filtro_de_tenant
    from app.models.auditorias import AudAuditoria, AudTipo
    with sin_filtro_de_tenant(db):
        tipo = db.get(AudAuditoria, aid).tipo
        origen = db.query(AudTipo).filter(AudTipo.clave == tipo).first()
        if db.query(AudTipo).filter(AudTipo.organization_id == ORG_B, AudTipo.clave == tipo).first() is None:
            db.add(AudTipo(organization_id=ORG_B, clave=tipo, familia=origen.familia, nombres=origen.nombres))
            db.commit()


def test_enlace_del_auditor_externo_no_alcanza_una_auditoria_de_otra_empresa(client, db, admin_token):
    from app.models.auditorias import AudAuditoria
    _preparar(db)
    pid, _ = _plantilla_publicada(client, admin_token, "aud_106_cruce")
    aid = _auditoria(client, admin_token, pid)
    token = _enlace(client, admin_token, _auditor(db, email="cruce-106@example.com").id, aid)["token"]
    base = f"/api/v1/auditorias/externo/{token}/auditorias/{aid}"
    assert client.get(base).status_code == 200
    _otra_empresa(db)
    _tipo_tambien_en_b(db, aid)
    _mover(db, AudAuditoria, aid, ORG_B)
    assert client.get(base).status_code == 404
    assert client.post(f"{base}/empezar", json={}).status_code == 404
    r = client.put(f"{base}/respuestas", json={"respuestas": [{"pregunta": "p", "valor": "ok"}]})
    assert r.status_code == 404


def test_acceso_del_auditor_de_certificaciones_con_auditor_de_otra_empresa_es_401(client, db, contenido):  # noqa: F811
    from app.models.certificaciones import CertAuditor
    from app.services.certificaciones import externos
    admin = _usuario(db, "admin-test-id")
    p = _programa(db, admin)
    a = externos.guardar_auditor(db, admin, {"nombre": "Auditor Cruce", "email": "cruce-106@cert.test",
                                             "independencia_declarada": True,
                                             "nda_firmado_el": timeutil.today().isoformat()})
    x = externos.conceder(db, admin, {"auditor_id": a["id"], "programa_id": p.id, "dias": 3})
    db.commit()
    assert client.get(f"/api/v1/certificaciones/auditor/{x['token']}").status_code == 200
    _otra_empresa(db)
    _mover(db, CertAuditor, a["id"], ORG_B)
    assert client.get(f"/api/v1/certificaciones/auditor/{x['token']}").status_code == 401
    assert client.get(f"/api/v1/certificaciones/auditor/{x['token']}/paquete").status_code == 401


def _firmado(secreto: bytes, cuerpo: bytes, entrega: str) -> dict:
    return {"X-Contecflow-Signature": "sha256=" + hmac.new(secreto, cuerpo, hashlib.sha256).hexdigest(),
            "X-Contecflow-Delivery": entrega, "Content-Type": "application/json"}


def test_webhook_de_la_empresa_b_firmado_con_el_secreto_de_la_a_es_401(client, db):
    from app.models.webhooks_entrantes import WebhookEntrante
    _otra_empresa(db)
    db.add(WebhookEntrante(id="wt-106-a", destino="flujo", name="A", slug="cruce-106-a", secret="secreto-a",
                           organization_id=_org(db)))
    db.add(WebhookEntrante(id="wt-106-b", destino="flujo", name="B", slug="cruce-106-b", secret="secreto-b",
                           organization_id=ORG_B))
    db.commit()
    cuerpo = b'{"x": 1}'
    url = "/api/v1/webhooks/fire/cruce-106-b"
    assert client.post(url, content=cuerpo, headers=_firmado(b"secreto-a", cuerpo, "106-1")).status_code == 401
    assert client.post(url, content=cuerpo, headers=_firmado(b"secreto-b", cuerpo, "106-2")).status_code == 200


def test_token_de_bi_embebido_de_a_no_sirve_para_la_empresa_b(client, db):
    from app.services.bi_embed_service import create_embed_token
    _otra_empresa(db)
    org_a = _org(db)
    token = create_embed_token(db, org_a, "admin-test-id", "default")["token"]
    url = "/api/v1/bi/embed/sdk-config"
    assert client.get(url, params={"org_id": org_a, "token": token}).status_code == 200
    assert client.get(url, params={"org_id": ORG_B, "token": token}).status_code == 401


def test_callback_oauth_no_guarda_tokens_en_una_integracion_de_otra_empresa(db):
    from app.services.collaboration.admin import guardar_tokens_de_oauth
    from tests.test_refresco_oauth_colaboracion import _integracion
    _, fila = _integracion(db, "cruce-106")
    _otra_empresa(db)
    assert guardar_tokens_de_oauth(db, fila.id, {"access_token": "robado"}, ORG_B) is None


def test_aviso_de_teams_sin_elementos_no_pasa_por_firmado(client, db):
    from tests.test_asistente_de_reuniones import _cfg
    _cfg(db, {"teams": {"enabled": True, "tenant_id": "t", "client_id": "c", "client_secret": "s"}})
    r = client.post(f"/api/v1/webhooks/meetings/teams/{_org(db)}", json={"value": []})
    assert r.status_code == 403 and r.json()["code"] == "reuniones_firma_no_valida"


# ── 108: proyectos del usuario del portal, siempre de su empresa ─────────────

def _proyecto_de_b(db) -> str:
    from app.db.session import sin_filtro_de_tenant
    from app.models.project import Project, ProjectStatus, ProjectType
    b = _otra_empresa(db)
    with sin_filtro_de_tenant(db):
        if db.get(Project, "proyecto-106-b") is None:
            db.add(Project(id="proyecto-106-b", organization_id=ORG_B, code="P106B", name="Proyecto de B",
                           project_type=ProjectType.consulting, status=ProjectStatus.active, pm_id=b.id,
                           created_by=b.id))
            db.commit()
    return "proyecto-106-b"


def _proyecto_de_a(client, admin_token, code="P106A") -> str:
    r = client.post("/api/v1/projects", headers=auth(admin_token), json={
        "name": f"Proyecto {code}", "code": code, "description": "x", "status": "active",
        "billing_type": "time_material", "is_billable": True})
    assert r.status_code in (200, 201), r.text
    return r.json()["data"]["id"]


def _enlaces(db, client_user_id):
    import sqlalchemy as sa

    from app.models.client_portal import client_user_projects as cup
    return db.execute(sa.select(cup.c.project_id, cup.c.organization_id)
                      .where(cup.c.client_user_id == client_user_id)).all()


def test_alta_del_portal_con_un_proyecto_de_otra_empresa_se_rechaza(client, db, admin_token):
    from app.models.client_portal import ClientUser
    ajeno = _proyecto_de_b(db)
    propio = _proyecto_de_a(client, admin_token)
    r = client.post("/api/v1/portal/clients", headers=auth(admin_token), json={
        "project_ids": [propio, ajeno], "full_name": "Cliente Cruce", "email": "cruce-108@cliente.example.com"})
    assert r.status_code == 400 and r.json()["code"] == "proyecto_no_encontrado", r.text
    assert db.query(ClientUser).filter(ClientUser.email == "cruce-108@cliente.example.com").first() is None


def test_edicion_con_un_proyecto_de_otra_empresa_se_rechaza_y_las_filas_llevan_la_empresa(client, db, admin_token):
    from app.models.client_portal import ClientUser
    ajeno = _proyecto_de_b(db)
    propio = _proyecto_de_a(client, admin_token, "P108A")
    r = client.post("/api/v1/portal/clients", headers=auth(admin_token), json={
        "project_ids": [propio], "full_name": "Cliente Bueno", "email": "bueno-108@cliente.example.com"})
    assert r.status_code in (200, 201), r.text
    cliente = db.query(ClientUser).filter(ClientUser.email == "bueno-108@cliente.example.com").one()
    assert _enlaces(db, cliente.id) == [(propio, cliente.organization_id)]
    r = client.patch(f"/api/v1/portal/clients/{cliente.id}", headers=auth(admin_token),
                     json={"project_ids": [propio, ajeno]})
    assert r.status_code == 404 and r.json()["code"] == "proyecto_no_encontrado", r.text
    db.expire_all()
    assert _enlaces(db, cliente.id) == [(propio, cliente.organization_id)], "un rechazo no toca los enlaces"


def _m383():
    ruta = next((RAIZ / "alembic" / "versions").glob("383_*.py"))
    spec = importlib.util.spec_from_file_location("m383", ruta)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m, ruta.read_text(encoding="utf-8")


def test_migracion_383_encadenada_con_bajada_e_indice_sin_bloqueo():
    m, texto = _m383()
    assert m.revision.startswith("383_") and m.down_revision and callable(m.downgrade)
    assert "postgresql_concurrently=True" in texto and "autocommit_block" in texto
    assert "ENABLE ROW LEVEL SECURITY" in texto and "DISABLE ROW LEVEL SECURITY" in texto


def test_migracion_383_sube_y_baja_en_sqlite():
    import sqlalchemy as sa
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    m, _ = _m383()
    motor = sa.create_engine("sqlite://")
    with motor.begin() as conn:
        md = sa.MetaData()
        sa.Table("organizations", md, sa.Column("id", sa.String(36), primary_key=True))
        sa.Table("projects", md, sa.Column("id", sa.String(36), primary_key=True),
                 sa.Column("organization_id", sa.String(36)))
        sa.Table("client_users", md, sa.Column("id", sa.String(36), primary_key=True),
                 sa.Column("organization_id", sa.String(36)))
        sa.Table("client_user_projects", md, sa.Column("client_user_id", sa.String(36), primary_key=True),
                 sa.Column("project_id", sa.String(36), primary_key=True))
        md.create_all(conn)
        for sql in ("INSERT INTO organizations VALUES ('o1'), ('o2')",
                    "INSERT INTO projects VALUES ('p1', 'o1'), ('p2', 'o2')",
                    "INSERT INTO client_users VALUES ('c1', 'o1')",
                    "INSERT INTO client_user_projects VALUES ('c1', 'p1'), ('c1', 'p2')"):
            conn.execute(sa.text(sql))
        m.op = Operations(MigrationContext.configure(conn))

        def filas():
            return sorted(conn.execute(sa.text("SELECT * FROM client_user_projects")).all())
        m.upgrade()
        m.upgrade()                                                         # idempotente
        assert filas() == [("c1", "p1", "o1")], "el enlace al proyecto de otra empresa se borra"
        columnas = {c["name"]: c for c in sa.inspect(conn).get_columns("client_user_projects")}
        assert columnas["organization_id"]["nullable"] is False
        assert m.INDICE in {i["name"] for i in sa.inspect(conn).get_indexes("client_user_projects")}
        m.downgrade()
        assert filas() == [("c1", "p1")]
        m.upgrade()
        assert filas() == [("c1", "p1", "o1")]


@pytest.mark.parametrize("fichero", ["app/services/client_portal_service/clientes.py"])
def test_el_alta_y_la_edicion_no_consultan_proyecto_a_proyecto(fichero):
    """El N+1 de antes: un `db.query(ProjectModel)...first()` dentro de un bucle de ids."""
    texto = (RAIZ / fichero).read_text(encoding="utf-8")
    assert "_proyectos_de_la_empresa" in texto and "_enlazar_proyectos" in texto
    assert "def _anadir_proyectos" not in texto
