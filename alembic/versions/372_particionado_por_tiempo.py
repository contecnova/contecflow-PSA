"""Particionado por tiempo de `security_events` y `ai_usage_logs` (PENDIENTE 79, pieza 3, 14-12-2026).

Qué y por qué: `app/db/particiones.py` y docs/RENDIMIENTO.md §«Particionado por tiempo» (tabla «particionar / no
particionar y por qué», medida en la demo de 10 años y a ×10).

Cómo (solo PostgreSQL; en SQLite no hace nada y el esquema queda igual), por tabla, en la transacción de la migración:

1. La columna de partición pasa a `NOT NULL` (medido: 0 filas vacías en las dos).
2. La clave primaria pasa de `(id)` a `(id, <clave>)` (PostgreSQL lo exige) y los índices de la tabla vieja se
   renombran con sufijo `_hist`; la tabla vieja pasa a llamarse `<tabla>_historico`.
3. Se crea la madre `<tabla>` (`LIKE` la vieja, `PARTITION BY RANGE`), con la clave primaria, los mismos índices
   (mismos nombres que en los modelos), las mismas claves ajenas, los mismos permisos y la misma política RLS.
4. **`ATTACH` de la tabla vieja como partición histórica** `(MINVALUE) TO (<inicio del periodo siguiente>)`: no se
   copia ni una fila. PostgreSQL engancha los índices y claves ajenas que ya tiene (no los reconstruye) y solo
   recorre la tabla una vez para comprobar el rango.
5. Particiones futuras (`PARTICIONES_PERIODO`, `PARTICIONES_ANTELACION`) y la de por defecto, con su RLS.

Lo único que recorre la tabla entera: el índice único `(id, <clave>)` de la histórica, `SET NOT NULL` y la
comprobación del `ATTACH`. Medido a ×10 en el CHANGELOG («Avisos al actualizar»).

`downgrade`: separa la histórica, le devuelve las filas que entraron después en las particiones nuevas (`INSERT ...
SELECT`), borra la madre, restaura la clave primaria `(id)`, los nombres de los índices, el nombre de la tabla y la
nulabilidad. Sin perder filas (probado ida y vuelta con recuento y suma de comprobación, CHANGELOG).

Revision ID: 372_particionado_por_tiempo
Revises: 371_resumen_mensual_de_imputaciones
"""
from __future__ import annotations

from datetime import datetime, timezone

import sqlalchemy as sa
from alembic import op

revision = "372_particionado_por_tiempo"
down_revision = "371_resumen_mensual_de_imputaciones"
branch_labels = None
depends_on = None

#: (tabla, columna de partición). Lo mismo que `app/db/particiones.TABLAS`, fijado aquí: la migración no cambia
#: aunque cambie el módulo.
TABLAS = (("security_events", "occurred_at"), ("ai_usage_logs", "created_at"))
SUFIJO = "_hist"


def _q(cx, sql: str, **p):
    return cx.execute(sa.text(sql), p)


def _nombre_hist(indice: str) -> str:
    return indice[:63 - len(SUFIJO)] + SUFIJO


def _particionada(cx, tabla: str) -> bool:
    return bool(_q(cx, "SELECT 1 FROM pg_class WHERE relname = :t AND relkind = 'p' "
                       "AND relnamespace = current_schema()::regnamespace", t=tabla).first())


def _indices(cx, tabla: str) -> list[tuple[str, str, bool]]:
    """(nombre, definición, único) de los índices que no son la clave primaria."""
    return [tuple(f) for f in _q(cx, "SELECT c.relname, pg_get_indexdef(i.indexrelid), i.indisunique FROM pg_index i "
                                    "JOIN pg_class c ON c.oid = i.indexrelid WHERE i.indrelid = to_regclass(:t) "
                                    "AND NOT i.indisprimary ORDER BY 1", t=tabla)]


def _upgrade_tabla(cx, tabla: str, clave: str, corte: str) -> bool:
    """Convierte `tabla`; True si apartó filas con fecha desde el corte (se devuelven tras crear las futuras)."""
    from app.db import particiones
    if _particionada(cx, tabla) or not _q(cx, "SELECT to_regclass(:t)", t=tabla).scalar():
        return False
    hist = f"{tabla}_historico"
    indices = _indices(cx, tabla)
    for nombre, definicion, unico in indices:
        if unico and clave not in definicion.split(" USING ", 1)[-1]:
            raise RuntimeError(f"{tabla}: el índice único {nombre} no incluye {clave}; no se puede particionar")
    claves_ajenas = list(_q(cx, "SELECT conname, pg_get_constraintdef(oid) FROM pg_constraint "
                                "WHERE conrelid = to_regclass(:t) AND contype = 'f' ORDER BY 1", t=tabla))
    pk = _q(cx, "SELECT conname FROM pg_constraint WHERE conrelid = to_regclass(:t) AND contype = 'p'", t=tabla).scalar()
    dueno = _q(cx, "SELECT pg_get_userbyid(relowner) FROM pg_class WHERE oid = to_regclass(:t)", t=tabla).scalar()
    permisos = list(_q(cx, "SELECT grantee, string_agg(privilege_type, ', ') FROM information_schema.role_table_grants "
                           "WHERE table_schema = current_schema() AND table_name = :t AND grantee <> :d GROUP BY 1",
                       t=tabla, d=dueno))

    # 1-2. La tabla vieja, lista para ser la partición histórica. Las filas con fecha desde el corte (fechas
    # futuras, o una vuelta atrás y adelante de esta migración) no caben en ella: se apartan en una tabla temporal
    # (con índice por la clave, solo esas filas) y vuelven, tal cual, cuando existen sus particiones.
    _q(cx, f'ALTER TABLE "{tabla}" ALTER COLUMN "{clave}" SET NOT NULL')
    _q(cx, f'CREATE TEMP TABLE "{tabla}_aparte" (LIKE "{tabla}") ON COMMIT DROP')
    _q(cx, f'WITH m AS (DELETE FROM "{tabla}" WHERE "{clave}" >= :c RETURNING *) '
           f'INSERT INTO "{tabla}_aparte" SELECT * FROM m', c=corte)
    aparte = bool(_q(cx, f'SELECT 1 FROM "{tabla}_aparte" LIMIT 1').first())
    _q(cx, f'CREATE UNIQUE INDEX "{hist}_pkey" ON "{tabla}" (id, "{clave}")')
    if pk:
        _q(cx, f'ALTER TABLE "{tabla}" DROP CONSTRAINT "{pk}"')
    _q(cx, f'ALTER TABLE "{tabla}" ADD CONSTRAINT "{hist}_pkey" PRIMARY KEY USING INDEX "{hist}_pkey"')
    for nombre, _, _ in indices:
        _q(cx, f'ALTER INDEX "{nombre}" RENAME TO "{_nombre_hist(nombre)}"')
    _q(cx, f'ALTER TABLE "{tabla}" RENAME TO "{hist}"')

    # 3. La madre, sin particiones todavía (todo instantáneo).
    _q(cx, f'CREATE TABLE "{tabla}" (LIKE "{hist}" INCLUDING DEFAULTS INCLUDING CONSTRAINTS INCLUDING STORAGE '
           f'INCLUDING COMMENTS INCLUDING GENERATED INCLUDING IDENTITY INCLUDING STATISTICS) '
           f'PARTITION BY RANGE ("{clave}")')
    _q(cx, f'ALTER TABLE "{tabla}" ADD CONSTRAINT "{pk or tabla + "_pkey"}" PRIMARY KEY (id, "{clave}")')
    for _, definicion, _ in indices:
        _q(cx, definicion)  # la definición original: mismo nombre, sobre la madre
    for nombre, definicion in claves_ajenas:
        _q(cx, f'ALTER TABLE "{tabla}" ADD CONSTRAINT "{nombre}" {definicion}')
    for rol, privilegios in permisos:
        _q(cx, f'GRANT {privilegios} ON "{tabla}" TO "{rol}"')
    particiones.copiar_rls(cx, hist, tabla)

    # 4. La vieja, como partición histórica (sin copiar filas).
    _q(cx, f"ALTER TABLE \"{tabla}\" ATTACH PARTITION \"{hist}\" FOR VALUES FROM (MINVALUE) TO ('{corte}')")
    return aparte


def upgrade() -> None:
    convertir(op.get_bind())


def convertir(cx) -> None:
    """Cuerpo de la migración con una conexión cualquiera: también lo usa `scripts/migrar.py` en una base nueva
    (esquema desde los modelos + `stamp head`, donde esta migración no corre). Idempotente: lo ya particionado se salta."""
    if cx.dialect.name != "postgresql":
        return
    from app.db import particiones
    hoy = datetime.now(timezone.utc).date()
    cada = particiones.periodo()
    corte = particiones.siguiente(hoy, cada)
    apartadas = [tabla for tabla, clave in TABLAS if _upgrade_tabla(cx, tabla, clave, corte.isoformat())]
    # 5. Futuras y por defecto (con la RLS de la madre); lo apartado vuelve a su partición (o a la de por defecto).
    particiones.asegurar_futuras(cx, hoy=hoy, cada=cada)
    for tabla in apartadas:
        _q(cx, f'INSERT INTO "{tabla}" SELECT * FROM "{tabla}_aparte"')
    for tabla, _ in TABLAS:
        _q(cx, f'ANALYZE "{tabla}"')


def _downgrade_tabla(cx, tabla: str, clave: str) -> None:
    if not _particionada(cx, tabla):
        return
    hist = f"{tabla}_historico"
    indices = [n for n, _, _ in _indices(cx, tabla)]
    pk = _q(cx, "SELECT conname FROM pg_constraint WHERE conrelid = to_regclass(:t) AND contype = 'p'", t=tabla).scalar()
    columnas = ", ".join(f'"{c}"' for (c,) in _q(
        cx, "SELECT attname FROM pg_attribute WHERE attrelid = to_regclass(:t) AND attnum > 0 AND NOT attisdropped "
            "ORDER BY attnum", t=tabla))
    _q(cx, f'ALTER TABLE "{tabla}" DETACH PARTITION "{hist}"')
    # Lo que entró después de la migración vuelve a la tabla de siempre.
    _q(cx, f'INSERT INTO "{hist}" ({columnas}) SELECT {columnas} FROM "{tabla}"')
    _q(cx, f'DROP TABLE "{tabla}"')
    _q(cx, f'ALTER TABLE "{hist}" DROP CONSTRAINT "{hist}_pkey"')
    _q(cx, f'ALTER TABLE "{hist}" ADD CONSTRAINT "{pk or tabla + "_pkey"}" PRIMARY KEY (id)')
    for nombre in indices:
        if _q(cx, "SELECT to_regclass(:i)", i=_nombre_hist(nombre)).scalar():
            _q(cx, f'ALTER INDEX "{_nombre_hist(nombre)}" RENAME TO "{nombre}"')
    _q(cx, f'ALTER TABLE "{hist}" RENAME TO "{tabla}"')
    _q(cx, f'ALTER TABLE "{tabla}" ALTER COLUMN "{clave}" DROP NOT NULL')
    _q(cx, f'ANALYZE "{tabla}"')


def downgrade() -> None:
    cx = op.get_bind()
    if cx.dialect.name != "postgresql":
        return
    for tabla, clave in TABLAS:
        _downgrade_tabla(cx, tabla, clave)
