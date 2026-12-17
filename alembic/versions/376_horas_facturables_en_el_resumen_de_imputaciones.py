"""Horas facturables y sin tarifa en el resumen de imputaciones (PENDIENTE 87, 17-12-2026).

`resumen_imputaciones_mes` y `resumen_imputaciones_total` ganan dos columnas, las dos de imputaciones activas:

- `horas_facturables`: las de `is_billable`. Sin ella, rentabilidad, margen y clientes internos volvían a sumar toda la
  historia de imputaciones en cada apertura solo para separar lo no facturable.
- `horas_sin_tarifa`: las que no tienen ni coste ni tarifa en su foto. Un presupuesto las valora con la tarifa de la
  persona; con ellas aparte, el coste de los meses cerrados sale del resumen y da lo mismo que en vivo.

Son tablas DERIVADAS: como la 375, se VACÍAN y la columna se añade con la tabla vacía (instantáneo). Sin estado la
aplicación suma en vivo hasta que `python -m app.services.resumen_de_imputaciones actualizar` las rehace (lo corren
`setup.sh`/`setup.bat`, el paso de migración de Docker y la tarea de beat `resumen-imputaciones`). Idempotente.

`downgrade`: quita las columnas; lo demás del resumen sigue valiendo.

Revision ID: 376_horas_facturables_en_el_resumen_de_imputaciones
Revises: 375_dinero_exacto_en_el_resumen_de_imputaciones
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "376_horas_facturables_en_el_resumen_de_imputaciones"
down_revision = "375_dinero_exacto_en_el_resumen_de_imputaciones"
branch_labels = None
depends_on = None

_CON_CIFRAS = ("resumen_imputaciones_mes", "resumen_imputaciones_total")
_ESTADO = "resumen_imputaciones_estado"
_COLUMNAS = ("horas_facturables", "horas_sin_tarifa")


def _columnas(tabla: str) -> set:
    """Las columnas de la tabla (vacío si no existe)."""
    inspector = sa.inspect(op.get_bind())
    return {c["name"] for c in inspector.get_columns(tabla)} if inspector.has_table(tabla) else set()


def _vaciar() -> None:
    tablas = [t for t in (_ESTADO, *reversed(_CON_CIFRAS)) if _columnas(t)]
    if op.get_bind().dialect.name == "postgresql":
        op.execute(sa.text("TRUNCATE TABLE " + ", ".join(f'"{t}"' for t in tablas)))
    else:
        for t in tablas:
            op.execute(sa.table(t).delete())


def upgrade() -> None:
    faltan = {t: [c for c in _COLUMNAS if c not in hay] for t in _CON_CIFRAS if (hay := _columnas(t))}
    if not any(faltan.values()):
        return
    _vaciar()
    for tabla, columnas in faltan.items():
        for columna in columnas:
            op.add_column(tabla, sa.Column(columna, sa.Float(), nullable=False, server_default="0"))


def downgrade() -> None:
    for tabla in _CON_CIFRAS:
        sobran = [c for c in _COLUMNAS if c in _columnas(tabla)]
        if sobran:
            with op.batch_alter_table(tabla) as lote:
                for columna in sobran:
                    lote.drop_column(columna)
