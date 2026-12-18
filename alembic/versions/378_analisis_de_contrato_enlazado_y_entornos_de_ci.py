"""Análisis de contrato de la IA enlazado con su contrato y entornos de CI con una sola clave (PENDIENTES 90 y 84).

- `ai_contracts.contract_id`: el contrato de la aplicación al que corresponde el análisis (vacío = sin enlazar). Si el
  contrato se borra, el análisis se queda sin enlace (`SET NULL`). Índice aparte y sin bloquear escrituras.
- `sd_configuration_items.environment`: «PRO», «prod», «Production»… pasan a la clave única (`production`, `staging`,
  `test`, `development`, `dr`), la misma que pone el modelo al guardar (`entorno_de_ci`). Los entornos propios de la
  empresa no se tocan. La normalización no se deshace en `downgrade` (no se sabe cómo estaba escrito cada uno, y la
  clave única se lee igual en todas partes).

Revision ID: 378_analisis_de_contrato_enlazado_y_entornos_de_ci
Revises: 377_facturas_rectificativas
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "378_analisis_de_contrato_enlazado_y_entornos_de_ci"
down_revision = "377_facturas_rectificativas"
branch_labels = None
depends_on = None

#: Copia fija de `app.models.service_desk.cmdb.ENTORNOS_DE_CI` el 17-12-2026: una migración no importa modelos.
_ENTORNOS = {
    "production": ("prod", "pro", "prd", "live"),
    "staging": ("pre", "preprod", "pre-production", "stage", "stg", "uat"),
    "test": ("testing", "qa"),
    "development": ("dev", "develop"),
    "dr": ("disaster-recovery",),
}


def _columnas(tabla: str) -> set:
    return {c["name"] for c in sa.inspect(op.get_bind()).get_columns(tabla)}


def _indice() -> None:
    bind = op.get_bind()
    if "ix_ai_contracts_contract_id" in {i["name"] for i in sa.inspect(bind).get_indexes("ai_contracts")}:
        return
    if bind.dialect.name == "postgresql":
        with op.get_context().autocommit_block():
            op.create_index("ix_ai_contracts_contract_id", "ai_contracts", ["contract_id"], postgresql_concurrently=True)
    else:
        op.create_index("ix_ai_contracts_contract_id", "ai_contracts", ["contract_id"])


def _normalizar_entornos() -> None:
    for clave, alias in _ENTORNOS.items():
        op.execute(sa.text("UPDATE sd_configuration_items SET environment = :clave "
                           "WHERE LOWER(TRIM(environment)) IN :alias AND environment <> :clave")
                   .bindparams(sa.bindparam("alias", expanding=True), clave=clave, alias=[clave, *alias]))


def upgrade() -> None:
    if "contract_id" not in _columnas("ai_contracts"):
        with op.batch_alter_table("ai_contracts") as lote:
            lote.add_column(sa.Column("contract_id", sa.String(36), nullable=True))
            lote.create_foreign_key("fk_ai_contracts_contract_id", "contracts", ["contract_id"], ["id"], ondelete="SET NULL")
    _indice()
    _normalizar_entornos()


def downgrade() -> None:
    if "contract_id" in _columnas("ai_contracts"):
        with op.batch_alter_table("ai_contracts") as lote:
            lote.drop_index("ix_ai_contracts_contract_id")
            lote.drop_constraint("fk_ai_contracts_contract_id", type_="foreignkey")
            lote.drop_column("contract_id")
