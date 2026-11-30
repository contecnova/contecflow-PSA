"""Gestor documental F1: árbol con permisos heredados, tipos, papelera, estados de versión (30-11-2026).

Docs: docs/DOCUMENTOS.md (manual técnico) y docs/propuestas/GESTOR_DOCUMENTAL.md §5.2 (opción B,
decisiones del usuario del 30-11-2026).

Tablas nuevas (modelo `app/models/documents.py`), con `organization_id` NOT NULL (la RLS la aplica
`env.py` tras el `upgrade`) y los únicos encabezados por la empresa:

- `documentos_tipos`: tipos documentales por empresa (nombres es/en/zh, metadatos, clasificación
  mínima, retención, disposición, aprobación, revisión periódica). Único (empresa, clave).
- `documentos_carpetas`: el árbol (`ruta` materializada, `hereda_permisos`, clasificación y
  retención propias o heredadas, papelera). Único (empresa, entidad, entidad_id).
- `documentos_permisos`: concesiones sobre carpetas (persona, rol, departamento o equipo; lector,
  editor, administrador; `denegar` para las excepciones).
- `documentos_enlaces`: documento ↔ ficha (D13). Único (empresa, documento, entidad, entidad_id).

Columnas nuevas: `documents` (carpeta, tipo, metadatos, clasificación, papelera, revisión,
disposición, estado del índice), `document_versions` (estado, vigencia, huella, quién envió y
aprobó) y `document_permissions` (equipo, denegar).

Datos (idempotente, sin perder versiones ni permisos ni ampliar accesos):

1. Por empresa: los 8 tipos de la categoría fija (misma clave, nombres es/en/zh) y la carpeta
   raíz (`entidad = organizacion`). Sin concesiones nuevas: nadie ve más que antes.
2. Cada documento sin carpeta va a la de su proyecto (dentro de «Proyectos»), si no a la de su
   cliente (dentro de «Clientes»), si no a la raíz. Su tipo, el de su categoría.
3. Versiones: la última queda vigente (o en aprobación / borrador si el documento tenía la
   aprobación pendiente / rechazada); las anteriores, obsoletas.
4. Las 5 FK (proyecto, cliente, hito, tarea, ticket) se copian a `documentos_enlaces`; las FK se
   quedan una versión (lectura compatible; su retirada es de F4).
5. `document_permissions` no cambia de filas (gana dos columnas con valor por defecto).

Compatible con SQLite y Postgres. Deshacer: quita columnas y tablas nuevas (los documentos y sus
versiones y permisos siguen como antes; las carpetas, tipos y enlaces se pierden).

Revision ID: 222_gestor_documental
Revises: 221_informes_y_programas_unicos
"""
import json
import logging
import uuid
from datetime import datetime, timezone

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
from alembic import op

revision = "222_gestor_documental"
down_revision = "221_informes_y_programas_unicos"
branch_labels = None
depends_on = None

logger = logging.getLogger("alembic.222")

_TZ = sa.DateTime(timezone=True)


def _org():
    return sa.Column("organization_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"),
                     nullable=False)


def _usuario(nombre: str):
    return sa.Column(nombre, sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)


#: tabla -> (columnas, únicos, columnas con índice `ix_<tabla>_<col>`). En orden de creación.
TABLAS = {
    "documentos_tipos": (
        lambda: [
            sa.Column("id", sa.String(36), primary_key=True), _org(),
            sa.Column("clave", sa.String(60), nullable=False),
            sa.Column("nombres", sa.JSON(), nullable=False),
            sa.Column("descripciones", sa.JSON(), nullable=True),
            sa.Column("campos", sa.JSON(), nullable=True),
            sa.Column("clasificacion_minima", sa.String(20), nullable=True),
            sa.Column("retencion_dias", sa.Integer(), nullable=True),
            sa.Column("disposicion", sa.String(20), nullable=False, server_default="papelera"),
            sa.Column("requiere_aprobacion", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("flujo_aprobacion_id", sa.String(36),
                      sa.ForeignKey("approval_workflows.id", ondelete="SET NULL"), nullable=True),
            sa.Column("revision_meses", sa.Integer(), nullable=True),
            sa.Column("activo", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("orden", sa.Integer(), nullable=False, server_default="0"),
            _usuario("created_by"),
            sa.Column("created_at", _TZ, server_default=sa.func.now()),
            sa.Column("updated_at", _TZ, nullable=True),
        ],
        [("uq_documentos_tipos_org_clave", ("organization_id", "clave"))],
        ("organization_id",),
    ),
    "documentos_carpetas": (
        lambda: [
            sa.Column("id", sa.String(36), primary_key=True), _org(),
            sa.Column("padre_id", sa.String(36), sa.ForeignKey("documentos_carpetas.id", ondelete="CASCADE"),
                      nullable=True),
            sa.Column("nombre", sa.String(255), nullable=False),
            sa.Column("ruta", sa.String(2000), nullable=False),
            sa.Column("profundidad", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("tipo_por_defecto_id", sa.String(36),
                      sa.ForeignKey("documentos_tipos.id", ondelete="SET NULL"), nullable=True),
            sa.Column("clasificacion", sa.String(20), nullable=True),
            sa.Column("retencion_dias", sa.Integer(), nullable=True),
            sa.Column("hereda_permisos", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("entidad", sa.String(30), nullable=True),
            sa.Column("entidad_id", sa.String(36), nullable=True),
            sa.Column("eliminado_en", _TZ, nullable=True),
            _usuario("eliminado_por"),
            sa.Column("eliminado_lote", sa.String(36), nullable=True),
            _usuario("created_by"),
            sa.Column("created_at", _TZ, server_default=sa.func.now()),
            sa.Column("updated_at", _TZ, nullable=True),
        ],
        [("uq_documentos_carpetas_org_entidad", ("organization_id", "entidad", "entidad_id"))],
        ("organization_id", "padre_id", "ruta", "eliminado_en", "eliminado_lote"),
    ),
    "documentos_permisos": (
        lambda: [
            sa.Column("id", sa.String(36), primary_key=True), _org(),
            sa.Column("carpeta_id", sa.String(36), sa.ForeignKey("documentos_carpetas.id", ondelete="CASCADE"),
                      nullable=False),
            sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=True),
            sa.Column("role", sa.String(40), nullable=True),
            sa.Column("department", sa.String(100), nullable=True),
            sa.Column("team", sa.String(100), nullable=True),
            # postgresql.ENUM y no sa.Enum: con sa.Enum, create_type=False se ignora y en Postgres
            # falla «type documentaccesslevel already exists» (lo crea la 001). En SQLite es texto.
            sa.Column("access_level", postgresql.ENUM("viewer", "editor", "admin", name="documentaccesslevel",
                                                      create_type=False), nullable=False),
            sa.Column("denegar", sa.Boolean(), nullable=False, server_default=sa.false()),
            _usuario("granted_by"),
            sa.Column("granted_at", _TZ, server_default=sa.func.now()),
            sa.Column("expires_at", _TZ, nullable=True),
        ],
        [],
        ("organization_id", "carpeta_id", "user_id"),
    ),
    "documentos_enlaces": (
        lambda: [
            sa.Column("id", sa.String(36), primary_key=True), _org(),
            sa.Column("documento_id", sa.String(36), sa.ForeignKey("documents.id", ondelete="CASCADE"),
                      nullable=False),
            sa.Column("entidad", sa.String(30), nullable=False),
            sa.Column("entidad_id", sa.String(36), nullable=False),
            _usuario("created_by"),
            sa.Column("created_at", _TZ, server_default=sa.func.now()),
        ],
        [("uq_documentos_enlaces", ("organization_id", "documento_id", "entidad", "entidad_id"))],
        ("organization_id", "documento_id"),
    ),
}

#: Índices compuestos extra: nombre -> (tabla, columnas).
INDICES_EXTRA = {
    "ix_documentos_enlaces_entidad": ("documentos_enlaces", ["organization_id", "entidad", "entidad_id"]),
}

#: Columnas nuevas por tabla existente: (nombre, fábrica de columna, con índice).
COLUMNAS = {
    "documents": [
        ("carpeta_id", lambda: sa.Column("carpeta_id", sa.String(36), sa.ForeignKey(
            "documentos_carpetas.id", ondelete="SET NULL", name="fk_documents_carpeta_id"), nullable=True), True),
        ("tipo_id", lambda: sa.Column("tipo_id", sa.String(36), sa.ForeignKey(
            "documentos_tipos.id", ondelete="SET NULL", name="fk_documents_tipo_id"), nullable=True), True),
        ("metadatos", lambda: sa.Column("metadatos", sa.JSON(), nullable=True), False),
        ("clasificacion", lambda: sa.Column("clasificacion", sa.String(20), nullable=True), False),
        ("eliminado_en", lambda: sa.Column("eliminado_en", _TZ, nullable=True), True),
        ("eliminado_por", lambda: sa.Column("eliminado_por", sa.String(36), sa.ForeignKey(
            "users.id", ondelete="SET NULL", name="fk_documents_eliminado_por"), nullable=True), False),
        ("eliminado_lote", lambda: sa.Column("eliminado_lote", sa.String(36), nullable=True), True),
        ("estado_indice", lambda: sa.Column("estado_indice", sa.String(20), nullable=True), False),
        ("proxima_revision", lambda: sa.Column("proxima_revision", sa.Date(), nullable=True), True),
        ("revision_avisada_en", lambda: sa.Column("revision_avisada_en", _TZ, nullable=True), False),
        ("disposicion_pendiente_desde", lambda: sa.Column("disposicion_pendiente_desde", _TZ, nullable=True), False),
        ("conservar_hasta", lambda: sa.Column("conservar_hasta", sa.Date(), nullable=True), False),
    ],
    "document_versions": [
        ("estado", lambda: sa.Column("estado", sa.String(20), nullable=False, server_default="vigente"), True),
        ("vigente_desde", lambda: sa.Column("vigente_desde", _TZ, nullable=True), False),
        ("obsoleto_desde", lambda: sa.Column("obsoleto_desde", _TZ, nullable=True), False),
        ("huella", lambda: sa.Column("huella", sa.String(64), nullable=True), False),
        ("enviada_por", lambda: sa.Column("enviada_por", sa.String(36), sa.ForeignKey(
            "users.id", ondelete="SET NULL", name="fk_document_versions_enviada_por"), nullable=True), False),
        ("aprobada_por", lambda: sa.Column("aprobada_por", sa.String(36), sa.ForeignKey(
            "users.id", ondelete="SET NULL", name="fk_document_versions_aprobada_por"), nullable=True), False),
        ("aprobada_en", lambda: sa.Column("aprobada_en", _TZ, nullable=True), False),
    ],
    "document_permissions": [
        ("team", lambda: sa.Column("team", sa.String(100), nullable=True), True),
        ("denegar", lambda: sa.Column("denegar", sa.Boolean(), nullable=False, server_default=sa.false()), False),
    ],
}

#: Los 8 valores de la categoría fija, como tipos sembrados (misma clave: los flujos de
#: aprobación por categoría siguen encontrándose). Igual que `app/services/documentos/tipos.py`.
TIPOS_DE_FABRICA = [
    ("contract", {"es": "Contrato", "en": "Contract", "zh": "合同"}),
    ("deliverable", {"es": "Entregable", "en": "Deliverable", "zh": "交付物"}),
    ("proposal", {"es": "Propuesta", "en": "Proposal", "zh": "提案"}),
    ("sop", {"es": "Procedimiento", "en": "Procedure", "zh": "操作规程"}),
    ("requirements", {"es": "Requisitos", "en": "Requirements", "zh": "需求"}),
    ("meeting_notes", {"es": "Acta de reunión", "en": "Meeting minutes", "zh": "会议纪要"}),
    ("legal", {"es": "Legal", "en": "Legal", "zh": "法律文件"}),
    ("other", {"es": "Otro", "en": "Other", "zh": "其他"}),
]

#: Nombres de las carpetas sembradas, en el idioma de la empresa (`organizations.locale`).
NOMBRES = {
    "proyectos": {"es": "Proyectos", "en": "Projects", "zh": "项目"},
    "clientes": {"es": "Clientes", "en": "Clients", "zh": "客户"},
    "raiz": {"es": "Documentos", "en": "Documents", "zh": "文档"},
}

#: FK de `documents` que pasan a enlaces (D13): columna -> entidad.
ENLACES = {"project_id": "project", "client_id": "client", "milestone_id": "milestone",
           "task_id": "task", "ticket_id": "ticket"}


def _insp():
    return sa.inspect(op.get_bind())


def _tablas() -> set:
    return set(_insp().get_table_names())


def _columnas(tabla: str) -> set:
    return {c["name"] for c in _insp().get_columns(tabla)}


def _indices(tabla: str) -> set:
    return {i["name"] for i in _insp().get_indexes(tabla)}


def _ahora():
    return datetime.now(timezone.utc)


# ── Esquema ───────────────────────────────────────────────────────────────────

def _crear_tablas() -> None:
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


def _anadir_columnas() -> None:
    tablas = _tablas()
    for tabla, columnas in COLUMNAS.items():
        if tabla not in tablas:
            continue
        hay = _columnas(tabla)
        faltan = [(n, f, i) for n, f, i in columnas if n not in hay]
        if faltan:
            with op.batch_alter_table(tabla) as b:
                for _, fabrica, _ in faltan:
                    b.add_column(fabrica())
        hechos = _indices(tabla)
        for nombre, _, con_indice in columnas:
            ix = f"ix_{tabla}_{nombre}"
            if con_indice and ix not in hechos:
                op.create_index(ix, tabla, [nombre])


# ── Datos ─────────────────────────────────────────────────────────────────────

def _idioma(locale) -> str:
    base = (locale or "es").split("-")[0].split("_")[0].lower()
    return base if base in ("es", "en", "zh") else "es"


def _carpeta(bind, org, padre, nombre, entidad, entidad_id, cache) -> str:
    """La carpeta (empresa, entidad, entidad_id); la crea si no existe. Devuelve su id."""
    clave = (org, entidad, entidad_id)
    if clave in cache:
        return cache[clave]
    fila = bind.execute(sa.text(
        "SELECT id FROM documentos_carpetas WHERE organization_id = :o AND entidad = :e AND entidad_id = :i"),
        {"o": org, "e": entidad, "i": entidad_id}).first()
    if fila is not None:
        cache[clave] = fila[0]
        return fila[0]
    nuevo = str(uuid.uuid4())
    if padre is None:
        ruta, profundidad = f"/{nuevo}/", 0
    else:
        ruta_padre, prof_padre = bind.execute(sa.text(
            "SELECT ruta, profundidad FROM documentos_carpetas WHERE id = :p"), {"p": padre}).first()
        ruta, profundidad = f"{ruta_padre}{nuevo}/", int(prof_padre or 0) + 1
    bind.execute(sa.text(
        "INSERT INTO documentos_carpetas (id, organization_id, padre_id, nombre, ruta, profundidad, "
        "hereda_permisos, entidad, entidad_id, created_at) "
        "VALUES (:id, :o, :p, :n, :r, :d, :h, :e, :i, :c)"),
        {"id": nuevo, "o": org, "p": padre, "n": (nombre or "-")[:255], "r": ruta, "d": profundidad,
         "h": True, "e": entidad, "i": entidad_id, "c": _ahora()})
    cache[clave] = nuevo
    return nuevo


def _sembrar_tipos(bind, org) -> dict:
    hay = {c: i for c, i in bind.execute(sa.text(
        "SELECT clave, id FROM documentos_tipos WHERE organization_id = :o"), {"o": org})}
    for orden, (clave, nombres) in enumerate(TIPOS_DE_FABRICA):
        if clave in hay:
            continue
        nuevo = str(uuid.uuid4())
        bind.execute(sa.text(
            "INSERT INTO documentos_tipos (id, organization_id, clave, nombres, disposicion, requiere_aprobacion, "
            "activo, orden, created_at) VALUES (:id, :o, :c, :n, 'papelera', :ra, :ac, :ord, :t)"),
            {"id": nuevo, "o": org, "c": clave, "n": json.dumps(nombres, ensure_ascii=False), "ra": False,
             "ac": True, "ord": orden, "t": _ahora()})
        hay[clave] = nuevo
    return hay


def _nombre(bind, tabla: str, ident) -> str:
    fila = bind.execute(sa.text(f"SELECT name FROM {tabla} WHERE id = :i"), {"i": ident}).first()  # noqa: S608
    return (fila[0] if fila and fila[0] else str(ident))


def _migrar_documentos(bind) -> dict:
    cuenta = {"tipos": 0, "carpetas": 0, "documentos": 0, "enlaces": 0, "versiones": 0}
    orgs = list(bind.execute(sa.text("SELECT id, locale FROM organizations")))
    cache: dict = {}
    tipos: dict = {}
    raices: dict = {}
    for org, locale in orgs:
        idioma = _idioma(locale)
        tipos[org] = _sembrar_tipos(bind, org)
        raices[org] = (_carpeta(bind, org, None, NOMBRES["raiz"][idioma], "organizacion", org, cache), idioma)
    cuenta["tipos"] = sum(len(t) for t in tipos.values())

    docs = list(bind.execute(sa.text(
        "SELECT id, organization_id, project_id, client_id, milestone_id, task_id, ticket_id, category, "
        "carpeta_id, tipo_id, created_by FROM documents")).mappings())
    for d in docs:
        org = d["organization_id"]
        if org not in raices:
            continue
        raiz, idioma = raices[org]
        cambios = {}
        if not d["carpeta_id"]:
            if d["project_id"]:
                cont = _carpeta(bind, org, raiz, NOMBRES["proyectos"][idioma], "proyectos", org, cache)
                destino = _carpeta(bind, org, cont, _nombre(bind, "projects", d["project_id"]),
                                   "project", d["project_id"], cache)
            elif d["client_id"]:
                cont = _carpeta(bind, org, raiz, NOMBRES["clientes"][idioma], "clientes", org, cache)
                destino = _carpeta(bind, org, cont, _nombre(bind, "clients", d["client_id"]),
                                   "client", d["client_id"], cache)
            else:
                destino = raiz
            cambios["carpeta_id"] = destino
        if not d["tipo_id"]:
            categoria = str(d["category"] or "other").split(".")[-1]
            cambios["tipo_id"] = tipos[org].get(categoria) or tipos[org].get("other")
        if cambios:
            sets = ", ".join(f"{k} = :{k}" for k in cambios)
            bind.execute(sa.text(f"UPDATE documents SET {sets} WHERE id = :id"),  # noqa: S608
                         {**cambios, "id": d["id"]})
            cuenta["documentos"] += 1
        for col, entidad in ENLACES.items():
            valor = d[col]
            if not valor:
                continue
            existe = bind.execute(sa.text(
                "SELECT 1 FROM documentos_enlaces WHERE organization_id = :o AND documento_id = :d "
                "AND entidad = :e AND entidad_id = :i"), {"o": org, "d": d["id"], "e": entidad, "i": valor}).first()
            if existe is None:
                bind.execute(sa.text(
                    "INSERT INTO documentos_enlaces (id, organization_id, documento_id, entidad, entidad_id, "
                    "created_by, created_at) VALUES (:id, :o, :d, :e, :i, :u, :t)"),
                    {"id": str(uuid.uuid4()), "o": org, "d": d["id"], "e": entidad, "i": valor,
                     "u": d["created_by"], "t": _ahora()})
                cuenta["enlaces"] += 1
    cuenta["carpetas"] = len(cache)
    cuenta["versiones"] = _estados_de_version(bind)
    return cuenta


def _estados_de_version(bind) -> int:
    """La última versión vigente (o en aprobación/borrador según la aprobación del documento);
    las anteriores, obsoletas. Solo documentos aún sin estados (ninguna versión con fecha)."""
    hechos = 0
    docs = list(bind.execute(sa.text(
        "SELECT d.id, d.requires_approval, d.approval_status, d.approval_request_id FROM documents d "
        "WHERE NOT EXISTS (SELECT 1 FROM document_versions v WHERE v.document_id = d.id "
        "AND (v.vigente_desde IS NOT NULL OR v.obsoleto_desde IS NOT NULL))")).mappings())
    for d in docs:
        versiones = list(bind.execute(sa.text(
            "SELECT id, created_at FROM document_versions WHERE document_id = :d ORDER BY version_num DESC"),
            {"d": d["id"]}))
        if not versiones:
            continue
        estado = str(d["approval_status"] or "").split(".")[-1]
        ultima_estado = "vigente"
        if d["requires_approval"] and estado == "pending" and d["approval_request_id"]:
            ultima_estado = "en_aprobacion"
        elif d["requires_approval"] and estado == "rejected":
            ultima_estado = "borrador"
        siguiente = None
        for n, (vid, creada) in enumerate(versiones):
            if n == 0:
                bind.execute(sa.text(
                    "UPDATE document_versions SET estado = :e, vigente_desde = :v WHERE id = :id"),
                    {"e": ultima_estado, "v": creada if ultima_estado == "vigente" else None, "id": vid})
            else:
                # Con la última en aprobación o borrador, la anterior sigue siendo la vigente.
                if n == 1 and ultima_estado != "vigente":
                    bind.execute(sa.text(
                        "UPDATE document_versions SET estado = 'vigente', vigente_desde = :v WHERE id = :id"),
                        {"v": creada, "id": vid})
                else:
                    bind.execute(sa.text(
                        "UPDATE document_versions SET estado = 'obsoleto', obsoleto_desde = :o WHERE id = :id"),
                        {"o": siguiente or creada, "id": vid})
            siguiente = creada
            hechos += 1
    return hechos


def upgrade() -> None:
    _crear_tablas()
    _anadir_columnas()
    if not {"documents", "document_versions", "organizations"} <= _tablas():
        return
    cuenta = _migrar_documentos(op.get_bind())
    logger.info("222: gestor documental listo: %s", cuenta)


def downgrade() -> None:
    tablas = _tablas()
    for tabla, columnas in reversed(list(COLUMNAS.items())):
        if tabla not in tablas:
            continue
        hechos = _indices(tabla)
        for nombre, _, con_indice in columnas:
            ix = f"ix_{tabla}_{nombre}"
            if con_indice and ix in hechos:
                op.drop_index(ix, table_name=tabla)
        hay = _columnas(tabla)
        quitar = [n for n, _, _ in columnas if n in hay]
        if quitar:
            with op.batch_alter_table(tabla) as b:
                for n in quitar:
                    b.drop_column(n)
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
