"""Auditorías F7 (30-11-2026, docs/AUDITORIAS.md §16): los otros cinco formularios en el motor común, el séptimo
lenguaje de condiciones en el común y la IA de auditorías como propuesta.

Escritos sin ejecutar (orden del usuario): se ejecutan en la prueba general.

- Adaptadores (`formularios/adaptadores.py`): ida y vuelta SIN pérdida de cada forma guardada (PIR, desempeño,
  actas, campos libres del Service Desk y de los formularios públicos) y la copia CONGELADA de la migración 242 da
  exactamente lo mismo.
- Migraciones 241/242: una sola cabeza, encadenadas, autónomas (no importan `app`), destructiva anotada.
- `evaluar` con `contexto` (Python; la gemela TS pasa los mismos casos del fichero común).
- `aplica_si` de Certificaciones: paridad con la evaluación de antes (copiada aquí) en el lenguaje común.
- IA: apagada por defecto (409), lo confidencial sin IA local no sale (409) y con local va solo a ella.
"""
from __future__ import annotations

import importlib.util
import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]


def _m(nombre: str):
    spec = importlib.util.spec_from_file_location(nombre, REPO / "alembic" / "versions" / f"{nombre}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


# ── Migraciones ─────────────────────────────────────────────────────────────

def test_migraciones_encadenadas_y_autonomas():
    m241, m242 = _m("241_formularios_comunes"), _m("242_formularios_comunes_datos")
    assert m241.down_revision == "240_flujos_en_motor_bpmn"
    assert m242.down_revision == "241_formularios_comunes"
    for nombre in ("241_formularios_comunes", "242_formularios_comunes_datos"):
        fuente = (REPO / "alembic" / "versions" / f"{nombre}.py").read_text(encoding="utf-8")
        assert not re.search(r"^\s*(from|import) app\b", fuente, re.M), nombre
    assert "`242_formularios_comunes_datos`" in (REPO / "alembic" / "NAMING_CONVENTION.md").read_text(encoding="utf-8")
    assert "242 `formularios_comunes_datos`" in (REPO / "docs" / "DESPLIEGUE.md").read_text(encoding="utf-8")


def test_una_sola_cabeza():
    revisiones, padres = set(), set()
    for f in (REPO / "alembic" / "versions").glob("*.py"):
        t = f.read_text(encoding="utf-8", errors="ignore")
        r = re.search(r'^revision\s*=\s*"([^"]+)"', t, re.M)
        d = re.search(r'^down_revision\s*=\s*"([^"]+)"', t, re.M)
        if r:
            revisiones.add(r.group(1))
        if d:
            padres.add(d.group(1))
    assert len(revisiones - padres) == 1


# ── Adaptadores: ida y vuelta y paridad con la copia congelada ─────────────

PIR_CRIT = [{"clave": "objetivos", "texto": "Se consiguieron", "resultado": "si", "comentario": "bien"},
            {"clave": "Raro-Clave", "texto": "Otro", "resultado": None, "comentario": ""}]
PIR_PREG = [{"clave": "bien", "texto": "¿Qué fue bien?", "respuesta": "todo"},
            {"clave": "objetivos", "texto": "Misma clave que un criterio", "respuesta": ""}]
PREGUNTAS_DES = [
    {"id": "q1", "key": "score_quality", "label": "Calidad", "hint": "Rigor", "kind": "rating_5", "order": 0,
     "required": True, "scale_min": 1, "scale_max": 5},
    {"id": "q2", "key": "likert", "label": "Acuerdo", "hint": None, "kind": "scale_likert", "order": 1,
     "required": False, "scale_min": None, "scale_max": None},
    {"id": "q3", "key": "yes", "label": "¿Sí?", "hint": None, "kind": "yes_no", "order": 2, "required": False,
     "scale_min": None, "scale_max": None},
    {"id": "q4", "key": "Texto Libre", "label": "Comentario", "hint": None, "kind": "text_long", "order": 3,
     "required": False, "scale_min": None, "scale_max": None},
]
ANSWERS = {"score_quality": 4, "likert": "3", "yes": "yes", "Texto Libre": "hola", "legacy_score": 2.5}
CHECKLIST = [{"item": "charger", "ok": True, "note": ""}, {"item": "Funda de cuero", "ok": False, "note": "rota"}]
CAMPOS_SD = [
    {"id": "affected_environment", "label": "Entorno", "type": "select", "required": False,
     "options": ["produccion", "Pre Producción"], "visible_when": {"field": "ticket_type", "in": ["incident"]}},
    {"id": "ci.hostname", "label": "Equipo", "type": "context_ci", "required": True, "data_source": "ci",
     "data_attribute": "hostname"},
    {"id": "fecha", "label": "Fecha", "type": "date", "visible_when": {"field": "ci.hostname", "answered": True}},
]
VALORES_SD = {"affected_environment": "Pre Producción", "ci.hostname": "srv-01", "fuera_de_la_definicion": 7}


def _ambos():
    from app.services.formularios import adaptadores
    return adaptadores, _m("242_formularios_comunes_datos")


def test_pir_ida_y_vuelta_y_paridad():
    a, m = _ambos()
    for mod in (a, m):
        d = mod.pir_definicion([{k: c[k] for k in ("clave", "texto")} for c in PIR_CRIT],
                               [{k: p[k] for k in ("clave", "texto")} for p in PIR_PREG])
        r = mod.pir_respuestas(d, PIR_CRIT, PIR_PREG)
        crit, preg = mod.pir_desde_motor(d, r)
        assert crit == PIR_CRIT and preg == PIR_PREG
        claves = [p["clave"] for p in mod.preguntas_de(d)]
        assert len(claves) == len(set(claves)), "claves únicas en la versión"
        assert all(re.fullmatch(r"[a-z][a-z0-9_]{0,79}", c) for c in claves)
    assert a.pir_definicion(PIR_CRIT, PIR_PREG) == m.pir_definicion(PIR_CRIT, PIR_PREG)


def test_desempeno_ida_y_vuelta_y_paridad():
    a, m = _ambos()
    for mod in (a, m):
        usadas: set = set()
        d = {"secciones": [{"clave": "cuestionario", "preguntas": [mod.desempeno_pregunta(q, usadas)
                                                                   for q in PREGUNTAS_DES]}]}
        for q, p in zip(PREGUNTAS_DES, mod.preguntas_de(d)):
            assert mod.desempeno_desde_pregunta(p) == q
        r = mod.desempeno_respuestas(d, ANSWERS)
        assert r[next(p["clave"] for p in mod.preguntas_de(d) if p["extra"]["clave"] == "yes")]["valor"] == "si"
        assert mod.desempeno_desde_respuestas(d, r) == ANSWERS
    assert a.desempeno_respuestas(a.desempeno_definicion(PREGUNTAS_DES), ANSWERS) == \
        m.desempeno_respuestas(m.desempeno_definicion(PREGUNTAS_DES), ANSWERS)


def test_actas_ida_y_vuelta_y_paridad():
    a, m = _ambos()
    for mod in (a, m):
        d = mod.acta_definicion(CHECKLIST)
        assert mod.acta_desde_motor(d, mod.acta_respuestas(d, CHECKLIST)) == CHECKLIST
    assert a.acta_definicion(CHECKLIST) == m.acta_definicion(CHECKLIST)


def test_campos_libres_ida_y_vuelta_y_paridad():
    a, m = _ambos()
    for mod in (a, m):
        d = mod.campos_definicion(CAMPOS_SD, "service_desk")
        vuelta = mod.campos_desde_motor(d)
        assert [c["id"] for c in vuelta] == [c["id"] for c in CAMPOS_SD]
        assert vuelta[0]["options"] == CAMPOS_SD[0]["options"]
        assert vuelta[1]["data_source"] == "ci" and vuelta[1]["type"] == "context_ci"
        assert vuelta[2]["visible_when"] == CAMPOS_SD[2]["visible_when"], "la referencia vuelve a su id"
        assert mod.campos_desde_respuestas(d, mod.campos_respuestas(d, VALORES_SD)) == VALORES_SD
    assert a.campos_definicion(CAMPOS_SD, "publico") == m.campos_definicion(CAMPOS_SD, "publico")


def test_condiciones_remapeadas_se_evaluan_con_el_contexto_del_ticket():
    from app.services.formularios import adaptadores
    from app.services.formularios.evaluar import evaluar
    d = adaptadores.campos_definicion(CAMPOS_SD, "service_desk")
    r = adaptadores.campos_respuestas(d, VALORES_SD)
    ev = evaluar(d, r, {"contexto": {"ticket_type": "incident"}})
    claves = [p["clave"] for p in adaptadores.preguntas_de(d)]
    assert ev["preguntas"][claves[0]]["visible"] is True
    assert ev["preguntas"][claves[2]]["visible"] is True, "visible porque el campo del CI tiene valor"
    ev = evaluar(d, {}, {"contexto": {"ticket_type": "change"}})
    assert ev["preguntas"][claves[0]]["visible"] is False
    assert "falta" in ev["preguntas"][claves[1]]["errores"]


def test_la_copia_congelada_es_la_del_servicio():
    """La migración lleva el texto de los adaptadores al escribirla: si se cambian, se mira aquí."""
    fuente = (REPO / "app" / "services" / "formularios" / "adaptadores.py").read_text(encoding="utf-8")
    mig = (REPO / "alembic" / "versions" / "242_formularios_comunes_datos.py").read_text(encoding="utf-8")
    for nombre in ("pir_definicion", "pir_respuestas", "pir_desde_motor", "desempeno_pregunta",
                   "desempeno_respuestas", "desempeno_desde_respuestas", "acta_definicion", "acta_respuestas",
                   "acta_desde_motor", "campos_definicion", "campos_desde_motor", "campos_respuestas",
                   "campos_desde_respuestas"):
        bloque = re.search(rf"^def {nombre}\(.*?(?=^def |\Z)", fuente, re.M | re.S).group(0).strip()
        assert bloque in mig, nombre


# ── Motor: módulos fuera de la biblioteca, extra fuera de la huella antigua ─

def test_la_biblioteca_no_ofrece_los_formularios_de_modulo():
    fuente = (REPO / "app" / "services" / "formularios" / "plantillas.py").read_text(encoding="utf-8")
    assert "USOS_DE_MODULO" in fuente
    from app.models.formularios import USOS, USOS_DE_MODULO
    assert set(USOS_DE_MODULO) <= set(USOS)


def test_extra_no_cambia_la_huella_de_lo_ya_publicado():
    fuente = (REPO / "app" / "services" / "formularios" / "esquema.py").read_text(encoding="utf-8")
    assert 'k != "extra" or getattr(p, "extra", None) is not None' in fuente


def test_modulos_definir_y_envio(db):
    """Una definición igual no crea versión; una distinta crea y publica la siguiente; el envío se evalúa."""
    from app.models.formularios import FrmVersion
    from app.services.formularios import adaptadores, modulos
    org = "1"
    p = modulos.plantilla_de_modulo(db, org, uso="acta", clave="acta_prueba", nombres={"es": "Actas"})
    v1 = modulos.definir(db, p, adaptadores.acta_definicion(CHECKLIST))
    assert v1.estado == "publicada" and v1.huella
    assert modulos.definir(db, p, adaptadores.acta_definicion(CHECKLIST)).id == v1.id
    v2 = modulos.definir(db, p, adaptadores.acta_definicion(CHECKLIST + [{"item": "raton"}]))
    assert v2.numero == v1.numero + 1 and db.get(FrmVersion, v1.id).estado == "publicada"
    d = modulos.definicion(db, v2)
    e = modulos.guardar_envio(db, org, uso="acta", origen_tipo="acta_alm", origen_id="acta-x", version=v2,
                              respuestas=adaptadores.acta_respuestas(d, CHECKLIST))
    assert e.id == "acta-x" and e.resultado["completa"] is True
    assert adaptadores.acta_desde_motor(d, e.respuestas)[:2] == CHECKLIST


# ── Séptimo lenguaje: `aplica_si` en el común (paridad con el de antes) ─────

def _evaluar_antiguo(expr, parametros):
    """La evaluación de `certificaciones/expresiones.py` antes de F7 (copiada para la paridad)."""
    from app.services.flujos_comunes.condiciones import leer_aplica_si
    if expr is None or (isinstance(expr, str) and not expr.strip()):
        return True

    def compara(valor, op, lit):
        try:
            if op == "==":
                return valor == lit
            if op == "!=":
                return valor != lit
            if op == "in":
                return valor in lit
            if valor is None:
                return False
            return {">": valor > lit, ">=": valor >= lit, "<": valor < lit, "<=": valor <= lit}[op]
        except TypeError:
            return False
    return any(all(compara(parametros.get(p), op, lit) for p, op, lit in conj) for conj in leer_aplica_si(expr))


CASOS_APLICA_SI = [
    ("", {}), (None, {}),
    ("trata_datos == true", {"trata_datos": True}), ("trata_datos == true", {"trata_datos": False}),
    ("trata_datos == true", {}), ("empleados >= 50", {"empleados": 50}), ("empleados >= 50", {"empleados": 10}),
    ("empleados > 50", {}), ("sector == 'salud'", {"sector": "salud"}), ("sector == 'salud'", {"sector": "Salud"}),
    ("sector != 'salud'", {}), ("sector != 'salud'", {"sector": "banca"}),
    ("sector in ['salud', 'banca']", {"sector": "banca"}), ("sector in ['salud', 'banca']", {"sector": "otro"}),
    ("nube == true and empleados < 10", {"nube": True, "empleados": 5}),
    ("nube == true and empleados < 10 or sector == 'salud'", {"nube": False, "sector": "salud"}),
    ("nube == true and empleados < 10 or sector == 'salud'", {"nube": False, "sector": "banca"}),
]


@pytest.mark.parametrize("expr,params", CASOS_APLICA_SI)
def test_aplica_si_paridad_con_el_lenguaje_comun(expr, params):
    from app.services.certificaciones import expresiones
    assert expresiones.evaluar(expr, params) == _evaluar_antiguo(expr, params), (expr, params)


def test_aplica_si_validar_sigue_igual():
    from app.services.certificaciones import expresiones
    assert expresiones.validar("a == 1 and b in ['x']", {"a", "b"}) is None
    assert "parámetro desconocido" in expresiones.validar("c == 1", {"a"})
    assert expresiones.validar("a = 1") is not None
    assert expresiones.validar("a in 3") is not None
    with pytest.raises(expresiones.ExpresionNoValida):
        expresiones.evaluar("a =", {})


def test_aplica_si_es_un_adaptador_registrado():
    from app.services.flujos_comunes.condiciones import ADAPTADORES
    assert "certificaciones_aplica_si" in ADAPTADORES
    fuente = (REPO / "app" / "services" / "certificaciones" / "expresiones.py").read_text(encoding="utf-8")
    assert "flujos_comunes" in fuente and "def _compara" not in fuente


def test_el_de_formularios_no_se_fusiona():
    fuente = (REPO / "app" / "services" / "formularios" / "evaluar.py").read_text(encoding="utf-8")
    assert "flujos_comunes" not in fuente


# ── IA de auditorías ─────────────────────────────────────────────────────────

class _U:
    id = "u-ia"
    organization_id = "1"


def test_ia_apagada_por_defecto(db):
    from app.services.auditorias import ia
    with pytest.raises(Exception) as e:
        ia.proponer_preguntas(db, _U(), {"texto": "Los extintores revisados cada año"})
    assert "aud_ia_desactivada" in str(getattr(e.value, "detail", e.value)) or getattr(e.value, "status_code", 409) == 409


def test_lo_confidencial_sin_ia_local_no_sale(db, monkeypatch):
    from app.services.auditorias import ia
    from app.services.conocimiento import ajustes, proveedores
    monkeypatch.setattr(ajustes, "texto", lambda db, clave, org: "interno")
    monkeypatch.setattr(proveedores, "proveedor_local", lambda db, org: None)
    with pytest.raises(Exception) as e:
        ia._proveedor(db, "1", "confidencial")
    assert getattr(e.value, "status_code", None) == 409
    assert ia._proveedor(db, "1", "interno") == (None, False), "hasta el tope va por la ruta normal del Hub"


def test_lo_confidencial_con_ia_local_va_solo_a_ella(db, monkeypatch):
    from app.services.auditorias import ia
    from app.services.conocimiento import ajustes, proveedores

    class _Local:
        id = "prov-local"
    monkeypatch.setattr(ajustes, "texto", lambda db, clave, org: "interno")
    monkeypatch.setattr(proveedores, "proveedor_local", lambda db, org: _Local())
    assert ia._proveedor(db, "1", "restringido") == ("prov-local", True)


def test_ia_es_una_funcion_del_hub_y_solo_propone():
    from app.services.ai_provider_service.rutas import MODULOS_DE_IA
    assert "auditorias" in MODULOS_DE_IA
    fuente = (REPO / "app" / "services" / "auditorias" / "ia.py").read_text(encoding="utf-8")
    assert "call_ai(" in fuente and "module=MODULO_IA" in fuente
    for prohibido in ("AudHallazgo(", "AudAccion(", "esquema.guardar(", "db.add("):
        assert prohibido not in fuente, prohibido


def test_json_de_la_ia():
    from app.services.auditorias import ia
    assert ia._json('```json\n[{"clave": "a"}]\n```') == [{"clave": "a"}]
    assert ia._json('Aquí va: {"x": 1} fin') == {"x": 1}
    with pytest.raises(Exception):
        ia._json("sin json")
