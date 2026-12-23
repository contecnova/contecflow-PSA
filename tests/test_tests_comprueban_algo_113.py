"""PENDIENTE 113 (22-12-2026): ningún test verde de mentira.

`test_bi_collaboration_complete.py::test_mark_notification_as_unread` era solo `pass` y pasaba siempre. Este vigilante:

1. **Prohíbe** los tests vacíos (`pass`, `...` o solo docstring).
2. **Congela** cuántos tests no comprueban nada a la vista: sin `assert`, sin `pytest.raises`/`warns`, sin llamar a
   una función de comprobación (`assert*`, `comprobar*`, `verificar*`, `esperar*`, `exigir*`, `_check*`) y sin
   `pytest.fail`. Los que hay se revisaron a mano el 22-12-2026 (comprueban que algo NO lanza, o delegan en un
   ayudante del fichero). La cifra solo puede bajar.
"""
from __future__ import annotations

import ast
from pathlib import Path

RAIZ = Path(__file__).resolve().parent

# Medido el 22-12-2026 con este mismo criterio. Si baja, bájalo; si sube, el test nuevo tiene que comprobar algo.
SIN_COMPROBACION_MAXIMO = 30

_PREFIJOS = ("assert", "comprobar", "verificar", "esperar", "exigir", "_assert", "_comprobar", "_verificar",
             "_esperar", "_exigir", "_check", "check_")


def _es_fixture(nodo: ast.FunctionDef) -> bool:
    return any("fixture" in ast.unparse(d) for d in nodo.decorator_list)


def _nombre(llamada: ast.Call) -> str:
    f = llamada.func
    return f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", "")


def _comprueba(nodo: ast.AST) -> bool:
    for x in ast.walk(nodo):
        if isinstance(x, ast.Assert):
            return True
        if isinstance(x, ast.Call):
            nombre = _nombre(x)
            if nombre in ("raises", "warns", "fail", "deprecated_call") or nombre.lower().startswith(_PREFIJOS):
                return True
    return False


def _vacio(nodo: ast.FunctionDef) -> bool:
    cuerpo = [s for s in nodo.body
              if not (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant))]
    return all(isinstance(s, ast.Pass) for s in cuerpo)


def _tests():
    for f in sorted(RAIZ.rglob("test_*.py")):
        try:
            arbol = ast.parse(f.read_text(encoding="utf-8"))
        except SyntaxError:
            continue
        for n in ast.walk(arbol):
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith("test") \
                    and not _es_fixture(n):
                yield f.relative_to(RAIZ).as_posix(), n


def test_ningun_test_esta_vacio():
    vacios = [f"{f}:{n.lineno} {n.name}" for f, n in _tests() if _vacio(n)]
    assert not vacios, "Tests vacíos (pasan siempre): " + ", ".join(vacios)


def test_no_crecen_los_tests_sin_comprobacion():
    sin = sorted(f"{f}:{n.lineno} {n.name}" for f, n in _tests() if not _vacio(n) and not _comprueba(n))
    assert len(sin) <= SIN_COMPROBACION_MAXIMO, (
        f"{len(sin)} tests sin ninguna comprobación (máximo {SIN_COMPROBACION_MAXIMO}). Nuevos o cambiados:\n"
        + "\n".join(sin))
