"""Conectores del marketplace sin código, fuera del catálogo (09-12-2026, PENDIENTE 42).

Medido en el código antes de cambiar (grep del slug y del servicio en `app/`): estos 7 conectores del catálogo de
serie no tienen ni una línea que los use; solo existían en `CONNECTOR_CATALOG`, y cinco iban marcados
`is_certified`:

| slug | `is_certified` que tenía |
|---|---|
| `sap_s4`, `netsuite`, `workday`, `bamboohr`, `google_workspace` | `true` |
| `greenhouse`, `azure_devops` | `false` |

El catálogo se siembra una sola vez (`sembrar_globales_si_faltan`, solo si está vacío), así que quitarlos de
`CONNECTOR_CATALOG` no los quita de las bases ya sembradas. Esta revisión, solo en las filas GLOBALES
(`organization_id IS NULL`, las que trae el producto; las propias de una empresa no se tocan):

- los desactiva (`is_active = false`, el catálogo solo lista activos) y les quita `is_certified`;
- cambia la descripción de Salesforce, que prometía «Bidirectional sync», por la de lo que hace (solo entrada),
  si sigue siendo la sembrada (si una empresa la cambió, no se toca).

No borra nada: las instalaciones que alguna empresa hubiera hecho de esos conectores (que nunca hicieron nada)
siguen donde estaban. Es configuración del producto, no datos de personas (RGPD: sin impacto) ni de empresa
(sin rastro en `audit_logs`, como el resto de siembras de fábrica). No destructiva.

Deshacer: vuelve a activarlos con el `is_certified` que tenían y restaura la descripción de Salesforce.

Compatible con SQLite y PostgreSQL. Idempotente.

Revision ID: 277_conectores_sin_codigo_fuera_del_catalogo
Revises: 271_retirada_de_compatibilidad
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "277_conectores_sin_codigo_fuera_del_catalogo"
down_revision = "271_retirada_de_compatibilidad"
branch_labels = None
depends_on = None

TABLA = "integration_connectors"

#: slug -> `is_certified` que tenía en el catálogo de serie (para deshacer).
RETIRADOS = {
    "sap_s4": True, "netsuite": True, "workday": True, "bamboohr": True,
    "google_workspace": True, "greenhouse": False, "azure_devops": False,
}

SALESFORCE_ANTES = "Bidirectional sync of opportunities, contacts and accounts."
SALESFORCE_AHORA = "Imports open opportunities into the pipeline (inbound only)."


def _hay_tabla() -> bool:
    return TABLA in sa.inspect(op.get_bind()).get_table_names()


def _descripcion(antes: str, ahora: str) -> None:
    op.get_bind().execute(
        sa.text(f"UPDATE {TABLA} SET description = :ahora "
                "WHERE slug = 'salesforce' AND organization_id IS NULL AND description = :antes"),
        {"antes": antes, "ahora": ahora},
    )


def upgrade() -> None:
    if not _hay_tabla():
        return
    bind = op.get_bind()
    for slug in RETIRADOS:
        bind.execute(
            sa.text(f"UPDATE {TABLA} SET is_active = :no, is_certified = :no "
                    "WHERE slug = :slug AND organization_id IS NULL"),
            {"slug": slug, "no": False},
        )
    _descripcion(SALESFORCE_ANTES, SALESFORCE_AHORA)


def downgrade() -> None:
    if not _hay_tabla():
        return
    bind = op.get_bind()
    for slug, certificado in RETIRADOS.items():
        bind.execute(
            sa.text(f"UPDATE {TABLA} SET is_active = :si, is_certified = :cert "
                    "WHERE slug = :slug AND organization_id IS NULL"),
            {"slug": slug, "si": True, "cert": certificado},
        )
    _descripcion(SALESFORCE_AHORA, SALESFORCE_ANTES)
