"""Auditorías en campo (09-12-2026, PENDIENTE 37; docs/AUDITORIAS.md §17).

Lo que añade (solo columnas e índices; ninguna tabla nueva, ningún dato que mover):

| Tabla | Columnas | Para qué |
|---|---|---|
| `aud_configuracion` | `video_max_kb` (51 200), `in_situ_si_rojo` (no), `in_situ_dias` (30) | Tope del vídeo comprimido en el dispositivo (el servidor lo hace cumplir como el de las fotos) y, por empresa, si una autoevaluación de proveedor o cliente que llega en rojo crea sola la auditoría in situ y a cuántos días se planifica. |
| `aud_auditorias` | `origen_auditoria_id` (FK a sí misma, `SET NULL`, índice), `ambito_qr_en`, `ambito_qr_coincide` | La auditoría in situ sabe de qué autoevaluación nace; cuándo se leyó el QR del ámbito con la cámara y si era el del ámbito de la auditoría. |
| `aud_copias_sin_conexion` | `externo` | Quién de fuera (auditor por enlace, proveedor o cliente por su portal) dejó la copia de lo hecho sin conexión que no se pudo aplicar. |

Autónoma (no importa servicios ni modelos de la aplicación) e idempotente: inspecciona y solo añade lo que falta;
vale desde cero en PostgreSQL y SQLite (claves ajenas y borrado de columnas en SQLite por `batch_alter_table`).
Deshacer quita exactamente lo añadido (no hay datos que reconstruir: las columnas nuevas nacen vacías o con su valor
por defecto). RGPD: `externo` es la clave seudónima de la persona de fuera (la misma que ya llevan respuestas y
evidencias desde la 236) y entra en la copia y la supresión de externos; las demás no son datos personales.

Revision ID: 274_auditorias_en_campo
Revises: 275_favoritos_de_documentos
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "274_auditorias_en_campo"
down_revision = "275_favoritos_de_documentos"
branch_labels = None
depends_on = None

_TZ = sa.DateTime(timezone=True)

#: Columnas nuevas por tabla existente (las lee también el test de la 225 para comparar con los modelos).
COLUMNAS_NUEVAS = {
    "aud_configuracion": (
        lambda: sa.Column("video_max_kb", sa.Integer(), nullable=False, server_default="51200"),
        lambda: sa.Column("in_situ_si_rojo", sa.Boolean(), nullable=False, server_default=sa.false()),
        lambda: sa.Column("in_situ_dias", sa.Integer(), nullable=False, server_default="30"),
    ),
    "aud_auditorias": (
        lambda: sa.Column("ambito_qr_en", _TZ, nullable=True),
        lambda: sa.Column("ambito_qr_coincide", sa.Boolean(), nullable=True),
    ),
    "aud_copias_sin_conexion": (
        lambda: sa.Column("externo", sa.String(120), nullable=True),
    ),
}

#: La auditoría in situ apunta a la autoevaluación de la que nace (clave ajena a la misma tabla).
ORIGEN_TABLA = "aud_auditorias"
ORIGEN_COLUMNA = "origen_auditoria_id"
ORIGEN_INDICE = "ix_aud_auditorias_origen_auditoria_id"
ORIGEN_FK = "fk_aud_auditorias_origen_auditoria"


def nombres_de_columnas() -> dict:
    """{tabla: {columna}} de lo que esta migración añade a tablas de la 225."""
    salida = {t: {f().name for f in cols} for t, cols in COLUMNAS_NUEVAS.items()}
    salida[ORIGEN_TABLA] = salida.get(ORIGEN_TABLA, set()) | {ORIGEN_COLUMNA}
    return salida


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
    if ORIGEN_TABLA in tablas and ORIGEN_COLUMNA not in _columnas(ORIGEN_TABLA):
        # SQLite no añade claves ajenas con ALTER: `batch_alter_table` rehace la tabla (en PostgreSQL es un ALTER).
        with op.batch_alter_table(ORIGEN_TABLA) as lote:
            lote.add_column(sa.Column(ORIGEN_COLUMNA, sa.String(36), nullable=True))
            lote.create_foreign_key(ORIGEN_FK, ORIGEN_TABLA, [ORIGEN_COLUMNA], ["id"], ondelete="SET NULL")
    if ORIGEN_TABLA in tablas and ORIGEN_COLUMNA in _columnas(ORIGEN_TABLA) \
            and ORIGEN_INDICE not in _indices(ORIGEN_TABLA):
        op.create_index(ORIGEN_INDICE, ORIGEN_TABLA, [ORIGEN_COLUMNA])


def downgrade() -> None:
    tablas = set(_inspector().get_table_names())
    if ORIGEN_TABLA in tablas and ORIGEN_COLUMNA in _columnas(ORIGEN_TABLA):
        if ORIGEN_INDICE in _indices(ORIGEN_TABLA):
            op.drop_index(ORIGEN_INDICE, table_name=ORIGEN_TABLA)
        fks = {f.get("name") for f in _inspector().get_foreign_keys(ORIGEN_TABLA)}
        with op.batch_alter_table(ORIGEN_TABLA) as lote:
            if ORIGEN_FK in fks:
                lote.drop_constraint(ORIGEN_FK, type_="foreignkey")
            lote.drop_column(ORIGEN_COLUMNA)
    for tabla, columnas in COLUMNAS_NUEVAS.items():
        if tabla not in tablas:
            continue
        quitar = [c().name for c in columnas if c().name in _columnas(tabla)]
        if not quitar:
            continue
        with op.batch_alter_table(tabla) as lote:
            for nombre in quitar:
                lote.drop_column(nombre)
