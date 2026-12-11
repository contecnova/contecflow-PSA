"""E2E de los módulos nuevos (09-12-2026, PENDIENTE 48).

Camino principal de cada módulo que no tenía E2E: Auditorías (y sus formularios), Certificaciones, Gestor documental,
Motor analítico «Preguntar a los datos», Actualizaciones, Almacenamiento por empresa, la IA que propone en PIR y
«Del ticket al PR». En cada pantalla el vigilante del conftest recoge errores de consola, excepciones y respuestas
4xx/5xx de la aplicación. Al final, un recorrido por todos ellos en es/en/zh y con tema claro y oscuro.

Textos desde los diccionarios del frontend (`conftest.texto`): nada copiado en el test. Datos que se crean llevan un
sufijo aleatorio y, cuando la pantalla deja, se borran al acabar.
"""
from __future__ import annotations

import uuid

import pytest

from conftest import abrir, api, cambiar_idioma, cambiar_tema, texto

# (ruta, clave del título h1 de la pantalla o de la sección de Configuración)
PANTALLAS = [
    ("/auditorias", "aud.titulo"),
    ("/auditorias/formularios", "frm.titulo"),
    ("/certificaciones", "nav.certificaciones"),
    ("/documents", "nav.documents"),
    ("/preguntar", "nav.preguntar"),
    ("/pir", "nav.pir"),
    ("/settings/actualizaciones", "ajustes.s_actualizaciones"),
    ("/settings/almacenamiento", "ajustes.s_almacenamiento"),
    ("/settings/ticket-a-pr", "ajustes.s_ticket_a_pr"),
    ("/settings/pir", "ajustes.s_pir"),
]


def _titulo_visible(page, clave: str, idioma: str = "es") -> None:
    """La pantalla pintó su título (h1 de la página o la sección de Configuración con ese nombre)."""
    nombre = texto(clave, idioma)
    if clave.startswith("ajustes.s_"):
        page.locator(f'section[aria-label="{nombre}"]').first.wait_for(state="visible", timeout=10000)
    else:
        page.get_by_role("heading", level=1, name=nombre).first.wait_for(state="visible", timeout=10000)


@pytest.mark.parametrize("ruta,clave", PANTALLAS, ids=[r for r, _ in PANTALLAS])
def test_pantalla_pinta_sin_errores(page, vigilante, ruta, clave):
    abrir(page, ruta, vigilante)
    _titulo_visible(page, clave)
    vigilante.comprobar()


def test_auditorias_nueva_auditoria_abre_su_formulario(page, vigilante):
    abrir(page, "/auditorias", vigilante)
    page.get_by_role("button", name=texto("aud.nueva")).first.click()
    dialogo = page.get_by_role("dialog")
    dialogo.wait_for(state="visible", timeout=10000)
    assert dialogo.get_by_text(texto("aud.nueva")).count() >= 1
    dialogo.get_by_role("button", name=texto("common.cancel")).first.click()
    vigilante.comprobar()


def test_formularios_de_auditoria_tienen_biblioteca(page, vigilante):
    """La biblioteca de plantillas se sincroniza al arrancar (app/data/auditorias): no sale vacía."""
    abrir(page, "/auditorias/formularios", vigilante)
    page.locator("[role=tab][data-tab-id=biblioteca]").click()
    plantillas = api(page, "GET", "/formularios/plantillas")
    assert plantillas["status"] == 200, plantillas
    lista = plantillas["datos"].get("data") if isinstance(plantillas["datos"], dict) else plantillas["datos"]
    assert lista, "biblioteca de plantillas vacía"
    nombre = (lista[0].get("nombres") or {}).get("es")
    assert isinstance(nombre, str) and nombre, lista[0]
    page.get_by_text(nombre).first.wait_for(state="visible", timeout=10000)
    vigilante.comprobar()


def test_certificaciones_recorre_sus_pestanas(page, vigilante):
    abrir(page, "/certificaciones", vigilante)
    pestañas = page.locator("[role=tab][data-tab-id]")
    ids = [pestañas.nth(i).get_attribute("data-tab-id") for i in range(pestañas.count())]
    assert "panel" in ids and "programas" in ids, ids
    for ident in ids:
        vigilante.pantalla(f"/certificaciones?tab={ident}")
        page.locator(f"[role=tab][data-tab-id={ident}]").click()
        page.wait_for_timeout(600)
    vigilante.comprobar()


def test_gestor_documental_sube_un_fichero(page, vigilante, tmp_path):
    nombre = f"e2e-{uuid.uuid4().hex[:8]}.txt"
    fichero = tmp_path / nombre
    fichero.write_text("Documento de prueba E2E del gestor documental.\n", encoding="utf-8")
    abrir(page, "/documents", vigilante)
    page.locator("[role=tab][data-tab-id=explorador]").click()
    page.get_by_role("button", name=texto("documentos.subir")).first.click()
    dialogo = page.get_by_role("dialog")
    dialogo.locator("input[type=file]").set_input_files(str(fichero))
    with page.expect_response(lambda r: "/documents/upload" in r.url and r.request.method == "POST",
                              timeout=30000) as subida:
        dialogo.get_by_role("button", name=texto("documentos.subir")).last.click()
    assert subida.value.status < 300, subida.value.text()
    page.get_by_text(nombre).first.wait_for(state="visible", timeout=15000)
    vigilante.comprobar()


def test_preguntar_a_los_datos_responde_sin_error_del_servidor(page, vigilante):
    """Sin IA configurada la respuesta puede ser un aviso controlado; lo que no vale es un 5xx ni una excepción."""
    abrir(page, "/preguntar", vigilante)
    page.get_by_role("button", name=texto("analitica.conversacion_nueva")).first.click()
    campo = page.get_by_label(texto("analitica.campo_pregunta")).first
    campo.fill("¿Cuántos proyectos activos hay?")
    with page.expect_response(lambda r: "/analitica/preguntar" in r.url, timeout=60000) as respuesta:
        page.get_by_role("button", name=texto("analitica.enviar")).first.click()
    assert respuesta.value.status < 500, respuesta.value.status
    page.wait_for_timeout(1500)
    vigilante.comprobar()


def test_actualizaciones_consulta_y_aviso_sin_500(page, vigilante):
    """El aviso de versión (`/plataforma/actualizaciones/aviso`) daba 500 en Docker (carpeta compartida, PENDIENTE 53)."""
    abrir(page, "/settings/actualizaciones", vigilante)
    aviso = api(page, "GET", "/plataforma/actualizaciones/aviso")
    assert aviso["status"] == 200, aviso
    with page.expect_response(lambda r: "/plataforma/actualizaciones" in r.url, timeout=30000) as respuesta:
        page.get_by_role("button", name=texto("actualizaciones.consultar")).first.click()
    assert respuesta.value.status < 500, respuesta.value.status
    page.wait_for_timeout(800)
    vigilante.comprobar()


def test_almacenamiento_por_empresa_muestra_su_estado(page, vigilante):
    abrir(page, "/settings/almacenamiento", vigilante)
    page.get_by_text(texto("almacen.uso")).first.wait_for(state="visible", timeout=10000)
    assert api(page, "GET", "/settings/almacen")["status"] == 200
    vigilante.comprobar()


def test_pir_activar_la_ia_que_propone(page, vigilante):
    """Configuración › PIR: la IA nace apagada; se enciende, se guarda y queda activa. Se deja como estaba."""
    abrir(page, "/settings/pir", vigilante)
    antes = api(page, "GET", "/pir/config")
    assert antes["status"] == 200, antes
    estado_inicial = (antes["datos"].get("data") or antes["datos"]).get("ia_activada")
    interruptor = page.get_by_role("switch", name=texto("pir.cfg_ia"))
    if interruptor.is_checked() == bool(estado_inicial):
        interruptor.click()
    with page.expect_response(lambda r: r.url.endswith("/pir/config") and r.request.method == "PUT") as guardado:
        page.get_by_role("button", name=texto("pir.guardar")).first.click()
    assert guardado.value.status == 200, guardado.value.text()
    despues = api(page, "GET", "/pir/config")["datos"]
    assert (despues.get("data") or despues).get("ia_activada") is (not estado_inicial)
    # Se deja como estaba (por API, con la misma configuración y el valor original).
    config = dict(despues.get("data") or despues)
    config["ia_activada"] = bool(estado_inicial)
    assert api(page, "PUT", "/pir/config", config)["status"] == 200
    vigilante.comprobar()


def test_del_ticket_al_pr_configuracion(page, vigilante):
    abrir(page, "/settings/ticket-a-pr", vigilante)
    _titulo_visible(page, "ajustes.s_ticket_a_pr")
    assert api(page, "GET", "/ticket-pr/config")["status"] == 200
    vigilante.comprobar()


@pytest.mark.parametrize("idioma", ["en", "zh", "es"])
def test_recorrido_en_cada_idioma(page, vigilante, idioma):
    """Los títulos de todos los módulos nuevos cambian de idioma (en, zh y es). Al acabar se vuelve al idioma que
    tenía el usuario.

    10-12-2026 (PENDIENTE 62): pytest no ejecuta los tres casos seguidos (entre `[en]` y `[zh]` corre, p. ej., el
    recorrido de temas); sin restaurar, el inglés del primer caso se quedaba guardado y los tests de detrás
    buscaban títulos en castellano sobre una interfaz en inglés (8 fallos en cadena)."""
    abrir(page, "/work-dashboard", vigilante)
    prefs = api(page, "GET", "/users/me/preferences")["datos"] or {}
    original = (prefs.get("data") or prefs).get("language") or "es"   # el guardado, no el de la pestaña
    try:
        cambiar_idioma(page, idioma)
        for ruta, clave in PANTALLAS:
            abrir(page, ruta, vigilante, espera_ms=500)
            _titulo_visible(page, clave, idioma)
    finally:
        abrir(page, "/work-dashboard", vigilante)
        cambiar_idioma(page, original)
    vigilante.comprobar()


def test_recorrido_con_tema_claro_y_oscuro(page, vigilante):
    """El tema elegido (y guardado, para que sobreviva a cada navegación) se aplica en todas las pantallas nuevas.
    Al acabar se vuelve a guardar el tema que tenía el usuario."""
    abrir(page, "/work-dashboard", vigilante)
    original = page.evaluate("document.documentElement.getAttribute('data-theme')") or "freight"
    try:
        for tema in ("light", "dark"):
            cambiar_tema(page, tema, guardar=True)
            for ruta, clave in PANTALLAS:
                abrir(page, ruta, vigilante, espera_ms=300)
                _titulo_visible(page, clave)
                assert page.evaluate("document.documentElement.getAttribute('data-theme')") == tema, ruta
    finally:
        cambiar_tema(page, original, guardar=True)
    vigilante.comprobar()
