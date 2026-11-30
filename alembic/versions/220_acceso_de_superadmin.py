"""Superadmin con empresa elegida y registro agregado de sus lecturas (30-11-2026).

Docs: docs/seguridad/multitenant.md §5.1 (decisiones B2 y A3 del 29-11-2026).

Dos tablas nuevas (modelo `app/models/acceso_de_superadmin.py`), con
`organization_id` NOT NULL (la RLS la aplica `env.py` tras el `upgrade`) y el único
encabezado por la empresa:

- `accesos_de_superadmin`: la empresa elegida por una sesión de superadmin (motivo,
  caducidad, cierre).
- `lecturas_de_superadmin`: el contador de la franja en curso del registro agregado de
  lecturas; se vacía al volcar cada franja cerrada en la auditoría de la empresa.

Sin datos que migrar. Compatible con SQLite y Postgres. Idempotente: mira antes cada
tabla e índice. Deshacer: borra las dos tablas (lo volcado en `audit_logs` se queda).

Revision ID: 220_acceso_de_superadmin
Revises: 219_catalogo_unico_bi
"""
import logging

import sqlalchemy as sa
from alembic import op

revision = "220_acceso_de_superadmin"
down_revision = "219_catalogo_unico_bi"
branch_labels = None
depends_on = None

logger = logging.getLogger("alembic.220")

_TZ = sa.DateTime(timezone=True)


def _org():
    return sa.Column("organization_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"),
                     nullable=False)


def _usuario():
    return sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)


#: tabla -> (columnas, únicos, columnas con índice `ix_<tabla>_<col>`)
TABLAS = {
    "accesos_de_superadmin": (
        lambda: [
            sa.Column("id", sa.String(36), primary_key=True), _org(), _usuario(),
            sa.Column("user_name", sa.String(255), nullable=True),
            sa.Column("session_key", sa.String(64), nullable=False),
            sa.Column("motivo", sa.String(500), nullable=False),
            sa.Column("minutos", sa.Integer(), nullable=False),
            sa.Column("ip_address", sa.String(45), nullable=True),
            sa.Column("created_at", _TZ, server_default=sa.func.now(), nullable=False),
            sa.Column("expires_at", _TZ, nullable=False),
            sa.Column("closed_at", _TZ, nullable=True),
            sa.Column("cierre", sa.String(20), nullable=True),
        ],
        [],
        ("organization_id", "user_id", "session_key", "expires_at", "closed_at"),
    ),
    "lecturas_de_superadmin": (
        lambda: [
            sa.Column("id", sa.String(36), primary_key=True), _org(), _usuario(),
            sa.Column("user_name", sa.String(255), nullable=True),
            sa.Column("acceso_id", sa.String(36), nullable=True),
            sa.Column("grupo", sa.String(120), nullable=False),
            sa.Column("franja_inicio", _TZ, nullable=False),
            sa.Column("franja_minutos", sa.Integer(), nullable=False),
            sa.Column("recuento", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("primera", _TZ, nullable=True),
            sa.Column("ultima", _TZ, nullable=True),
        ],
        [("uq_lectura_de_superadmin_franja", ("organization_id", "user_id", "grupo", "franja_inicio"))],
        ("organization_id", "user_id", "franja_inicio"),
    ),
}


def _insp():
    return sa.inspect(op.get_bind())


def _indices(tabla: str) -> set:
    return {i["name"] for i in _insp().get_indexes(tabla)}


def upgrade() -> None:
    existentes = set(_insp().get_table_names())
    for tabla, (columnas, unicos, indices) in TABLAS.items():
        if tabla not in existentes:
            op.create_table(tabla, *columnas(), *[sa.UniqueConstraint(*cols, name=n) for n, cols in unicos])
        hechos = _indices(tabla)
        for col in indices:
            nombre = f"ix_{tabla}_{col}"
            if nombre not in hechos:
                op.create_index(nombre, tabla, [col])
    logger.info("220: acceso del superadmin a empresas y registro agregado de lecturas listos")


def downgrade() -> None:
    existentes = set(_insp().get_table_names())
    for tabla, (_, _, indices) in reversed(list(TABLAS.items())):
        if tabla not in existentes:
            continue
        hechos = _indices(tabla)
        for col in indices:
            nombre = f"ix_{tabla}_{col}"
            if nombre in hechos:
                op.drop_index(nombre, table_name=tabla)
        op.drop_table(tabla)
