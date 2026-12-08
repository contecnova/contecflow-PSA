"""Retirada de lo que se mantenía por compatibilidad (08-12-2026, PENDIENTE 33).

Medido antes de borrar (grep en app, scripts, frontend, ops, deploy, tests_e2e, docs/integraciones y MCP):

| Origen | Quién lo leía | Ahora |
|---|---|---|
| `task_types` | Nadie: solo las dos siembras y las rutas `/advanced-config/task-types*` (obsoletas desde el 30-11, 0 llamadas). Las tareas usan los tipos de incidencia por proyecto (`/issue-types`) | **Retirada** (tabla, modelo, siembras) |
| `vacation_policies` | Nadie: solo la siembra, sus rutas obsoletas y la columna `user_vacation_balances.policy_id`, que ninguna función consulta (los días por defecto salen de `DEFAULT_VACATION_DAYS_PER_YEAR`) | **Retirada** con la columna `policy_id` |
| `app_settings` `bi.phase3.versioning.*` | Nadie desde el 30-11-2026 (D4: el versionado de datasets es `bi.versioning.*` de `bi_data_versioning_service`) | **Borradas** |

`user_vacation_balances` (saldos) SIGUE: la leen `/advanced-config/vacation-balances` y la siembra.

Datos: son configuración, no datos de personas (RGPD: sin impacto). Ni `task_types` ni `vacation_policies` son tipos
de retención ni de bloqueo legal. Destructiva (alembic/NAMING_CONVENTION.md): el setup hace la copia de la base antes
de aplicarla (`scripts/copia_antes_de_migrar.py`, `MIGRATION_BACKUP_MODE=destructive`).

Deshacer: recrea las dos tablas y la columna `policy_id` (con su clave ajena e índice) con la forma de los modelos que
tenían; las filas y las claves borradas se recuperan de la copia previa (no se inventan).

Compatible con SQLite y PostgreSQL. Idempotente.

Revision ID: 271_retirada_de_compatibilidad
Revises: 270_escalados_y_feed_a_la_cadena
"""
from __future__ import annotations

import logging

import sqlalchemy as sa
from alembic import op

revision = "271_retirada_de_compatibilidad"
down_revision = "270_escalados_y_feed_a_la_cadena"
branch_labels = None
depends_on = None

logger = logging.getLogger("alembic.271")

TIPOS = "task_types"
POLITICAS = "vacation_policies"
SALDOS = "user_vacation_balances"
PREFIJO = "bi.phase3.versioning."
_TZ = sa.DateTime(timezone=True)


def _insp():
    return sa.inspect(op.get_bind())


def _tablas() -> set[str]:
    return set(_insp().get_table_names())


def _columnas(tabla: str) -> set[str]:
    return {c["name"] for c in _insp().get_columns(tabla)}


def upgrade() -> None:
    bind = op.get_bind()
    tablas = _tablas()
    if "app_settings" in tablas:
        n = bind.execute(sa.text("DELETE FROM app_settings WHERE key LIKE :p"), {"p": PREFIJO + "%"}).rowcount
        logger.info("271: %s claves %s* borradas", n, PREFIJO)
    if SALDOS in tablas and "policy_id" in _columnas(SALDOS):
        # SQLite no borra columnas con clave ajena sin recrear la tabla: batch lo hace en los dos motores.
        with op.batch_alter_table(SALDOS) as t:
            for ix in _insp().get_indexes(SALDOS):
                if ix["column_names"] == ["policy_id"]:
                    t.drop_index(ix["name"])
            for fk in _insp().get_foreign_keys(SALDOS):
                if fk.get("referred_table") == POLITICAS and fk.get("name"):
                    t.drop_constraint(fk["name"], type_="foreignkey")
            t.drop_column("policy_id")
    for tabla in (POLITICAS, TIPOS):
        if tabla in _tablas():
            op.drop_table(tabla)
            logger.info("271: tabla %s retirada", tabla)


def downgrade() -> None:
    tablas = _tablas()
    if TIPOS not in tablas:
        op.create_table(
            TIPOS,
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("organization_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"),
                      nullable=False, index=True),
            sa.Column("name", sa.String(100), nullable=False),
            sa.Column("value", sa.String(50), nullable=False),
            sa.Column("icon", sa.String(10)),
            sa.Column("color", sa.String(20)),
            sa.Column("is_billable_default", sa.Boolean()),
            sa.Column("is_active", sa.Boolean()),
            sa.Column("sort_order", sa.Integer()),
            sa.Column("created_at", _TZ, server_default=sa.func.now()),
        )
        op.create_index("uq_task_types_org_value", TIPOS, ["organization_id", "value"], unique=True)
        op.create_index("uq_task_types_org_name", TIPOS, ["organization_id", "name"], unique=True)
    if POLITICAS not in tablas:
        op.create_table(
            POLITICAS,
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("organization_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"),
                      nullable=False, index=True),
            sa.Column("name", sa.String(100), nullable=False),
            sa.Column("description", sa.String(255)),
            sa.Column("days_per_year", sa.Float()),
            sa.Column("accrual_type", sa.String(20)),
            sa.Column("carries_over", sa.Boolean()),
            sa.Column("max_carryover_days", sa.Float()),
            sa.Column("carryover_expiry_months", sa.Integer()),
            sa.Column("applies_to_roles", sa.Text()),
            sa.Column("is_default", sa.Boolean()),
            sa.Column("is_active", sa.Boolean()),
            sa.Column("created_at", _TZ, server_default=sa.func.now()),
        )
    if SALDOS in _tablas() and "policy_id" not in _columnas(SALDOS):
        with op.batch_alter_table(SALDOS) as t:
            t.add_column(sa.Column("policy_id", sa.String(36), nullable=True))
            t.create_foreign_key("fk_user_vacation_balances_policy_id", POLITICAS, ["policy_id"], ["id"],
                                 ondelete="SET NULL")
            t.create_index("ix_user_vacation_balances_policy_id", ["policy_id"])
