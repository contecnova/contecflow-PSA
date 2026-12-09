"""Retirar `sd_workflow_blueprint_versions.rules_json` (PENDIENTE 55 [A3], 09-12-2026).

La columna guardaba una «compilación declarativa» del grafo para un motor que nunca llegó: el motor de
flujos (`app/services/service_desk/workflow_engine.py`) ejecuta `graph_json` y nadie leía `rules_json`
(medido: 0 lectores en `app/` y `frontend/src/`; la API la devolvía como `rules` y el frontend no la usaba).

No toca datos de negocio: `graph_json` es la fuente única. Deshacer real: vuelve a crear la columna nula (los
valores derivados no se recuperan; se podían recalcular del grafo y nadie los usaba). Compatible con SQLite
(modo lote) y PostgreSQL. Idempotente.

Revision ID: 306_retirar_rules_json_del_disenador
Revises: 304_tipos_de_aviso_que_faltaban
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "306_retirar_rules_json_del_disenador"
down_revision = "304_tipos_de_aviso_que_faltaban"
branch_labels = None
depends_on = None

TABLA = "sd_workflow_blueprint_versions"
COLUMNA = "rules_json"


def _columnas() -> set[str]:
    return {c["name"] for c in sa.inspect(op.get_bind()).get_columns(TABLA)}


def upgrade() -> None:
    if COLUMNA in _columnas():
        with op.batch_alter_table(TABLA) as lote:
            lote.drop_column(COLUMNA)


def downgrade() -> None:
    if COLUMNA not in _columnas():
        with op.batch_alter_table(TABLA) as lote:
            lote.add_column(sa.Column(COLUMNA, sa.Text(), nullable=True))
