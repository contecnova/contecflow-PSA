"""Cierre de Auditorías F7 (01-12-2026, docs/AUDITORIAS.md §16.8): lo que F7 dejó fuera, completado.

Escritos sin ejecutar (orden del usuario): se ejecutan en la prueba general.

- PIR: el constructor común manda la definición y el servidor aplica las reglas del módulo
  (`pir_desde_editor`); añadir criterios a una PIR conserva las traducciones (`pir_combinada`); las de
  fábrica salen en los tres idiomas.
- Desempeño: el cuestionario entero se guarda desde el constructor común con los mismos ids y los textos por
  idioma; congelado fuera de borrador; respuestas y resultados de las listas en bloque.
- Definiciones en bloque (`modulos.definiciones`) iguales a las de una en una.
- ALM: el checklist de las actas sale del catálogo de formularios sin escribir nada.
- Traducción de cuestionarios de módulo: propuesta, sin tocar lo recibido ni guardar.
- Las funciones nuevas no tocan la copia congelada de la migración 242 (sigue igual que el servicio).
"""
from __future__ import annotations

import uuid
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]


# ── PIR ─────────────────────────────────────────────────────────────────────

def test_pir_desde_editor_aplica_las_reglas_del_modulo():
    from app.services.formularios import adaptadores
    d = adaptadores.pir_desde_editor({"secciones": [
        {"clave": "criterios", "preguntas": [
            {"clave": "objetivos", "tipo": "texto_corto", "textos": {"es": "Objetivos", "en": "Goals"},
             "ayudas": {"es": "Los del cambio"}, "opciones": [{"clave": "x", "textos": {"es": "X"}}],
             "obligatoria": False, "extra": {"modulo": "pir", "parte": "criterio", "clave": "Raro-Clave"}},
            {"clave": "Mal Clave", "textos": {"es": "Otro"}}]},
        {"clave": "preguntas", "preguntas": [{"clave": "bien", "tipo": "escala", "textos": {"zh": "好"}}]}]})
    crit, preg = d["secciones"][0]["preguntas"], d["secciones"][1]["preguntas"]
    assert [o["clave"] for o in crit[0]["opciones"]] == ["si", "parcial", "no"], "las opciones son las del módulo"
    assert crit[0]["tipo"] == "opcion_unica" and crit[0]["permite_na"] is False
    assert crit[0]["obligatoria"] is False and crit[1]["obligatoria"] is True
    assert crit[0]["textos"] == {"es": "Objetivos", "en": "Goals"} and crit[0]["ayudas"] == {"es": "Los del cambio"}
    assert crit[0]["extra"]["clave"] == "Raro-Clave", "la clave del módulo se conserva"
    assert crit[1]["clave"].startswith("c_") and adaptadores.CLAVE.match(crit[1]["clave"])
    assert preg[0]["tipo"] == "texto_largo" and preg[0]["obligatoria"] is False


def test_pir_combinada_conserva_las_traducciones_de_lo_que_no_cambia():
    from app.services.formularios import adaptadores
    actual = adaptadores.pir_desde_editor({"secciones": [
        {"clave": "criterios", "preguntas": [{"clave": "objetivos", "textos": {"es": "Objetivos", "en": "Goals"}}]},
        {"clave": "preguntas", "preguntas": []}]})
    nueva = adaptadores.pir_combinada(actual, [{"clave": "objetivos", "texto": "Objetivos"},
                                               {"clave": "nuevo", "texto": "Nuevo"}], [], "es")
    crit = nueva["secciones"][0]["preguntas"]
    assert crit[0]["textos"] == {"es": "Objetivos", "en": "Goals"}
    assert crit[1]["textos"] == {"es": "Nuevo"}
    claves = [p["clave"] for s in nueva["secciones"] for p in s["preguntas"]]
    assert len(claves) == len(set(claves))
    cambiado = adaptadores.pir_combinada(actual, [{"clave": "objetivos", "texto": "Otro texto"}], [], "es")
    assert cambiado["secciones"][0]["preguntas"][0]["textos"] == {"es": "Otro texto"}, "si cambia el texto, se rehace"
    assert adaptadores.pir_combinada(None, [{"clave": "a", "texto": "A"}], [], "es") == \
        adaptadores.pir_definicion([{"clave": "a", "texto": "A"}], [], "es")


def test_las_de_fabrica_salen_en_tres_idiomas():
    from app.services.pir.plantillas import de_fabrica
    f = de_fabrica("project", "en")["formulario"]
    for s in f["secciones"]:
        for p in s["preguntas"]:
            assert set(p["textos"]) == {"es", "en", "zh"}


def test_las_funciones_nuevas_no_cambian_la_copia_congelada():
    import re
    fuente = (REPO / "app" / "services" / "formularios" / "adaptadores.py").read_text(encoding="utf-8")
    mig = (REPO / "alembic" / "versions" / "242_formularios_comunes_datos.py").read_text(encoding="utf-8")
    for nombre in ("pir_definicion", "acta_definicion", "campos_desde_respuestas"):
        bloque = re.search(rf"^def {nombre}\(.*?(?=^def |\Z)", fuente, re.M | re.S).group(0).strip()
        assert bloque in mig, nombre
    assert "def pir_desde_editor" not in mig and "def pir_combinada" not in mig


# ── Motor: definiciones en bloque ───────────────────────────────────────────

def test_definiciones_en_bloque_iguales_a_las_de_una_en_una(db):
    from app.services.formularios import adaptadores, modulos
    org = "1"
    p = modulos.plantilla_de_modulo(db, org, uso="acta", clave=f"acta_bloque_{uuid.uuid4().hex[:6]}",
                                    nombres={"es": "Actas"})
    v1 = modulos.definir(db, p, adaptadores.acta_definicion([{"item": "charger"}]))
    v2 = modulos.definir(db, p, adaptadores.acta_definicion([{"item": "charger"}, {"item": "case"}]))
    bloque = modulos.definiciones(db, [v1.id, v2.id, v1.id], org)
    assert bloque[v1.id] == modulos.definicion(db, v1)
    assert bloque[v2.id] == modulos.definicion(db, v2)
    assert modulos.definiciones(db, []) == {}


# ── ALM: checklist desde el catálogo de formularios ─────────────────────────

def test_formulario_de_acta_sin_escribir_y_con_la_version_vigente(db, monkeypatch):
    from app.models.formularios import FrmVersion
    from app.services import alm_actas
    from app.services.formularios import adaptadores, modulos
    org = "1"
    monkeypatch.setattr(alm_actas, "checklist_de", lambda db, org: ["charger", "case"])
    antes = db.query(FrmVersion).count()
    f = alm_actas.formulario_de_acta(db, org)
    assert db.query(FrmVersion).count() == antes, "leer no crea versiones"
    items = [p["extra"]["item"] for s in f["definicion"]["secciones"] for p in s["preguntas"]]
    assert items == ["charger", "case"]
    plantilla = modulos.plantilla_de_modulo(db, org, uso="acta", clave="acta_alm",
                                            nombres=dict(adaptadores.NOMBRES["acta"]))
    from app.services.formato_regional import IDIOMA_DE_RESPALDO, idioma
    v = modulos.definir(db, plantilla, adaptadores.acta_definicion(["charger", "case"],
                                                                   idioma(db, org_id=org) or IDIOMA_DE_RESPALDO))
    f = alm_actas.formulario_de_acta(db, org)
    assert f["version_id"] == v.id and f["version"] == v.numero


def test_los_modales_de_alm_usan_el_ejecutor_comun():
    base = REPO / "frontend" / "src"
    fases = (base / "components" / "alm" / "almFases.tsx").read_text(encoding="utf-8")
    assert "EditorDeChecklist" not in fases and "RellenarFormulario" in fases
    for f in ("components/alm/AsignarModal.tsx", "components/alm/CerrarAsignacionModal.tsx", "pages/ALMAltasBajasPage.tsx"):
        src = (base / f).read_text(encoding="utf-8")
        assert "ChecklistDeActa" in src and "checklistDeActa(" in src, f


# ── Desempeño ───────────────────────────────────────────────────────────────

def _ciclo(db, estado="draft"):
    from app.models.performance import ReviewCycle, ReviewCycleStatus
    c = ReviewCycle(id=str(uuid.uuid4()), organization_id="1", name="Ciclo de prueba",
                    status=ReviewCycleStatus(estado))
    db.add(c)
    db.flush()
    return c


def test_guardar_formulario_conserva_ids_y_textos_por_idioma(db):
    from app.services.performance_service import motor
    c = _ciclo(db)
    motor.escribir_pregunta(db, c, {"key": "score_quality", "label": "Calidad", "kind": "rating_5", "order": 0,
                                    "required": True}, pregunta_id="q-calidad")
    motor.escribir_pregunta(db, c, {"key": "comentario", "label": "Comentario", "kind": "text_long", "order": 1},
                            pregunta_id="q-comentario")
    actuales = motor.formulario(db, c)["definicion"]["secciones"][0]["preguntas"]
    calidad = next(p for p in actuales if p["id"] == "q-calidad")
    calidad["textos"] = {"es": "Calidad", "en": "Quality", "zh": "质量"}
    nueva = {"clave": "si_o_no", "tipo": "si_no_na", "textos": {"es": "¿Repetirías?"}, "obligatoria": False}
    motor.guardar_formulario(db, c, [nueva, calidad])            # quita «comentario», reordena y añade una
    preguntas = motor.preguntas(db, c)
    assert [q.key for q in preguntas] == ["si_o_no", "score_quality"]
    q = next(x for x in preguntas if x.key == "score_quality")
    assert q.id == "q-calidad" and q.kind == "rating_5" and q.textos["en"] == "Quality"
    assert next(x for x in preguntas if x.key == "si_o_no").kind == "yes_no"


def test_guardar_formulario_rechaza_tipos_que_el_modulo_no_guarda(db):
    from app.services.performance_service import motor
    c = _ciclo(db)
    with pytest.raises(Exception) as e:
        motor.guardar_formulario(db, c, [{"clave": "foto", "tipo": "foto", "textos": {"es": "Foto"}}])
    assert getattr(e.value, "status_code", 422) == 422


def test_cambiar_el_label_por_la_ruta_de_siempre_no_borra_traducciones(db):
    from app.services.performance_service import motor
    c = _ciclo(db)
    fila = motor.escribir_pregunta(db, c, {"key": "k", "label": "Uno", "kind": "text_short",
                                           "textos": {"es": "Uno", "en": "One"}}, pregunta_id="q-uno")
    lengua = motor._idioma(db, c)
    motor.escribir_pregunta(db, c, {"label": "Otro"}, fila=fila)
    assert fila.textos[lengua] == "Otro"
    otros = {k: v for k, v in fila.textos.items() if k != lengua}
    assert otros and all(v in ("Uno", "One") for v in otros.values())


def test_las_listas_de_evaluaciones_leen_en_bloque():
    fuente = (REPO / "app" / "api" / "v1" / "endpoints" / "performance.py").read_text(encoding="utf-8")
    assert "[_ser_review(r) for r in" not in fuente, "ninguna lista serializa una a una"
    assert fuente.count("_ser_reviews(") >= 4
    motor = (REPO / "app" / "services" / "performance_service" / "motor.py").read_text(encoding="utf-8")
    assert "modulos.definiciones(" in motor and "def respuestas_y_resultados" in motor


# ── Traducción de cuestionarios de módulo ───────────────────────────────────

def test_traducir_definicion_propone_sin_tocar_lo_recibido(db):
    from app.services.formularios.traduccion import traducir_definicion

    class _U:
        id = None
        organization_id = "1"
    datos = {"secciones": [{"clave": "campos", "titulos": {}, "preguntas": [
        {"clave": "a", "tipo": "texto_corto", "textos": {"es": "Texto que no está en el catálogo"}}]}]}
    r = traducir_definicion(db, _U(), datos, origen="es", destinos=["en", "zh"])
    assert datos["secciones"][0]["preguntas"][0]["textos"] == {"es": "Texto que no está en el catálogo"}
    assert set(r["informe"]["idiomas"]) == {"en", "zh"}
    assert all(c["pendientes"] >= 0 for c in r["informe"]["idiomas"].values())


def test_rutas_nuevas_con_su_capacidad():
    perf = (REPO / "app" / "api" / "v1" / "endpoints" / "performance.py").read_text(encoding="utf-8")
    assert '@router.put("/cycles/{cycle_id}/formulario"' in perf and '/formulario/traducir"' in perf
    pir = (REPO / "app" / "api" / "v1" / "endpoints" / "pir.py").read_text(encoding="utf-8")
    assert '@router.post("/plantillas/traducir"' in pir
    pub = (REPO / "app" / "api" / "v1" / "endpoints" / "public_forms.py").read_text(encoding="utf-8")
    assert '@router.post("/traducir"' in pub
    alm = (REPO / "app" / "api" / "v1" / "endpoints" / "alm.py").read_text(encoding="utf-8")
    assert '@router.get("/acts/checklist"' in alm
