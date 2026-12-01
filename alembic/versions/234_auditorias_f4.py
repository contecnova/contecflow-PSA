"""Auditorías F4: trabajo sin conexión en la PWA (30-11-2026, docs/AUDITORIAS.md §13).

Solo aditiva (nada se copia ni se borra):

- `aud_configuracion`: `dias_copia_local` (días que dura la copia local cifrada del dispositivo; después
  se borra) y `dias_descarga` (cuántos días por delante se ofrecen las auditorías asignadas para
  descargar). Por empresa, con valor por defecto 7.
- Tabla `aud_copias_sin_conexion`: lo hecho sin conexión que no se pudo aplicar al sincronizar (otro
  auditor tiene el bloqueo, la auditoría cambió de estado…) se guarda tal cual para resolverlo a mano.
  `organization_id` NOT NULL con FK a `organizations` (RLS la aplica `env.py` tras el `upgrade`,
  generada desde los modelos); únicos que empiezan por la empresa (`uq_aud_copias_sin_conexion_org_clave`:
  un reintento del dispositivo no duplica la copia).

Autónoma (no importa servicios ni modelos de la aplicación): inspecciona y solo añade lo que falta, así que es
idempotente y vale desde cero en PostgreSQL y en SQLite (en SQLite, el borrado de columnas al deshacer va
por `batch_alter_table`).

Revision ID: 234_auditorias_f4
Revises: 233_citas_de_nexusassist
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "234_auditorias_f4"
down_revision = "233_citas_de_nexusassist"
branch_labels = None
depends_on = None

_TZ = sa.DateTime(timezone=True)
TABLA = "aud_copias_sin_conexion"

#: Columnas nuevas por tabla existente (las lee también el test de la 225 para comparar con los modelos).
COLUMNAS_NUEVAS = {
    "aud_configuracion": (
        lambda: sa.Column("dias_copia_local", sa.Integer(), nullable=False, server_default="7"),
        lambda: sa.Column("dias_descarga", sa.Integer(), nullable=False, server_default="7"),
    ),
}


def _usuario(nombre: str) -> sa.Column:
    return sa.Column(nombre, sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)


def _columnas_de_la_tabla() -> list:
    """Definición congelada de `aud_copias_sin_conexion` (la misma que el modelo `AudCopiaSinConexion`)."""
    return [
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("organization_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"),
                  nullable=False),
        sa.Column("auditoria_id", sa.String(36), sa.ForeignKey("aud_auditorias.id", ondelete="CASCADE"),
                  nullable=False),
        sa.Column("clave", sa.String(80), nullable=False),
        _usuario("user_id"),
        sa.Column("dispositivo", sa.String(200), nullable=True),
        sa.Column("motivo", sa.String(40), nullable=False),
        sa.Column("estado_auditoria", sa.String(15), nullable=True),
        sa.Column("bloqueada_por", sa.String(36), nullable=True),
        sa.Column("respuestas", sa.JSON(), nullable=True),
        sa.Column("evidencias", sa.JSON(), nullable=True),
        sa.Column("capturado_desde", _TZ, nullable=True),
        sa.Column("capturado_hasta", _TZ, nullable=True),
        sa.Column("estado", sa.String(15), nullable=False, server_default="pendiente"),
        _usuario("resuelta_por"),
        sa.Column("resuelta_en", _TZ, nullable=True),
        sa.Column("resolucion", sa.Text(), nullable=True),
        sa.Column("recibida_en", _TZ, nullable=True, server_default=sa.func.now()),
    ]


#: Índices de la tabla nueva: (nombre, columnas, único). Los `ix_<tabla>_<col>` son los `index=True` del modelo.
INDICES = (
    ("ix_aud_copias_sin_conexion_organization_id", ["organization_id"], False),
    ("ix_aud_copias_sin_conexion_auditoria_id", ["auditoria_id"], False),
    ("ix_aud_copias_sin_conexion_user_id", ["user_id"], False),
    ("ix_aud_copias_sin_conexion_resuelta_por", ["resuelta_por"], False),
    ("ix_aud_copias_sin_conexion_recibida_en", ["recibida_en"], False),
    ("ix_aud_copias_sin_conexion_org_estado", ["organization_id", "estado"], False),
    ("uq_aud_copias_sin_conexion_org_clave", ["organization_id", "clave"], True),
)


def nombres_de_columnas() -> dict:
    """{tabla: {columna}} de lo que esta migración añade a tablas de la 225."""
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
    if "aud_auditorias" not in tablas:
        return                                  # sin el módulo (225) no hay a qué colgar la tabla
    if TABLA not in tablas:
        op.create_table(TABLA, *_columnas_de_la_tabla())
    hay = _indices(TABLA)
    for nombre, cols, unico in INDICES:
        if nombre not in hay:
            op.create_index(nombre, TABLA, cols, unique=unico)


def downgrade() -> None:
    tablas = set(_inspector().get_table_names())
    if TABLA in tablas:
        hay = _indices(TABLA)
        for nombre, _cols, _unico in INDICES:
            if nombre in hay:
                op.drop_index(nombre, table_name=TABLA)
        op.drop_table(TABLA)
    for tabla, columnas in COLUMNAS_NUEVAS.items():
        if tabla not in tablas:
            continue
        quitar = [c().name for c in columnas if c().name in _columnas(tabla)]
        if not quitar:
            continue
        with op.batch_alter_table(tabla) as lote:
            for nombre in quitar:
                lote.drop_column(nombre)
