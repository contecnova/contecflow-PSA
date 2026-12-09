"""Almacenamiento S3 por empresa (PENDIENTE 52, 09-12-2026).

Crea `almacenes_de_empresa` (modo `plataforma`/`propio`, cifrado en reposo y resultado de la última prueba de conexión;
una fila por empresa) y `almacen_migraciones` (traslado de ficheros entre destinos con progreso y cursor, reanudable;
código `MIG-NNNN` único por empresa). Las credenciales del destino propio NO van aquí: el registro cifrado
`integration_credentials` (proveedor `almacen_empresa`). `organization_id` NOT NULL con clave ajena en cascada (la RLS la
aplica `env.py` tras el `upgrade`).

No destructiva: solo crea dos tablas. Deshacer real: las borra (las empresas vuelven a escribir en la plataforma; lo que
ya estuviera en su destino propio sigue allí y hay que migrarlo de vuelta ANTES de deshacer, ver docs/ALMACENAMIENTO.md).
Compatible con SQLite y PostgreSQL; autónoma (no importa servicios ni modelos); idempotente. Cuelga de la 281, la cabeza
al subirla (la 281 y la 284 llegaron a colgar las dos de la 285; así queda una sola cabeza).

Revision ID: 284_almacen_s3_por_empresa
Revises: 281_ia_en_la_pir
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "284_almacen_s3_por_empresa"
down_revision = "281_ia_en_la_pir"
branch_labels = None
depends_on = None


def _empresa():
    return sa.Column("organization_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"),
                     nullable=False)


def _usuario(nombre: str):
    return sa.Column(nombre, sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)


def upgrade() -> None:
    tablas = set(sa.inspect(op.get_bind()).get_table_names())
    if "almacenes_de_empresa" not in tablas:
        op.create_table(
            "almacenes_de_empresa",
            sa.Column("id", sa.String(36), primary_key=True),
            _empresa(),
            sa.Column("modo", sa.String(20), nullable=False, server_default="plataforma"),
            sa.Column("cifrado", sa.String(20), nullable=True),
            sa.Column("verificado_en", sa.DateTime(timezone=True), nullable=True),
            sa.Column("verificacion_ok", sa.Boolean(), nullable=True),
            sa.Column("verificacion_detalle", sa.Text(), nullable=True),
            _usuario("updated_by"),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        )
        op.create_index("ix_almacenes_de_empresa_organization_id", "almacenes_de_empresa", ["organization_id"],
                        unique=True)
    if "almacen_migraciones" not in tablas:
        op.create_table(
            "almacen_migraciones",
            sa.Column("id", sa.String(36), primary_key=True),
            _empresa(),
            sa.Column("codigo", sa.String(20), nullable=False),
            sa.Column("origen", sa.String(20), nullable=False),
            sa.Column("destino", sa.String(20), nullable=False),
            sa.Column("estado", sa.String(20), nullable=False, server_default="pendiente"),
            *[sa.Column(c, sa.Integer(), nullable=False, server_default="0")
              for c in ("total", "copiados", "omitidos", "retenidos", "fallidos")],
            sa.Column("cursor", sa.String(36), nullable=True),
            sa.Column("error", sa.Text(), nullable=True),
            _usuario("creada_por"),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
            sa.Column("terminada_en", sa.DateTime(timezone=True), nullable=True),
            sa.UniqueConstraint("organization_id", "codigo", name="uq_almacen_migraciones_codigo"),
        )
        op.create_index("ix_almacen_migraciones_organization_id", "almacen_migraciones", ["organization_id"])
        op.create_index("ix_almacen_migraciones_estado", "almacen_migraciones", ["estado"])


def downgrade() -> None:
    tablas = set(sa.inspect(op.get_bind()).get_table_names())
    for tabla in ("almacen_migraciones", "almacenes_de_empresa"):
        if tabla in tablas:
            op.drop_table(tabla)
