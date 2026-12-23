"""PENDIENTE 149 (22-12-2026): `response_model` en las rutas y una sola forma de paginar.

Medido recorriendo `app.routes` el 22-12-2026: 273 de 3.490 rutas (por método) declaraban `response_model`; ahora 336
(63 rutas GET más de proyectos, tareas, tickets, clientes, personas, facturas, gastos, aprobaciones y avisos), con
esquemas `Salida` que no cambian ni un carácter del JSON (`app/schemas/salida.py`). Formas de paginar: 110 rutas con
``page``/``page_size`` (la forma única), 61 con solo ``limit`` («las N primeras»), 6 con ``offset``/``limit``, 1 con
``skip``/``limit``, 2 con cursor (``after``) y 1 con ``page`` suelto. Por AST de `app/api` (lo que mide este
vigilante): 3.398 rutas con decorador, 3.071 sin esquema tras este cambio.

Vigilantes (por AST de `app/api`, sin arrancar la aplicación):

1. Cuota de rutas sin esquema de respuesta: solo puede bajar. Quien añada esquemas baja `CUOTA_SIN_ESQUEMA`.
2. Ninguna forma nueva de paginar: los parámetros antiguos (``skip``, ``offset``, ``cursor``, ``per_page``...) no
   pueden aparecer en más rutas de las que ya los tenían; una ruta nueva pagina con ``page``/``page_size``
   (`Depends(paginacion)`), y una antigua que se pase a la forma única usa `Depends(paginacion_compatible)`.
"""
from __future__ import annotations

import ast
from collections import Counter
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
API = RAIZ / "app" / "api"

METODOS = {"get", "post", "put", "patch", "delete", "options", "head", "api_route"}

#: Anotaciones de retorno que FastAPI no convierte en `response_model`.
SIN_MODELO = {"Response", "JSONResponse", "StreamingResponse", "FileResponse", "HTMLResponse", "RedirectResponse",
              "PlainTextResponse", "ORJSONResponse", "None"}

#: Rutas cuyo decorador no declara esquema de respuesta (22-12-2026). Solo puede bajar.
CUOTA_SIN_ESQUEMA = 3071

#: Parámetros de paginación que no son la forma única, con las rutas que ya los tenían (22-12-2026). No pueden subir;
#: un nombre que no esté aquí es una forma nueva y no se admite.
FORMAS_ANTIGUAS = {
    "skip": 1,          # invoices.list_invoices (skip/limit)
    "offset": 6,        # abac, integraciones, performance (3), settings: registros de auditoría
    "after": 2,         # service_desk/canales: cursor del chat en vivo
    "cursor": 0,
    "before_id": 0,
    "per_page": 0,
    "size": 0,
    "page_number": 0,
    "tamano_pagina": 0,
    "start": 0,
}


def _decoradores_de_ruta(funcion: ast.AST):
    for d in getattr(funcion, "decorator_list", []):
        if isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute) and d.func.attr in METODOS \
                and isinstance(d.func.value, ast.Name) and (d.func.value.id.endswith("router") or d.func.value.id == "app"):
            yield d


def _tiene_esquema(funcion, decorador: ast.Call) -> bool:
    for k in decorador.keywords:
        if k.arg == "response_model":
            return not (isinstance(k.value, ast.Constant) and k.value.value is None)
    anotacion = funcion.returns
    if anotacion is None:
        return False
    nombre = ast.unparse(anotacion).split(".")[-1]
    return nombre not in SIN_MODELO


def _parametros(funcion) -> set[str]:
    a = funcion.args
    return {x.arg for x in a.posonlyargs + a.args + a.kwonlyargs}


def rutas():
    """(fichero, línea, nombre, tiene esquema, parámetros) de cada ruta declarada con decorador en `app/api`."""
    for f in sorted(API.rglob("*.py")):
        arbol = ast.parse(f.read_text(encoding="utf-8"))
        for n in ast.walk(arbol):
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for d in _decoradores_de_ruta(n):
                    yield f.relative_to(RAIZ).as_posix(), n.lineno, n.name, _tiene_esquema(n, d), _parametros(n)


def contar_sin_esquema() -> int:
    return sum(1 for *_, con, _p in rutas() if not con)


def contar_formas_antiguas() -> Counter:
    c: Counter = Counter()
    for *_, params in rutas():
        for p in params & set(FORMAS_ANTIGUAS):
            c[p] += 1
    return c


def test_rutas_sin_esquema_de_respuesta_solo_bajan():
    n = contar_sin_esquema()
    assert n <= CUOTA_SIN_ESQUEMA, (
        f"{n} rutas sin response_model (cuota {CUOTA_SIN_ESQUEMA}). Declara el esquema de la ruta nueva con "
        "`Salida` (app/schemas/salida.py): documenta sin cambiar el JSON.")
    if n < CUOTA_SIN_ESQUEMA:
        print(f"Baja CUOTA_SIN_ESQUEMA a {n} en {Path(__file__).name}")


def test_ninguna_forma_nueva_de_paginar():
    c = contar_formas_antiguas()
    excesos = {p: (c[p], tope) for p, tope in FORMAS_ANTIGUAS.items() if c[p] > tope}
    assert not excesos, (
        "Parámetros de paginación antiguos en más rutas que antes (usadas, tope): " + repr(excesos) + ". La forma "
        "única es page/page_size con `Depends(paginacion)`; para aceptar los viejos, `Depends(paginacion_compatible)` "
        "(app/core/paginacion.py).")


def test_el_adaptador_traduce_los_parametros_antiguos():
    from app.core.paginacion import traducir_paginacion

    assert traducir_paginacion(page=3, page_size=20) == traducir_paginacion(page=3, page_size=20, skip=999)
    p = traducir_paginacion(skip=40, limit=20)
    assert (p.page, p.page_size, p.offset) == (3, 20, 40)
    p = traducir_paginacion(offset=15, limit=10)
    assert (p.page_size, p.offset) == (10, 15)
    p = traducir_paginacion(per_page=25)
    assert (p.page, p.page_size, p.offset) == (1, 25, 0)
    assert traducir_paginacion().pide_pagina is False


def test_salida_no_cambia_el_json():
    """Con `response_model` = `Salida`, el JSON es el mismo carácter a carácter que sin esquema."""
    from datetime import datetime, timezone
    from decimal import Decimal
    from typing import Optional

    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from app.core.responses import APIListResponse, APIResponse
    from app.schemas.salida import Salida, SalidaSuelta

    class Fila(Salida):
        id: str
        title: Optional[str] = None

    class FilaSuelta(SalidaSuelta):
        id: str

    def fila():
        return {"id": "x", "title": None, "importe": Decimal("1.50"),
                "cuando": datetime(2026, 1, 1, tzinfo=timezone.utc), "sub": {"d": Decimal("2")}}

    app = FastAPI()
    app.get("/a0")(lambda: APIListResponse.ok(items=[fila()], total=1, page=1, page_size=25))
    app.get("/a1", response_model=APIListResponse[Fila])(
        lambda: APIListResponse.ok(items=[fila()], total=1, page=1, page_size=25))
    app.get("/b0")(lambda: APIResponse.ok(data=fila()))
    app.get("/b1", response_model=APIResponse[Fila])(lambda: APIResponse.ok(data=fila()))
    app.get("/c0")(lambda: [fila()])
    app.get("/c1", response_model=list[FilaSuelta])(lambda: [fila()])
    c = TestClient(app)
    for k in "abc":
        assert c.get(f"/{k}0").text == c.get(f"/{k}1").text
    assert "Fila" in app.openapi()["components"]["schemas"]
