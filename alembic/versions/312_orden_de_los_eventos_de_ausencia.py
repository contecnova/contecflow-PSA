"""Orden de los eventos de ausencia (PENDIENTE 62, 11-12-2026).

Medido: `tests/test_ausencias_reglas.py::test_ampliar_reevalua_reserva_...` fallaba 2 de cada 6 veces, también con el
código anterior. Los eventos de una ausencia se ordenaban por `created_at` y, a igual marca, por `id` (uuid4, al
azar). `created_at` lo pone la base (`now()`): en PostgreSQL es la hora de INICIO de la transacción, así que todos los
eventos de una misma transacción tienen la misma, y en SQLite va al segundo. Con la aprobación y la ampliación en la
misma marca, `_ampliacion_pendiente` podía ver primero la aprobación: rechazar la ampliación rechazaba la ausencia
entera en vez de volver al fin anterior. La línea de tiempo de la ficha también podía salir desordenada.

Ahora cada evento lleva `orden` (1, 2, 3… por ausencia) y se ordena por él. Los existentes se numeran con el orden que
se veía hasta hoy (`created_at`, `id`). Autónoma (no importa modelos) y con vuelta atrás (quita la columna).

Revision ID: 312_orden_de_los_eventos_de_ausencia
Revises: 311_paridad_del_esquema_en_postgresql
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "312_orden_de_los_eventos_de_ausencia"
down_revision = "311_paridad_del_esquema_en_postgresql"
branch_labels = None
depends_on = None

_TABLA = "eventos_de_ausencia"
_INDICE = "ix_eventos_de_ausencia_absence_orden"


def _columnas(bind) -> set:
    return {c["name"] for c in sa.inspect(bind).get_columns(_TABLA)}


def upgrade() -> None:
    bind = op.get_bind()
    if not sa.inspect(bind).has_table(_TABLA) or "orden" in _columnas(bind):
        return
    op.add_column(_TABLA, sa.Column("orden", sa.Integer(), nullable=True))
    t = sa.table(_TABLA, sa.column("id"), sa.column("absence_id"), sa.column("created_at"), sa.column("orden"))
    filas = bind.execute(sa.select(t.c.id, t.c.absence_id).order_by(t.c.absence_id, t.c.created_at, t.c.id)).all()
    actual, n, cambios = None, 0, []
    for fila_id, ausencia in filas:
        n = n + 1 if ausencia == actual else 1
        actual = ausencia
        cambios.append({"i": fila_id, "o": n})
    if cambios:
        bind.execute(t.update().where(t.c.id == sa.bindparam("i")).values(orden=sa.bindparam("o")), cambios)
    with op.batch_alter_table(_TABLA) as b:
        b.alter_column("orden", existing_type=sa.Integer(), nullable=False, server_default="0")
    op.create_index(_INDICE, _TABLA, ["absence_id", "orden"])


def downgrade() -> None:
    bind = op.get_bind()
    if not sa.inspect(bind).has_table(_TABLA) or "orden" not in _columnas(bind):
        return
    op.drop_index(_INDICE, table_name=_TABLA)
    with op.batch_alter_table(_TABLA) as b:
        b.drop_column("orden")
