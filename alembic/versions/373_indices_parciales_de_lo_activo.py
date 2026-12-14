"""Índices parciales sobre lo activo (PENDIENTE 79, pieza 4 de docs/propuestas/ESCALA_20_ANIOS.md, 14-12-2026).

Caliente y frío: lo que se consulta a diario es lo abierto, y lo cerrado crece cada año. Estos índices solo guardan
lo abierto, así que su tamaño no depende de los años de historia (medido en docs/RENDIMIENTO.md, «Caliente y frío»):

- `notifications (user_id) WHERE is_read = false AND is_active = true`: la campana (`unread-count`, en cada pantalla)
  y «sin leer». Antes, `ix_notifications_user_id` y descartar todos los leídos de la persona.
- `sd_tickets (assigned_to_user_id) WHERE status NOT IN ('resolved', 'closed', 'cancelled')`: la cola de cada agente.
  Antes, sus 1 169 cerrados recorridos para quedarse con 4 (demo, el agente con más tickets).
- `tasks (assignee_id) WHERE status NOT IN ('done', 'cancelled')`: las abiertas de una persona (Mi trabajo, carga,
  sprints). Antes, 1 120 terminadas descartadas para quedarse con 35.

En PostgreSQL se crean con `CONCURRENTLY` (sin bloquear escrituras; fuera de la transacción). Autónoma (no importa
modelos), idempotente y con vuelta atrás (quita los índices). SQLite y PostgreSQL.

Revision ID: 373_indices_parciales_de_lo_activo
Revises: 372_particionado_por_tiempo
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "373_indices_parciales_de_lo_activo"
down_revision = "372_particionado_por_tiempo"
branch_labels = None
depends_on = None

#: (nombre, tabla, columnas, condición en PostgreSQL, condición en SQLite)
_INDICES = (
    ("ix_notifications_sin_leer", "notifications", ["user_id"],
     "is_read = false AND is_active = true", "is_read = 0 AND is_active = 1"),
    ("ix_sd_tickets_abiertos_por_agente", "sd_tickets", ["assigned_to_user_id"],
     "status NOT IN ('resolved', 'closed', 'cancelled')", "status NOT IN ('resolved', 'closed', 'cancelled')"),
    ("ix_tareas_abiertas_por_persona", "tasks", ["assignee_id"],
     "status NOT IN ('done', 'cancelled')", "status NOT IN ('done', 'cancelled')"),
)


def _existentes(bind, tabla: str) -> set:
    return {i["name"] for i in sa.inspect(bind).get_indexes(tabla)}


def _pendientes(bind) -> list:
    return [i for i in _INDICES if sa.inspect(bind).has_table(i[1]) and i[0] not in _existentes(bind, i[1])]


def upgrade() -> None:
    bind = op.get_bind()
    pendientes = _pendientes(bind)
    if not pendientes:
        return
    if bind.dialect.name == "postgresql":
        with op.get_context().autocommit_block():  # CONCURRENTLY: sin bloquear las escrituras mientras se crea
            for nombre, tabla, columnas, donde, _ in pendientes:
                op.create_index(nombre, tabla, columnas, postgresql_where=sa.text(donde), postgresql_concurrently=True)
    else:
        for nombre, tabla, columnas, _, donde in pendientes:
            op.create_index(nombre, tabla, columnas, sqlite_where=sa.text(donde))


def downgrade() -> None:
    bind = op.get_bind()
    for nombre, tabla, _, _, _ in reversed(_INDICES):
        if sa.inspect(bind).has_table(tabla) and nombre in _existentes(bind, tabla):
            op.drop_index(nombre, table_name=tabla)
