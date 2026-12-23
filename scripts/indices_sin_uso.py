"""Informe de índices sin uso con el uso real de una base (PENDIENTE 151).

Solo lee (`pg_stat_user_indexes`, `pg_index`, `pg_stat_database`): no crea,
borra ni cambia nada. Sirve para decidir, con datos de producción, qué índices
sobran; nunca con una base de pruebas o una demo, que no tiene el uso real.

Qué cuenta como candidato a retirar: índice con `idx_scan = 0` que **no** es
clave primaria, único, de exclusión ni respaldo de una restricción, y que no es
de una partición (se decide en la tabla madre, que es la del modelo), ni
empieza por la columna de una clave ajena (sin él, borrar el padre barre la
tabla hija entera aunque ninguna lectura use el índice).

Las estadísticas se reinician al reiniciar el servidor o con
`pg_stat_reset()`. Si la ventana desde el último reinicio es menor que
`--dias-minimos` (por defecto 30, para cubrir cierres de mes), el informe sale
igual pero avisa de que no vale para decidir y termina con código 2.

Uso:

    python scripts/indices_sin_uso.py --url postgresql://u:p@host:5432/base
    python scripts/indices_sin_uso.py --url ... --dias-minimos 90 --csv indices.csv

Con una réplica de lectura hay que sumar su informe: un índice puede usarse
solo en la réplica.
"""

from __future__ import annotations

import argparse
import csv
import sys

from sqlalchemy import create_engine, text

_VENTANA = text(
    """
    select greatest(pg_postmaster_start_time(), coalesce(d.stats_reset, pg_postmaster_start_time())) as desde,
           extract(epoch from now() - greatest(pg_postmaster_start_time(),
                   coalesce(d.stats_reset, pg_postmaster_start_time()))) / 86400.0 as dias
      from pg_stat_database d
     where d.datname = current_database()
    """
)

_INDICES = text(
    """
    select s.schemaname, s.relname as tabla, s.indexrelname as indice, s.idx_scan,
           pg_relation_size(s.indexrelid) as bytes,
           (i.indisprimary or i.indisunique or i.indisexclusion
            or exists (select 1 from pg_constraint c where c.conindid = s.indexrelid)) as protegido,
           exists (select 1 from pg_inherits h where h.inhrelid = s.relid) as de_particion,
           exists (select 1 from pg_constraint c
                    where c.contype = 'f' and c.conrelid = s.relid
                      and c.conkey[1] = i.indkey[0]) as de_clave_ajena
      from pg_stat_user_indexes s
      join pg_index i on i.indexrelid = s.indexrelid
     order by pg_relation_size(s.indexrelid) desc, s.relname, s.indexrelname
    """
)


def _tamano(n: int) -> str:
    for unidad in ("B", "kB", "MB", "GB"):
        if n < 1024 or unidad == "GB":
            return f"{n:.0f} {unidad}" if unidad == "B" else f"{n:.1f} {unidad}"
        n /= 1024
    return str(n)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--url", required=True, help="URL de PostgreSQL (se usa solo para leer)")
    p.add_argument("--dias-minimos", type=float, default=30.0,
                   help="ventana mínima de estadísticas para que el informe valga para decidir")
    p.add_argument("--csv", help="escribe los candidatos en este CSV")
    p.add_argument("--mostrar", type=int, default=25, help="candidatos a listar en pantalla (0 = todos)")
    a = p.parse_args(argv)

    motor = create_engine(a.url, connect_args={"options": "-c default_transaction_read_only=on"})
    with motor.connect() as cx:
        desde, dias = cx.execute(_VENTANA).one()
        filas = cx.execute(_INDICES).mappings().all()
    motor.dispose()

    total = len(filas)
    sin_uso = [f for f in filas if f["idx_scan"] == 0]
    candidatos = [f for f in sin_uso if not f["protegido"] and not f["de_particion"] and not f["de_clave_ajena"]]
    de_fk = [f for f in sin_uso if not f["protegido"] and not f["de_particion"] and f["de_clave_ajena"]]
    bytes_cand = sum(f["bytes"] for f in candidatos)

    print(f"Estadísticas desde {desde:%Y-%m-%d %H:%M} UTC ({float(dias):.1f} días)")
    print(f"Índices: {total} · sin uso: {len(sin_uso)} · candidatos a retirar: {len(candidatos)} ({_tamano(bytes_cand)})")
    print("  (sin contar claves primarias, únicos, exclusión, respaldo de restricciones ni particiones)")
    print(f"  Aparte, {len(de_fk)} sin uso empiezan por una clave ajena: evitan barrer la tabla al borrar o cambiar"
          " el padre; no se proponen.")
    for f in candidatos[: a.mostrar or None]:
        print(f"  {_tamano(f['bytes']):>9}  {f['tabla']}.{f['indice']}")
    if a.csv:
        with open(a.csv, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["esquema", "tabla", "indice", "bytes"])
            for f in candidatos:
                w.writerow([f["schemaname"], f["tabla"], f["indice"], f["bytes"]])
        print(f"CSV: {a.csv}")

    if float(dias) < a.dias_minimos:
        print(f"AVISO: {float(dias):.1f} días < {a.dias_minimos:g}; la ventana no basta para decidir qué retirar.")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
