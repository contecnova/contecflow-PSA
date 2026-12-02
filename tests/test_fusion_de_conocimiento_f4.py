"""Fusión y retirada de duplicados (F4 del gestor documental, 30-11-2026, migración 226).

Escritos en la ronda, SIN ejecutar: se ejecutan en la prueba general (docs/DOCUMENTOS.md §26). Cubren:

- Fuentes nuevas del índice común (`kb`, `wiki`, `leccion`, `cuaderno`) con los permisos REALES de su
  pantalla en el mismo predicado SQL (antes de ordenar) y su clasificación.
- Cuaderno: solo entra si su DUEÑO lo activa; activarlo no amplía quién lo lee; desactivarlo lo saca.
- Una sola KB: la migración pasa `ai_kb_articles` a `sd_kb_articles` sin perder nada (mismos ids,
  número, etiquetas, votos, revisor, ticket, categoría) y retira la tabla y los vectores propios.
- La KB de IA sin modelo de frases ya no devuelve vacío (regresión de F2): busca por texto.
- Nexus y el Service Desk sacan la KB del índice común con el permiso de la persona.
- Huecos de conocimiento desde las abstenciones y las valoraciones negativas del índice.
- D13: las lecturas por ficha van por `documentos_enlaces`; las 5 FK y `category` ya no son columnas.
- Papelera de carpetas y restaurar con destino explícito; marca de agua; aislamiento entre empresas.
"""
from __future__ import annotations

import importlib.util
import json
import pathlib

import pytest

from tests.conftest import auth

RAIZ = pathlib.Path(__file__).resolve().parents[1]
DOCS = "/api/v1/documents"
BUSCAR = "/api/v1/conocimiento/buscar"
ORG = "1"
ADMIN, DEV = "admin-test-id", "dev-test-id"


# ── Utilidades ───────────────────────────────────────────────────────────────

def _usuario(db, uid):
    from app.models.user import User
    return db.query(User).filter(User.id == uid).first()


def _indexar(db, fuente, fuente_id, org=ORG):
    from app.db.contexto_de_tenant import con_empresa
    from app.services.conocimiento import indice
    with con_empresa(db, org):
        r = indice.indexar(db, org, fuente, fuente_id, forzar=True)
        db.commit()
    return r


def _buscar_servicio(db, uid, consulta, **kw):
    from app.db.contexto_de_tenant import con_empresa
    from app.services.conocimiento.buscar import buscar
    user = _usuario(db, uid) if uid else None
    with con_empresa(db, ORG):
        return buscar(db, user, consulta, org=ORG, **kw)


def _ids(busqueda, fuente):
    return {r.fuente_id for r in busqueda.resultados if r.fuente == fuente}


def _kb(db, numero, titulo, cuerpo, *, estado="published", publico=True, org=ORG, **kw):
    from app.db.contexto_de_tenant import con_empresa
    from app.models.service_desk import KBArticle, KBStatus
    with con_empresa(db, org):
        a = KBArticle(organization_id=org, number=numero, title=titulo, body=cuerpo, status=KBStatus(estado),
                      is_public=publico, author_id=ADMIN, **kw)
        db.add(a)
        db.commit()
        return a.id


# ── Fuentes y permisos reales ────────────────────────────────────────────────

def test_el_indice_conoce_las_cinco_fuentes():
    from app.services.conocimiento import fuentes
    assert set(fuentes.adaptadores()) == {"documento", "kb", "wiki", "leccion", "cuaderno", "portal_documento"}  # F5: + portal_documento
    for nombre, a in fuentes.adaptadores().items():
        for funcion in ("cargar", "filtro", "clasificaciones", "al_indexar", "pendientes", "todos", "enlace"):
            assert callable(getattr(a, funcion)), (nombre, funcion)


def test_kb_borradores_para_el_personal_publicado_para_externos_y_publico_para_el_portal(db, sub_token):
    pub = _kb(db, "KB-7001", "Turquesa publicada", "El cable turquesa va al puerto dos.")
    interna = _kb(db, "KB-7002", "Turquesa interna", "El cable turquesa interno.", publico=False)
    borrador = _kb(db, "KB-7003", "Turquesa borrador", "Borrador del cable turquesa.", estado="draft")
    archivada = _kb(db, "KB-7004", "Turquesa archivada", "Cable turquesa viejo.", estado="archived")
    for i in (pub, interna, borrador, archivada):
        _indexar(db, "kb", i)
    # Personal interno: todo lo no archivado (lo mismo que su lista en /sd/kb).
    assert _ids(_buscar_servicio(db, ADMIN, "turquesa"), "kb") == {pub, interna, borrador}
    # Externo (subcontratado): solo lo publicado.
    sub = _usuario(db, "sub-test-id")
    from app.db.contexto_de_tenant import con_empresa
    from app.services.conocimiento.buscar import buscar
    with con_empresa(db, ORG):
        externo = buscar(db, sub, "turquesa", org=ORG)
    assert _ids(externo, "kb") <= {pub, interna}
    # Portal (sin persona, solo lo público).
    assert _ids(_buscar_servicio(db, None, "turquesa", alcance={"solo_publico": True}), "kb") == {pub}
    # La clasificación: público si está publicado y es público; si no, interno.
    clasif = {r.fuente_id: r.clasificacion for r in _buscar_servicio(db, ADMIN, "turquesa").resultados}
    assert clasif[pub] == "publico" and clasif[interna] == "interno"


def test_wiki_sigue_la_visibilidad_del_espacio(db):
    from app.db.contexto_de_tenant import con_empresa
    from app.models.epics import WikiPage, WikiSpace
    from app.models.project import Project, ProjectStatus, ProjectType
    with con_empresa(db, ORG):
        db.add(Project(id="prj-wiki-f4", organization_id=ORG, code="PRJ-WF4", name="Proyecto oculto",
                       project_type=ProjectType.consulting, status=ProjectStatus.active, created_by=ADMIN))
        db.flush()   # sin relationship entre los dos, el orden de inserción lo da el flush (claves ajenas)
        db.add(WikiSpace(id="esp-f4", organization_id=ORG, project_id="prj-wiki-f4", name="Oculto", slug="oculto-f4"))
        db.add(WikiPage(id="pag-f4", organization_id=ORG, space_id="esp-f4", title="Granate",
                        slug="granate", content_text="El protocolo granate del proyecto oculto."))
        db.commit()
    _indexar(db, "wiki", "pag-f4")
    assert "pag-f4" in _ids(_buscar_servicio(db, ADMIN, "granate"), "wiki")
    # El empleado no es miembro del proyecto: su pantalla no le enseña el espacio, el índice tampoco.
    assert "pag-f4" not in _ids(_buscar_servicio(db, DEV, "granate"), "wiki")
    # Página borrada → fuera del índice.
    with con_empresa(db, ORG):
        db.get(WikiPage, "pag-f4").is_active = False
        db.commit()
    assert _indexar(db, "wiki", "pag-f4")["estado"] == "retirado"


def test_lecciones_con_su_regla_de_visibilidad_y_confidencial_si_son_de_seguridad(db):
    from app.db.contexto_de_tenant import con_empresa
    from app.models.lecciones import Leccion
    with con_empresa(db, ORG):
        db.add(Leccion(id="lec-f4-a", organization_id=ORG, codigo="LEC-9001", titulo="Ámbar", categoria="tecnica",
                       que_paso="El backup ámbar falló.", recomendacion="Probar el ámbar cada mes.",
                       estado="borrador", autor_id=ADMIN))
        db.add(Leccion(id="lec-f4-s", organization_id=ORG, codigo="LEC-9002", titulo="Ámbar seguridad",
                       categoria="tecnica", que_paso="Incidente ámbar de seguridad.", recomendacion="Rotar ámbar.",
                       estado="validada", origen_tipo="security_incident", autor_id=ADMIN))
        db.commit()
    _indexar(db, "leccion", "lec-f4-a")
    _indexar(db, "leccion", "lec-f4-s")
    assert _ids(_buscar_servicio(db, ADMIN, "ámbar"), "leccion") == {"lec-f4-a", "lec-f4-s"}
    # Un empleado ve lo validado (no de seguridad) o lo suyo: ninguna de las dos.
    assert _ids(_buscar_servicio(db, DEV, "ámbar"), "leccion") == set()
    clasif = {r.fuente_id: r.clasificacion for r in _buscar_servicio(db, ADMIN, "ámbar").resultados}
    assert clasif["lec-f4-s"] == "confidencial" and clasif["lec-f4-a"] == "interno"


# ── Cuaderno: solo si su dueño lo activa ─────────────────────────────────────

def _cuaderno(db, dueno=DEV):
    from app.db.contexto_de_tenant import con_empresa
    from app.models.cuaderno import Notebook, NotebookPage, NotebookSection
    with con_empresa(db, ORG):
        db.add(Notebook(id="nb-f4", organization_id=ORG, owner_id=dueno, title="Mío"))
        db.add(NotebookSection(id="sec-f4", organization_id=ORG, notebook_id="nb-f4", owner_id=dueno, title="General"))
        db.add(NotebookPage(id="pg-f4", organization_id=ORG, section_id="sec-f4", notebook_id="nb-f4", owner_id=dueno,
                            title="Ideas", content_text="La idea esmeralda de la reunión."))
        db.commit()


def test_cuaderno_no_entra_sin_que_el_dueno_lo_active(db):
    _cuaderno(db)
    assert _indexar(db, "cuaderno", "pg-f4")["estado"] == "retirado"     # no está activado
    from app.services.conocimiento.fuentes import cuaderno
    assert cuaderno.pendientes(db, ORG, 100) == [] and cuaderno.todos(db, ORG) == []


def test_cuaderno_activado_solo_lo_lee_quien_ya_podia(db):
    from app.db.contexto_de_tenant import con_empresa
    from app.services.cuaderno import servicio
    _cuaderno(db)
    with con_empresa(db, ORG):
        nb = servicio.editar_cuaderno(db, _usuario(db, DEV), "nb-f4", {"en_indice": True})
        db.commit()
        assert nb.en_indice is True
    _indexar(db, "cuaderno", "pg-f4")
    assert "pg-f4" in _ids(_buscar_servicio(db, DEV, "esmeralda"), "cuaderno")
    # Nadie más: ni la dirección (el cuaderno es privado; activar el índice no amplía la lectura).
    assert "pg-f4" not in _ids(_buscar_servicio(db, ADMIN, "esmeralda"), "cuaderno")
    # Desactivarlo lo saca del índice.
    with con_empresa(db, ORG):
        servicio.editar_cuaderno(db, _usuario(db, DEV), "nb-f4", {"en_indice": False})
        db.commit()
    assert _indexar(db, "cuaderno", "pg-f4")["estado"] == "retirado"


def test_cuaderno_solo_el_dueno_cambia_el_ajuste_y_queda_auditado(db):
    from app.core.errores import ErrorDeDominio
    from app.db.contexto_de_tenant import con_empresa
    from app.models.enterprise import AuditLog
    from app.services.cuaderno import servicio
    _cuaderno(db)
    with con_empresa(db, ORG):
        with pytest.raises(ErrorDeDominio):
            servicio.editar_cuaderno(db, _usuario(db, ADMIN), "nb-f4", {"en_indice": True})
        db.rollback()
        servicio.editar_cuaderno(db, _usuario(db, DEV), "nb-f4", {"en_indice": True})
        db.commit()
    assert db.query(AuditLog).filter(AuditLog.action == "INDEX_ON", AuditLog.resource_id == "nb-f4").count() == 1


def test_rgpd_borra_los_fragmentos_del_cuaderno_de_la_persona(db):
    from app.db.contexto_de_tenant import con_empresa
    from app.models.conocimiento import ConocimientoFragmento as F
    from app.models.cuaderno import Notebook
    from app.services.conocimiento import rgpd
    _cuaderno(db)
    with con_empresa(db, ORG):
        db.get(Notebook, "nb-f4").en_indice = True
        db.commit()
    _indexar(db, "cuaderno", "pg-f4")
    assert db.query(F).filter(F.fuente == "cuaderno", F.fuente_id == "pg-f4").count() >= 1
    informe = rgpd.suprimir(db, _usuario(db, DEV))
    db.commit()
    assert informe["fragmentos_personales"] >= 1
    assert db.query(F).filter(F.fuente == "cuaderno", F.fuente_id == "pg-f4").count() == 0


# ── Una sola KB ──────────────────────────────────────────────────────────────

def _migracion():
    spec = importlib.util.spec_from_file_location("m226", RAIZ / "alembic/versions/226_fusion_de_conocimiento.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_ESTRUCTURAL_la_migracion_encadena_detras_de_auditorias():
    mod = _migracion()
    assert mod.revision == "226_fusion_de_conocimiento" and mod.down_revision == "225_auditorias"


def test_EL_HALLAZGO_la_kb_de_ia_se_fusiona_sin_perder_nada(tmp_path):
    """Sobre una base propia (SQLite): la tabla antigua con dos artículos y la KB con uno."""
    import sqlalchemy as sa
    from app.db.base import Base
    import app.models  # noqa: F401
    mod = _migracion()
    motor = sa.create_engine(f"sqlite:///{tmp_path / 'm226.db'}")
    Base.metadata.create_all(motor)
    with motor.begin() as c:
        c.execute(sa.text("INSERT INTO organizations (id, name, slug, is_active) VALUES ('o1', 'Uno', 'uno', 1)"))
        c.execute(sa.text("INSERT INTO sd_kb_articles (id, organization_id, number, title, body, status, is_public, "
                          "view_count, deflection_count, helpful_count, not_helpful_count, is_ai_generated) VALUES "
                          "('kb-1', 'o1', 'KB-0007', 'Previo', 'x', 'published', 1, 0, 0, 0, 0, 0)"))
        c.execute(sa.text(
            "CREATE TABLE ai_kb_articles (id VARCHAR(36) PRIMARY KEY, organization_id VARCHAR(36), source_ticket_id "
            "VARCHAR(36), title VARCHAR(255), content TEXT, tags TEXT, category VARCHAR(100), embedding_text TEXT, "
            "embedding TEXT, view_count INTEGER, helpful_votes INTEGER, is_published BOOLEAN, is_ai_generated BOOLEAN, "
            "reviewed_by VARCHAR(36), created_at DATETIME, updated_at DATETIME)"))
        c.execute(sa.text(
            "INSERT INTO ai_kb_articles VALUES ('ai-1', 'o1', 'tk-9', 'Cómo resolver VPN', 'Pasos VPN', "
            "'[\"vpn\", \"red\"]', 'Redes', 'x', '[0.1]', 12, 5, 1, 1, NULL, '2026-01-01', NULL)"))
        c.execute(sa.text(
            "INSERT INTO ai_kb_articles VALUES ('ai-2', 'o1', NULL, 'Borrador IA', 'Texto', NULL, NULL, NULL, NULL, "
            "0, 0, 0, 1, NULL, '2026-01-02', NULL)"))
    for _ in range(2):                                         # idempotente
        with motor.begin() as c:
            mod._tablas = lambda c=c: set(sa.inspect(c).get_table_names())
            mod._postgres = lambda: False
            mod._fusionar_kb(c)
    with motor.connect() as c:
        filas = {r["id"]: r for r in c.execute(sa.text(
            "SELECT id, number, title, body, tags, status, is_public, is_ai_generated, categoria_ia, "
            "created_from_ticket_id, view_count, helpful_count FROM sd_kb_articles")).mappings()}
        assert set(filas) == {"kb-1", "ai-1", "ai-2"}, "mismos ids, nada perdido"
        a = filas["ai-1"]
        assert a["number"] == "KB-0008" and filas["ai-2"]["number"] == "KB-0009"   # siguientes de su empresa
        assert a["tags"] == "vpn,red" and a["categoria_ia"] == "Redes" and a["created_from_ticket_id"] == "tk-9"
        assert a["view_count"] == 12 and a["helpful_count"] == 5 and str(a["status"]).endswith("published")
        assert not a["is_public"] and a["is_ai_generated"]
        assert str(filas["ai-2"]["status"]).endswith("draft")
        versiones = c.execute(sa.text("SELECT COUNT(*) FROM sd_kb_article_versions WHERE article_id IN ('ai-1','ai-2')"))
        assert versiones.scalar() == 2


def test_ESTRUCTURAL_sin_segunda_kb_ni_vectores_propios():
    import app.models.ai_chat as ai_chat
    from app.models.service_desk import KBArticle
    assert not hasattr(ai_chat, "AIKBArticle")
    assert "embedding" not in KBArticle.__table__.c
    assert not (RAIZ / "app/services/service_desk/kb_vectores.py").exists()
    assert not (RAIZ / "app/models/conectores.py").exists()
    base = (RAIZ / "app/services/ai_modules/_base.py").read_text(encoding="utf-8")
    assert "def kb_vector_search" not in base and "def compute_kb_embedding" not in base


def test_EL_HALLAZGO_la_kb_de_ia_sin_modelo_de_frases_ya_no_devuelve_vacio(client, db, admin_token, monkeypatch):
    """Regresión de F2: sin modelo de frases `kb_vector_search` daba [] y la búsqueda de la KB de IA
    se quedaba sin nada. Ahora va al índice común, que busca por texto."""
    monkeypatch.setattr("app.services.conocimiento.vectores.codificar_uno", lambda *a, **k: None)
    monkeypatch.setattr("app.services.conocimiento.vectores.codificar", lambda *a, **k: (None, None))
    art = _kb(db, "KB-7101", "Impresora violeta", "Reinicia la impresora violeta.", is_ai_generated=True)
    _indexar(db, "kb", art)
    r = client.post("/api/v1/ai-modules/kb/search", json={"query": "impresora violeta"}, headers=auth(admin_token))
    if r.status_code == 403:     # el módulo de IA puede estar apagado en la empresa de prueba
        pytest.skip("módulo knowledge_base apagado")
    assert r.status_code == 200, r.text
    assert [i["id"] for i in r.json()["items"]][:1] == [art]


def test_la_kb_de_ia_lista_lo_generado_en_la_kb_unica(db):
    from app.db.contexto_de_tenant import con_empresa
    from app.services.ai_modules.kb import list_kb
    art = _kb(db, "KB-7102", "Generado", "Texto", estado="draft", publico=False, is_ai_generated=True,
              categoria_ia="Redes")
    _kb(db, "KB-7103", "Humano", "Texto")
    with con_empresa(db, ORG):
        ids = [a["id"] for a in list_kb(db)]
        assert ids == [art]
        assert [a["category"] for a in list_kb(db, category="Redes")] == ["Redes"]


# ── Nexus, Service Desk y huecos ─────────────────────────────────────────────

def test_sugerencias_del_service_desk_y_portal_desde_el_indice(db):
    from app.db.contexto_de_tenant import con_empresa
    from app.services.service_desk.kb_sugerencias import sugerir
    pub = _kb(db, "KB-7201", "Contraseña olvidada", "Pasos para restablecer la contraseña del correo.")
    interna = _kb(db, "KB-7202", "Contraseña de la consola", "Restablecer la contraseña de la consola.", publico=False)
    for i in (pub, interna):
        _indexar(db, "kb", i)
    with con_empresa(db, ORG):
        portal = {x["id"] for x in sugerir(db, "restablecer contraseña", solo_publico=True)}
        agente = {x["id"] for x in sugerir(db, "restablecer contraseña", solo_publico=False, user=_usuario(db, ADMIN))}
    assert portal == {pub} and agente == {pub, interna}


def test_nexus_pide_el_contexto_de_la_kb_con_la_persona():
    fuente = (RAIZ / "app/services/ai_chat/core_service.py").read_text(encoding="utf-8")
    assert "contexto_kb(db, effective_message, solo_publico=False, user=user)" in fuente
    calidad = (RAIZ / "app/services/service_desk/kb_calidad.py").read_text(encoding="utf-8")
    assert "sugerir(db, pregunta, solo_publico=solo_publico, limite=maximo, user=user)" in calidad
    sugerencias = (RAIZ / "app/services/service_desk/kb_sugerencias.py").read_text(encoding="utf-8")
    assert "fuentes_solo=(\"kb\",)" in sugerencias


def test_nexus_cita_el_articulo_desde_el_indice(db):
    from app.db.contexto_de_tenant import con_empresa
    from app.services.service_desk.kb_calidad import contexto
    art = _kb(db, "KB-7301", "Proxy corporativo", "Configura el proxy corporativo en el navegador.")
    _indexar(db, "kb", art)
    with con_empresa(db, ORG):
        kb = contexto(db, "¿cómo configuro el proxy corporativo?", solo_publico=False, user=_usuario(db, ADMIN))
    assert any(s["id"] == art for s in kb["sources"]) and "[KB-7301]" in kb["prompt"]


def test_una_abstencion_del_indice_es_un_hueco(client, db, admin_token, monkeypatch):
    from app.models.service_desk.kb_calidad import KBGap
    monkeypatch.setattr("app.services.ai_provider_service.call_ai", lambda *a, **k: "no")
    r = client.post("/api/v1/conocimiento/preguntar", json={"pregunta": "¿Quién arregla el ascensor del sótano?"},
                    headers=auth(admin_token))
    assert r.status_code == 200 and r.json()["data"]["abstencion"]
    hueco = db.query(KBGap).filter(KBGap.source == "indice_pantalla").one()
    assert hueco.status == "open" and hueco.times_asked == 1


def test_valorar_una_respuesta_negativa_apunta_hueco_y_queda_auditada(client, db, admin_token, dev_token, monkeypatch):
    from app.models.enterprise import AuditLog
    from app.models.conocimiento import ConocimientoPregunta
    from app.models.service_desk.kb_calidad import KBGap
    monkeypatch.setattr("app.services.ai_provider_service.call_ai", lambda *a, **k: "no")
    r = client.post("/api/v1/conocimiento/preguntar", json={"pregunta": "¿Cuál es el horario del comedor central?"},
                    headers=auth(admin_token))
    pid = r.json()["data"]["pregunta_id"]
    db.query(KBGap).delete()
    db.commit()
    # Solo quien preguntó la valora.
    assert client.post(f"/api/v1/conocimiento/preguntas/{pid}/valorar", json={"valor": -1},
                       headers=auth(dev_token)).status_code == 404
    assert client.post(f"/api/v1/conocimiento/preguntas/{pid}/valorar", json={"valor": 3},
                       headers=auth(admin_token)).status_code == 422
    ok = client.post(f"/api/v1/conocimiento/preguntas/{pid}/valorar", json={"valor": -1, "comentario": "No sirve"},
                     headers=auth(admin_token))
    assert ok.status_code == 200, ok.text
    fila = db.get(ConocimientoPregunta, pid)
    assert fila.valoracion == -1 and fila.valoracion_comentario == "No sirve"
    assert db.query(KBGap).filter(KBGap.source == "indice_valoracion").count() == 1
    entrada = db.query(AuditLog).filter(AuditLog.action == "CONOCIMIENTO_VALORACION").one()
    assert "No sirve" not in (entrada.metadata_ or "") and json.loads(entrada.metadata_)["comentario"] is True


# ── D13: enlaces, sin FK ni categoría ────────────────────────────────────────

def test_ESTRUCTURAL_documents_sin_fk_de_ficha_ni_categoria():
    from app.models.documents import Document
    columnas = set(Document.__table__.c.keys())
    assert not columnas & {"project_id", "client_id", "milestone_id", "task_id", "ticket_id", "category"}


def test_D13_las_fichas_son_enlaces_y_se_leen_por_enlaces(client, db, admin_token):
    from app.models.documents import Document, DocumentoEnlace
    from app.models.project import Project, ProjectStatus, ProjectType
    db.add(Project(id="prj-f4", organization_id=ORG, code="PRJ-F4", name="Proyecto F4",
                   project_type=ProjectType.consulting, status=ProjectStatus.active, created_by=ADMIN))
    db.commit()
    r = client.post(f"{DOCS}/upload", files={"file": ("a.txt", b"hola", "text/plain")},
                    data={"title": "Del proyecto F4", "project_id": "prj-f4", "category": "legal"},
                    headers=auth(admin_token))
    assert r.status_code == 200, r.text
    doc_id = r.json()["id"]
    enlaces = db.query(DocumentoEnlace).filter(DocumentoEnlace.documento_id == doc_id).all()
    assert [(e.entidad, e.entidad_id) for e in enlaces] == [("project", "prj-f4")]
    doc = db.get(Document, doc_id)
    # F5 (§27.6): sin atributos de compatibilidad; se lee por enlaces y por la clave del tipo.
    from app.services.documentos.enlaces import de_la_ficha, ficha_de
    from app.services.documentos.tipos import categoria_de
    assert ficha_de(doc, "project") == "prj-f4" and categoria_de(doc).value == "legal" and doc.tipo.clave == "legal"
    lista = client.get(f"{DOCS}/by-project/prj-f4", headers=auth(admin_token)).json()["items"]
    assert [d["id"] for d in lista] == [doc_id]
    # La consulta por ficha es «tiene un enlace a x».
    assert db.query(Document.id).filter(de_la_ficha("project", "prj-f4")).all() == [(doc_id,)]
    # Quitar el enlace lo quita de la ficha.
    enlace = enlaces[0].id
    assert client.delete(f"{DOCS}/{doc_id}/enlaces/{enlace}", headers=auth(admin_token)).status_code == 200
    assert client.get(f"{DOCS}/by-project/prj-f4", headers=auth(admin_token)).json()["items"] == []


def test_D13_por_cliente_lee_enlaces(client, db, admin_token):
    from app.models.clients import Client
    db.add(Client(id="cli-f4", organization_id=ORG, name="Cliente F4"))
    db.commit()
    r = client.post(f"{DOCS}/upload", files={"file": ("a.txt", b"hola", "text/plain")},
                    data={"title": "Del cliente", "client_id": "cli-f4"}, headers=auth(admin_token))
    doc_id = r.json()["id"]
    lista = client.get(f"{DOCS}/by-client/cli-f4", headers=auth(admin_token)).json()["items"]
    assert [d["id"] for d in lista] == [doc_id]


# ── Papelera de carpetas y marca de agua ─────────────────────────────────────

def test_papelera_de_carpetas_y_restaurar_con_destino(client, db, admin_token):
    c = client.post(f"{DOCS}/carpetas", json={"nombre": "Tirada F4"}, headers=auth(admin_token)).json()["data"]["id"]
    r = client.post(f"{DOCS}/upload", files={"file": ("a.txt", b"hola", "text/plain")},
                    data={"title": "Dentro", "carpeta_id": c}, headers=auth(admin_token))
    doc = r.json()["id"]
    assert client.post(f"{DOCS}/{doc}/papelera", headers=auth(admin_token)).status_code == 200
    assert client.post(f"{DOCS}/carpetas/{c}/papelera", headers=auth(admin_token)).status_code == 200
    carpetas = client.get(f"{DOCS}/papelera/carpetas", headers=auth(admin_token)).json()["data"]["items"]
    assert [x["id"] for x in carpetas] == [c] and carpetas[0]["es_raiz_del_lote"]
    # Sin decir destino: 409 con la carpeta; con «raiz», a la raíz y la carpeta sigue en la papelera.
    r = client.post(f"{DOCS}/{doc}/restaurar", headers=auth(admin_token))
    assert r.status_code == 409 and r.json().get("code") == "documento_carpeta_en_papelera"
    r = client.post(f"{DOCS}/{doc}/restaurar", json={"destino": "raiz"}, headers=auth(admin_token))
    assert r.status_code == 200 and r.json()["data"]["carpeta_id"] != c


def test_papelera_de_la_empresa_pide_administrar(client, dev_token):
    assert client.get(f"{DOCS}/papelera/carpetas", params={"empresa": "true"},
                      headers=auth(dev_token)).status_code == 403


def test_marca_de_agua_en_pdf_confidencial():
    import io
    from pypdf import PdfReader, PdfWriter
    from app.services.documentos import marca_de_agua
    w = PdfWriter()
    w.add_blank_page(width=200, height=200)
    b = io.BytesIO()
    w.write(b)
    marcado = marca_de_agua.marcar_pdf(b.getvalue(), "CONFIDENCIAL · Ana · 2026-11-30")
    texto = PdfReader(io.BytesIO(marcado)).pages[0].extract_text()
    assert "CONFIDENCIAL" in texto


def test_un_pdf_que_no_se_puede_marcar_no_se_entrega():
    from app.core.errores import ErrorDeDominio
    from app.services.documentos import marca_de_agua
    with pytest.raises(ErrorDeDominio):
        marca_de_agua.marcar_pdf(b"no es un pdf", "X")


# ── Aislamiento entre empresas ───────────────────────────────────────────────

def test_aislamiento_entre_empresas_en_las_fuentes_nuevas(db):
    from app.db.contexto_de_tenant import con_empresa
    from app.models.conocimiento import ConocimientoFragmento
    from app.models.mfa import Organization
    db.add(Organization(id="org-f4-b", name="Empresa B F4", slug="empresa-f4-b", is_active=True))
    db.commit()
    ajeno = _kb(db, "KB-0001", "Cobalto ajeno", "El cobalto de la empresa B.", org="org-f4-b")
    _indexar(db, "kb", ajeno, org="org-f4-b")
    with con_empresa(db, ORG):
        # Un fragmento de MI empresa que apunta a un artículo de otra: no hereda nada.
        db.add(ConocimientoFragmento(organization_id=ORG, fuente="kb", fuente_id=ajeno, orden=0,
                                     texto="cobalto falsificado", titulo="Falso"))
        db.commit()
    assert _ids(_buscar_servicio(db, ADMIN, "cobalto"), "kb") == set()
    assert _ids(_buscar_servicio(db, None, "cobalto", alcance={"solo_publico": True}), "kb") == set()


def test_ESTRUCTURAL_los_servicios_avisan_al_indice():
    for ruta, marca in (("app/services/service_desk/kb_service.py", "al_indice(db, article)"),
                        ("app/services/epics_service.py", "_al_indice(db, page)"),
                        ("app/services/lecciones.py", "_al_indice(db, l)"),
                        ("app/services/cuaderno/servicio.py", "_al_indice(db, p.id, p.organization_id)")):
        assert marca in (RAIZ / ruta).read_text(encoding="utf-8"), ruta
