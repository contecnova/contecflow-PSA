"""Índices de rendimiento medidos con la demo de 10 años (PENDIENTE 78, 13-12-2026).

Medido sobre una copia de la demo (329 322 imputaciones, 161 178 tipos de cambio, 42 705 tareas): el riesgo de
desvío de la lista de proyectos, los KPIs y la salud del panel de dirección agrupan las imputaciones por proyecto y
persona, y sin índice que las cubra PostgreSQL recorría la tabla entera (≈190 ms por pasada, con el filtro de
empresa y la política RLS encima). Con estos índices son recorridos solo de índice:

* ``ix_imputaciones_proyecto_persona``: (project_id, user_id) con las columnas que suman el coste y el equipo
  (`_costes_internos_sumados`, `margen_de_proyectos._coste_de_personal`).
* ``ix_imputaciones_sin_importe``: parcial, solo las imputaciones sin ``cost_amount`` (el 4 % en la demo), las
  únicas que el coste interno tiene que valorar en Python con el perfil de coste.
* ``ix_imputaciones_persona_fecha``: (user_id, date), la carga de las últimas semanas de cada persona
  (`ml_features.carga_del_equipo_en_bloque`, horas de la semana de los KPIs).
* ``ix_tareas_proyecto_estado``: (project_id, status), las cuentas de tareas por proyecto y estado.
* ``ix_tipos_de_cambio_par_fecha``: (from_currency, to_currency, effective_date), la carga de `TablaDeTipos`.
* ``ix_ml_prediction_logs_proyecto_fecha``: (project_id, predicted_at), la última predicción de cada proyecto.

``INCLUDE`` y el ``WHERE`` parcial solo en PostgreSQL; en SQLite el índice queda con sus columnas clave (y el
parcial con su condición). Idempotente (IF NOT EXISTS) y ``CONCURRENTLY`` en PostgreSQL, como la 073 y la 163: no
bloquea las escrituras de una base con datos. Los mismos índices están declarados en los modelos.
"""
from typing import Union

import sqlalchemy as sa
from alembic import op

revision: str = "360_indices_de_rendimiento_demo_10_anos"
down_revision: Union[str, None] = "340_portal_alertas_formacion_y_autoservicio"
branch_labels = None
depends_on = None

#: (nombre, tabla, columnas clave, columnas INCLUDE solo PostgreSQL, condición parcial o None)
INDICES = [
    ("ix_imputaciones_proyecto_persona", "imputations", ("project_id", "user_id"),
     ("organization_id", "is_active", "date", "hours", "cost_amount", "hourly_rate_snapshot"), None),
    ("ix_imputaciones_sin_importe", "imputations", ("project_id",),
     ("organization_id", "user_id", "date", "hours", "cost_amount"),
     "cost_amount IS NULL OR cost_amount <= 0"),
    ("ix_imputaciones_persona_fecha", "imputations", ("user_id", "date"),
     ("organization_id", "project_id", "hours", "is_active"), None),
    ("ix_tareas_proyecto_estado", "tasks", ("project_id", "status"), ("organization_id", "due_date"), None),
    ("ix_tipos_de_cambio_par_fecha", "exchange_rates", ("from_currency", "to_currency", "effective_date"),
     ("organization_id", "rate"), None),
    ("ix_ml_prediction_logs_proyecto_fecha", "ml_prediction_logs", ("project_id", "predicted_at"), (), None),
]


def _sql(nombre: str, tabla: str, claves: tuple, incluye: tuple, donde, pg: bool) -> str:
    columnas = ", ".join(f'"{c}"' for c in claves)
    concurrente = "CONCURRENTLY " if pg else ""
    sql = f'CREATE INDEX {concurrente}IF NOT EXISTS "{nombre}" ON "{tabla}" ({columnas})'
    if pg and incluye:
        sql += " INCLUDE (" + ", ".join(f'"{c}"' for c in incluye) + ")"
    if donde:
        sql += f" WHERE {donde}"
    return sql


def upgrade() -> None:
    bind = op.get_bind()
    pg = bind.dialect.name == "postgresql"
    insp = sa.inspect(bind)
    tablas = set(insp.get_table_names())
    with op.get_context().autocommit_block():
        for nombre, tabla, claves, incluye, donde in INDICES:
            if tabla not in tablas:
                continue
            existentes = {c["name"] for c in insp.get_columns(tabla)}
            if not set(claves) | set(incluye) <= existentes:
                continue
            op.execute(_sql(nombre, tabla, claves, incluye, donde, pg))


def downgrade() -> None:
    pg = op.get_bind().dialect.name == "postgresql"
    concurrente = "CONCURRENTLY " if pg else ""
    with op.get_context().autocommit_block():
        for nombre, *_ in INDICES:
            op.execute(f'DROP INDEX {concurrente}IF EXISTS "{nombre}"')
