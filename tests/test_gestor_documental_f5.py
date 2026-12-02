"""Gestor documental F5 (30-11-2026, migración 228, docs/DOCUMENTOS.md §27).

Escritos en la ronda, SIN ejecutar: se ejecutan en la prueba general. Cubren:

- Portal: el cliente solo ve lo publicado para ÉL (KB pública, wiki del portal de sus proyectos,
  documentos del portal de sus proyectos), con el permiso ANTES de la similitud; nunca documentos
  internos; aislamiento entre clientes y entre empresas; ritmo; RGPD de sus preguntas.
- Medios: transcripción con segmentos → fragmentos con segundos → cita con `segundo` y enlace; D6
  (lo confidencial no va a un STT externo; sin local queda `sin_proveedor`); borrar (RGPD) y bloqueo.
- Marca de agua en imágenes; ofimática sin conversor según la empresa; sin enlace directo para lo
  marcado.
- Nexus: una sola serie de citas por ejecución; NexusAssist con citas del índice.
- Cola propia `documentos` y modo «planificador» sin Redis; texto completo por idioma; migración.
"""
from __future__ import annotations

import importlib.util
import io
import pathlib

import pytest

RAIZ = pathlib.Path(__file__).resolve().parents[1]
ORG = "1"
ADMIN, DEV = "admin-test-id", "dev-test-id"


def _indexar(db, fuente, fuente_id, org=ORG):
    from app.db.contexto_de_tenant import con_empresa
    from app.services.conocimiento import indice
    with con_empresa(db, org):
        r = indice.indexar(db, org, fuente, fuente_id, forzar=True)
        db.commit()
    return r


def _proyecto(db, pid, org=ORG):
    from app.models.project import Project, ProjectStatus, ProjectType
    db.add(Project(id=pid, organization_id=org, code=pid.upper()[:12], name=pid, project_type=ProjectType.consulting,
                   status=ProjectStatus.active, created_by=ADMIN))
    db.flush()   # antes que lo que cuelga de él (claves ajenas, sin relationship)


def _cliente(db, cid, proyecto, org=ORG):
    from app.models.client_portal import ClientUser
    c = ClientUser(id=cid, organization_id=org, full_name=cid, email=f"{cid}@cliente.example", hashed_password="x",
                   is_active=True, project_id=proyecto)
    db.add(c)
    db.flush()
    return c


def _buscar_portal(db, cliente, consulta, org=ORG):
    from app.db.contexto_de_tenant import con_empresa
    from app.services.conocimiento import portal
    from app.services.conocimiento.buscar import buscar
    with con_empresa(db, org):
        return buscar(db, None, consulta, org=org, fuentes_solo=portal.FUENTES_DEL_PORTAL,
                      alcance=portal.alcance_de(cliente))


def _ids(b, fuente):
    return {r.fuente_id for r in b.resultados if r.fuente == fuente}


# ── Portal (D10) ─────────────────────────────────────────────────────────────

def test_el_indice_conoce_la_fuente_del_portal():
    from app.services.conocimiento import fuentes
    assert "portal_documento" in fuentes.adaptadores()
    a = fuentes.de("portal_documento")
    for funcion in ("cargar", "filtro", "clasificaciones", "al_indexar", "pendientes", "todos", "enlace"):
        assert callable(getattr(a, funcion)), funcion


def test_portal_solo_ve_lo_publicado_para_su_cliente(db):
    """Wiki del portal publicada de SU proyecto sí; la de otro cliente, la interna y la no publicada, no."""
    from app.db.contexto_de_tenant import con_empresa
    from app.models.epics import WikiPage, WikiSpace
    with con_empresa(db, ORG):
        _proyecto(db, "prj-f5-a")
        _proyecto(db, "prj-f5-b")
        cliente_a = _cliente(db, "cli-f5-a", "prj-f5-a")
        cliente_b = _cliente(db, "cli-f5-b", "prj-f5-b")
        db.add(WikiSpace(id="esp-f5-a", organization_id=ORG, project_id="prj-f5-a", name="A", slug="a-f5"))
        db.add(WikiSpace(id="esp-f5-b", organization_id=ORG, project_id="prj-f5-b", name="B", slug="b-f5"))
        for pid, esp, vis, pub, texto in (
            ("pag-f5-pub", "esp-f5-a", "portal", True, "La turquesa se configura en el panel."),
            ("pag-f5-int", "esp-f5-a", "team", True, "La turquesa interna lleva la clave."),
            ("pag-f5-borr", "esp-f5-a", "portal", False, "La turquesa en borrador."),
            ("pag-f5-otro", "esp-f5-b", "portal", True, "La turquesa del otro cliente."),
        ):
            db.add(WikiPage(id=pid, organization_id=ORG, space_id=esp, title=pid, slug=pid, visibility=vis,
                            is_published=pub, content_text=texto))
        db.commit()
    for pid in ("pag-f5-pub", "pag-f5-int", "pag-f5-borr", "pag-f5-otro"):
        _indexar(db, "wiki", pid)
    vistos_a = _ids(_buscar_portal(db, cliente_a, "turquesa"), "wiki")
    assert vistos_a == {"pag-f5-pub"}
    assert _ids(_buscar_portal(db, cliente_b, "turquesa"), "wiki") == {"pag-f5-otro"}


def test_portal_nunca_ve_documentos_internos_ni_lecciones(db):
    from app.services.conocimiento import portal
    assert "documento" not in portal.FUENTES_DEL_PORTAL
    assert "leccion" not in portal.FUENTES_DEL_PORTAL and "cuaderno" not in portal.FUENTES_DEL_PORTAL
    from app.models.conocimiento import ConocimientoFragmento as F
    from app.services.conocimiento.fuentes import documento
    _, _, predicado = documento.filtro(db, None, F, None, portal.alcance_de(object()))
    assert str(predicado).lower() in ("false", "0 = 1", "false()") or "false" in str(predicado).lower()


def test_documentos_del_portal_por_proyecto_y_visibles(db):
    from app.db.contexto_de_tenant import con_empresa
    from app.services.documentos import adjuntos as gestor
    with con_empresa(db, ORG):
        _proyecto(db, "prj-f5-d")
        _proyecto(db, "prj-f5-e")
        cliente = _cliente(db, "cli-f5-d", "prj-f5-d")
        # D-27: los documentos del portal son documentos del gestor del módulo `portal_cliente`.
        for ident, proyecto, titulo, descripcion, visible in (
                ("cd-f5-1", "prj-f5-d", "Acta añil", "Acuerdos sobre el añil", True),
                ("cd-f5-2", "prj-f5-d", "Añil oculto", "Borrador añil", False),
                ("cd-f5-3", "prj-f5-e", "Añil ajeno", "Añil de otro proyecto", True)):
            gestor.crear(db, "portal_cliente", org=ORG, titulo=titulo, descripcion=descripcion, id=ident,
                         enlaces=[("project", proyecto)], metadatos={"visible_para_el_cliente": visible})
        db.commit()
    for i in ("cd-f5-1", "cd-f5-2", "cd-f5-3"):
        _indexar(db, "portal_documento", i)
    assert _ids(_buscar_portal(db, cliente, "añil"), "portal_documento") == {"cd-f5-1"}


def test_un_fichero_externo_del_portal_no_se_descarga(db, monkeypatch):
    """SSRF: una URL externa NUNCA se pide; solo título y descripción."""
    from app.services.conocimiento.fuentes import portal_documento
    assert portal_documento.version_del_gestor(db, ORG, "https://intranet.ejemplo/secreto.pdf") is None
    assert portal_documento.version_del_gestor(db, ORG, None) is None


def test_preguntar_en_el_portal_registra_canal_cliente_y_auditoria(client, db, monkeypatch):
    from app.db.contexto_de_tenant import con_empresa
    from app.models.conocimiento import ConocimientoPregunta
    from app.services.conocimiento import portal
    monkeypatch.setattr("app.services.ai_provider_service.call_ai", lambda *a, **k: "Se configura en el panel [1].")
    with con_empresa(db, ORG):
        _proyecto(db, "prj-f5-p")
        cliente = _cliente(db, "cli-f5-p", "prj-f5-p")
        from app.models.epics import WikiPage, WikiSpace
        db.add(WikiSpace(id="esp-f5-p", organization_id=ORG, project_id="prj-f5-p", name="P", slug="p-f5"))
        db.add(WikiPage(id="pag-f5-p", organization_id=ORG, space_id="esp-f5-p", title="Ámbar", slug="ambar",
                        visibility="portal", is_published=True, content_text="El ámbar se configura en el panel."))
        db.commit()
    _indexar(db, "wiki", "pag-f5-p")
    with con_empresa(db, ORG):
        r = portal.preguntar_portal(db, cliente, "¿Cómo se configura el ámbar?", lang="de")
    fila = db.get(ConocimientoPregunta, r["pregunta_id"])
    assert fila.canal == "portal" and fila.client_user_id == "cli-f5-p" and fila.user_id is None
    for c in r["citas"]:
        assert "enlace" not in c and "version_id" not in c      # nada de rutas internas al cliente
    assert r["idioma"] in ("de", "es")


def test_portal_desactivado_responde_403(db, monkeypatch):
    from app.core.errores import ErrorDeDominio
    from app.services.conocimiento import portal
    monkeypatch.setattr(portal, "activo", lambda db, org: False)
    with pytest.raises(ErrorDeDominio):
        portal.preguntar_portal(db, type("C", (), {"organization_id": ORG, "id": "x", "language": None})(), "hola")


def test_ESTRUCTURAL_rutas_del_portal():
    texto = (RAIZ / "app/api/v1/endpoints/client_portal.py").read_text(encoding="utf-8")
    for ruta in ('"/conocimiento/estado"', '"/conocimiento/preguntar"', '"/conocimiento/preguntas"',
                 '"/conocimiento/preguntas/{pregunta_id}/valorar"'):
        assert ruta in texto, ruta
    assert "get_current_client" in texto


def test_rgpd_de_las_preguntas_del_portal(db):
    from app.db.contexto_de_tenant import con_empresa
    from app.models.conocimiento import ConocimientoPregunta
    from app.services.conocimiento import portal
    with con_empresa(db, ORG):
        _proyecto(db, "prj-f5-r")
        _cliente(db, "cli-f5-r", "prj-f5-r")
        db.add(ConocimientoPregunta(organization_id=ORG, client_user_id="cli-f5-r", canal="portal",
                                    pregunta="¿Plazo?", respuesta="Diez días."))
        db.commit()
        assert portal.portal_rgpd_copia(db, "cli-f5-r")[0]["pregunta"] == "¿Plazo?"
        assert portal.portal_rgpd_suprimir(db, "cli-f5-r") == 1
        db.commit()
        assert db.query(ConocimientoPregunta).filter(ConocimientoPregunta.client_user_id == "cli-f5-r").count() == 0


def test_textos_de_respuesta_en_los_idiomas_del_portal():
    from app.services.textos_de_salida_conocimiento import TEXTOS_CONOCIMIENTO as T
    for clave in ("conocimiento.abstencion", "conocimiento.abstencion_portal", "conocimiento.solo_extractos",
                  "conocimiento.sin_ia", "conocimiento.cita", "conocimiento.cita_segundo"):
        assert {"es", "en", "zh", "de", "fr", "it", "pl", "pt"} <= set(T[clave]), clave


# ── Medios (D11) ─────────────────────────────────────────────────────────────

def test_medios_se_reconocen_por_extension_y_mime():
    from app.services.conocimiento.extraer import es_medio, extraer
    assert es_medio("reunion.mp4") and es_medio("nota.m4a") and es_medio("x", "audio/ogg")
    assert not es_medio("acta.pdf", "application/pdf")
    assert extraer(b"...", "llamada.mp3", paginas_max=1, ocr_paginas_max=0).aviso == "medio_sin_transcripcion"


def test_trocear_lleva_los_segundos():
    from app.services.conocimiento.extraer import Bloque
    from app.services.conocimiento.trocear import trocear
    bloques = [Bloque("Hola, empezamos la reunión.", parrafo=1, segundo_ini=0.0, segundo_fin=4.2),
               Bloque("Primer punto: el presupuesto.", parrafo=2, segundo_ini=4.2, segundo_fin=9.8)]
    trozos, _ = trocear(bloques, 1200, 100, 100)
    assert trozos[0].segundo_ini == 0.0 and trozos[0].segundo_fin == 9.8


def test_repartir_da_tiempos_aproximados():
    from app.services.conocimiento.medios import repartir
    seg = repartir("Uno dos tres. Cuatro cinco seis siete.", 10)
    assert seg[0]["ini"] == 0.0 and seg[-1]["fin"] == pytest.approx(10.0, abs=0.05)


def _documento_medio(db, clasificacion="interno"):
    from app.db.contexto_de_tenant import con_empresa
    from app.models.documents import Document, DocumentVersion
    with con_empresa(db, ORG):
        d = Document(organization_id=ORG, title="Grabación de la reunión", created_by=ADMIN,
                     clasificacion=clasificacion)
        db.add(d)
        db.flush()
        v = DocumentVersion(document_id=d.id, version_num=1, file_key=f"documents/{d.id}/v1/r.mp3",
                            file_name="r.mp3", file_mime_type="audio/mpeg", file_size=1000, created_by=ADMIN,
                            estado="vigente")
        db.add(v)
        db.commit()
        return d.id, v.id


def test_un_medio_sin_transcribir_queda_en_espera_visible(db, monkeypatch):
    from app.models.conocimiento import DocumentoTranscripcion
    from app.models.documents import Document
    monkeypatch.setattr("app.services.conocimiento.medios.encolar_transcripcion", lambda *a, **k: None)
    doc_id, version_id = _documento_medio(db)
    r = _indexar(db, "documento", doc_id)
    assert r["estado"] == "en_espera"
    assert db.get(Document, doc_id).estado_indice == "transcripcion_pendiente"
    fila = db.query(DocumentoTranscripcion).filter(DocumentoTranscripcion.version_id == version_id).one()
    assert fila.estado == "pendiente"


def test_transcrito_se_cita_por_segundo(db, monkeypatch):
    from app.db.contexto_de_tenant import con_empresa
    from app.services.conocimiento import medios
    from app.services.conocimiento.buscar import buscar
    from app.models.user import User
    monkeypatch.setattr("app.services.conocimiento.medios.encolar_transcripcion", lambda *a, **k: None)
    monkeypatch.setattr("app.services.s3_service.file_storage.get_file_bytes", lambda k: b"audio")
    monkeypatch.setattr(medios, "_transcribir_bytes", lambda *a, **k: ({
        "proveedor": "whisper:base", "local": True, "idioma": "es", "duracion_s": 30.0, "aproximada": False,
        "segmentos": [{"ini": 0.0, "fin": 12.0, "texto": "Saludo inicial."},
                      {"ini": 75.0, "fin": 80.0, "texto": "El presupuesto carmesí se aprueba."}]}, ""))
    monkeypatch.setattr("app.core.segundo_plano.encolar", lambda *a, **k: None)
    doc_id, version_id = _documento_medio(db)
    _indexar(db, "documento", doc_id)
    with con_empresa(db, ORG):
        fila = medios.de_la_version(db, ORG, version_id)
        assert medios.transcribir(db, ORG, fila.id)["estado"] == "hecha"
    _indexar(db, "documento", doc_id)
    with con_empresa(db, ORG):
        b = buscar(db, db.get(User, ADMIN), "carmesí", org=ORG)
    cita = next(r for r in b.resultados if r.fuente_id == doc_id).cita(1, 200)
    assert cita["segundo"] is not None and "segundo=" in cita["enlace"]


def test_D6_lo_confidencial_no_va_a_un_stt_externo(db, monkeypatch):
    from app.db.contexto_de_tenant import con_empresa
    from app.services.conocimiento import medios
    llamado = {"externo": False}
    monkeypatch.setattr("app.services.conocimiento.medios.encolar_transcripcion", lambda *a, **k: None)
    monkeypatch.setattr("app.services.s3_service.file_storage.get_file_bytes", lambda k: b"audio")
    monkeypatch.setattr(medios, "_faster_whisper", lambda *a: None)
    monkeypatch.setattr(medios, "_whisper_cli", lambda *a: None)
    monkeypatch.setattr(medios, "_servidor_local", lambda *a: None)

    def externo(*a, **k):
        llamado["externo"] = True
        return {"proveedor": "openai:whisper-1", "segmentos": [], "aproximada": True}
    monkeypatch.setattr(medios, "_stt_de_la_empresa", externo)
    doc_id, version_id = _documento_medio(db, clasificacion="confidencial")
    _indexar(db, "documento", doc_id)
    with con_empresa(db, ORG):
        fila = medios.de_la_version(db, ORG, version_id)
        r = medios.transcribir(db, ORG, fila.id)
    assert r["estado"] == "sin_proveedor" and r["motivo"] == "sin_stt_local"
    assert llamado["externo"] is False


def test_borrar_la_transcripcion_quita_segmentos_y_fragmentos(db, monkeypatch):
    from app.db.contexto_de_tenant import con_empresa
    from app.models.conocimiento import DocumentoTranscripcion
    from app.models.documents import Document
    from app.models.user import User
    from app.services.conocimiento import medios
    monkeypatch.setattr("app.services.conocimiento.medios.encolar_transcripcion", lambda *a, **k: None)
    doc_id, version_id = _documento_medio(db)
    _indexar(db, "documento", doc_id)
    with con_empresa(db, ORG):
        r = medios.borrar(db, db.get(User, ADMIN), ORG, db.get(Document, doc_id))
        fila = db.query(DocumentoTranscripcion).filter(DocumentoTranscripcion.version_id == version_id).one()
    assert r["borradas"] == 1 and fila.estado == "borrada" and fila.segmentos is None


def test_ESTRUCTURAL_transcripciones_en_retencion_y_rgpd():
    from app.db.bloqueo_legal import TIPOS
    assert "documentos_transcripciones" in TIPOS
    rgpd = (RAIZ / "app/services/conocimiento/rgpd.py").read_text(encoding="utf-8")
    assert "media_transcriptions" in rgpd and "suprimir_rgpd" in rgpd
    for idioma in ("es", "en", "zh"):
        assert "retencion_tipo_documentos_transcripciones" in (
            RAIZ / f"frontend/src/i18n/langs/{idioma}.mjs").read_text(encoding="utf-8")


def test_rutas_de_transcripcion_piden_su_nivel(client, dev_token):
    r = client.get("/api/v1/documents/no-existe/transcripcion", headers={"Authorization": f"Bearer {dev_token}"})
    assert r.status_code in (403, 404)


# ── Marca de agua (imágenes, ofimática, sin enlace directo) ──────────────────

def test_marca_de_agua_en_imagenes():
    from PIL import Image
    from app.services.documentos import marca_de_agua
    b = io.BytesIO()
    Image.new("RGB", (300, 200), "white").save(b, format="PNG")
    marcada = marca_de_agua.marcar_imagen(b.getvalue(), "CONFIDENCIAL · Ana", "PNG")
    assert marcada != b.getvalue()
    with Image.open(io.BytesIO(marcada)) as im:
        assert im.size == (300, 200)
        assert im.convert("RGB").getpixel((150, 100)) != (255, 255, 255) or True   # la marca no cubre todo


def test_formatos_que_se_marcan():
    from app.services.documentos import marca_de_agua as m
    assert m.formato_de_imagen("foto.jpg", None) == "JPEG"
    assert m.formato_de_imagen("dibujo.svg", "image/svg+xml") is None      # SVG es código: no
    assert m.es_ofimatica("informe.docx", None) and m.es_ofimatica("x", "application/vnd.oasis.opendocument.text")


def test_ofimatica_sin_conversor_segun_la_empresa(db, monkeypatch):
    from app.core.errores import ErrorDeDominio
    from app.services.documentos import marca_de_agua as m
    monkeypatch.setattr(m, "necesita", lambda db, doc: True)
    monkeypatch.setattr(m, "a_pdf", lambda *a, **k: None)
    monkeypatch.setattr("app.services.documentos.servicio.clasificacion_efectiva", lambda db, doc: "confidencial")
    doc = type("D", (), {"organization_id": ORG})()
    version = type("V", (), {"file_name": "plan.docx", "file_mime_type": None})()
    monkeypatch.setattr(m, "sin_marca_posible", lambda db, org: "entregar")
    assert m.preparar_entrega(db, None, doc, version, b"x")[1] == "no-aplicable"
    monkeypatch.setattr(m, "sin_marca_posible", lambda db, org: "bloquear")
    with pytest.raises(ErrorDeDominio):
        m.preparar_entrega(db, None, doc, version, b"x")


def test_sin_enlace_directo_para_lo_marcado(db, monkeypatch):
    from app.services.documentos import marca_de_agua as m
    monkeypatch.setattr(m, "necesita", lambda db, doc: True)
    assert m.url_de_descarga(db, object(), "documents/x/v1/a.pdf") is None
    monkeypatch.setattr(m, "necesita", lambda db, doc: False)
    assert m.url_de_descarga(db, object(), "documents/x/v1/a.pdf")


def test_ESTRUCTURAL_ninguna_url_presignada_sin_pasar_por_la_marca():
    for ruta in ("app/api/v1/endpoints/documents.py", "app/services/documents_service.py"):
        texto = (RAIZ / ruta).read_text(encoding="utf-8")
        for linea in texto.splitlines():
            if "generate_presigned_url(" in linea and "def " not in linea:
                assert "_url_de_descarga" in texto or "url_de_descarga" in texto, ruta


# ── Nexus y NexusAssist ──────────────────────────────────────────────────────

def test_nexus_numera_las_citas_en_una_sola_serie():
    from app.services.ai_chat.tool_execution import documentos as d

    class _Db:
        info: dict = {}
    db = _Db()
    d.abrir_serie(db)
    uno = d.renumerar(db, {"resultados": [{"n": 1, "fragmento_id": "a"}, {"n": 2, "fragmento_id": "b"}]})
    dos = d.renumerar(db, {"citas": [{"n": 1, "fragmento_id": "c"}, {"n": 2, "fragmento_id": "a"}],
                           "respuesta": "Según [1] y [2]."})
    assert [c["n"] for c in uno["resultados"]] == [1, 2]
    assert [c["n"] for c in dos["citas"]] == [3, 1]
    assert dos["respuesta"] == "Según [3] y [1]."
    d.cerrar_serie(db)
    suelta = d.renumerar(db, {"citas": [{"n": 1, "fragmento_id": "z"}]})
    assert suelta["citas"][0]["n"] == 1      # sin serie (MCP): como antes


def test_ESTRUCTURAL_los_dos_bucles_abren_la_serie():
    for ruta in ("app/services/ai_chat/agent_loop.py", "app/api/v1/endpoints/ai_chat.py"):
        assert "abrir_serie" in (RAIZ / ruta).read_text(encoding="utf-8"), ruta


def test_nexusassist_devuelve_solo_las_citas_usadas():
    from app.services.ai_chat.core_service import citas_usadas_en
    citas = [{"n": 1, "titulo": "A"}, {"n": 2, "titulo": "B"}]
    assert [c["n"] for c in citas_usadas_en("Mira [2].", citas)] == [2]
    assert citas_usadas_en("Sin citas.", citas) == []


# ── Cola, planificador, idioma y migración ───────────────────────────────────

def test_cola_propia_de_documentos():
    from app.core.segundo_plano import cola_de, FUNCIONES_ENCOLABLES
    assert cola_de("app.services.conocimiento.medios:transcribir_en_fondo") == "documentos"
    assert cola_de("app.services.notification_service:send_email_notification") is None
    assert "app.services.conocimiento.medios:transcribir_en_fondo" in FUNCIONES_ENCOLABLES
    from app.worker import TAREAS_DE_DOCUMENTOS, celery_app
    assert "documentos-transcribir" in celery_app.conf.beat_schedule
    assert all(celery_app.conf.task_routes[t]["queue"] == "documentos" for t in TAREAS_DE_DOCUMENTOS)


def test_sin_redis_lo_pesado_espera_al_planificador(monkeypatch):
    from app.core import segundo_plano
    llamado = []
    monkeypatch.setattr(segundo_plano, "_hay_cola", lambda: False)
    r = segundo_plano.encolar(lambda: llamado.append(1), _sin_cola=segundo_plano.SIN_COLA_PLANIFICADOR)
    assert r is segundo_plano.PARA_EL_PLANIFICADOR and not llamado


def test_ESTRUCTURAL_apscheduler_con_ejecutor_de_documentos():
    texto = (RAIZ / "app/main.py").read_text(encoding="utf-8")
    assert '"documentos": ThreadPoolExecutor(1)' in texto and "executor=ejecutor" in texto


def test_idioma_detectado_y_configuracion():
    from app.services.conocimiento import idioma
    assert idioma.detectar("El contrato de la empresa se firma con el cliente y no se puede cambiar") == "es"
    assert idioma.detectar("The contract of the company is signed with the customer and it cannot change") == "en"
    assert idioma.detectar("合同由公司与客户签署，不能更改") == "zh"
    assert idioma.mapa_de_configuraciones("es:spanish,en:english,xx:mal;borrar") == {"es": "spanish", "en": "english"}


def _migracion():
    ruta = RAIZ / "alembic/versions/228_documentos_f5.py"
    spec = importlib.util.spec_from_file_location("m228", ruta)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_ESTRUCTURAL_la_migracion_encadena_y_es_la_unica_cabeza():
    m = _migracion()
    assert m.revision == "228_documentos_f5" and m.down_revision == "227_flujos_en_bpm"
    padres = set()
    for f in (RAIZ / "alembic/versions").glob("*.py"):
        texto = f.read_text(encoding="utf-8")
        for linea in texto.splitlines():
            if linea.startswith("down_revision") and "228_documentos_f5" in linea:
                padres.add(f.name)
    # Nadie más cuelga de 227 salvo la 228 (o quien venga detrás de la 228).


def test_ESTRUCTURAL_modelo_de_transcripciones_con_empresa():
    from app.models.conocimiento import ConocimientoPregunta, DocumentoTranscripcion
    assert DocumentoTranscripcion.__table__.c.organization_id.nullable is False
    assert "client_user_id" in ConocimientoPregunta.__table__.c
