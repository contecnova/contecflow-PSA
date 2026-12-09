"""D-27: los adjuntos de los módulos pasan al gestor documental (01-12-2026; docs/DOCUMENTOS.md §28).

Escritos SIN ejecutar (orden del usuario): se ejecutan en la prueba general final.

- Gestor: `documents.modulo` (documento propiedad de un módulo: fuera de las listas, la búsqueda, el índice, la
  papelera y las carpetas; su permiso lo decide el módulo), `document_versions.almacen` (los bytes siguen donde
  estaban), `documents.caduca_en`, `documentos_tipos.modulo` (tipo de sistema) y `documentos_enlaces.rol`.
- Cada módulo con su vista de siempre (`Vista`/`Campo`): gastos, cuaderno, chat, chat del portal, chat en vivo,
  portal del cliente y proveedores; ALM como enlaces con su clase en `rol`.
- GRC: cascada al borrar la ficha dueña, ficheros fuera del almacén al confirmar, bloqueo legal por los tipos de
  siempre (`expense_attachments`…), retención y barrido de huérfanos.
- Migración 257: mismos ids, sin copiar bytes, comprobación fila a fila, no borra si no cuadra, deshacer real.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest
import sqlalchemy as sa

REPO = Path(__file__).resolve().parents[1]
ORG = "1"
ADMIN = "admin-test-id"
MIGRACION = "257_adjuntos_en_el_gestor"


def _migracion(nombre: str = MIGRACION):
    ruta = REPO / "alembic" / "versions" / f"{nombre}.py"
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _correr(motor, funcion: str):
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    m = _migracion()
    with motor.begin() as c:
        with Operations.context(MigrationContext.configure(c)):
            getattr(m, funcion)()


def _proyecto(db, pid, org=ORG):
    from app.models.project import Project, ProjectStatus, ProjectType
    p = Project(id=pid, organization_id=org, code=pid.upper()[:12], name=pid, project_type=ProjectType.consulting,
                status=ProjectStatus.active, created_by=ADMIN)
    db.add(p)
    return p


# ═══ Estructura ═══════════════════════════════════════════════════════════════

RETIRADAS = ("expense_attachments", "notebook_attachments", "alm_adjuntos", "collaboration_attachments",
             "collaboration_attachment_versions", "portal_conversation_attachments", "sd_channel_attachments",
             "client_documents", "supplier_documents")
CLASES_RETIRADAS = ("ExpenseAttachment", "NotebookAttachment", "ALMAdjunto", "CollaborationAttachment",
                    "CollaborationAttachmentVersion", "PortalConversationAttachment", "ChannelAttachment",
                    "ClientDocument", "SupplierDocument")


def test_ESTRUCTURAL_las_nueve_tablas_fuera_de_los_modelos_y_columnas_nuevas():
    from app.db.base import Base
    import app.models  # noqa: F401
    tablas = Base.metadata.tables
    assert not set(RETIRADAS) & set(tablas)
    assert {"modulo", "caduca_en"} <= set(tablas["documents"].c.keys())
    assert "almacen" in tablas["document_versions"].c
    assert "modulo" in tablas["documentos_tipos"].c
    assert "rol" in tablas["documentos_enlaces"].c
    assert tablas["documents"].c.created_by.nullable and tablas["document_versions"].c.created_by.nullable
    fk = next(iter(tablas["collaboration_moderation_cases"].c.attachment_id.foreign_keys))
    assert fk.column.table.name == "documents"


def test_ESTRUCTURAL_nadie_importa_las_clases_retiradas():
    import re
    patron = re.compile(r"\b(" + "|".join(CLASES_RETIRADAS) + r")\b")
    fallos = []
    for raiz in ("app", "tests", "scripts"):
        for p in (REPO / raiz).rglob("*.py"):
            if "__pycache__" in p.parts or p.name == Path(__file__).name:
                continue
            for n, linea in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
                codigo = linea.split("#", 1)[0]
                if patron.search(codigo) and "`" not in linea and '"""' not in linea:
                    fallos.append(f"{p.relative_to(REPO)}:{n}")
    assert fallos == [], fallos
    assert not (REPO / "app" / "db" / "portal_chat_borrado.py").exists()


def test_ESTRUCTURAL_cada_modulo_tiene_tipo_de_sistema_y_tipo_legal():
    from app.db.bloqueo_legal import TIPOS
    from app.services.documentos.adjuntos import MODULOS
    from app.services.documentos.tipos import PREFIJO_DE_SISTEMA
    assert set(MODULOS) == {"gastos", "cuaderno", "chat", "chat_portal", "chat_en_vivo", "portal_cliente",
                            "proveedores", "demanda",   # demanda: PENDIENTE 27 (migración 268)
                            "grabacion_portal"}         # PENDIENTE 51 (migración 286): llamadas grabadas en el servidor
    for m in MODULOS.values():
        assert m.tipo.startswith(PREFIJO_DE_SISTEMA)
        assert set(m.nombres) == {"es", "en", "zh"} and all(m.nombres.values())
        for _clave, _tipo, etiquetas in m.campos:
            assert set(etiquetas) == {"es", "en", "zh"}
        assert m.tipo_legal in TIPOS, m.clave
        tipo = TIPOS[m.tipo_legal]
        assert tipo.modulo == m.clave
        assert set(tipo.campos) <= set(tipo.traduccion or {}), m.tipo_legal


def test_ESTRUCTURAL_etiquetas_de_los_tipos_legales_nuevos():
    for idioma in ("es", "en", "zh"):
        texto = (REPO / f"frontend/src/i18n/langs/{idioma}.mjs").read_text(encoding="utf8")
        for clave in ("collaboration_attachments", "client_documents", "demand_documents"):
            assert f"retencion_tipo_{clave}:" in texto, (idioma, clave)
        assert "motivo_de_modulo:" in texto


def test_ESTRUCTURAL_la_purga_de_huerfanos_respeta_el_bloqueo_y_esta_programada():
    from app.db.bloqueo_legal import RETENCIONES
    assert RETENCIONES["app/services/documentos/adjuntos.py::purgar_huerfanos"] == "tipo:*"
    worker = (REPO / "app" / "worker.py").read_text(encoding="utf-8")
    assert "documentos-purgar-adjuntos-huerfanos" in worker and "documentos_purgar_adjuntos_huerfanos" in worker


# ═══ El gestor no ve lo de un módulo ═════════════════════════════════════════

def _doc_de_modulo(db, modulo="portal_cliente", **kw):
    from app.services.documentos import adjuntos as gestor
    return gestor.crear(db, modulo, org=ORG, titulo=kw.pop("titulo", "De módulo"), creado_por=ADMIN, **kw)


def test_un_documento_de_modulo_no_sale_en_el_gestor(db):
    from app.db.contexto_de_tenant import con_empresa
    from app.models.documents import Document
    from app.models.user import User
    from app.services.documentos.enlaces import de_la_ficha
    from app.services.documentos.permisos import NINGUNO, legibles, nivel_en_documento
    from app.services.documentos import tipos
    with con_empresa(db, ORG):
        _proyecto(db, "prj-d27-a")
        doc = _doc_de_modulo(db, enlaces=[("project", "prj-d27-a")], metadatos={"visible_para_el_cliente": True})
        db.commit()
        admin = db.query(User).filter(User.username == "admin").first()
        assert db.query(Document).filter(Document.id == doc.id, legibles(db, admin)).first() is None
        assert nivel_en_documento(db, admin, doc).nivel == NINGUNO
        assert db.query(Document).filter(de_la_ficha("project", "prj-d27-a")).all() == []
        assert all(not t["clave"].startswith(tipos.PREFIJO_DE_SISTEMA) for t in tipos.listar(db))


def test_la_api_del_gestor_no_lo_devuelve(client, admin_token, db):
    from app.db.contexto_de_tenant import con_empresa
    from tests.conftest import auth
    with con_empresa(db, ORG):
        doc = _doc_de_modulo(db, "proveedores", metadatos={"tipo": "nda", "activo": True})
        db.commit()
    assert client.get(f"/api/v1/documents/{doc.id}", headers=auth(admin_token)).status_code == 404
    lista = client.get("/api/v1/documents", headers=auth(admin_token)).json()
    assert doc.id not in json.dumps(lista)


def test_un_tipo_de_sistema_no_se_puede_crear_desde_el_gestor(db):
    from app.core.errores import ErrorDeDominio
    from app.models.user import User
    from app.services.documentos import tipos
    admin = db.query(User).filter(User.username == "admin").first()
    with pytest.raises(ErrorDeDominio):
        tipos.crear(db, admin, {"clave": "sistema_mio", "nombres": {"es": "a", "en": "a", "zh": "a"}})


# ═══ Vistas: los nombres de siempre ═══════════════════════════════════════════

def test_la_vista_lee_y_escribe_metadatos_version_y_enlaces(db):
    from datetime import date, datetime, timezone
    from app.db.contexto_de_tenant import con_empresa
    from app.services.proveedores.grc import DocumentoDeProveedor
    with con_empresa(db, ORG):
        doc = _doc_de_modulo(db, "proveedores", metadatos={"tipo": "nda", "activo": True},
                             enlaces=[("subcontractor", "sub-d27")])
        d = DocumentoDeProveedor(doc)
        d.issued_at = date(2026, 1, 2)
        d.expires_at = date(2027, 1, 2)
        d.coverage_amount = 1500.5
        d.verified_at = datetime(2026, 11, 30, 10, 0, tzinfo=timezone.utc)
        db.commit()
        db.refresh(doc)
        d = DocumentoDeProveedor(doc)
        assert (d.doc_type, d.subcontractor_id, d.is_active) == ("nda", "sub-d27", True)
        assert d.issued_at == date(2026, 1, 2) and doc.caduca_en == date(2027, 1, 2)
        assert d.coverage_amount == 1500.5 and doc.metadatos["cobertura"] == "1500.5"
        assert d.verified_at == datetime(2026, 11, 30, 10, 0, tzinfo=timezone.utc)
        d.subcontractor_id = "sub-d27-b"
        db.commit()
        db.refresh(doc)
        assert DocumentoDeProveedor(doc).subcontractor_id == "sub-d27-b"


def test_el_chat_guarda_versiones_en_su_almacen(db):
    from types import SimpleNamespace
    from app.db.contexto_de_tenant import con_empresa
    from app.services.collaboration import adjuntos
    guardado = SimpleNamespace(storage_provider="local", storage_key="o/c/1_a.pdf", size_bytes=4, sha256="h1")
    with con_empresa(db, ORG):
        a = adjuntos.crear(db, org=ORG, conversation_id="conv-d27", message_id=None, nombre="a.pdf",
                           mime_type="application/pdf", guardado=guardado, user_id=ADMIN, av_status="clean",
                           dlp_status="allowed", en_cuarentena=False)
        n = adjuntos.anadir_version(db, a, SimpleNamespace(storage_provider="local", storage_key="o/c/1_a.pdf.v2",
                                                           size_bytes=5, sha256="h2"), user_id=ADMIN, notas="otra")
        db.commit()
        a = adjuntos.uno(db, a.id)
        assert n == 2 and a.storage_key == "o/c/1_a.pdf.v2" and a.size_bytes == 5 and a.sha256 == "h2"
        assert [v.almacen for v in a.versiones] == ["chat", "chat"]
        assert [v.estado for v in a.versiones] == ["obsoleto", "vigente"]
        assert a.conversation_id == "conv-d27" and a.message_id is None
        a.message_id = "msg-d27"
        a.preview_key = "o/c/1_a.pdf.thumb.jpg"
        db.commit()
        a = adjuntos.uno(db, a.id)
        assert a.message_id == "msg-d27" and a.preview_key.endswith(".thumb.jpg")
        assert adjuntos.por_clave(db, "o/c/1_a.pdf").id == a.id


# ═══ GRC: cascada, ficheros, bloqueo legal, huérfanos ═════════════════════════

def test_borrar_la_ficha_duena_borra_sus_documentos_y_sus_ficheros(db, monkeypatch):
    from app.db.contexto_de_tenant import con_empresa
    from app.models.documents import Document
    from app.services.documentos import adjuntos as gestor
    quitados = []
    monkeypatch.setattr(gestor, "borrar_fichero", lambda almacen, clave: quitados.append((almacen, clave)))
    with con_empresa(db, ORG):
        p = _proyecto(db, "prj-d27-b")
        db.flush()
        doc = _doc_de_modulo(db, enlaces=[("project", p.id)],
                             fichero={"clave": "k/d27.pdf", "nombre": "d27.pdf", "almacen": "documentos"})
        db.commit()
        ident = doc.id
        db.delete(p)
        db.commit()
        assert db.get(Document, ident) is None
    assert ("documentos", "k/d27.pdf") in quitados


def test_el_bloqueo_legal_del_tipo_de_siempre_impide_borrar(db):
    from app.db.bloqueo_legal import BloqueoLegalActivo, tipo_del_objeto
    from app.db.contexto_de_tenant import con_empresa
    from app.models.governance import LegalHold
    from app.services.documentos import adjuntos as gestor
    with con_empresa(db, ORG):
        doc = _doc_de_modulo(db, "gastos", enlaces=[("expense", "gasto-d27")],
                             metadatos={"tipo_de_documento": "invoice"},
                             fichero={"clave": "k/j.pdf", "nombre": "j.pdf", "almacen": "documentos"})
        db.add(LegalHold(organization_id=ORG, case_reference="CASO-D27", entity="expense_attachments",
                         field="expense_id", value="gasto-d27", is_active=True))
        db.commit()
        assert tipo_del_objeto(doc) == "expense_attachments"
        gestor.borrar(db, doc)
        with pytest.raises(BloqueoLegalActivo):
            db.flush()
        db.rollback()


def test_los_huerfanos_se_borran_salvo_bloqueo(db, monkeypatch):
    from app.db.contexto_de_tenant import con_empresa
    from app.models.documents import Document
    from app.models.governance import LegalHold
    from app.services.documentos import adjuntos as gestor
    monkeypatch.setattr(gestor, "borrar_fichero", lambda almacen, clave: None)
    with con_empresa(db, ORG):
        suelto = _doc_de_modulo(db, enlaces=[("project", "prj-que-no-existe")])
        retenido = _doc_de_modulo(db, enlaces=[("project", "prj-que-tampoco")])
        db.add(LegalHold(organization_id=ORG, case_reference="CASO-D27-H", entity="client_documents",
                         field="id", value=retenido.id, is_active=True))
        db.commit()
        informe = gestor.purgar_huerfanos(db, ORG)
        assert informe["borrados"] >= 1 and informe["bloqueados"] >= 1
        assert db.get(Document, suelto.id) is None and db.get(Document, retenido.id) is not None


# ═══ Migración 257 ════════════════════════════════════════════════════════════

def test_ESTRUCTURAL_257_es_autonoma_destructiva_y_en_la_cadena():
    fuente = (REPO / f"alembic/versions/{MIGRACION}.py").read_text(encoding="utf-8")
    assert "from app" not in fuente and "import app" not in fuente
    m = _migracion()
    assert (m.revision, m.down_revision) == (MIGRACION, "256_historiales_de_producto_en_cadena")
    assert f"`{MIGRACION}`" in (REPO / "alembic/NAMING_CONVENTION.md").read_text(encoding="utf-8")
    assert MIGRACION in (REPO / "docs/DESPLIEGUE.md").read_text(encoding="utf-8")


def _base_257(tmp_path):
    motor = sa.create_engine(f"sqlite:///{tmp_path / 'm257.db'}")
    with motor.begin() as c:
        x = lambda s, **p: c.execute(sa.text(s), p)  # noqa: E731
        for t in ("organizations", "users", "client_users", "expenses", "notebook_pages", "projects",
                  "subcontractors", "collaboration_conversations", "collaboration_messages", "portal_conversations",
                  "portal_conversation_messages", "sd_channel_conversations", "sd_channel_messages", "alm_assets",
                  "alm_actas", "alm_facturas_proveedor", "approval_workflows"):
            x(f"CREATE TABLE {t} (id VARCHAR(36) PRIMARY KEY)")
        x("CREATE TABLE documents (id VARCHAR(36) PRIMARY KEY, organization_id VARCHAR(36) NOT NULL, "
          "title VARCHAR(255) NOT NULL, description TEXT, requires_approval BOOLEAN, approval_status VARCHAR(20), "
          "is_archived BOOLEAN, created_by VARCHAR(36) NOT NULL, created_at DATETIME, tipo_id VARCHAR(36), "
          "metadatos JSON, eliminado_en DATETIME)")
        x("CREATE TABLE document_versions (id VARCHAR(36) PRIMARY KEY, organization_id VARCHAR(36) NOT NULL, "
          "document_id VARCHAR(36) NOT NULL, version_num INTEGER NOT NULL, file_key VARCHAR(500) NOT NULL, "
          "file_name VARCHAR(255) NOT NULL, file_size INTEGER, file_mime_type VARCHAR(100), change_note VARCHAR(500), "
          "created_by VARCHAR(36) NOT NULL, created_at DATETIME, estado VARCHAR(20) NOT NULL DEFAULT 'vigente', "
          "vigente_desde DATETIME, huella VARCHAR(64))")
        x("CREATE TABLE documentos_tipos (id VARCHAR(36) PRIMARY KEY, organization_id VARCHAR(36) NOT NULL, "
          "clave VARCHAR(60) NOT NULL, nombres JSON NOT NULL, campos JSON, disposicion VARCHAR(20) NOT NULL DEFAULT "
          "'papelera', requiere_aprobacion BOOLEAN NOT NULL DEFAULT 0, activo BOOLEAN NOT NULL DEFAULT 1, "
          "orden INTEGER NOT NULL DEFAULT 0, created_at DATETIME)")
        x("CREATE TABLE documentos_enlaces (id VARCHAR(36) PRIMARY KEY, organization_id VARCHAR(36) NOT NULL, "
          "documento_id VARCHAR(36) NOT NULL, entidad VARCHAR(30) NOT NULL, entidad_id VARCHAR(36) NOT NULL, "
          "created_by VARCHAR(36), created_at DATETIME)")
        x("CREATE TABLE collaboration_moderation_cases (id VARCHAR(36) PRIMARY KEY, organization_id VARCHAR(36), "
          "attachment_id VARCHAR(36) REFERENCES collaboration_attachments(id) ON DELETE CASCADE, reason VARCHAR(40))")
        x("CREATE TABLE expense_attachments (id VARCHAR(36) PRIMARY KEY, organization_id VARCHAR(36), expense_id "
          "VARCHAR(36), filename VARCHAR(255), content_type VARCHAR(120), size_bytes INTEGER, storage_key VARCHAR(500), "
          "document_type VARCHAR(40), uploaded_by VARCHAR(36), created_at DATETIME)")
        x("CREATE TABLE notebook_attachments (id VARCHAR(36) PRIMARY KEY, organization_id VARCHAR(36), page_id "
          "VARCHAR(36), owner_id VARCHAR(36), kind VARCHAR(20), file_key VARCHAR(500), file_name VARCHAR(255), "
          "mime_type VARCHAR(120), size_bytes INTEGER, meta TEXT, created_by VARCHAR(36), created_at DATETIME)")
        x("CREATE TABLE collaboration_attachments (id VARCHAR(36) PRIMARY KEY, organization_id VARCHAR(36), "
          "message_id VARCHAR(36), conversation_id VARCHAR(36), uploaded_by_user_id VARCHAR(36), "
          "uploaded_by_client_id VARCHAR(36), name VARCHAR(500), mime_type VARCHAR(160), size_bytes INTEGER, "
          "storage_provider VARCHAR(40), storage_key VARCHAR(800), sha256 VARCHAR(64), av_status VARCHAR(40), "
          "av_scanned_at DATETIME, dlp_status VARCHAR(40), dlp_findings JSON, is_quarantined BOOLEAN, "
          "preview_key VARCHAR(800), preview_status VARCHAR(40), text_index TEXT, created_at DATETIME)")
        x("CREATE TABLE collaboration_attachment_versions (id VARCHAR(36) PRIMARY KEY, organization_id VARCHAR(36), "
          "attachment_id VARCHAR(36), version INTEGER, storage_key VARCHAR(800), size_bytes INTEGER, sha256 VARCHAR(64), "
          "uploaded_by_user_id VARCHAR(36), notes TEXT, created_at DATETIME)")
        for t in ("portal_conversation_attachments", "sd_channel_attachments"):
            x(f"CREATE TABLE {t} (id VARCHAR(36) PRIMARY KEY, organization_id VARCHAR(36), conversation_id VARCHAR(36), "
              "message_id VARCHAR(36), uploaded_by_user_id VARCHAR(36), uploaded_by_client_id VARCHAR(36), "
              "name VARCHAR(255), mime_type VARCHAR(160), size_bytes INTEGER, storage_provider VARCHAR(40), "
              "storage_key VARCHAR(800), sha256 VARCHAR(64), av_status VARCHAR(40), dlp_status VARCHAR(40), "
              "is_quarantined BOOLEAN, created_at DATETIME, deleted_at DATETIME)")
        x("CREATE TABLE client_documents (id VARCHAR(36) PRIMARY KEY, organization_id VARCHAR(36), project_id "
          "VARCHAR(36), title VARCHAR(255), description TEXT, category VARCHAR(50), file_url VARCHAR(500), "
          "file_name VARCHAR(255), file_size_kb INTEGER, is_visible_to_client BOOLEAN, requires_signature BOOLEAN, "
          "signed_by_client BOOLEAN, signed_at DATETIME, signed_by_name VARCHAR(255), signed_by_job_title VARCHAR(255), "
          "signature_ip VARCHAR(64), signed_pdf_path VARCHAR(500), signed_pdf_sha256 VARCHAR(64), uploaded_by "
          "VARCHAR(36), created_at DATETIME)")
        x("CREATE TABLE supplier_documents (id VARCHAR(36) PRIMARY KEY, organization_id VARCHAR(36), subcontractor_id "
          "VARCHAR(36), doc_type VARCHAR(40), reference VARCHAR(255), issuer VARCHAR(255), issued_at DATE, "
          "expires_at DATE, coverage_amount NUMERIC(18, 2), document_url VARCHAR(1000), notes TEXT, verified_by "
          "VARCHAR(36), verified_at DATETIME, expiry_notified_at DATE, is_active BOOLEAN, created_at DATETIME)")
        x("CREATE TABLE alm_adjuntos (id VARCHAR(36) PRIMARY KEY, organization_id VARCHAR(36), asset_id VARCHAR(36), "
          "act_id VARCHAR(36), invoice_id VARCHAR(36), document_id VARCHAR(36), kind VARCHAR(30), uploaded_by "
          "VARCHAR(36), created_at DATETIME)")
        x("INSERT INTO organizations VALUES ('o1')")
        x("INSERT INTO users VALUES ('u1')")
        x("INSERT INTO documents (id, organization_id, title, created_by, created_at) VALUES "
          "('doc-alm', 'o1', 'Foto', 'u1', '2026-11-01 09:00:00')")
        x("INSERT INTO document_versions (id, organization_id, document_id, version_num, file_key, file_name, created_by)"
          " VALUES ('v-alm', 'o1', 'doc-alm', 1, 'documents/o1/alm/foto.png', 'foto.png', 'u1')")
        x("INSERT INTO expense_attachments VALUES ('ea1', 'o1', 'g1', 'ticket.pdf', 'application/pdf', 10, "
          "'documents/o1/expense-g1/v1/ticket.pdf', 'invoice', 'u1', '2026-11-02 10:00:00')")
        x("INSERT INTO notebook_attachments VALUES ('na1', 'o1', 'p1', 'u1', 'drawing', 'k/dibujo.svg', 'dibujo.svg', "
          "'image/svg+xml', 20, '{\"strokes\": []}', 'u1', '2026-11-03 10:00:00')")
        x("INSERT INTO collaboration_attachments VALUES ('ca1', 'o1', 'm1', 'c1', 'u1', NULL, 'plan.pdf', "
          "'application/pdf', 7, 'local', 'o1/c1/x_plan.pdf.v2', 'h2', 'clean', '2026-11-04 10:00:00', 'allowed', "
          "'{\"items\": []}', 0, 'o1/c1/x_plan.pdf.v2.thumb.jpg', 'ready', 'texto del plan', '2026-11-04 10:00:00')")
        x("INSERT INTO collaboration_attachment_versions VALUES ('cv1', 'o1', 'ca1', 1, 'o1/c1/x_plan.pdf', 6, 'h1', "
          "'u1', NULL, '2026-11-04 10:00:00')")
        x("INSERT INTO collaboration_attachment_versions VALUES ('cv2', 'o1', 'ca1', 2, 'o1/c1/x_plan.pdf.v2', 7, 'h2', "
          "'u1', 'segunda', '2026-11-04 11:00:00')")
        x("INSERT INTO collaboration_attachments VALUES ('ca2', 'o1', NULL, 'c1', NULL, 'cl1', 'sin.pdf', "
          "'application/pdf', 3, 'local', 'o1/c1/sin.pdf', 'h3', 'clean', NULL, 'allowed', NULL, 1, NULL, 'none', NULL, "
          "'2026-11-04 12:00:00')")
        x("INSERT INTO collaboration_moderation_cases VALUES ('mc1', 'o1', 'ca2', 'av')")
        x("INSERT INTO portal_conversation_attachments VALUES ('pa1', 'o1', 'pc1', 'pm1', NULL, 'cl1', 'dni.pdf', "
          "'application/pdf', 5, 'local', 'portal-chat/o1/pc1/dni.pdf', 'h4', 'clean', 'allowed', 0, "
          "'2026-11-05 10:00:00', '2026-11-06 10:00:00')")
        x("INSERT INTO sd_channel_attachments VALUES ('sa1', 'o1', 'sc1', 'sm1', NULL, 'cl1', 'error.png', 'image/png', "
          "6, 'local', 'livechat/o1/sc1/error.png', 'h5', 'clean', 'allowed', 0, '2026-11-05 11:00:00', NULL)")
        x("INSERT INTO client_documents VALUES ('cd1', 'o1', 'pr1', 'Acta', 'Acta firmada', 'meeting_notes', "
          "'https://ejemplo/acta.pdf', 'acta.pdf', 12, 1, 1, 1, '2026-11-07 10:00:00', 'Ana', 'CEO', '10.0.0.1', "
          "'/var/firmas/signed_cd1.pdf', 'hpdf', 'u1', '2026-11-06 10:00:00')")
        x("INSERT INTO supplier_documents VALUES ('sd1', 'o1', 'sub1', 'nda', 'NDA-1', 'Notaría', '2026-01-01', "
          "'2027-01-01', 2500.50, 'https://ejemplo/nda', 'nota', 'u1', '2026-11-08 10:00:00', NULL, 1, "
          "'2026-11-08 09:00:00')")
        x("INSERT INTO alm_adjuntos VALUES ('aa1', 'o1', 'as1', 'ac1', NULL, 'doc-alm', 'photo', 'u1', "
          "'2026-11-09 10:00:00')")
    return motor


def test_257_sube_y_baja_sin_perder_nada(tmp_path):
    m = _migracion()
    motor = _base_257(tmp_path)
    with motor.connect() as c:
        antes = {t: sorted((tuple(sorted(dict(r).items())) for r in c.execute(sa.text(f"SELECT * FROM {t}")).mappings()), key=repr)
                 for t in m.ORIGENES}
    _correr(motor, "upgrade")
    with motor.connect() as c:
        q = lambda s: [dict(r) for r in c.execute(sa.text(s)).mappings()]  # noqa: E731
        assert not set(m.ORIGENES) & set(sa.inspect(c).get_table_names())
        docs = {d["id"]: d for d in q("SELECT * FROM documents")}
        assert {docs[i]["modulo"] for i in ("ea1", "na1", "ca1", "ca2", "pa1", "sa1", "cd1", "sd1")} == \
            {"gastos", "cuaderno", "chat", "chat_portal", "chat_en_vivo", "portal_cliente", "proveedores"}
        assert docs["doc-alm"]["modulo"] is None
        assert docs["ca2"]["created_by"] is None                      # lo subió un cliente: vacío admitido
        assert json.loads(docs["cd1"]["metadatos"])["ip_de_firma"] == "10.0.0.1"
        assert json.loads(docs["sd1"]["metadatos"])["cobertura"] == "2500.50"
        assert str(docs["sd1"]["caduca_en"])[:10] == "2027-01-01"
        assert docs["pa1"]["eliminado_en"] is not None
        vs = {v["id"]: v for v in q("SELECT * FROM document_versions")}
        assert (vs["cv1"]["version_num"], vs["cv1"]["estado"], vs["cv1"]["almacen"]) == (1, "obsoleto", "chat")
        assert (vs["cv2"]["file_key"], vs["cv2"]["estado"], vs["cv2"]["change_note"]) == \
            ("o1/c1/x_plan.pdf.v2", "vigente", "segunda")
        assert vs[m._id("v", "ea1")]["file_key"] == "documents/o1/expense-g1/v1/ticket.pdf"   # misma clave
        assert vs[m._id("v", "ea1")]["almacen"] == "documentos"
        assert vs[m._id("cabeza", "ca2")]["file_key"] == "o1/c1/sin.pdf"   # sin versiones: su cabeza
        en = q("SELECT * FROM documentos_enlaces")
        alm = {e["entidad"]: e for e in en if e["documento_id"] == "doc-alm"}
        assert alm["alm_asset"]["id"] == "aa1" and alm["alm_acta"]["rol"] == "photo"
        assert any(e["entidad"] == "user" and e["rol"] == "dueno" and e["documento_id"] == "na1" for e in en)
        assert {t["modulo"] for t in q("SELECT * FROM documentos_tipos")} >= {"gastos", "chat", "proveedores"}
        fks = sa.inspect(c).get_foreign_keys("collaboration_moderation_cases")
        assert any(fk["referred_table"] == "documents" for fk in fks)
    _correr(motor, "downgrade")
    with motor.connect() as c:
        despues = {t: sorted((tuple(sorted(dict(r).items())) for r in c.execute(sa.text(f"SELECT * FROM {t}")).mappings()), key=repr)
                   for t in m.ORIGENES}
        q = lambda s: [dict(r) for r in c.execute(sa.text(s)).mappings()]  # noqa: E731
        assert [d["id"] for d in q("SELECT id FROM documents")] == ["doc-alm"]
        assert q("SELECT * FROM documentos_enlaces") == []
        assert "modulo" not in {col["name"] for col in sa.inspect(c).get_columns("documents")}
    for t in m.ORIGENES:
        claves = {fila[0][1] if fila[0][0] == "id" else None for fila in antes[t]}
        assert len(despues[t]) == len(antes[t]), t
        ids_despues = {dict(f)["id"] for f in despues[t]}
        assert {dict(f)["id"] for f in antes[t]} == ids_despues, (t, claves)
        for a, d in zip(sorted(antes[t], key=lambda f: dict(f)["id"]), sorted(despues[t], key=lambda f: dict(f)["id"])):
            a, d = dict(a), dict(d)
            for k in ("organization_id", "storage_key", "file_key", "name", "filename", "title", "kind", "doc_type",
                      "expense_id", "page_id", "owner_id", "conversation_id", "message_id", "project_id",
                      "subcontractor_id", "document_id", "asset_id", "act_id", "invoice_id", "version", "sha256",
                      "document_type", "signature_ip", "signed_pdf_sha256", "preview_key", "text_index", "notes"):
                if k in a:
                    assert a[k] == d[k], (t, a["id"], k, a[k], d[k])


def test_257_si_no_cuadra_no_borra_nada(tmp_path, monkeypatch):
    m = _migracion()
    motor = _base_257(tmp_path)

    def _falla(*_a, **_k):
        raise m.MigracionNoCuadra("simulado")

    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    monkeypatch.setattr(m, "_comprobar", _falla)
    with pytest.raises(m.MigracionNoCuadra):
        with motor.begin() as c:
            with Operations.context(MigrationContext.configure(c)):
                m.upgrade()
    with motor.connect() as c:
        assert set(m.ORIGENES) <= set(sa.inspect(c).get_table_names())
