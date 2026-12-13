"""La IA y las herramientas como coste en presupuestos (PENDIENTE 77, 13-12-2026).

Docs: docs/propuestas/PROYECTO_EJEMPLO_CONTECFLOW.md §A y docs/PRESUPUESTOS_Y_DIVISAS.md.

Columnas nuevas (todas opcionales, sin valor por defecto que rellenar):

- `ai_usage_logs.project_id` y `ai_usage_logs.task_id`: el proyecto (y la tarea) a los que se carga el consumo de IA.
  El real de la partida `ia` de un presupuesto de proyecto es la suma de `cost_usd` de su proyecto, convertida a la
  moneda del presupuesto con el tipo del día. Claves ajenas con `SET NULL` (borrar el proyecto no borra el uso).
- `alm_licenses.partida_presupuesto`: la partida a la que cuenta una licencia o suscripción de ALM (vacío: la de
  `BUDGET_ALM_LINE_TYPE`). Así una suscripción de IA por asiento cuenta en `ia` y el resto en `herramientas`.
- `budget_lines.moneda`: moneda del precio de una partida «unidades × precio» (vacío: la del presupuesto). Cada
  mes se convierte con el tipo de ese mes.

Datos: si una empresa guardó su propia lista `BUDGET_LINE_TYPES`, se le añaden `ia` y `herramientas` (si no las
tiene). Deshacer: quita las columnas (se pierde a qué proyecto se cargó cada uso, la partida de cada licencia y la
moneda de cada partida; nada más) y quita `ia` y `herramientas` de las listas guardadas. No destructiva al subir.
Compatible con SQLite y PostgreSQL; autónoma (no importa modelos). Idempotente.

Revision ID: 320_ia_y_herramientas_en_presupuestos
Revises: 313_fde_cuentas_desplegadas
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "320_ia_y_herramientas_en_presupuestos"
down_revision = "313_fde_cuentas_desplegadas"
branch_labels = None
depends_on = None

#: (tabla, columna, tipo, clave ajena «tabla.columna» o None, con índice)
_COLUMNAS = (
    ("ai_usage_logs", "project_id", sa.String(36), "projects.id", True),
    ("ai_usage_logs", "task_id", sa.String(36), "tasks.id", True),
    ("alm_licenses", "partida_presupuesto", sa.String(30), None, False),
    ("budget_lines", "moneda", sa.String(3), None, False),
)
_NUEVOS_TIPOS = ("ia", "herramientas")


def _columnas(bind, tabla: str) -> set:
    return {c["name"] for c in sa.inspect(bind).get_columns(tabla)}


def _tipos_guardados(bind):
    if "app_settings" not in set(sa.inspect(bind).get_table_names()):
        return []
    return bind.execute(sa.text("SELECT id, value FROM app_settings WHERE key = 'BUDGET_LINE_TYPES'")).fetchall()


def upgrade() -> None:
    bind = op.get_bind()
    existentes = set(sa.inspect(bind).get_table_names())
    for tabla, col, tipo, ajena, indice in _COLUMNAS:
        if tabla not in existentes or col in _columnas(bind, tabla):
            continue
        with op.batch_alter_table(tabla) as b:
            if ajena:
                b.add_column(sa.Column(col, tipo, nullable=True))
                b.create_foreign_key(f"fk_{tabla}_{col}", ajena.split(".")[0], [col], [ajena.split(".")[1]],
                                     ondelete="SET NULL")
            else:
                b.add_column(sa.Column(col, tipo, nullable=True))
            if indice:
                b.create_index(f"ix_{tabla}_{col}", [col])
    for fila_id, valor in _tipos_guardados(bind):
        tipos = [x.strip() for x in (valor or "").split(",") if x.strip()]
        faltan = [t for t in _NUEVOS_TIPOS if t not in tipos]
        if faltan:
            bind.execute(sa.text("UPDATE app_settings SET value = :v WHERE id = :i"),
                         {"v": ",".join(tipos + faltan), "i": fila_id})


def downgrade() -> None:
    bind = op.get_bind()
    existentes = set(sa.inspect(bind).get_table_names())
    for fila_id, valor in _tipos_guardados(bind):
        tipos = [x.strip() for x in (valor or "").split(",") if x.strip()]
        if any(t in tipos for t in _NUEVOS_TIPOS):
            bind.execute(sa.text("UPDATE app_settings SET value = :v WHERE id = :i"),
                         {"v": ",".join(t for t in tipos if t not in _NUEVOS_TIPOS), "i": fila_id})
    for tabla, col, _tipo, ajena, indice in reversed(_COLUMNAS):
        if tabla not in existentes or col not in _columnas(bind, tabla):
            continue
        indices = {i["name"] for i in sa.inspect(bind).get_indexes(tabla)}
        claves = {f.get("name") for f in sa.inspect(bind).get_foreign_keys(tabla)}
        with op.batch_alter_table(tabla) as b:
            if indice and f"ix_{tabla}_{col}" in indices:
                b.drop_index(f"ix_{tabla}_{col}")
            if ajena and f"fk_{tabla}_{col}" in claves:
                b.drop_constraint(f"fk_{tabla}_{col}", type_="foreignkey")
            b.drop_column(col)
