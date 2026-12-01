"""Citas de NexusAssist guardadas en el mensaje (30-11-2026, docs/DOCUMENTOS.md §27.4.1).

Columna nueva `ai_messages.citas` (texto JSON, nula): las citas `[n]` del índice común que usa una
respuesta del asistente. Hasta ahora solo llegaban en vivo; al recuperar una conversación del
historial no salían. Se guardan SIN el extracto (minimización: el enlace abre lo citado con los
permisos de ese momento). Los mensajes anteriores quedan sin citas (no se pueden reconstruir).

Nada de los servicios de la aplicación (migración autónoma). Se mira con `inspect` antes de tocar (una base subida
desde cero puede no tener la tabla). Compatible con SQLite y PostgreSQL. Idempotente.

Revision ID: 233_citas_de_nexusassist
Revises: 232_duplicados_dudosos
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "233_citas_de_nexusassist"
down_revision = "232_duplicados_dudosos"
branch_labels = None
depends_on = None

TABLA = "ai_messages"
COLUMNA = "citas"


def _columnas() -> set:
    inspector = sa.inspect(op.get_bind())
    if TABLA not in inspector.get_table_names():
        return set()
    return {c["name"] for c in inspector.get_columns(TABLA)}


def upgrade() -> None:
    columnas = _columnas()
    if columnas and COLUMNA not in columnas:
        op.add_column(TABLA, sa.Column(COLUMNA, sa.Text(), nullable=True))


def downgrade() -> None:
    if COLUMNA in _columnas():
        with op.batch_alter_table(TABLA) as tabla:
            tabla.drop_column(COLUMNA)
