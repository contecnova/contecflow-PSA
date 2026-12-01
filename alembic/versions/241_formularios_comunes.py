"""Auditorías F7, parte 1: tablas del motor de formularios para los otros cinco formularios (30-11-2026).

Docs: docs/AUDITORIAS.md §16. Solo ADITIVA (nada se borra ni se mueve aquí):

- `frm_preguntas.extra` (JSON, nulo): lo propio del módulo de origen que el motor guarda y no
  interpreta (la clase exacta de una pregunta de desempeño, la fuente de un campo de contexto del
  Service Desk, el elemento de un acta de ALM, la clave original si no valía como clave del motor).
- `frm_envios`: las respuestas de los formularios de otros módulos (PIR, evaluaciones de desempeño,
  actas de ALM, formularios públicos y campos dinámicos del Service Desk), una fila por registro del
  módulo (`origen_tipo` + `origen_id`, único por empresa), con la versión con la que se respondió y el
  resumen de `evaluar`.

La copia de los datos de cada módulo (con los mismos ids, comprobada fila a fila) y la retirada de
las columnas de origen van en la migración siguiente, `242_formularios_comunes_datos`.

Idempotente (mira antes tabla, columna e índice); autónoma (no importa la aplicación); válida desde
cero en PostgreSQL y SQLite. La RLS de la tabla nueva la aplica `env.py` tras el `upgrade`.

Revision ID: 241_formularios_comunes
Revises: 240_flujos_en_motor_bpmn
"""
import sqlalchemy as sa
from alembic import op

revision = "241_formularios_comunes"
down_revision = "240_flujos_en_motor_bpmn"
branch_labels = None
depends_on = None

_TZ = sa.DateTime(timezone=True)


def nombres_de_columnas() -> dict:
    """{tabla: {columna}} de lo que esta migración añade a tablas de la 225 (lo usa tests/test_auditorias_f0.py)."""
    return {"frm_preguntas": {"extra"}}


def _tablas(bind) -> set:
    return set(sa.inspect(bind).get_table_names())


def _columnas(bind, tabla) -> set:
    return {c["name"] for c in sa.inspect(bind).get_columns(tabla)}


def _indices(bind, tabla) -> set:
    return {i["name"] for i in sa.inspect(bind).get_indexes(tabla)}


def upgrade() -> None:
    bind = op.get_bind()
    if "frm_preguntas" in _tablas(bind) and "extra" not in _columnas(bind, "frm_preguntas"):
        op.add_column("frm_preguntas", sa.Column("extra", sa.JSON(), nullable=True))
    if "frm_envios" not in _tablas(bind):
        op.create_table(
            "frm_envios",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("organization_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"),
                      nullable=False),
            sa.Column("plantilla_id", sa.String(36), sa.ForeignKey("frm_plantillas.id", ondelete="SET NULL"),
                      nullable=True),
            sa.Column("version_id", sa.String(36), sa.ForeignKey("frm_versiones.id", ondelete="SET NULL"),
                      nullable=True),
            sa.Column("uso", sa.String(30), nullable=False),
            sa.Column("origen_tipo", sa.String(30), nullable=False),
            sa.Column("origen_id", sa.String(36), nullable=False),
            sa.Column("respuestas", sa.JSON(), nullable=False),
            sa.Column("resultado", sa.JSON(), nullable=True),
            sa.Column("estado", sa.String(15), nullable=False, server_default="abierto"),
            sa.Column("respondido_por", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("created_at", _TZ, server_default=sa.func.now()),
            sa.Column("updated_at", _TZ, nullable=True),
        )
    hay = _indices(bind, "frm_envios")
    for col in ("organization_id", "plantilla_id", "version_id", "uso", "respondido_por"):
        nombre = f"ix_frm_envios_{col}"
        if nombre not in hay:
            op.create_index(nombre, "frm_envios", [col])
    if "uq_frm_envios_org_origen" not in hay:
        op.create_index("uq_frm_envios_org_origen", "frm_envios", ["organization_id", "origen_tipo", "origen_id"],
                        unique=True)


def downgrade() -> None:
    bind = op.get_bind()
    if "frm_envios" in _tablas(bind):
        op.drop_table("frm_envios")   # destructiva: ver alembic/NAMING_CONVENTION.md
    if "frm_preguntas" in _tablas(bind) and "extra" in _columnas(bind, "frm_preguntas"):
        with op.batch_alter_table("frm_preguntas") as b:
            b.drop_column("extra")
