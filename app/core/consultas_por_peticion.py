"""Consultas a la base por petición HTTP (02-12-2026).

Los problemas de rendimiento de hoy (Previsión de recursos: 990 consultas; ajustes de la empresa: 105) eran
consultas en bucle que solo se veían cuando una pantalla ya iba lenta. Aquí se cuentan, sin tocar ninguna
consulta: una variable de contexto por petición (`empezar` en el middleware de registro) y un escuchador
`before_cursor_execute` en los motores (`registrar_motor`). El middleware añade «· N consultas» a la línea de la
petición, avisa (WARNING) si pasa de `DB_QUERIES_WARN_PER_REQUEST` y lo observa en la métrica
`contecflow_http_db_queries` (por ruta, sin ids) para Grafana.

Coste: un incremento por consulta. Fuera de una petición (tareas, scripts) no cuenta nada.
"""
from __future__ import annotations

import contextvars
from typing import Optional

_contador: contextvars.ContextVar[Optional[list]] = contextvars.ContextVar("consultas_por_peticion", default=None)
_motores: set[int] = set()


def empezar() -> contextvars.Token:
    """Abre la cuenta de esta petición (lista mutable: los hilos del threadpool copian el contexto y suman aquí)."""
    return _contador.set([0])


def terminar(token: contextvars.Token) -> int:
    cuenta = _contador.get()
    _contador.reset(token)
    return cuenta[0] if cuenta else 0


def _sumar(*_args, **_kwargs) -> None:
    cuenta = _contador.get()
    if cuenta is not None:
        cuenta[0] += 1


def registrar_motor(engine) -> None:
    """Engancha el contador a un motor (idempotente)."""
    from sqlalchemy import event
    if id(engine) in _motores:
        return
    event.listen(engine, "before_cursor_execute", _sumar)
    _motores.add(id(engine))
