"""Estadísticas del planificador al día tras una carga masiva (PENDIENTE 78, 13-12-2026).

La siembra de la demo de 10 años mete cientos de miles de filas en pocos minutos. El autovacuum de PostgreSQL solo
analiza una tabla cuando sus cambios pasan de `50 + 10 %` de sus filas y lo hace a su ritmo: medido sobre una copia
recién restaurada de la demo (619 tablas), a los pocos minutos solo 262 tenían estadísticas. Sin ellas el planificador
supone tamaños por defecto y elige bucles anidados o recorridos completos donde no toca.

`analizar_todo()` lanza un `ANALYZE` de la base entera con el dueño del esquema (`DATABASE_MIGRATIONS_URL`; el rol de
la aplicación no es dueño de las tablas y PostgreSQL se las saltaría con un aviso). En SQLite también existe y es
barato. Nunca rompe la siembra: si falla, lo dice y sigue.
"""
from __future__ import annotations

import logging
import time

from sqlalchemy import create_engine, text

from app.core.config import settings

logger = logging.getLogger(__name__)


def _url_de_mantenimiento() -> str:
    return settings.DATABASE_MIGRATIONS_URL or settings.DATABASE_URL


def analizar_todo(url: str | None = None) -> float | None:
    """`ANALYZE` de toda la base; devuelve los segundos que tardó o `None` si no se pudo."""
    url = url or _url_de_mantenimiento()
    inicio = time.perf_counter()
    motor = create_engine(url, isolation_level="AUTOCOMMIT", pool_pre_ping=True)
    try:
        with motor.connect() as conexion:
            conexion.execute(text("ANALYZE"))
    except Exception as exc:  # noqa: BLE001 - las estadísticas son una mejora, no una condición de la siembra
        logger.warning("ANALYZE tras la carga no se pudo lanzar: %s", exc)
        return None
    finally:
        motor.dispose()
    return time.perf_counter() - inicio


def analizar_tablas(tablas: list[str], filas: int, url: str | None = None) -> float | None:
    """`ANALYZE` de esas tablas tras una carga en bloque de `filas` filas (PENDIENTE 79, pieza 7).

    Solo en PostgreSQL y solo si `filas` llega a `ANALIZAR_TRAS_CARGA_MIN_FILAS` (0 = nunca): por debajo, el
    autovacuum (ajustado por tabla grande en la migración 374) llega a tiempo. Lo usan la carga del histórico del BCE
    (`exchange_rates`) y el resumen mensual de imputaciones al reconstruirse. Devuelve los segundos o `None` si no se
    lanzó; nunca rompe la carga."""
    minimo = int(settings.ANALIZAR_TRAS_CARGA_MIN_FILAS or 0)
    url = url or _url_de_mantenimiento()
    if not tablas or minimo <= 0 or filas < minimo or not url.startswith("postgres"):
        return None
    inicio = time.perf_counter()
    motor = create_engine(url, isolation_level="AUTOCOMMIT", pool_pre_ping=True)
    try:
        with motor.connect() as conexion:
            existentes = conexion.execute(text(
                "SELECT relname FROM pg_class WHERE relnamespace = current_schema()::regnamespace "
                "AND relkind IN ('r', 'p') AND relname = ANY(:t)"), {"t": list(tablas)}).scalars().all()
            for tabla in existentes:
                conexion.execute(text(f'ANALYZE "{tabla}"'))
    except Exception as exc:  # noqa: BLE001 - las estadísticas son una mejora, no una condición de la carga
        logger.warning("ANALYZE tras la carga de %s no se pudo lanzar: %s", ", ".join(tablas), exc)
        return None
    finally:
        motor.dispose()
    segundos = time.perf_counter() - inicio
    logger.info("ANALYZE tras la carga (%d filas) de %s: %.1f s", filas, ", ".join(existentes), segundos)
    return segundos
