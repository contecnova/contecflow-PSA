"""Flujo de negocio: la PM publica un proceso y lo arranca → el paso le llega a quien toca, que lo completa desde su
ficha → sigue con la PM y termina. Quien no interviene no lo ve."""
import re
import uuid

import pytest
from playwright.sync_api import expect

from conftest import URL, datos, rechazado

PROCESOS, INSTANCIAS = "/api/v1/bpmn-processes", "/api/v1/bpmn-instances"
XML = """<?xml version="1.0" encoding="UTF-8"?>
<bpmn:definitions xmlns:bpmn="http://www.omg.org/spec/BPMN/20100524/MODEL"
  xmlns:contecflow="http://contecflow.io/schema/bpmn/1.0" id="D" targetNamespace="x">
 <bpmn:process id="P" isExecutable="true">
  <bpmn:startEvent id="S"/>
  <bpmn:userTask id="Preparar" name="Preparar el informe" contecflow:assignee="{empleado}"/>
  <bpmn:userTask id="Revisar" name="Revisar el informe" contecflow:assignee="{pm}"/>
  <bpmn:endEvent id="E"/>
  <bpmn:sequenceFlow id="f1" sourceRef="S" targetRef="Preparar"/>
  <bpmn:sequenceFlow id="f2" sourceRef="Preparar" targetRef="Revisar"/>
  <bpmn:sequenceFlow id="f3" sourceRef="Revisar" targetRef="E"/>
 </bpmn:process>
</bpmn:definitions>"""


def _paso(sesion, instancia: str) -> dict | None:
    return next((p for p in datos(sesion.get(f"{INSTANCIAS}/inbox")) if p["instance_id"] == instancia), None)


@pytest.mark.uat("UAT-MIT-013", "UAT-MIT-248", "UAT-IA-064", "UAT-IA-068", "UAT-IA-069", "UAT-IA-070")
def test_proceso_de_principio_a_fin(como, api):
    marca, pm, luis, diego = uuid.uuid4().hex[:6], api("pm"), api("employee"), api("employee2")
    correo = {quien: datos(s.get("/api/v1/auth/me"))["email"] for quien, s in (("pm", pm), ("empleado", luis))}
    nombre, codigo = f"Informe mensual {marca}", f"INF-{marca}"

    # 1. La PM lo publica y lo arranca; quien solo usa procesos no puede arrancarlos.
    proceso = datos(pm.post(PROCESOS, data={"name": nombre, "category": "custom", "bpmn_xml": XML.format(**correo)}))
    datos(pm.post(f"{PROCESOS}/{proceso['id']}/versions/{proceso.get('latest_version') or 1}/publish"))
    arranque = {"business_key": codigo, "variables": {"importe": 500}}
    rechazado(luis.post(f"{PROCESOS}/{proceso['id']}/instances", data=arranque), 403)
    inst = datos(pm.post(f"{PROCESOS}/{proceso['id']}/instances", data=arranque))["id"]

    # 2. Le llega a Luis, no a Diego, que tampoco puede abrirla.
    assert _paso(luis, inst) and not _paso(diego, inst) and not _paso(pm, inst)
    rechazado(diego.get(f"{INSTANCIAS}/{inst}"), 403, 404)

    # 3. Luis abre su ficha desde la bandeja de entrada y completa el paso.
    pagina = como("employee")
    pagina.goto(f"{URL}/inbox")
    pagina.get_by_role("tab", name="Procesos").click()
    pagina.get_by_role("row").filter(has_text=nombre).first.click()
    ficha = pagina.get_by_role("dialog", name="Detalle del proceso")
    expect(ficha).to_contain_text(codigo, timeout=15_000)
    circuito = ficha.get_by_role("list", name="Línea de tiempo del proceso")
    expect(circuito).to_contain_text("Preparar el informe")
    expect(circuito).to_contain_text("Revisar el informe")
    expect(ficha).not_to_contain_text(re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-"))
    ficha.get_by_role("button", name="Completar").click()
    confirmar = pagina.get_by_role("dialog").last.get_by_role("button", name=re.compile("Completar|Confirmar"))
    if confirmar.count():
        confirmar.first.click()

    # 4. Sigue con la PM, que lo termina; queda en el historial quién hizo cada paso.
    pagina.wait_for_timeout(1_500)
    assert not _paso(luis, inst)
    paso = _paso(pm, inst)
    fin = datos(pm.post(f"{INSTANCIAS}/{inst}/steps/{paso.get('step_id') or paso['id']}/complete", data={}))
    assert fin["status"] == "completed", fin
    hechos = [s["completed_by_name"] for s in fin["steps"] if s.get("human")]
    assert len(hechos) == 2 and all(hechos) and hechos[0] != hechos[1], hechos
