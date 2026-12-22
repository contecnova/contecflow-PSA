"""El mes en curso de los presupuestos («AAAA-MM»), en un sitio que no importa a nadie (PENDIENTE 99).

Lo usan `budgets_service`, `presupuestos_real` y `presupuestos_seguir`; antes vivía en `budgets_service` y los otros
dos lo importaban dentro de una función, cerrando un ciclo de imports
(`test_ningun_import_dentro_de_una_funcion_esconde_un_ciclo`). Las pruebas fijan el mes con
`monkeypatch.setattr(presupuestos_mes, "mes_actual", ...)`: por eso se llama siempre como `presupuestos_mes.mes_actual()`.
"""
from __future__ import annotations

from app.core import timeutil


def mes_actual() -> str:
    hoy = timeutil.today()
    return f"{hoy.year}-{hoy.month:02d}"
