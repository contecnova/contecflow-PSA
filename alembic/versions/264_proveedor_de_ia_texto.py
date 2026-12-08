"""El tipo de proveedor de IA pasa de enumerado fijo a texto (04-12-2026).

PENDIENTE 8 (IA agnóstica en toda la plataforma). `ai_providers.provider` era un enumerado de PostgreSQL con 8
valores (`aiprovidertype`): añadir Together, OpenRouter, xAI, Cohere, Qwen, un servidor local compatible con
OpenAI… exigía una migración por proveedor. Ahora es `VARCHAR(40)` y lo valida el catálogo de la aplicación
(`_proveedores` de `app/core/ai_models.json`).

No destructiva: los valores se conservan tal cual (`USING provider::text`). En SQLite la columna ya es texto.
Deshacer real: vuelve al enumerado; falla (y no cambia nada) si hay filas con proveedores que el enumerado no tiene.

Compatible con SQLite y PostgreSQL; autónoma (no importa los servicios ni los modelos de la aplicación).
Idempotente.

Revision ID: 264_proveedor_de_ia_texto
Revises: 263_rgpd_registro_unico_y_limitacion
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "264_proveedor_de_ia_texto"
down_revision = "263_rgpd_registro_unico_y_limitacion"
branch_labels = None
depends_on = None

VALORES_ANTIGUOS = ("anthropic", "openai", "gemini", "deepseek", "ollama", "groq", "mistral", "azure")


def _udt(bind):
    fila = bind.execute(sa.text(
        "SELECT udt_name FROM information_schema.columns WHERE table_name = 'ai_providers' "
        "AND column_name = 'provider'")).first()
    return fila[0] if fila else None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql" or "ai_providers" not in sa.inspect(bind).get_table_names():
        return
    udt = _udt(bind)
    if udt and udt not in ("varchar", "text"):
        op.execute('ALTER TABLE ai_providers ALTER COLUMN provider TYPE VARCHAR(40) USING provider::text')


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql" or "ai_providers" not in sa.inspect(bind).get_table_names():
        return
    if _udt(bind) in ("varchar", "text"):
        valores = ", ".join(f"'{v}'" for v in VALORES_ANTIGUOS)
        op.execute(f"DO $$ BEGIN IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'aiprovidertype') THEN "  # noqa: S608  valores fijos de este fichero
                   f"CREATE TYPE aiprovidertype AS ENUM ({valores}); END IF; END $$")
        op.execute("ALTER TABLE ai_providers ALTER COLUMN provider TYPE aiprovidertype USING provider::aiprovidertype")
