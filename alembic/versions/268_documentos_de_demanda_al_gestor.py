"""Los documentos del expediente de demanda pasan al gestor documental (06-12-2026, PENDIENTE 27).

Como D-27 (migración 257, docs/DOCUMENTOS.md §28): cada fila de `demand_documents` pasa a ser, con el MISMO id,
un documento del módulo `demanda` (`documents.modulo`) con su tipo de sistema `sistema_documento_de_demanda` (uno
por empresa, nombres es/en/zh), lo propio en `documents.metadatos`, la versión 1 con la misma clave del almacén
(sin copiar bytes) y el enlace `demand_request` en `documentos_enlaces`.

| Origen (`demand_documents`) | Destino |
|---|---|
| `id`, `organization_id`, `created_at` | `documents` (mismo id) |
| `file_name` | `documents.title` y `document_versions.file_name` |
| `file_key`, `mime`, `size` | `document_versions` (versión 1, `almacen` = `documentos`, vigente) |
| `request_id` | `documentos_enlaces` `demand_request` |
| `uploaded_by_user_id` | `documents.created_by` (y de la versión y del enlace) |
| `tag`, `phase_key`, `is_annex`, `personal_data`, `internal`, `uploaded_by_client_id`, `uploaded_by_name` | `metadatos`: `etiqueta`, `fase`, `anexo`, `datos_personales`, `interno`, `subido_por_cliente`, `subido_por` |
| `document_id` (nunca lo escribió el código; por si acaso) | `metadatos.documento_del_gestor` |

Una fila sin `file_key` (no la crea el código) queda como documento sin versión: no se pierde nada.
Los ids de versiones y enlaces son uuid5 de la fila (deterministas: idempotente y se deshace exacta). Se comprueba
fila a fila antes de borrar `demand_documents`; si algo no cuadra, no se borra nada (`MigracionNoCuadra`). Los
bloqueos legales del tipo `demand_documents` siguen valiendo (mismo id; `app/db/bloqueo_legal.py`).

Bajar: vuelve a crear `demand_documents` con sus filas desde los documentos del módulo y los borra.

Compatible con SQLite y PostgreSQL; autónoma (no importa los servicios de la aplicación). Idempotente. Destructiva
(alembic/NAMING_CONVENTION.md; docs/DESPLIEGUE.md tabla B.2).

Revision ID: 268_documentos_de_demanda_al_gestor
Revises: 267_historial_de_flujos_sin_variables
"""
from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timezone

import sqlalchemy as sa
from alembic import op

revision = "268_documentos_de_demanda_al_gestor"
down_revision = "267_historial_de_flujos_sin_variables"
branch_labels = None
depends_on = None

logger = logging.getLogger("alembic.268")

ORIGEN = "demand_documents"
MODULO = "demanda"
ENTIDAD = "demand_request"
_ESPACIO = uuid.UUID("2680dd0c-de4a-4d1e-8a27-0d0c5de4a268")
#: Copia congelada de `app/services/documentos/adjuntos.MODULOS["demanda"]`.
TIPO = ("sistema_documento_de_demanda",
        {"es": "Documento del expediente de demanda", "en": "Demand request document", "zh": "需求申请文档"})
#: Columna de origen -> clave de `metadatos`.
META = (("tag", "etiqueta"), ("phase_key", "fase"), ("is_annex", "anexo"), ("personal_data", "datos_personales"),
        ("internal", "interno"), ("uploaded_by_client_id", "subido_por_cliente"), ("uploaded_by_name", "subido_por"),
        ("document_id", "documento_del_gestor"))
BOOLEANOS = {"is_annex", "personal_data", "internal"}


class MigracionNoCuadra(RuntimeError):
    """La copia no coincide con el origen: no se borra nada."""


def _id(prefijo: str, ident) -> str:
    return str(uuid.uuid5(_ESPACIO, f"{prefijo}:{ident}"))


def _tablas(bind) -> set:
    return set(sa.inspect(bind).get_table_names())


def _filas(bind, sql: str, **params) -> list:
    return [dict(r) for r in bind.execute(sa.text(sql), params).mappings().all()]


def _por_id(bind, tabla: str, ids) -> dict:
    ids = sorted({i for i in ids if i})
    salida: dict = {}
    for i in range(0, len(ids), 500):
        q = sa.text(f"SELECT * FROM {tabla} WHERE id IN :ids").bindparams(  # noqa: S608 - tabla fija
            sa.bindparam("ids", expanding=True))
        salida.update({r["id"]: dict(r) for r in bind.execute(q, {"ids": ids[i:i + 500]}).mappings().all()})
    return salida


def _json(valor):
    if isinstance(valor, (bytes, bytearray)):
        valor = valor.decode("utf-8")
    if isinstance(valor, str):
        try:
            return json.loads(valor)
        except ValueError:
            return valor
    return valor


def _instante(valor):
    if valor is None:
        return None
    if isinstance(valor, str):
        valor = datetime.fromisoformat(valor.replace("Z", "+00:00"))
    return (valor if valor.tzinfo else valor.replace(tzinfo=timezone.utc)).astimezone(timezone.utc)


def _insertar(bind, tabla: str, filas: list, json_cols=()) -> int:
    """Inserta las que falten (por id); sin `created_at` si viene vacío (lo pone la base)."""
    ya = _por_id(bind, tabla, [f["id"] for f in filas])
    nuevas = [f for f in filas if f["id"] not in ya]
    for con_fecha in (True, False):
        grupo = [f if con_fecha else {k: v for k, v in f.items() if k != "created_at"}
                 for f in nuevas if (f.get("created_at") is not None) == con_fecha]
        if grupo:
            t = sa.table(tabla, *[sa.column(c, sa.JSON(none_as_null=True)) if c in json_cols else sa.column(c)
                                  for c in grupo[0]])
            for i in range(0, len(grupo), 500):
                op.bulk_insert(t, grupo[i:i + 500])
    return len(nuevas)


def _tipos(bind, empresas: set) -> dict:
    """{empresa: id del tipo de sistema} (lo crea si falta)."""
    clave, nombres = TIPO
    hay = {r["organization_id"]: r for r in _filas(
        bind, "SELECT id, organization_id, modulo FROM documentos_tipos WHERE clave = :c", c=clave)}
    salida, nuevos = {}, []
    for org in sorted(empresas):
        fila = hay.get(org)
        if fila is not None:
            if fila["modulo"] != MODULO:
                bind.execute(sa.text("UPDATE documentos_tipos SET modulo = :m WHERE id = :i"),
                             {"m": MODULO, "i": fila["id"]})
            salida[org] = fila["id"]
            continue
        salida[org] = _id("tipo", org)
        nuevos.append({"id": salida[org], "organization_id": org, "clave": clave, "nombres": dict(nombres),
                       "modulo": MODULO, "disposicion": "papelera", "requiere_aprobacion": False, "activo": True,
                       "orden": 1000})
    _insertar(bind, "documentos_tipos", nuevos, json_cols=("nombres",))
    return salida


def _construir(origen: list, tipos: dict) -> tuple[list, list, list]:
    docs, versiones, enlaces = [], [], []
    for f in origen:
        autor = f.get("uploaded_by_user_id")
        meta = {}
        for col, clave in META:
            v = f.get(col)
            meta[clave] = bool(v) if col in BOOLEANOS else v
        meta["etiqueta"] = meta["etiqueta"] or "other"
        if meta["documento_del_gestor"] is None:
            meta.pop("documento_del_gestor")
        docs.append({"id": f["id"], "organization_id": f["organization_id"], "title": f["file_name"] or "—",
                     "description": None, "modulo": MODULO, "tipo_id": tipos[f["organization_id"]],
                     "metadatos": meta, "created_by": autor, "is_archived": False, "requires_approval": False,
                     "approval_status": "pending", "created_at": f.get("created_at"), "eliminado_en": None,
                     "caduca_en": None})
        if f.get("file_key"):
            versiones.append({"id": _id("v", f["id"]), "organization_id": f["organization_id"],
                              "document_id": f["id"], "version_num": 1, "file_key": f["file_key"],
                              "file_name": f["file_name"] or "fichero", "file_size": f.get("size"),
                              "file_mime_type": f.get("mime"), "huella": None, "almacen": "documentos",
                              "created_by": autor, "change_note": None, "created_at": f.get("created_at"),
                              "estado": "vigente", "vigente_desde": f.get("created_at")})
        enlaces.append({"id": _id(ENTIDAD, f["id"]), "organization_id": f["organization_id"],
                        "documento_id": f["id"], "entidad": ENTIDAD, "entidad_id": f["request_id"], "rol": None,
                        "created_by": autor, "created_at": f.get("created_at")})
    return docs, versiones, enlaces


def _comprobar(bind, docs, versiones, enlaces) -> None:
    for tabla, filas, columnas in (
            ("documents", docs, ("organization_id", "title", "modulo", "tipo_id", "created_by")),
            ("document_versions", versiones, ("organization_id", "document_id", "version_num", "file_key",
                                              "file_name", "file_size", "file_mime_type", "almacen")),
            ("documentos_enlaces", enlaces, ("organization_id", "documento_id", "entidad", "entidad_id"))):
        dest = _por_id(bind, tabla, [f["id"] for f in filas])
        for f in filas:
            x = dest.get(f["id"])
            if x is None:
                raise MigracionNoCuadra(f"268: falta {f['id']} en {tabla}")
            for c in columnas:
                if x[c] != f[c]:
                    raise MigracionNoCuadra(f"268: {tabla} {f['id']} no cuadra en {c}: {x[c]!r} != {f[c]!r}")
            if tabla == "documents" and _json(x["metadatos"]) != f["metadatos"]:
                raise MigracionNoCuadra(f"268: el documento {f['id']} no cuadra en sus metadatos")


def upgrade() -> None:
    bind = op.get_bind()
    tablas = _tablas(bind)
    if ORIGEN not in tablas or not {"documents", "document_versions", "documentos_tipos",
                                    "documentos_enlaces"} <= tablas:
        return
    origen = _filas(bind, f"SELECT * FROM {ORIGEN}")  # noqa: S608 - tabla fija
    docs, versiones, enlaces = _construir(origen, _tipos(bind, {f["organization_id"] for f in origen}))
    previos = _por_id(bind, "documents", [d["id"] for d in docs])
    for d in docs:
        p = previos.get(d["id"])
        if p is not None and p.get("modulo") != MODULO:
            raise MigracionNoCuadra(f"268: el id {d['id']} ya es un documento de otro origen")
    n = _insertar(bind, "documents", docs, json_cols=("metadatos",))
    m = _insertar(bind, "document_versions", versiones)
    k = _insertar(bind, "documentos_enlaces", enlaces)
    _comprobar(bind, docs, versiones, enlaces)
    op.drop_table(ORIGEN)
    logger.info("268: %d filas de %s -> %d documentos, %d versiones, %d enlaces; tabla borrada",
                len(origen), ORIGEN, n, m, k)


def _crear_origen() -> None:
    def fk(col, destino, borrar, nulo=True):
        return sa.Column(col, sa.String(36), sa.ForeignKey(f"{destino}.id", ondelete=borrar), nullable=nulo)
    op.create_table(
        ORIGEN,
        sa.Column("id", sa.String(36), primary_key=True),
        fk("organization_id", "organizations", "CASCADE", nulo=False),
        fk("request_id", "demand_requests", "CASCADE", nulo=False),
        fk("document_id", "documents", "SET NULL"),
        sa.Column("file_key", sa.String(500)), sa.Column("phase_key", sa.String(60)),
        sa.Column("tag", sa.String(40), nullable=False, server_default="other"),
        sa.Column("file_name", sa.String(255), nullable=False), sa.Column("mime", sa.String(120)),
        sa.Column("size", sa.Integer()),
        sa.Column("is_annex", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("personal_data", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("internal", sa.Boolean(), nullable=False, server_default=sa.false()),
        fk("uploaded_by_user_id", "users", "SET NULL"), fk("uploaded_by_client_id", "client_users", "SET NULL"),
        sa.Column("uploaded_by_name", sa.String(255)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()))
    op.create_index("ix_demand_documents_organization_id", ORIGEN, ["organization_id"])
    op.create_index("ix_demand_documents_request_id", ORIGEN, ["request_id"])


def downgrade() -> None:
    bind = op.get_bind()
    tablas = _tablas(bind)
    if "documents" not in tablas:
        return
    if ORIGEN not in tablas:
        _crear_origen()
    docs = _filas(bind, "SELECT * FROM documents WHERE modulo = :m", m=MODULO)
    ids = [d["id"] for d in docs]
    versiones = {}
    for v in _filas(bind, "SELECT * FROM document_versions WHERE document_id IN (SELECT id FROM documents "
                          "WHERE modulo = :m) ORDER BY version_num", m=MODULO):
        versiones[v["document_id"]] = v   # la última
    peticiones = {e["documento_id"]: e["entidad_id"] for e in _filas(
        bind, "SELECT documento_id, entidad_id FROM documentos_enlaces WHERE entidad = :e", e=ENTIDAD)}
    filas = []
    for d in docs:
        if d["id"] not in peticiones:
            raise MigracionNoCuadra(f"268 (bajar): el documento {d['id']} no tiene expediente")
        meta, v = _json(d["metadatos"]) or {}, versiones.get(d["id"]) or {}
        fila = {"id": d["id"], "organization_id": d["organization_id"], "request_id": peticiones[d["id"]],
                "file_key": v.get("file_key"), "file_name": v.get("file_name") or d["title"],
                "mime": v.get("file_mime_type"), "size": v.get("file_size"),
                "uploaded_by_user_id": d["created_by"], "created_at": d["created_at"]}
        for col, clave in META:
            fila[col] = bool(meta.get(clave)) if col in BOOLEANOS else meta.get(clave)
        fila["tag"] = fila["tag"] or "other"
        filas.append(fila)
    _insertar(bind, ORIGEN, filas)
    if ids:
        for i in range(0, len(ids), 500):
            lote = {"ids": ids[i:i + 500]}
            for sql in ("DELETE FROM documentos_enlaces WHERE documento_id IN :ids",
                        "DELETE FROM document_versions WHERE document_id IN :ids",
                        "DELETE FROM documents WHERE id IN :ids"):
                bind.execute(sa.text(sql).bindparams(sa.bindparam("ids", expanding=True)), lote)
    logger.info("268 (bajar): %d documentos devueltos a %s", len(filas), ORIGEN)
