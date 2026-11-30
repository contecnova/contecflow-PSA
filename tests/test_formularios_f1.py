"""Auditorías F1: motor de formularios (constructor, versiones, biblioteca, bancos, norma, traducción).

Docs: docs/AUDITORIAS.md §10. Lo crítico:
- la evaluación de Python y la de TypeScript dan lo mismo: los dos lados pasan los MISMOS casos,
  leídos de `app/data/formularios/casos_de_paridad.json` (aquí y en
  `frontend/src/lib/formularios/evaluar.test.ts`);
- la validación de publicar (textos por idioma, opciones, escala, tolerancias, pesos, lógica que
  apunta a preguntas que existen y sin ciclos);
- borrador → publicar (huella) → nueva versión → diferencias; lo publicado no se toca ni por el
  servicio ni por el ORM (`before_flush`);
- duplicar, exportar/importar JSON, borrar solo lo que nunca se publicó, retirar y reactivar;
- segregación diseñador/publicador si la empresa la pide;
- aislamiento entre empresas (404) y capacidades (403);
- bancos, «generar desde norma» (catálogo de Certificaciones) y traducción con el catálogo local;
- auditoría encadenada de cada cambio, proceso BPM y rutas en la sonda de permisos.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from tests.conftest import auth
from tests.test_certificaciones import _otra_empresa, _usuario, contenido  # noqa: F401 (fixture)

REPO = Path(__file__).resolve().parents[1]
BASE = "/api/v1/formularios"
CASOS = json.loads((REPO / "app" / "data" / "formularios" / "casos_de_paridad.json").read_text(encoding="utf8"))
IDIOMAS = ("es", "en", "zh")


# ── Paridad Python / TypeScript (mismos casos en los dos lados) ──────────────

@pytest.mark.parametrize("caso", CASOS["condiciones"], ids=lambda c: c["nombre"])
def test_paridad_condiciones(caso):
    from app.services.formularios.evaluar import cumple
    valores = caso["valores"]
    assert cumple(caso["condicion"], lambda k: valores.get(k)) is caso["espera"]


def comprobar_evaluacion(r: dict, espera: dict) -> None:
    """Lo mismo que `comprobar` de evaluar.test.ts: solo lo que el caso pone en `espera`."""
    for clave in ("nota", "semaforo", "critica_fallada", "completa", "errores", "progreso"):
        if clave in espera:
            assert r[clave] == espera[clave], clave
    for s, nota in (espera.get("secciones") or {}).items():
        assert r["secciones"][s]["nota"] == nota, s
    for s, vis in (espera.get("secciones_visibles") or {}).items():
        assert r["secciones"][s]["visible"] is vis, s
    for p, vis in (espera.get("visibles") or {}).items():
        assert r["preguntas"][p]["visible"] is vis, p
    for p, errores in (espera.get("errores_por_pregunta") or {}).items():
        assert r["preguntas"][p]["errores"] == errores, p
    for p, puntos in (espera.get("puntos") or {}).items():
        assert r["preguntas"][p]["puntos"] == puntos, p
    for p, na in (espera.get("na") or {}).items():
        assert r["preguntas"][p]["na"] is na, p
    for p, muestras in (espera.get("muestras_falladas") or {}).items():
        assert r["preguntas"][p]["muestras_falladas"] == muestras, p
    if "hallazgos" in espera:
        assert [h["pregunta"] for h in r["hallazgos_propuestos"]] == espera["hallazgos"]
    for p, clasif in (espera.get("clasificaciones") or {}).items():
        assert next(h for h in r["hallazgos_propuestos"] if h["pregunta"] == p)["clasificacion"] == clasif, p


@pytest.mark.parametrize("caso", CASOS["evaluaciones"], ids=lambda c: c["nombre"])
def test_paridad_evaluaciones(caso):
    from app.services.formularios.evaluar import evaluar
    definicion = CASOS["definiciones"][caso["definicion"]]
    comprobar_evaluacion(evaluar(definicion, caso.get("respuestas"), caso.get("opciones")), caso["espera"])


def test_la_gemela_typescript_existe_y_lee_el_mismo_fichero():
    ts = (REPO / "frontend" / "src" / "lib" / "formularios" / "evaluar.ts").read_text(encoding="utf8")
    prueba = (REPO / "frontend" / "src" / "lib" / "formularios" / "evaluar.test.ts").read_text(encoding="utf8")
    assert "casos_de_paridad.json" in prueba
    from app.services.formularios.evaluar import COMBINADORES, OPERADORES, PUNTUABLES
    # Mismos operadores, en el mismo orden, en los dos lados.
    assert "export const OPERADORES = [" + ", ".join(f"'{o}'" for o in OPERADORES) + "]" in ts
    assert "export const COMBINADORES = [" + ", ".join(f"'{o}'" for o in COMBINADORES) + "]" in ts
    assert "export const PUNTUABLES = [" + ", ".join(f"'{o}'" for o in PUNTUABLES) + "]" in ts
    assert "Math.floor(x * 100 + 0.5) / 100" in ts


# ── Validación ───────────────────────────────────────────────────────────────

def _def(*preguntas, idiomas_textos=IDIOMAS, **seccion):
    t = {i: f"t-{i}" for i in idiomas_textos}
    return {"secciones": [{"clave": "s1", "titulos": t, **seccion,
                           "preguntas": [{"textos": t, **p} for p in preguntas]}]}


def _codigos(problemas):
    return sorted({p["codigo"] for p in problemas if p["nivel"] == "error"})


def test_validacion_correcta_sin_errores():
    from app.services.formularios.esquema import normalizar, validar
    d = normalizar(_def({"clave": "a", "tipo": "ok_nok_na"},
                        {"clave": "b", "tipo": "texto_corto", "visible_si": {"field": "a", "equals": "nok"}}))
    assert _codigos(validar(d)) == []


def test_validacion_detecta_ciclos_referencias_y_formas():
    from app.services.formularios.esquema import normalizar, validar
    d = normalizar(_def(
        {"clave": "a", "tipo": "ok_nok_na", "visible_si": {"field": "b", "equals": "ok"}},
        {"clave": "b", "tipo": "ok_nok_na", "visible_si": {"field": "a", "equals": "ok"}},
        {"clave": "c", "tipo": "ok_nok_na", "visible_si": {"field": "fantasma", "equals": 1}},
        {"clave": "d", "tipo": "ok_nok_na", "obligatoria_si": {"field": "d", "equals": "ok"}},
        {"clave": "e", "tipo": "ok_nok_na", "visible_si": {"field": "a", "gt": "x"}},
        {"clave": "f", "tipo": "instruccion"},
        {"clave": "g", "tipo": "ok_nok_na", "visible_si": {"field": "f", "answered": True}},
    ))
    assert _codigos(validar(d)) == ["ciclo", "condicion_a_instruccion", "condicion_a_si_misma", "condicion_no_valida",
                                    "condicion_referencia_desconocida"]


def test_validacion_ciclo_por_la_seccion():
    from app.services.formularios.esquema import normalizar, validar
    d = normalizar(_def({"clave": "a", "tipo": "ok_nok_na"}, visible_si={"field": "a", "equals": "ok"}))
    assert "ciclo" in _codigos(validar(d))


def test_validacion_de_tipos_pesos_y_textos():
    from app.services.formularios.esquema import normalizar, validar
    d = normalizar(_def(
        {"clave": "u", "tipo": "opcion_unica", "opciones": [{"clave": "x", "textos": {"es": "X"}}]},
        {"clave": "e", "tipo": "escala", "escala": {"min": 5, "max": 1}},
        {"clave": "n", "tipo": "numero", "tolerancia_min": 10, "tolerancia_max": 1},
        {"clave": "m", "tipo": "muestreo", "muestras": 0},
        {"clave": "p", "tipo": "ok_nok_na", "peso": -1, "niveles_lpa": [0], "clasificacion_hallazgo": "grave"},
        idiomas_textos=("es",)))
    codigos = _codigos(validar(d, ["es", "en"]))
    for c in ("opciones_insuficientes", "escala_no_valida", "tolerancias_no_validas", "muestras_no_validas",
              "peso_no_valido", "niveles_lpa_no_validos", "clasificacion_no_valida", "texto_falta"):
        assert c in codigos, c
    # Los textos que faltan dicen el idioma.
    faltan = [p for p in validar(d, ["es", "en"]) if p["codigo"] == "texto_falta"]
    assert {p["idioma"] for p in faltan} == {"en"}


def test_normalizar_rechaza_lo_que_no_se_puede_guardar():
    from app.core.errores import ErrorDeDominio
    from app.services.formularios.esquema import normalizar
    for malo in ({"secciones": [{"clave": "S 1"}]},
                 {"secciones": [{"clave": "s", "preguntas": [{"clave": "a", "tipo": "adivinanza"}]}]},
                 {"secciones": [{"clave": "s", "preguntas": [{"clave": "a", "tipo": "foto", "evidencia": "olor"}]}]},
                 {"secciones": [{"clave": "s", "preguntas": [{"clave": "a", "tipo": "foto"}]},
                                {"clave": "t", "preguntas": [{"clave": "a", "tipo": "foto"}]}]}):
        with pytest.raises(ErrorDeDominio) as e:
            normalizar(malo)
        assert e.value.status_code == 422 and e.value.code == "frm_contenido_no_valido"
    # Alias del formato de las semillas.
    d = normalizar({"secciones": [{"clave": "s", "preguntas": [{"clave": "a", "tipo": "ok_nok_na",
                                                                "clasificacion": "nc_mayor", "control": "c-1"}]}]})
    p = d["secciones"][0]["preguntas"][0]
    assert p["clasificacion_hallazgo"] == "nc_mayor" and p["control_clave_comun"] == "c-1"


def test_diferencias_entre_contenidos():
    from app.services.formularios.esquema import diferencias, normalizar
    a = normalizar(_def({"clave": "a", "tipo": "ok_nok_na"}, {"clave": "b", "tipo": "ok_nok_na"}))
    b = normalizar(_def({"clave": "a", "tipo": "ok_nok_na", "critica": True}, {"clave": "c", "tipo": "numero"}))
    d = diferencias(a, b)
    assert [x["clave"] for x in d["preguntas"]["anadidas"]] == ["c"]
    assert [x["clave"] for x in d["preguntas"]["quitadas"]] == ["b"]
    assert d["preguntas"]["cambiadas"][0]["clave"] == "a" and "critica" in d["preguntas"]["cambiadas"][0]["campos"]
    assert d["iguales"] is False and diferencias(a, a)["iguales"] is True


# ── Ciclo por la API ─────────────────────────────────────────────────────────

CONTENIDO = {"secciones": [{"clave": "orden", "titulos": {"es": "Orden", "en": "Order", "zh": "整理"}, "preguntas": [
    {"clave": "pasillos", "tipo": "ok_nok_na", "textos": {"es": "Pasillos libres", "en": "Clear aisles", "zh": "通道畅通"},
     "critica": True, "evidencia": "foto"},
    {"clave": "comentario", "tipo": "texto_largo", "obligatoria": False,
     "textos": {"es": "Comentario", "en": "Comment", "zh": "备注"},
     "visible_si": {"field": "pasillos", "equals": "nok"}}]}]}


def _crear(client, token, clave="mi_5s", cuerpo=CONTENIDO):
    r = client.post(f"{BASE}/plantillas", headers=auth(token), json={
        "clave": clave, "nombres": {"es": "Mi 5S", "en": "My 5S", "zh": "我的5S"}, "familia": "cinco_s",
        "contenido": cuerpo})
    assert r.status_code == 201, r.text
    return r.json()["data"]


def test_crear_guardar_publicar_y_nueva_version(client, db, admin_token):
    from app.models.enterprise import AuditLog
    _usuario(db, "admin-test-id")
    p = _crear(client, admin_token)
    assert p["estado"] == "borrador" and p["borrador"] == 1 and p["versiones"][0]["numero"] == 1
    vid = p["versiones"][0]["id"]
    v = client.get(f"{BASE}/versiones/{vid}", headers=auth(admin_token)).json()["data"]
    assert v["publicable"] is True and [s["clave"] for s in v["contenido"]["secciones"]] == ["orden"]
    # Guardar con una pregunta sin traducir: se guarda, pero no se publica.
    mal = json.loads(json.dumps(CONTENIDO))
    mal["secciones"][0]["preguntas"].append({"clave": "suelo", "tipo": "ok_nok_na", "textos": {"es": "Suelo limpio"}})
    r = client.put(f"{BASE}/versiones/{vid}", headers=auth(admin_token), json=mal)
    assert r.status_code == 200, r.text
    assert r.json()["data"]["publicable"] is False
    r = client.post(f"{BASE}/versiones/{vid}/publicar", headers=auth(admin_token), json={})
    assert r.status_code == 422 and r.json()["code"] == "frm_no_valida"
    client.put(f"{BASE}/versiones/{vid}", headers=auth(admin_token), json=CONTENIDO)
    r = client.post(f"{BASE}/versiones/{vid}/publicar", headers=auth(admin_token), json={"notas_cambio": "Primera"})
    assert r.status_code == 200, r.text
    pub = r.json()["data"]
    assert pub["version"]["estado"] == "publicada" and len(pub["version"]["huella"]) == 64 and pub["intacta"] is True
    assert pub["plantilla"]["version_vigente"] == 1 and pub["plantilla"]["estado"] == "publicada"
    # Publicada: no se toca.
    r = client.put(f"{BASE}/versiones/{vid}", headers=auth(admin_token), json=CONTENIDO)
    assert r.status_code == 409 and r.json()["code"] == "frm_version_congelada"
    # Nueva versión copiada; solo un borrador a la vez.
    r = client.post(f"{BASE}/plantillas/{p['id']}/versiones", headers=auth(admin_token), json={})
    assert r.status_code == 201, r.text
    v2 = r.json()["data"]
    assert v2["version"]["numero"] == 2 and v2["contenido"] == pub["contenido"]
    r = client.post(f"{BASE}/plantillas/{p['id']}/versiones", headers=auth(admin_token), json={})
    assert r.status_code == 409 and r.json()["code"] == "frm_hay_borrador"
    cambiado = json.loads(json.dumps(CONTENIDO))
    cambiado["secciones"][0]["preguntas"][0]["critica"] = False
    client.put(f"{BASE}/versiones/{v2['version']['id']}", headers=auth(admin_token), json=cambiado)
    d = client.get(f"{BASE}/diferencias", headers=auth(admin_token),
                   params={"a": vid, "b": v2["version"]["id"]}).json()["data"]
    assert d["preguntas"]["cambiadas"][0]["clave"] == "pasillos" and "critica" in d["preguntas"]["cambiadas"][0]["campos"]
    # Vista previa evaluada en el servidor (misma lógica que el navegador).
    r = client.post(f"{BASE}/versiones/{vid}/evaluar", headers=auth(admin_token),
                    json={"respuestas": {"pasillos": {"valor": "nok"}}})
    ev = r.json()["data"]
    assert ev["critica_fallada"] is True and ev["semaforo"] == "rojo"
    assert ev["preguntas"]["pasillos"]["errores"] == ["evidencia_falta"] and ev["preguntas"]["comentario"]["visible"]
    # Auditoría encadenada de cada paso.
    acciones = {(a.action, (json.loads(a.metadata_ or "{}")).get("entidad")) for a in db.query(AuditLog).filter(
        AuditLog.resource == "auditorias").all()}
    assert {("CREATE", "plantilla"), ("UPDATE", "version"), ("PUBLISH", "version"), ("CREATE", "version")} <= acciones


def test_lo_publicado_no_se_toca_ni_por_el_orm(client, db, admin_token):
    from app.core.errores import ErrorDeDominio
    from app.models.formularios import FrmPregunta, FrmVersion
    _usuario(db, "admin-test-id")
    p = _crear(client, admin_token, "congelada")
    vid = p["versiones"][0]["id"]
    client.post(f"{BASE}/versiones/{vid}/publicar", headers=auth(admin_token), json={})
    db.expire_all()
    fila = db.query(FrmPregunta).filter(FrmPregunta.version_id == vid, FrmPregunta.clave == "pasillos").one()
    fila.critica = False
    with pytest.raises(ErrorDeDominio):
        db.flush()
    db.rollback()
    v = db.get(FrmVersion, vid)
    v.huella = "0" * 64
    with pytest.raises(ErrorDeDominio):
        db.flush()
    db.rollback()
    # Retirar una versión sí se puede (solo cambia el estado).
    v = db.get(FrmVersion, vid)
    v.estado = "retirada"
    db.flush()
    db.rollback()


def test_borrar_retirar_duplicar_exportar_e_importar(client, db, admin_token):
    _usuario(db, "admin-test-id")
    p = _crear(client, admin_token, "para_borrar")
    assert client.delete(f"{BASE}/plantillas/{p['id']}", headers=auth(admin_token)).status_code == 200
    p = _crear(client, admin_token, "publicada")
    client.post(f"{BASE}/versiones/{p['versiones'][0]['id']}/publicar", headers=auth(admin_token), json={})
    r = client.delete(f"{BASE}/plantillas/{p['id']}", headers=auth(admin_token))
    assert r.status_code == 409 and r.json()["code"] == "frm_plantilla_publicada"
    assert client.post(f"{BASE}/plantillas/{p['id']}/retirar", headers=auth(admin_token)).json()["data"]["estado"] == \
        "retirada"
    assert client.post(f"{BASE}/plantillas/{p['id']}/reactivar", headers=auth(admin_token)).json()["data"]["estado"] == \
        "publicada"
    r = client.post(f"{BASE}/plantillas/{p['id']}/duplicar", headers=auth(admin_token), json={"clave": "copia"})
    assert r.status_code == 201, r.text
    copia = r.json()["data"]
    assert copia["estado"] == "borrador" and copia["sembrada"] is False
    r = client.post(f"{BASE}/plantillas/{p['id']}/duplicar", headers=auth(admin_token), json={"clave": "copia"})
    assert r.status_code == 409 and r.json()["code"] == "frm_clave_repetida"
    exportado = client.get(f"{BASE}/plantillas/{p['id']}/exportar", headers=auth(admin_token)).json()["data"]
    assert exportado["formato"] == "contecflow.formulario" and exportado["version"] == 1
    assert "imagen_document_id" not in json.dumps(exportado)       # sin ids de la empresa
    r = client.post(f"{BASE}/importar", headers=auth(admin_token), json={"datos": exportado, "clave": "importada"})
    assert r.status_code == 201, r.text
    imp = r.json()["data"]
    v_orig = client.get(f"{BASE}/versiones/{p['versiones'][0]['id']}", headers=auth(admin_token)).json()["data"]
    v_imp = client.get(f"{BASE}/versiones/{imp['versiones'][0]['id']}", headers=auth(admin_token)).json()["data"]
    assert v_imp["contenido"] == v_orig["contenido"]          # ida y vuelta sin pérdidas
    r = client.post(f"{BASE}/importar", headers=auth(admin_token), json={"datos": {"formato": "otro", "secciones": []}})
    assert r.status_code == 422 and r.json()["code"] == "frm_importacion_no_valida"


def test_la_biblioteca_sembrada_se_puede_versionar_y_no_se_pisa(client, db, admin_token):
    from app.models.formularios import FrmPlantilla
    from app.services.formularios import biblioteca
    admin = _usuario(db, "admin-test-id")
    lista = client.get(f"{BASE}/plantillas", headers=auth(admin_token), params={"origen": "sembradas"}).json()["data"]
    assert {"cinco_s", "lpa"} <= {x["clave"] for x in lista}
    cinco = next(x for x in lista if x["clave"] == "cinco_s")
    r = client.delete(f"{BASE}/plantillas/{cinco['id']}", headers=auth(admin_token))
    assert r.status_code == 409
    r = client.post(f"{BASE}/plantillas/{cinco['id']}/versiones", headers=auth(admin_token), json={})
    assert r.status_code == 201, r.text
    p = db.get(FrmPlantilla, cinco["id"])
    assert p.editada is True
    biblioteca.sembrar(db, admin.organization_id)
    db.commit()
    assert db.get(FrmPlantilla, cinco["id"]).version_vigente == cinco["version_vigente"]


def test_segregacion_disenador_publicador(client, db, admin_token, pm_token):
    from app.models.auditorias import AudConfiguracion
    admin = _usuario(db, "admin-test-id")
    _usuario(db, "pm-test-id")
    db.add(AudConfiguracion(organization_id=admin.organization_id, disenador_no_publica=True))
    db.commit()
    p = _crear(client, admin_token, "con_sod")
    vid = p["versiones"][0]["id"]
    r = client.post(f"{BASE}/versiones/{vid}/publicar", headers=auth(admin_token), json={})
    assert r.status_code == 403 and r.json()["code"] == "frm_sod_publicar"
    r = client.post(f"{BASE}/versiones/{vid}/publicar", headers=auth(pm_token), json={})
    assert r.status_code == 200, r.text


def test_capacidades_y_aislamiento(client, db, admin_token, dev_token, sub_token):
    from app.core.errores import ErrorDeDominio
    from app.services.formularios import plantillas
    _usuario(db, "admin-test-id")
    _usuario(db, "dev-test-id")
    p = _crear(client, admin_token, "privada")
    # Leer sí (auditorias.ver), escribir no (auditorias.plantillas es de admin y PM).
    assert client.get(f"{BASE}/plantillas/{p['id']}", headers=auth(dev_token)).status_code == 200
    assert client.post(f"{BASE}/plantillas", headers=auth(dev_token), json={}).status_code == 403
    assert client.get(f"{BASE}/plantillas", headers=auth(sub_token)).status_code == 403
    ajeno = _otra_empresa(db)
    with pytest.raises(ErrorDeDominio) as e:
        plantillas.detalle(db, ajeno, p["id"])
    assert e.value.status_code == 404
    with pytest.raises(ErrorDeDominio):
        plantillas.version(db, ajeno, p["versiones"][0]["id"])
    assert all(x["clave"] != "privada" for x in plantillas.listar(db, ajeno))


def test_bancos(client, db, admin_token):
    _usuario(db, "admin-test-id")
    client.get(f"{BASE}/plantillas", headers=auth(admin_token))     # siembra la biblioteca (y su banco LPA)
    r = client.post(f"{BASE}/bancos", headers=auth(admin_token), json={
        "clave": "mi_banco", "nombres": {"es": "Mi banco"},
        "preguntas": [{"clave": "q1", "tipo": "ok_nok_na", "textos": {"es": "¿Orden?"},
                       "visible_si": {"field": "x", "equals": 1}}]})
    assert r.status_code == 201, r.text
    b = r.json()["data"]
    assert b["preguntas"][0]["visible_si"] is None              # en un banco no hay lógica
    r = client.put(f"{BASE}/bancos/{b['id']}", headers=auth(admin_token), json={
        "activo": False, "preguntas": [{"clave": "q2", "tipo": "si_no_na", "textos": {"es": "¿Limpio?"}}]})
    assert [x["clave"] for x in r.json()["data"]["preguntas"]] == ["q2"] and r.json()["data"]["activo"] is False
    assert client.delete(f"{BASE}/bancos/{b['id']}", headers=auth(admin_token)).status_code == 200
    sembrado = next(x for x in client.get(f"{BASE}/bancos", headers=auth(admin_token)).json()["data"]
                    if x["clave"] == "lpa_proceso")
    r = client.delete(f"{BASE}/bancos/{sembrado['id']}", headers=auth(admin_token))
    assert r.status_code == 409 and r.json()["code"] == "frm_banco_sembrado"


def test_generar_desde_norma_y_traducir(client, db, admin_token, contenido):  # noqa: F811
    _usuario(db, "admin-test-id")
    normas = client.get(f"{BASE}/normas", headers=auth(admin_token)).json()["data"]
    assert "iso27001" in {n["clave"] for n in normas}
    r = client.post(f"{BASE}/desde-norma", headers=auth(admin_token), json={"norma": "iso27001", "clave": "iso_interna"})
    assert r.status_code == 201, r.text
    p = r.json()["data"]
    v = client.get(f"{BASE}/versiones/{p['versiones'][0]['id']}", headers=auth(admin_token)).json()["data"]
    secciones = v["contenido"]["secciones"]
    assert [s["clave"] for s in secciones] == ["accesos"]
    assert secciones[0]["titulos"] == {"es": "Accesos", "en": "Access", "zh": "访问"}
    controles = {q["control_clave_comun"] for q in secciones[0]["preguntas"]}
    assert controles == {"politica-control-acceso", "autenticacion-segura"}
    assert all(q["textos"]["es"].startswith("A.") for q in secciones[0]["preguntas"])
    r = client.post(f"{BASE}/desde-norma", headers=auth(admin_token), json={"norma": "no_existe", "clave": "x"})
    assert r.status_code == 404
    # Traducir solo con el catálogo local (sin servicio): lo que no está, queda pendiente.
    r = client.post(f"{BASE}/versiones/{p['versiones'][0]['id']}/traducir", headers=auth(admin_token), json={})
    assert r.status_code == 200, r.text
    informe = r.json()["data"]
    assert set(informe["idiomas"]) == {"en", "zh"}
    assert all(set(c) == {"catalogo", "servicio", "pendientes"} for c in informe["idiomas"].values())
    assert all(c["servicio"] == 0 for c in informe["idiomas"].values())


def test_titulos_de_dominio_iguales_que_la_interfaz_y_completos():
    import yaml
    from app.services.formularios.desde_norma import titulos_de_dominio
    titulos = titulos_de_dominio()
    with (REPO / "app" / "data" / "certificaciones" / "controles.yaml").open(encoding="utf8") as f:
        dominios = {c.get("dominio") for c in yaml.safe_load(f) if c.get("dominio")}
    assert dominios <= set(titulos)
    for idioma in IDIOMAS:
        texto = (REPO / "frontend" / "src" / "i18n" / "langs" / f"{idioma}.mjs").read_text(encoding="utf8")
        for dominio, t in titulos.items():
            m = re.search(rf"^    dominio_{dominio}: \"([^\"]+)\",", texto, re.M)
            assert m and m.group(1) == t[idioma], (idioma, dominio)


# ── BPM, rutas y capacidades ─────────────────────────────────────────────────

def test_proceso_bpm_de_publicacion():
    from app.services.bpmn_process_service import PROCESS_CATALOGUE
    claves = {e["key"]: e for e in PROCESS_CATALOGUE}
    assert len(claves["audit_template_publication"]["steps"]) == 7
    for idioma in IDIOMAS:
        texto = (REPO / "frontend" / "src" / "pages" / "bpm" / "catalogo" / "textosLineales" / f"{idioma}.ts"
                 ).read_text(encoding="utf8")
        assert '"audit_template_publication"' in texto


def test_rutas_con_su_capacidad_en_literal():
    fuente = (REPO / "app" / "api" / "v1" / "endpoints" / "formularios.py").read_text(encoding="utf8")
    escrituras = re.findall(r'@router\.(post|put|patch|delete)\("([^"]+)"', fuente)
    assert len(escrituras) == 17
    assert fuente.count('requiere_capacidad("auditorias.plantillas")') == 16
    from app.main import app
    rutas = {r.path for r in app.routes}
    assert "/api/v1/formularios/plantillas" in rutas and "/api/v1/formularios/versiones/{version_id}/publicar" in rutas


def test_pantalla_y_codigos_de_error():
    rutas = (REPO / "frontend" / "src" / "permisos" / "navegacion.ts").read_text(encoding="utf8")
    assert "'/auditorias/formularios'" in rutas
    app_tsx = (REPO / "frontend" / "src" / "App.tsx").read_text(encoding="utf8")
    assert 'path="/auditorias/formularios"' in app_tsx
    from app.core.codigos_de_error import TODOS
    for c in ("frm_contenido_no_valido", "frm_no_valida", "frm_hay_borrador", "frm_sod_publicar",
              "frm_importacion_no_valida", "frm_norma_sin_controles", "frm_banco_sembrado"):
        assert c in TODOS
        for idioma in IDIOMAS:
            texto = (REPO / "frontend" / "src" / "i18n" / "langs" / f"{idioma}.mjs").read_text(encoding="utf8")
            assert f"    {c}: " in texto, (idioma, c)
