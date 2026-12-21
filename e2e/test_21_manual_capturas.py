"""Las pantallas que enseña el manual (`e2e/capturas/<área>.json`, docs/MANUAL.md §3): abren, los pasos existen y, con
`--capturas`, se guardan en los tres idiomas. Solo navegan: no guardan ni borran nada."""
import json
import uuid
from pathlib import Path

import pytest
from playwright.sync_api import Error, expect

from conftest import URL, datos, ir
from recorrido import CONTENIDO

AREAS = sorted((Path(__file__).parent / "capturas").glob("*.json"))
ROLES = {"admin": "direccion"}   # el administrador de la demo necesita la empresa ya elegida
CLIENTE = "Acme Industries SA"


@pytest.fixture
def pagina_del_cliente(browser, api):
    """El portal, dentro, con una persona del cliente de la demo (entra por la pantalla, en su idioma)."""
    abiertos = []

    def _entrar(idioma: str):
        direccion, clave = api("direccion"), f"Cl-{uuid.uuid4().hex}!A9"
        correo = f"pedro.garcia.{uuid.uuid4().hex[:6]}@example.com"
        suyos = [p["id"] for p in datos(direccion.get("/api/v1/projects")) if p["client_name"] == CLIENTE]
        datos(direccion.post("/api/v1/portal/clients", data={
            "full_name": "Pedro García", "email": correo, "project_ids": suyos, "password": clave}))
        ctx = browser.new_context(locale="es-ES", viewport={"width": 1440, "height": 900})
        ctx.add_init_script(f"localStorage.setItem('portal_lang', '{idioma}')")
        abiertos.append(ctx)
        pagina = ctx.new_page()
        pagina.goto(f"{URL}/portal")
        pagina.locator("input[type=email]").fill(correo)
        pagina.locator("input[type=password]").fill(clave)
        pagina.locator("form button[type=submit]").click()
        expect(pagina.locator(".page-content")).to_be_visible(timeout=30_000)
        return pagina

    yield _entrar
    for ctx in abiertos:
        ctx.close()


def _dar_pasos(r, pagina, pasos: list[dict]) -> None:
    for paso in pasos:
        (tipo, clave), = paso.items()
        texto = r.t(clave)
        donde = {"pestana": lambda t=texto: pagina.get_by_role("tab", name=t).or_(pagina.get_by_role("button", name=t, exact=True)),
                 "boton": lambda t=texto: pagina.get_by_role("button", name=t),
                 "texto": lambda t=texto: pagina.get_by_text(t, exact=True)}[tipo]()
        donde.first.click()


@pytest.mark.parametrize("area", AREAS, ids=lambda a: a.stem)
def test_las_pantallas_del_manual(area, como, pagina_del_cliente, recorrido):
    r, personas, fallos = recorrido, {}, []
    tocada: set[str] = set()   # personas cuya pantalla quedó cambiada por pasos (diálogos, pestañas) o por un fallo
    for c in json.loads(area.read_text(encoding="utf-8")):
        rol = c["rol"]
        if rol not in personas:
            personas[rol] = pagina_del_cliente(r.idioma) if rol == "cliente" else como(ROLES.get(rol, rol), r.idioma)
            personas[rol].set_default_timeout(15_000)
        pagina = personas[rol]
        try:
            # PENDIENTE 95c: de pantalla en pantalla con el enrutador (sin recargar la aplicación); se recarga si la
            # ruta lleva consulta (el portal y algunas pantallas la leen solo al montarse) o si la pantalla anterior
            # quedó tocada por sus pasos. `ir` espera a que no haya peticiones en vuelo (sustituye a `networkidle`).
            recargar = "?" in c["ruta"] or "#" in c["ruta"] or rol in tocada
            tocada.discard(rol)
            if c.get("pasos"):
                tocada.add(rol)
            ir(pagina, c["ruta"], recargar=recargar)
            expect(pagina.locator(CONTENIDO).first).to_be_visible()
            _dar_pasos(r, pagina, c.get("pasos", []))
            ventana = pagina.get_by_role("dialog").last
            r.captura(pagina, c["nombre"], ventana if c.get("pasos") and ventana.count() and ventana.is_visible() else None)
        except (Error, AssertionError, KeyError) as e:   # se apuntan todos: una pasada los enseña de una vez
            tocada.add(rol)
            fallos.append(f"{c['nombre']} ({c['ruta']}): {str(e).splitlines()[0][:200]}")
    r.guardar_capturas()
    assert not fallos, "\n".join(fallos)
