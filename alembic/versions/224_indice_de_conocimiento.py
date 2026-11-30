"""Índice de conocimiento común y preguntas con cita (F2 del gestor documental, 30-11-2026).

Docs: docs/DOCUMENTOS.md §15-§24 y docs/propuestas/GESTOR_DOCUMENTAL.md §5 (decisiones D3, D5, D6, D8).

Tablas nuevas (modelo `app/models/conocimiento.py`), con `organization_id` NOT NULL (la RLS la
aplica `env.py` tras el `upgrade`):

- `conocimiento_fragmentos`: trozos de cada fuente con su origen para la cita (fuente, versión,
  página, párrafo, hoja) y su vector en JSON.
- `conocimiento_indexados`: estado del indexado por fuente (pendiente, indexado, sin texto,
  fallido), intentos y error. Único (empresa, fuente, fuente_id).
- `conocimiento_preguntas`: preguntas con su respuesta, citas, modo (generada, local, extractos,
  abstención), canal y proveedor.

Solo PostgreSQL (fuera del modelo a propósito, ver `app/services/conocimiento/vectores_pg.py`):

- `conocimiento_fragmentos.tsv`: tsvector generado ('simple', título + texto) con índice GIN.
- D3: si la extensión `vector` está disponible (imagen `pgvector/pgvector:pg16`), se crea
  (`CREATE EXTENSION IF NOT EXISTS vector`) y se añade `embedding_vec vector`. Si no lo está, no
  se hace nada: el índice busca por texto completo y calcula la similitud en Python. Tras cambiar
  de imagen se activa con `python -c "from app.services.conocimiento.vectores_pg import main; main()"`.

Datos: ninguno. Los documentos existentes se indexan con la tarea `conocimiento-reintentar` (los
que tengan `documents.estado_indice` vacío o «pendiente») o con «Reindexar» de la empresa.

Compatible con SQLite y Postgres; idempotente. Deshacer: borra las tres tablas (el índice se
puede reconstruir desde los documentos; las preguntas se pierden).

Revision ID: 224_indice_de_conocimiento
Revises: 223_retira_gestor_externo
"""
import logging

import sqlalchemy as sa
from alembic import op

revision = "224_indice_de_conocimiento"
down_revision = "223_retira_gestor_externo"
branch_labels = None
depends_on = None

logger = logging.getLogger("alembic.224")

_TZ = sa.DateTime(timezone=True)


def _org():
    return sa.Column("organization_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"),
                     nullable=False)


#: tabla -> (columnas, únicos, columnas con índice `ix_<tabla>_<col>`). En orden de creación.
TABLAS = {
    "conocimiento_fragmentos": (
        lambda: [
            sa.Column("id", sa.String(36), primary_key=True), _org(),
            sa.Column("fuente", sa.String(20), nullable=False),
            sa.Column("fuente_id", sa.String(36), nullable=False),
            sa.Column("version_id", sa.String(36), nullable=True),
            sa.Column("version_num", sa.Integer(), nullable=True),
            sa.Column("orden", sa.Integer(), nullable=False),
            sa.Column("titulo", sa.String(255), nullable=True),
            sa.Column("texto", sa.Text(), nullable=False),
            sa.Column("pagina", sa.Integer(), nullable=True),
            sa.Column("parrafo", sa.Integer(), nullable=True),
            sa.Column("hoja", sa.String(120), nullable=True),
            sa.Column("segundo_ini", sa.Float(), nullable=True),
            sa.Column("segundo_fin", sa.Float(), nullable=True),
            sa.Column("clasificacion", sa.String(20), nullable=True),
            sa.Column("idioma", sa.String(10), nullable=True),
            sa.Column("huella", sa.String(64), nullable=True),
            sa.Column("embedding", sa.Text(), nullable=True),
            sa.Column("modelo_vector", sa.String(200), nullable=True),
            sa.Column("retirado_en", _TZ, nullable=True),
            sa.Column("created_at", _TZ, server_default=sa.func.now()),
        ],
        [],
        ("organization_id", "version_id"),
    ),
    "conocimiento_indexados": (
        lambda: [
            sa.Column("id", sa.String(36), primary_key=True), _org(),
            sa.Column("fuente", sa.String(20), nullable=False),
            sa.Column("fuente_id", sa.String(36), nullable=False),
            sa.Column("version_id", sa.String(36), nullable=True),
            sa.Column("estado", sa.String(20), nullable=False),
            sa.Column("intentos", sa.Integer(), nullable=False),
            sa.Column("error", sa.String(500), nullable=True),
            sa.Column("fragmentos", sa.Integer(), nullable=False),
            sa.Column("extractor", sa.String(40), nullable=True),
            sa.Column("huella", sa.String(64), nullable=True),
            sa.Column("modelo_vector", sa.String(200), nullable=True),
            sa.Column("indexado_en", _TZ, nullable=True),
            sa.Column("created_at", _TZ, server_default=sa.func.now()),
            sa.Column("updated_at", _TZ, nullable=True),
        ],
        [("uq_conocimiento_indexados_fuente", ("organization_id", "fuente", "fuente_id"))],
        ("organization_id", "estado"),
    ),
    "conocimiento_preguntas": (
        lambda: [
            sa.Column("id", sa.String(36), primary_key=True), _org(),
            sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("canal", sa.String(20), nullable=False),
            sa.Column("pregunta", sa.Text(), nullable=True),
            sa.Column("pregunta_huella", sa.String(64), nullable=True),
            sa.Column("idioma", sa.String(10), nullable=True),
            sa.Column("respuesta", sa.Text(), nullable=True),
            sa.Column("citas", sa.JSON(), nullable=True),
            sa.Column("modo", sa.String(20), nullable=True),
            sa.Column("abstencion", sa.Boolean(), nullable=False),
            sa.Column("busqueda", sa.String(20), nullable=True),
            sa.Column("proveedor", sa.String(100), nullable=True),
            sa.Column("clasificacion_max", sa.String(20), nullable=True),
            sa.Column("ms", sa.Integer(), nullable=True),
            sa.Column("valoracion", sa.Integer(), nullable=True),
            sa.Column("created_at", _TZ, server_default=sa.func.now()),
        ],
        [],
        ("organization_id", "user_id", "created_at"),
    ),
}

#: Índices compuestos extra (los del `__table_args__` del modelo): nombre -> (tabla, columnas).
INDICES_EXTRA = {
    "ix_conocimiento_fragmentos_fuente": ("conocimiento_fragmentos", ["organization_id", "fuente", "fuente_id"]),
}


def _insp():
    return sa.inspect(op.get_bind())


def _tablas() -> set:
    return set(_insp().get_table_names())


def _indices(tabla: str) -> set:
    return {i["name"] for i in _insp().get_indexes(tabla)}


def upgrade() -> None:
    existentes = _tablas()
    for tabla, (columnas, unicos, indices) in TABLAS.items():
        if tabla not in existentes:
            op.create_table(tabla, *columnas(), *[sa.UniqueConstraint(*cols, name=n) for n, cols in unicos])
        hechos = _indices(tabla)
        for col in indices:
            nombre = f"ix_{tabla}_{col}"
            if nombre not in hechos:
                op.create_index(nombre, tabla, [col])
    for nombre, (tabla, cols) in INDICES_EXTRA.items():
        if nombre not in _indices(tabla):
            op.create_index(nombre, tabla, cols)

    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        from app.services.conocimiento import vectores_pg
        vectores_pg.preparar_texto(bind)
        con_vectores = vectores_pg.preparar(bind)
        logger.info("224: índice de conocimiento listo (texto completo; pgvector %s)",
                    "activado" if con_vectores else "no disponible")
    else:
        logger.info("224: índice de conocimiento listo (sin texto completo ni pgvector: %s)", bind.dialect.name)


def downgrade() -> None:
    tablas = _tablas()
    for nombre, (tabla, _) in INDICES_EXTRA.items():
        if tabla in tablas and nombre in _indices(tabla):
            op.drop_index(nombre, table_name=tabla)
    for tabla, (_, _, indices) in reversed(list(TABLAS.items())):
        if tabla not in tablas:
            continue
        hechos = _indices(tabla)
        for col in indices:
            nombre = f"ix_{tabla}_{col}"
            if nombre in hechos:
                op.drop_index(nombre, table_name=tabla)
        op.drop_table(tabla)
