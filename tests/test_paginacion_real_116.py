"""PENDIENTE 116 (22-12-2026): ningún listado recibe `page` para no usarlo.

24 listados recibían `page`/`page_size`, devolvían todas las filas y `meta.total` era `len(items)`: la segunda página
repetía la primera y el total mentía. Ahora cortan con `APIListResponse.pagina` (lista ya calculada) o `paginar`
(consulta SQL). Vigilante: un endpoint con parámetro `page` tiene que usarlo para algo más que repetirlo en `.ok(...)`.
"""
from __future__ import annotations

import ast
from pathlib import Path

from app.core.responses import APIListResponse

ENDPOINTS = Path(__file__).resolve().parent.parent / "app" / "api"


def _page_sin_usar(funcion: ast.FunctionDef) -> bool:
    usos = sum(1 for n in ast.walk(funcion) if isinstance(n, ast.Name) and n.id == "page" and isinstance(n.ctx, ast.Load))
    solo_en_ok = sum(1 for n in ast.walk(funcion)
                     if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "ok"
                     for k in n.keywords if k.arg == "page" and isinstance(k.value, ast.Name) and k.value.id == "page")
    return usos == solo_en_ok


def test_ningun_endpoint_recibe_page_para_nada():
    malos = []
    for f in sorted(ENDPOINTS.rglob("*.py")):
        for n in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) \
                    and "page" in [a.arg for a in n.args.args + n.args.kwonlyargs] and _page_sin_usar(n):
                malos.append(f"{f.relative_to(ENDPOINTS).as_posix()}:{n.lineno} {n.name}")
    assert not malos, "Reciben `page` y no paginan (usa APIListResponse.pagina o paginar):\n" + "\n".join(malos)


def test_pagina_corta_y_da_el_total_real():
    r = APIListResponse.pagina(list(range(1, 121)), page=2, page_size=50)
    assert r.items == list(range(51, 101))
    assert (r.meta.total, r.meta.page, r.meta.page_size, r.meta.has_more) == (120, 2, 50, True)
    ultima = APIListResponse.pagina(list(range(1, 121)), page=3, page_size=50)
    assert ultima.items == list(range(101, 121)) and ultima.meta.has_more is False


def test_sin_page_size_devuelve_la_lista_entera():
    r = APIListResponse.pagina(list(range(80)), page=None, page_size=None)
    assert len(r.items) == 80 and r.meta.total == 80 and r.meta.has_more is False


def test_la_segunda_pagina_de_un_listado_real_no_repite_la_primera(client, admin_token):
    from tests.conftest import auth
    for i in range(3):
        r = client.post("/api/v1/skills/catalog", headers=auth(admin_token),
                        json={"name": f"Competencia paginada {i}", "category": "technical"})
        assert r.status_code in (200, 201), r.text
    total = client.get("/api/v1/skills/catalog", headers=auth(admin_token)).json()["meta"]["total"]
    p1 = client.get("/api/v1/skills/catalog?page=1&page_size=1", headers=auth(admin_token)).json()
    p2 = client.get("/api/v1/skills/catalog?page=2&page_size=1", headers=auth(admin_token)).json()
    assert p1["meta"]["total"] == p2["meta"]["total"] == total >= 3
    assert len(p1["items"]) == len(p2["items"]) == 1 and p1["items"][0]["id"] != p2["items"][0]["id"]
