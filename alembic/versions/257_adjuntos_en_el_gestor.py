"""Los adjuntos de los módulos pasan al gestor documental (01-12-2026, DUPLICADOS.md D-27).

Había siete tablas de adjuntos (más dos de documentos) con sus metadatos de fichero, cada una con su antivirus,
su retención y su supresión. Pasan a `documents` + `document_versions` + `documentos_enlaces`, con el módulo
dueño en `documents.modulo` (docs/DOCUMENTOS.md §28) y lo propio de cada una en `documents.metadatos` y en un
tipo documental de sistema por módulo (`documentos_tipos.modulo`, clave `sistema_…`):

| Origen | Destino (mismo id) |
|---|---|
| `expense_attachments` | documento `gastos` + versión 1 + enlace `expense` |
| `notebook_attachments` | documento `cuaderno` + versión 1 + enlaces `notebook_page` y `user` (rol `dueno`) |
| `collaboration_attachments` (+ `collaboration_attachment_versions`, mismos ids) | documento `chat` + sus versiones + enlaces `collab_conversation` y `collab_message` |
| `portal_conversation_attachments` | documento `chat_portal` + versión 1 + enlaces `portal_conversation` y `portal_message` |
| `sd_channel_attachments` | documento `chat_en_vivo` + versión 1 + enlaces `livechat_conversation` y `livechat_message` |
| `client_documents` | documento `portal_cliente` (su fichero es un enlace: sin versión) + enlace `project` |
| `supplier_documents` | documento `proveedores` (sin versión; la caducidad en `caduca_en`) + enlace `subcontractor` |
| `alm_adjuntos` (ya era un enlace a `documents`) | `documentos_enlaces` `alm_asset`/`alm_acta`/`alm_factura` con la clase en `rol`; el primero (activo, acta, factura) con el id de la fila |

**Sin copiar bytes**: cada versión apunta a la misma clave en el mismo almacén (`document_versions.almacen`:
`documentos` o `chat`). Los ids de los enlaces y de las versiones sintéticas son uuid5 de la fila de origen
(deterministas: la migración es idempotente y se deshace exacta).

Del gestor: `documents.modulo` y `caduca_en`; `documents.title` a 500 y `created_by` admite vacío (lo subió un
cliente del portal, o la persona se borró: la clave ya era SET NULL); `document_versions.almacen`, `file_key` a
800, `file_name` a 500, `file_mime_type` a 160, `change_note` a texto y `created_by` admite vacío;
`documentos_tipos.modulo`; `documentos_enlaces.rol`. `collaboration_moderation_cases.attachment_id` pasa a
apuntar a `documents` (mismos ids).

Comprobación fila a fila (cada fila de origen está en el destino con los mismos valores: documento, metadatos,
versiones y enlaces). Si algo no cuadra, para (`MigracionNoCuadra`) y **no borra nada**. Solo entonces borra
las nueve tablas de origen.

GRC: la retención y el bloqueo legal siguen con las mismas claves de tipo (`expense_attachments`,
`notebook_attachments`, `portal_conversation_attachments`, `sd_channel_attachments`, `supplier_documents`), ahora
sobre los documentos de su módulo (`app/db/bloqueo_legal.py`); nuevos `collaboration_attachments` y
`client_documents`. RGPD: cada módulo sigue copiando y suprimiendo lo suyo.

Deshacer real: recrea las nueve tablas, copia de vuelta todo lo de los módulos (lo migrado y lo escrito después,
con sus ids; las versiones sintéticas no vuelven como filas), comprueba, devuelve la clave de la moderación,
borra los documentos de módulo y quita las columnas nuevas (anchos y vacíos solo si caben).

Compatible con SQLite y PostgreSQL; autónoma (no importa los servicios de la aplicación). Idempotente. Destructiva
(alembic/NAMING_CONVENTION.md; docs/DESPLIEGUE.md tabla B.2).

Revision ID: 257_adjuntos_en_el_gestor
Revises: 256_historiales_de_producto_en_cadena
"""
from __future__ import annotations

import json
import logging
import uuid
from datetime import date, datetime, timezone
from decimal import Decimal

import sqlalchemy as sa
from alembic import op

revision = "257_adjuntos_en_el_gestor"
down_revision = "256_historiales_de_producto_en_cadena"
branch_labels = None
depends_on = None

logger = logging.getLogger("alembic.257")

_TZ = sa.DateTime(timezone=True)
_ESPACIO = uuid.UUID("d27a0c1e-55aa-4c3b-9f00-255ad1e7a27d")
CONVENCION = {"fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s"}

#: Tablas de origen, en el orden en que se borran (las hijas primero).
ORIGENES = ("collaboration_attachment_versions", "collaboration_attachments", "expense_attachments",
            "notebook_attachments", "portal_conversation_attachments", "sd_channel_attachments", "client_documents",
            "supplier_documents", "alm_adjuntos")

#: Módulo -> (clave del tipo de sistema, {es, en, zh}). Copia congelada de
#: `app/services/documentos/adjuntos.MODULOS` (sus metadatos los pone el servicio al usarlo).
TIPOS_DE_SISTEMA = {
    "gastos": ("sistema_justificante_de_gasto", {"es": "Justificante de gasto", "en": "Expense receipt",
                                                 "zh": "费用凭证"}),
    "cuaderno": ("sistema_adjunto_de_cuaderno", {"es": "Adjunto del cuaderno", "en": "Notebook attachment",
                                                 "zh": "笔记本附件"}),
    "chat": ("sistema_adjunto_del_chat", {"es": "Adjunto del chat", "en": "Chat attachment", "zh": "聊天附件"}),
    "chat_portal": ("sistema_adjunto_del_chat_del_portal", {"es": "Adjunto del chat del portal",
                                                            "en": "Portal chat attachment", "zh": "门户聊天附件"}),
    "chat_en_vivo": ("sistema_adjunto_del_chat_en_vivo", {"es": "Adjunto del chat en vivo",
                                                          "en": "Live chat attachment", "zh": "在线聊天附件"}),
    "portal_cliente": ("sistema_documento_del_portal", {"es": "Documento del portal del cliente",
                                                        "en": "Client portal document", "zh": "客户门户文档"}),
    "proveedores": ("sistema_documento_de_proveedor", {"es": "Documento de proveedor", "en": "Supplier document",
                                                       "zh": "供应商文件"}),
}

#: Entidades de ALM en `documentos_enlaces`, en el orden en que la primera hereda el id de la fila.
ALM = (("asset_id", "alm_asset"), ("act_id", "alm_acta"), ("invoice_id", "alm_factura"))


class MigracionNoCuadra(RuntimeError):
    """La copia no coincide con el origen: no se borra nada."""


# ── Utilidades ────────────────────────────────────────────────────────────────

def _id(prefijo: str, ident) -> str:
    return str(uuid.uuid5(_ESPACIO, f"{prefijo}:{ident}"))


def _tablas(bind) -> set:
    return set(sa.inspect(bind).get_table_names())


def _columnas(bind, tabla: str) -> dict:
    if tabla not in _tablas(bind):
        return {}
    return {c["name"]: c for c in sa.inspect(bind).get_columns(tabla)}


def _indices(bind, tabla: str) -> set:
    return {i["name"] for i in sa.inspect(bind).get_indexes(tabla)} if tabla in _tablas(bind) else set()


def _pg(bind) -> bool:
    return bind.dialect.name == "postgresql"


def _filas(bind, tabla):
    return [dict(r) for r in bind.execute(sa.text(f"SELECT * FROM {tabla}")).mappings().all()]  # noqa: S608 - tabla fija


def _existentes(bind, tabla: str, ids, columna: str = "id") -> dict:
    """Por `id`: {id: fila}. Por otra columna: {valor: [filas]}."""
    ids = [i for i in set(ids) if i]
    salida: dict = {}
    for i in range(0, len(ids), 500):
        q = sa.text(f"SELECT * FROM {tabla} WHERE {columna} IN :ids").bindparams(  # noqa: S608 - tabla fija
            sa.bindparam("ids", expanding=True))
        for r in bind.execute(q, {"ids": ids[i:i + 500]}).mappings().all():
            if columna == "id":
                salida[r["id"]] = dict(r)
            else:
                salida.setdefault(r[columna], []).append(dict(r))
    return salida


def _instante(valor):
    if valor is None:
        return None
    if isinstance(valor, str):
        valor = datetime.fromisoformat(valor.replace("Z", "+00:00"))
    if isinstance(valor, date) and not isinstance(valor, datetime):
        valor = datetime(valor.year, valor.month, valor.day)
    if valor.tzinfo is None:
        valor = valor.replace(tzinfo=timezone.utc)
    return valor.astimezone(timezone.utc)


def _iso(valor):
    v = _instante(valor)
    return v.isoformat() if v is not None else None


def _fecha(valor):
    if valor is None:
        return None
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    return date.fromisoformat(str(valor)[:10])


def _fecha_iso(valor):
    f = _fecha(valor)
    return f.isoformat() if f is not None else None


def _mismo_instante(a, b) -> bool:
    a, b = _instante(a), _instante(b)
    if a is None or b is None:
        return a is b
    return abs((a - b).total_seconds()) < 1e-3


def _json(valor):
    if valor is None:
        return None
    if isinstance(valor, (bytes, bytearray)):
        valor = valor.decode("utf-8")
    if isinstance(valor, str):
        try:
            return json.loads(valor)
        except ValueError:
            return valor
    return valor


def _bool(valor):
    return None if valor is None else bool(valor)


def _dinero(valor):
    if valor is None:
        return None
    return str(Decimal(str(valor)).quantize(Decimal("0.01")))


def _mismo_dinero(a, b) -> bool:
    if a is None or b is None:
        return a is None and b is None
    return Decimal(str(a)).quantize(Decimal("0.01")) == Decimal(str(b)).quantize(Decimal("0.01"))


def _tabla(nombre: str, columnas: list, json_cols=()):
    return sa.table(nombre, *[sa.column(c, sa.JSON(none_as_null=True)) if c in json_cols else sa.column(c)
                              for c in columnas])


def _insertar(bind, tabla, filas, json_cols=()) -> int:
    """Inserta las filas que falten (por id). Sin `created_at`: lo pone la base."""
    if not filas:
        return 0
    ya = _existentes(bind, tabla, [f["id"] for f in filas])
    nuevas = [f for f in filas if f["id"] not in ya]
    for con_fecha in (True, False):
        grupo = [f for f in nuevas if (f.get("created_at") is not None) == con_fecha]
        if not con_fecha:
            grupo = [{k: v for k, v in f.items() if k != "created_at"} for f in grupo]
        if grupo:
            for i in range(0, len(grupo), 500):
                op.bulk_insert(_tabla(tabla, list(grupo[0].keys()), json_cols), grupo[i:i + 500])
    return len(nuevas)


# ── Esquema del gestor ────────────────────────────────────────────────────────

def _anadir_columnas(bind) -> None:
    nuevas = {
        "documents": [sa.Column("modulo", sa.String(30), nullable=True), sa.Column("caduca_en", sa.Date(), nullable=True)],
        "document_versions": [sa.Column("almacen", sa.String(20), nullable=False, server_default="documentos")],
        "documentos_tipos": [sa.Column("modulo", sa.String(30), nullable=True)],
        "documentos_enlaces": [sa.Column("rol", sa.String(30), nullable=True)],
    }
    for tabla, columnas in nuevas.items():
        hay = _columnas(bind, tabla)
        for c in columnas:
            if c.name not in hay:
                op.add_column(tabla, c)
    for tabla, columna in (("documents", "modulo"), ("documents", "caduca_en"), ("documentos_tipos", "modulo")):
        nombre = f"ix_{tabla}_{columna}"
        if nombre not in _indices(bind, tabla):
            op.create_index(nombre, tabla, [columna])


#: (tabla, columna, tipo nuevo, tipo anterior, vacío nuevo, vacío anterior)
ALTERACIONES = (
    ("documents", "title", sa.String(500), sa.String(255), False, False),
    ("documents", "created_by", sa.String(36), sa.String(36), True, False),
    ("document_versions", "file_key", sa.String(800), sa.String(500), False, False),
    ("document_versions", "file_name", sa.String(500), sa.String(255), False, False),
    ("document_versions", "file_mime_type", sa.String(160), sa.String(100), True, True),
    ("document_versions", "change_note", sa.Text(), sa.String(500), True, True),
    ("document_versions", "created_by", sa.String(36), sa.String(36), True, False),
)


def _alterar(bind, *, subir: bool) -> None:
    """Anchos y vacíos. En PostgreSQL, ALTER directo; en SQLite el ancho no cuenta y el NOT NULL se cambia
    recreando la tabla. Al deshacer, solo si los datos caben (si no, se deja y se avisa: no se pierde nada)."""
    for tabla in ("documents", "document_versions"):
        cols = _columnas(bind, tabla)
        cambios = []
        for t, columna, nuevo, anterior, vacio_nuevo, vacio_anterior in ALTERACIONES:
            if t != tabla or columna not in cols:
                continue
            tipo, vacio = (nuevo, vacio_nuevo) if subir else (anterior, vacio_anterior)
            existente = anterior if subir else nuevo
            if not subir:
                if not vacio and bind.execute(sa.text(
                        f"SELECT COUNT(*) FROM {tabla} WHERE {columna} IS NULL")).scalar():  # noqa: S608 - fijo
                    logger.warning("257 (deshacer): %s.%s tiene vacíos; se deja admitiendo vacío", tabla, columna)
                    vacio = True
                largo = getattr(tipo, "length", None)
                if largo and bind.execute(sa.text(
                        f"SELECT COUNT(*) FROM {tabla} WHERE LENGTH({columna}) > {int(largo)}")).scalar():  # noqa: S608
                    logger.warning("257 (deshacer): %s.%s tiene valores más largos que %s; se deja el ancho",
                                   tabla, columna, largo)
                    tipo = nuevo
            cambios.append((columna, tipo, existente, vacio, bool(cols[columna].get("nullable"))))
        if not cambios:
            continue
        if _pg(bind):
            for columna, tipo, existente, vacio, _ in cambios:
                op.alter_column(tabla, columna, type_=tipo, existing_type=existente, nullable=vacio)
        elif any(vacio != actual for _c, _t, _e, vacio, actual in cambios):
            with op.batch_alter_table(tabla, recreate="always") as lote:
                for columna, tipo, existente, vacio, _ in cambios:
                    lote.alter_column(columna, type_=tipo, existing_type=existente, nullable=vacio)


def _moderacion_a(bind, destino: str) -> None:
    """`collaboration_moderation_cases.attachment_id` apunta a `destino` (`documents` o `collaboration_attachments`)."""
    tabla = "collaboration_moderation_cases"
    if tabla not in _tablas(bind) or destino not in _tablas(bind):
        return
    fks = [fk for fk in sa.inspect(bind).get_foreign_keys(tabla) if fk.get("constrained_columns") == ["attachment_id"]]
    if any(fk.get("referred_table") == destino for fk in fks):
        return
    nombre_nuevo = CONVENCION["fk"] % {"table_name": tabla, "column_0_name": "attachment_id",
                                       "referred_table_name": destino}
    if _pg(bind):
        for fk in fks:
            if fk.get("name"):
                op.drop_constraint(fk["name"], tabla, type_="foreignkey")
        op.create_foreign_key(nombre_nuevo, tabla, destino, ["attachment_id"], ["id"], ondelete="CASCADE")
    else:
        with op.batch_alter_table(tabla, recreate="always", naming_convention=CONVENCION) as lote:
            for fk in fks:
                nombre = fk.get("name") or CONVENCION["fk"] % {
                    "table_name": tabla, "column_0_name": "attachment_id",
                    "referred_table_name": fk.get("referred_table")}
                lote.drop_constraint(nombre, type_="foreignkey")
            lote.create_foreign_key(nombre_nuevo, destino, ["attachment_id"], ["id"], ondelete="CASCADE")


# ── Tipos de sistema ──────────────────────────────────────────────────────────

def _tipos(bind, necesarios: set) -> dict:
    """{(empresa, módulo): id del tipo de sistema} (los crea si faltan)."""
    salida = {}
    if not necesarios:
        return salida
    hay = {(r["organization_id"], r["clave"]): r for r in bind.execute(sa.text(
        "SELECT id, organization_id, clave, modulo FROM documentos_tipos")).mappings().all()}
    nuevos = []
    for org, modulo in sorted(necesarios):
        clave, nombres = TIPOS_DE_SISTEMA[modulo]
        fila = hay.get((org, clave))
        if fila is not None:
            if fila["modulo"] != modulo:
                bind.execute(sa.text("UPDATE documentos_tipos SET modulo = :m WHERE id = :i"),
                             {"m": modulo, "i": fila["id"]})
            salida[(org, modulo)] = fila["id"]
            continue
        ident = _id(f"tipo:{modulo}", org)
        nuevos.append({"id": ident, "organization_id": org, "clave": clave, "nombres": dict(nombres),
                       "modulo": modulo, "disposicion": "papelera", "requiere_aprobacion": False, "activo": True,
                       "orden": 1000})
        salida[(org, modulo)] = ident
    _insertar(bind, "documentos_tipos", nuevos, json_cols=("nombres",))
    return salida


# ── Origen → destino ──────────────────────────────────────────────────────────

def _doc(f, modulo, titulo, creado_por, metadatos, **extra) -> dict:
    d = {"id": f["id"], "organization_id": f["organization_id"], "title": (titulo or "—"), "description": None,
         "modulo": modulo, "tipo_id": None, "metadatos": metadatos, "created_by": creado_por,
         "is_archived": False, "requires_approval": False, "approval_status": "pending",
         "created_at": f.get("created_at"), "eliminado_en": None, "caduca_en": None}
    d.update(extra)
    return d


def _version(ident, f, num, clave, nombre, tamano, mime, huella, almacen, creado_por, nota, creada, estado) -> dict:
    return {"id": ident, "organization_id": f["organization_id"], "document_id": f["id"], "version_num": num,
            "file_key": clave, "file_name": (nombre or "fichero"), "file_size": tamano, "file_mime_type": mime,
            "huella": huella, "almacen": almacen, "created_by": creado_por, "change_note": nota,
            "created_at": creada, "estado": estado, "vigente_desde": creada if estado == "vigente" else None}


def _enlace(ident, f, entidad, entidad_id, creado_por, rol=None, documento_id=None) -> dict:
    return {"id": ident, "organization_id": f["organization_id"], "documento_id": documento_id or f["id"],
            "entidad": entidad, "entidad_id": str(entidad_id), "rol": rol, "created_by": creado_por,
            "created_at": f.get("created_at")}


def _meta_chat(f, extra: dict) -> dict:
    base = {"subido_por_cliente": f.get("uploaded_by_client_id"), "proveedor": f.get("storage_provider"),
            "av": f.get("av_status"), "dlp": f.get("dlp_status"), "cuarentena": _bool(f.get("is_quarantined"))}
    base.update(extra)
    return base


def _construir(o: dict) -> tuple[list, list, list]:
    """Documentos, versiones y enlaces a partir de las filas de origen `o` ({tabla: filas})."""
    docs, versiones, enlaces = [], [], []
    for f in o["expense_attachments"]:
        docs.append(_doc(f, "gastos", f["filename"], f.get("uploaded_by"),
                         {"tipo_de_documento": f.get("document_type")}))
        versiones.append(_version(_id("v", f["id"]), f, 1, f["storage_key"], f["filename"], f.get("size_bytes"),
                                  f.get("content_type"), None, "documentos", f.get("uploaded_by"), None,
                                  f.get("created_at"), "vigente"))
        enlaces.append(_enlace(_id("expense", f["id"]), f, "expense", f["expense_id"], f.get("uploaded_by")))
    for f in o["notebook_attachments"]:
        docs.append(_doc(f, "cuaderno", f["file_name"], f.get("created_by"), {"clase": f.get("kind"),
                                                                             "meta": f.get("meta")}))
        versiones.append(_version(_id("v", f["id"]), f, 1, f["file_key"], f["file_name"], f.get("size_bytes"),
                                  f.get("mime_type"), None, "documentos", f.get("created_by"), None,
                                  f.get("created_at"), "vigente"))
        enlaces.append(_enlace(_id("notebook_page", f["id"]), f, "notebook_page", f["page_id"], f.get("created_by")))
        enlaces.append(_enlace(_id("user", f["id"]), f, "user", f["owner_id"], f.get("created_by"), rol="dueno"))
    por_adjunto: dict = {}
    for v in o["collaboration_attachment_versions"]:
        por_adjunto.setdefault(v["attachment_id"], []).append(v)
    for f in o["collaboration_attachments"]:
        docs.append(_doc(f, "chat", f["name"], f.get("uploaded_by_user_id"), _meta_chat(f, {
            "av_en": _iso(f.get("av_scanned_at")), "dlp_hallazgos": _json(f.get("dlp_findings")),
            "vista_previa": f.get("preview_key"), "vista_previa_estado": f.get("preview_status"),
            "texto": f.get("text_index")})))
        propias = sorted(por_adjunto.get(f["id"], []), key=lambda v: v["version"] or 0)
        ultima = propias[-1] if propias else None
        for v in propias:
            versiones.append(_version(v["id"], f, v["version"], v["storage_key"], f["name"], v.get("size_bytes"),
                                      f.get("mime_type"), v.get("sha256"), "chat", v.get("uploaded_by_user_id"),
                                      v.get("notes"), v.get("created_at"), "obsoleto"))
        cabeza_igual = ultima is not None and ultima["storage_key"] == f["storage_key"] \
            and (ultima.get("size_bytes") or 0) == (f.get("size_bytes") or 0) and ultima.get("sha256") == f.get("sha256")
        if cabeza_igual:
            versiones[-1]["estado"], versiones[-1]["vigente_desde"] = "vigente", versiones[-1]["created_at"]
        else:
            # La cabeza del adjunto no es su última versión (o no tenía versiones): versión sintética con su
            # fichero, para no perderlo (al deshacer no vuelve como fila: es la cabeza del adjunto).
            versiones.append(_version(_id("cabeza", f["id"]), f, (ultima["version"] if ultima else 0) + 1,
                                      f["storage_key"], f["name"], f.get("size_bytes"), f.get("mime_type"),
                                      f.get("sha256"), "chat", f.get("uploaded_by_user_id"), None,
                                      f.get("created_at"), "vigente"))
        enlaces.append(_enlace(_id("collab_conversation", f["id"]), f, "collab_conversation", f["conversation_id"],
                               f.get("uploaded_by_user_id")))
        if f.get("message_id"):
            enlaces.append(_enlace(_id("collab_message", f["id"]), f, "collab_message", f["message_id"],
                                   f.get("uploaded_by_user_id")))
    for tabla, modulo, conv, msg in (("portal_conversation_attachments", "chat_portal", "portal_conversation",
                                      "portal_message"),
                                     ("sd_channel_attachments", "chat_en_vivo", "livechat_conversation",
                                      "livechat_message")):
        for f in o[tabla]:
            docs.append(_doc(f, modulo, f["name"], f.get("uploaded_by_user_id"), _meta_chat(f, {}),
                             eliminado_en=f.get("deleted_at")))
            versiones.append(_version(_id("v", f["id"]), f, 1, f["storage_key"], f["name"], f.get("size_bytes"),
                                      f.get("mime_type"), f.get("sha256"), "chat", f.get("uploaded_by_user_id"),
                                      None, f.get("created_at"), "vigente"))
            enlaces.append(_enlace(_id(conv, f["id"]), f, conv, f["conversation_id"], f.get("uploaded_by_user_id")))
            if f.get("message_id"):
                enlaces.append(_enlace(_id(msg, f["id"]), f, msg, f["message_id"], f.get("uploaded_by_user_id")))
    for f in o["client_documents"]:
        docs.append(_doc(f, "portal_cliente", f["title"], f.get("uploaded_by"), {
            "categoria": f.get("category"), "url": f.get("file_url"), "nombre_de_fichero": f.get("file_name"),
            "tamano_kb": f.get("file_size_kb"), "visible_para_el_cliente": _bool(f.get("is_visible_to_client")),
            "requiere_firma": _bool(f.get("requires_signature")), "firmado": _bool(f.get("signed_by_client")),
            "firmado_en": _iso(f.get("signed_at")), "firmante": f.get("signed_by_name"),
            "cargo_del_firmante": f.get("signed_by_job_title"), "ip_de_firma": f.get("signature_ip"),
            "pdf_firmado": f.get("signed_pdf_path"), "huella_del_pdf_firmado": f.get("signed_pdf_sha256")},
            description=f.get("description")))
        enlaces.append(_enlace(_id("project", f["id"]), f, "project", f["project_id"], f.get("uploaded_by")))
    for f in o["supplier_documents"]:
        docs.append(_doc(f, "proveedores", f.get("reference") or f["doc_type"], None, {
            "tipo": f["doc_type"], "referencia": f.get("reference"), "emisor": f.get("issuer"),
            "emitido_en": _fecha_iso(f.get("issued_at")), "cobertura": _dinero(f.get("coverage_amount")),
            "url": f.get("document_url"), "notas": f.get("notes"), "verificado_por": f.get("verified_by"),
            "verificado_en": _iso(f.get("verified_at")), "caducidad_avisada_en": _fecha_iso(f.get("expiry_notified_at")),
            "activo": True if f.get("is_active") is None else bool(f.get("is_active"))},
            caduca_en=f.get("expires_at")))
        enlaces.append(_enlace(_id("subcontractor", f["id"]), f, "subcontractor", f["subcontractor_id"], None))
    for f in o["alm_adjuntos"]:
        primero = True
        for columna, entidad in ALM:
            if f.get(columna):
                enlaces.append(_enlace(f["id"] if primero else _id(entidad, f["id"]), f, entidad, f[columna],
                                       f.get("uploaded_by"), rol=f.get("kind") or "photo",
                                       documento_id=f["document_id"]))
                primero = False
        if primero:
            raise MigracionNoCuadra(f"257: el adjunto de ALM {f['id']} no está enlazado con nada")
    return docs, versiones, enlaces


# ── Subir ─────────────────────────────────────────────────────────────────────

def upgrade() -> None:
    bind = op.get_bind()
    if not {"documents", "document_versions", "documentos_tipos", "documentos_enlaces"} <= _tablas(bind):
        return
    _anadir_columnas(bind)
    _alterar(bind, subir=True)
    tablas = _tablas(bind)
    origenes = {t: _filas(bind, t) if t in tablas else [] for t in ORIGENES}
    docs, versiones, enlaces = _construir(origenes)

    tipos = _tipos(bind, {(d["organization_id"], d["modulo"]) for d in docs})
    for d in docs:
        d["tipo_id"] = tipos[(d["organization_id"], d["modulo"])]

    # Un id de origen que ya sea un documento que NO es el suyo: no se mezcla nada.
    previos = _existentes(bind, "documents", [d["id"] for d in docs])
    for d in docs:
        p = previos.get(d["id"])
        if p is not None and p.get("modulo") != d["modulo"]:
            raise MigracionNoCuadra(f"257: el id {d['id']} ya es un documento de otro origen")
    # Un enlace de ALM repetido rompería la unicidad (empresa, documento, entidad, ficha).
    vistos = set()
    for e in enlaces:
        clave = (e["organization_id"], e["documento_id"], e["entidad"], e["entidad_id"])
        if clave in vistos:
            raise MigracionNoCuadra(f"257: enlace repetido {clave}")
        vistos.add(clave)
    hay_enlaces = {(r["organization_id"], r["documento_id"], r["entidad"], r["entidad_id"]): r["id"]
                   for r in bind.execute(sa.text("SELECT id, organization_id, documento_id, entidad, entidad_id "
                                                 "FROM documentos_enlaces")).mappings().all()}
    for e in enlaces:
        otro = hay_enlaces.get((e["organization_id"], e["documento_id"], e["entidad"], e["entidad_id"]))
        if otro is not None and otro != e["id"]:
            raise MigracionNoCuadra(f"257: ya hay otro enlace {otro} igual que {e['id']}")

    n = _insertar(bind, "documents", docs, json_cols=("metadatos",))
    m = _insertar(bind, "document_versions", versiones)
    k = _insertar(bind, "documentos_enlaces", enlaces)
    logger.info("257: %d documentos, %d versiones y %d enlaces copiados", n, m, k)

    _comprobar(bind, docs, versiones, enlaces)
    _moderacion_a(bind, "documents")
    for t in ORIGENES:
        if t in _tablas(bind):
            op.drop_table(t)
    logger.info("257: borradas %s", ", ".join(t for t in ORIGENES if t in tablas))


def _comprobar(bind, docs, versiones, enlaces) -> None:
    """Fila a fila: cada documento, versión y enlace está con los mismos valores."""
    dest = _existentes(bind, "documents", [d["id"] for d in docs])
    for d in docs:
        x = dest.get(d["id"])
        if x is None:
            raise MigracionNoCuadra(f"257: falta el documento {d['id']}")
        for c in ("organization_id", "title", "description", "modulo", "tipo_id", "created_by"):
            if x[c] != d[c]:
                raise MigracionNoCuadra(f"257: el documento {d['id']} no cuadra en {c}: {x[c]!r} != {d[c]!r}")
        if _json(x["metadatos"]) != d["metadatos"]:
            raise MigracionNoCuadra(f"257: el documento {d['id']} no cuadra en sus metadatos")
        for c in ("created_at", "eliminado_en"):
            if d[c] is not None and not _mismo_instante(x[c], d[c]):
                raise MigracionNoCuadra(f"257: el documento {d['id']} no cuadra en {c}")
        if _fecha(x["caduca_en"]) != _fecha(d["caduca_en"]):
            raise MigracionNoCuadra(f"257: el documento {d['id']} no cuadra en caduca_en")
    dest = _existentes(bind, "document_versions", [v["id"] for v in versiones])
    for v in versiones:
        x = dest.get(v["id"])
        if x is None:
            raise MigracionNoCuadra(f"257: falta la versión {v['id']}")
        for c in ("organization_id", "document_id", "version_num", "file_key", "file_name", "file_size",
                  "file_mime_type", "huella", "almacen", "created_by", "change_note", "estado"):
            if x[c] != v[c]:
                raise MigracionNoCuadra(f"257: la versión {v['id']} no cuadra en {c}: {x[c]!r} != {v[c]!r}")
    dest = _existentes(bind, "documentos_enlaces", [e["id"] for e in enlaces])
    for e in enlaces:
        x = dest.get(e["id"])
        if x is None:
            raise MigracionNoCuadra(f"257: falta el enlace {e['id']}")
        for c in ("organization_id", "documento_id", "entidad", "entidad_id", "rol"):
            if x[c] != e[c]:
                raise MigracionNoCuadra(f"257: el enlace {e['id']} no cuadra en {c}: {x[c]!r} != {e[c]!r}")


# ── Bajar ─────────────────────────────────────────────────────────────────────

def _org_fk():
    return sa.Column("organization_id", sa.String(36), sa.ForeignKey("organizations.id", ondelete="CASCADE"),
                     nullable=False)


def _fk(nombre, destino, borrar="CASCADE", nulo=True):
    return sa.Column(nombre, sa.String(36), sa.ForeignKey(f"{destino}.id", ondelete=borrar), nullable=nulo)


def _crear_origenes(bind) -> None:
    tablas = _tablas(bind)
    definiciones = {
        "expense_attachments": [
            sa.Column("id", sa.String(36), primary_key=True), _org_fk(),
            _fk("expense_id", "expenses", nulo=False),
            sa.Column("filename", sa.String(255), nullable=False), sa.Column("content_type", sa.String(120)),
            sa.Column("size_bytes", sa.Integer()), sa.Column("storage_key", sa.String(500), nullable=False),
            sa.Column("document_type", sa.String(40)), _fk("uploaded_by", "users", "SET NULL"),
            sa.Column("created_at", _TZ, server_default=sa.func.now())],
        "notebook_attachments": [
            sa.Column("id", sa.String(36), primary_key=True), _org_fk(),
            _fk("page_id", "notebook_pages", nulo=False), _fk("owner_id", "users", nulo=False),
            sa.Column("kind", sa.String(20), nullable=False, server_default="file"),
            sa.Column("file_key", sa.String(500), nullable=False), sa.Column("file_name", sa.String(255), nullable=False),
            sa.Column("mime_type", sa.String(120)), sa.Column("size_bytes", sa.Integer(), nullable=False,
                                                                server_default="0"),
            sa.Column("meta", sa.Text()), _fk("created_by", "users", "SET NULL"),
            sa.Column("created_at", _TZ, server_default=sa.func.now())],
        "collaboration_attachments": [
            sa.Column("id", sa.String(36), primary_key=True), _org_fk(),
            _fk("message_id", "collaboration_messages"), _fk("conversation_id", "collaboration_conversations", nulo=False),
            _fk("uploaded_by_user_id", "users", "SET NULL"), _fk("uploaded_by_client_id", "client_users", "SET NULL"),
            sa.Column("name", sa.String(500), nullable=False), sa.Column("mime_type", sa.String(160)),
            sa.Column("size_bytes", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("storage_provider", sa.String(40), nullable=False, server_default="local"),
            sa.Column("storage_key", sa.String(800), nullable=False), sa.Column("sha256", sa.String(64)),
            sa.Column("av_status", sa.String(40), nullable=False, server_default="pending"),
            sa.Column("av_scanned_at", _TZ), sa.Column("dlp_status", sa.String(40), nullable=False,
                                                       server_default="pending"),
            sa.Column("dlp_findings", sa.JSON()), sa.Column("is_quarantined", sa.Boolean(), nullable=False,
                                                            server_default="0"),
            sa.Column("preview_key", sa.String(800)), sa.Column("preview_status", sa.String(40), nullable=False,
                                                                server_default="none"),
            sa.Column("text_index", sa.Text()), sa.Column("created_at", _TZ, server_default=sa.func.now(),
                                                          nullable=False)],
        "collaboration_attachment_versions": [
            sa.Column("id", sa.String(36), primary_key=True), _org_fk(),
            _fk("attachment_id", "collaboration_attachments", nulo=False),
            sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("storage_key", sa.String(800), nullable=False),
            sa.Column("size_bytes", sa.Integer(), nullable=False, server_default="0"), sa.Column("sha256", sa.String(64)),
            _fk("uploaded_by_user_id", "users", "SET NULL"), sa.Column("notes", sa.Text()),
            sa.Column("created_at", _TZ, server_default=sa.func.now(), nullable=False),
            sa.UniqueConstraint("attachment_id", "version", name="uq_attachment_version")],
        "portal_conversation_attachments": [
            sa.Column("id", sa.String(36), primary_key=True), _org_fk(),
            _fk("conversation_id", "portal_conversations", nulo=False), _fk("message_id", "portal_conversation_messages"),
            _fk("uploaded_by_user_id", "users", "SET NULL"), _fk("uploaded_by_client_id", "client_users", "SET NULL"),
            sa.Column("name", sa.String(255), nullable=False), sa.Column("mime_type", sa.String(160)),
            sa.Column("size_bytes", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("storage_provider", sa.String(40), nullable=False, server_default="local"),
            sa.Column("storage_key", sa.String(800), nullable=False), sa.Column("sha256", sa.String(64)),
            sa.Column("av_status", sa.String(40), nullable=False, server_default="pending"),
            sa.Column("dlp_status", sa.String(40), nullable=False, server_default="pending"),
            sa.Column("is_quarantined", sa.Boolean(), nullable=False, server_default="0"),
            sa.Column("created_at", _TZ, server_default=sa.func.now(), nullable=False),
            sa.Column("deleted_at", _TZ)],
        "sd_channel_attachments": [
            sa.Column("id", sa.String(36), primary_key=True), _org_fk(),
            _fk("conversation_id", "sd_channel_conversations", nulo=False), _fk("message_id", "sd_channel_messages"),
            _fk("uploaded_by_user_id", "users", "SET NULL"), _fk("uploaded_by_client_id", "client_users", "SET NULL"),
            sa.Column("name", sa.String(255), nullable=False), sa.Column("mime_type", sa.String(160)),
            sa.Column("size_bytes", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("storage_provider", sa.String(40), nullable=False, server_default="local"),
            sa.Column("storage_key", sa.String(800), nullable=False), sa.Column("sha256", sa.String(64)),
            sa.Column("av_status", sa.String(40), nullable=False, server_default="pending"),
            sa.Column("dlp_status", sa.String(40), nullable=False, server_default="pending"),
            sa.Column("is_quarantined", sa.Boolean(), nullable=False, server_default="0"),
            sa.Column("created_at", _TZ, server_default=sa.func.now(), nullable=False),
            sa.Column("deleted_at", _TZ)],
        "client_documents": [
            sa.Column("id", sa.String(36), primary_key=True), _org_fk(), _fk("project_id", "projects", nulo=False),
            sa.Column("title", sa.String(255), nullable=False), sa.Column("description", sa.Text()),
            sa.Column("category", sa.String(50)), sa.Column("file_url", sa.String(500)),
            sa.Column("file_name", sa.String(255)), sa.Column("file_size_kb", sa.Integer()),
            sa.Column("is_visible_to_client", sa.Boolean()), sa.Column("requires_signature", sa.Boolean()),
            sa.Column("signed_by_client", sa.Boolean()), sa.Column("signed_at", _TZ),
            sa.Column("signed_by_name", sa.String(255)), sa.Column("signed_by_job_title", sa.String(255)),
            sa.Column("signature_ip", sa.String(64)), sa.Column("signed_pdf_path", sa.String(500)),
            sa.Column("signed_pdf_sha256", sa.String(64)), _fk("uploaded_by", "users", "SET NULL"),
            sa.Column("created_at", _TZ, server_default=sa.func.now())],
        "supplier_documents": [
            sa.Column("id", sa.String(36), primary_key=True), _org_fk(),
            _fk("subcontractor_id", "subcontractors", nulo=False), sa.Column("doc_type", sa.String(40), nullable=False),
            sa.Column("reference", sa.String(255)), sa.Column("issuer", sa.String(255)),
            sa.Column("issued_at", sa.Date()), sa.Column("expires_at", sa.Date()),
            sa.Column("coverage_amount", sa.Numeric(18, 2)), sa.Column("document_url", sa.String(1000)),
            sa.Column("notes", sa.Text()), _fk("verified_by", "users", "SET NULL"), sa.Column("verified_at", _TZ),
            sa.Column("expiry_notified_at", sa.Date()),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default="1"),
            sa.Column("created_at", _TZ, server_default=sa.func.now())],
        "alm_adjuntos": [
            sa.Column("id", sa.String(36), primary_key=True), _org_fk(), _fk("asset_id", "alm_assets"),
            _fk("act_id", "alm_actas"), _fk("invoice_id", "alm_facturas_proveedor"),
            _fk("document_id", "documents", nulo=False),
            sa.Column("kind", sa.String(30), nullable=False, server_default="photo"),
            _fk("uploaded_by", "users", "SET NULL"), sa.Column("created_at", _TZ, server_default=sa.func.now())],
    }
    indices = {
        "expense_attachments": ("organization_id", "expense_id", "uploaded_by"),
        "notebook_attachments": ("organization_id", "page_id", "owner_id"),
        "collaboration_attachments": ("organization_id", "message_id", "conversation_id", "uploaded_by_user_id",
                                      "uploaded_by_client_id", "sha256"),
        "collaboration_attachment_versions": ("organization_id", "attachment_id", "uploaded_by_user_id"),
        "portal_conversation_attachments": ("organization_id", "conversation_id", "message_id", "uploaded_by_user_id",
                                            "uploaded_by_client_id", "created_at"),
        "sd_channel_attachments": ("organization_id", "conversation_id", "message_id", "uploaded_by_user_id",
                                   "uploaded_by_client_id", "created_at"),
        "client_documents": ("organization_id", "project_id", "uploaded_by"),
        "supplier_documents": ("organization_id", "subcontractor_id", "verified_by"),
        "alm_adjuntos": ("organization_id", "asset_id", "act_id", "invoice_id"),
    }
    for tabla in ("expense_attachments", "notebook_attachments", "collaboration_attachments",
                  "collaboration_attachment_versions", "portal_conversation_attachments", "sd_channel_attachments",
                  "client_documents", "supplier_documents", "alm_adjuntos"):
        if tabla in tablas:
            continue
        op.create_table(tabla, *definiciones[tabla])
        for c in indices[tabla]:
            op.create_index(f"ix_{tabla}_{c}", tabla, [c])


def _por_documento(filas) -> dict:
    salida: dict = {}
    for f in filas:
        salida.setdefault(f["document_id"] if "document_id" in f else f["documento_id"], []).append(f)
    return salida


def _de(enlaces, entidad, rol=None):
    for e in enlaces:
        if e["entidad"] == entidad and (rol is None or e.get("rol") == rol):
            return e["entidad_id"]
    return None


def _bajar_filas(bind) -> dict:
    """{tabla: filas} de vuelta a partir de los documentos de módulo y de los enlaces de ALM."""
    docs = [d for d in _filas(bind, "documents") if d.get("modulo")]
    ids = [d["id"] for d in docs]
    versiones = _por_documento(v for vs in _existentes(bind, "document_versions", ids, "document_id").values()
                               for v in vs)
    enlaces = _por_documento(e for es in _existentes(bind, "documentos_enlaces", ids, "documento_id").values()
                             for e in es)
    salida = {t: [] for t in ORIGENES}

    def falta(doc, que):
        raise MigracionNoCuadra(f"257 (deshacer): el documento {doc['id']} ({doc['modulo']}) no tiene {que}")

    for d in docs:
        meta = _json(d.get("metadatos")) or {}
        vs = sorted(versiones.get(d["id"], []), key=lambda v: v["version_num"] or 0)
        es = enlaces.get(d["id"], [])
        cabeza = vs[-1] if vs else None
        base = {"id": d["id"], "organization_id": d["organization_id"], "created_at": d.get("created_at")}
        mod = d["modulo"]
        if mod in ("gastos", "cuaderno", "chat_portal", "chat_en_vivo") and len(vs) != 1:
            falta(d, "una sola versión")
        if mod == "gastos":
            salida["expense_attachments"].append({**base, "expense_id": _de(es, "expense") or falta(d, "gasto"),
                                                  "filename": (cabeza["file_name"] or d["title"])[:255],
                                                  "content_type": cabeza["file_mime_type"],
                                                  "size_bytes": cabeza["file_size"], "storage_key": cabeza["file_key"],
                                                  "document_type": meta.get("tipo_de_documento"),
                                                  "uploaded_by": d.get("created_by")})
        elif mod == "cuaderno":
            salida["notebook_attachments"].append({
                **base, "page_id": _de(es, "notebook_page") or falta(d, "página"),
                "owner_id": _de(es, "user", "dueno") or falta(d, "dueña"), "kind": meta.get("clase") or "file",
                "file_key": cabeza["file_key"], "file_name": cabeza["file_name"][:255],
                "mime_type": cabeza["file_mime_type"], "size_bytes": cabeza["file_size"] or 0,
                "meta": meta.get("meta"), "created_by": d.get("created_by")})
        elif mod == "chat":
            if cabeza is None:
                falta(d, "fichero")
            salida["collaboration_attachments"].append({
                **base, "message_id": _de(es, "collab_message"),
                "conversation_id": _de(es, "collab_conversation") or falta(d, "conversación"),
                "uploaded_by_user_id": d.get("created_by"), "uploaded_by_client_id": meta.get("subido_por_cliente"),
                "name": d["title"], "mime_type": cabeza["file_mime_type"], "size_bytes": cabeza["file_size"] or 0,
                "storage_provider": meta.get("proveedor") or "local", "storage_key": cabeza["file_key"],
                "sha256": cabeza["huella"], "av_status": meta.get("av") or "pending",
                "av_scanned_at": _iso(meta.get("av_en")), "dlp_status": meta.get("dlp") or "pending",
                "dlp_findings": meta.get("dlp_hallazgos"), "is_quarantined": bool(meta.get("cuarentena")),
                "preview_key": meta.get("vista_previa"), "preview_status": meta.get("vista_previa_estado") or "none",
                "text_index": meta.get("texto")})
            for v in vs:
                if v["id"] == _id("cabeza", d["id"]):
                    continue
                salida["collaboration_attachment_versions"].append({
                    "id": v["id"], "organization_id": d["organization_id"], "attachment_id": d["id"],
                    "version": v["version_num"], "storage_key": v["file_key"], "size_bytes": v["file_size"] or 0,
                    "sha256": v["huella"], "uploaded_by_user_id": v.get("created_by"), "notes": v.get("change_note"),
                    "created_at": v.get("created_at")})
        elif mod in ("chat_portal", "chat_en_vivo"):
            tabla, conv, msg = (("portal_conversation_attachments", "portal_conversation", "portal_message")
                                if mod == "chat_portal" else
                                ("sd_channel_attachments", "livechat_conversation", "livechat_message"))
            salida[tabla].append({
                **base, "conversation_id": _de(es, conv) or falta(d, "conversación"), "message_id": _de(es, msg),
                "uploaded_by_user_id": d.get("created_by"), "uploaded_by_client_id": meta.get("subido_por_cliente"),
                "name": d["title"][:255], "mime_type": cabeza["file_mime_type"], "size_bytes": cabeza["file_size"] or 0,
                "storage_provider": meta.get("proveedor") or "local", "storage_key": cabeza["file_key"],
                "sha256": cabeza["huella"], "av_status": meta.get("av") or "pending",
                "dlp_status": meta.get("dlp") or "pending", "is_quarantined": bool(meta.get("cuarentena")),
                "deleted_at": d.get("eliminado_en")})
        elif mod == "portal_cliente":
            salida["client_documents"].append({
                **base, "project_id": _de(es, "project") or falta(d, "proyecto"), "title": d["title"][:255],
                "description": d.get("description"), "category": meta.get("categoria"), "file_url": meta.get("url"),
                "file_name": meta.get("nombre_de_fichero"), "file_size_kb": meta.get("tamano_kb"),
                "is_visible_to_client": meta.get("visible_para_el_cliente"),
                "requires_signature": meta.get("requiere_firma"), "signed_by_client": meta.get("firmado"),
                "signed_at": _iso(meta.get("firmado_en")), "signed_by_name": meta.get("firmante"),
                "signed_by_job_title": meta.get("cargo_del_firmante"), "signature_ip": meta.get("ip_de_firma"),
                "signed_pdf_path": meta.get("pdf_firmado"), "signed_pdf_sha256": meta.get("huella_del_pdf_firmado"),
                "uploaded_by": d.get("created_by")})
        elif mod == "proveedores":
            cobertura = meta.get("cobertura")
            salida["supplier_documents"].append({
                **base, "subcontractor_id": _de(es, "subcontractor") or falta(d, "proveedor"),
                "doc_type": meta.get("tipo") or falta(d, "tipo"), "reference": meta.get("referencia"),
                "issuer": meta.get("emisor"), "issued_at": _fecha_iso(meta.get("emitido_en")),
                "expires_at": _fecha_iso(d.get("caduca_en")),
                # Como texto (lo aceptan PostgreSQL y SQLite; el `Decimal` no lo enlaza SQLite).
                "coverage_amount": _dinero(cobertura),
                "document_url": meta.get("url"), "notes": meta.get("notas"), "verified_by": meta.get("verificado_por"),
                "verified_at": _iso(meta.get("verificado_en")),
                "expiry_notified_at": _fecha_iso(meta.get("caducidad_avisada_en")),
                "is_active": True if meta.get("activo") is None else bool(meta.get("activo"))})
        else:
            falta(d, "un módulo conocido")
    # ALM: los enlaces de activo, acta y factura de cada documento forman una fila (id del primero).
    alm = [e for e in _filas(bind, "documentos_enlaces") if e["entidad"] in {x for _c, x in ALM}]
    for doc_id, es in _por_documento(alm).items():
        por_entidad = {e["entidad"]: e for e in es}
        primero = next(por_entidad[x] for _c, x in ALM if x in por_entidad)
        fila = {"id": primero["id"], "organization_id": primero["organization_id"], "document_id": doc_id,
                "kind": primero.get("rol") or "photo", "uploaded_by": primero.get("created_by"),
                "created_at": primero.get("created_at")}
        for columna, entidad in ALM:
            fila[columna] = por_entidad[entidad]["entidad_id"] if entidad in por_entidad else None
        salida["alm_adjuntos"].append(fila)
    return salida


def downgrade() -> None:
    bind = op.get_bind()
    if "modulo" not in _columnas(bind, "documents"):
        return
    _crear_origenes(bind)
    datos = _bajar_filas(bind)
    json_de = {"collaboration_attachments": ("dlp_findings",)}
    for t in reversed(ORIGENES):
        _insertar(bind, t, datos[t], json_cols=json_de.get(t, ()))
        presentes = _existentes(bind, t, [d["id"] for d in datos[t]])
        if len(presentes) < len(datos[t]):
            raise MigracionNoCuadra(f"257 (deshacer): {t} tiene {len(presentes)} de {len(datos[t])} filas")
        for d in datos[t]:
            x = presentes[d["id"]]
            for c in ("organization_id", "storage_key", "file_key", "expense_id", "page_id", "conversation_id",
                      "project_id", "subcontractor_id", "document_id", "attachment_id"):
                if c in d and x.get(c) != d[c]:
                    raise MigracionNoCuadra(f"257 (deshacer): {t} {d['id']} no cuadra en {c}")
            if t == "supplier_documents" and not _mismo_dinero(x.get("coverage_amount"), d["coverage_amount"]):
                raise MigracionNoCuadra(f"257 (deshacer): {t} {d['id']} no cuadra en coverage_amount")
        logger.info("257 (deshacer): %s <- %d filas", t, len(datos[t]))
    _moderacion_a(bind, "collaboration_attachments")

    # Fuera los documentos de módulo (con sus versiones y enlaces) y los enlaces de ALM (vuelven a su tabla).
    modulares = [r[0] for r in bind.execute(sa.text("SELECT id FROM documents WHERE modulo IS NOT NULL"))]
    for i in range(0, len(modulares), 500):
        lote = modulares[i:i + 500]
        for tabla, columna in (("document_versions", "document_id"), ("documentos_enlaces", "documento_id"),
                               ("documents", "id")):
            bind.execute(sa.text(f"DELETE FROM {tabla} WHERE {columna} IN :ids").bindparams(  # noqa: S608 - fijo
                sa.bindparam("ids", expanding=True)), {"ids": lote})
    bind.execute(sa.text("DELETE FROM documentos_enlaces WHERE entidad IN ('alm_asset', 'alm_acta', 'alm_factura')"))
    bind.execute(sa.text("DELETE FROM documentos_tipos WHERE modulo IS NOT NULL AND id NOT IN "
                         "(SELECT tipo_id FROM documents WHERE tipo_id IS NOT NULL)"))
    if bind.execute(sa.text("SELECT COUNT(*) FROM document_versions WHERE almacen <> 'documentos'")).scalar():
        raise MigracionNoCuadra("257 (deshacer): quedan versiones del gestor en otro almacén")

    for tabla, columna in (("documents", "modulo"), ("documents", "caduca_en"), ("documentos_tipos", "modulo")):
        nombre = f"ix_{tabla}_{columna}"
        if nombre in _indices(bind, tabla):
            op.drop_index(nombre, table_name=tabla)
    for tabla, columnas in (("documents", ("modulo", "caduca_en")), ("document_versions", ("almacen",)),
                            ("documentos_tipos", ("modulo",)), ("documentos_enlaces", ("rol",))):
        hay = [c for c in columnas if c in _columnas(bind, tabla)]
        if hay:
            with op.batch_alter_table(tabla) as lote:
                for c in hay:
                    lote.drop_column(c)
    _alterar(bind, subir=False)
