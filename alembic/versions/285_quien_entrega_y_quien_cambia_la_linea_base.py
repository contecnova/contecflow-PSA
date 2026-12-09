"""SoD: quién entregó un entregable y quién cambió por última vez una línea base de software (PENDIENTE 59, 09-12-2026).

Decisión del usuario (09-12-2026, docs/DECISIONES.md): «quien prepara no aprueba» también en entregables y líneas
base. El entregable no guardaba quién lo marcó entregado (`deliverables.delivered_by`), así que el responsable que
lo entregaba podía aceptarlo; la línea base solo guardaba quién la creó y no quién cambió sus reglas
(`sw_baselines.updated_by`), así que quien las cambiaba podía aprobarlas.

No destructiva: solo añade columnas con nulos (las filas existentes quedan sin autor: no se inventa; la regla aplica
desde la próxima entrega o el próximo cambio). Deshacer real: quita las columnas, sus índices y sus FK.
RGPD: guarda el id del usuario (FK `SET NULL`, se vacía al borrar la persona). Número reservado (285) colgado de la cabeza que había al subir (286, PENDIENTE 51) para seguir con una sola cabeza.
Compatible con SQLite (batch) y PostgreSQL; autónoma (no importa la aplicación). Idempotente.

Revision ID: 285_quien_entrega_y_quien_cambia_la_linea_base
Revises: 286_grabacion_de_llamadas_en_el_servidor
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "285_quien_entrega_y_quien_cambia_la_linea_base"
down_revision = "286_grabacion_de_llamadas_en_el_servidor"
branch_labels = None
depends_on = None

#: tabla → (columna, nombre de la FK, nombre del índice)
COLUMNAS = {
    "deliverables": ("delivered_by", "fk_deliverables_delivered_by_users", "ix_deliverables_delivered_by"),
    "sw_baselines": ("updated_by", "fk_sw_baselines_updated_by_users", "ix_sw_baselines_updated_by"),
}


def _existentes(tabla):
    insp = sa.inspect(op.get_bind())
    if tabla not in insp.get_table_names():
        return None, set()
    return {c["name"] for c in insp.get_columns(tabla)}, {i["name"] for i in insp.get_indexes(tabla)}


def upgrade() -> None:
    for tabla, (columna, fk, indice) in COLUMNAS.items():
        columnas, indices = _existentes(tabla)
        if columnas is None:
            continue
        if columna not in columnas:
            with op.batch_alter_table(tabla) as batch:
                batch.add_column(sa.Column(columna, sa.String(36), nullable=True))
                batch.create_foreign_key(fk, "users", [columna], ["id"], ondelete="SET NULL")
        if indice not in indices:
            op.create_index(indice, tabla, [columna])


def downgrade() -> None:
    for tabla, (columna, fk, indice) in COLUMNAS.items():
        columnas, indices = _existentes(tabla)
        if columnas is None or columna not in columnas:
            continue
        if indice in indices:
            op.drop_index(indice, table_name=tabla)
        with op.batch_alter_table(tabla) as batch:
            batch.drop_constraint(fk, type_="foreignkey")
            batch.drop_column(columna)
