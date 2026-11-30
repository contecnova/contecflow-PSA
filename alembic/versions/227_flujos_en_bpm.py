"""Flujos de otros editores en el BPM (30-11-2026, docs/BPM.md §12 y docs/propuestas/FLUJOS_EN_BPM.md).

Paso 1 de 2 aprobado por el usuario: TODO flujo definido en un editor del sistema aparece en el BPM
como proceso, siempre sincronizado, sin tocar cómo se ejecuta hoy.

Una tabla nueva, `bpm_flujos_origen`: el vínculo entre una definición de flujo (tipo + id de origen)
y el proceso BPM que la documenta (`bpmn_processes`, `source_kind = 'flujo'`), con la huella de la
definición (sin cambio de huella no hay versión nueva), la versión propia del origen, la persona
responsable y si está activo o archivado.

- `organization_id` NOT NULL y los dos únicos empiezan por la empresa
  (`organization_id, tipo, origen_id` y `organization_id, process_id`). La RLS la aplica `env.py` tras el
  `upgrade` (`app/db/rls.aplicar`), como en el resto de tablas con empresa.
- Sin datos: los procesos los crea la sincronización inicial al arrancar
  (`app/main.py::_sincronizar_catalogo_bpm` → `app/services/bpm/flujos.sincronizar_todas`), idempotente.
- Deshacer: borra la tabla. Los procesos ya creados quedan como procesos normales del BPM (con
  `source_kind = 'flujo'` y sus versiones, que son evidencia); no se borran.

Compatible con SQLite y Postgres. Idempotente: mira antes la tabla y sus índices.

Revision ID: 227_flujos_en_bpm
Revises: 226_fusion_de_conocimiento
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "227_flujos_en_bpm"
down_revision = "226_fusion_de_conocimiento"
branch_labels = None
depends_on = None

TABLA = "bpm_flujos_origen"
_TZ = sa.DateTime(timezone=True)
INDICES = (
    ("uq_bpm_flujos_origen_org_tipo_origen", ["organization_id", "tipo", "origen_id"], True),
    ("uq_bpm_flujos_origen_org_proceso", ["organization_id", "process_id"], True),
    ("ix_bpm_flujos_origen_org_estado", ["organization_id", "estado"], False),
    ("ix_bpm_flujos_origen_organization_id", ["organization_id"], False),
    ("ix_bpm_flujos_origen_process_id", ["process_id"], False),
    ("ix_bpm_flujos_origen_responsable_user_id", ["responsable_user_id"], False),
)


def _insp():
    return sa.inspect(op.get_bind())


def upgrade() -> None:
    if TABLA not in set(_insp().get_table_names()):
        op.create_table(
            TABLA,
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("organization_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"),
                      nullable=False),
            sa.Column("process_id", sa.String(36), sa.ForeignKey("bpmn_processes.id", ondelete="CASCADE"),
                      nullable=False),
            sa.Column("tipo", sa.String(30), nullable=False),
            sa.Column("origen_id", sa.String(64), nullable=False),
            sa.Column("nombre", sa.String(255), nullable=False),
            sa.Column("huella", sa.String(64), nullable=False),
            sa.Column("version_origen", sa.Integer(), nullable=True),
            sa.Column("responsable_user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL"),
                      nullable=True),
            sa.Column("estado", sa.String(12), nullable=False, server_default="activo"),
            sa.Column("archivado_at", _TZ, nullable=True),
            sa.Column("sincronizado_at", _TZ, nullable=True),
            sa.Column("created_at", _TZ, server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", _TZ, nullable=True),
        )
    hay = {i["name"] for i in _insp().get_indexes(TABLA)}
    for nombre, columnas, unico in INDICES:
        if nombre not in hay:
            op.create_index(nombre, TABLA, columnas, unique=unico)


def downgrade() -> None:
    if TABLA in set(_insp().get_table_names()):
        hay = {i["name"] for i in _insp().get_indexes(TABLA)}
        for nombre, _c, _u in INDICES:
            if nombre in hay:
                op.drop_index(nombre, table_name=TABLA)
        op.drop_table(TABLA)
