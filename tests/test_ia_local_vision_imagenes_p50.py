"""PENDIENTE 50 (09-12-2026, docs/DOCUMENTOS.md §29): IA local para lo confidencial, visión de imágenes y fotogramas,
búsqueda de imágenes, tablas de PDF y datos personales antes de indexar.

Con dobles de `call_ai` (ningún proveedor real en la prueba) y de los modelos de imagen; ffmpeg, pdfplumber y
reportlab reales si están (si no, el test se salta y lo dice).
"""
from __future__ import annotations

import importlib.util
import io
import pathlib
import re
import shutil

import pytest

from tests.conftest import auth

RAIZ = pathlib.Path(__file__).resolve().parents[1]
DOCS = "/api/v1/documents"
ORG = "1"


# ── Utilidades ───────────────────────────────────────────────────────────────

class _IA:
    def __init__(self, respuesta="Un esquema técnico de una turbina con su texto."):
        self.respuesta, self.llamadas = respuesta, []

    def __call__(self, db, messages, system=None, **kw):
        self.llamadas.append({"messages": messages, "system": system, **kw})
        return self.respuesta


@pytest.fixture
def ia(monkeypatch):
    doble = _IA()
    monkeypatch.setattr("app.services.ai_provider_service.call_ai", doble)
    monkeypatch.setattr("app.api.v1.endpoints.documents.call_ai", doble)   # el resumen lo importa arriba
    return doble


@pytest.fixture
def sin_modelo_de_imagen(monkeypatch):
    monkeypatch.setattr("app.services.conocimiento.vectores._modelo_de_imagen", lambda nombre: None)


def _png(color=(200, 30, 30), lado=64) -> bytes:
    from PIL import Image
    salida = io.BytesIO()
    Image.new("RGB", (lado, lado), color).save(salida, format="PNG")
    return salida.getvalue()


def _subir(client, token, titulo, contenido, nombre, mime, **form):
    r = client.post(f"{DOCS}/upload", files={"file": (nombre, contenido, mime)}, data={"title": titulo, **form},
                    headers=auth(token))
    assert r.status_code == 200, r.text
    return r.json()["id"]


def _indexar(db, doc_id):
    from app.db.contexto_de_tenant import con_empresa
    from app.services.conocimiento import indice
    with con_empresa(db, ORG):
        r = indice.indexar(db, ORG, "documento", doc_id, forzar=True)
        db.commit()
    return r


def _proveedor(db, tipo="ollama", base="http://127.0.0.1:11434", modelo="llama3", defecto=False):
    from app.db.contexto_de_tenant import con_empresa
    from app.models.ai_providers import AIProvider, AIProviderStatus
    with con_empresa(db, ORG):
        p = AIProvider(organization_id=ORG, name=f"P-{tipo}", provider=tipo, status=AIProviderStatus.active,
                       is_active=True, default_model=modelo, api_base_url=base, is_default=defecto)
        db.add(p)
        db.commit()
        return p.id


def _estado(db, doc_id):
    from app.models.conocimiento import ConocimientoIndexado as E
    db.expire_all()
    return db.query(E).filter(E.fuente == "documento", E.fuente_id == doc_id).one()


def _fragmentos(db, doc_id):
    from app.models.conocimiento import ConocimientoFragmento as F
    return db.query(F).filter(F.fuente == "documento", F.fuente_id == doc_id).order_by(F.orden).all()


def _ajuste(monkeypatch, **valores):
    """Ajustes del índice por empresa sin tocar la base (el resto, su defecto)."""
    from app.services.conocimiento import ajustes
    original = ajustes._crudo
    monkeypatch.setattr(ajustes, "_crudo", lambda db, clave, org: valores[clave] if clave in valores
                        else original(db, clave, org))


# ── Catálogo y regla única de D6 ─────────────────────────────────────────────

def test_la_opcion_local_por_defecto_sale_del_catalogo_y_solo_si_el_tipo_la_tiene():
    from app.services.ai_provider_service.catalogo import LOCALES_POR_DEFECTO, modelo_local_por_defecto
    assert {"chat", "vision", "imagen", "imagen_texto"} <= set(LOCALES_POR_DEFECTO)
    assert modelo_local_por_defecto("vision", "ollama") == LOCALES_POR_DEFECTO["vision"]
    assert modelo_local_por_defecto("vision", "vllm") == ""        # servidor compatible sin lista: manda el suyo


def test_para_clasificacion_interno_externo_confidencial_solo_local(db):
    from app.db.contexto_de_tenant import con_empresa
    from app.services.ai_provider_service.catalogo import LOCALES_POR_DEFECTO
    from app.services.conocimiento.proveedores import para_clasificacion
    with con_empresa(db, ORG):
        assert para_clasificacion(db, ORG, "interno").permitido is True
        assert para_clasificacion(db, ORG, "confidencial").permitido is False      # sin local, nada
    local = _proveedor(db)
    with con_empresa(db, ORG):
        chat = para_clasificacion(db, ORG, "confidencial")
        vision = para_clasificacion(db, ORG, "restringido", "vision")
    assert chat.local and chat.proveedor.id == local and chat.modelo == "llama3"       # el del proveedor
    assert vision.local and vision.modelo == LOCALES_POR_DEFECTO["vision"]             # el de visión del catálogo


def test_el_resumen_de_lo_confidencial_va_solo_a_la_ia_local(client, db, admin_token, ia):
    doc = _subir(client, admin_token, "Oferta", b"El precio pactado es 1000 euros.", "o.txt", "text/plain",
                 clasificacion="confidencial")
    assert client.get(f"{DOCS}/{doc}/acceso", headers=auth(admin_token)).json()["data"]["ia_local_disponible"] is False
    local = _proveedor(db)
    acceso = client.get(f"{DOCS}/{doc}/acceso", headers=auth(admin_token)).json()["data"]
    assert acceso["ia_externa_permitida"] is False and acceso["ia_local_disponible"] is True
    ia.respuesta = "Resumen local."
    r = client.post(f"{DOCS}/{doc}/ai-summary", headers=auth(admin_token))
    assert r.status_code == 200, r.text
    assert ia.llamadas[-1]["provider_id"] == local and ia.llamadas[-1]["respaldo"] is False
    ia.respuesta = "⚠️ AI provider error: Ollama 500"
    r = client.post(f"{DOCS}/{doc}/ai-summary", headers=auth(admin_token))
    assert r.status_code == 503                         # la local falla: no se prueba otra ni se guarda el aviso


def test_la_pregunta_con_ia_local_usa_su_modelo(client, db, admin_token, ia):
    _proveedor(db, modelo="")
    doc = _subir(client, admin_token, "Nómina", b"El salario base es 30000.", "n.txt", "text/plain",
                 clasificacion="confidencial")
    _indexar(db, doc)
    ia.respuesta = "Son 30000 [1]."
    r = client.post("/api/v1/conocimiento/preguntar", json={"pregunta": "salario base"}, headers=auth(admin_token))
    assert r.status_code == 200 and r.json()["data"]["modo"] == "local"
    from app.services.ai_provider_service.catalogo import LOCALES_POR_DEFECTO
    assert ia.llamadas[-1]["model"] == LOCALES_POR_DEFECTO["chat"]     # sin modelo propio: la opción local de partida


# ── Visión ───────────────────────────────────────────────────────────────────

def test_una_imagen_interna_se_describe_con_el_proveedor_con_vision_y_se_indexa(client, db, admin_token, ia,
                                                                                 sin_modelo_de_imagen):
    externo = _proveedor(db, tipo="openai", base="https://api.example.com/v1", modelo="m", defecto=True)
    doc = _subir(client, admin_token, "Plano", _png(), "plano.png", "image/png")
    r = _indexar(db, doc)
    llamada = ia.llamadas[-1]
    assert llamada["provider_id"] == externo and llamada["respaldo"] is False and llamada["module"] == "conocimiento"
    adjunto = llamada["messages"][0]["adjuntos"][0]
    assert adjunto["media"] == "image/jpeg" and adjunto["datos"]
    textos = " ".join(f.texto for f in _fragmentos(db, doc))
    assert "[imagen] Un esquema técnico de una turbina" in textos
    est = _estado(db, doc)
    assert est.analisis["imagenes"] == 1 and est.analisis["descritas"] == 1 and est.analisis["vision_local"] is False
    assert "sin_modelo_de_imagen" in (est.error or "") and r["estado"] == "indexado"


def test_D6_una_imagen_confidencial_no_va_a_un_proveedor_externo(client, db, admin_token, ia, sin_modelo_de_imagen):
    _proveedor(db, tipo="openai", base="https://api.example.com/v1", modelo="m", defecto=True)
    doc = _subir(client, admin_token, "Foto del prototipo", _png(), "p.png", "image/png", clasificacion="confidencial")
    _indexar(db, doc)
    assert ia.llamadas == []
    assert "sin_vision_local" in (_estado(db, doc).error or "")
    local = _proveedor(db)
    _indexar(db, doc)
    from app.services.ai_provider_service.catalogo import LOCALES_POR_DEFECTO
    assert ia.llamadas[-1]["provider_id"] == local and ia.llamadas[-1]["respaldo"] is False
    assert ia.llamadas[-1]["model"] == LOCALES_POR_DEFECTO["vision"]
    assert _estado(db, doc).analisis["vision_local"] is True


def test_sin_vision_no_se_llama_y_con_el_tope_de_gasto_se_para(client, db, admin_token, monkeypatch,
                                                                sin_modelo_de_imagen):
    from app.services.ai_provider_service.gasto import PresupuestoDeIAAgotado
    _proveedor(db, tipo="openai", base="https://api.example.com/v1", modelo="m", defecto=True)
    llamadas = []

    def agotado(*a, **k):
        llamadas.append(1)
        raise PresupuestoDeIAAgotado("tope")
    monkeypatch.setattr("app.services.ai_provider_service.call_ai", agotado)
    doc = _subir(client, admin_token, "Foto", _png(), "f.png", "image/png")
    _indexar(db, doc)
    assert llamadas == [1] and "vision_tope_de_gasto" in (_estado(db, doc).error or "")
    _ajuste(monkeypatch, CONOCIMIENTO_VISION=False)
    _indexar(db, doc)
    assert llamadas == [1]


# ── Búsqueda de imágenes ─────────────────────────────────────────────────────

class _ModeloDeImagen:
    """Doble CLIP: una imagen se codifica por su color dominante y un texto por las palabras de color."""

    def encode(self, entradas, **_):
        salida = []
        for e in entradas:
            if isinstance(e, str):
                bajo = e.lower()
                salida.append([1.0 if "rojo" in bajo else 0.0, 1.0 if "azul" in bajo else 0.0, 0.01])
            else:
                r, _g, b = e.convert("RGB").getpixel((0, 0))
                salida.append([r / 255, b / 255, 0.01])
        return salida


def test_las_imagenes_se_encuentran_por_texto_con_el_mismo_filtro_de_permisos(client, db, admin_token, dev_token,
                                                                             monkeypatch, ia):
    from app.services.conocimiento import vectores
    monkeypatch.setattr(vectores, "_modelo_de_imagen", lambda nombre: _ModeloDeImagen())
    _ajuste(monkeypatch, CONOCIMIENTO_VISION=False)
    rojo = _subir(client, admin_token, "Pieza A", _png((230, 10, 10)), "a.png", "image/png")
    azul = _subir(client, admin_token, "Pieza B", _png((10, 10, 230)), "b.png", "image/png")
    for d in (rojo, azul):
        _indexar(db, d)
    frag = [f for f in _fragmentos(db, rojo) if (f.modelo_vector or "").startswith("imagen:local:")]
    assert len(frag) == 1 and frag[0].pagina == 1
    r = client.get("/api/v1/conocimiento/buscar", params={"q": "color rojo"}, headers=auth(admin_token))
    items = r.json()["data"]["items"]
    assert items and items[0]["documento_id"] == rojo and items[0]["origen"] == "imagen"
    assert azul not in {i["documento_id"] for i in items}            # por debajo del umbral de imagen
    # Quien no puede leer los documentos no los encuentra tampoco por imagen.
    r = client.get("/api/v1/conocimiento/buscar", params={"q": "color rojo"}, headers=auth(dev_token))
    assert rojo not in {i["documento_id"] for i in r.json()["data"]["items"]}


def test_sin_modelo_de_imagen_la_busqueda_sigue_por_texto(db):
    from app.services.conocimiento import vectores
    vectores._MODELOS_DE_IMAGEN["__no_existe__"] = None
    assert vectores._modelo_de_imagen("__no_existe__") is None
    from app.db.contexto_de_tenant import con_empresa
    from app.services.conocimiento.buscar import vectores_de_consulta
    with con_empresa(db, ORG):
        consultas = vectores_de_consulta(db, ORG, "rojo")
    assert not [f for f in consultas if f.startswith("imagen:")] or vectores._modelo_de_imagen(
        vectores.modelos_de_imagen(db, ORG)[1]) is not None


# ── Fotogramas ───────────────────────────────────────────────────────────────

@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="sin ffmpeg en este equipo")
def test_fotogramas_de_un_video_con_su_segundo(tmp_path):
    import subprocess  # nosec B404
    from app.services.conocimiento.vision import fotogramas
    video = tmp_path / "v.mp4"
    subprocess.run([shutil.which("ffmpeg"), "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=duration=4:size=64x64:rate=5",  # nosec B603 B607
                    "-pix_fmt", "yuv420p", str(video)], check=True)
    imagenes, aviso = fotogramas(video.read_bytes(), "v.mp4", cada=2, maximo=5)
    assert aviso is None and [i.segundo for i in imagenes] == [1.0, 3.0]
    assert all(i.mime == "image/jpeg" and i.datos[:2] == b"\xff\xd8" for i in imagenes)
    imagenes, _ = fotogramas(video.read_bytes(), "v.mp4", cada=1, maximo=2)
    assert len(imagenes) == 2                                       # tope por documento


def test_sin_ffmpeg_los_fotogramas_avisan(monkeypatch):
    from app.services.conocimiento import vision
    monkeypatch.setattr(vision.shutil, "which", lambda b: None)
    assert vision.fotogramas(b"x", "v.mp4", 30, 5) == ([], "fotogramas_sin_ffmpeg")


def test_un_video_transcrito_suma_sus_fotogramas_citables_por_segundo(db, monkeypatch, ia, sin_modelo_de_imagen):
    from types import SimpleNamespace
    from app.services.conocimiento import vision
    from app.services.conocimiento.extraer import Bloque, Extraccion, Imagen
    from app.services.conocimiento.fuentes import documento
    monkeypatch.setattr(vision, "fotogramas", lambda raw, nombre, cada, maximo: ([Imagen(_png(), "image/png", segundo=15.0)], None))
    monkeypatch.setattr("app.services.s3_service.file_storage.get_file_bytes", lambda k: b"video")
    version = SimpleNamespace(file_name="r.mp4", file_mime_type="video/mp4", file_size=10, file_key="k")
    hecha = Extraccion([Bloque("hola", segundo_ini=0.0, segundo_fin=5.0)], "stt")
    salida = documento._con_fotogramas(db, ORG, version, hecha)
    assert [i.segundo for i in salida.imagenes] == [15.0]
    audio = SimpleNamespace(file_name="r.mp3", file_mime_type="audio/mpeg", file_size=10, file_key="k")
    assert documento._con_fotogramas(db, ORG, audio, Extraccion()).imagenes == []


# ── Tablas de PDF ────────────────────────────────────────────────────────────

def _pdf_con_tabla() -> bytes:
    pytest.importorskip("reportlab")
    from reportlab.lib.pagesizes import A4
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Table, TableStyle
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib import colors
    salida = io.BytesIO()
    tabla = Table([["Pieza", "Precio", "Plazo"], ["Turbina", "1200", "30 días"], ["Rotor", "800", "15 días"]])
    tabla.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.black)]))
    SimpleDocTemplate(salida, pagesize=A4).build([Paragraph("Tarifa de piezas", getSampleStyleSheet()["Normal"]), tabla])
    return salida.getvalue()


def test_las_tablas_de_pdf_se_leen_fila_a_fila_con_sus_columnas():
    pytest.importorskip("pdfplumber")
    from app.services.conocimiento.extraer import extraer
    raw = _pdf_con_tabla()
    e = extraer(raw, "t.pdf", "application/pdf", paginas_max=5, ocr_paginas_max=0, tablas=True)
    filas = [b.texto for b in e.bloques if "Precio:" in b.texto]
    assert filas == ["Pieza: Turbina | Precio: 1200 | Plazo: 30 días", "Pieza: Rotor | Precio: 800 | Plazo: 15 días"]
    assert e.tablas == 2 and e.extractor.endswith("+tablas") and all(b.pagina == 1 for b in e.bloques)
    sin = extraer(raw, "t.pdf", "application/pdf", paginas_max=5, ocr_paginas_max=0, tablas=False)
    assert sin.tablas == 0 and not [b for b in sin.bloques if "Precio:" in b.texto]


def test_sin_pdfplumber_las_tablas_avisan_y_el_texto_sigue(monkeypatch):
    import builtins
    from app.services.conocimiento import extraer as modulo
    real = builtins.__import__
    monkeypatch.setattr(builtins, "__import__", lambda n, *a, **k: (_ for _ in ()).throw(ImportError(n))
                        if n == "pdfplumber" else real(n, *a, **k))
    e = modulo.extraer(_pdf_con_tabla(), "t.pdf", "application/pdf", paginas_max=5, ocr_paginas_max=0, tablas=True)
    assert e.aviso == "tablas_pdf_sin_pdfplumber" and "Tarifa de piezas" in e.texto


# ── Datos personales antes de indexar ────────────────────────────────────────

_PERSONAL = b"Contacto: ana.lopez@example.com, DNI 12345678Z. El pedido sale el lunes."


def test_detectar_cuenta_por_tipo_y_no_manda_el_texto_a_vectores_externos(client, db, admin_token, monkeypatch):
    from app.services.conocimiento import vectores
    enviados = []
    monkeypatch.setattr(vectores, "proveedor_configurado", lambda db, org: "ia")
    monkeypatch.setattr(vectores, "_proveedor_de_ia", lambda db, org: type("P", (), {
        "provider": "openai", "api_base_url": "https://api.example.com/v1", "name": "Externo", "id": "x"})())
    monkeypatch.setattr(vectores, "_llamar_endpoint", lambda p, m, t: (enviados.extend(t) or [[1.0]] * len(t), 0))
    monkeypatch.setattr(vectores, "_codificar_local", lambda textos: (None, None))
    _ajuste(monkeypatch, CONOCIMIENTO_VECTORES_MODELO="emb")
    doc = _subir(client, admin_token, "Pedido", _PERSONAL, "p.txt", "text/plain")
    _indexar(db, doc)
    est = _estado(db, doc)
    assert est.analisis["datos_personales"] == {"email": 1, "dni_nie": 1}
    assert est.analisis["datos_personales_modo"] == "detectar"
    assert enviados == []                                   # tratado como confidencial: no sale a un externo
    assert "ana.lopez@example.com" in " ".join(f.texto for f in _fragmentos(db, doc))   # detectar no cambia el texto
    limpio = _subir(client, admin_token, "Pedido 2", b"El pedido sale el lunes.", "q.txt", "text/plain")
    _indexar(db, limpio)
    assert enviados and _estado(db, limpio).analisis["datos_personales"] == {}


def test_enmascarar_quita_el_dato_del_indice_y_la_estado_lo_dice(client, db, admin_token, monkeypatch):
    _ajuste(monkeypatch, CONOCIMIENTO_DATOS_PERSONALES="enmascarar")
    doc = _subir(client, admin_token, "Pedido", _PERSONAL, "p.txt", "text/plain")
    _indexar(db, doc)
    texto = " ".join(f.texto for f in _fragmentos(db, doc))
    assert "ana.lopez@example.com" not in texto and "12345678Z" not in texto
    assert "[EMAIL]" in texto and "[ID_DOC]" in texto
    r = client.get(f"/api/v1/conocimiento/documentos/{doc}/estado", headers=auth(admin_token))
    assert r.json()["data"]["detalle"]["analisis"]["datos_personales"] == {"email": 1, "dni_nie": 1}


def test_no_no_mira_los_datos_personales(client, db, admin_token, monkeypatch):
    _ajuste(monkeypatch, CONOCIMIENTO_DATOS_PERSONALES="no")
    doc = _subir(client, admin_token, "Pedido", _PERSONAL, "p.txt", "text/plain")
    _indexar(db, doc)
    assert _estado(db, doc).analisis["datos_personales"] == {}


# ── Estructura: ajustes, textos y migración ──────────────────────────────────

_AJUSTES = ("CONOCIMIENTO_VISION", "CONOCIMIENTO_VISION_PROVEEDOR_ID", "CONOCIMIENTO_VISION_MODELO",
            "CONOCIMIENTO_VISION_TOKENS_MAX", "CONOCIMIENTO_VISION_LADO_MAX", "CONOCIMIENTO_IMAGENES_MAX",
            "CONOCIMIENTO_FOTOGRAMAS_CADA_SEGUNDOS", "CONOCIMIENTO_IMAGEN_VECTORES", "CONOCIMIENTO_IMAGEN_MODELO",
            "CONOCIMIENTO_IMAGEN_MODELO_TEXTO", "CONOCIMIENTO_UMBRAL_IMAGEN", "CONOCIMIENTO_TABLAS_PDF",
            "CONOCIMIENTO_DATOS_PERSONALES", "CONOCIMIENTO_DATOS_PERSONALES_CLASIFICACION",
            "CONOCIMIENTO_DATOS_PERSONALES_TIPOS")


def test_ajustes_nuevos_en_config_en_vivo_y_en_las_tres_lenguas_de_la_pantalla():
    from app.core.config import settings
    from app.services.settings_service import RUNTIME_FLAG_GROUPS
    en_vivo = {k for k, _, _ in RUNTIME_FLAG_GROUPS["conocimiento"]}
    pantalla = (RAIZ / "frontend/src/components/documentos/ConfigDocumentos.tsx").read_text(encoding="utf-8")
    for clave in _AJUSTES:
        assert hasattr(settings, clave) and clave in en_vivo and f"'{clave}'" in pantalla, clave
        for lengua in ("es", "en", "zh"):
            texto = (RAIZ / f"frontend/src/i18n/langs/{lengua}.mjs").read_text(encoding="utf-8")
            assert f"ajuste_{clave}:" in texto and f"ajuste_{clave}_ayuda:" in texto, (clave, lengua)


def test_avisos_del_indice_traducidos_en_las_tres_lenguas():
    avisos = ("sin_vision_local", "sin_proveedor_de_vision", "vision_fallida", "vision_tope_de_gasto",
              "sin_modelo_de_imagen", "imagenes_truncadas", "imagen_ilegible", "fotogramas_sin_ffmpeg",
              "fotogramas_fallidos", "tablas_pdf_sin_pdfplumber", "tablas_pdf_fallidas")
    for lengua in ("es", "en", "zh"):
        texto = (RAIZ / f"frontend/src/i18n/langs/{lengua}.mjs").read_text(encoding="utf-8")
        for a in avisos:
            assert re.search(rf"\bindice_aviso_{a}:", texto), (a, lengua)


def _m282():
    spec = importlib.util.spec_from_file_location("m282", RAIZ / "alembic/versions/282_analisis_del_indice.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_migracion_282_autonoma_una_cabeza_e_igual_que_los_modelos():
    from app.db.base import Base
    import app.models  # noqa: F401
    m = _m282()
    src = (RAIZ / "alembic/versions/282_analisis_del_indice.py").read_text(encoding="utf-8")
    assert "app.services" not in src and "app.models" not in src
    assert "analisis" in Base.metadata.tables["conocimiento_indexados"].c
    assert Base.metadata.tables["documents"].c["estado_indice"].type.length == 30
    hijas = [p.name for p in (RAIZ / "alembic/versions").glob("*.py")
             if re.search(rf'^down_revision\s*=\s*"{m.down_revision}"', p.read_text(encoding="utf-8"), re.M)]
    assert hijas == ["282_analisis_del_indice.py"]
    # De la 282 cuelga la 286 (PENDIENTE 51; la 285 del PENDIENTE 59 va detrás de la 286); ninguna otra.
    assert [p.name for p in (RAIZ / "alembic/versions").glob("*.py")
            if re.search(rf'^down_revision\s*=\s*"{m.revision}"', p.read_text(encoding="utf-8"), re.M)] \
        in ([], ["286_grabacion_de_llamadas_en_el_servidor.py"])


def test_migracion_282_sube_y_baja_en_sqlite():
    import sqlalchemy as sa
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    m = _m282()
    motor = sa.create_engine("sqlite://")
    with motor.begin() as conn:
        md = sa.MetaData()
        sa.Table("conocimiento_indexados", md, sa.Column("id", sa.String(36), primary_key=True))
        sa.Table("documents", md, sa.Column("id", sa.String(36), primary_key=True),
                 sa.Column("estado_indice", sa.String(20)))
        md.create_all(conn)
        conn.execute(sa.text("INSERT INTO documents (id, estado_indice) VALUES ('d', 'indexado')"))
        m.op = Operations(MigrationContext.configure(conn))
        m.upgrade()
        m.upgrade()                                                       # idempotente
        insp = sa.inspect(conn)
        assert "analisis" in {c["name"] for c in insp.get_columns("conocimiento_indexados")}
        assert {c["name"]: c["type"].length for c in insp.get_columns("documents")}["estado_indice"] == 30
        m.downgrade()
        m.downgrade()                                                     # idempotente
        insp = sa.inspect(conn)
        assert "analisis" not in {c["name"] for c in insp.get_columns("conocimiento_indexados")}
        assert {c["name"]: c["type"].length for c in insp.get_columns("documents")}["estado_indice"] == 20
        assert conn.execute(sa.text("SELECT estado_indice FROM documents")).scalar() == "indexado"
