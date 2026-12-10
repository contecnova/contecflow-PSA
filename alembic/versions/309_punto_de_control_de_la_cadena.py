"""Punto de control de la cadena de auditoría (PENDIENTE 71, 10-12-2026; docs/DECISIONES.md §11).

Crea `audit_chain_checkpoints`: una fila por empresa con hasta qué fila (`seq`) y con qué huella (`entry_hash`) quedó
verificada ENTERA la cadena `audit_logs` por la verificación completa programada (beat), el resultado de la última
verificación (`ultima_*`) y la firma HMAC de la fila (`firma`, clave `chain_key_id` del llavero). El informe de
cumplimiento verifica solo el tramo posterior. `organization_id` NOT NULL con clave ajena en cascada (la RLS la aplica
`env.py` tras el `upgrade`).

No destructiva: solo crea una tabla. Deshacer real: la borra (el informe vuelve a verificar la cadena entera hasta que
la próxima verificación programada cree los puntos de control). Compatible con SQLite y PostgreSQL; autónoma (no
importa servicios ni modelos); idempotente.

Revision ID: 309_punto_de_control_de_la_cadena
Revises: 308_sso_entra_id_app_y_portal
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "309_punto_de_control_de_la_cadena"
down_revision = "308_sso_entra_id_app_y_portal"
branch_labels = None
depends_on = None

_TABLA = "audit_chain_checkpoints"


def upgrade() -> None:
    if _TABLA in set(sa.inspect(op.get_bind()).get_table_names()):
        return
    op.create_table(
        _TABLA,
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("organization_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"),
                  nullable=False),
        sa.Column("seq", sa.BigInteger(), nullable=True),
        sa.Column("entry_hash", sa.String(64), nullable=True),
        sa.Column("verificado_en", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ultima_en", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ultima_ok", sa.Boolean(), nullable=True),
        sa.Column("ultima_filas", sa.BigInteger(), nullable=True),
        sa.Column("ultima_roturas", sa.Integer(), nullable=True),
        sa.Column("ultima_rotura_seq", sa.BigInteger(), nullable=True),
        sa.Column("chain_key_id", sa.String(16), nullable=True),
        sa.Column("firma", sa.String(64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_audit_chain_checkpoints_organization_id", _TABLA, ["organization_id"], unique=True)


def downgrade() -> None:
    if _TABLA in set(sa.inspect(op.get_bind()).get_table_names()):
        op.drop_table(_TABLA)
