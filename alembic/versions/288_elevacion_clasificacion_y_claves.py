"""Certificar contecflow, seguridad (PENDIENTE 54, 09-12-2026): elevación temporal, clasificación y claves.

Docs: docs/seguridad/elevacion_temporal.md, docs/seguridad/clasificacion_de_la_informacion.md y
docs/seguridad/cifrado_en_reposo.md.

- `pam_elevaciones`: peticiones de elevación temporal (JIT) con motivo, aprobación de otra persona, ventana y
  caducidad. Única por (empresa, código).
- `niveles_de_clasificacion`: catálogo de niveles de la empresa encima de D6 (base, exportable, prototipo).
  Única por (empresa, clave).
- `claves_de_cifrado`: claves de datos (DEK) envueltas por el KMS de la empresa, por versión. Única por
  (empresa, versión).
- `projects.clasificacion` y `sd_tickets.clasificacion` (nulas: el nivel por defecto de la empresa).

`organization_id` NOT NULL con clave ajena en cascada en las tres tablas (la RLS la aplica `env.py` tras el
`upgrade`). No destructiva: crea tablas y añade dos columnas nulas. Deshacer real: borra las tablas y las columnas
(se pierden las elevaciones —su rastro sigue en la cadena de auditoría—, el catálogo y las claves envueltas: lo
cifrado con ellas deja de poder leerse, por eso el informe de cifrado avisa antes de bajar). Compatible con SQLite y
PostgreSQL; autónoma (no importa la aplicación). Idempotente.

Revision ID: 288_elevacion_clasificacion_y_claves
Revises: 287_indice_de_auditoria_por_recurso
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "288_elevacion_clasificacion_y_claves"
down_revision = "287_indice_de_auditoria_por_recurso"
branch_labels = None
depends_on = None


def _org():
    return sa.Column("organization_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"),
                     nullable=False)


def _user(nombre: str, nula: bool = True, borrar: str = "SET NULL"):
    return sa.Column(nombre, sa.String(36), sa.ForeignKey("users.id", ondelete=borrar), nullable=nula)


def _tablas() -> dict:
    return {
        "pam_elevaciones": (
            sa.Column("id", sa.String(36), primary_key=True), _org(),
            sa.Column("codigo", sa.String(20), nullable=False),
            _user("user_id", nula=False, borrar="CASCADE"),
            sa.Column("capacidades", sa.JSON(), nullable=False),
            sa.Column("motivo", sa.Text(), nullable=False),
            sa.Column("minutos", sa.Integer(), nullable=False),
            sa.Column("estado", sa.String(20), nullable=False, server_default="pendiente"),
            sa.Column("solicitud_caduca_el", sa.DateTime(timezone=True), nullable=False),
            _user("decidida_por_user_id"),
            sa.Column("decidida_el", sa.DateTime(timezone=True), nullable=True),
            sa.Column("comentario", sa.Text(), nullable=True),
            sa.Column("empieza_el", sa.DateTime(timezone=True), nullable=True),
            sa.Column("caduca_el", sa.DateTime(timezone=True), nullable=True),
            _user("terminada_por_user_id"),
            sa.Column("terminada_el", sa.DateTime(timezone=True), nullable=True),
            sa.Column("motivo_fin", sa.Text(), nullable=True),
            sa.Column("usos", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=True),
            sa.UniqueConstraint("organization_id", "codigo", name="uq_pam_elevaciones_codigo"),
        ),
        "niveles_de_clasificacion": (
            sa.Column("id", sa.String(36), primary_key=True), _org(),
            sa.Column("clave", sa.String(20), nullable=False),
            sa.Column("nombre", sa.String(80), nullable=True),
            sa.Column("descripcion", sa.Text(), nullable=True),
            sa.Column("base", sa.String(20), nullable=False),
            sa.Column("orden", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("color", sa.String(20), nullable=True),
            sa.Column("exportable", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("prototipo", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("activo", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=True),
            sa.UniqueConstraint("organization_id", "clave", name="uq_niveles_de_clasificacion_clave"),
        ),
        "claves_de_cifrado": (
            sa.Column("id", sa.String(36), primary_key=True), _org(),
            sa.Column("version", sa.Integer(), nullable=False),
            sa.Column("proveedor", sa.String(20), nullable=False),
            sa.Column("referencia", sa.String(500), nullable=True),
            sa.Column("dek_envuelta", sa.Text(), nullable=False),
            sa.Column("huella", sa.String(64), nullable=False),
            sa.Column("estado", sa.String(20), nullable=False, server_default="activa"),
            _user("creada_por_user_id"),
            sa.Column("retirada_el", sa.DateTime(timezone=True), nullable=True),
            sa.Column("comprobada_el", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.UniqueConstraint("organization_id", "version", name="uq_claves_de_cifrado_version"),
        ),
    }


_INDICES = {
    "pam_elevaciones": ("organization_id", "user_id", "estado", "caduca_el"),
    "niveles_de_clasificacion": ("organization_id",),
    "claves_de_cifrado": ("organization_id", "estado"),
}
_COLUMNAS = ("projects", "sd_tickets")


def upgrade() -> None:
    bind = op.get_bind()
    existentes = set(sa.inspect(bind).get_table_names())
    for tabla, columnas in _tablas().items():
        if tabla in existentes:
            continue
        op.create_table(tabla, *columnas)
        for col in _INDICES[tabla]:
            op.create_index(f"ix_{tabla}_{col}", tabla, [col])
    for tabla in _COLUMNAS:
        if tabla in existentes and "clasificacion" not in {c["name"] for c in sa.inspect(bind).get_columns(tabla)}:
            with op.batch_alter_table(tabla) as b:
                b.add_column(sa.Column("clasificacion", sa.String(20), nullable=True))


def downgrade() -> None:
    bind = op.get_bind()
    existentes = set(sa.inspect(bind).get_table_names())
    for tabla in _COLUMNAS:
        if tabla in existentes and "clasificacion" in {c["name"] for c in sa.inspect(bind).get_columns(tabla)}:
            with op.batch_alter_table(tabla) as b:
                b.drop_column("clasificacion")
    for tabla in reversed(list(_tablas())):
        if tabla in existentes:
            op.drop_table(tabla)
