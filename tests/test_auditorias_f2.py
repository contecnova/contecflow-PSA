"""Auditorías F2: ejecución web, puntuación, hallazgos y acciones, informe, bandeja única, API, menú y SoD.

Docs: docs/AUDITORIAS.md §11. Lo crítico:
- ciclo completo por la API: crear con una versión PUBLICADA → empezar (un auditor) → responder por lotes
  idempotentes (el servidor evalúa con `formularios/evaluar.py`, la misma lógica que la gemela TS) → enviar
  (completa, nota y semáforo con los umbrales del tipo) → revisar (hallazgos propuestos → hallazgos) → acciones
  con método de causa que nacen como tarea → hecha → verificación de eficacia → cerrar hallazgo → cerrar;
- SoD del módulo con la infracción registrada en `grc_sod_violations` (independencia por tipo, D14; quien corrige
  no cierra; quien hace no verifica) y reglas en `grc_sod_rules`;
- nunca favorable con NC mayor abierta; incompleta = 422; cambios tras enviar solo con motivo;
- bandeja única con los dos orígenes (módulo y Certificaciones);
- informe PDF por el exportador único; evidencias en Documentos; capacidades (403) y aislamiento (404);
- rutas contadas, ABAC, BPM, textos y códigos de error, pantallas y menú (D1).
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from tests.conftest import auth
from tests.test_certificaciones import _otra_empresa, _usuario

REPO = Path(__file__).resolve().parents[1]
BASE = "/api/v1/auditorias"
FRM = "/api/v1/formularios"
IDIOMAS = ("es", "en", "zh")

CONTENIDO = {"secciones": [{"clave": "orden", "titulos": {"es": "Orden", "en": "Order", "zh": "整理"}, "preguntas": [
    {"clave": "pasillos", "tipo": "ok_nok_na", "critica": True, "clasificacion": "nc_mayor",
     "textos": {"es": "Pasillos libres", "en": "Clear aisles", "zh": "通道畅通"}},
    {"clave": "etiquetas", "tipo": "ok_nok_na",
     "textos": {"es": "Etiquetas visibles", "en": "Labels visible", "zh": "标签可见"}},
    {"clave": "nota", "tipo": "texto_largo", "obligatoria": False,
     "textos": {"es": "Comentario", "en": "Comment", "zh": "备注"}}]}]}


def _plantilla_publicada(client, token, clave="aud_f2"):
    r = client.post(f"{FRM}/plantillas", headers=auth(token), json={
        "clave": clave, "nombres": {"es": "F2", "en": "F2", "zh": "F2"}, "familia": "calidad", "contenido": CONTENIDO})
    assert r.status_code == 201, r.text
    p = r.json()["data"]
    vid = p["versiones"][0]["id"]
    r = client.post(f"{FRM}/versiones/{vid}/publicar", headers=auth(token), json={})
    assert r.status_code == 200, r.text
    return p["id"], vid


def _preparar(db):
    admin = _usuario(db, "admin-test-id")
    for uid in ("pm-test-id", "dev-test-id"):
        u = _usuario(db, uid)
        u.organization_id = admin.organization_id
    db.commit()
    return admin


def _auditoria(client, token, plantilla_id, tipo="calidad", **extra):
    r = client.post(BASE, headers=auth(token), json={"tipo": tipo, "plantilla_id": plantilla_id, "titulo": "Planta 1",
                                                      **extra})
    assert r.status_code == 201, r.text
    return r.json()["data"]


def _responder(client, token, aid, *pares, motivo=None, idem=None):
    lote = [{"pregunta": k, "valor": v, **({"clave_idempotencia": f"{idem}-{k}"} if idem else {})} for k, v in pares]
    return client.put(f"{BASE}/{aid}/respuestas", headers=auth(token), json={"respuestas": lote, "motivo": motivo})


# ── Ciclo completo ───────────────────────────────────────────────────────────

def test_ciclo_completo(client, db, admin_token, dev_token):
    from app.models.auditorias import AudAccion, AudConfiguracion, AudRespuesta
    from app.models.enterprise import AuditLog
    from app.services.formularios.evaluar import evaluar
    admin = _preparar(db)
    db.add(AudConfiguracion(organization_id=admin.organization_id, dias_verificacion_eficacia=0))
    db.commit()
    pid, _vid = _plantilla_publicada(client, admin_token)
    a = _auditoria(client, admin_token, pid, auditor_usuario_id="dev-test-id", auditado_id="pm-test-id")
    assert a["estado"] == "asignada" and a["origen"] == "auditorias" and a["codigo"].startswith("AUD-")
    aid = a["id"]
    # Solo el auditor la empieza; el responsable (admin) no la puede ejecutar estando asignada a otro.
    assert client.post(f"{BASE}/{aid}/empezar", headers=auth(admin_token), json={}).status_code == 403
    r = client.post(f"{BASE}/{aid}/empezar", headers=auth(dev_token), json={})
    assert r.status_code == 200, r.text
    assert r.json()["data"]["estado"] == "en_curso" and r.json()["data"]["permisos"]["responder"] is True
    # Incompleta: no se envía.
    assert client.post(f"{BASE}/{aid}/enviar", headers=auth(dev_token), json={}).status_code == 422
    r = _responder(client, dev_token, aid, ("pasillos", "nok"), ("etiquetas", "ok"), idem="k1")
    assert r.status_code == 200, r.text
    ev = r.json()["data"]["evaluacion"]
    # La evaluación del servidor es la común (misma función que la gemela TS).
    esperada = evaluar({"secciones": [{"clave": "orden", "preguntas": [
        {"clave": "pasillos", "tipo": "ok_nok_na", "critica": True, "clasificacion_hallazgo": "nc_mayor"},
        {"clave": "etiquetas", "tipo": "ok_nok_na"}, {"clave": "nota", "tipo": "texto_largo", "obligatoria": False}]}]},
        {"pasillos": "nok", "etiquetas": "ok"}, {"umbral_verde": 85, "umbral_ambar": 70})
    assert ev["nota"] == esperada["nota"] == 50 and ev["semaforo"] == "rojo" and ev["critica_fallada"] is True
    # Idempotente: el mismo lote otra vez no duplica nada.
    assert _responder(client, dev_token, aid, ("pasillos", "nok"), ("etiquetas", "ok"), idem="k1").status_code == 200
    assert db.query(AudRespuesta).filter(AudRespuesta.auditoria_id == aid).count() == 2
    r = client.post(f"{BASE}/{aid}/enviar", headers=auth(dev_token), json={})
    assert r.status_code == 200, r.text
    d = r.json()["data"]
    assert d["estado"] == "enviada" and d["nota"] == 50 and d["semaforo"] == "rojo"
    # Tras enviar: cambiar exige motivo y queda marcado.
    assert _responder(client, dev_token, aid, ("etiquetas", "ok")).status_code == 422
    r = _responder(client, dev_token, aid, ("etiquetas", "ok"), motivo="Revisado con el responsable")
    assert r.status_code == 200
    # Revisar (otra persona): el hallazgo propuesto pasa a hallazgo (NC mayor por la clasificación de la pregunta).
    r = client.post(f"{BASE}/{aid}/revisar", headers=auth(admin_token), json={})
    assert r.status_code == 200, r.text
    d = r.json()["data"]
    assert d["estado"] == "en_revision" and len(d["hallazgos"]) == 1
    h = d["hallazgos"][0]
    assert h["tipo"] == "nc_mayor" and h["pregunta"] == "pasillos" and h["codigo"].startswith("HAL-")
    # Nunca favorable con NC mayor abierta.
    r = client.post(f"{BASE}/{aid}/cerrar", headers=auth(admin_token), json={"conclusion": "favorable"})
    assert r.status_code == 409 and r.json()["code"] == "aud_nc_mayor_abierta"
    # Acción con 5 porqués; la hace el auditado (responsable de la acción).
    r = client.post(f"{BASE}/hallazgos/{h['id']}/acciones", headers=auth(admin_token), json={
        "clase": "correctiva", "metodo": "cinco_porques", "plan": "Despejar y señalizar",
        "analisis": {"porques": ["Palés en el pasillo", "Falta de zona marcada"], "causa_raiz": "Sin zona de palés"},
        "responsable_id": "dev-test-id"})
    assert r.status_code == 201, r.text
    acc = r.json()["data"]
    assert acc["metodo"] == "cinco_porques" and acc["analisis_causa"] == "Sin zona de palés"
    # Método no disponible (A3, D10) y análisis mal formado.
    assert client.post(f"{BASE}/hallazgos/{h['id']}/acciones", headers=auth(admin_token),
                       json={"metodo": "a3", "plan": "x"}).status_code == 422
    assert client.post(f"{BASE}/hallazgos/{h['id']}/acciones", headers=auth(admin_token),
                       json={"metodo": "ishikawa", "plan": "x", "analisis": {"ramas": {"otra": ["x"]}}}).status_code == 422
    r = client.post(f"{BASE}/acciones/{acc['id']}/hecha", headers=auth(dev_token))
    assert r.status_code == 200 and r.json()["data"]["estado"] == "hecha"
    # SoD: quien la hizo no la verifica (dev no tiene gestionar: 403 igualmente); verifica el admin.
    r = client.post(f"{BASE}/acciones/{acc['id']}/verificar", headers=auth(admin_token), json={"eficaz": True})
    assert r.status_code == 200, r.text
    assert db.get(AudAccion, acc["id"]).estado == "verificada"
    assert client.post(f"{BASE}/hallazgos/{h['id']}/corregido", headers=auth(dev_token)).status_code == 200
    r = client.post(f"{BASE}/hallazgos/{h['id']}/cerrar", headers=auth(admin_token), json={})
    assert r.status_code == 200, r.text
    r = client.post(f"{BASE}/{aid}/cerrar", headers=auth(admin_token), json={"conclusion": "favorable"})
    assert r.status_code == 200, r.text
    assert r.json()["data"]["estado"] == "cerrada"
    acciones = {x for (x,) in db.query(AuditLog.action).filter(AuditLog.resource == "auditorias",
                                                                AuditLog.resource_id == aid)}
    assert {"CREATE", "START", "SUBMIT", "UPDATE_AFTER_SUBMIT", "REVIEW", "CLOSE"} <= acciones


def test_la_accion_nace_como_tarea_y_la_sigue(client, db, admin_token, dev_token):
    from app.models.auditorias import AudConfiguracion
    from app.models.project import Project
    from app.models.task import Task
    admin = _preparar(db)
    # PENDIENTE 94: antes se saltaba sin proyecto en el escenario; ahora se crea el que hace falta.
    from app.models.project import ProjectStatus, ProjectType
    proyecto = Project(code="AUD-ACC", name="Acciones de auditoría", organization_id=admin.organization_id,
                       project_type=ProjectType.consulting, status=ProjectStatus.active, created_by=admin.id)
    db.add(proyecto)
    db.flush()
    db.add(AudConfiguracion(organization_id=admin.organization_id, proyecto_acciones_id=proyecto.id,
                            dias_verificacion_eficacia=30))
    db.commit()
    pid, _ = _plantilla_publicada(client, admin_token, "aud_f2_tarea")
    aid = _auditoria(client, admin_token, pid, auditor_usuario_id="dev-test-id")["id"]
    client.post(f"{BASE}/{aid}/empezar", headers=auth(dev_token), json={})
    _responder(client, dev_token, aid, ("pasillos", "ok"), ("etiquetas", "nok"))
    client.post(f"{BASE}/{aid}/enviar", headers=auth(dev_token), json={})
    h = client.post(f"{BASE}/{aid}/revisar", headers=auth(admin_token), json={}).json()["data"]["hallazgos"][0]
    acc = client.post(f"{BASE}/hallazgos/{h['id']}/acciones", headers=auth(admin_token),
                      json={"plan": "Reetiquetar", "responsable_id": "dev-test-id"}).json()["data"]
    assert acc["tarea"] is not None
    client.post(f"{BASE}/acciones/{acc['id']}/hecha", headers=auth(dev_token))
    assert getattr(db.get(Task, acc["tarea"]["id"]).status, "value", None) == "done"
    # Verificación diferida: antes de la fecha, 409.
    r = client.post(f"{BASE}/acciones/{acc['id']}/verificar", headers=auth(admin_token), json={"eficaz": True})
    assert r.status_code == 409 and r.json()["code"] == "aud_verificacion_antes_de_plazo"


# ── SoD del módulo ───────────────────────────────────────────────────────────

def test_independencia_por_tipo_y_violacion_registrada(client, db, admin_token):
    from app.models.billing_reports import SodRule, SodViolation
    admin = _preparar(db)
    pid, _ = _plantilla_publicada(client, admin_token, "aud_f2_sod")
    # Auditor = auditado en un tipo que exige independencia (calidad): 403 y registrada.
    r = client.post(BASE, headers=auth(admin_token), json={"tipo": "calidad", "plantilla_id": pid,
                                                            "auditor_usuario_id": "pm-test-id",
                                                            "auditado_id": "pm-test-id"})
    assert r.status_code == 403 and r.json()["code"] == "aud_sod_auditor_es_auditado"
    regla = db.query(SodRule).filter(SodRule.organization_id == admin.organization_id,
                                     SodRule.module_a == "auditorias", SodRule.action_a == "ser_auditado").first()
    assert regla is not None
    assert db.query(SodViolation).filter(SodViolation.rule_id == regla.id).count() >= 1
    # Quien la ejecuta no la revisa (calidad); en 5S (sin independencia) sí puede.
    aid = _auditoria(client, admin_token, pid, auditor_usuario_id="admin-test-id")["id"]
    client.post(f"{BASE}/{aid}/empezar", headers=auth(admin_token), json={})
    _responder(client, admin_token, aid, ("pasillos", "ok"), ("etiquetas", "ok"))
    assert client.post(f"{BASE}/{aid}/enviar", headers=auth(admin_token), json={}).status_code == 200
    r = client.post(f"{BASE}/{aid}/revisar", headers=auth(admin_token), json={})
    assert r.status_code == 403 and r.json()["code"] == "aud_sod_ejecutor_no_cierra"
    aid5 = _auditoria(client, admin_token, pid, tipo="cinco_s", auditor_usuario_id="admin-test-id")["id"]
    client.post(f"{BASE}/{aid5}/empezar", headers=auth(admin_token), json={})
    _responder(client, admin_token, aid5, ("pasillos", "ok"), ("etiquetas", "ok"))
    client.post(f"{BASE}/{aid5}/enviar", headers=auth(admin_token), json={})
    assert client.post(f"{BASE}/{aid5}/revisar", headers=auth(admin_token), json={}).status_code == 200


def test_quien_hace_la_accion_no_la_verifica(client, db, admin_token, pm_token):
    from app.models.auditorias import AudConfiguracion
    admin = _preparar(db)
    db.add(AudConfiguracion(organization_id=admin.organization_id, dias_verificacion_eficacia=0))
    db.commit()
    pid, _ = _plantilla_publicada(client, admin_token, "aud_f2_sod2")
    aid = _auditoria(client, admin_token, pid, auditor_usuario_id="pm-test-id")["id"]
    client.post(f"{BASE}/{aid}/empezar", headers=auth(pm_token), json={})
    _responder(client, pm_token, aid, ("pasillos", "ok"), ("etiquetas", "nok"))
    client.post(f"{BASE}/{aid}/enviar", headers=auth(pm_token), json={})
    h = client.post(f"{BASE}/{aid}/revisar", headers=auth(admin_token), json={}).json()["data"]["hallazgos"][0]
    acc = client.post(f"{BASE}/hallazgos/{h['id']}/acciones", headers=auth(admin_token),
                      json={"plan": "x", "responsable_id": "admin-test-id"}).json()["data"]
    assert client.post(f"{BASE}/acciones/{acc['id']}/hecha", headers=auth(admin_token)).status_code == 200
    r = client.post(f"{BASE}/acciones/{acc['id']}/verificar", headers=auth(admin_token), json={"eficaz": True})
    assert r.status_code == 403 and r.json()["code"] == "aud_sod_ejecutor_no_verifica"
    assert client.post(f"{BASE}/acciones/{acc['id']}/verificar", headers=auth(pm_token),
                       json={"eficaz": True}).status_code == 200
    # Quien corrigió no cierra.
    assert client.post(f"{BASE}/hallazgos/{h['id']}/corregido", headers=auth(pm_token)).status_code == 200
    r = client.post(f"{BASE}/hallazgos/{h['id']}/cerrar", headers=auth(pm_token), json={})
    assert r.status_code == 403 and r.json()["code"] == "aud_sod_corrector_no_cierra"


def test_reglas_sod_del_modulo_sembradas_y_con_texto():
    from app.services.auditorias.comun import REGLAS_SOD
    from app.services.grc_sod import DEFAULT_SOD_RULES
    from app.services.textos_de_salida import TEXTOS
    del_modulo = {(r["action_a"], r["action_b"]) for r in DEFAULT_SOD_RULES if r["module_a"] == "auditorias"}
    assert del_modulo == set(REGLAS_SOD)
    for r in DEFAULT_SOD_RULES:
        if r["module_a"] == "auditorias":
            assert r["action_b"] != "aprobar"      # no son de autoaprobación
            assert set(TEXTOS[r["description"]]) >= set(IDIOMAS)


# ── Bandeja única, lista, panel, informe ─────────────────────────────────────

def test_bandeja_con_los_dos_origenes(client, db, admin_token, dev_token):
    from app.models.auditorias import AudAccion, AudHallazgo
    from app.models.certificaciones import CertAuditoria
    from app.services.auditorias.catalogo import asegurar_tipos
    from app.services.auditorias.datos import siguiente_codigo
    admin = _preparar(db)
    pid, _ = _plantilla_publicada(client, admin_token, "aud_f2_bandeja")
    aid = _auditoria(client, admin_token, pid, auditor_usuario_id="dev-test-id")["id"]
    r = client.get(f"{BASE}/bandeja", headers=auth(dev_token))
    assert r.status_code == 200
    assert any(e["clase"] == "ejecutar" and e["id"] == aid for e in r.json()["data"]["elementos"])
    # Una acción de Certificaciones a cargo de dev sale en la misma bandeja.
    asegurar_tipos(db, admin.organization_id)
    c = CertAuditoria(organization_id=admin.organization_id, codigo=siguiente_codigo(db, CertAuditoria,
                                                                                    admin.organization_id, "AUD"),
                      tipo="interna", estado="en_curso", responsable_id="admin-test-id")
    db.add(c)
    db.flush()
    h = AudHallazgo(organization_id=admin.organization_id, origen="certificacion", auditoria_id=c.id,
                    codigo=siguiente_codigo(db, AudHallazgo, admin.organization_id, "HAL"), tipo="nc_menor",
                    titulo="Cert", estado="en_correccion")
    db.add(h)
    db.flush()
    db.add(AudAccion(organization_id=admin.organization_id, origen="certificacion", hallazgo_id=h.id, plan="Cert",
                     responsable_id="dev-test-id", estado="abierta"))
    db.commit()
    r = client.get(f"{BASE}/bandeja", headers=auth(dev_token))
    elems = r.json()["data"]["elementos"]
    assert any(e["clase"] == "hacer" and e["origen"] == "certificacion" for e in elems)
    assert all(e["origen"] == "certificacion" for e in client.get(
        f"{BASE}/bandeja", headers=auth(dev_token), params={"origen": "certificacion"}).json()["data"]["elementos"])
    # La lista del gestor tiene las dos; la ficha de una de Certificaciones no se ejecuta aquí.
    lista = client.get(BASE, headers=auth(admin_token)).json()["data"]
    assert {x["origen"] for x in lista} >= {"auditorias", "certificacion"}
    r = client.post(f"{BASE}/{c.id}/empezar", headers=auth(admin_token), json={})
    assert r.status_code == 409 and r.json()["code"] == "aud_de_certificacion"


def test_panel_e_informe_pdf(client, db, admin_token, dev_token):
    from app.models.enterprise import AuditLog
    _preparar(db)
    pid, _ = _plantilla_publicada(client, admin_token, "aud_f2_pdf")
    aid = _auditoria(client, admin_token, pid, auditor_usuario_id="dev-test-id")["id"]
    client.post(f"{BASE}/{aid}/empezar", headers=auth(dev_token), json={})
    _responder(client, dev_token, aid, ("pasillos", "ok"), ("etiquetas", "ok"))
    client.post(f"{BASE}/{aid}/enviar", headers=auth(dev_token), json={})
    r = client.get(f"{BASE}/{aid}/informe", headers=auth(dev_token), params={"idioma": "en"})
    assert r.status_code == 200 and r.headers["content-type"].startswith("application/pdf")
    assert r.content[:4] == b"%PDF"
    assert db.query(AuditLog).filter(AuditLog.action == "EXPORT", AuditLog.resource == "exportaciones").count() >= 1
    r = client.get(f"{BASE}/panel", headers=auth(admin_token))
    assert r.status_code == 200 and r.json()["data"]["auditorias"] >= 1
    assert client.get(f"{BASE}/panel", headers=auth(dev_token)).status_code == 403


def test_evidencia_en_documentos_y_clasificada(client, db, admin_token, dev_token):
    from app.models.auditorias import AudEvidencia
    from app.models.documents import Document
    _preparar(db)
    pid, _ = _plantilla_publicada(client, admin_token, "aud_f2_evid")
    aid = _auditoria(client, admin_token, pid, auditor_usuario_id="dev-test-id")["id"]
    client.post(f"{BASE}/{aid}/empezar", headers=auth(dev_token), json={})
    png = (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4"
           b"\x89\x00\x00\x00\rIDATx\x9cc\xf8\xff\xff?\x00\x05\xfe\x02\xfe\xa7\x35\x81\x84\x00\x00\x00\x00IEND\xaeB`\x82")
    r = client.post(f"{BASE}/{aid}/evidencias", headers=auth(dev_token), data={"tipo": "foto", "pregunta": "pasillos"},
                    files={"fichero": ("foto.png", png, "image/png")})
    assert r.status_code == 201, r.text
    e = db.get(AudEvidencia, r.json()["data"]["id"])
    assert e.huella and e.ubicacion is None              # D8: sin ubicación si el tipo no la exige
    doc = db.get(Document, e.document_id)
    assert doc.organization_id is not None and doc.clasificacion in ("confidencial", "restringido")
    r = client.get(f"{BASE}/evidencias/{e.id}/contenido", headers=auth(dev_token))
    assert r.status_code == 200 and r.content.startswith(b"\x89PNG")
    r = client.post(f"{BASE}/{aid}/firmas", headers=auth(dev_token), data={"rol": "auditor"},
                    files={"fichero": ("firma.png", png, "image/png")})
    assert r.status_code == 200 and r.json()["data"]["firma_auditor"] is True


# ── Capacidades, aislamiento y registro ──────────────────────────────────────

def test_capacidades_y_aislamiento(client, db, admin_token, dev_token, sub_token):
    from app.core.errores import ErrorDeDominio
    from app.services.auditorias import ejecucion
    _preparar(db)
    assert client.get(f"{BASE}/bandeja", headers=auth(sub_token)).status_code == 403
    assert client.post(BASE, headers=auth(dev_token), json={"tipo": "calidad"}).status_code == 403
    pid, _ = _plantilla_publicada(client, admin_token, "aud_f2_aisl")
    a = _auditoria(client, admin_token, pid)
    # Sin gestionar y sin participar: no la ve (404).
    assert client.get(f"{BASE}/{a['id']}", headers=auth(dev_token)).status_code == 404
    ajeno = _otra_empresa(db)
    with pytest.raises(ErrorDeDominio) as e:
        ejecucion.ficha(db, ajeno, a["id"])
    assert e.value.status_code == 404


def test_version_borrador_no_vale():
    fuente = (REPO / "app" / "services" / "auditorias" / "ejecucion.py").read_text(encoding="utf8")
    assert 'raise error(409, "aud_version_no_publicada"' in fuente


def test_rutas_con_su_capacidad_en_literal_y_registro_abac():
    fuente = (REPO / "app" / "api" / "v1" / "endpoints" / "auditorias.py").read_text(encoding="utf8")
    escrituras = re.findall(r'@router\.(post|put|patch|delete)\("([^"]*)"', fuente)
    assert len(escrituras) == 21
    assert fuente.count('requiere_capacidad("auditorias.gestionar")') == 12   # 11 escrituras + el panel
    assert fuente.count('requiere_capacidad("auditorias.ejecutar")') == 9
    assert fuente.count('requiere_capacidad("auditorias.plantillas")') == 1
    texto = (REPO / "app" / "core" / "abac_registry.py").read_text(encoding="utf8")
    assert '"/api/v1/auditorias"' in texto and '"/api/v1/certificaciones"' in texto
    guardas = (REPO / "tests" / "test_guardas_deniegan.py").read_text(encoding="utf8")
    assert "(Auditorías F2, docs/AUDITORIAS.md §11): +21" in guardas   # el número lo suben otros bloques
    from app.core.capacidades import CAPACIDADES
    assert CAPACIDADES["auditorias.ver"].sonda.ruta == "/api/v1/auditorias/bandeja"
    assert CAPACIDADES["auditorias.gestionar"].sonda.ruta == "/api/v1/auditorias/panel"


def test_bpm_textos_y_codigos_de_error():
    from app.core.codigos_de_error import TODOS
    from app.services.bpmn_process_service import PROCESS_CATALOGUE
    from app.services.textos_de_salida import TEXTOS
    claves = {e["key"]: e for e in PROCESS_CATALOGUE}
    assert len(claves["audit_execution"]["steps"]) == 8 and len(claves["audit_nonconformity_capa"]["steps"]) == 8
    assert "informe PDF" in claves["audit_execution"]["description"]
    for c in ("aud_sod_auditor_es_auditado", "aud_sod_ejecutor_no_cierra", "aud_sod_corrector_no_cierra",
              "aud_sod_ejecutor_no_verifica", "aud_incompleta", "aud_nc_mayor_abierta", "aud_metodo_no_disponible",
              "aud_verificacion_antes_de_plazo", "aud_de_certificacion"):
        assert c in TODOS
        for idioma in IDIOMAS:
            texto = (REPO / "frontend" / "src" / "i18n" / "langs" / f"{idioma}.mjs").read_text(encoding="utf8")
            assert f"    {c}: " in texto, (idioma, c)
    for clave in ("aud.aviso.asignada", "aud.aviso.enviada", "aud.aviso.accion_asignada", "aud.pdf.subtitulo"):
        assert set(TEXTOS[clave]) >= set(IDIOMAS)


def test_pantallas_menu_y_traducciones():
    nav = (REPO / "frontend" / "src" / "permisos" / "navegacion.ts").read_text(encoding="utf8")
    assert "'/auditorias', '/auditorias/:id', '/auditorias/formularios'" in nav
    app_tsx = (REPO / "frontend" / "src" / "App.tsx").read_text(encoding="utf8")
    assert 'path="/auditorias"' in app_tsx and 'path="/auditorias/:id"' in app_tsx
    menu = (REPO / "frontend" / "src" / "components" / "layout" / "menuLateral.tsx").read_text(encoding="utf8")
    assert "id: 'auditorias'" in menu and "groupKey: 'group_audits'" in menu
    for idioma in IDIOMAS:
        texto = (REPO / "frontend" / "src" / "i18n" / "langs" / f"{idioma}.mjs").read_text(encoding="utf8")
        assert "\n  aud: {" in texto.replace("\r\n", "\n")
        for k in ("group_audits", "imagen_estandar", "etiquetas_riesgo", "bandeja_verificar", "metodo_ocho_d"):
            assert f"    {k}: " in texto, (idioma, k)
    # El ejecutor y la vista previa usan la MISMA pieza y la MISMA evaluación (sin una tercera lógica).
    ejecutor = (REPO / "frontend" / "src" / "components" / "auditorias" / "Ejecutor.tsx").read_text(encoding="utf8")
    previa = (REPO / "frontend" / "src" / "components" / "formularios" / "VistaPrevia.tsx").read_text(encoding="utf8")
    for f in (ejecutor, previa):
        assert "lib/formularios/evaluar" in f and "CampoDePregunta" in f


# ── Numeración común (docs/NUMERACION.md) ────────────────────────────────────

def test_codigos_por_la_numeracion_comun_saltan_los_usados(db):
    """AUD-/HAL- salen de `numbering.siguiente_codigo`: arrancan en el mayor usado y saltan los ocupados
    (antes `count()+1` repetía códigos tras un borrado)."""
    from app.models.auditorias import AudAuditoria
    from app.models.certificaciones import CertAuditoria
    from app.services.auditorias.catalogo import asegurar_tipos
    from app.services.auditorias.datos import siguiente_codigo
    admin = _preparar(db)
    org = admin.organization_id
    asegurar_tipos(db, org)
    # Hay una AUD-0007 de Certificaciones (otro origen, misma tabla) y ninguna más.
    db.add(CertAuditoria(organization_id=org, codigo="AUD-0007", tipo="interna", estado="planificada"))
    db.commit()
    primero = siguiente_codigo(db, AudAuditoria, org, "AUD")
    assert primero == "AUD-0008"
    db.add(AudAuditoria(organization_id=org, codigo="AUD-0009", tipo="calidad", estado="planificada"))
    db.commit()
    # La AUD-0009 ya está usada: se salta.
    assert siguiente_codigo(db, AudAuditoria, org, "AUD") == "AUD-0010"
    fuente = (REPO / "app" / "services" / "auditorias" / "datos.py").read_text(encoding="utf8")
    assert "numbering import" in fuente and "count(" not in fuente
