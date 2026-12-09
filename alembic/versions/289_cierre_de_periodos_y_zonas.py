"""Certificar contecflow, operación (PENDIENTE 54, 09-12-2026): cierre de periodos común y zonas y conductos.

Docs: docs/CIERRE_DE_PERIODOS.md y docs/CMDB_ZONAS_Y_CONDUCTOS.md.

- `periodos_cerrados`: meses cerrados por ámbito (imputaciones, gastos, facturas; los ingresos siguen en
  `rev_period_closes`). Única por (empresa, ámbito, año, mes).
- `reaperturas_de_periodo`: peticiones de reapertura con motivo y decisión de otra persona. Única por (empresa, código).
- `cmdb_zonas` y `cmdb_conductos`: zonas y conductos IEC 62443-3-2 con SL objetivo y alcanzado por requisito
  fundamental (JSON). Únicas por (empresa, código).
- `sd_configuration_items.zona_id` (nula, a `cmdb_zonas` con SET NULL).

`organization_id` NOT NULL con clave ajena en cascada (la RLS la aplica `env.py` tras el `upgrade`). No destructiva:
crea tablas y una columna nula. Deshacer real: borra tablas y columna (se pierden los cierres —los meses quedan
abiertos—, las peticiones y las zonas; el rastro sigue en la cadena de auditoría). Compatible con SQLite y
PostgreSQL; autónoma. Idempotente.

Revision ID: 289_cierre_de_periodos_y_zonas
Revises: 300_ticket_a_pr_gitlab_y_repos_grandes
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "289_cierre_de_periodos_y_zonas"
down_revision = "300_ticket_a_pr_gitlab_y_repos_grandes"
branch_labels = None
depends_on = None


def _org():
    return sa.Column("organization_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"),
                     nullable=False)


def _user(nombre: str):
    return sa.Column(nombre, sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)


def _creado():
    return sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False)


def _sl():
    return (sa.Column("sl_objetivo", sa.JSON(), nullable=False), sa.Column("sl_alcanzado", sa.JSON(), nullable=False))


def _tablas() -> dict:
    return {
        "periodos_cerrados": (
            sa.Column("id", sa.String(36), primary_key=True), _org(),
            sa.Column("ambito", sa.String(20), nullable=False),
            sa.Column("anio", sa.Integer(), nullable=False), sa.Column("mes", sa.Integer(), nullable=False),
            _user("cerrado_por_user_id"), sa.Column("notas", sa.Text(), nullable=True), _creado(),
            sa.UniqueConstraint("organization_id", "ambito", "anio", "mes", name="uq_periodos_cerrados"),
        ),
        "reaperturas_de_periodo": (
            sa.Column("id", sa.String(36), primary_key=True), _org(),
            sa.Column("codigo", sa.String(20), nullable=False),
            sa.Column("ambito", sa.String(20), nullable=False),
            sa.Column("anio", sa.Integer(), nullable=False), sa.Column("mes", sa.Integer(), nullable=False),
            sa.Column("motivo", sa.Text(), nullable=False),
            sa.Column("estado", sa.String(20), nullable=False, server_default="pendiente"),
            _user("pedida_por_user_id"),
            sa.Column("solicitud_caduca_el", sa.DateTime(timezone=True), nullable=False),
            _user("decidida_por_user_id"), sa.Column("decidida_el", sa.DateTime(timezone=True), nullable=True),
            sa.Column("comentario", sa.Text(), nullable=True), _creado(),
            sa.UniqueConstraint("organization_id", "codigo", name="uq_reaperturas_de_periodo_codigo"),
        ),
        "cmdb_zonas": (
            sa.Column("id", sa.String(36), primary_key=True), _org(),
            sa.Column("code", sa.String(30), nullable=False), sa.Column("name", sa.String(255), nullable=False),
            sa.Column("descripcion", sa.Text(), nullable=True), *_sl(), _user("responsable_user_id"),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()), _creado(),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=True),
            sa.UniqueConstraint("organization_id", "code", name="uq_cmdb_zonas_code"),
        ),
        "cmdb_conductos": (
            sa.Column("id", sa.String(36), primary_key=True), _org(),
            sa.Column("code", sa.String(30), nullable=False), sa.Column("name", sa.String(255), nullable=False),
            sa.Column("descripcion", sa.Text(), nullable=True),
            sa.Column("zona_origen_id", sa.String(36), sa.ForeignKey("cmdb_zonas.id", ondelete="CASCADE"), nullable=False),
            sa.Column("zona_destino_id", sa.String(36), sa.ForeignKey("cmdb_zonas.id", ondelete="CASCADE"), nullable=False),
            sa.Column("protocolos", sa.String(255), nullable=True),
            sa.Column("cifrado", sa.Boolean(), nullable=False, server_default=sa.false()), *_sl(),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()), _creado(),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=True),
            sa.UniqueConstraint("organization_id", "code", name="uq_cmdb_conductos_code"),
        ),
    }


_INDICES = {
    "periodos_cerrados": ("organization_id",),
    "reaperturas_de_periodo": ("organization_id", "estado"),
    "cmdb_zonas": ("organization_id",),
    "cmdb_conductos": ("organization_id", "zona_origen_id", "zona_destino_id"),
}
_CI = "sd_configuration_items"


def upgrade() -> None:
    bind = op.get_bind()
    existentes = set(sa.inspect(bind).get_table_names())
    for tabla, columnas in _tablas().items():
        if tabla in existentes:
            continue
        op.create_table(tabla, *columnas)
        for col in _INDICES[tabla]:
            op.create_index(f"ix_{tabla}_{col}", tabla, [col])
    if _CI in existentes and "zona_id" not in {c["name"] for c in sa.inspect(bind).get_columns(_CI)}:
        with op.batch_alter_table(_CI) as b:
            b.add_column(sa.Column("zona_id", sa.String(36), nullable=True))
            b.create_foreign_key("fk_sd_configuration_items_zona_id", "cmdb_zonas", ["zona_id"], ["id"],
                                 ondelete="SET NULL")
            b.create_index("ix_sd_configuration_items_zona_id", ["zona_id"])


def downgrade() -> None:
    bind = op.get_bind()
    existentes = set(sa.inspect(bind).get_table_names())
    if _CI in existentes and "zona_id" in {c["name"] for c in sa.inspect(bind).get_columns(_CI)}:
        indices = {i["name"] for i in sa.inspect(bind).get_indexes(_CI)}
        with op.batch_alter_table(_CI) as b:
            if "ix_sd_configuration_items_zona_id" in indices:
                b.drop_index("ix_sd_configuration_items_zona_id")
            # La clave ajena se va con la columna (PostgreSQL la suelta en cascada; SQLite rehace la tabla).
            b.drop_column("zona_id")
    for tabla in reversed(list(_tablas())):
        if tabla in existentes:
            op.drop_table(tabla)
