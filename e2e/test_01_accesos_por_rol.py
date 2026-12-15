"""Flujo: cada rol recorre TODAS las pantallas de la matriz (docs/uat/01_roles_y_accesos.md).

La matriz sale del código (`frontend/src/permisos/navegacion.ts` + `app/core/capacidades.py`), igual que la del UAT:
lo que el rol tiene debe abrir sin error de página ni respuestas 5xx; lo que no tiene debe acabar en «Acceso denegado».
"""
import re
import sys
from pathlib import Path

import pytest

from conftest import URL

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "scripts"))

from uat_cobertura import rutas_declaradas  # noqa: E402

ROLES = {"direccion": None, "pm": "pm", "hr": "hr", "employee": "employee"}


def _rutas():
    # Rutas sin parámetros (las de ficha se prueban en los flujos de cada módulo).
    return [(p, c) for p, c in rutas_declaradas() if ":" not in p and p not in ("/", "/403")]


@pytest.mark.uat("UAT-ROL-002", "UAT-ROL-003")
@pytest.mark.parametrize("persona", list(ROLES))
def test_el_rol_abre_lo_suyo_y_no_lo_ajeno(persona, como, errores_de_consola_globales):
    from app.core.capacidades import CAPACIDADES

    rol = ROLES[persona]
    page = como(persona)
    fallos = []
    for ruta, cap in _rutas():
        permitida = rol is None or cap is None or rol in CAPACIDADES[cap].roles
        antes = len(errores_de_consola_globales)
        page.goto(f"{URL}{ruta}", wait_until="domcontentloaded")
        try:
            page.wait_for_load_state("networkidle", timeout=15_000)
        except Exception:  # noqa: BLE001 — pantallas con sondeo continuo
            pass
        fin = re.sub(r"[?#].*$", "", page.url.replace(URL, "")) or "/"
        if permitida:
            if fin == "/login":
                fallos.append(f"{ruta}: se pierde la sesión (acaba en la entrada)")
            elif fin == "/403":
                fallos.append(f"{ruta}: debería abrir y da «Acceso denegado»")
            elif page.locator(".app-e3[role=alert]").count():
                fallos.append(f"{ruta}: error de página")
            nuevos = [e for e in errores_de_consola_globales[antes:] if e.startswith("HTTP 5")]
            if nuevos:
                fallos.append(f"{ruta}: {nuevos[0]}")
        elif fin != "/403":
            fallos.append(f"{ruta}: debería dar «Acceso denegado» y abre {fin}")
    assert not fallos, f"{persona}: {len(fallos)} fallos\n" + "\n".join(fallos)
