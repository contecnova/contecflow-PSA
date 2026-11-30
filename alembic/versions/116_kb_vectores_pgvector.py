"""Vectores de la base de conocimiento en pgvector, si el Postgres lo tiene.

Auditoria 2026-11: la busqueda por vectores comparaba en Python contra todos
los articulos. Si la extension `vector` esta disponible, se crea la columna
`sd_kb_articles.embedding_vec` y se rellena con los vectores guardados; si no
(la imagen `postgres:16-alpine` no la trae), no se hace nada y la busqueda
sigue en Python. (El servicio de entonces se retiró en la 226; la lógica va aquí dentro.)
"""
from typing import Union

import sqlalchemy as sa
from alembic import op

revision: str = "116_kb_vectores_pgvector"
down_revision: Union[str, None] = "115_uc_plazo_de_respuesta"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 30-11-2026: autónoma. Antes importaba app/services/service_desk/kb_vectores.py, que la
    # fusión de conocimiento (226) retiró; una base que aún no tenía la 116 ya no migraba.
    # Misma lógica que entonces; la 226 borra después esta columna y sus índices.
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return
    if not bind.execute(sa.text("SELECT 1 FROM pg_available_extensions WHERE name = 'vector'")).first():
        return
    bind.execute(sa.text("CREATE EXTENSION IF NOT EXISTS vector"))
    bind.execute(sa.text("ALTER TABLE sd_kb_articles ADD COLUMN IF NOT EXISTS embedding_vec vector"))
    bind.execute(sa.text("UPDATE sd_kb_articles SET embedding_vec = CAST(embedding AS vector) "
                         "WHERE embedding IS NOT NULL AND embedding_vec IS NULL"))
    dimensiones = sorted(d for (d,) in bind.execute(sa.text(
        "SELECT DISTINCT vector_dims(embedding_vec) FROM sd_kb_articles WHERE embedding_vec IS NOT NULL")) if d)
    for d in dimensiones:
        bind.execute(sa.text(
            f"CREATE INDEX IF NOT EXISTS ix_sd_kb_embedding_vec_{int(d)} ON sd_kb_articles "
            f"USING hnsw ((embedding_vec::vector({int(d)})) vector_cosine_ops)"))


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql" and any(
            c["name"] == "embedding_vec" for c in sa.inspect(bind).get_columns("sd_kb_articles")):
        op.drop_column("sd_kb_articles", "embedding_vec")
