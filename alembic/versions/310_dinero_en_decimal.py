"""Dinero en decimal, nunca en coma flotante (PENDIENTE 69, auditoría 55 [A3] §4, 10-12-2026).

Las 14 columnas de dinero que seguían en `Float` (medidas sobre `Base.metadata`: 254 `Float`, el resto son horas,
porcentajes, puntuaciones, probabilidades, cantidades o segundos) pasan a `NUMERIC(18, 2)`, el tipo `Money` de
`app/models/money.py` (la convención que ya tenían las 108 columnas `Numeric` del proyecto):

- `evm_snapshots`: `bac`, `pv`, `ev`, `ac` (valor ganado en importe: horas × coste).
- `budgets.techo` y `budget_lines.salario_anual` (presupuestos).
- `supplier_contracts`: `committed_minimum`, `expenses_cap`; `supplier_statements`: `credits`, `bonus`,
  `adjustments`, `difference` (subcontrata).
- `alm_facturas_proveedor.difference` y `alm_uso_ajustes.ahorro_estimado` (ALM).

PostgreSQL: `ALTER COLUMN ... TYPE NUMERIC(18, 2) USING round(col::numeric, 2)`. SQLite: redondeo y
`batch_alter_table` (con `PRAGMA legacy_alter_table` de `env.py`; ninguna vista `ana_v_*` usa estas tablas).
Deshacer real: vuelven a `DOUBLE PRECISION`/`Float` (el redondeo a céntimos no se deshace: no pierde nada de dinero).
Idempotente (mira el tipo antes); autónoma (no importa modelos ni servicios).

Revision ID: 310_dinero_en_decimal
Revises: 309_punto_de_control_de_la_cadena
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "310_dinero_en_decimal"
down_revision = "309_punto_de_control_de_la_cadena"
branch_labels = None
depends_on = None

#: La misma precisión que `Money` (app/models/money.py); la migración no importa el modelo para no cambiar si cambia.
PRECISION, ESCALA = 18, 2

#: (tabla, columna, admite NULL)
DINERO = (
    ("evm_snapshots", "bac", True),
    ("evm_snapshots", "pv", True),
    ("evm_snapshots", "ev", True),
    ("evm_snapshots", "ac", True),
    ("budgets", "techo", True),
    ("budget_lines", "salario_anual", True),
    ("supplier_contracts", "committed_minimum", True),
    ("supplier_contracts", "expenses_cap", True),
    ("supplier_statements", "credits", False),
    ("supplier_statements", "bonus", False),
    ("supplier_statements", "adjustments", False),
    ("supplier_statements", "difference", True),
    ("alm_facturas_proveedor", "difference", True),
    ("alm_uso_ajustes", "ahorro_estimado", True),
)


def _q(nombre: str) -> str:
    return f'"{nombre}"'


def _es_numeric(tipo) -> bool:
    return isinstance(tipo, sa.Numeric) and not isinstance(tipo, sa.Float) and getattr(tipo, "scale", None) == ESCALA


def _cambiar(subir: bool) -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)
    tablas = set(insp.get_table_names())
    pg = bind.dialect.name == "postgresql"
    pendientes: dict[str, list[tuple[str, bool]]] = {}
    for tabla, col, nula in DINERO:
        if tabla not in tablas:
            continue
        actual = {c["name"]: c for c in insp.get_columns(tabla)}.get(col)
        if actual is None or _es_numeric(actual["type"]) == subir:
            continue
        pendientes.setdefault(tabla, []).append((col, nula))
    for tabla, cols in pendientes.items():
        if pg:
            partes = [
                (f"ALTER COLUMN {_q(c)} TYPE NUMERIC({PRECISION}, {ESCALA}) USING round({_q(c)}::numeric, {ESCALA})"
                 if subir else f"ALTER COLUMN {_q(c)} TYPE DOUBLE PRECISION USING {_q(c)}::double precision")
                for c, _ in cols
            ]
            op.execute(f"ALTER TABLE {_q(tabla)} " + ", ".join(partes))
            continue
        if subir:
            for c, _ in cols:
                # Nombres de la tupla constante `DINERO`, nunca de una entrada.
                op.execute(f"UPDATE {_q(tabla)} SET {_q(c)} = round({_q(c)}, {ESCALA}) "  # noqa: S608
                           f"WHERE {_q(c)} IS NOT NULL")
        with op.batch_alter_table(tabla) as b:
            for c, nula in cols:
                nuevo, viejo = sa.Numeric(PRECISION, ESCALA), sa.Float()
                b.alter_column(c, type_=nuevo if subir else viejo, existing_type=viejo if subir else nuevo,
                               existing_nullable=nula)


def upgrade() -> None:
    _cambiar(True)


def downgrade() -> None:
    _cambiar(False)
