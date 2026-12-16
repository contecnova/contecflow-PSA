"""Flujo de negocio: una persona propone una iniciativa → la PMO la evalúa → dirección la aprueba → queda en Cartera.

Comprueba además que solo la ven quien la pidió y quien interviene (15-12-2026).
"""
import uuid

import pytest
from playwright.sync_api import expect

from conftest import URL, datos, rechazado

API = "/api/v1/demand"


@pytest.mark.uat("UAT-PRY-067", "UAT-PRY-068", "UAT-PRY-069", "UAT-PRY-070")
def test_iniciativa_propuesta_evaluada_aprobada_y_en_cartera(como, api):
    datos(api("direccion").post(f"{API}/templates/iniciativa_cartera/install"))
    titulo = f"Automatizar pedidos {uuid.uuid4().hex[:6]}"
    ficha = datos(api("employee").post(f"{API}/mine", data={
        "type_key": "portfolio_initiative", "title": titulo, "submit": True,
        "data": {"descripcion": "Pedidos sin teclear", "business_case": "Ahorra 20 h a la semana"}}))
    ruta = f"{API}/requests/{ficha['id']}"

    # Quien la pide la ve en «Mis solicitudes»; una compañera que no interviene, ni en la lista ni por su dirección.
    pagina = como("employee")
    pagina.goto(f"{URL}/demand")
    expect(pagina.get_by_text(titulo).first).to_be_visible(timeout=20_000)
    rechazado(api("employee2").get(ruta), 404)
    assert titulo not in api("employee2").get(f"{API}/requests").text()
    rechazado(api("employee").post(f"{ruta}/decide", data={"step_key": "pmo", "decision": "complete"}), 400, 403, 409, 422)

    # La PM la tiene pendiente; no puede completar la evaluación sin presupuesto ni horas.
    assert titulo in api("pm").get(f"{API}/requests?pending_for_me=true").text()
    rechazado(api("pm").post(f"{ruta}/decide", data={"step_key": "pmo", "decision": "complete"}), 400, 409, 422)
    datos(api("pm").patch(f"{ruta}/fields", data={"data": {"presupuesto": 15000, "horas": 200}}))
    datos(api("pm").post(f"{ruta}/decide", data={"step_key": "pmo", "decision": "complete"}))

    # Dirección resuelve: aprobada, con su historial íntegro y la propuesta en Cartera.
    datos(api("direccion").post(f"{ruta}/decide", data={"step_key": "comite", "decision": "approve"}))
    final = datos(api("employee").get(ruta))
    assert final["status"] in ("approved", "done"), final["status"]
    assert datos(api("pm").get(f"{ruta}/verify"))["ok"] is True
    cartera = como("pm")
    cartera.goto(f"{URL}/portfolio/intake")
    expect(cartera.get_by_text(titulo).first).to_be_visible(timeout=20_000)
