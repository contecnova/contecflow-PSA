"""Índice de `audit_logs` por empresa, recurso y fecha (PENDIENTE 60, caso 10, 09-12-2026).

Docs: docs/propuestas/RENDIMIENTO.md («Resultado del punto 60»). Medido con datos de volumen (105 000 filas de
auditoría de tres empresas intercaladas por fecha, `scripts/datos_de_volumen.py`) en PostgreSQL 16: las lecturas
por recurso de una empresa (registro filtrado, historiales, decisiones ABAC, guardarraíles de IA, gobierno BI)
cruzaban dos índices de una columna y descartaban filas: el recuento por recurso 5,1 → 0,4 ms (solo índice) y la
página filtrada 4,8 → 0,6 ms (31 441 filas descartadas → 0). `(organization_id, created_at)` se probó y el
planificador no lo usa con estos datos: no se crea.

No destructiva: solo crea un índice (sin datos personales nuevos). Deshacer: lo borra. SQLite y PostgreSQL;
autónoma e idempotente.

Revision ID: 287_indice_de_auditoria_por_recurso
Revises: 284_almacen_s3_por_empresa
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "287_indice_de_auditoria_por_recurso"
down_revision = "284_almacen_s3_por_empresa"
branch_labels = None
depends_on = None

TABLA = "audit_logs"
INDICE = "ix_audit_logs_org_resource_created"


def _existe(bind) -> bool:
    return any(i["name"] == INDICE for i in sa.inspect(bind).get_indexes(TABLA))


def upgrade() -> None:
    if not _existe(op.get_bind()):
        op.create_index(INDICE, TABLA, ["organization_id", "resource", "created_at"])


def downgrade() -> None:
    if _existe(op.get_bind()):
        op.drop_index(INDICE, table_name=TABLA)
