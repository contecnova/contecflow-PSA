"""Reglas SoD con código y nombre (PENDIENTE 95a).

Como en un producto GRC: cada regla de segregación de funciones tiene un **código** (`SOD-001`, único por
empresa, numerado por la serie común `numbering_sequences`, entidad `sod_rule`) y un **nombre** obligatorio.

- `grc_sod_rules.code` (NOT NULL) y `grc_sod_rules.name` (NOT NULL), única `(organization_id, code)`.
- `grc_sod_rules.nombre_clave`: el nombre de serie por clave de `textos_de_salida` (`sod_nombre.*`), pintado al
  leer en el idioma de quien mira, como `texto_clave` con la descripción (migración 200). Vacía en las propias.
- Relleno: código por empresa en orden de alta (`created_at`, luego `id`); nombre de las de serie desde su
  `texto_clave` (`sod.X` → `sod_nombre.X`) o, si se reescribió la descripción, desde su par si es uno de serie;
  las propias, del par («módulo · acción / módulo · acción»). El texto guardado en `name` es el respaldo.
- La serie de la empresa no se crea aquí: la numeración común arranca en el mayor código ya usado al crearla.
- No escribe en `audit_logs` (no hace falta `encadenar_existentes`).

SQLite (batch) y PostgreSQL; autónoma (no importa la aplicación).

Revision ID: 379_reglas_sod_con_codigo_y_nombre
Revises: 378_analisis_de_contrato_enlazado_y_entornos_de_ci
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "379_reglas_sod_con_codigo_y_nombre"
down_revision = "378_analisis_de_contrato_enlazado_y_entornos_de_ci"
branch_labels = None
depends_on = None

_TABLA = "grc_sod_rules"
_UNICA = "uq_grc_sod_rules_org_code"

#: Copia fija (21-12-2026) de los pares de `app.services.grc_sod.DEFAULT_SOD_RULES`: una migración no importa la app.
_PARES_DE_SERIE = {
    ("invoices", "crear", "invoices", "aprobar"), ("expenses", "crear", "expenses", "aprobar"),
    ("contracts", "crear", "contracts", "aprobar"), ("resources", "editar", "timesheets", "aprobar"),
    ("absences", "editar", "absences", "aprobar"), ("settings", "editar", "approvals", "aprobar"),
    ("timesheets", "crear", "timesheets", "aprobar"), ("grc", "editar", "approvals", "aprobar"),
    ("budgets", "crear", "budgets", "aprobar"), ("sd", "crear", "sd", "aprobar"),
    ("auditorias", "ser_auditado", "auditorias", "auditar"), ("auditorias", "ejecutar", "auditorias", "cerrar"),
    ("auditorias", "corregir", "auditorias", "cerrar_hallazgo"),
    ("auditorias", "hacer_accion", "auditorias", "verificar"), ("auditorias", "disenar", "auditorias", "publicar"),
    ("auditorias", "proponer_programa", "auditorias", "aprobar_programa"),
}


def _columnas() -> set:
    return {c["name"] for c in sa.inspect(op.get_bind()).get_columns(_TABLA)}


def _legible(texto: str) -> str:
    return (texto or "").replace("_", " ").strip().capitalize()


def nombre_del_par(ma: str, aa: str, mb: str, ab: str) -> str:
    """«Invoices · crear / Invoices · aprobar»: el nombre de respaldo a partir del par."""
    return f"{_legible(ma)} · {aa.replace('_', ' ')} / {_legible(mb)} · {ab.replace('_', ' ')}"[:200]


def clave_de_nombre(texto_clave, par: tuple):
    """`sod_nombre.*` de una regla de serie, o None si es propia."""
    if texto_clave and texto_clave.startswith("sod."):
        return "sod_nombre." + texto_clave[4:]
    if par in _PARES_DE_SERIE:
        return f"sod_nombre.{par[0]}_{par[1]}__{par[2]}_{par[3]}"
    return None


def _rellenar(bind) -> None:
    filas = bind.execute(sa.text(
        "SELECT id, organization_id, module_a, action_a, module_b, action_b, texto_clave FROM grc_sod_rules "
        "ORDER BY organization_id, created_at, id")).all()
    contador: dict = {}
    for f in filas:
        n = contador[f.organization_id] = contador.get(f.organization_id, 0) + 1
        par = (f.module_a, f.action_a, f.module_b, f.action_b)
        bind.execute(sa.text("UPDATE grc_sod_rules SET code=:c, name=:n, nombre_clave=:k WHERE id=:i"),
                     {"c": f"SOD-{n:03d}", "n": nombre_del_par(*par), "k": clave_de_nombre(f.texto_clave, par),
                      "i": f.id})


def upgrade() -> None:
    if "code" in _columnas():
        return
    with op.batch_alter_table(_TABLA) as batch:
        batch.add_column(sa.Column("code", sa.String(20), nullable=True))
        batch.add_column(sa.Column("name", sa.String(200), nullable=True))
        batch.add_column(sa.Column("nombre_clave", sa.String(120), nullable=True))
    _rellenar(op.get_bind())
    with op.batch_alter_table(_TABLA) as batch:
        batch.alter_column("code", existing_type=sa.String(20), nullable=False)
        batch.alter_column("name", existing_type=sa.String(200), nullable=False)
        batch.create_unique_constraint(_UNICA, ["organization_id", "code"])


def downgrade() -> None:
    if "code" not in _columnas():
        return
    with op.batch_alter_table(_TABLA) as batch:
        batch.drop_constraint(_UNICA, type_="unique")
        batch.drop_column("nombre_clave")
        batch.drop_column("name")
        batch.drop_column("code")
    # La serie que haya creado la numeración común para estas reglas ya no numera nada.
    op.get_bind().execute(sa.text("DELETE FROM numbering_sequences WHERE entity = 'sod_rule'"))
