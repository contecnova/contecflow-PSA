"""Gestor documental F5 (30-11-2026, docs/DOCUMENTOS.md §27): portal, medios y texto por idioma.

1. `conocimiento_preguntas.client_user_id` (FK `client_users`, SET NULL): las preguntas del portal de
   clientes (canal `portal`) son de un usuario del portal, no del personal (`user_id` queda NULL). Sirve
   para el ritmo por cliente, su historial, la valoración y su RGPD.
2. `documentos_transcripciones`: la transcripción propia (STT) de cada versión de vídeo o audio del
   gestor, con su estado visible (`pendiente`, `en_curso`, `hecha`, `sin_proveedor`, `fallida`), proveedor,
   si fue local, idioma, duración, segmentos con segundos (`[{ini, fin, texto}]`), si los tiempos son
   aproximados, intentos y error. `organization_id` NOT NULL (RLS la aplica `env.py`), único (empresa,
   versión). Contiene voz de personas: dato personal (RGPD en `conocimiento/medios.py`).
3. Solo PostgreSQL y fuera del modelo a propósito (como `tsv`): `conocimiento_fragmentos.tsv_idioma`
   (tsvector con la configuración de texto del idioma del fragmento, la rellena el indexado y la salud
   diaria) e índice GIN `ix_conocimiento_fragmentos_tsv_idioma`.

Idempotente, SQLite y Postgres; deshacer quita lo añadido (las transcripciones se pierden: se rehacen).

Revision ID: 228_documentos_f5
Revises: 227_flujos_en_bpm
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "228_documentos_f5"
down_revision = "227_flujos_en_bpm"
branch_labels = None
depends_on = None

TABLA = "documentos_transcripciones"


def _insp():
    return sa.inspect(op.get_bind())


def _tablas() -> set:
    return set(_insp().get_table_names())


def _columnas(tabla: str) -> set:
    return {c["name"] for c in _insp().get_columns(tabla)} if tabla in _tablas() else set()


def _indices(tabla: str) -> set:
    return {i["name"] for i in _insp().get_indexes(tabla)} if tabla in _tablas() else set()


def _es_pg() -> bool:
    return op.get_bind().dialect.name == "postgresql"


def upgrade() -> None:
    if "conocimiento_preguntas" in _tablas() and "client_user_id" not in _columnas("conocimiento_preguntas"):
        with op.batch_alter_table("conocimiento_preguntas") as t:
            t.add_column(sa.Column("client_user_id", sa.String(36), nullable=True))
            if _es_pg():
                t.create_foreign_key("fk_conocimiento_preguntas_client_user", "client_users", ["client_user_id"],
                                     ["id"], ondelete="SET NULL")
    if "ix_conocimiento_preguntas_client_user_id" not in _indices("conocimiento_preguntas"):
        op.create_index("ix_conocimiento_preguntas_client_user_id", "conocimiento_preguntas", ["client_user_id"])

    if TABLA not in _tablas():
        op.create_table(
            TABLA,
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("organization_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"),
                      nullable=False),
            sa.Column("documento_id", sa.String(36), sa.ForeignKey("documents.id", ondelete="CASCADE"), nullable=False),
            sa.Column("version_id", sa.String(36), sa.ForeignKey("document_versions.id", ondelete="CASCADE"),
                      nullable=False),
            sa.Column("estado", sa.String(20), nullable=False, server_default="pendiente"),
            sa.Column("proveedor", sa.String(100), nullable=True),
            sa.Column("local", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("idioma", sa.String(10), nullable=True),
            sa.Column("duracion_s", sa.Float(), nullable=True),
            sa.Column("segmentos", sa.JSON(), nullable=True),
            sa.Column("aproximada", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("intentos", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("error", sa.String(500), nullable=True),
            sa.Column("solicitada_por", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        )
    existentes = _indices(TABLA)
    for nombre, columnas, unico in (
        ("uq_documentos_transcripciones_org_version", ["organization_id", "version_id"], True),
        ("ix_documentos_transcripciones_org_estado", ["organization_id", "estado"], False),
        ("ix_documentos_transcripciones_documento_id", ["documento_id"], False),
        ("ix_documentos_transcripciones_organization_id", ["organization_id"], False),
    ):
        if nombre not in existentes:
            op.create_index(nombre, TABLA, columnas, unique=unico)

    if _es_pg() and "conocimiento_fragmentos" in _tablas():
        op.execute("ALTER TABLE conocimiento_fragmentos ADD COLUMN IF NOT EXISTS tsv_idioma tsvector")
        op.execute("CREATE INDEX IF NOT EXISTS ix_conocimiento_fragmentos_tsv_idioma "
                   "ON conocimiento_fragmentos USING GIN (tsv_idioma)")


def downgrade() -> None:
    if _es_pg() and "conocimiento_fragmentos" in _tablas():
        op.execute("DROP INDEX IF EXISTS ix_conocimiento_fragmentos_tsv_idioma")
        op.execute("ALTER TABLE conocimiento_fragmentos DROP COLUMN IF EXISTS tsv_idioma")
    if TABLA in _tablas():
        op.drop_table(TABLA)
    if "ix_conocimiento_preguntas_client_user_id" in _indices("conocimiento_preguntas"):
        op.drop_index("ix_conocimiento_preguntas_client_user_id", table_name="conocimiento_preguntas")
    if "client_user_id" in _columnas("conocimiento_preguntas"):
        with op.batch_alter_table("conocimiento_preguntas") as t:
            if _es_pg():
                t.drop_constraint("fk_conocimiento_preguntas_client_user", type_="foreignkey")
            t.drop_column("client_user_id")
