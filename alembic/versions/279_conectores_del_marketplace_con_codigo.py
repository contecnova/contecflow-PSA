"""Conectores del marketplace con código (09-12-2026, PENDIENTE 42, segunda parte).

Decisión del usuario (09-12-2026): los 7 conectores que la 277 sacó del catálogo por no tener código se
programan de verdad (`app/services/conectores_marketplace/`: SAP S/4HANA, NetSuite, Workday, BambooHR,
Greenhouse, Azure DevOps y Google Workspace) y Salesforce hace salida y bidireccional. Esta revisión:

1. Crea `registros_de_conector`: lo que trae cada instalación (una fila por objeto de la fuente, con
   huella), `organization_id` NOT NULL en cascada (la RLS la aplica `env.py` tras cada `upgrade`). Datos
   personales (correo y nombre de personas y candidatos): retención y bloqueo legal por el tipo
   `registros_de_conector`, copia y supresión por correo (`conectores_marketplace/rgpd.py`).
2. Reactiva en las bases ya sembradas, solo en las filas GLOBALES (`organization_id IS NULL`), los 7
   conectores con `is_certified` (tienen código y test) y pone su descripción nueva si sigue siendo la
   sembrada (si una empresa la cambió, no se toca); igual con la de Salesforce («solo entrada» de la 277).
   Workday pasa a `auth_scheme = oauth2` (cliente de API con refresh token).
3. Pone `sync_direction = 'inbound'` en las instalaciones ya hechas de Salesforce y de los 7: antes del 09-12-2026 la
   columna nacía `bidirectional` por defecto sin que nadie lo eligiera, y solo hacían entrada. Ahora la salida de
   Salesforce escribe de verdad en el CRM del cliente: tiene que elegirla una persona. No se deshace (era lo único que
   hacían).

No destructiva. Configuración del producto (sin rastro en `audit_logs`, como el resto de siembras de
fábrica); lo que hagan después las empresas con sus instalaciones sí va a la cadena.

Deshacer: borra `registros_de_conector` (lo traído se vuelve a traer al sincronizar) y deja el catálogo
como lo dejó la 277 (desactivados, sin `is_certified`, descripciones de la 277).

Compatible con SQLite y PostgreSQL. Idempotente.

Revision ID: 279_conectores_del_marketplace_con_codigo
Revises: 280_procesos_bpm_siempre_de_una_empresa
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "279_conectores_del_marketplace_con_codigo"
down_revision = "280_procesos_bpm_siempre_de_una_empresa"
branch_labels = None
depends_on = None

CATALOGO = "integration_connectors"   # constante: los f-string de SQL de abajo no llevan datos de fuera
TABLA = "registros_de_conector"
_TZ = sa.DateTime(timezone=True)

#: slug -> (descripción sembrada antes, descripción ahora, auth_scheme antes, auth_scheme ahora)
CONECTORES = {
    "sap_s4": ("Financial integration: cost centres, WBS elements, actual costs.",
               "Imports customers, billing documents and journal entries (OData).", "api_key", "api_key"),
    "netsuite": ("Sync projects, time entries and invoices with NetSuite.",
                 "Imports customers, invoices and journal entries (SuiteQL).", "oauth2", "oauth2"),
    "workday": ("Employee roster, org chart, and time-off sync.", "Imports workers and time off.",
                "api_key", "oauth2"),
    "bamboohr": ("Sync employees, departments and leave balances.", "Imports employees and approved time off.",
                 "api_key", "api_key"),
    "greenhouse": ("Import new hires and open positions for resource planning.",
                   "Imports open jobs and candidates for resource planning.", "api_key", "api_key"),
    "azure_devops": ("Work items, pipelines and board sync with Azure DevOps.",
                     "Imports work items and Git repositories.", "api_key", "api_key"),
    "google_workspace": ("Calendar sync, Drive documents and Gmail notifications.",
                         "Imports users, calendar events and Drive file metadata.", "oauth2", "oauth2"),
}
SALESFORCE_277 = "Imports open opportunities into the pipeline (inbound only)."
SALESFORCE_AHORA = "Opportunity sync: inbound, outbound or bidirectional with conflict rules."


def _tablas() -> set:
    return set(sa.inspect(op.get_bind()).get_table_names())


def _crear_tabla() -> None:
    op.create_table(
        TABLA,
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("organization_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"),
                  nullable=False),
        sa.Column("instance_id", sa.String(36), sa.ForeignKey("integration_instances.id", ondelete="CASCADE"),
                  nullable=False),
        sa.Column("proveedor", sa.String(40), nullable=False),
        sa.Column("entidad", sa.String(30), nullable=False),
        sa.Column("id_externo", sa.String(255), nullable=False),
        sa.Column("codigo", sa.String(120)),
        sa.Column("nombre", sa.String(500)),
        sa.Column("correo", sa.String(320)),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("client_id", sa.String(36), sa.ForeignKey("clients.id", ondelete="SET NULL")),
        sa.Column("inicio", sa.Date()),
        sa.Column("fin", sa.Date()),
        sa.Column("importe", sa.Numeric(18, 2)),
        sa.Column("moneda", sa.String(3)),
        sa.Column("estado", sa.String(80)),
        sa.Column("datos", sa.Text()),
        sa.Column("huella", sa.String(64)),
        sa.Column("visto_en", _TZ, nullable=False),
        sa.Column("created_at", _TZ, server_default=sa.func.now()),
        sa.Column("updated_at", _TZ),
        sa.UniqueConstraint("instance_id", "entidad", "id_externo", name="uq_registro_de_conector"),
    )
    for c in ("organization_id", "instance_id", "correo", "user_id", "client_id"):
        op.create_index(f"ix_{TABLA}_{c}", TABLA, [c])
    op.create_index("ix_registros_de_conector_inst_entidad", TABLA, ["instance_id", "entidad"])


def _catalogo(activo: bool, *, deshacer: bool) -> None:
    bind = op.get_bind()
    for slug, (antes, ahora, auth_antes, auth_ahora) in CONECTORES.items():
        bind.execute(sa.text(f"UPDATE {CATALOGO} SET is_active = :a, is_certified = :a, auth_scheme = :auth "  # noqa: S608
                             "WHERE slug = :slug AND organization_id IS NULL"),
                     {"a": activo, "slug": slug, "auth": auth_antes if deshacer else auth_ahora})
        de, a = (ahora, antes) if deshacer else (antes, ahora)
        bind.execute(sa.text(f"UPDATE {CATALOGO} SET description = :a WHERE slug = :slug "  # noqa: S608
                             "AND organization_id IS NULL AND description = :de"), {"a": a, "de": de, "slug": slug})
    de, a = (SALESFORCE_AHORA, SALESFORCE_277) if deshacer else (SALESFORCE_277, SALESFORCE_AHORA)
    bind.execute(sa.text(f"UPDATE {CATALOGO} SET description = :a WHERE slug = 'salesforce' "  # noqa: S608
                         "AND organization_id IS NULL AND description = :de"), {"a": a, "de": de})


def _solo_entrada_lo_ya_instalado() -> None:
    slugs = ", ".join(f"'{s}'" for s in (*CONECTORES, "salesforce"))   # constantes de este fichero
    op.get_bind().execute(sa.text(
        "UPDATE integration_instances SET sync_direction = 'inbound' WHERE sync_direction <> 'inbound' "  # noqa: S608
        f"AND connector_id IN (SELECT id FROM {CATALOGO} WHERE slug IN ({slugs}))"))


def upgrade() -> None:
    tablas = _tablas()
    if TABLA not in tablas:
        _crear_tabla()
    if CATALOGO in tablas:
        _catalogo(True, deshacer=False)
        if "integration_instances" in tablas:
            _solo_entrada_lo_ya_instalado()


def downgrade() -> None:
    tablas = _tablas()
    if TABLA in tablas:
        op.drop_table(TABLA)
    if CATALOGO in tablas:
        _catalogo(False, deshacer=True)
