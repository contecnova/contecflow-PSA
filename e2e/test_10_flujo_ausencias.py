"""Flujo de negocio: una persona pide una ausencia, RR. HH. la aprueba y la persona la ve aprobada.

Todo por pantalla, con dos personas distintas. La segregación de funciones (nadie aprueba lo suyo) va en su prueba.
"""
import random
from datetime import date, timedelta

import pytest
from playwright.sync_api import expect

from conftest import URL


def _laborables_futuros() -> tuple[date, date]:
    """Dos días laborables seguidos dentro de 4-8 meses (lejos de las ausencias de la demo y de otras pasadas)."""
    d = date.today() + timedelta(days=random.randint(120, 240))
    while d.weekday() > 3:  # lunes a jueves: el día siguiente también es laborable
        d += timedelta(days=1)
    return d, d + timedelta(days=1)


def _escribir_fecha(page, etiqueta: str, d: date) -> None:
    campo = page.get_by_role("dialog").get_by_label(etiqueta, exact=True).first
    campo.fill(d.strftime("%d/%m/%Y"))
    campo.press("Tab")


@pytest.mark.uat("UAT-MIT-143", "UAT-MIT-150")
def test_pedir_aprobar_y_ver_aprobada(como, api):
    desde, hasta = _laborables_futuros()

    # 1. La persona pide la ausencia desde «Ausencias».
    empleado = como("employee")
    empleado.goto(f"{URL}/absences")
    empleado.get_by_role("button", name="Pedir ausencia").first.click()
    dialogo = empleado.get_by_role("dialog")
    expect(dialogo).to_be_visible()
    _escribir_fecha(empleado, "Desde", desde)
    _escribir_fecha(empleado, "Hasta", hasta)
    pedir = dialogo.get_by_role("button", name="Pedir", exact=True)
    expect(pedir).to_be_enabled(timeout=15_000)
    pedir.click()
    expect(dialogo).to_be_hidden(timeout=15_000)

    mias = api("employee").get("/api/v1/absences/my").json()["items"]
    pedida = next(a for a in mias if a["start_date"] == desde.isoformat())
    assert pedida["status"] in ("pending", "waitlisted"), pedida["status"]

    # 2. Una persona sin el permiso no la aprueba, aunque llame a la API.
    r = api("employee").post(f"/api/v1/absences/{pedida['id']}/review", data={"approved": True})
    assert r.status == 403 and "CSRF" not in r.text(), r.text()

    # 3. RR. HH. la ve en «Por decidir» y la aprueba.
    rrhh = como("hr")
    rrhh.goto(f"{URL}/absences?tab=aprobar")
    fila = rrhh.locator("li.ds-card").filter(has_text=pedida["user_name"]).filter(
        has_text=desde.strftime("%d/%m/%Y")).first
    expect(fila).to_be_visible(timeout=20_000)
    fila.get_by_role("button", name="Aprobar").click()
    expect(fila).to_be_hidden(timeout=20_000)

    # 4. La persona la ve aprobada en «Mis ausencias».
    empleado.goto(f"{URL}/absences?tab=mias")
    expect(empleado.locator("tr").filter(has_text=desde.strftime("%d/%m/%Y")).first).to_contain_text(
        "Aprobada", timeout=20_000)


@pytest.mark.uat("UAT-MIT-150")
def test_rrhh_no_aprueba_su_propia_ausencia(api):
    """Segregación de funciones: quien SÍ puede aprobar ausencias tampoco decide la suya."""
    desde, hasta = _laborables_futuros()
    r = api("hr").post("/api/v1/absences/my", data={
        "type": "vacation", "start_date": desde.isoformat(), "end_date": hasta.isoformat()})
    assert r.ok, r.text()
    propia = r.json()["data"]["id"]

    r = api("hr").post(f"/api/v1/absences/{propia}/review", data={"approved": True})
    assert r.status in (403, 409) and "CSRF" not in r.text(), r.text()

    mia = next(a for a in api("hr").get("/api/v1/absences/my").json()["items"] if a["id"] == propia)
    assert mia["status"] != "approved", mia["status"]
