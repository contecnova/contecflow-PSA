"""IA que propone respuestas en la PIR: interruptor por empresa (PENDIENTE 49, 09-12-2026; docs/PIR.md §11).

Añade `pir_configuracion.ia_activada` (booleano, falso por defecto y en las filas que ya existen): la empresa decide
si en sus PIR se puede pedir a la IA que proponga respuestas. Apagada, como la IA de Auditorías
(`aud_configuracion.ia_activada`, D11): nada cambia hasta que una persona con `pir.administrar` la enciende.

No destructiva. Deshacer real: quita la columna (se pierde solo el interruptor; las propuestas y lo aceptado siguen en
la cadena de auditoría). RGPD: sin datos personales. Compatible con SQLite (batch) y PostgreSQL; autónoma (no importa
la aplicación). Idempotente.

Revision ID: 281_ia_en_la_pir
Revises: 285_quien_entrega_y_quien_cambia_la_linea_base
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "281_ia_en_la_pir"
down_revision = "285_quien_entrega_y_quien_cambia_la_linea_base"
branch_labels = None
depends_on = None

TABLA = "pir_configuracion"
COLUMNA = "ia_activada"


def _columnas(bind) -> set[str]:
    inspector = sa.inspect(bind)
    if TABLA not in inspector.get_table_names():
        return set()
    return {c["name"] for c in inspector.get_columns(TABLA)}


def upgrade() -> None:
    columnas = _columnas(op.get_bind())
    if not columnas or COLUMNA in columnas:
        return
    with op.batch_alter_table(TABLA) as tabla:
        tabla.add_column(sa.Column(COLUMNA, sa.Boolean(), nullable=False, server_default=sa.false()))


def downgrade() -> None:
    if COLUMNA in _columnas(op.get_bind()):
        with op.batch_alter_table(TABLA) as tabla:
            tabla.drop_column(COLUMNA)
