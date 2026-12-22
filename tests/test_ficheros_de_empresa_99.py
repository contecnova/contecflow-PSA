"""La baja de una empresa borra también sus ficheros de los almacenes (PENDIENTE 99, RGPD).

Lo que se mide:
- la purga borra los ficheros de la empresa (los de sus columnas y lo que quede en sus carpetas, en los tres
  almacenes) y NO los de otra empresa, ni una clave que también apunta otra empresa;
- un fichero que no se puede borrar no para la purga: las filas se van, el resto de ficheros también, y el fallo
  se cuenta (y la tarea diaria no queda en SUCCESS);
- con un bloqueo legal activo no se borra nada, ni filas ni ficheros;
- vigilante: toda columna con nombre de clave de almacén está declarada en `COLUMNAS_CON_FICHERO` y todo fichero de
  `app/` que escribe en un almacén dice en qué columna guarda la clave;
- `delete_prefix`: en disco solo borra la carpeta pedida (nunca fuera de la raíz) y en S3 recorre todas las páginas.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from app.models.documents import Document, DocumentVersion
from app.models.governance import LegalHold
from app.models.mfa import Organization
from app.models.white_label import OrgBranding
from tests.test_baja_y_entrar_como import _empresa

ORG = "org-baja"
RAIZ = Path(__file__).resolve().parents[1]


# ── Almacenes en memoria ─────────────────────────────────────────────────────────────────────────────────────────

class _Memoria:
    """Un almacén en memoria con los métodos de los tres (documentos, chat y reuniones)."""

    def __init__(self, claves=(), fallan=()):
        self.ficheros = {c: b"x" for c in claves}
        self.fallan = set(fallan)

    def _quitar(self, clave):
        if clave in self.fallan:
            raise RuntimeError("el almacén no responde")
        return self.ficheros.pop(clave, None) is not None

    def _quitar_carpeta(self, prefijo):
        dentro = [c for c in self.ficheros if c.startswith(prefijo) and c not in self.fallan]
        for c in dentro:
            del self.ficheros[c]
        return len(dentro)

    # documentos (`s3_service.file_storage`)
    def destinos_de_empresa(self, organization_id, db=None):
        return [self]

    def delete_file(self, clave, estricto=False, organization_id=None):
        return self._quitar(clave)

    def delete_prefix(self, prefijo, organization_id=None):
        return self._quitar_carpeta(prefijo)

    # chat (`collaboration._storage.storage`)
    def delete(self, clave, estricto=False):
        self._quitar(clave)

    # reuniones (`reuniones.almacen`)
    borrar = _quitar
    borrar_prefijo = _quitar_carpeta


@pytest.fixture()
def almacenes(monkeypatch):
    from app.services import ficheros_de_empresa, s3_service

    def preparar(documentos=(), chat=(), reuniones=(), fallan=()):
        docs, conv, audio = _Memoria(documentos, fallan), _Memoria(chat, fallan), _Memoria(reuniones, fallan)
        monkeypatch.setattr(s3_service, "file_storage", docs)
        monkeypatch.setattr(ficheros_de_empresa, "_almacen_del_chat", lambda: conv)
        monkeypatch.setattr(ficheros_de_empresa, "_almacen_de_reuniones", lambda: audio)
        return docs, conv, audio
    return preparar


def _version(db, org, clave, almacen="documentos"):
    doc = Document(organization_id=org, title=f"Doc {clave[-12:]}")
    db.add(doc)
    db.flush()
    db.add(DocumentVersion(organization_id=org, document_id=doc.id, version_num=1, file_key=clave,
                           file_name="f.pdf", almacen=almacen))


#: Claves de la empresa que se va (en sus columnas) y de la otra (org «1»).
DE_LA_EMPRESA = {"doc": f"documents/{ORG}/d1/v1/a.pdf", "antigua": "documents/dleg/v1/old.pdf",
                 "logo": f"documents/{ORG}/marca/v1/logo.png", "chat": f"{ORG}/conv/x.png"}
SIN_FILA = f"documents/{ORG}/pending/v1/huerfano.bin"          # sin fila: lo barre la carpeta
COMPARTIDA = "documents/compartido/v1/c.pdf"                   # la apuntan las dos empresas
DE_OTRA = "documents/1/d2/v1/b.pdf"


def _datos(db):
    _empresa(db)
    _version(db, ORG, DE_LA_EMPRESA["doc"])
    _version(db, ORG, DE_LA_EMPRESA["antigua"])
    _version(db, ORG, DE_LA_EMPRESA["chat"], almacen="chat")
    _version(db, ORG, COMPARTIDA)
    _version(db, "1", COMPARTIDA)
    _version(db, "1", DE_OTRA)
    db.add(OrgBranding(organization_id=ORG, logo_clave=DE_LA_EMPRESA["logo"]))
    db.commit()


def test_la_purga_borra_los_ficheros_de_la_empresa_y_no_los_de_otra(db, almacenes):
    from app.services.baja_de_empresa_service import purgar
    _datos(db)
    docs, conv, audio = almacenes(
        documentos=[DE_LA_EMPRESA["doc"], DE_LA_EMPRESA["antigua"], DE_LA_EMPRESA["logo"], SIN_FILA, COMPARTIDA,
                    DE_OTRA],
        chat=[DE_LA_EMPRESA["chat"], f"{ORG}/conv/x.png.thumb.jpg", "1/conv/y.png"],
        reuniones=[f"{ORG}/r1/00001-a.webm", "1/r9/00001-b.webm"])

    resultado = purgar(db, ORG)

    assert set(docs.ficheros) == {COMPARTIDA, DE_OTRA}, "solo queda lo de la otra empresa y lo compartido"
    assert set(conv.ficheros) == {"1/conv/y.png"}
    assert set(audio.ficheros) == {"1/r9/00001-b.webm"}
    f = resultado["ficheros"]
    assert (f["claves"], f["borrados"], f["fallidos"], f["compartidos"]) == (4, 4, 0, 1)
    assert f["en_carpetas"] == 3, "el huérfano, la miniatura del chat y el audio sin fila"
    db.expire_all()
    assert db.get(Organization, ORG) is None


def test_un_fichero_que_no_se_borra_no_para_la_purga_y_se_cuenta(db, almacenes):
    from app.services import baja_de_empresa_service as baja
    from app.services.trabajos_de_fondo import FalloEnOrganizaciones
    from datetime import datetime, timedelta, timezone
    _datos(db)
    docs, _conv, _audio = almacenes(documentos=[DE_LA_EMPRESA["doc"], DE_LA_EMPRESA["logo"]],
                                    fallan=[DE_LA_EMPRESA["doc"]])
    org = db.get(Organization, ORG)
    org.is_active, org.deletion_purge_after = False, datetime.now(timezone.utc) - timedelta(minutes=1)
    db.commit()

    with pytest.raises(FalloEnOrganizaciones) as exc:
        baja.purgar_caducadas(db)

    assert set(docs.ficheros) == {DE_LA_EMPRESA["doc"]}, "el que falla sigue; el resto se borra"
    db.expire_all()
    assert db.get(Organization, ORG) is None, "las filas se borran igual"
    assert "ficheros sin borrar: 1" in exc.value.fallos[ORG]
    hecha = exc.value.resultados["hechas"][0]
    assert hecha["organization_id"] == ORG and hecha["files"]["fallidos"] == 1 and hecha["files"]["borrados"] == 3


def test_con_bloqueo_legal_no_se_borra_ningun_fichero(db, almacenes):
    from app.services.baja_de_empresa_service import BloqueoLegalImpidePurga, purgar
    _datos(db)
    db.add(LegalHold(organization_id=ORG, case_reference="CASO-99", entity="*", field="user_id", value="u-baja"))
    db.commit()
    todas = list(DE_LA_EMPRESA.values())
    docs, conv, _audio = almacenes(documentos=todas, chat=[DE_LA_EMPRESA["chat"]])

    with pytest.raises(BloqueoLegalImpidePurga):
        purgar(db, ORG)

    assert set(docs.ficheros) == set(todas) and set(conv.ficheros) == {DE_LA_EMPRESA["chat"]}
    db.rollback()
    assert db.get(Organization, ORG) is not None


def test_los_destinos_se_fijan_con_la_sesion_tambien_el_propio_de_la_empresa(db):
    """La purga los lee ANTES de borrar las filas y sin la caché: después su configuración ya no existe."""
    from app.services import almacen_por_empresa as alm
    from app.services.integration_credentials_service import set_credential
    from app.services.s3_service import file_storage
    _empresa(db)
    for campo, valor in (("bucket", "empresa-baja"), ("access_key", "AK-baja"), ("secret_key", "SK-baja")):
        set_credential(db, alm.PROVEEDOR, campo, valor, ORG, updated_by="admin-test-id")
    db.commit()
    alm.olvidar()
    destinos = file_storage.destinos_de_empresa(ORG, db=db)
    assert len(destinos) == 2 and destinos[0] is file_storage.plataforma
    assert getattr(destinos[1], "bucket", None) == "empresa-baja"


# ── Vigilante de columnas ────────────────────────────────────────────────────────────────────────────────────────

#: Nombre de columna que suena a clave de un almacén de ficheros.
PATRON = re.compile(r"((^|_)(file|storage|s3|object|blob)_key$)"
                    r"|(^(pdf|logo|contenido|fichero|archivo|adjunto|foto|imagen|audio|video|grabacion|miniatura"
                    r"|certificado|documento|evidencia|firma)_clave$)"
                    r"|(^clave_(del_)?(fichero|archivo|pdf|almacen|objeto)$)")

DV = "document_versions.file_key"
CARPETA = "(carpeta de la empresa: la barre PREFIJOS_DE_EMPRESA)"

#: Cada fichero de `app/` que escribe en un almacén y dónde queda la clave. Uno nuevo hace fallar el vigilante hasta
#: que se declare aquí y su columna en `COLUMNAS_CON_FICHERO` (o vaya bajo una carpeta de la empresa).
LLAMADORES = {
    "app/api/v1/endpoints/documents.py": (DV,),
    "app/services/alm_actas.py": (DV,),
    "app/services/almacen_migracion.py": (DV,),
    "app/services/auditorias/evidencias.py": (DV,),
    "app/services/ausencias/documentos.py": (DV,),
    "app/services/collaboration/_thumbnails.py": (CARPETA,),
    "app/services/collaboration/files.py": (DV,),
    "app/services/collaboration/portal_chat.py": (DV,),
    "app/services/cuaderno/adjuntos.py": (DV,),
    "app/services/demanda/documentos.py": (DV,),
    "app/services/gastos_avanzados.py": (DV,),
    "app/services/logotipo_de_empresa.py": ("org_brandings.logo_clave",),
    "app/services/portal_conversation_service/adjuntos.py": (DV,),
    "app/services/portal_conversation_service/grabacion_en_servidor.py": (DV,),
    "app/services/portal_servicio/comun.py": ("training_courses.contenido_clave", "user_certifications.pdf_clave"),
    "app/services/portal_valor/informes.py": ("portal_informes_ejecutivos.pdf_clave",),
    "app/services/proveedores/portal.py": (DV,),
    "app/services/reuniones/llamadas.py": ("ai_meeting_audio.storage_key",),
    "app/services/reuniones/servicio.py": ("ai_meeting_audio.storage_key", DV),
    "app/services/service_desk/adjuntos_de_canal.py": (DV,),
    "app/services/service_desk/chat_en_vivo.py": (DV,),
    "app/services/service_desk/inbound_mail.py": (DV,),
}

#: Los almacenes mismos, la prueba de conexión (escribe y borra al momento) y las semillas de la demo.
NO_SON_LLAMADORES = ("app/services/s3_service.py", "app/services/almacen_por_empresa.py",
                     "app/services/collaboration/_storage.py", "app/services/collaboration/_storage_s3.py",
                     "app/services/reuniones/almacen.py", "app/db/seed_parts/")

ESCRIBE = re.compile(r"\.(upload_file|put_bytes|save_bytes)\(|\bstorage\.save\(|\balmacen\.guardar\(")


def _declaradas():
    from app.services.ficheros_de_empresa import COLUMNAS_CON_FICHERO
    return {d.nombre for d in COLUMNAS_CON_FICHERO}


def test_la_lista_de_columnas_es_coherente_con_los_modelos():
    from app.db.base import Base
    from app.services.ficheros_de_empresa import ALMACENES, COLUMNAS_CON_FICHERO, PREFIJOS_DE_EMPRESA
    tablas = [d.tabla for d in COLUMNAS_CON_FICHERO]
    assert len(tablas) == len(set(tablas)), "una entrada por tabla: una consulta por tabla"
    for d in COLUMNAS_CON_FICHERO:
        t = Base.metadata.tables.get(d.tabla)
        assert t is not None and d.columna in t.c, d.nombre
        assert "organization_id" in t.c, f"{d.tabla}: sin empresa no se sabe de quién es"
        assert d.almacen in ALMACENES and (d.almacen_en is None or d.almacen_en in t.c), d.nombre
    assert set(PREFIJOS_DE_EMPRESA) == set(ALMACENES)
    assert all("{org}" in p and p.endswith("/") for ps in PREFIJOS_DE_EMPRESA.values() for p in ps)


def test_toda_columna_con_nombre_de_clave_de_almacen_esta_declarada():
    from app.db.base import Base
    candidatas = {f"{t.name}.{c.name}" for t in Base.metadata.sorted_tables for c in t.c if PATRON.search(c.name)}
    assert candidatas - _declaradas() == set(), "declárala en app/services/ficheros_de_empresa.py"
    assert _declaradas() <= candidatas, "el patrón debe reconocer las declaradas (si no, amplíalo)"


def test_todo_fichero_que_escribe_en_un_almacen_dice_donde_guarda_la_clave():
    escriben = set()
    for ruta in (RAIZ / "app").rglob("*.py"):
        rel = ruta.relative_to(RAIZ).as_posix()
        if rel.startswith(NO_SON_LLAMADORES) or rel in NO_SON_LLAMADORES:
            continue
        if ESCRIBE.search(ruta.read_text(encoding="utf-8")):
            escriben.add(rel)
    assert escriben - set(LLAMADORES) == set(), "fichero nuevo que escribe en un almacén: decláralo en LLAMADORES"
    assert set(LLAMADORES) - escriben == set(), "ya no escribe: quítalo de LLAMADORES"
    usadas = {c for cols in LLAMADORES.values() for c in cols if c != CARPETA}
    assert usadas <= _declaradas()


# ── Borrar una carpeta ───────────────────────────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("prefijo", ["", "/", "documents", "../", "documents/../", "documents//", "a/./"])
def test_un_prefijo_peligroso_se_rechaza(prefijo):
    from app.core.codigos_de_error import ErrorConCodigo
    from app.services.s3_service import validar_prefijo
    with pytest.raises(ErrorConCodigo):
        validar_prefijo(prefijo)


def test_en_disco_se_borra_solo_la_carpeta_de_la_empresa(tmp_path, monkeypatch):
    from app.services import s3_service
    monkeypatch.setattr(s3_service, "_LOCAL_UPLOAD_ROOT", tmp_path)
    for rel in ("documents/org-a/d1/v1/a.pdf", "documents/org-a/marca/v1/l.png", "documents/org-b/d2/v1/b.pdf"):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_bytes(b"x")
    local = s3_service.LocalFileStorage()
    assert local.delete_prefix("documents/org-a/") == 2
    assert not (tmp_path / "documents/org-a").exists() and (tmp_path / "documents/org-b/d2/v1/b.pdf").exists()
    assert local.delete_prefix("documents/org-a/") == 0


class _ClienteS3:
    def __init__(self, paginas, errores=()):
        self.paginas, self.errores, self.borrados = paginas, list(errores), []

    def get_paginator(self, nombre):
        assert nombre == "list_objects_v2"
        cliente = self

        class _P:
            def paginate(self, Bucket, Prefix):
                return [{"Contents": [{"Key": k} for k in pagina if k.startswith(Prefix)]} for pagina in cliente.paginas]
        return _P()

    def delete_objects(self, Bucket, Delete):
        claves = [o["Key"] for o in Delete["Objects"]]
        fallan = [{"Key": k, "Code": "AccessDenied"} for k in claves if k in self.errores]
        self.borrados += [k for k in claves if k not in self.errores]
        return {"Errors": fallan} if fallan else {}


def test_en_s3_se_recorren_todas_las_paginas_y_un_fallo_se_dice():
    from app.services.s3_service import borrar_prefijo_s3
    cliente = _ClienteS3([["documents/o/1", "documents/o/2"], ["documents/o/3"], ["documents/x/9"]])
    assert borrar_prefijo_s3(cliente, "b", "documents/o/") == 3
    assert cliente.borrados == ["documents/o/1", "documents/o/2", "documents/o/3"]
    cliente = _ClienteS3([["documents/o/1", "documents/o/2"], ["documents/o/3"]], errores=["documents/o/2"])
    with pytest.raises(RuntimeError, match="1 objetos"):
        borrar_prefijo_s3(cliente, "b", "documents/o/")
    assert cliente.borrados == ["documents/o/1", "documents/o/3"], "sigue con las demás páginas"
