"""Análisis del indexado: imágenes, tablas y datos personales (PENDIENTE 50, 09-12-2026; docs/DOCUMENTOS.md §29).

Añade `conocimiento_indexados.analisis` (JSON, admite nulo): por fuente indexada, cuántas imágenes y fotogramas se
analizaron, cuántos se describieron con IA de visión y con qué proveedor (y si fue local), cuántos tienen vector de
imagen, cuántas filas de tablas de PDF se leyeron y los datos personales detectados antes de indexar **por tipo y
solo su número** (nunca los valores). Lo rellena el próximo indexado; las filas existentes quedan vacías (= «sin
análisis todavía»), sin datos inventados.

Además corrige `documents.estado_indice` de `String(20)` a `String(30)`: F5 escribe `transcripcion_pendiente` (23
caracteres), que PostgreSQL rechazaba (medido el 09-12-2026: 4 tests de `tests/test_gestor_documental_f5.py` fallaban
en `main` por el vigilante de longitudes). Al deshacer vuelve a 20 solo si ningún valor pasa de 20 (si no, se queda en
30: acortar perdería datos).

No destructiva. Deshacer real: quita la columna (se pierde solo ese resumen; el índice sigue igual y el siguiente
indexado lo vuelve a calcular). RGPD: sin datos personales (conteos por tipo). Compatible con SQLite (batch) y
PostgreSQL; autónoma (no importa la aplicación). Idempotente.

Revision ID: 282_analisis_del_indice
Revises: 279_conectores_del_marketplace_con_codigo
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "282_analisis_del_indice"
down_revision = "279_conectores_del_marketplace_con_codigo"
branch_labels = None
depends_on = None

TABLA = "conocimiento_indexados"
COLUMNA = "analisis"
DOCUMENTOS = "documents"
ESTADO = "estado_indice"


def _columnas(bind, tabla: str = TABLA) -> set[str]:
    inspector = sa.inspect(bind)
    if tabla not in inspector.get_table_names():
        return set()
    return {c["name"] for c in inspector.get_columns(tabla)}


def _largo_del_estado(bind, largo: int, antes: int) -> None:
    if ESTADO not in _columnas(bind, DOCUMENTOS):
        return
    with op.batch_alter_table(DOCUMENTOS) as tabla:
        tabla.alter_column(ESTADO, type_=sa.String(largo), existing_type=sa.String(antes), existing_nullable=True)


def upgrade() -> None:
    bind = op.get_bind()
    _largo_del_estado(bind, 30, 20)
    columnas = _columnas(bind)
    if not columnas or COLUMNA in columnas:
        return
    with op.batch_alter_table(TABLA) as tabla:
        tabla.add_column(sa.Column(COLUMNA, sa.JSON(), nullable=True))


def downgrade() -> None:
    bind = op.get_bind()
    if COLUMNA in _columnas(bind):
        with op.batch_alter_table(TABLA) as tabla:
            tabla.drop_column(COLUMNA)
    if ESTADO in _columnas(bind, DOCUMENTOS):
        tabla = sa.table(DOCUMENTOS, sa.column(ESTADO))
        largos = bind.execute(sa.select(sa.func.max(sa.func.length(tabla.c[ESTADO])))).scalar()
        if not largos or largos <= 20:
            _largo_del_estado(bind, 20, 30)
