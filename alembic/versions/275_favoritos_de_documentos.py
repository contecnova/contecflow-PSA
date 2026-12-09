"""Favoritos de documentos (PENDIENTE 40, 09-12-2026).

Crea `documentos_favoritos` (empresa, documento, persona, fecha), única por (empresa, persona, documento). Es una
preferencia personal: se borra en cascada con el documento, con la persona y con la empresa; la copia y la supresión
RGPD la encuentran por `user_id`. `organization_id` NOT NULL con clave ajena en cascada (la RLS la aplica `env.py` tras
el `upgrade`).

No destructiva: solo crea una tabla. Deshacer real: borra la tabla (y con ella los favoritos marcados). Compatible con
SQLite y PostgreSQL; autónoma (cuelga de la 277, la cabeza que había al subirla: una sola cabeza) (no importa los servicios ni los modelos de la aplicación). Idempotente.

Revision ID: 275_favoritos_de_documentos
Revises: 277_conectores_sin_codigo_fuera_del_catalogo
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "275_favoritos_de_documentos"
down_revision = "277_conectores_sin_codigo_fuera_del_catalogo"
branch_labels = None
depends_on = None

TABLA = "documentos_favoritos"


def upgrade() -> None:
    bind = op.get_bind()
    if TABLA in sa.inspect(bind).get_table_names():
        return
    op.create_table(
        TABLA,
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("organization_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"),
                  nullable=False),
        sa.Column("documento_id", sa.String(36), sa.ForeignKey("documents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("organization_id", "user_id", "documento_id", name="uq_documentos_favoritos"),
    )
    op.create_index(f"ix_{TABLA}_organization_id", TABLA, ["organization_id"])
    op.create_index(f"ix_{TABLA}_documento_id", TABLA, ["documento_id"])
    op.create_index(f"ix_{TABLA}_user_id", TABLA, ["user_id"])


def downgrade() -> None:
    bind = op.get_bind()
    if TABLA in sa.inspect(bind).get_table_names():
        op.drop_table(TABLA)
