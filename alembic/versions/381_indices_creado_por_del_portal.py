"""Índices de `creado_por` en las claves de API y las integraciones del portal (PENDIENTE 99).

El modelo (`app/models/portal_autoservicio.py`, `_usuario_del_portal`) declara `index=True` en
`portal_api_claves.creado_por` y `portal_integraciones.creado_por` desde el 13-12-2026, pero la migración 340
no los creaba: la paridad Alembic ↔ modelos en PostgreSQL (`tests/test_alembic_schema_parity.py`) daba
2 diferencias reales. Se crean si faltan (idempotente) y se quitan al bajar.

SQLite y PostgreSQL; autónoma (no importa la aplicación). No escribe en `audit_logs`.

Revision ID: 381_indices_creado_por_del_portal
Revises: 380_logotipo_de_empresa
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "381_indices_creado_por_del_portal"
down_revision = "380_logotipo_de_empresa"
branch_labels = None
depends_on = None

_TABLAS = ("portal_api_claves", "portal_integraciones")


def _indices(bind, tabla: str) -> set:
    return {i["name"] for i in sa.inspect(bind).get_indexes(tabla)}


def upgrade() -> None:
    bind = op.get_bind()
    existentes = set(sa.inspect(bind).get_table_names())
    for tabla in _TABLAS:
        nombre = f"ix_{tabla}_creado_por"
        if tabla in existentes and nombre not in _indices(bind, tabla):
            op.create_index(nombre, tabla, ["creado_por"])


def downgrade() -> None:
    bind = op.get_bind()
    existentes = set(sa.inspect(bind).get_table_names())
    for tabla in _TABLAS:
        nombre = f"ix_{tabla}_creado_por"
        if tabla in existentes and nombre in _indices(bind, tabla):
            op.drop_index(nombre, table_name=tabla)
