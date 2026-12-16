"""Flujo de negocio: auditoría planificada → la hace su auditor → hallazgo → acción correctiva verificada por otra
persona → cierre favorable, que no se admite mientras la no conformidad mayor siga abierta."""
import uuid

import pytest
from playwright.sync_api import expect

from conftest import URL, datos, rechazado

API, FORMULARIOS = "/api/v1/auditorias", "/api/v1/formularios"


def _t(es, en, zh):
    return {"es": es, "en": en, "zh": zh}


CONTENIDO = {"secciones": [{"clave": "orden", "titulos": _t("Orden", "Order", "整理"), "preguntas": [
    {"clave": "pasillos", "tipo": "ok_nok_na", "critica": True, "clasificacion": "nc_mayor",
     "textos": _t("Pasillos libres", "Clear aisles", "通道畅通")},
    {"clave": "etiquetas", "tipo": "ok_nok_na", "textos": _t("Etiquetas visibles", "Labels visible", "标签可见")}]}]}


@pytest.mark.uat("UAT-AUD-003", "UAT-AUD-006", "UAT-AUD-008", "UAT-AUD-022", "UAT-AUD-024", "UAT-AUD-041", "UAT-AUD-066")
def test_auditoria_con_no_conformidad_hasta_el_cierre(como, api):
    marca, jefatura, auditor = uuid.uuid4().hex[:6], api("direccion"), api("employee")
    luis = datos(auditor.get("/api/v1/auth/me"))["id"]
    diego = datos(api("employee2").get("/api/v1/auth/me"))["id"]

    # La empresa decide en pantalla cuánto se espera para verificar la eficacia; aquí, nada.
    reglas = como("direccion")
    reglas.goto(f"{URL}/auditorias")
    reglas.get_by_role("tab", name="Escalado").click()
    dias = reglas.get_by_label("Días hasta verificar la eficacia")
    dias.fill("0")
    tarjeta = reglas.locator(".ds-card").filter(has=dias).last
    with reglas.expect_response(lambda r: r.request.method == "PATCH" and r.ok):
        tarjeta.get_by_role("button", name="Guardar").click()
    reglas.reload()
    reglas.get_by_role("tab", name="Escalado").click()
    expect(dias).to_have_value("0", timeout=20_000)

    plantilla = datos(jefatura.post(f"{FORMULARIOS}/plantillas", data={
        "clave": f"e2e_{marca}", "nombres": _t(f"Orden {marca}", f"Order {marca}", f"整理 {marca}"),
        "familia": "calidad", "contenido": CONTENIDO}))
    datos(jefatura.post(f"{FORMULARIOS}/versiones/{plantilla['versiones'][0]['id']}/publicar", data={}))
    titulo = f"Almacén {marca}"
    a = datos(jefatura.post(API, data={"tipo": "calidad", "plantilla_id": plantilla["id"], "titulo": titulo,
                                       "auditor_usuario_id": luis, "auditado_id": diego}))
    ruta = f"{API}/{a['id']}"

    # Solo la hace su auditor, que la encuentra en su pantalla, y no la envía incompleta.
    pagina = como("employee")
    pagina.goto(f"{URL}/auditorias")
    expect(pagina.get_by_text(titulo).first).to_be_visible(timeout=20_000)
    rechazado(api("employee2").post(f"{ruta}/empezar", data={}), 403, 404)
    datos(auditor.post(f"{ruta}/empezar", data={}))
    rechazado(auditor.post(f"{ruta}/enviar", data={}), 422)
    datos(auditor.put(f"{ruta}/respuestas", data={"respuestas": [
        {"pregunta": "pasillos", "valor": "nok"}, {"pregunta": "etiquetas", "valor": "ok"}]}))
    enviada = datos(auditor.post(f"{ruta}/enviar", data={}))
    assert (enviada["estado"], enviada["nota"], enviada["semaforo"]) == ("enviada", 50, "rojo")

    # La revisión convierte la respuesta en una no conformidad mayor, que impide el cierre favorable.
    hallazgo = datos(jefatura.post(f"{ruta}/revisar", data={}))["hallazgos"][0]
    assert hallazgo["tipo"] == "nc_mayor"
    rechazado(jefatura.post(f"{ruta}/cerrar", data={"conclusion": "favorable"}), 409)

    # La corrige quien responde, la verifica otra persona y entonces se cierra.
    accion = datos(jefatura.post(f"{API}/hallazgos/{hallazgo['id']}/acciones", data={
        "clase": "correctiva", "metodo": "cinco_porques", "plan": "Despejar y señalizar", "responsable_id": diego,
        "analisis": {"porques": ["Palés en el pasillo"], "causa_raiz": "Sin zona de palés"}}))
    datos(api("employee2").post(f"{API}/acciones/{accion['id']}/hecha"))
    rechazado(api("employee2").post(f"{API}/acciones/{accion['id']}/verificar", data={"eficaz": True}), 403)
    datos(jefatura.post(f"{API}/acciones/{accion['id']}/verificar", data={"eficaz": True}))
    datos(api("employee2").post(f"{API}/hallazgos/{hallazgo['id']}/corregido"))
    datos(jefatura.post(f"{API}/hallazgos/{hallazgo['id']}/cerrar", data={}))
    assert datos(jefatura.post(f"{ruta}/cerrar", data={"conclusion": "favorable"}))["estado"] == "cerrada"
