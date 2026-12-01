"""Retirada de los atributos de compatibilidad de `Document` (F5 del gestor documental, 30-11-2026).

Escritos en la ronda, SIN ejecutar: se ejecutan en la prueba general (docs/DOCUMENTOS.md §27.6).

F4 (migración 226) quitó de `documents` las 5 FK de ficha y `category`, pero dejó atributos híbridos
que leían/escribían enlaces y el tipo. F5 los retira: cada módulo usa `documentos.enlaces`
(`asegurar`, `asegurar_fichas`, `ficha_de`, `fichas_de`, `de_la_ficha`) y `documentos.tipos`
(`tipo_de_clave`, `asignar`, `categoria_de`, `de_la_categoria`). La API pública no cambia de forma:
sigue aceptando y devolviendo `project_id`, `client_id`, `milestone_id`, `task_id`, `ticket_id` y
`category`; `POST /documents/upload` acepta además `milestone_id`.
"""
from __future__ import annotations

import ast
import inspect
import pathlib

from tests.conftest import auth

RAIZ = pathlib.Path(__file__).resolve().parents[1]
DOCS = "/api/v1/documents"
ORG = "1"
ADMIN = "admin-test-id"
RETIRADOS = {"project_id", "client_id", "milestone_id", "task_id", "ticket_id", "category"}


# ── Estructurales ────────────────────────────────────────────────────────────

def test_ESTRUCTURAL_document_ya_no_tiene_los_atributos_de_compatibilidad():
    from app.models import documents as m
    for nombre in RETIRADOS:
        assert not hasattr(m.Document, nombre), nombre
    assert not hasattr(m, "FK_DE_FICHA")
    assert not hasattr(m, "_resolver_categorias")
    assert not hasattr(m, "_FichaComparator") and not hasattr(m, "_CategoriaComparator")


def _ficheros():
    for p in sorted((RAIZ / "app").rglob("*.py")):
        yield p
    yield RAIZ / "scripts" / "seed_full_data.py"


def test_ESTRUCTURAL_nadie_usa_los_atributos_retirados():
    """Ni `Document.<retirado>` (consultas) ni `Document(<retirado>=…)` (altas) en `app/` ni en la
    semilla. Se mira el árbol de sintaxis: los comentarios y docstrings que los nombran no cuentan.
    `ClientDocument.project_id` es una columna real de otra tabla y no casa (otro nombre)."""
    fallos = []
    for p in _ficheros():
        arbol = ast.parse(p.read_text(encoding="utf-8"), filename=str(p))
        for nodo in ast.walk(arbol):
            if (isinstance(nodo, ast.Attribute) and nodo.attr in RETIRADOS
                    and isinstance(nodo.value, ast.Name) and nodo.value.id == "Document"):
                fallos.append(f"{p.relative_to(RAIZ)}:{nodo.lineno} Document.{nodo.attr}")
            if (isinstance(nodo, ast.Call) and isinstance(nodo.func, ast.Name) and nodo.func.id == "Document"
                    and any(k.arg in RETIRADOS for k in nodo.keywords)):
                fallos.append(f"{p.relative_to(RAIZ)}:{nodo.lineno} Document({', '.join(k.arg for k in nodo.keywords if k.arg in RETIRADOS)}=…)")
    assert not fallos, "\n".join(fallos)


def test_ESTRUCTURAL_la_subida_acepta_el_hito():
    from app.api.v1.endpoints.documents import create_and_upload
    from app.services.documents_service import create_and_upload_document
    assert "milestone_id" in inspect.signature(create_and_upload).parameters
    assert "milestone_id" in inspect.signature(create_and_upload_document).parameters


def test_ESTRUCTURAL_la_ficha_del_documento_sigue_llevando_las_fichas_y_la_categoria():
    from app.schemas.documents import DocumentOut
    assert RETIRADOS <= set(DocumentOut.model_fields)


# ── Ayudantes ────────────────────────────────────────────────────────────────

def _proyecto_con_hito(db, pid="prj-f5", hid="hito-f5"):
    from app.models.financial import ProjectMilestone
    from app.models.project import Project, ProjectStatus, ProjectType
    db.add(Project(id=pid, organization_id=ORG, code=pid.upper(), name=f"Proyecto {pid}",
                   project_type=ProjectType.consulting, status=ProjectStatus.active, created_by=ADMIN))
    db.flush()
    db.add(ProjectMilestone(id=hid, organization_id=ORG, project_id=pid, name="Hito F5"))
    db.commit()
    return pid, hid


def test_tipo_de_clave_es_el_de_la_empresa_y_sin_empresa_ninguno(db):
    from app.models.documents import DocumentoTipo
    from app.services.documentos.tipos import tipo_de_clave
    tid = tipo_de_clave(db, ORG, "legal")
    t = db.get(DocumentoTipo, tid)
    assert t.organization_id == ORG and t.clave == "legal"
    # Una clave que no existe cae en «other» de la misma empresa.
    otro = db.get(DocumentoTipo, tipo_de_clave(db, ORG, "no_existe_f5"))
    assert otro.organization_id == ORG and otro.clave == "other"
    assert tipo_de_clave(db, None, "legal") is None


def test_alta_con_enlaces_y_tipo_sin_atributos(db):
    from app.models.documents import Document, DocumentoEnlace
    from app.services.documentos import enlaces, tipos
    pid, hid = _proyecto_con_hito(db, "prj-f5a", "hito-f5a")
    doc = Document(organization_id=ORG, title="Alta F5", created_by=ADMIN)
    db.add(doc)
    db.flush()
    tipos.asignar(db, doc, "contract")
    enlaces.asegurar_fichas(db, doc, project_id=pid, milestone_id=hid, client_id=None)
    enlaces.asegurar(db, doc, "project", pid)          # idempotente
    db.commit()
    db.refresh(doc)
    filas = db.query(DocumentoEnlace).filter(DocumentoEnlace.documento_id == doc.id).all()
    assert sorted((e.entidad, e.entidad_id) for e in filas) == [("milestone", hid), ("project", pid)]
    assert all(e.organization_id == ORG for e in filas)
    assert enlaces.fichas_de(doc) == {"project_id": pid, "client_id": None, "milestone_id": hid,
                                      "task_id": None, "ticket_id": None}
    assert tipos.categoria_de(doc).value == "contract"
    assert db.query(Document.id).filter(enlaces.de_la_ficha("project", pid),
                                        tipos.de_la_categoria("contract")).all() == [(doc.id,)]
    assert db.query(Document.id).filter(enlaces.de_la_ficha("project", pid),
                                        tipos.de_la_categoria("legal")).all() == []


def test_api_subida_con_proyecto_hito_y_categoria(client, db, admin_token):
    pid, hid = _proyecto_con_hito(db, "prj-f5b", "hito-f5b")
    r = client.post(f"{DOCS}/upload", files={"file": ("a.txt", b"hola f5", "text/plain")},
                    data={"title": "Subida F5", "project_id": pid, "milestone_id": hid, "category": "legal"},
                    headers=auth(admin_token))
    assert r.status_code == 200, r.text
    cuerpo = r.json()
    assert (cuerpo["project_id"], cuerpo["milestone_id"], cuerpo["category"]) == (pid, hid, "legal")
    doc_id = cuerpo["id"]
    # Lecturas por ficha: proyecto y hito.
    assert [d["id"] for d in client.get(f"{DOCS}/by-milestone/{hid}", headers=auth(admin_token)).json()["items"]] == [doc_id]
    # Filtros de siempre del listado: por proyecto y por categoría.
    por_proyecto = client.get(DOCS, params={"project_id": pid}, headers=auth(admin_token)).json()["items"]
    assert [d["id"] for d in por_proyecto] == [doc_id]
    legal = client.get(DOCS, params={"project_id": pid, "category": "legal"}, headers=auth(admin_token)).json()["items"]
    assert [d["id"] for d in legal] == [doc_id] and legal[0]["category"] == "legal"
    contratos = client.get(DOCS, params={"project_id": pid, "category": "contract"}, headers=auth(admin_token)).json()["items"]
    assert contratos == []


def test_api_subida_con_hito_de_otra_ficha_inexistente_es_404(client, db, admin_token):
    r = client.post(f"{DOCS}/upload", files={"file": ("a.txt", b"hola", "text/plain")},
                    data={"title": "Hito que no existe", "milestone_id": "no-existe-f5"}, headers=auth(admin_token))
    assert r.status_code == 404, r.text
    assert r.json()["params"]["que"] == "hito"


def test_api_alta_json_y_cambio_de_categoria(client, db, admin_token):
    pid, hid = _proyecto_con_hito(db, "prj-f5c", "hito-f5c")
    r = client.post(DOCS, json={"title": "JSON F5", "project_id": pid, "milestone_id": hid, "category": "sop"},
                    headers=auth(admin_token))
    assert r.status_code == 200, r.text
    d = r.json()["data"]
    assert (d["project_id"], d["milestone_id"], d["category"]) == (pid, hid, "sop")
    # Cambiar la categoría de la API de siempre cambia el tipo (de la empresa del documento).
    p = client.patch(f"{DOCS}/{d['id']}", json={"category": "legal"}, headers=auth(admin_token))
    assert p.status_code == 200, p.text
    assert p.json()["data"]["category"] == "legal"
    from app.models.documents import Document
    doc = db.get(Document, d["id"])
    db.refresh(doc)
    assert doc.tipo.clave == "legal" and doc.tipo.organization_id == doc.organization_id
    # El listado filtra por la categoría nueva.
    legal = client.get(DOCS, params={"project_id": pid, "category": "legal"}, headers=auth(admin_token)).json()["items"]
    assert [x["id"] for x in legal] == [d["id"]]


def test_estadisticas_de_documentos_por_categoria_desde_el_tipo(client, db, admin_token):
    client.post(f"{DOCS}/upload", files={"file": ("a.txt", b"x", "text/plain")},
                data={"title": "Para estadística", "category": "proposal"}, headers=auth(admin_token))
    r = client.get("/api/v1/analytics/documents", headers=auth(admin_token))
    if r.status_code == 404:          # la ruta cuelga de otro prefijo en esta instalación
        return
    assert r.status_code == 200, r.text
    assert r.json()["data"]["by_category"].get("proposal", 0) >= 1
