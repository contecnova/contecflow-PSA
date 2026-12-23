"""Resúmenes precalculados de cumplimiento, presupuestos y rentabilidad (PENDIENTE 147, 22-12-2026).

Una tabla DERIVADA (`app/models/resumenes_precalculados.py`): la respuesta ya calculada de las pantallas pesadas
(lista, resumen y cuadro de presupuestos, rentabilidad de la cartera e informe de cumplimiento), por empresa, tipo y
parámetros, con `calculado_en`. RLS como el resto: la política por `organization_id` la pone `env.py` en cada
`upgrade`. La migración no rellena nada: la primera apertura calcula en vivo y guarda, y la tarea
`app.worker.resumenes_precalculados_recalcular` crea las de por defecto. Borrarla no pierde datos (se recalcula).

Autónoma (no importa modelos), idempotente y con vuelta atrás (borra la tabla). Tabla nueva y vacía: sin bloqueos.

Revision ID: 385_resumenes_precalculados
Revises: 383_proyectos_del_cliente_con_empresa_y_purga_del_dueno
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "385_resumenes_precalculados"
down_revision = "383_proyectos_del_cliente_con_empresa_y_purga_del_dueno"
branch_labels = None
depends_on = None

_TABLA = "resumenes_precalculados"


def _hay(tabla: str) -> bool:
    return sa.inspect(op.get_bind()).has_table(tabla)


def upgrade() -> None:
    if _hay(_TABLA):
        return
    op.create_table(
        _TABLA,
        sa.Column("organization_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"),
                  nullable=False),
        sa.Column("tipo", sa.String(60), nullable=False),
        sa.Column("clave", sa.String(64), nullable=False),
        sa.Column("parametros", sa.JSON(), nullable=False),
        sa.Column("datos", sa.JSON(), nullable=False),
        sa.Column("tablas", sa.JSON(), nullable=False),
        sa.Column("dia", sa.Date(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("calculado_en", sa.DateTime(timezone=True), nullable=False),
        sa.Column("duracion_ms", sa.Integer(), nullable=True),
        sa.Column("leido_en", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("organization_id", "tipo", "clave"),
    )


def downgrade() -> None:
    if _hay(_TABLA):
        op.drop_table(_TABLA)
