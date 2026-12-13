"""Índices de rendimiento con la demo de 10 años (PENDIENTE 78, 13-12-2026).

Medido con la demo (28.893 solicitudes de aprobación, 1.108 pendientes):

- `approval_requests (organization_id, status)`: la bandeja «pendientes de mí» y su contador
  (`/approvals/requests/pending-my-action[/count]`, en cada pantalla) filtran por empresa y estado; sin índice
  era un recorrido secuencial de la tabla entera (66 ms; con el índice, 1-2 ms).
- `sd_tickets (organization_id, created_at)`: la lista del Service Desk ordena por fecha y pide 50; sin índice,
  PostgreSQL unía los 13.753 tickets con sus siete tablas antes de ordenar (310 ms; con el índice, 3,6 ms).

Autónoma (no importa modelos), idempotente y con vuelta atrás (quita los índices). SQLite y PostgreSQL.

Revision ID: 361_indices_de_rendimiento
Revises: 360_indices_de_rendimiento_demo_10_anos
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "361_indices_de_rendimiento"
down_revision = "360_indices_de_rendimiento_demo_10_anos"
branch_labels = None
depends_on = None

#: (nombre, tabla, columnas)
_INDICES = (
    ("ix_approval_requests_organization_id_status", "approval_requests", ["organization_id", "status"]),
    ("ix_sd_tickets_organization_id_created_at", "sd_tickets", ["organization_id", "created_at"]),
)


def _existentes(bind, tabla: str) -> set:
    return {i["name"] for i in sa.inspect(bind).get_indexes(tabla)}


def upgrade() -> None:
    bind = op.get_bind()
    for nombre, tabla, columnas in _INDICES:
        if sa.inspect(bind).has_table(tabla) and nombre not in _existentes(bind, tabla):
            op.create_index(nombre, tabla, columnas)


def downgrade() -> None:
    bind = op.get_bind()
    for nombre, tabla, _ in reversed(_INDICES):
        if sa.inspect(bind).has_table(tabla) and nombre in _existentes(bind, tabla):
            op.drop_index(nombre, table_name=tabla)
