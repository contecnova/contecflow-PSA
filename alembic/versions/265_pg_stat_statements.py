"""Extensión pg_stat_statements para vigilar las consultas lentas o repetidas (04-12-2026).

PENDIENTE 13. Con `shared_preload_libraries=pg_stat_statements` (lo pone docker-compose.yml) PostgreSQL guarda
estadísticas por consulta; la vista existe en cada base donde se crea la extensión. La leen el exportador de
Prometheus (panel de Grafana · Plataforma) y `make consultas-lentas` (`scripts/consultas_lentas.py`).

Tolerante: sin permisos para crear extensiones (PostgreSQL gestionado sin superusuario) o sin el paquete, avisa y
sigue; nada de la aplicación depende de ella. En SQLite no hace nada. Idempotente.

Revision ID: 265_pg_stat_statements
Revises: 264_proveedor_de_ia_texto
"""
from __future__ import annotations

from alembic import op

revision = "265_pg_stat_statements"
down_revision = "264_proveedor_de_ia_texto"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if op.get_bind().dialect.name != "postgresql":
        return
    op.execute("""
        DO $$ BEGIN
            CREATE EXTENSION IF NOT EXISTS pg_stat_statements;
        EXCEPTION WHEN OTHERS THEN
            RAISE NOTICE 'pg_stat_statements no disponible (%): sin estadísticas por consulta', SQLERRM;
        END $$
    """)


def downgrade() -> None:
    if op.get_bind().dialect.name != "postgresql":
        return
    op.execute("DROP EXTENSION IF EXISTS pg_stat_statements")
