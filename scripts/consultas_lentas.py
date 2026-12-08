"""Las consultas SQL que más tiempo se llevan (PENDIENTE 13, 04-12-2026).

Lee `pg_stat_statements` de la base del `.env` (PostgreSQL con `shared_preload_libraries=pg_stat_statements`, como
en docker-compose.yml) y saca las N con más tiempo total, con llamadas, media y filas. El texto sale normalizado
por PostgreSQL (los valores son `$1`, `$2`…): no muestra datos de nadie.

    python scripts/consultas_lentas.py [--n 20] [--orden total|media|llamadas] [--reiniciar]
    make consultas-lentas

`--reiniciar` pone a cero las estadísticas (para medir un cambio desde ese momento).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

ORDEN = {"total": "total_exec_time", "media": "mean_exec_time", "llamadas": "calls"}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--n", type=int, default=20)
    p.add_argument("--orden", choices=sorted(ORDEN), default="total")
    p.add_argument("--reiniciar", action="store_true")
    a = p.parse_args(argv)

    import sqlalchemy as sa

    from app.core.config import settings
    url = settings.DATABASE_URL
    if not url.startswith("postgresql"):
        print("Solo con PostgreSQL (la base del .env es otra).")
        return 1
    motor = sa.create_engine(url)
    try:
        with motor.connect() as c:
            if a.reiniciar:
                c.execute(sa.text("SELECT pg_stat_statements_reset()"))
                c.commit()
                print("Estadísticas a cero.")
                return 0
            filas = c.execute(sa.text(
                f"SELECT calls, total_exec_time, mean_exec_time, rows, query FROM pg_stat_statements "  # noqa: S608
                f"WHERE dbid = (SELECT oid FROM pg_database WHERE datname = current_database()) "
                f"ORDER BY {ORDEN[a.orden]} DESC LIMIT :n"), {"n": max(1, a.n)}).all()
    except sa.exc.DBAPIError as e:
        print(f"pg_stat_statements no está disponible: {str(e.orig).splitlines()[0]}")
        print("Hace falta shared_preload_libraries=pg_stat_statements y la migración 265.")
        return 1
    finally:
        motor.dispose()
    print(f"{'llamadas':>10} {'total s':>10} {'media ms':>10} {'filas':>10}  consulta")
    for calls, total, media, filas_, consulta in filas:
        texto = " ".join(str(consulta).split())[:160]
        print(f"{calls:>10} {total / 1000:>10.1f} {media:>10.2f} {filas_:>10}  {texto}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
