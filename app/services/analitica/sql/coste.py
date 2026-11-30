"""Control de coste de una consulta en PostgreSQL: `EXPLAIN (FORMAT JSON)` antes de ejecutarla.

Docs: docs/MOTOR_ANALITICO.md §5 (capa 4). Si el `Total Cost` del planificador supera el
máximo de la empresa (`ANALITICA_COSTE_MAX`) se rechaza con un motivo legible («acótala
por fecha o por entidad») sin haber leído datos. En DuckDB no hay coste comparable: allí
actúan el límite de filas y el tiempo máximo (`motor/almacen.py`).
"""
from __future__ import annotations

import json
from typing import Optional


def coste_del_plan(plan) -> Optional[float]:
    """El `Total Cost` de la salida de `EXPLAIN (FORMAT JSON)` (lista, dict o texto JSON)."""
    if isinstance(plan, str):
        try:
            plan = json.loads(plan)
        except ValueError:
            return None
    if isinstance(plan, list) and plan:
        plan = plan[0]
    if isinstance(plan, dict):
        valor = (plan.get("Plan") or {}).get("Total Cost")
        try:
            return float(valor) if valor is not None else None
        except (TypeError, ValueError):
            return None
    return None


def comprobar_coste(conexion, sql_escapado: str, coste_max: Optional[float]) -> Optional[float]:
    fila = conexion.exec_driver_sql(f"EXPLAIN (FORMAT JSON) {sql_escapado}").first()
    coste = coste_del_plan(fila[0] if fila else None)
    if coste is not None and coste_max and coste > float(coste_max):
        from app.core.codigos_de_error import error
        raise error(422, "analitica_coste_excesivo", coste=round(coste), maximo=round(float(coste_max)))
    return coste
