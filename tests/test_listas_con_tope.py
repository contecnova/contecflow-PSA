"""Vigilante estático: toda ruta GET de lista paginada lleva tope de tamaño (PENDIENTE 79, pieza 5 de
`docs/propuestas/ESCALA_20_ANIOS.md`, «Reglas de consulta»).

Lee el código de `app/api` (AST: no importa la aplicación) y, en cada función decorada con `@<router>.get(...)`,
exige que el parámetro de tamaño (`page_size`, `limit`, `per_page`...) sea `Query(..., le=...)` (o `lt=`). Sin tope,
`?limit=1000000` recorre la tabla entera de la empresa. La dependencia común `paginacion`
(`app/core/paginacion.py`) ya lo lleva; aquí se comprueba también que sigue llevándolo.

Una página sin parámetro de tamaño (el servidor fija cuántas filas) o un tamaño acotado en el cuerpo de la función
van en `EXCEPCIONES` con su motivo; una excepción que ya no hace falta hace fallar `test_excepciones_vigentes`.
"""
from __future__ import annotations

import ast
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
API = RAIZ / "app" / "api"

#: Nombres de parámetro que fijan cuántas filas devuelve una lista.
TAMANOS = frozenset({"page_size", "limit", "per_page", "size", "top", "max_results", "pageSize", "max_items"})
#: Nombres que indican que la ruta pagina.
PAGINA = frozenset({"page", "offset", "cursor"})
MOTIVO_MINIMO = 15

#: (fichero relativo a la raíz, función) → motivo.
EXCEPCIONES: dict[tuple[str, str], str] = {
    ("app/api/v1/endpoints/client_portal.py", "portal_conocimiento_preguntas"):
        "pagina sin tamaño: el servidor fija las filas por página (`conocimiento.portal.mis_preguntas`)",
}


def _es_get(decorador: ast.expr) -> bool:
    return (isinstance(decorador, ast.Call) and isinstance(decorador.func, ast.Attribute)
            and decorador.func.attr == "get")


def _llamada_a(nodo, nombre: str) -> ast.Call | None:
    if isinstance(nodo, ast.Call):
        f = nodo.func
        if (isinstance(f, ast.Name) and f.id == nombre) or (isinstance(f, ast.Attribute) and f.attr == nombre):
            return nodo
    return None


def _query_de(arg: ast.arg, defecto) -> ast.Call | None:
    """`Query(...)` del parámetro: por defecto o dentro de `Annotated[..., Query(...)]`."""
    if (q := _llamada_a(defecto, "Query")) is not None:
        return q
    anot = arg.annotation
    if isinstance(anot, ast.Subscript) and getattr(anot.value, "id", getattr(anot.value, "attr", "")) == "Annotated":
        elementos = anot.slice.elts if isinstance(anot.slice, ast.Tuple) else [anot.slice]
        for e in elementos:
            if (q := _llamada_a(e, "Query")) is not None:
                return q
    return None


def _con_tope(q: ast.Call | None) -> bool:
    return q is not None and any(k.arg in ("le", "lt") for k in q.keywords)


def _usa_paginacion(defecto) -> bool:
    """`Depends(paginacion)`: la dependencia común trae `page_size` con tope."""
    d = _llamada_a(defecto, "Depends")
    return d is not None and bool(d.args) and getattr(d.args[0], "id", "") == "paginacion"


def _parametros(fn) -> list[tuple[ast.arg, object]]:
    a = fn.args
    posicionales = a.posonlyargs + a.args
    defectos = [None] * (len(posicionales) - len(a.defaults)) + list(a.defaults)
    return list(zip(posicionales, defectos, strict=True)) + list(zip(a.kwonlyargs, a.kw_defaults, strict=True))


def rutas_de_lista() -> list[dict]:
    """Cada GET con parámetro de tamaño o de página: fichero, función, parámetros y si su tamaño tiene tope."""
    salida = []
    for ruta in sorted(API.rglob("*.py")):
        arbol = ast.parse(ruta.read_text(encoding="utf-8"))
        for fn in ast.walk(arbol):
            if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            if not any(_es_get(d) for d in fn.decorator_list):
                continue
            params = _parametros(fn)
            nombres = {a.arg for a, _ in params}
            tamanos = [(a, d) for a, d in params if a.arg in TAMANOS]
            if not tamanos and not (nombres & PAGINA):
                continue
            salida.append({
                "fichero": ruta.relative_to(RAIZ).as_posix(), "funcion": fn.name, "linea": fn.lineno,
                "sin_tope": [a.arg for a, d in tamanos if not _con_tope(_query_de(a, d))],
                "sin_tamano": not tamanos and not any(_usa_paginacion(d) for _, d in params),
            })
    return salida


def test_toda_lista_paginada_lleva_tope():
    malas = [f"{r['fichero']}:{r['linea']} {r['funcion']}: "
             + (f"sin tope en {', '.join(r['sin_tope'])}" if r["sin_tope"] else "pagina sin parámetro de tamaño")
             for r in rutas_de_lista()
             if (r["sin_tope"] or r["sin_tamano"]) and (r["fichero"], r["funcion"]) not in EXCEPCIONES]
    assert not malas, ("Rutas GET de lista sin tope de tamaño: `Query(<defecto>, ge=1, le=MAX_TAMANO_DE_PAGINA)` "
                       "(app/core/constantes.py) o la dependencia `paginacion`; si de verdad no aplica, a "
                       "EXCEPCIONES con su motivo:\n  " + "\n  ".join(malas))


def test_excepciones_vigentes():
    rutas = {(r["fichero"], r["funcion"]): r for r in rutas_de_lista()}
    for clave, motivo in EXCEPCIONES.items():
        assert len(motivo) >= MOTIVO_MINIMO, f"{clave}: motivo demasiado corto"
        r = rutas.get(clave)
        assert r is not None and (r["sin_tope"] or r["sin_tamano"]), f"{clave}: la excepción ya no hace falta"


def test_la_paginacion_comun_lleva_tope():
    arbol = ast.parse((RAIZ / "app" / "core" / "paginacion.py").read_text(encoding="utf-8"))
    fn = next(n for n in ast.walk(arbol) if isinstance(n, ast.FunctionDef) and n.name == "paginacion")
    tam = next((a, d) for a, d in _parametros(fn) if a.arg == "page_size")
    assert _con_tope(_query_de(*tam))


def test_el_vigilante_caza_una_lista_sin_tope(tmp_path):
    """El propio vigilante: una ruta con `limit: int = 100` se marca; con `Query(le=...)`, no."""
    carpeta = tmp_path / "app" / "api"
    carpeta.mkdir(parents=True)
    (carpeta / "x.py").write_text(
        "from fastapi import APIRouter, Query\nrouter = APIRouter()\n"
        "@router.get('/a')\ndef sin(limit: int = 100):\n    return []\n"
        "@router.get('/b')\ndef con(limit: int = Query(100, ge=1, le=200)):\n    return []\n"
        "@router.get('/c')\ndef pagina(page: int = 1):\n    return []\n", encoding="utf-8")
    globals_ = globals()
    antes = globals_["RAIZ"], globals_["API"]
    globals_["RAIZ"], globals_["API"] = tmp_path, carpeta
    try:
        r = {x["funcion"]: x for x in rutas_de_lista()}
    finally:
        globals_["RAIZ"], globals_["API"] = antes
    assert r["sin"]["sin_tope"] == ["limit"]
    assert r["con"]["sin_tope"] == [] and not r["con"]["sin_tamano"]
    assert r["pagina"]["sin_tamano"]
