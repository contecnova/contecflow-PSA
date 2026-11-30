"""Ejecución gobernada: enrutar → compilar/reescribir en el dialecto del motor → política → ejecutar.

Docs: docs/MOTOR_ANALITICO.md §5–6. Un único camino para todo SQL (métrica compilada o SQL
libre) y para los dos motores:

1. el enrutador decide PostgreSQL o DuckDB (D1) con las entidades y la ventana;
2. se obtiene el SQL en el dialecto de ese motor (el compilador emite en ese dialecto; el
   SQL libre se transpila desde PostgreSQL);
3. la política lo valida y lo reescribe con el filtro de empresa y el alcance;
4. se ejecuta (solo lectura, tiempo máximo, coste en PostgreSQL);
5. si el almacén falla al abrir o ejecutar (bloqueado por una carga, fichero dañado), se
   repite en PostgreSQL y se dice (`motivo = almacen_fallo`): nunca se queda sin respuesta
   por el almacén.
"""
from __future__ import annotations

import logging
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any, Callable, Optional

from app.services.analitica.ajustes import Limites
from app.services.analitica.motor.enrutador import Decision
from app.services.analitica.sql.politica import ContextoPolitica, SqlSeguro, aplicar

logger = logging.getLogger("contecflow.analitica")

#: Códigos de error que son un RECHAZO de la política (se auditan como `analitica.rechazo`).
RECHAZOS = frozenset({"analitica_sql_rechazado", "analitica_sql_no_valido", "analitica_vista_no_permitida",
                      "analitica_columna_no_permitida", "analitica_fuera_de_alcance", "analitica_coste_excesivo",
                      "analitica_sql_libre_desactivado"})


def dialecto_principal(db) -> str:
    nombre = db.get_bind().dialect.name
    return "postgres" if nombre == "postgresql" else nombre


def ejecutar(db, org: str, fuente: Callable[[str], tuple[str, str]], contexto: ContextoPolitica, decision: Decision,
             limites: Limites):
    """`fuente(dialecto) -> (sql, dialecto_de_lectura)`. Devuelve (SqlSeguro, Resultado, Decision)."""
    from app.services.analitica.motor import almacen
    from app.services.analitica.sql.sesion import ejecutar_principal

    def en_principal(dec: Decision):
        dialecto = dialecto_principal(db)
        sql, lectura = fuente(dialecto)
        seguro = aplicar(sql, contexto, lectura=lectura, escritura=dialecto)
        res = ejecutar_principal(db, seguro.sql, org, limite=seguro.limite, tiempo_max_ms=limites.tiempo_max_ms,
                                 coste_max=limites.coste_max)
        return seguro, res, dec

    if decision.motor != "duckdb":
        return en_principal(decision)
    sql, lectura = fuente("duckdb")
    seguro: SqlSeguro = aplicar(sql, contexto, lectura=lectura, escritura="duckdb")
    try:
        res = almacen.ejecutar(org, seguro.sql, limite=seguro.limite, tiempo_max_ms=limites.tiempo_max_ms)
        return seguro, res, decision
    except almacen.AlmacenNoDisponible as exc:
        logger.info("analitica: almacén de %s no disponible al ejecutar (%s); PostgreSQL", org, exc)
    except Exception as exc:  # noqa: BLE001  un fallo del almacén no deja sin respuesta
        from app.core.errores import ErrorDeDominio
        if isinstance(exc, ErrorDeDominio):
            raise
        logger.warning("analitica: fallo del almacén de %s; se repite en PostgreSQL", org, exc_info=True)
    return en_principal(Decision(dialecto_principal(db), "almacen_fallo", datetime.now(timezone.utc)))


def valor_json(v: Any) -> Any:
    if v is None or isinstance(v, (bool, int, str)):
        return v
    if isinstance(v, float):
        return v
    if isinstance(v, Decimal):
        return float(v)
    if isinstance(v, (datetime, date)):
        return v.isoformat()
    return str(v)


def filas_json(filas: list[list[Any]]) -> list[list[Any]]:
    return [[valor_json(v) for v in f] for f in filas]


def error_de_rechazo(exc) -> Optional[str]:
    """El motivo legible si `exc` es un rechazo de la política; None si no lo es."""
    codigo = getattr(exc, "code", None)
    if codigo in RECHAZOS:
        return f"{codigo}: {getattr(exc, 'detail', '')}"[:2000]
    return None
