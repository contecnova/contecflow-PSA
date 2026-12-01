"""Auditorías F3: planificación recurrente, LPA y escalado (30-11-2026, docs/AUDITORIAS.md §12).

Solo columnas e índices nuevos sobre tablas de la 225 (nada se copia ni se borra):

- `aud_planes`: `banco_clave`, `banco_preguntas`, `banco_seleccion` (preguntas de un banco por
  auditoría, LPA), `rotacion_indice` (puntero de la rotación de auditores) y `ultima_generacion`.
- `aud_auditorias`: `preguntas_banco` (copia congelada de las preguntas sacadas del banco: cambiar el
  banco no altera auditorías hechas), `clave_plan` (ocurrencia del plan) con único
  `uq_aud_auditorias_org_clave_plan` (empresa, clave_plan) — dos planificadores a la vez no duplican — y
  `aviso_previo_en` (el aviso previo sale una vez).
- `aud_escalados`: `detalle` y único `uq_aud_escalados_org_regla_objeto` (empresa, regla, entidad, id):
  cada regla escala cada objeto una sola vez.
- `aud_configuracion`: `planificador_activo` y `escalado_activo` (interruptores por empresa).

Autónoma (no importa servicios ni modelos de la aplicación): inspecciona y solo añade lo que falta, así que es
idempotente y vale desde cero en PostgreSQL y en SQLite (en SQLite, el borrado de columnas al deshacer va
por `batch_alter_table`). Los únicos empiezan por la empresa; RLS no cambia (mismas tablas).

Revision ID: 231_auditorias_f3
Revises: 230_bitacoras_en_auditoria_comun
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "231_auditorias_f3"
down_revision = "230_bitacoras_en_auditoria_comun"
branch_labels = None
depends_on = None

_TZ = sa.DateTime(timezone=True)

#: Columnas nuevas por tabla (las lee también el test de la 225 para comparar con los modelos).
COLUMNAS_NUEVAS = {
    "aud_planes": (
        lambda: sa.Column("banco_clave", sa.String(80), nullable=True),
        lambda: sa.Column("banco_preguntas", sa.Integer(), nullable=True),
        lambda: sa.Column("banco_seleccion", sa.String(15), nullable=True),
        lambda: sa.Column("rotacion_indice", sa.Integer(), nullable=False, server_default="0"),
        lambda: sa.Column("ultima_generacion", _TZ, nullable=True),
    ),
    "aud_auditorias": (
        lambda: sa.Column("preguntas_banco", sa.JSON(), nullable=True),
        lambda: sa.Column("clave_plan", sa.String(120), nullable=True),
        lambda: sa.Column("aviso_previo_en", _TZ, nullable=True),
    ),
    "aud_escalados": (
        lambda: sa.Column("detalle", sa.JSON(), nullable=True),
    ),
    "aud_configuracion": (
        lambda: sa.Column("planificador_activo", sa.Boolean(), nullable=False, server_default=sa.true()),
        lambda: sa.Column("escalado_activo", sa.Boolean(), nullable=False, server_default=sa.true()),
    ),
}

#: Únicos nuevos: (tabla, nombre, columnas). Empiezan por la empresa.
INDICES_NUEVOS = (
    ("aud_auditorias", "uq_aud_auditorias_org_clave_plan", ["organization_id", "clave_plan"]),
    ("aud_escalados", "uq_aud_escalados_org_regla_objeto", ["organization_id", "regla_id", "entidad", "entidad_id"]),
)


def nombres_de_columnas() -> dict:
    """{tabla: {columna}} de lo que añade esta migración."""
    return {t: {f().name for f in cols} for t, cols in COLUMNAS_NUEVAS.items()}


def _inspector():
    return sa.inspect(op.get_bind())


def _columnas(tabla: str) -> set:
    insp = _inspector()
    return {c["name"] for c in insp.get_columns(tabla)} if tabla in insp.get_table_names() else set()


def _indices(tabla: str) -> set:
    insp = _inspector()
    return {i["name"] for i in insp.get_indexes(tabla)} if tabla in insp.get_table_names() else set()


def upgrade() -> None:
    tablas = set(_inspector().get_table_names())
    for tabla, columnas in COLUMNAS_NUEVAS.items():
        if tabla not in tablas:
            continue
        hay = _columnas(tabla)
        for hacer in columnas:
            col = hacer()
            if col.name not in hay:
                op.add_column(tabla, col)
    for tabla, nombre, cols in INDICES_NUEVOS:
        if tabla in tablas and nombre not in _indices(tabla):
            op.create_index(nombre, tabla, cols, unique=True)


def downgrade() -> None:
    tablas = set(_inspector().get_table_names())
    for tabla, nombre, _cols in INDICES_NUEVOS:
        if tabla in tablas and nombre in _indices(tabla):
            op.drop_index(nombre, table_name=tabla)
    for tabla, columnas in COLUMNAS_NUEVAS.items():
        if tabla not in tablas:
            continue
        quitar = [c().name for c in columnas if c().name in _columnas(tabla)]
        if not quitar:
            continue
        with op.batch_alter_table(tabla) as lote:
            for nombre in quitar:
                lote.drop_column(nombre)
