"""Resumen mensual de imputaciones (PENDIENTE 79, pieza 2 de docs/propuestas/ESCALA_20_ANIOS.md, 13-12-2026).

El panel (KPIs y salud) y la lista de proyectos sumaban toda la historia de imputaciones en cada petición. Tres
tablas DERIVADAS (`app/models/resumen_de_imputaciones.py`):

- `resumen_imputaciones_mes`: horas y coste por proyecto, persona, tarea y mes (clave primaria), con la empresa
  (RLS como el resto: las políticas las pone `env.py` en cada `upgrade`), el coste convertido a la moneda de la
  empresa y si está al día.
- `resumen_imputaciones_total`: lo mismo sin mes, sumado hasta la frontera de la empresa (lo que lee el panel:
  una fila por proyecto, persona y tarea, que no crece con los años).
- `resumen_imputaciones_estado`: por empresa, el primer mes que no está resumido (desde ahí se suma en vivo).

Y el índice `imputations (project_id, date)` (CONCURRENTLY en PostgreSQL) para lo que se suma en vivo.

La migración NO rellena: en una base grande sería lento y la conversión de monedas necesita la aplicación. Sin
estado, la aplicación lo calcula todo en vivo como antes (mismas cifras); lo rellena
`python -m app.services.resumen_de_imputaciones actualizar` (paso de migración de Docker, `setup` tras la demo y la
tarea de beat). Autónoma (no importa modelos), idempotente y con vuelta atrás (borra las tres tablas).

Revision ID: 371_resumen_mensual_de_imputaciones
Revises: 370_indices_bandejas_y_pendientes
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "371_resumen_mensual_de_imputaciones"
down_revision = "370_indices_bandejas_y_pendientes"
branch_labels = None
depends_on = None

_MES = "resumen_imputaciones_mes"
_TOTAL = "resumen_imputaciones_total"
_ESTADO = "resumen_imputaciones_estado"
#: Lo vivo de un proyecto desde una fecha (mes en curso, semana): con 10 años, 43 ms → 3 ms.
_INDICE = "ix_imputaciones_proyecto_fecha"


def _hay(tabla: str) -> bool:
    return sa.inspect(op.get_bind()).has_table(tabla)


def _cifras() -> list:
    """Columnas comunes del mensual y del acumulado (las de `app/models/resumen_de_imputaciones._Cifras`)."""
    return [
        sa.Column("project_id", sa.String(36), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("task_id", sa.String(36), nullable=False, server_default=""),
        sa.Column("organization_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"),
                  nullable=False),
        sa.Column("horas", sa.Float(), nullable=False, server_default="0"),
        sa.Column("coste", sa.Float(), nullable=False, server_default="0"),
        sa.Column("imputaciones", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("horas_todas", sa.Float(), nullable=False, server_default="0"),
        sa.Column("importe_todas", sa.Numeric(18, 2), nullable=True),
        sa.Column("imputaciones_todas", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("moneda_origen", sa.String(3), nullable=True),
        sa.Column("moneda_destino", sa.String(3), nullable=True),
        sa.Column("coste_convertido", sa.Float(), nullable=True),
        sa.Column("convertido", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("actualizado_en", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=True),
    ]


def _indices(tabla: str) -> set:
    return {i["name"] for i in sa.inspect(op.get_bind()).get_indexes(tabla)}


def upgrade() -> None:
    if _hay("imputations") and _INDICE not in _indices("imputations"):
        if op.get_bind().dialect.name == "postgresql":
            with op.get_context().autocommit_block():   # sin bloquear las escrituras de imputaciones mientras se crea
                op.create_index(_INDICE, "imputations", ["project_id", "date"], postgresql_concurrently=True)
        else:
            op.create_index(_INDICE, "imputations", ["project_id", "date"])
    if not _hay(_MES):
        op.create_table(_MES, *_cifras(), sa.Column("mes", sa.Date(), nullable=False),
                        sa.PrimaryKeyConstraint("project_id", "user_id", "task_id", "mes"))
        op.create_index("ix_resumen_imputaciones_mes_empresa_mes", _MES, ["organization_id", "mes"])
    if not _hay(_TOTAL):
        op.create_table(_TOTAL, *_cifras(), sa.PrimaryKeyConstraint("project_id", "user_id", "task_id"))
        op.create_index("ix_resumen_imputaciones_total_empresa", _TOTAL, ["organization_id"])
        op.create_index("ix_resumen_imputaciones_total_tarea", _TOTAL, ["task_id"])
    if not _hay(_ESTADO):
        op.create_table(
            _ESTADO,
            sa.Column("organization_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"),
                      primary_key=True),
            sa.Column("hasta", sa.Date(), nullable=False),
            sa.Column("actualizado_en", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=True),
        )


def downgrade() -> None:
    if _hay("imputations") and _INDICE in _indices("imputations"):
        op.drop_index(_INDICE, table_name="imputations")
    if _hay(_ESTADO):
        op.drop_table(_ESTADO)
    if _hay(_TOTAL):
        op.drop_index("ix_resumen_imputaciones_total_tarea", table_name=_TOTAL)
        op.drop_index("ix_resumen_imputaciones_total_empresa", table_name=_TOTAL)
        op.drop_table(_TOTAL)
    if _hay(_MES):
        op.drop_index("ix_resumen_imputaciones_mes_empresa_mes", table_name=_MES)
        op.drop_table(_MES)
