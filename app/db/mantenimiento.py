"""Mantenimiento de la base con volumen (PENDIENTE 79, pieza 7 de docs/propuestas/ESCALA_20_ANIOS.md).

Detalle, medidas y decisiones: docs/RENDIMIENTO.md «Mantenimiento de la base». Tres cosas, solo en PostgreSQL (en
SQLite cada función devuelve sin hacer nada):

- **Autovacuum por tabla grande** (`ajustar_autovacuum` / `quitar_autovacuum`; la aplica la migración 374 y se
  reaplica con `python -m app.db.mantenimiento autovacuum`): con el 20 % por defecto, una tabla de 3 millones de filas
  espera 600 000 cambios para limpiarse y 300 000 para tener estadísticas nuevas. Las tablas de
  `AUTOVACUUM_TABLAS_GRANDES` llevan sus propios factores. `ALTER TABLE ... SET (...)` solo toma
  `SHARE UPDATE EXCLUSIVE`: no para ni lecturas ni escrituras.
- **Reindexado concurrente de lo hinchado** (`reindexar`, tarea semanal `mantenimiento_reindexar`): la hinchazón de
  cada índice B-tree se **estima** con el catálogo y las estadísticas (filas × ancho medio de la clave frente a las
  páginas que ocupa; sin extensiones ni leer el índice), y solo los que pasan de `REINDEX_HINCHAZON_MIN_PCT` y
  `REINDEX_TAMANO_MIN_MB` se rehacen con `REINDEX INDEX CONCURRENTLY` (no bloquea escrituras). También los índices
  **inválidos** (los deja un `CREATE INDEX CONCURRENTLY` cortado, p. ej. por el `lock_timeout` de las migraciones).
- **Tamaño por tabla** (`tamanos`): para la alerta de crecimiento del panel de operación (Ajustes → Estado del
  sistema) y el registro de la tarea semanal. Las particionadas suman sus particiones.

Las tareas de mantenimiento usan el dueño del esquema (`DATABASE_MIGRATIONS_URL`): el rol de la aplicación no es
dueño de las tablas y PostgreSQL no le deja reindexarlas ni cambiar sus parámetros.
"""
from __future__ import annotations

import argparse
import logging
import sys
import time

from sqlalchemy import create_engine, text

from app.core.config import settings

logger = logging.getLogger(__name__)

#: Parámetros que pone `ajustar_autovacuum` (y quita `quitar_autovacuum`), con el ajuste de cada uno.
PARAMETROS_AUTOVACUUM = {
    "autovacuum_vacuum_scale_factor": "AUTOVACUUM_VACUUM_SCALE_FACTOR",
    "autovacuum_analyze_scale_factor": "AUTOVACUUM_ANALYZE_SCALE_FACTOR",
    "autovacuum_vacuum_insert_scale_factor": "AUTOVACUUM_INSERT_SCALE_FACTOR",
}

#: Hinchazón estimada de cada índice B-tree del esquema. Páginas esperadas = filas / filas por página, con filas por
#: página = (bloque − cabecera de página y de B-tree) × fillfactor / (cabecera de tupla + puntero + ancho medio de las
#: columnas de la clave, alineado a 8). Las columnas de expresión cuentan 32 bytes. Sin estadísticas (tabla sin
#: ANALYZE, `reltuples` < 0) no se estima.
_SQL_HINCHAZON = """
WITH idx AS (
    SELECT i.indexrelid, ci.relname AS indice, ct.relname AS tabla, ci.relpages, ci.reltuples, i.indisvalid,
           i.indrelid, i.indkey::int2[] AS claves,
           coalesce(substring(array_to_string(ci.reloptions, ' ') FROM 'fillfactor=([0-9]+)')::int, 90) AS ff
    FROM pg_index i
    JOIN pg_class ci ON ci.oid = i.indexrelid
    JOIN pg_class ct ON ct.oid = i.indrelid
    JOIN pg_am am ON am.oid = ci.relam
    WHERE am.amname = 'btree' AND ct.relnamespace = current_schema()::regnamespace AND ci.relkind = 'i'
), ancho AS (
    SELECT idx.indexrelid, sum(CASE WHEN k.attnum > 0 THEN coalesce(s.avg_width, 32) ELSE 32 END) AS bytes
    FROM idx
    CROSS JOIN LATERAL unnest(idx.claves) AS k(attnum)
    LEFT JOIN pg_attribute a ON a.attrelid = idx.indrelid AND a.attnum = k.attnum
    LEFT JOIN pg_stats s ON s.schemaname = current_schema() AND s.tablename = idx.tabla AND s.attname = a.attname
    GROUP BY idx.indexrelid
)
SELECT indice, tabla, indisvalid AS valido, pg_relation_size(idx.indexrelid) AS bytes,
       CASE WHEN reltuples < 0 OR relpages < 2 THEN NULL ELSE greatest(0, round(100.0 * (relpages - (1 + ceil(
           reltuples / greatest(1, floor((current_setting('block_size')::int - 40) * ff / 100.0
                                         / (12 + ceil(ancho.bytes / 8.0) * 8)))))) / relpages)) END AS hinchazon
FROM idx JOIN ancho USING (indexrelid)
"""

_SQL_TAMANOS = """
SELECT c.relname AS tabla,
       CASE WHEN c.relkind = 'p' THEN (SELECT coalesce(sum(pg_total_relation_size(p.relid)), 0)
                                        FROM pg_partition_tree(c.oid) p WHERE p.isleaf)
            ELSE pg_total_relation_size(c.oid) END AS bytes,
       CASE WHEN c.relkind = 'p' THEN (SELECT coalesce(sum(greatest(pc.reltuples, 0)), 0)
                                        FROM pg_partition_tree(c.oid) p JOIN pg_class pc ON pc.oid = p.relid
                                        WHERE p.isleaf)
            ELSE greatest(c.reltuples, 0) END AS filas
FROM pg_class c
WHERE c.relnamespace = current_schema()::regnamespace AND c.relkind IN ('r', 'p') AND NOT c.relispartition
ORDER BY 2 DESC
"""


def es_postgres(conexion_o_url) -> bool:
    nombre = conexion_o_url if isinstance(conexion_o_url, str) else conexion_o_url.dialect.name
    return nombre.startswith("postgres")


def _url() -> str:
    return settings.DATABASE_MIGRATIONS_URL or settings.DATABASE_URL


def tablas_grandes() -> list[str]:
    return [t.strip() for t in (settings.AUTOVACUUM_TABLAS_GRANDES or "").split(",") if t.strip()]


def _tablas_normales(conexion, tablas: list[str]) -> list[str]:
    """Las que existen como tabla normal (las particionadas no admiten parámetros de autovacuum)."""
    if not tablas:
        return []
    filas = conexion.execute(text(
        "SELECT relname FROM pg_class WHERE relnamespace = current_schema()::regnamespace AND relkind = 'r' "
        "AND relname = ANY(:t)"), {"t": tablas}).scalars()
    return sorted(filas)


def ajustar_autovacuum(conexion, tablas: list[str] | None = None) -> list[str]:
    """Pone los factores de `AUTOVACUUM_*` a las tablas grandes que existan; devuelve cuáles."""
    if not es_postgres(conexion):
        return []
    hechas = _tablas_normales(conexion, tablas if tablas is not None else tablas_grandes())
    valores = ", ".join(f"{p} = {float(getattr(settings, a))}" for p, a in PARAMETROS_AUTOVACUUM.items())
    for tabla in hechas:
        conexion.execute(text(f'ALTER TABLE "{tabla}" SET ({valores})'))
    return hechas


def quitar_autovacuum(conexion, tablas: list[str]) -> list[str]:
    """Vuelve a los valores de la instalación (`RESET`) en esas tablas; devuelve cuáles."""
    if not es_postgres(conexion):
        return []
    hechas = _tablas_normales(conexion, tablas)
    for tabla in hechas:
        conexion.execute(text(f'ALTER TABLE "{tabla}" RESET ({", ".join(PARAMETROS_AUTOVACUUM)})'))
    return hechas


def indices_a_rehacer(conexion, min_pct: int | None = None, min_bytes: int | None = None) -> list[dict]:
    """Índices inválidos y los hinchados por encima de los umbrales, de más a menos hinchazón."""
    if not es_postgres(conexion):
        return []
    min_pct = settings.REINDEX_HINCHAZON_MIN_PCT if min_pct is None else min_pct
    min_bytes = settings.REINDEX_TAMANO_MIN_MB * 2**20 if min_bytes is None else min_bytes
    filas = [dict(f._mapping) for f in conexion.execute(text(_SQL_HINCHAZON))]
    elegidos = [f for f in filas if not f["valido"]
                or (f["hinchazon"] is not None and f["hinchazon"] >= min_pct and f["bytes"] >= min_bytes)]
    return sorted(elegidos, key=lambda f: (f["valido"], -(f["hinchazon"] or 0), -f["bytes"]))


def tamanos(conexion, limite: int | None = None) -> dict:
    """Tamaño de la base y de sus tablas más grandes (con índices y TOAST), con las que pasan del umbral."""
    umbral = max(0, settings.CRECIMIENTO_UMBRAL_TABLA_MB) * 2**20
    if not es_postgres(conexion):
        return {"disponible": False, "umbral_bytes": umbral, "total_bytes": None, "tablas": [], "superan": 0}
    limite = settings.CRECIMIENTO_TABLAS_MOSTRAR if limite is None else limite
    total = conexion.execute(text("SELECT pg_database_size(current_database())")).scalar()
    tablas = [{"codigo": f.tabla, "bytes": int(f.bytes), "filas": int(f.filas),
               "supera": bool(umbral and f.bytes > umbral)} for f in conexion.execute(text(_SQL_TAMANOS))]
    superan = [t for t in tablas if t["supera"]]
    visibles = tablas[:max(0, limite)]
    visibles += [t for t in superan if t not in visibles]
    return {"disponible": True, "umbral_bytes": umbral, "total_bytes": int(total), "tablas": visibles,
            "superan": len(superan)}


def reindexar(url: str | None = None) -> dict:
    """`REINDEX INDEX CONCURRENTLY` de los índices inválidos o hinchados (como mucho `REINDEX_MAX_INDICES`).

    Cada índice en su propia sentencia en autocommit (CONCURRENTLY no admite transacción); un fallo en uno se anota
    y se sigue con el resto. Al final, el aviso de crecimiento al registro si alguna tabla pasa del umbral."""
    url = url or _url()
    if not es_postgres(url):
        return {"omitido": "sqlite"}
    if not settings.REINDEX_ACTIVO:
        return {"omitido": "REINDEX_ACTIVO=0"}
    motor = create_engine(url, isolation_level="AUTOCOMMIT", pool_pre_ping=True)
    hechos, fallos = [], []
    try:
        with motor.connect() as conexion:
            candidatos = indices_a_rehacer(conexion)[:max(0, settings.REINDEX_MAX_INDICES)]
            for c in candidatos:
                t0 = time.perf_counter()
                try:
                    conexion.execute(text(f'REINDEX INDEX CONCURRENTLY "{c["indice"]}"'))
                except Exception as exc:  # noqa: BLE001 - uno que falla no impide los demás
                    fallos.append({"indice": c["indice"], "error": type(exc).__name__})
                    logger.warning("Reindexado de %s fallido: %s", c["indice"], exc)
                    continue
                despues = conexion.execute(text("SELECT pg_relation_size(to_regclass(:i))"),
                                           {"i": c["indice"]}).scalar()
                hechos.append({"indice": c["indice"], "tabla": c["tabla"], "valido_antes": c["valido"],
                               "hinchazon_pct": c["hinchazon"], "bytes_antes": c["bytes"], "bytes_despues": despues,
                               "s": round(time.perf_counter() - t0, 2)})
            crecimiento = tamanos(conexion, limite=0)
    finally:
        motor.dispose()
    if crecimiento["superan"]:
        logger.warning("Crecimiento de la base: %d tabla(s) pasan de %d MB: %s", crecimiento["superan"],
                       settings.CRECIMIENTO_UMBRAL_TABLA_MB, ", ".join(t["codigo"] for t in crecimiento["tablas"]))
    return {"rehechos": hechos, "fallidos": fallos, "tablas_sobre_umbral": crecimiento["superan"]}


def main(argv=None) -> int:
    """`python -m app.db.mantenimiento autovacuum|reindexar|tamanos`."""
    p = argparse.ArgumentParser(description="Mantenimiento de la base (docs/RENDIMIENTO.md)")
    p.add_argument("orden", choices=("autovacuum", "reindexar", "tamanos"),
                   help="autovacuum: reaplica AUTOVACUUM_*; reindexar: la pasada semanal ya; tamanos: las mayores")
    args = p.parse_args(argv)
    url = _url()
    if not es_postgres(url):
        print("[OK] SQLite: nada que hacer")
        return 0
    if args.orden == "reindexar":
        print(reindexar(url))
        return 0
    motor = create_engine(url)
    try:
        with motor.begin() as conexion:
            if args.orden == "autovacuum":
                print(f"[OK] autovacuum ajustado en: {', '.join(ajustar_autovacuum(conexion)) or '(ninguna)'}")
            else:
                datos = tamanos(conexion)
                for t in datos["tablas"]:
                    print(f"{t['codigo']:45} {t['bytes'] / 2**20:10.1f} MB {t['filas']:>12,} filas"
                          f"{'  ← supera el umbral' if t['supera'] else ''}")
                print(f"total {datos['total_bytes'] / 2**20:.1f} MB")
    finally:
        motor.dispose()
    return 0


if __name__ == "__main__":
    sys.exit(main())
