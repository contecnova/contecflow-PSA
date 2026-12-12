"""PENDIENTE 72 (segunda parte): las librerías pesadas opcionales no se importan al cargar la app.

Medido el 12-12-2026 en el contenedor: importar `app.main` con sklearn/scipy cargados dejaba cada worker de la API en
771 MB; importándolas al usarlas, 679 MB (−92 MB por worker, ×API_WORKERS). Este vigilante es estático (AST): ningún
módulo de `app/` las importa a nivel de módulo (tampoco dentro de un `try` de primer nivel). Dentro de funciones, sí.
"""
from __future__ import annotations

import ast
from pathlib import Path

from app.core import perezoso

RAIZ = Path(__file__).resolve().parents[1] / "app"
PESADAS = {"sklearn", "scipy", "prophet", "statsmodels", "pandas", "matplotlib", "torch", "plotly"}


def _imports_de_modulo(arbol: ast.Module):
    pendientes = list(arbol.body)
    while pendientes:
        nodo = pendientes.pop()
        if isinstance(nodo, ast.Import):
            yield from (a.name for a in nodo.names)
        elif isinstance(nodo, ast.ImportFrom) and nodo.module and not nodo.level:
            yield nodo.module
        elif isinstance(nodo, (ast.Try, ast.If, ast.With)):
            for campo in ("body", "orelse", "finalbody", "handlers"):
                pendientes.extend(getattr(nodo, campo, []) or [])
        elif isinstance(nodo, ast.ExceptHandler):
            pendientes.extend(nodo.body)


def test_ningun_modulo_de_app_importa_librerias_pesadas_al_cargarse():
    culpables = []
    for fichero in RAIZ.rglob("*.py"):
        arbol = ast.parse(fichero.read_text(encoding="utf-8"))
        for nombre in _imports_de_modulo(arbol):
            if nombre.split(".")[0] in PESADAS:
                culpables.append(f"{fichero.relative_to(RAIZ.parent)}: {nombre}")
    assert not culpables, "Importar dentro de la función que lo usa (app/core/perezoso.py):\n" + "\n".join(culpables)


def test_instalado_no_importa_y_modulo_tolera_lo_que_falta():
    import sys
    assert perezoso.instalado("json") is True
    assert perezoso.instalado("paquete_que_no_existe_72") is False
    assert perezoso.modulo("paquete_que_no_existe_72.sub") is None
    perezoso.instalado.cache_clear()
    antes = "sklearn" in sys.modules
    perezoso.instalado("sklearn")
    assert ("sklearn" in sys.modules) == antes
