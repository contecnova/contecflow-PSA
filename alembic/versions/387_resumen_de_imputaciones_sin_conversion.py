"""El resumen de imputaciones deja de guardar una conversión de moneda (PENDIENTE 172, 25-12-2026).

El coste de una imputación se guarda ya en la moneda de la empresa (`cost_service.cost_amount`). El resumen lo volvía a
convertir por la moneda de la persona o del proyecto y guardaba el resultado en `coste_convertido`: quien cobra en otra
moneda salía con un coste falso. Se quitan de `resumen_imputaciones_mes` y `resumen_imputaciones_total` esa columna y
las que la acompañaban (`moneda_origen`, `moneda_destino`, `convertido`). `coste`, el que vale, no cambia: no hay que
rehacer nada. Quitar una columna en PostgreSQL no reescribe la tabla. Idempotente.

`downgrade`: vuelve a crearlas y vacía el resumen, que es derivado; el código anterior lo rehace con su conversión.

Revision ID: 387_resumen_de_imputaciones_sin_conversion
Revises: 386_particionar_tablas_grandes
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "387_resumen_de_imputaciones_sin_conversion"
down_revision = "386_particionar_tablas_grandes"
branch_labels = None
depends_on = None

_CON_CIFRAS = ("resumen_imputaciones_mes", "resumen_imputaciones_total")
_ESTADO = "resumen_imputaciones_estado"
_COLUMNAS = ("moneda_origen", "moneda_destino", "coste_convertido", "convertido")


def _columnas(tabla: str) -> set:
    """Las columnas de la tabla (vacío si no existe)."""
    inspector = sa.inspect(op.get_bind())
    return {c["name"] for c in inspector.get_columns(tabla)} if inspector.has_table(tabla) else set()


def _definiciones() -> list:
    return [sa.Column("moneda_origen", sa.String(3), nullable=True),
            sa.Column("moneda_destino", sa.String(3), nullable=True),
            sa.Column("coste_convertido", sa.Numeric(18, 6), nullable=True),
            sa.Column("convertido", sa.Boolean(), nullable=False, server_default="0")]


def upgrade() -> None:
    for tabla in _CON_CIFRAS:
        sobran = [c for c in _COLUMNAS if c in _columnas(tabla)]
        if sobran:
            with op.batch_alter_table(tabla) as lote:
                for columna in sobran:
                    lote.drop_column(columna)


def downgrade() -> None:
    hay = [t for t in (_ESTADO, *reversed(_CON_CIFRAS)) if _columnas(t)]
    for tabla in hay:
        op.execute(sa.table(tabla).delete())
    for tabla in _CON_CIFRAS:
        antes = _columnas(tabla)
        for columna in _definiciones() if antes else []:
            if columna.name not in antes:
                op.add_column(tabla, columna)
