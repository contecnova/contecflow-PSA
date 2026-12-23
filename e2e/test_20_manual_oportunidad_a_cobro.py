"""Recorrido de `flujo-oportunidad-a-cobro` y `registrar-horas`, sin atajos: todo por la pantalla."""
import os
from datetime import date

import pytest
from playwright.sync_api import expect

from conftest import URL

CLIENTE = "Acme Industries SA"
TAREA = {"es": "Pantalla de pedidos: listado y búsqueda", "en": "Orders screen: list and search", "zh": "订单页面：列表与搜索"}
NOMBRES = {"es": "Portal de ventas B2B", "en": "B2B sales portal", "zh": "B2B 销售门户"}


@pytest.mark.uat("UAT-CLI-058", "UAT-CLI-063", "UAT-CLI-068", "UAT-CLI-076", "UAT-CLI-077", "UAT-MIT-050")
def test_manual_de_la_oportunidad_al_cobro(como, recorrido):
    r, idioma = recorrido, recorrido.idioma
    # El sufijo solo sirve para repetir el recorrido en una copia abierta (`--abrir`) sin confundir proyectos.
    nombre, hoy = NOMBRES[idioma] + os.environ.get("E2E_SUFIJO", ""), date.today()
    pm = como("pm", idioma)
    pm.set_default_timeout(15_000)
    ventana = pm.get_by_role("dialog").last

    # 1. La oportunidad.
    pm.goto(f"{URL}/pipeline")
    r.boton(pm, "pipeline.new_opportunity").click()
    r.campo(ventana, "pipeline.opportunity_name").fill(nombre)
    r.elegir(r.campo(ventana, "pipeline.cliente_existente"), CLIENTE)
    r.campo(ventana, "pipeline.value").fill("12000")
    r.campo(ventana, "pipeline.probability").fill("60")
    r.campo(ventana, "pipeline.tipo_de_contrato").select_option(value="time_material")
    r.campo(ventana, "pipeline.tarifa_hora").fill("80")
    r.captura(pm, "oportunidad-nueva", ventana)
    r.boton(ventana, "pagina_pipe.crear_oportunidad").click()
    tarjeta = pm.locator(".pipe-op", has_text=nombre).first
    expect(tarjeta).to_be_visible()
    r.captura(pm, "oportunidad-embudo")

    # 2. Ganada: nace el proyecto.
    tarjeta.get_by_label(r.t("pagina_pipe.ver_detalles_y_gestionar_propuesta")).click()
    r.boton(ventana, "pagina_pipe.convertir_a_proyecto").click()
    r.boton(pm, "confirm_modal.default_title").click()
    expect(pm.get_by_text(r.t("pipeline.vinculada_al_proyecto")).first).to_be_visible()
    r.captura(pm, "oportunidad-convertida", ventana)

    # 3. El equipo y el estado del proyecto.
    pm.goto(f"{URL}/projects")
    pm.get_by_text(nombre, exact=True).first.click()
    ventana.get_by_role("tab", name=r.t("proyectos_ui.tab_equipo"), exact=True).click()   # pestaña del kit (role="tab")
    r.boton(ventana, "proyectos_ui.anadir_miembro").click()
    r.elegir(ventana.get_by_label(r.t("proyectos_ui.persona_req")), "Luis Vega")
    r.captura(pm, "proyecto-equipo", ventana)
    r.boton(ventana, "proyectos_ui.confirmar_asignacion").click()
    expect(ventana.get_by_text("Luis Vega").first).to_be_visible()
    r.boton(ventana, "proyectos_ui.editar_proyecto").click()
    r.campo(ventana, "proyectos_ui.col_estado").select_option(value="active")
    r.boton(ventana, "projects.btn_save").click()
    expect(pm.get_by_role("dialog")).to_have_count(0)

    # 4. El contrato.
    pm.goto(f"{URL}/contracts")
    r.boton(pm, "contracts.new_contract").click()
    ventana.get_by_label(r.t("contractspage.campo_nombre")).first.fill(nombre)
    r.elegir(ventana.get_by_label(r.t("contractspage.campo_proyecto")).first, nombre)
    r.elegir(ventana.get_by_label(r.t("contractspage.campo_cliente")).first, CLIENTE)
    ventana.get_by_label(r.t("contracts.tipo_de_contrato")).first.select_option(value="time_material")
    ventana.get_by_label(r.t("contractspage.campo_estado")).first.select_option(value="active")
    ventana.get_by_label(r.t("contractspage.tarifa_hora", simbolo="€")).first.fill("80")
    r.captura(pm, "contrato-nuevo", ventana)
    r.boton(ventana, "contractspage.crear_contrato").click()
    expect(pm.get_by_role("dialog")).to_have_count(0)
    expect(pm.get_by_text(nombre).first).to_be_visible()

    # 5. Luis registra sus horas y envía la semana.
    luis = como("employee", idioma)
    luis.set_default_timeout(15_000)
    luis.goto(f"{URL}/time")
    r.elegir(r.campo(luis, "imputa_page.project_label"), nombre)
    luis.get_by_label(r.t("imputa_page.horas_a_mano")).fill("2")   # tres idiomas el mismo día: dentro de la jornada de Luis
    luis.get_by_label(r.t("imputa_page.description_label")).first.fill(TAREA[idioma])
    expect(luis.get_by_role("switch", name=r.t("imputa_page.billable_label"))).to_be_checked()   # proyecto de cliente (interruptor del kit)
    r.captura(luis, "horas-registrar")
    r.boton(luis, "imputa_page.submit").click()
    expect(luis.get_by_text(r.t("imputa_page.today_entries")).first).to_be_visible()
    luis.get_by_role("tab", name=r.t("time_page.tab_week")).click()
    semana = luis.locator(".ts-sheet").first
    expect(semana).to_be_visible()
    enviar = r.boton(semana, "timesheets.enviar")
    if enviar.count():   # en el segundo y tercer idioma la semana ya se envió: las horas nuevas la dejan enviada
        enviar.click()
    expect(semana.get_by_text(r.t("timesheets.submitted"))).to_be_visible()
    r.captura(luis, "horas-semana")

    # 6. La PM aprueba.
    pm.goto(f"{URL}/timesheets")
    pm.get_by_role("tab", name=r.t("timesheets.tab_pendientes", n="").rstrip("()（） ")).click()
    pm.get_by_role("row", name="Luis Vega").first.get_by_role("button", name=r.t("timesheets.revisar")).click()
    r.captura(pm, "horas-revisar", ventana)
    r.boton(ventana, "timesheets.approve").click()
    expect(pm.get_by_role("dialog")).to_have_count(0)

    # 7. La factura.
    pm.goto(f"{URL}/invoices")
    r.boton(pm, "invoices.new_invoice").click()
    r.elegir(r.campo(ventana, "invoices.project_label"), nombre)
    for clave in ("invoices.period_from", "invoices.period_to"):
        r.escribir_fecha(r.campo(ventana, clave), hoy)
    r.boton(ventana, "invoices.generate_lines").click()
    expect(ventana.get_by_text(r.t("invoices.invoice_lines")).first).to_be_visible()
    r.elegir(ventana.get_by_label(r.t("invoices.client_label")).first, CLIENTE)
    r.captura(pm, "factura-nueva", ventana)
    r.boton(ventana, "invoices.create_invoice").click()
    expect(pm.get_by_role("dialog")).to_have_count(0)
    # La lista, solo con las de este proyecto: la factura recién hecha.
    r.elegir(pm.locator("select").filter(has=pm.locator("option", has_text=nombre)).first, nombre)
    fila = pm.locator(".invs-rejilla-factura")
    expect(fila).to_have_count(1)
    r.boton(fila, "invoices.send").click()
    expect(fila.get_by_text(r.t("invoices.status_sent")).first).to_be_visible()

    # 8. El cobro.
    fila.get_by_title(r.t("invoices.ficha_abrir")).click()
    r.boton(ventana, "cobros.registrar").click()
    r.captura(pm, "factura-cobro", ventana)
    r.boton(ventana, "cobros.guardar").click()
    expect(ventana.get_by_text(r.t("invoices.status_paid"), exact=True).first).to_be_visible()
    r.captura(pm, "factura-cobrada", ventana)
    r.guardar_capturas()
