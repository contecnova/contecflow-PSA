"""Flujo: entrar en la aplicación como una persona (pantalla de entrada real)."""
import pytest

from conftest import CLAVE, URL, USUARIOS, entrar


@pytest.mark.uat("UAT-ROL-005")
def test_cada_rol_entra_y_llega_a_su_pagina_de_inicio(page, errores_de_consola):
    esperadas = {"superadmin": "/projects-dashboard", "hr": "/team-dashboard", "employee": "/work-dashboard"}
    for rol, ruta in esperadas.items():
        page.context.clear_cookies()
        entrar(page, rol)
        page.wait_for_url(f"**{ruta}", timeout=30_000)
        assert page.locator(".app-error-pagina[role=alert]").count() == 0, f"{rol}: la página de inicio falla"


@pytest.mark.uat("UAT-SEG-001")
def test_contrasena_mala_no_entra_y_lo_dice(page, errores_de_consola):
    page.goto(f"{URL}/login")
    page.locator("#login_username").fill(USUARIOS["employee2"])
    page.locator("#login_password").fill(CLAVE + "x")
    page.locator("form button[type=submit]").first.click()
    alerta = page.get_by_role("alert")
    alerta.wait_for(timeout=15_000)
    assert "/login" in page.url
    texto = alerta.inner_text()
    assert texto.strip(), "sin mensaje de error"
    assert CLAVE not in texto and "Traceback" not in texto
