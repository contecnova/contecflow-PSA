"""Riesgo de proyecto: una sola puntuación con dos componentes (01-12-2026, DUPLICADOS.md D-32).

`project_risk_scores` guardaba solo el estado actual (reglas). Desde aquí cada fila guarda también la
previsión de desvío y el semáforo único (servicio `riesgo_de_proyecto`):

- `prevision_nivel` (low/medium/high/critical), `prevision_coste_prob` y `prevision_plazo_prob` (0-1),
  `prevision_motor` (modelo | heuristica);
- `nivel`: el peor de `level` (estado actual) y `prevision_nivel`.

Las filas que ya había no tienen previsión (no se calculó entonces): su `nivel` = su `level`. No se
inventa una previsión pasada. No destructiva: solo añade columnas (y rellena `nivel`).

Deshacer real: quita las cinco columnas (son derivadas: la previsión se recalcula y queda también en
`ml_prediction_logs`).

Compatible con SQLite y PostgreSQL; autónoma (no importa los servicios de la aplicación). Idempotente.

Revision ID: 254_riesgo_de_proyecto_unico
Revises: 253_secretos_de_conexiones_en_almacen_comun
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "254_riesgo_de_proyecto_unico"
down_revision = "253_secretos_de_conexiones_en_almacen_comun"
branch_labels = None
depends_on = None

TABLA = "project_risk_scores"
COLUMNAS = (
    ("prevision_nivel", sa.String(10)),
    ("prevision_coste_prob", sa.Float()),
    ("prevision_plazo_prob", sa.Float()),
    ("prevision_motor", sa.String(12)),
    ("nivel", sa.String(10)),
)


def _columnas(bind) -> set:
    return {c["name"] for c in sa.inspect(bind).get_columns(TABLA)}


def upgrade() -> None:
    bind = op.get_bind()
    if TABLA not in sa.inspect(bind).get_table_names():
        return
    existentes = _columnas(bind)
    with op.batch_alter_table(TABLA) as batch:
        for nombre, tipo in COLUMNAS:
            if nombre not in existentes:
                batch.add_column(sa.Column(nombre, tipo, nullable=True))
    op.execute(f"UPDATE {TABLA} SET nivel = level WHERE nivel IS NULL")


def downgrade() -> None:
    bind = op.get_bind()
    if TABLA not in sa.inspect(bind).get_table_names():
        return
    existentes = _columnas(bind)
    with op.batch_alter_table(TABLA) as batch:
        for nombre, _tipo in reversed(COLUMNAS):
            if nombre in existentes:
                batch.drop_column(nombre)
