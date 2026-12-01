"""Coste de IA de las preguntas al motor analítico en `Numeric(18, 6)` (01-12-2026, prueba general).

`analitica_preguntas.coste` (dólares que costó la llamada a la IA de una pregunta, migración 215) nació en
`Float`. El dinero va en `Numeric` (auditoría 22-11-2026, A-MOD2; `app/models/money.py`): este es un coste
de IA, como `ai_usage_logs.cost_usd`, así que va en `Rate` = `Numeric(18, 6)` (fracciones de céntimo).

No destructiva: cambia el tipo de una columna con nulos; los valores se conservan (en PostgreSQL,
`USING coste::numeric(18,6)`; en SQLite, `batch_alter_table` recrea la tabla con los mismos datos).
Deshacer real: vuelve a `Float`.

Compatible con SQLite y PostgreSQL; autónoma (no importa los servicios ni los modelos de la aplicación).
Idempotente.

Revision ID: 259_coste_de_preguntas_en_numeric
Revises: 258_secretos_restantes_en_almacen_comun
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "259_coste_de_preguntas_en_numeric"
down_revision = "258_secretos_restantes_en_almacen_comun"
branch_labels = None
depends_on = None

TABLA = "analitica_preguntas"
COLUMNA = "coste"


def _tipo_actual(bind):
    insp = sa.inspect(bind)
    if TABLA not in insp.get_table_names():
        return None
    for c in insp.get_columns(TABLA):
        if c["name"] == COLUMNA:
            return c["type"]
    return None


def upgrade() -> None:
    bind = op.get_bind()
    tipo = _tipo_actual(bind)
    if tipo is None or (isinstance(tipo, sa.Numeric) and not isinstance(tipo, sa.Float)
                        and getattr(tipo, "scale", None) == 6):
        return
    with op.batch_alter_table(TABLA) as batch:
        batch.alter_column(COLUMNA, existing_type=sa.Float(), type_=sa.Numeric(18, 6), existing_nullable=True,
                           postgresql_using=f"{COLUMNA}::numeric(18,6)")


def downgrade() -> None:
    bind = op.get_bind()
    tipo = _tipo_actual(bind)
    if tipo is None or isinstance(tipo, sa.Float):
        return
    with op.batch_alter_table(TABLA) as batch:
        batch.alter_column(COLUMNA, existing_type=sa.Numeric(18, 6), type_=sa.Float(), existing_nullable=True,
                           postgresql_using=f"{COLUMNA}::double precision")
