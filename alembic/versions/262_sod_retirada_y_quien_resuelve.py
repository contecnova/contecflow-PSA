"""SoD: las reglas se retiran (no se borran) y la infracción guarda quién la resolvió (04-12-2026).

PENDIENTE 6. Borrar una regla SoD la borraba de verdad: se perdía qué se vigilaba y por qué, y con
infracciones registradas el borrado chocaba con su FK `RESTRICT`. Ahora se retira (`retired_at`,
`retired_by`) y deja de evaluarse. Una infracción resuelta no decía quién la resolvió (`resolved_by`).

No destructiva: solo añade columnas con nulos. Deshacer real: quita las columnas (las reglas retiradas
vuelven a verse como inactivas porque al retirar también se pone `is_active = false`).

Compatible con SQLite y PostgreSQL; autónoma (no importa los servicios ni los modelos de la aplicación).
Idempotente.

Revision ID: 262_sod_retirada_y_quien_resuelve
Revises: 261_version_de_marcos_mas_larga
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "262_sod_retirada_y_quien_resuelve"
down_revision = "261_version_de_marcos_mas_larga"
branch_labels = None
depends_on = None

COLUMNAS = {
    "grc_sod_rules": (("retired_at", lambda: sa.DateTime(timezone=True), None),
                      ("retired_by", lambda: sa.String(36), "fk_grc_sod_rules_retired_by_users")),
    "grc_sod_violations": (("resolved_by", lambda: sa.String(36), "fk_grc_sod_violations_resolved_by_users"),),
}


def _existentes(tabla):
    insp = sa.inspect(op.get_bind())
    if tabla not in insp.get_table_names():
        return None
    return {c["name"] for c in insp.get_columns(tabla)}


def upgrade() -> None:
    for tabla, columnas in COLUMNAS.items():
        ya = _existentes(tabla)
        if ya is None:
            continue
        faltan = [c for c in columnas if c[0] not in ya]
        if not faltan:
            continue
        with op.batch_alter_table(tabla) as batch:
            for nombre, tipo, fk in faltan:
                batch.add_column(sa.Column(nombre, tipo(), nullable=True))
                if fk:
                    batch.create_foreign_key(fk, "users", [nombre], ["id"], ondelete="SET NULL")


def downgrade() -> None:
    for tabla, columnas in COLUMNAS.items():
        ya = _existentes(tabla)
        if ya is None:
            continue
        quitar = [c for c in columnas if c[0] in ya]
        if not quitar:
            continue
        with op.batch_alter_table(tabla) as batch:
            for nombre, _tipo, fk in quitar:
                if fk:
                    batch.drop_constraint(fk, type_="foreignkey")
                batch.drop_column(nombre)
