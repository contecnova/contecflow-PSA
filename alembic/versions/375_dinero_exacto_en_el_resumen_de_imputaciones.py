"""Dinero exacto en el resumen de imputaciones (punto 62, 14-12-2026).

`resumen_imputaciones_mes` y `resumen_imputaciones_total` (migración 371) guardaban `coste` y `coste_convertido` en
`Float`; el dinero va en `Numeric` (`app/models/money.py`, vigilante `tests/test_dinero_sin_float.py`). Pasan a
`Numeric(18, 6)` (`Rate`), no a `Numeric(18, 2)` (`Money`): son sumas intermedias por proyecto, persona, tarea y mes
que el panel vuelve a sumar, y con 2 decimales cada fila redondea (medido con la demo de 10 años: 15 de 366 proyectos
a hasta 0,03 € de la cifra en vivo); con 6, las mismas cifras al céntimo.

Son tablas DERIVADAS de `imputations` (se pueden borrar y rehacer en cualquier momento): en lugar de reescribir cada
fila con el tipo nuevo, la migración las VACÍA (también `resumen_imputaciones_estado`, para que ninguna empresa lea un
resumen a medias: sin estado la aplicación calcula en vivo, con las mismas cifras) y cambia el tipo con las tablas
vacías (instantáneo). Lo rehace `python -m app.services.resumen_de_imputaciones actualizar`, que ya corren
`setup.sh`/`setup.bat`, el paso de migración de Docker y la tarea de beat `resumen-imputaciones` (sin estado
construye la empresa entera). Mientras tanto, el panel y la lista de proyectos suman en vivo, como antes de la 371.

En PostgreSQL vacía con `TRUNCATE` (sin recorrer ni generar WAL por fila); en SQLite con `DELETE` y cambia el tipo con
`batch_alter_table` (SQLite rehace la tabla, vacía). Idempotente: sin las tablas no hace nada.

`downgrade`: vacía igual y vuelve a `Float` (el resumen se rehace también tras bajar).

Revision ID: 375_dinero_exacto_en_el_resumen_de_imputaciones
Revises: 374_autovacuum_de_tablas_grandes
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "375_dinero_exacto_en_el_resumen_de_imputaciones"
down_revision = "374_autovacuum_de_tablas_grandes"
branch_labels = None
depends_on = None

_MES = "resumen_imputaciones_mes"
_TOTAL = "resumen_imputaciones_total"
_ESTADO = "resumen_imputaciones_estado"
_COLUMNAS = ("coste", "coste_convertido")
#: `coste` no admite nulos (con 0 por defecto); `coste_convertido`, sí (sin convertir).
_NULOS = {"coste": False, "coste_convertido": True}
#: El valor por defecto se vuelve a poner con el tipo nuevo (si no, PostgreSQL deja `'0'::double precision`).
_DEFECTO = {"coste": "0", "coste_convertido": None}


def _hay(tabla: str) -> bool:
    return sa.inspect(op.get_bind()).has_table(tabla)


def _vaciar() -> None:
    """Vacía las tres tablas del resumen (derivadas): sin estado, la aplicación suma en vivo hasta que se rehace."""
    tablas = [t for t in (_ESTADO, _TOTAL, _MES) if _hay(t)]
    if not tablas:
        return
    if op.get_bind().dialect.name == "postgresql":
        op.execute(sa.text("TRUNCATE TABLE " + ", ".join(f'"{t}"' for t in tablas)))
    else:
        for t in tablas:
            op.execute(sa.table(t).delete())


def _cambiar_tipo(de: sa.types.TypeEngine, a: sa.types.TypeEngine) -> None:
    for tabla in (_MES, _TOTAL):
        if not _hay(tabla):
            continue
        with op.batch_alter_table(tabla) as lote:
            for columna in _COLUMNAS:
                cambios = {"server_default": _DEFECTO[columna]} if _DEFECTO[columna] else {}
                lote.alter_column(columna, existing_type=de, type_=a, existing_nullable=_NULOS[columna],
                                  existing_server_default=_DEFECTO[columna], **cambios,
                                  postgresql_using=f'"{columna}"::{a.compile(dialect=op.get_bind().dialect)}')


def upgrade() -> None:
    _vaciar()
    _cambiar_tipo(sa.Float(), sa.Numeric(18, 6))


def downgrade() -> None:
    _vaciar()
    _cambiar_tipo(sa.Numeric(18, 6), sa.Float())
