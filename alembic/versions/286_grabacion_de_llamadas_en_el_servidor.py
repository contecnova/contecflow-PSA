"""Grabación y transcripción en el servidor de las llamadas del portal (PENDIENTE 51, 09-12-2026).

Docs: docs/portal/CHAT_DEL_PORTAL.md §12.1. Crea `portal_call_server_recordings`: una fila por ronda con el
consentimiento de todos que se grabó con el egress de LiveKit de la empresa (sala, id del egress, estado, motivo de
parada, documento del gestor con el audio y con la transcripción, estado y proveedor de la transcripción). El audio y
la transcripción son documentos del gestor del módulo `grabacion_portal` (clasificación, retención y bloqueo legal
por su tipo); la fila solo guarda ids y estados (sin datos personales propios: la persona está en los
consentimientos). `organization_id` NOT NULL con clave ajena en cascada (la RLS la aplica `env.py` tras el
`upgrade`); únicas por (empresa, egress) y por (empresa, canal, llamada, ronda).

No destructiva: solo crea una tabla. Deshacer real: borra la tabla (los documentos del gestor quedan; su ficha
dueña ya no existe y los recoge `documentos-purgar-adjuntos-huerfanos`, salvo bloqueo legal). Compatible con SQLite
y PostgreSQL; autónoma (no importa la aplicación). Idempotente.

Revision ID: 286_grabacion_de_llamadas_en_el_servidor
Revises: 282_analisis_del_indice
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "286_grabacion_de_llamadas_en_el_servidor"
down_revision = "282_analisis_del_indice"
branch_labels = None
depends_on = None

TABLA = "portal_call_server_recordings"


def upgrade() -> None:
    bind = op.get_bind()
    if TABLA in sa.inspect(bind).get_table_names():
        return
    op.create_table(
        TABLA,
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("organization_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"),
                  nullable=False),
        sa.Column("channel", sa.String(20), nullable=False),
        sa.Column("call_id", sa.String(36), nullable=False),
        sa.Column("conversation_id", sa.String(36), nullable=False),
        sa.Column("round", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("room", sa.String(160), nullable=False),
        sa.Column("egress_id", sa.String(120), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="starting"),
        sa.Column("error_code", sa.String(80), nullable=True),
        sa.Column("purpose", sa.String(30), nullable=False, server_default="recording"),
        sa.Column("requested_by_user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL"),
                  nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("stop_requested_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("stop_reason", sa.String(40), nullable=True),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("recording_document_id", sa.String(36), sa.ForeignKey("documents.id", ondelete="SET NULL"),
                  nullable=True),
        sa.Column("transcript_status", sa.String(20), nullable=False, server_default="none"),
        sa.Column("transcript_document_id", sa.String(36), sa.ForeignKey("documents.id", ondelete="SET NULL"),
                  nullable=True),
        sa.Column("transcript_provider", sa.String(100), nullable=True),
        sa.Column("transcript_local", sa.Boolean(), nullable=True),
        sa.Column("transcript_attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=True),
        sa.UniqueConstraint("organization_id", "egress_id", name="uq_portal_call_server_rec_egress"),
        sa.UniqueConstraint("organization_id", "channel", "call_id", "round", name="uq_portal_call_server_rec_round"),
    )
    op.create_index(f"ix_{TABLA}_organization_id", TABLA, ["organization_id"])
    op.create_index(f"ix_{TABLA}_call_id", TABLA, ["call_id"])
    op.create_index(f"ix_{TABLA}_status", TABLA, ["status"])
    op.create_index(f"ix_{TABLA}_ended_at", TABLA, ["ended_at"])
    op.create_index(f"ix_{TABLA}_created_at", TABLA, ["created_at"])


def downgrade() -> None:
    bind = op.get_bind()
    if TABLA in sa.inspect(bind).get_table_names():
        op.drop_table(TABLA)
