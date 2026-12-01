"""Fusión y retirada de duplicados (F4 del gestor documental, 30-11-2026).

Docs: docs/DOCUMENTOS.md §26 y docs/propuestas/GESTOR_DOCUMENTAL.md (D8, D13; deuda #62).

1. **Una sola base de conocimiento** (deuda #62). Cada fila de `ai_kb_articles` pasa a
   `sd_kb_articles` con el **mismo id** (nada que traducir: quien guardaba el id sigue
   valiendo), número `KB-xxxx` siguiente de su empresa, `is_ai_generated = True`, su categoría libre
   en `categoria_ia`, sus etiquetas (lista JSON → texto con comas), visitas y votos útiles, quién la
   revisó, su ticket de origen y sus fechas; publicada → `published`, si no → `draft`; **nunca
   pública** (no estaba en el portal). Se crea su versión 1. Después se borra `ai_kb_articles`.
   Nada se pierde: lo único que no se copia es su vector (`embedding`/`embedding_text`), que se
   rehace en el índice común.
2. **Vectores de la KB fuera de la tabla**: se borran `sd_kb_articles.embedding` (JSON) y
   `embedding_vec` (pgvector, migración 116) con sus índices HNSW `ix_sd_kb_embedding_vec_<d>`.
   La búsqueda por significado de la KB va al índice común (fuente `kb`); los artículos se indexan
   solos con la tarea `conocimiento-reintentar` (reindexado inicial: lo que no está en
   `conocimiento_indexados`).
3. **D13**: lo que quede en las 5 FK de `documents` (`project_id`, `client_id`, `milestone_id`,
   `task_id`, `ticket_id`) se copia a `documentos_enlaces` (si falta) y la `category` de un
   documento sin tipo se convierte en el tipo de esa clave de su empresa; después se borran las 6
   columnas, sus índices (`ix_documents_project_created`, `ix_documents_client_created`) y, en
   PostgreSQL, el tipo enumerado `documentcategory`.
4. **Conector antiguo**: se borran `enlaces_documentales` y `carpetas_documentales` (las dejó la
   F0 sin filas). Si alguna tuviera filas no se borra (se avisa en el registro): no se pierde nada.
5. Columnas nuevas: `notebooks.en_indice` (D8: el dueño activa el índice; falso por defecto),
   `sd_kb_articles.is_ai_generated` y `categoria_ia`, `conocimiento_preguntas.valoracion_comentario`
   y `valorada_en` (valoración de respuestas).

Idempotente (mira cada tabla y columna antes) y compatible con SQLite y PostgreSQL. Deshacer:
vuelven las columnas y las tablas; las FK se rellenan con el primer enlace de cada ficha, la
categoría con la clave del tipo, y los artículos `is_ai_generated` vuelven a `ai_kb_articles` (mismo
id). Los vectores no vuelven (se rehacen).

Revision ID: 226_fusion_de_conocimiento
Revises: 225_auditorias (Auditorías F0, en paralelo; antes, 224_indice_de_conocimiento)
"""
import json
import logging
import re
import uuid
from datetime import datetime, timezone

import sqlalchemy as sa
from alembic import op

revision = "226_fusion_de_conocimiento"
down_revision = "225_auditorias"
branch_labels = None
depends_on = None

logger = logging.getLogger("alembic.226")

#: Columnas retiradas de `documents` (D13) -> entidad del enlace.
FK_DE_FICHA = {"project_id": "project", "client_id": "client", "milestone_id": "milestone",
               "task_id": "task", "ticket_id": "ticket"}
#: A qué tabla apuntaba cada una (para deshacer).
FK_TABLA = {"project_id": "projects", "client_id": "clients", "milestone_id": "project_milestones",
            "task_id": "tasks", "ticket_id": "sd_tickets"}
CATEGORIAS = ("contract", "deliverable", "proposal", "sop", "requirements", "meeting_notes", "legal", "other")
INDICES_DOCUMENTS = ("ix_documents_project_created", "ix_documents_client_created")


def _insp():
    return sa.inspect(op.get_bind())


def _tablas() -> set:
    return set(_insp().get_table_names())


def _columnas(tabla: str) -> set:
    return {c["name"] for c in _insp().get_columns(tabla)} if tabla in _tablas() else set()


def _indices(tabla: str) -> set:
    return {i["name"] for i in _insp().get_indexes(tabla)} if tabla in _tablas() else set()


def _ahora():
    return datetime.now(timezone.utc)


def _postgres() -> bool:
    return op.get_bind().dialect.name == "postgresql"


def _anadir(tabla: str, *columnas: sa.Column) -> None:
    faltan = [c for c in columnas if c.name not in _columnas(tabla)]
    if tabla in _tablas() and faltan:
        with op.batch_alter_table(tabla) as b:
            for c in faltan:
                b.add_column(c)


def _quitar(tabla: str, *nombres: str) -> None:
    hay = [n for n in nombres if n in _columnas(tabla)]
    if hay:
        with op.batch_alter_table(tabla) as b:
            for n in hay:
                b.drop_column(n)


# ── 1. Una sola KB ────────────────────────────────────────────────────────────

def _siguiente_numero(bind, org: str, cache: dict) -> str:
    if org not in cache:
        mayor = 0
        for (n,) in bind.execute(sa.text("SELECT number FROM sd_kb_articles WHERE organization_id = :o"), {"o": org}):
            m = re.search(r"(\d+)$", n or "")
            if m:
                mayor = max(mayor, int(m.group(1)))
        cache[org] = mayor
    cache[org] += 1
    return f"KB-{cache[org]:04d}"


def _etiquetas(texto) -> str | None:
    try:
        lista = json.loads(texto) if texto else []
    except (TypeError, ValueError):
        lista = [texto]
    if isinstance(lista, str):
        lista = [lista]
    limpio = ",".join(str(t).strip().replace(",", " ") for t in (lista or []) if str(t).strip())
    return limpio[:500] or None


def _fusionar_kb(bind) -> int:
    if "ai_kb_articles" not in _tablas() or "sd_kb_articles" not in _tablas():
        return 0
    cache: dict = {}
    n = 0
    # 30-11-2026: una base que subió migración a migración (el Postgres de Docker) no tiene
    # ai_kb_articles.organization_id (solo existía si la base se creó desde los modelos). Entonces
    # la empresa sale del ticket de origen o del revisor; sin empresa deducible la fila no se copia
    # y _retirar_ai_kb no borra la tabla (avisa).
    if "organization_id" in {c["name"] for c in sa.inspect(bind).get_columns("ai_kb_articles")}:
        empresa = "a.organization_id"
    else:
        empresa = ("COALESCE((SELECT t.organization_id FROM sd_tickets t WHERE t.id = a.source_ticket_id), "
                   "(SELECT u.organization_id FROM users u WHERE u.id = a.reviewed_by))")
    filas = list(bind.execute(sa.text(
        f"SELECT a.id, {empresa} AS organization_id, a.source_ticket_id, a.title, a.content, a.tags, a.category, "
        "a.view_count, a.helpful_votes, a.is_published, a.reviewed_by, a.created_at, a.updated_at "
        "FROM ai_kb_articles a")).mappings())
    for a in filas:
        if not a["organization_id"]:
            logger.warning("226: artículo %s de la KB de IA sin empresa deducible: no se copia", a["id"])
            continue
        if bind.execute(sa.text("SELECT 1 FROM sd_kb_articles WHERE id = :i"), {"i": a["id"]}).first():
            continue                                    # ya fusionada (segunda pasada)
        estado = "published" if a["is_published"] else "draft"
        creada = a["created_at"] or _ahora()
        datos = {
            "id": a["id"], "o": a["organization_id"], "num": _siguiente_numero(bind, a["organization_id"], cache),
            "t": (a["title"] or "")[:500], "b": a["content"] or "", "tags": _etiquetas(a["tags"]), "st": estado,
            "cat": (a["category"] or None) and str(a["category"])[:100], "tk": a["source_ticket_id"],
            "vc": a["view_count"] or 0, "hc": a["helpful_votes"] or 0, "rv": a["reviewed_by"],
            "c": creada, "u": a["updated_at"], "p": (a["updated_at"] or creada) if estado == "published" else None,
        }
        # El enum de estado en PostgreSQL (`kbstatus`) acepta el texto con CAST implícito del literal.
        bind.execute(sa.text(
            "INSERT INTO sd_kb_articles (id, organization_id, number, title, body, summary, status, tags, is_public, "
            "created_from_ticket_id, view_count, deflection_count, helpful_count, not_helpful_count, reviewer_id, "
            "created_at, updated_at, published_at, is_ai_generated, categoria_ia) VALUES (:id, :o, :num, :t, :b, NULL, "
            + ("CAST(:st AS kbstatus)" if _postgres() else ":st")
            + ", :tags, :f, :tk, :vc, 0, :hc, 0, :rv, :c, :u, :p, :v, :cat)"),
            {**datos, "f": False, "v": True})
        bind.execute(sa.text(
            "INSERT INTO sd_kb_article_versions (id, organization_id, article_id, version, title, body, summary, tags, "
            "status, change_note, changed_by_user_id, created_at) VALUES (:vid, :o, :id, 1, :t, :b, NULL, :tags, "
            + ("CAST(:st AS kbstatus)" if _postgres() else ":st")
            + ", :nota, :rv, :c)"),
            {**datos, "vid": str(uuid.uuid4()), "nota": "fusionado desde la KB de IA (migración 226)"})
        n += 1
    return n


def _retirar_ai_kb(bind) -> None:
    if "ai_kb_articles" not in _tablas():
        return
    quedan = bind.execute(sa.text(
        "SELECT COUNT(*) FROM ai_kb_articles a WHERE NOT EXISTS (SELECT 1 FROM sd_kb_articles s WHERE s.id = a.id)"
    )).scalar() or 0
    if quedan:
        logger.warning("226: %s artículos de la KB de IA sin fusionar: no se borra ai_kb_articles", quedan)
        return
    op.drop_table("ai_kb_articles")


def _retirar_vectores_de_la_kb(bind) -> None:
    if "sd_kb_articles" not in _tablas():
        return
    if _postgres():
        for nombre in _indices("sd_kb_articles"):
            if nombre.startswith("ix_sd_kb_embedding_vec_"):
                op.drop_index(nombre, table_name="sd_kb_articles")
        bind.execute(sa.text("ALTER TABLE sd_kb_articles DROP COLUMN IF EXISTS embedding_vec"))
    _quitar("sd_kb_articles", "embedding")


# ── 3. D13 ────────────────────────────────────────────────────────────────────

def _documentos_a_enlaces(bind) -> dict:
    cuenta = {"enlaces": 0, "tipos": 0}
    hay = _columnas("documents")
    fks = [c for c in FK_DE_FICHA if c in hay]
    con_categoria = "category" in hay
    if not fks and not con_categoria:
        return cuenta
    columnas = ", ".join(["id", "organization_id", "created_by", "tipo_id"] + fks + (["category"] if con_categoria else []))
    for d in bind.execute(sa.text(f"SELECT {columnas} FROM documents")).mappings().all():  # noqa: S608
        for col in fks:
            valor = d[col]
            if not valor:
                continue
            existe = bind.execute(sa.text(
                "SELECT 1 FROM documentos_enlaces WHERE organization_id = :o AND documento_id = :d AND entidad = :e "
                "AND entidad_id = :i"), {"o": d["organization_id"], "d": d["id"], "e": FK_DE_FICHA[col], "i": valor}).first()
            if existe is None:
                bind.execute(sa.text(
                    "INSERT INTO documentos_enlaces (id, organization_id, documento_id, entidad, entidad_id, created_by, "
                    "created_at) VALUES (:id, :o, :d, :e, :i, :u, :t)"),
                    {"id": str(uuid.uuid4()), "o": d["organization_id"], "d": d["id"], "e": FK_DE_FICHA[col],
                     "i": valor, "u": d["created_by"], "t": _ahora()})
                cuenta["enlaces"] += 1
        if con_categoria and not d["tipo_id"]:
            clave = str(d["category"] or "other").split(".")[-1]
            tipo = bind.execute(sa.text(
                "SELECT id FROM documentos_tipos WHERE organization_id = :o AND clave IN (:c, 'other') "
                "ORDER BY CASE WHEN clave = :c THEN 0 ELSE 1 END"), {"o": d["organization_id"], "c": clave}).first()
            if tipo is not None:
                bind.execute(sa.text("UPDATE documents SET tipo_id = :t WHERE id = :i"), {"t": tipo[0], "i": d["id"]})
                cuenta["tipos"] += 1
    return cuenta


def _retirar_columnas_de_documents(bind) -> None:
    for nombre in INDICES_DOCUMENTS:
        if nombre in _indices("documents"):
            op.drop_index(nombre, table_name="documents")
    for col in list(FK_DE_FICHA) + ["category"]:
        ix = f"ix_documents_{col}"
        if ix in _indices("documents"):
            op.drop_index(ix, table_name="documents")
    _quitar("documents", *FK_DE_FICHA, "category")
    if _postgres():
        bind.execute(sa.text("DROP TYPE IF EXISTS documentcategory"))


# ── 4. Conector antiguo ───────────────────────────────────────────────────────

def _retirar_conector_antiguo(bind) -> None:
    for tabla in ("enlaces_documentales", "carpetas_documentales"):
        if tabla not in _tablas():
            continue
        filas = bind.execute(sa.text(f"SELECT COUNT(*) FROM {tabla}")).scalar() or 0  # noqa: S608
        if filas:
            logger.warning("226: %s tiene %s filas: no se borra (revisar a mano)", tabla, filas)
            continue
        op.drop_table(tabla)


# ── Alembic ───────────────────────────────────────────────────────────────────

def upgrade() -> None:
    bind = op.get_bind()
    _anadir("sd_kb_articles",
            sa.Column("is_ai_generated", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("categoria_ia", sa.String(100), nullable=True))
    _anadir("notebooks", sa.Column("en_indice", sa.Boolean(), nullable=False, server_default=sa.false()))
    _anadir("conocimiento_preguntas",
            sa.Column("valoracion_comentario", sa.Text(), nullable=True),
            sa.Column("valorada_en", sa.DateTime(timezone=True), nullable=True))
    fusionados = _fusionar_kb(bind)
    _retirar_ai_kb(bind)
    _retirar_vectores_de_la_kb(bind)
    cuenta = _documentos_a_enlaces(bind) if {"documents", "documentos_enlaces"} <= _tablas() else {}
    if "documents" in _tablas():
        _retirar_columnas_de_documents(bind)
    _retirar_conector_antiguo(bind)
    logger.info("226: KB de IA fusionada: %s artículos; D13: %s", fusionados, cuenta)


def _recrear_ai_kb() -> None:
    if "ai_kb_articles" in _tablas():
        return
    op.create_table(
        "ai_kb_articles",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("organization_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"),
                  nullable=False, index=True),
        sa.Column("source_ticket_id", sa.String(36), sa.ForeignKey("sd_tickets.id", ondelete="SET NULL"),
                  nullable=True, index=True),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("tags", sa.Text(), nullable=True),
        sa.Column("category", sa.String(100), nullable=True),
        sa.Column("embedding_text", sa.Text(), nullable=True),
        sa.Column("embedding", sa.Text(), nullable=True),
        sa.Column("view_count", sa.Integer(), nullable=True),
        sa.Column("helpful_votes", sa.Integer(), nullable=True),
        sa.Column("is_published", sa.Boolean(), nullable=True),
        sa.Column("is_ai_generated", sa.Boolean(), nullable=True),
        sa.Column("reviewed_by", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True,
                  index=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    bind = op.get_bind()
    # 4. Las tablas del conector antiguo vuelven vacías (como las dejó la F0).
    if "enlaces_documentales" not in _tablas():
        op.create_table(
            "enlaces_documentales",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("organization_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"),
                      nullable=False, index=True),
            sa.Column("entidad", sa.String(40), nullable=False), sa.Column("entidad_id", sa.String(64), nullable=False),
            sa.Column("document_id", sa.String(64), nullable=False), sa.Column("titulo", sa.String(500), nullable=False),
            sa.Column("mime_type", sa.String(120)), sa.Column("tamano", sa.Integer()),
            sa.Column("origen", sa.String(20), nullable=False), sa.Column("nota", sa.String(500)),
            sa.Column("created_by", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL"), index=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False))
    if "carpetas_documentales" not in _tablas():
        op.create_table(
            "carpetas_documentales",
            sa.Column("id", sa.String(36), primary_key=True),
            sa.Column("organization_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"),
                      nullable=False, index=True),
            sa.Column("entidad", sa.String(40), nullable=False), sa.Column("entidad_id", sa.String(64), nullable=False),
            sa.Column("folder_id", sa.String(64), nullable=False), sa.Column("area_id", sa.String(64), nullable=False),
            sa.Column("ruta", sa.String(1000)),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False))

    # 3. D13 al revés: columnas, primer enlace de cada ficha y la categoría desde el tipo.
    if "documents" in _tablas():
        enum = sa.Enum(*CATEGORIAS, name="documentcategory")
        if _postgres():
            enum.create(bind, checkfirst=True)
        _anadir("documents", *[sa.Column(c, sa.String(36), sa.ForeignKey(f"{FK_TABLA[c]}.id", ondelete="SET NULL"),
                                         nullable=True) for c in FK_DE_FICHA],
                sa.Column("category", enum, nullable=True))
        for col, entidad in FK_DE_FICHA.items():
            bind.execute(sa.text(
                f"UPDATE documents SET {col} = (SELECT e.entidad_id FROM documentos_enlaces e "  # noqa: S608
                "WHERE e.documento_id = documents.id AND e.entidad = :e ORDER BY e.created_at LIMIT 1)"), {"e": entidad})
        bind.execute(sa.text(
            "UPDATE documents SET category = "
            + ("CAST(" if _postgres() else "")
            + "COALESCE((SELECT t.clave FROM documentos_tipos t WHERE t.id = documents.tipo_id AND t.clave IN ("
            + ", ".join(f"'{c}'" for c in CATEGORIAS) + ")), 'other')"
            + (" AS documentcategory)" if _postgres() else "")))
        for col in list(FK_DE_FICHA) + ["category"]:
            if f"ix_documents_{col}" not in _indices("documents"):
                op.create_index(f"ix_documents_{col}", "documents", [col])
        if "ix_documents_project_created" not in _indices("documents"):
            op.create_index("ix_documents_project_created", "documents", ["project_id", "created_at"])
        if "ix_documents_client_created" not in _indices("documents"):
            op.create_index("ix_documents_client_created", "documents", ["client_id", "created_at"])

    # 1-2. La KB de IA vuelve a su tabla (mismos ids); los vectores no (se rehacen).
    _anadir("sd_kb_articles", sa.Column("embedding", sa.Text(), nullable=True))
    _recrear_ai_kb()
    if "is_ai_generated" in _columnas("sd_kb_articles"):
        for a in bind.execute(sa.text(
                "SELECT id, organization_id, created_from_ticket_id, title, body, tags, categoria_ia, view_count, "
                "helpful_count, status, reviewer_id, created_at, updated_at FROM sd_kb_articles "
                "WHERE is_ai_generated = :v"), {"v": True}).mappings().all():
            bind.execute(sa.text(
                "INSERT INTO ai_kb_articles (id, organization_id, source_ticket_id, title, content, tags, category, "
                "view_count, helpful_votes, is_published, is_ai_generated, reviewed_by, created_at, updated_at) "
                "VALUES (:id, :o, :tk, :t, :b, :tags, :cat, :vc, :hc, :pub, :v, :rv, :c, :u)"),
                {"id": a["id"], "o": a["organization_id"], "tk": a["created_from_ticket_id"], "t": (a["title"] or "")[:255],
                 "b": a["body"] or "", "tags": json.dumps([t for t in (a["tags"] or "").split(",") if t]),
                 "cat": a["categoria_ia"], "vc": a["view_count"], "hc": a["helpful_count"],
                 "pub": str(a["status"]).split(".")[-1] == "published", "v": True, "rv": a["reviewer_id"],
                 "c": a["created_at"], "u": a["updated_at"]})
            bind.execute(sa.text("DELETE FROM sd_kb_article_versions WHERE article_id = :i"), {"i": a["id"]})
            bind.execute(sa.text("DELETE FROM sd_kb_articles WHERE id = :i"), {"i": a["id"]})
    _quitar("conocimiento_preguntas", "valorada_en", "valoracion_comentario")
    _quitar("notebooks", "en_indice")
    _quitar("sd_kb_articles", "categoria_ia", "is_ai_generated")
