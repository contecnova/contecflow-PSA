"""Índices de las peticiones que se pasaban del presupuesto sin más volumen (PENDIENTE 79, 13-12-2026).

Medido con la demo ×10 (`scripts/datos_de_volumen.py`, docs/RENDIMIENTO.md):

- `approval_requests (entity_type, entity_id)`: el estado de la solicitud de una entidad (`fuentes.estado`, el
  detalle de una ausencia, quién la aprueba) se buscaba por tipo e id de la entidad y solo había índice por empresa
  y estado: cada búsqueda recorría las 28 893 solicitudes (4,4 ms; 146 seguidas en la bandeja de ausencias).
- `timesheets (organization_id, week_start, id) WHERE status = 'submitted'` (parcial): «pendientes de revisión»
  son 370 hojas entre 524 960; con la política RLS el planificador recorría `ix_timesheets_week_start` hacia atrás
  descartando 524 590 filas (290 ms). Con el índice parcial, 1,8 ms.

Autónoma (no importa modelos), idempotente y con vuelta atrás (quita los índices). SQLite y PostgreSQL.

Revision ID: 370_indices_bandejas_y_pendientes
Revises: 361_indices_de_rendimiento
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "370_indices_bandejas_y_pendientes"
down_revision = "361_indices_de_rendimiento"
branch_labels = None
depends_on = None

_PENDIENTES = "status = 'submitted'"

#: (nombre, tabla, columnas, condición del índice parcial o None)
_INDICES = (
    ("ix_approval_requests_entity_type_entity_id", "approval_requests", ["entity_type", "entity_id"], None),
    ("ix_timesheets_pendientes", "timesheets", ["organization_id", "week_start", "id"], _PENDIENTES),
)


def _existentes(bind, tabla: str) -> set:
    return {i["name"] for i in sa.inspect(bind).get_indexes(tabla)}


def upgrade() -> None:
    bind = op.get_bind()
    for nombre, tabla, columnas, donde in _INDICES:
        if sa.inspect(bind).has_table(tabla) and nombre not in _existentes(bind, tabla):
            parcial = {"postgresql_where": sa.text(donde), "sqlite_where": sa.text(donde)} if donde else {}
            op.create_index(nombre, tabla, columnas, **parcial)


def downgrade() -> None:
    bind = op.get_bind()
    for nombre, tabla, _, _ in reversed(_INDICES):
        if sa.inspect(bind).has_table(tabla) and nombre in _existentes(bind, tabla):
            op.drop_index(nombre, table_name=tabla)
