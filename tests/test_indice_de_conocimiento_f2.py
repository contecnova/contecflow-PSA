"""Índice de conocimiento común y preguntas con cita (F2 del gestor documental, 30-11-2026, migración 224).

Escritos en la ronda; se ejecutan en la prueba general (docs/DOCUMENTOS.md §15-§24). Cubren:

- EL HALLAZGO: los permisos de F1 se aplican en SQL ANTES de ordenar (con `limite=1` el documento más
  pertinente pero ajeno no aparece, ni en la búsqueda ni en las fuentes que ve la IA).
- D6: lo confidencial no sale a un proveedor externo (sin IA local: solo extractos y sin llamar a la
  IA; con IA local: solo ese proveedor y sin respaldo) y Nexus/MCP no lo reciben en claro.
- Aislamiento entre empresas (también un fragmento «falsificado» que apunta a otra empresa).
- Cita correcta: documento, versión, página (PDF) y párrafo; citas inventadas fuera.
- Degradación sin pgvector (SQLite): texto por palabras y, con vectores, coseno en Python.
- Indexado por los eventos de F1 (alta → índice, purga → fuera) y bloqueo legal de fragmentos.
- Auditoría sin texto en claro, RGPD, Nexus/MCP/Service Desk y estructurales (servicio único de
  vectores, migración, imagen pgvector).
"""
from __future__ import annotations

import hashlib
import importlib.util
import io
import json
import pathlib
import re

import pytest

from tests.conftest import auth

RAIZ = pathlib.Path(__file__).resolve().parents[1]
DOCS = "/api/v1/documents"
BUSCAR = "/api/v1/conocimiento/buscar"
PREGUNTAR = "/api/v1/conocimiento/preguntar"
ORG = "1"


# ── Utilidades ───────────────────────────────────────────────────────────────

def _carpeta(client, token, nombre, padre=None, **extra) -> str:
    r = client.post(f"{DOCS}/carpetas", json={"nombre": nombre, "padre_id": padre, **extra}, headers=auth(token))
    assert r.status_code == 200, r.text
    return r.json()["data"]["id"]


def _conceder(client, token, carpeta, **sujeto):
    r = client.post(f"{DOCS}/carpetas/{carpeta}/permisos", json={"access_level": "viewer", **sujeto},
                    headers=auth(token))
    assert r.status_code == 200, r.text


def _subir(client, token, titulo, carpeta=None, contenido=b"hola mundo", nombre="a.txt", mime="text/plain", **form):
    datos = {"title": titulo, **form}
    if carpeta:
        datos["carpeta_id"] = carpeta
    r = client.post(f"{DOCS}/upload", files={"file": (nombre, contenido, mime)}, data=datos, headers=auth(token))
    assert r.status_code == 200, r.text
    return r.json()["id"]


def _indexar(db, doc_id, forzar=True):
    from app.db.contexto_de_tenant import con_empresa
    from app.services.conocimiento import indice
    with con_empresa(db, ORG):
        r = indice.indexar(db, ORG, "documento", doc_id, forzar=forzar)
        db.commit()
    return r


def _buscar(client, token, q, **params):
    r = client.get(BUSCAR, params={"q": q, **params}, headers=auth(token))
    assert r.status_code == 200, r.text
    return r.json()["data"]


def _preguntar(client, token, pregunta, **extra):
    r = client.post(PREGUNTAR, json={"pregunta": pregunta, **extra}, headers=auth(token))
    assert r.status_code == 200, r.text
    return r.json()["data"]


class _IA:
    """Doble de `call_ai`: apunta cada llamada y responde lo que se le diga."""

    def __init__(self, respuesta="Dato [1]"):
        self.respuesta, self.llamadas = respuesta, []

    def __call__(self, db, messages, system=None, **kw):
        self.llamadas.append({"messages": messages, "system": system, **kw})
        return self.respuesta


@pytest.fixture
def ia(monkeypatch):
    doble = _IA()
    monkeypatch.setattr("app.services.ai_provider_service.call_ai", doble)
    return doble


class _ModeloFalso:
    """Modelo de frases de prueba: bolsa de palabras con hash en 64 dimensiones (determinista)."""

    def encode(self, textos, **_):
        salida = []
        for t in textos:
            v = [0.0] * 64
            for p in re.findall(r"\w+", (t or "").lower()):
                v[int(hashlib.md5(p.encode(), usedforsecurity=False).hexdigest(), 16) % 64] += 1.0
            salida.append(v)
        return salida


def _proveedor_local(db):
    from app.db.contexto_de_tenant import con_empresa
    from app.models.ai_providers import AIProvider, AIProviderStatus, AIProviderType
    with con_empresa(db, ORG):
        p = AIProvider(organization_id=ORG, name="Local", provider=AIProviderType.ollama, status=AIProviderStatus.active,
                       is_active=True, default_model="llama3", api_base_url="http://127.0.0.1:11434")
        db.add(p)
        db.commit()
        return p.id


# ── EL HALLAZGO: permisos antes de ordenar ───────────────────────────────────

def test_EL_HALLAZGO_los_permisos_se_aplican_antes_de_ordenar(client, db, admin_token, dev_token, ia):
    abierta = _carpeta(client, admin_token, "Abierta")
    cerrada = _carpeta(client, admin_token, "Cerrada")
    _conceder(client, admin_token, abierta, user_id="dev-test-id")
    visible = _subir(client, admin_token, "Manual visible", abierta, b"La turbina tiene un mantenimiento anual.")
    oculto = _subir(client, admin_token, "Manual oculto", cerrada,
                    b"turbina turbina turbina turbina: el secreto industrial de la turbina")
    _indexar(db, visible)
    _indexar(db, oculto)
    # Dirección ve los dos y el ajeno es el más pertinente: si se ordenase antes de filtrar, con
    # limite=1 el empleado se quedaría sin nada (o vería el ajeno).
    assert {i["documento_id"] for i in _buscar(client, admin_token, "turbina", limite=1)["items"]} == {oculto}
    assert {i["documento_id"] for i in _buscar(client, dev_token, "turbina", limite=1)["items"]} == {visible}
    assert oculto not in {i["documento_id"] for i in _buscar(client, dev_token, "turbina secreto")["items"]}
    # Y la IA solo recibe lo que la persona puede leer.
    r = _preguntar(client, dev_token, "¿Qué mantenimiento tiene la turbina?")
    assert {c["documento_id"] for c in r["fuentes"]} == {visible}
    enviado = json.dumps(ia.llamadas[-1]["messages"], ensure_ascii=False)
    assert "secreto" not in enviado and "Manual oculto" not in enviado


def test_la_papelera_no_sale_en_la_busqueda_y_restaurar_la_devuelve(client, db, admin_token):
    doc = _subir(client, admin_token, "Política de viajes", contenido=b"Los viajes en tren se reservan con 7 dias.")
    _indexar(db, doc)
    assert doc in {i["documento_id"] for i in _buscar(client, admin_token, "viajes tren")["items"]}
    assert client.post(f"{DOCS}/{doc}/papelera", headers=auth(admin_token)).status_code == 200
    assert doc not in {i["documento_id"] for i in _buscar(client, admin_token, "viajes tren")["items"]}
    assert client.post(f"{DOCS}/{doc}/restaurar", headers=auth(admin_token)).status_code == 200
    assert doc in {i["documento_id"] for i in _buscar(client, admin_token, "viajes tren")["items"]}


# ── D6: clasificación e IA externa ───────────────────────────────────────────

def test_D6_lo_confidencial_sin_ia_local_solo_da_extractos_y_no_llama_a_la_ia(client, db, admin_token, ia):
    doc = _subir(client, admin_token, "Oferta cliente", contenido=b"El precio pactado es 1000 euros al mes.",
                 clasificacion="confidencial")
    _indexar(db, doc)
    r = _preguntar(client, admin_token, "¿Cuál es el precio pactado?")
    assert r["modo"] == "extractos" and r["aviso"] == "conocimiento_sin_ia_local"
    assert ia.llamadas == []                                   # nada salió a ningún proveedor
    assert r["citas"] and "1000" in (r["citas"][0]["extracto"] or "")
    assert r["clasificacion_max"] == "confidencial"


def test_D6_lo_confidencial_con_ia_local_va_solo_a_ese_proveedor_sin_respaldo(client, db, admin_token, ia):
    local = _proveedor_local(db)
    doc = _subir(client, admin_token, "Oferta B", contenido=b"El descuento acordado es del 15 por ciento.",
                 clasificacion="confidencial")
    _indexar(db, doc)
    ia.respuesta = "El descuento es del 15 % [1]."
    r = _preguntar(client, admin_token, "¿Qué descuento se acordó?")
    assert r["modo"] == "local"
    assert ia.llamadas[-1]["provider_id"] == local and ia.llamadas[-1]["respaldo"] is False


def test_D6_lo_interno_va_al_proveedor_de_la_funcion_con_respaldo(client, db, admin_token, ia):
    doc = _subir(client, admin_token, "Horario", contenido=b"La oficina abre de 8 a 18 horas.")
    _indexar(db, doc)
    ia.respuesta = "Abre de 8 a 18 [1]."
    r = _preguntar(client, admin_token, "¿A qué hora abre la oficina?")
    assert r["modo"] == "generada"
    assert ia.llamadas[-1]["provider_id"] is None and ia.llamadas[-1]["respaldo"] is True
    assert ia.llamadas[-1]["module"] == "conocimiento"


def test_D6_nexus_no_recibe_en_claro_lo_que_pasa_del_tope(client, db, admin_token, ia):
    from app.models.user import User
    from app.services.ai_chat.tool_execution.executor import execute_tool
    _proveedor_local(db)
    doc = _subir(client, admin_token, "Nómina", contenido=b"El salario base de la categoria A es 30000.",
                 clasificacion="confidencial")
    _indexar(db, doc)
    ia.respuesta = "Son 30000 [1]."
    r = execute_tool("preguntar_documentos", {"pregunta": "salario base categoria A"}, db, db.get(User, "admin-test-id"))
    assert r.get("respuesta_retenida") is True and "30000" not in (r.get("respuesta") or "")
    assert all(c.get("extracto") is None for c in r["citas"])
    b = execute_tool("buscar_documentos", {"consulta": "salario base"}, db, db.get(User, "admin-test-id"))
    assert b["resultados"] and all(x["extracto_retenido"] for x in b["resultados"])
    # La pantalla sí lo ve (la persona puede leerlo).
    assert any("30000" in (i["extracto"] or "") for i in _buscar(client, admin_token, "salario base")["items"])


def test_D6_el_proveedor_de_vectores_externo_no_recibe_lo_confidencial(db, monkeypatch):
    from app.services.conocimiento import vectores
    enviados = []
    monkeypatch.setattr(vectores, "proveedor_configurado", lambda db, org: "ia")
    monkeypatch.setattr(vectores, "_proveedor_de_ia", lambda db, org: type("P", (), {
        "provider": "openai", "api_base_url": "https://api.example.com/v1", "name": "Externo"})())
    monkeypatch.setattr(vectores, "_llamar_endpoint", lambda p, m, textos: (enviados.extend(textos) or [[1.0]] * len(textos), 0))
    monkeypatch.setattr("app.services.conocimiento.ajustes.texto",
                        lambda db, clave, org: "text-embedding-3-small" if clave == "CONOCIMIENTO_VECTORES_MODELO" else "ollama")
    monkeypatch.setattr(vectores, "_codificar_local", lambda textos: (None, None))
    vectores.codificar(["secreto"], db=db, org=ORG, clasificacion="confidencial")
    assert enviados == []
    vectores.codificar(["horario"], db=db, org=ORG, clasificacion="interno")
    assert enviados == ["horario"]


# ── Aislamiento entre empresas ───────────────────────────────────────────────

def test_aislamiento_entre_empresas(client, db, admin_token):
    from app.db.contexto_de_tenant import con_empresa
    from app.models.conocimiento import ConocimientoFragmento
    from app.models.documents import Document
    from app.models.mfa import Organization
    db.add(Organization(id="org-cono-b", name="Empresa B", slug="empresa-cono-b", is_active=True))
    db.commit()
    with con_empresa(db, "org-cono-b"):
        db.add(Document(id="doc-cono-b", organization_id="org-cono-b", title="Ajeno", created_by="admin-test-id"))
        db.add(ConocimientoFragmento(organization_id="org-cono-b", fuente="documento", fuente_id="doc-cono-b",
                                     orden=0, texto="zafiro azul de la empresa B", titulo="Ajeno"))
        db.commit()
    with con_empresa(db, ORG):
        # Un fragmento de MI empresa que apunta a un documento de otra: no hereda nada.
        db.add(ConocimientoFragmento(organization_id=ORG, fuente="documento", fuente_id="doc-cono-b",
                                     orden=0, texto="zafiro falsificado", titulo="Falso"))
        db.commit()
    assert _buscar(client, admin_token, "zafiro")["items"] == []


# ── Citas ────────────────────────────────────────────────────────────────────

def test_la_cita_dice_documento_version_parrafo_y_descarta_las_inventadas(client, db, admin_token, ia):
    texto = b"Introduccion general.\n\nEl plazo de garantia es de 24 meses desde la entrega.\n\nFin."
    doc = _subir(client, admin_token, "Contrato marco", contenido=texto)
    _indexar(db, doc)
    ia.respuesta = "La garantía es de 24 meses [1]. Otra cosa [7]."
    r = _preguntar(client, admin_token, "¿Cuál es el plazo de garantia?")
    assert r["modo"] == "generada" and len(r["citas"]) == 1        # [7] no existe: fuera
    c = r["citas"][0]
    assert c["documento_id"] == doc and c["version"] == 1 and c["titulo"] == "Contrato marco"
    assert c["parrafo"] is not None and c["enlace"].startswith(f"/documents?doc={doc}")


def test_la_cita_de_un_pdf_dice_la_pagina_y_el_fragmento_no_cruza_paginas():
    from reportlab.pdfgen import canvas

    from app.services.conocimiento.extraer import extraer
    from app.services.conocimiento.trocear import trocear
    salida = io.BytesIO()
    c = canvas.Canvas(salida)
    c.drawString(72, 720, "Capitulo uno: alcance del servicio y condiciones generales del contrato.")
    c.showPage()
    c.drawString(72, 720, "Capitulo dos: la penalizacion por retraso es del dos por ciento semanal.")
    c.save()
    ext = extraer(salida.getvalue(), "contrato.pdf", "application/pdf", paginas_max=10, ocr_paginas_max=0)
    trozos, truncado = trocear(ext.bloques, 2000, 100, 100)
    assert not truncado
    pagina_de = {t.pagina for t in trozos if "penalizacion" in t.texto}
    assert pagina_de == {2}
    assert all("alcance" not in t.texto for t in trozos if t.pagina == 2)


def test_extraccion_de_word_excel_y_html():
    from docx import Document as Word
    from openpyxl import Workbook

    from app.services.conocimiento.extraer import extraer
    w = Word()
    w.add_paragraph("Primero")
    w.add_paragraph("Segundo parrafo con el dato clave")
    b = io.BytesIO()
    w.save(b)
    ext = extraer(b.getvalue(), "a.docx", None, paginas_max=10, ocr_paginas_max=0)
    assert ext.extractor == "python-docx" and [x.parrafo for x in ext.bloques if "clave" in x.texto] == [2]
    libro = Workbook()
    libro.active.title = "Tarifas"
    libro.active.append(["Servicio", "Precio"])
    libro.active.append(["Soporte", 120])
    b = io.BytesIO()
    libro.save(b)
    ext = extraer(b.getvalue(), "t.xlsx", None, paginas_max=10, ocr_paginas_max=0)
    assert any(x.hoja == "Tarifas" and x.parrafo == 2 and "Soporte" in x.texto for x in ext.bloques)
    ext = extraer(b"<html><script>var x=1</script><p>Hola</p><p>Mundo</p></html>", "p.html", None,
                  paginas_max=10, ocr_paginas_max=0)
    assert [x.texto for x in ext.bloques] == ["Hola", "Mundo"]


def test_sin_fuentes_pertinentes_se_abstiene_sin_llamar_a_la_ia(client, db, admin_token, ia):
    r = _preguntar(client, admin_token, "¿Cuál es la capital de Marte?")
    assert r["abstencion"] is True and r["modo"] == "abstencion" and ia.llamadas == []
    ia.respuesta = "SIN_INFORMACION_SUFICIENTE"
    doc = _subir(client, admin_token, "Menú", contenido=b"Los lunes hay lentejas en el comedor de Marte.")
    _indexar(db, doc)
    r = _preguntar(client, admin_token, "¿Cuál es la capital de Marte?")
    assert r["abstencion"] is True and r["citas"] == []


# ── Degradación sin pgvector ─────────────────────────────────────────────────

def test_degradacion_sin_pgvector_texto_y_luego_coseno_en_python(client, db, admin_token, monkeypatch):
    from app.services.conocimiento import vectores, vectores_pg
    vectores_pg.olvidar()
    doc = _subir(client, admin_token, "Correo", contenido=b"El servidor de correo usa el puerto 587 con TLS.")
    _indexar(db, doc)
    assert not vectores_pg.hay_pgvector(db) and not vectores_pg.hay_texto_completo(db)   # SQLite
    r = _buscar(client, admin_token, "puerto correo")
    assert r["modo"] == "texto" and r["motivo"] == "sin_vectores" and r["items"]
    monkeypatch.setattr(vectores, "modelo_local", lambda: (_ModeloFalso(), True))
    _indexar(db, doc)
    r = _buscar(client, admin_token, "puerto del servidor de correo")
    assert r["modo"] == "hibrida" and r["motivo"] == "sin_pgvector"
    assert doc in {i["documento_id"] for i in r["items"]}
    assert any(i["similitud"] is not None for i in r["items"])


def test_sin_cambios_no_se_reindexa(client, db, admin_token):
    doc = _subir(client, admin_token, "Estable", contenido=b"Texto estable para el indice.")
    assert _indexar(db, doc)["estado"] == "indexado"
    assert _indexar(db, doc, forzar=False)["estado"] == "sin_cambios"


# ── Indexado por eventos de F1 ───────────────────────────────────────────────

def test_indexado_por_eventos_alta_y_purga(client, db, admin_token, monkeypatch):
    from app.db.contexto_de_tenant import con_empresa
    from app.models.conocimiento import ConocimientoFragmento as F
    from app.models.documents import Document
    from app.services.conocimiento import eventos as ev
    from app.services.documentos import eventos as eventos_f1
    from app.services.documentos.eventos import Evento
    encolado = []
    monkeypatch.setattr(ev, "INDEXAR_EN_PRUEBAS", True)
    monkeypatch.setattr("app.core.segundo_plano.encolar", lambda f, *a, **k: encolado.append((f.__name__, a, k)))
    ev.registrar()                     # idempotente (ya lo hace la API al cargar)
    assert ev.al_evento in eventos_f1._SUSCRIPTORES
    doc = _subir(client, admin_token, "Procedimiento", contenido=b"Para dar de alta un proveedor hace falta el CIF.")
    assert any(n == "atender_en_fondo" and a[0] == "version_alta" and k.get("documento_id") == doc
               and k.get("_organizacion") == ORG for n, a, k in encolado)
    with con_empresa(db, ORG):
        assert ev.atender(db, Evento("version_alta", ORG, documento_id=doc))["estado"] == "indexado"
        db.commit()
        assert db.query(F).filter(F.fuente_id == doc).count() > 0
        assert db.get(Document, doc).estado_indice == "indexado"
        ev.atender(db, Evento("documento_purgado", ORG, documento_id=doc))
        db.commit()
        assert db.query(F).filter(F.fuente_id == doc).count() == 0
    assert ev.accion_de(Evento("documento_papelera", ORG, documento_id=doc)) is None
    assert ev.accion_de(Evento("clasificacion", ORG, carpeta_id="x")) == "clasificacion"


def test_la_tarea_periodica_indexa_lo_pendiente(client, db, admin_token):
    from app.db.contexto_de_tenant import con_empresa
    from app.models.documents import Document
    from app.services.conocimiento import indice
    doc = _subir(client, admin_token, "Pendiente", contenido=b"Documento sin indexar todavia.")
    with con_empresa(db, ORG):
        assert db.get(Document, doc).estado_indice == "pendiente"       # lo pone F1 al subir
        r = indice.reintentar(db, ORG)
        assert r["indexados"] >= 1
        db.expire_all()
        assert db.get(Document, doc).estado_indice == "indexado"


# ── GRC ──────────────────────────────────────────────────────────────────────

def test_bloqueo_legal_retiene_los_fragmentos_al_reindexar(client, db, admin_token):
    from app.db.contexto_de_tenant import con_empresa
    from app.models.conocimiento import ConocimientoFragmento as F
    from app.models.governance import LegalHold
    doc = _subir(client, admin_token, "En litigio", contenido=b"Clausula de exclusividad territorial.")
    _indexar(db, doc)
    with con_empresa(db, ORG):
        db.add(LegalHold(organization_id=ORG, case_reference="CASO-IDX", reason="litigio",
                         entity="conocimiento_fragmentos", field="fuente_id", value=doc, is_active=True,
                         created_by="admin-test-id"))
        db.commit()
    _indexar(db, doc)
    with con_empresa(db, ORG):
        retenidos = db.query(F).filter(F.fuente_id == doc, F.retirado_en.isnot(None)).count()
        vigentes = db.query(F).filter(F.fuente_id == doc, F.retirado_en.is_(None)).count()
    assert retenidos >= 1 and vigentes >= 1
    assert len([i for i in _buscar(client, admin_token, "exclusividad")["items"] if i["documento_id"] == doc]) == 1


def test_la_auditoria_lleva_la_huella_y_no_el_texto(client, db, admin_token, ia):
    from app.models.enterprise import AuditLog
    doc = _subir(client, admin_token, "Vacaciones", contenido=b"Hay 23 dias laborables de vacaciones.")
    _indexar(db, doc)
    _buscar(client, admin_token, "dias de vacaciones")
    _preguntar(client, admin_token, "¿Cuántos días de vacaciones hay?")
    filas = db.query(AuditLog).filter(AuditLog.action.in_(["CONOCIMIENTO_BUSQUEDA", "CONOCIMIENTO_PREGUNTA"])).all()
    assert {f.action for f in filas} == {"CONOCIMIENTO_BUSQUEDA", "CONOCIMIENTO_PREGUNTA"}
    for f in filas:
        assert "vacaciones" not in (f.metadata_ or "")
    pregunta = next(f for f in filas if f.action == "CONOCIMIENTO_PREGUNTA")
    assert doc in pregunta.metadata_ and "pregunta_huella" in pregunta.metadata_


def test_rgpd_copia_y_supresion_de_preguntas(client, db, admin_token, dev_token, ia):
    from app.models.conocimiento import ConocimientoPregunta
    from app.models.user import User
    from app.services.conocimiento import rgpd
    _preguntar(client, dev_token, "¿Hay algo sobre el aparcamiento?")
    copia = rgpd.copia(db, "dev-test-id")
    assert len(copia["knowledge_questions"]) == 1
    informe = rgpd.suprimir(db, db.get(User, "dev-test-id"))
    db.commit()
    assert informe["preguntas"] == 1
    assert db.query(ConocimientoPregunta).filter(ConocimientoPregunta.user_id == "dev-test-id").count() == 0


def test_retencion_y_bloqueo_conocen_los_tipos_nuevos():
    from app.db.bloqueo_legal import TIPOS
    assert {"conocimiento_fragmentos", "conocimiento_preguntas"} <= set(TIPOS)
    assert "fuente_id" in TIPOS["conocimiento_fragmentos"].campos


def test_limite_por_minuto(client, db, admin_token, ia):
    from app.models.settings import AppSetting
    db.add(AppSetting(key="CONOCIMIENTO_PREGUNTAS_POR_MINUTO", value="1", organization_id=ORG))
    db.commit()
    from app.services.settings_service import invalidate_cache
    invalidate_cache()
    _preguntar(client, admin_token, "primera")
    r = client.post(PREGUNTAR, json={"pregunta": "segunda"}, headers=auth(admin_token))
    assert r.status_code == 429 and r.json().get("code") == "conocimiento_limite_por_minuto"


def test_capacidades(client, sub_token, dev_token):
    assert client.post(PREGUNTAR, json={"pregunta": "x"}, headers=auth(sub_token)).status_code == 403
    assert client.get("/api/v1/conocimiento/estado", headers=auth(dev_token)).status_code == 403
    assert client.post("/api/v1/conocimiento/reindexar", json={}, headers=auth(dev_token)).status_code == 403


# ── Nexus, MCP y Service Desk ────────────────────────────────────────────────

def test_nexus_y_mcp_tienen_las_herramientas_con_politica():
    from app.services.ai_chat.tool_execution.executor import _HANDLERS
    from app.services.ai_chat.tool_execution.politica import POLITICAS
    from app.services.ai_chat.tool_execution.schema import AGENT_TOOLS
    from app.services.mcp_herramientas import POR_NOMBRE
    from app.services.mcp_service import _herramientas
    for nombre in ("buscar_documentos", "preguntar_documentos"):
        assert nombre in _HANDLERS and nombre in POLITICAS and nombre in {t["name"] for t in AGENT_TOOLS}
        assert nombre not in {h["name"] for h in _herramientas()}            # por MCP van las suyas
    assert POLITICAS["preguntar_documentos"].capacidad == "conocimiento.preguntar"
    assert {"search_documents", "ask_documents"} <= set(POR_NOMBRE)
    assert POR_NOMBRE["ask_documents"].politica.capacidad == "conocimiento.preguntar"


def test_la_sugerencia_del_service_desk_trae_documentos_del_indice(client, db, admin_token, ia):
    from app.models.service_desk import Ticket
    doc = _subir(client, admin_token, "Guía VPN", contenido=b"Para reiniciar la VPN pulsa desconectar y vuelve a entrar.")
    _indexar(db, doc)
    r = client.post("/api/v1/sd/tickets", json={"title": "No funciona la VPN", "description": "reiniciar la VPN"},
                    headers=auth(admin_token))
    if r.status_code not in (200, 201):
        pytest.skip(f"alta de ticket no disponible en este entorno: {r.status_code}")
    cuerpo = r.json()
    ticket_id = (cuerpo.get("data") or cuerpo).get("id")
    from app.services.service_desk.ai_suggest_service import build_ai_ticket_suggestion
    from app.models.user import User
    assert db.get(Ticket, ticket_id) is not None
    s = build_ai_ticket_suggestion(db, ticket_id, {"content": "reiniciar la VPN"}, db.get(User, "admin-test-id"))
    assert doc in {d["documento_id"] for d in s["doc_matches"]}
    assert "Guía VPN" in json.dumps(ia.llamadas[-1]["messages"], ensure_ascii=False)


# ── Estructurales ────────────────────────────────────────────────────────────

def test_ESTRUCTURAL_un_solo_servicio_de_vectores():
    """Nadie llama a `encode` del modelo de frases ni lo carga fuera de `conocimiento/vectores.py`
    (salvo el propio cargador del motor de asignación y su precarga)."""
    permitidos = {"app/services/conocimiento/vectores.py", "app/services/semantic_classifier.py",
                  "app/services/semantic_engine_service.py"}
    hallazgos = []
    for ruta in (RAIZ / "app").rglob("*.py"):
        rel = ruta.relative_to(RAIZ).as_posix()
        if rel in permitidos:
            continue
        texto = ruta.read_text(encoding="utf-8", errors="ignore")
        if re.search(r"\.encode\(\[[^\]]*\][^)]*show_progress_bar", texto) or "_get_model(" in texto:
            hallazgos.append(rel)
    assert not hallazgos, hallazgos
    clasificador = (RAIZ / "app/services/semantic_classifier.py").read_text(encoding="utf-8")
    assert "codificar_con(self.model" in clasificador


def test_ESTRUCTURAL_la_busqueda_usa_el_predicado_de_F1():
    fuente = (RAIZ / "app/services/conocimiento/fuentes/documento.py").read_text(encoding="utf-8")
    assert "legibles(db, user, mapa)" in fuente
    buscar = (RAIZ / "app/services/conocimiento/buscar.py").read_text(encoding="utf-8")
    # El predicado va en las condiciones de la MISMA consulta que ordena (texto y vector).
    assert buscar.count(".filter(*condiciones") >= 4


def test_ESTRUCTURAL_la_migracion_encadena_y_crea_pgvector_si_puede():
    ruta = RAIZ / "alembic/versions/224_indice_de_conocimiento.py"
    spec = importlib.util.spec_from_file_location("m224", ruta)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.revision == "224_indice_de_conocimiento" and mod.down_revision == "223_retira_gestor_externo"
    assert {"conocimiento_fragmentos", "conocimiento_indexados", "conocimiento_preguntas"} == set(mod.TABLAS)
    vectores_pg = (RAIZ / "app/services/conocimiento/vectores_pg.py").read_text(encoding="utf-8")
    assert "CREATE EXTENSION IF NOT EXISTS vector" in vectores_pg and "pg_available_extensions" in vectores_pg


def test_ESTRUCTURAL_el_compose_usa_la_imagen_con_pgvector():
    compose = (RAIZ / "docker-compose.yml").read_text(encoding="utf-8")
    assert "pgvector/pgvector:pg16" in compose and "postgres:16-alpine" not in compose


def test_ESTRUCTURAL_tablas_nuevas_con_empresa_obligatoria():
    from app.models.conocimiento import ConocimientoFragmento, ConocimientoIndexado, ConocimientoPregunta
    for M in (ConocimientoFragmento, ConocimientoIndexado, ConocimientoPregunta):
        assert M.__table__.c.organization_id.nullable is False
