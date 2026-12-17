"""Facturas rectificativas (PENDIENTE 85, 17-12-2026; docs/FACTURACION_COBROS.md).

Una rectificativa es una factura más (`invoices`), con importes negativos, serie propia y enlace a la que corrige:

- `invoices.rectifica_id`: la factura original (vacío = factura normal).
- `invoices.motivo_rectificacion`: clave del catálogo (`MOTIVOS_DE_RECTIFICACION`).
- `invoices.rectificacion_libera`: al emitirla, las horas e hitos de la original vuelven a estar por facturar.
- `invoices.importe_rectificado`: en la original, lo ya rectificado (positivo).
- `cobros.factura_relacionada_id`: la otra factura de una compensación entre original y rectificativa.

Solo añade columnas. `downgrade` las quita.

Revision ID: 377_facturas_rectificativas
Revises: 376_horas_facturables_en_el_resumen_de_imputaciones
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "377_facturas_rectificativas"
down_revision = "376_horas_facturables_en_el_resumen_de_imputaciones"
branch_labels = None
depends_on = None


#: (tabla, columna) de los enlaces nuevos a `invoices`.
_ENLACES = (("invoices", "rectifica_id"), ("cobros", "factura_relacionada_id"))


def _columnas(tabla: str) -> set:
    return {c["name"] for c in sa.inspect(op.get_bind()).get_columns(tabla)}


def _enlace(tabla: str, columna: str) -> None:
    with op.batch_alter_table(tabla) as lote:
        lote.add_column(sa.Column(columna, sa.String(36), nullable=True))
        lote.create_foreign_key(f"fk_{tabla}_{columna}", "invoices", [columna], ["id"], ondelete="SET NULL")


def _indices() -> None:
    """Los dos índices, aparte y sin bloquear las escrituras. Si una pasada se cortó antes, esta los completa."""
    bind = op.get_bind()
    faltan = [(t, c) for t, c in _ENLACES if f"ix_{t}_{c}" not in {i["name"] for i in sa.inspect(bind).get_indexes(t)}]
    if not faltan:
        return
    if bind.dialect.name == "postgresql":
        with op.get_context().autocommit_block():
            for tabla, columna in faltan:
                op.create_index(f"ix_{tabla}_{columna}", tabla, [columna], postgresql_concurrently=True)
    else:
        for tabla, columna in faltan:
            op.create_index(f"ix_{tabla}_{columna}", tabla, [columna])


def upgrade() -> None:
    hay = _columnas("invoices")
    if "rectifica_id" not in hay:
        _enlace("invoices", "rectifica_id")
    for columna in (sa.Column("motivo_rectificacion", sa.String(40), nullable=True),
                    sa.Column("rectificacion_libera", sa.Boolean(), nullable=False, server_default=sa.false()),
                    sa.Column("importe_rectificado", sa.Numeric(18, 2), nullable=False, server_default="0")):
        if columna.name not in hay:
            op.add_column("invoices", columna)
    if "factura_relacionada_id" not in _columnas("cobros"):
        _enlace("cobros", "factura_relacionada_id")
    _indices()


def downgrade() -> None:
    for tabla, columna in reversed(_ENLACES):
        if columna in _columnas(tabla):
            with op.batch_alter_table(tabla) as lote:
                lote.drop_index(f"ix_{tabla}_{columna}")
                lote.drop_constraint(f"fk_{tabla}_{columna}", type_="foreignkey")
                lote.drop_column(columna)
    for columna in ("importe_rectificado", "rectificacion_libera", "motivo_rectificacion"):
        if columna in _columnas("invoices"):
            op.drop_column("invoices", columna)
