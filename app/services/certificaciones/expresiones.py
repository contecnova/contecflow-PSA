"""Expresión `aplica_si` de las plantillas (docs/CERTIFICACIONES_CONTENIDO.md §2.4): adaptador al lenguaje común.

Gramática (la que se guarda en las plantillas, no cambia): `<parametro> <op> <literal>` unidas con
`and` u `or`, sin paréntesis (`and` antes que `or`). Operadores: `==`, `!=`, `>`, `>=`, `<`, `<=`, `in`.
Literales: `true`, `false`, enteros, `'texto'` y listas `['a', 'b']`.

Auditorías F7 (30-11-2026, docs/AUDITORIAS.md §16 y docs/CERTIFICACIONES.md): era el séptimo lenguaje
de condiciones. Ahora la lectura y la evaluación son las del lenguaje común de los flujos
(`app/services/flujos_comunes/condiciones.py`: `leer_aplica_si` y el adaptador `desde_aplica_si`, que
pasa la expresión al árbol común con comparación exacta). Este módulo conserva su API (`validar`,
`evaluar`, `ExpresionNoValida`) para quien la importa. La paridad con la evaluación de antes está en
`tests/test_formularios_f7.py`. Nunca se usa `eval`.
"""
from __future__ import annotations

from typing import Optional

from app.services.flujos_comunes import condiciones
from app.services.flujos_comunes.condiciones import ExpresionNoValida
from app.services.textos_de_salida import texto

__all__ = ["ExpresionNoValida", "validar", "evaluar"]


def validar(expr: str, parametros: Optional[set] = None) -> Optional[str]:
    """None si la expresión es válida (y solo usa parámetros conocidos); si no, el motivo."""
    try:
        arbol = condiciones.leer_aplica_si(expr)
    except ExpresionNoValida as e:
        return str(e)
    if parametros is not None:
        for conj in arbol:
            for p, _op, _lit in conj:
                if p not in parametros:
                    return texto("cert.expresion.parametro", parametro=p)
    return None


def evaluar(expr: Optional[str], parametros: dict) -> bool:
    """Sin expresión, aplica. Con una no válida, ExpresionNoValida (la plantilla ya se validó al cargar)."""
    return condiciones.cumple(condiciones.desde_aplica_si(expr), parametros or {})
