"""Documentos propiedad de un módulo (D-27, 01-12-2026; docs/DOCUMENTOS.md §28).

Los adjuntos de los módulos (justificantes de gasto, adjuntos del cuaderno, del chat interno, del chat
del portal y del chat en vivo, documentos del portal del cliente y documentos de proveedor) ya no
tienen tabla propia: son documentos del gestor (`documents` + `document_versions` +
`documentos_enlaces`) con:

- `documents.modulo`: el módulo dueño. Un documento con módulo **no sale** en las listas, la
  búsqueda, el índice de conocimiento, la papelera ni las carpetas del gestor
  (`permisos.legibles`, `permisos.nivel_en_documento`, `enlaces.de_la_ficha` y cada consulta del
  gestor lo excluyen); su permiso lo decide el módulo con sus reglas de siempre.
- `document_versions.almacen`: dónde están los bytes (`documentos`, el almacén de siempre del
  gestor, o `chat`, el de los chats). La migración 257 no copió ni un byte: cada versión apunta a la
  misma clave en el mismo almacén.
- Un **tipo documental de sistema** por módulo (`documentos_tipos.modulo`), con sus metadatos
  (`campos`, es/en/zh): lo propio de cada adjunto (tipo de justificante; clase y trazos o
  transcripción del cuaderno; antivirus, DLP, cuarentena, vista previa y texto del chat; firma del
  cliente con IP, PDF y huella; caducidad, cobertura y verificación del certificado de proveedor)
  vive en `documents.metadatos`.
- Enlaces (`documentos_enlaces`) con la ficha: gasto, página del cuaderno (y su dueña), conversación
  y mensaje de cada chat, proyecto del cliente, proveedor.

Cada módulo trabaja con una **vista** (`Vista`) que expone sus nombres de siempre sobre el
documento, así sus respuestas de la API no cambian de forma. Borrar el documento borra sus ficheros
al confirmar (`app/db/adjuntos_de_modulo.py`); si la ficha dueña desaparece, el documento también
(al momento si se borra por el ORM; si no, el barrido diario `purgar_huerfanos`), siempre con el
bloqueo legal por delante.
"""
from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from typing import Iterable, Optional
import importlib
from app.core.codigos_de_error import ErrorConCodigo
from app.db.bloqueo_legal import _bloqueo_de, bloqueos_activos
from app.services.documentos.marca_de_agua import preparar_entrega
from sqlalchemy import select

logger = logging.getLogger(__name__)

#: Almacenes de ficheros que conoce el gestor (`document_versions.almacen`).
ALMACEN_DOCUMENTOS = "documentos"
ALMACEN_CHAT = "chat"
ALMACENES = (ALMACEN_DOCUMENTOS, ALMACEN_CHAT)


@dataclass(frozen=True)
class Modulo:
    """Un módulo dueño de documentos."""
    clave: str                       # valor de `documents.modulo`
    tipo: str                        # clave del tipo documental de sistema
    nombres: dict                    # nombre del tipo {es, en, zh}
    almacen: str                     # almacén por defecto de sus ficheros
    #: Fichas cuya desaparición borra el documento (las antiguas claves ajenas en cascada):
    #: entidad del enlace -> (módulo python, clase).
    cascada: dict = field(default_factory=dict)
    #: Tipo de `app/db/bloqueo_legal.TIPOS` con su retención y bloqueo legal.
    tipo_legal: str = ""
    #: Metadatos que guardan una clave de fichero (se borran con el documento).
    ficheros_en_metadatos: tuple = ()
    #: Metadatos del tipo: (clave, tipo de campo, {es, en, zh}).
    campos: tuple = ()


def _c(clave: str, tipo: str, es: str, en: str, zh: str) -> tuple:
    return (clave, tipo, {"es": es, "en": en, "zh": zh})


_CAMPOS_DE_CHAT = (
    _c("subido_por_cliente", "texto", "Subido por el cliente (usuario del portal)", "Uploaded by the client (portal user)",
       "由客户上传(门户用户)"),
    _c("proveedor", "texto", "Proveedor del almacén", "Storage provider", "存储提供方"),
    _c("av", "lista", "Antivirus", "Antivirus", "防病毒"),
    _c("dlp", "lista", "Prevención de fuga de datos", "Data loss prevention", "数据防泄漏"),
    _c("cuarentena", "booleano", "En cuarentena", "Quarantined", "已隔离"),
)

MODULOS: dict[str, Modulo] = {
    "gastos": Modulo(
        "gastos", "sistema_justificante_de_gasto",
        {"es": "Justificante de gasto", "en": "Expense receipt", "zh": "费用凭证"},
        ALMACEN_DOCUMENTOS, {"expense": ("app.models.expenses", "Expense")}, "expense_attachments",
        campos=(_c("tipo_de_documento", "texto", "Tipo de documento (política de gastos)",
                   "Document type (expense policy)", "单据类型(费用政策)"),)),
    "cuaderno": Modulo(
        "cuaderno", "sistema_adjunto_de_cuaderno",
        {"es": "Adjunto del cuaderno", "en": "Notebook attachment", "zh": "笔记本附件"},
        ALMACEN_DOCUMENTOS,
        {"notebook_page": ("app.models.cuaderno", "NotebookPage"), "user": ("app.models.user", "User")},
        "notebook_attachments",
        campos=(_c("clase", "lista", "Clase (fichero, imagen, dibujo, audio)", "Kind (file, image, drawing, audio)",
                   "类别(文件、图片、绘图、音频)"),
                _c("meta", "texto_largo", "Trazos del dibujo o transcripción", "Drawing strokes or transcript",
                   "绘图笔迹或转录"))),
    "chat": Modulo(
        "chat", "sistema_adjunto_del_chat",
        {"es": "Adjunto del chat", "en": "Chat attachment", "zh": "聊天附件"},
        ALMACEN_CHAT,
        {"collab_conversation": ("app.models.collaboration", "CollaborationConversation"),
         "collab_message": ("app.models.collaboration", "CollaborationMessage")},
        "collaboration_attachments", ficheros_en_metadatos=("vista_previa",),
        campos=_CAMPOS_DE_CHAT + (
            _c("av_en", "texto", "Analizado por el antivirus", "Antivirus scan time", "防病毒扫描时间"),
            _c("dlp_hallazgos", "texto_largo", "Hallazgos de la DLP", "DLP findings", "数据防泄漏发现"),
            _c("vista_previa", "texto", "Miniatura", "Thumbnail", "缩略图"),
            _c("vista_previa_estado", "lista", "Estado de la miniatura", "Thumbnail status", "缩略图状态"),
            _c("texto", "texto_largo", "Texto para la búsqueda", "Text for search", "用于搜索的文本"))),
    "chat_portal": Modulo(
        "chat_portal", "sistema_adjunto_del_chat_del_portal",
        {"es": "Adjunto del chat del portal", "en": "Portal chat attachment", "zh": "门户聊天附件"},
        ALMACEN_CHAT,
        {"portal_conversation": ("app.models.portal_conversations", "PortalConversation"),
         "portal_message": ("app.models.portal_conversations", "PortalConversationMessage")},
        "portal_conversation_attachments", campos=_CAMPOS_DE_CHAT),
    "chat_en_vivo": Modulo(
        "chat_en_vivo", "sistema_adjunto_del_chat_en_vivo",
        {"es": "Adjunto del chat en vivo", "en": "Live chat attachment", "zh": "在线聊天附件"},
        ALMACEN_CHAT,
        {"livechat_conversation": ("app.models.service_desk.mercado", "ChannelConversation"),
         "livechat_message": ("app.models.service_desk.mercado", "ChannelMessage")},
        "sd_channel_attachments", campos=_CAMPOS_DE_CHAT),
    "portal_cliente": Modulo(
        "portal_cliente", "sistema_documento_del_portal",
        {"es": "Documento del portal del cliente", "en": "Client portal document", "zh": "客户门户文档"},
        ALMACEN_DOCUMENTOS, {"project": ("app.models.project", "Project")}, "client_documents",
        campos=(
            _c("categoria", "texto", "Categoría", "Category", "类别"),
            _c("url", "url", "Enlace del fichero", "File link", "文件链接"),
            _c("nombre_de_fichero", "texto", "Nombre del fichero", "File name", "文件名"),
            _c("tamano_kb", "numero", "Tamaño (KB)", "Size (KB)", "大小(KB)"),
            _c("visible_para_el_cliente", "booleano", "Visible para el cliente", "Visible to the client", "客户可见"),
            _c("requiere_firma", "booleano", "Requiere firma", "Requires signature", "需要签署"),
            _c("firmado", "booleano", "Firmado por el cliente", "Signed by the client", "客户已签署"),
            _c("firmado_en", "texto", "Firmado el", "Signed at", "签署时间"),
            _c("firmante", "texto", "Firmante", "Signer", "签署人"),
            _c("cargo_del_firmante", "texto", "Cargo del firmante", "Signer's job title", "签署人职务"),
            _c("ip_de_firma", "texto", "IP de la firma", "Signature IP", "签署 IP"),
            _c("pdf_firmado", "texto", "PDF firmado", "Signed PDF", "已签署 PDF"),
            _c("huella_del_pdf_firmado", "texto", "Huella del PDF firmado", "Signed PDF fingerprint",
               "已签署 PDF 指纹"))),
    "proveedores": Modulo(
        "proveedores", "sistema_documento_de_proveedor",
        {"es": "Documento de proveedor", "en": "Supplier document", "zh": "供应商文件"},
        ALMACEN_DOCUMENTOS, {"subcontractor": ("app.models.enterprise", "Subcontractor")}, "supplier_documents",
        campos=(
            _c("tipo", "texto", "Tipo (DPA, NDA, ISO 27001, seguro…)", "Type (DPA, NDA, ISO 27001, insurance…)",
               "类型(DPA、NDA、ISO 27001、保险…)"),
            _c("referencia", "texto", "Referencia", "Reference", "编号"),
            _c("emisor", "texto", "Emisor", "Issuer", "签发方"),
            _c("emitido_en", "fecha", "Emitido el", "Issued on", "签发日期"),
            _c("cobertura", "numero", "Cobertura", "Coverage", "保额"),
            _c("url", "url", "Enlace del documento", "Document link", "文件链接"),
            _c("notas", "texto_largo", "Notas", "Notes", "备注"),
            _c("verificado_por", "persona", "Verificado por", "Verified by", "核验人"),
            _c("verificado_en", "texto", "Verificado el", "Verified at", "核验时间"),
            _c("caducidad_avisada_en", "fecha", "Aviso de caducidad enviado el", "Expiry notice sent on",
               "到期提醒发送日期"),
            _c("activo", "booleano", "Activo", "Active", "有效"))),
    # PENDIENTE 27 (06-12-2026, migración 268): el repositorio del expediente del flujo de demanda.
    "demanda": Modulo(
        "demanda", "sistema_documento_de_demanda",
        {"es": "Documento del expediente de demanda", "en": "Demand request document", "zh": "需求申请文档"},
        ALMACEN_DOCUMENTOS, {"demand_request": ("app.models.demanda", "DemandRequest")}, "demand_documents",
        campos=(
            _c("etiqueta", "lista", "Etiqueta (fase o anexo)", "Tag (phase or annex)", "标签(阶段或附件)"),
            _c("fase", "texto", "Fase", "Phase", "阶段"),
            _c("anexo", "booleano", "Anexo registrado", "Registered annex", "登记附件"),
            _c("datos_personales", "booleano", "Contiene datos personales", "Contains personal data", "包含个人数据"),
            _c("interno", "booleano", "Interno (el cliente no lo ve)", "Internal (hidden from the client)",
               "内部(客户不可见)"),
            _c("subido_por_cliente", "texto", "Subido por el cliente (usuario del portal)",
               "Uploaded by the client (portal user)", "由客户上传(门户用户)"),
            _c("subido_por", "texto", "Subido por", "Uploaded by", "上传者"))),
    # PENDIENTE 51 (09-12-2026, migración 286): audio y transcripción de una llamada del portal grabada en el
    # servidor con el consentimiento de todos (`portal_conversation_service.grabacion_en_servidor`).
    "grabacion_portal": Modulo(
        "grabacion_portal", "sistema_grabacion_de_llamada_del_portal",
        {"es": "Grabación de llamada del portal", "en": "Portal call recording", "zh": "门户通话录音"},
        ALMACEN_DOCUMENTOS,
        {"portal_call_recording": ("app.models.grabacion_con_clientes", "PortalCallServerRecording")},
        "portal_call_server_recordings",
        campos=(
            _c("canal", "texto", "Chat del portal", "Portal chat", "门户聊天"),
            _c("llamada", "texto", "Llamada", "Call", "通话"),
            _c("ronda", "numero", "Ronda de consentimiento", "Consent round", "同意轮次"),
            _c("rol", "lista", "Contenido (audio o transcripción)", "Content (audio or transcript)", "内容(音频或转录)"),
            _c("proveedor_stt", "texto", "Proveedor de voz a texto", "Speech-to-text provider", "语音转文字提供方"),
            _c("local", "booleano", "Transcrito en local", "Transcribed locally", "本地转录"))),
}


def modulo(clave: str) -> Modulo:
    return MODULOS[clave]


def es_de_modulo(doc) -> bool:
    return bool(getattr(doc, "modulo", None))


# ── Tipo documental de sistema ───────────────────────────────────────────────

def _campos_del_tipo(m: Modulo) -> list:
    return [{"clave": c, "tipo": t, "obligatorio": False, "etiquetas": dict(e)} for c, t, e in m.campos]


def tipo_de(db, org: str, clave_modulo: str) -> Optional[str]:
    """El id del tipo de sistema del módulo en la empresa (lo crea o lo pone al día)."""
    # import tardío: ciclo con app.models.documents
    from app.models.documents import DocumentoTipo
    if not org:
        return None
    m = MODULOS[clave_modulo]
    t = (db.query(DocumentoTipo)
         .filter(DocumentoTipo.organization_id == org, DocumentoTipo.clave == m.tipo).first())
    campos = _campos_del_tipo(m)
    if t is None:
        t = DocumentoTipo(organization_id=org, clave=m.tipo, nombres=dict(m.nombres), campos=campos,
                          modulo=m.clave, orden=1000)
        db.add(t)
        db.flush()
        return t.id
    if t.modulo != m.clave or t.campos != campos or t.nombres != m.nombres:
        t.modulo, t.campos, t.nombres = m.clave, campos, dict(m.nombres)
    return t.id


# ── Consultas ────────────────────────────────────────────────────────────────

def enlazado(entidad: str, entidad_id, rol: Optional[str] = None):
    """Predicado SQL sobre `Document`: enlazado con esa ficha (un id, una lista o una subconsulta)."""
    # import tardío: ciclo con app.models.documents
    from app.models.documents import Document, DocumentoEnlace
    condiciones = [DocumentoEnlace.entidad == entidad]
    if isinstance(entidad_id, (list, tuple, set, frozenset)):
        condiciones.append(DocumentoEnlace.entidad_id.in_([str(i) for i in entidad_id if i] or [""]))
    elif hasattr(entidad_id, "subquery") or hasattr(entidad_id, "scalar_subquery"):
        condiciones.append(DocumentoEnlace.entidad_id.in_(entidad_id))
    else:
        condiciones.append(DocumentoEnlace.entidad_id == str(entidad_id))
    if rol is not None:
        condiciones.append(DocumentoEnlace.rol == rol)
    return Document.id.in_(select(DocumentoEnlace.documento_id).where(*condiciones))


def consulta(db, clave_modulo: str, *, entidad: Optional[str] = None, entidad_id=None, org: Optional[str] = None):
    """`Query[Document]` de los documentos del módulo (de esa ficha, si se da)."""
    # import tardío: ciclo con app.models.documents
    from app.models.documents import Document
    q = db.query(Document).filter(Document.modulo == clave_modulo)
    if org:
        q = q.filter(Document.organization_id == org)
    if entidad is not None:
        q = q.filter(enlazado(entidad, entidad_id))
    return q


def uno(db, clave_modulo: str, ident: Optional[str], org: Optional[str] = None):
    """El documento del módulo con ese id (o `None`)."""
    # import tardío: ciclo con app.models.documents
    from app.models.documents import Document
    if not ident:
        return None
    q = db.query(Document).filter(Document.id == str(ident), Document.modulo == clave_modulo)
    if org:
        q = q.filter(Document.organization_id == org)
    return q.first()


def por_clave(db, almacen: str, clave: str):
    """El documento de módulo cuya versión guarda esa clave en ese almacén (o `None`)."""
    # import tardío: ciclo con app.models.documents
    from app.models.documents import Document, DocumentVersion
    v = (db.query(DocumentVersion).join(Document, Document.id == DocumentVersion.document_id)
         .filter(DocumentVersion.file_key == clave, DocumentVersion.almacen == almacen, Document.modulo.isnot(None))
         .order_by(DocumentVersion.version_num.desc()).first())
    return v.document if v is not None else None


# ── Versiones, enlaces y metadatos ───────────────────────────────────────────

def cabeza(doc):
    """La versión vigente (la de número más alto) o `None` si el documento no tiene fichero."""
    versiones = list(getattr(doc, "versions", None) or [])
    return max(versiones, key=lambda v: v.version_num or 0) if versiones else None


def enlace_de(doc, entidad: str, rol: Optional[str] = None) -> Optional[str]:
    for e in getattr(doc, "enlaces", None) or []:
        if e.entidad == entidad and (rol is None or e.rol == rol):
            return e.entidad_id
    return None


def poner_enlace(doc, entidad: str, entidad_id, rol: Optional[str] = None, creado_por: Optional[str] = None) -> None:
    """Deja el documento enlazado con esa ficha de esa entidad (y rol); vacío quita el enlace."""
    # import tardío: ciclo con app.models.documents
    from app.models.documents import DocumentoEnlace
    actuales = [e for e in (doc.enlaces or []) if e.entidad == entidad and (rol is None or e.rol == rol)]
    if not entidad_id:
        for e in actuales:
            doc.enlaces.remove(e)
        return
    entidad_id = str(entidad_id)
    if actuales:
        actuales[0].entidad_id = entidad_id
        for e in actuales[1:]:
            doc.enlaces.remove(e)
        return
    doc.enlaces.append(DocumentoEnlace(organization_id=doc.organization_id, entidad=entidad, entidad_id=entidad_id,
                                       rol=rol, created_by=creado_por))


def meta(doc, clave: str, defecto=None):
    return (getattr(doc, "metadatos", None) or {}).get(clave, defecto)


def poner_meta(doc, **valores) -> None:
    """Cambia metadatos (reasigna el diccionario para que el ORM vea el cambio)."""
    nuevos = dict(doc.metadatos or {})
    nuevos.update(valores)
    doc.metadatos = nuevos


def anadir_version(db, doc, *, clave: str, nombre: str, tamano: Optional[int] = None, mime: Optional[str] = None,
                   huella: Optional[str] = None, almacen: Optional[str] = None, creado_por: Optional[str] = None,
                   nota: Optional[str] = None):
    """Una versión nueva y vigente (la anterior pasa a obsoleta)."""
    # import tardío: ciclo con app.models.documents
    from app.models.documents import DocumentVersion
    ahora = datetime.now(timezone.utc)
    anterior = cabeza(doc)
    if anterior is not None and anterior.estado == "vigente":
        anterior.estado, anterior.obsoleto_desde = "obsoleto", ahora
    almacen = almacen or MODULOS[doc.modulo].almacen
    if almacen not in ALMACENES:
        raise ErrorConCodigo("valor_no_valido", detail=f"almacén desconocido: {almacen}", valor=almacen)
    v = DocumentVersion(organization_id=doc.organization_id,
                        version_num=(anterior.version_num if anterior is not None else 0) + 1,
                        file_key=clave, file_name=(nombre or "fichero")[:500], file_size=tamano,
                        file_mime_type=(mime or None) and mime[:160], huella=huella, almacen=almacen,
                        created_by=creado_por, change_note=nota, estado="vigente", vigente_desde=ahora)
    doc.versions.append(v)
    return v


def crear(db, clave_modulo: str, *, org: str, titulo: str, creado_por: Optional[str] = None,
          enlaces: Iterable[tuple] = (), metadatos: Optional[dict] = None, fichero: Optional[dict] = None,
          descripcion: Optional[str] = None, caduca_en: Optional[date] = None, id: Optional[str] = None):
    """Crea el documento del módulo (con su fichero, si lo hay, y sus enlaces). No confirma.

    `id`: el id que tendrá (por defecto uno nuevo); lo usan las semillas y las pruebas.

    `enlaces`: tuplas `(entidad, id)` o `(entidad, id, rol)`; las vacías se ignoran.
    `fichero`: `{clave, nombre, tamano, mime, huella, almacen}` (ver `anadir_version`)."""
    # import tardío: ciclo con app.models.documents
    from app.models.documents import ApprovalStatus, Document
    if clave_modulo not in MODULOS:
        raise ErrorConCodigo("modulo_desconocido", detail=f"módulo desconocido: {clave_modulo}", modulo=clave_modulo)
    if not org:
        raise ErrorConCodigo("empresa_requerida", detail="un documento de módulo necesita empresa")
    doc = Document(id=id or str(uuid.uuid4()), organization_id=org, title=(titulo or "—")[:500], description=descripcion,
                   modulo=clave_modulo, tipo_id=tipo_de(db, org, clave_modulo), metadatos=dict(metadatos or {}),
                   created_by=creado_por, caduca_en=caduca_en, is_archived=False, requires_approval=False,
                   approval_status=ApprovalStatus.pending)
    db.add(doc)
    for enlace in enlaces:
        entidad, entidad_id = enlace[0], enlace[1]
        rol = enlace[2] if len(enlace) > 2 else None
        if entidad_id:
            poner_enlace(doc, entidad, entidad_id, rol, creado_por)
    if fichero:
        anadir_version(db, doc, creado_por=creado_por, **fichero)
    db.flush()
    return doc


def borrar(db, doc) -> None:
    """Borra el documento (versiones y enlaces en cascada). Sus ficheros se borran al confirmar
    (`app/db/adjuntos_de_modulo.py`); el bloqueo legal lo impide (`BloqueoLegalActivo`)."""
    db.delete(doc)


def ficheros_de(doc) -> list[tuple[str, str]]:
    """`(almacén, clave)` de todo lo que el documento guarda (versiones y miniaturas)."""
    pares = [(v.almacen or ALMACEN_DOCUMENTOS, v.file_key) for v in (getattr(doc, "versions", None) or [])
             if v.file_key]
    m = MODULOS.get(getattr(doc, "modulo", None) or "")
    if m is not None:
        for clave in m.ficheros_en_metadatos:
            valor = meta(doc, clave)
            if valor:
                pares.append((m.almacen, valor))
    return list(dict.fromkeys(pares))


# ── Almacenes ────────────────────────────────────────────────────────────────

def leer(version) -> bytes:
    """Los bytes de una versión, del almacén donde están."""
    if (version.almacen or ALMACEN_DOCUMENTOS) == ALMACEN_CHAT:
        # import tardío: ciclo con app.services.collaboration._storage
        from app.services.collaboration._storage import storage
        return storage.read(version.file_key)
    # import tardío: ciclo con app.services.s3_service
    from app.services.s3_service import file_storage
    return file_storage.get_file_bytes(version.file_key)


def borrar_fichero(almacen: str, clave: str) -> None:
    """Quita un fichero de su almacén. Un fichero que ya no está no es un error."""
    if almacen == ALMACEN_CHAT:
        # import tardío: ciclo con app.services.collaboration._storage
        from app.services.collaboration._storage import storage
        storage.delete(clave)
        return
    # import tardío: ciclo con app.services.s3_service
    from app.services.s3_service import file_storage
    file_storage.delete_file(clave)


def entregar(db, usuario, doc, datos: bytes) -> tuple[bytes, str, str]:
    """`(contenido, nombre, mime)` de la versión vigente con la marca de agua del gestor si su
    clasificación efectiva llega al umbral de la empresa (docs/DOCUMENTOS.md §26)."""
    version = cabeza(doc)
    contenido, _estado, nombre, mime = preparar_entrega(db, usuario, doc, version, datos)
    return contenido, nombre, mime


def necesita_marca(db, doc) -> bool:
    # import tardío: los tests sustituyen `necesita`
    from app.services.documentos.marca_de_agua import necesita
    return necesita(db, doc)


# ── Vista del módulo ─────────────────────────────────────────────────────────

def _a_json(valor, tipo: str):
    if valor is None:
        return None
    if tipo == "instante":
        if isinstance(valor, str):
            return valor
        if valor.tzinfo is None:
            valor = valor.replace(tzinfo=timezone.utc)
        return valor.astimezone(timezone.utc).isoformat()
    if tipo == "fecha":
        return valor if isinstance(valor, str) else valor.isoformat()
    if tipo == "dinero":
        return str(valor)
    if tipo == "bool":
        return bool(valor)
    return valor


def _de_json(valor, tipo: str):
    if valor is None:
        return None
    if tipo == "instante" and isinstance(valor, str):
        v = datetime.fromisoformat(valor)
        return v if v.tzinfo else v.replace(tzinfo=timezone.utc)
    if tipo == "fecha" and isinstance(valor, str):
        return date.fromisoformat(valor[:10])
    if tipo == "dinero":
        return float(valor)
    if tipo == "bool":
        return bool(valor)
    return valor


class Campo:
    """Atributo de una vista: `doc` (columna del documento), `version` (de la versión vigente),
    `enlace` (id de la ficha enlazada; `entidad` o `entidad:rol`) o `meta` (metadato)."""

    def __init__(self, donde: str, clave: str, tipo: str = "", defecto=None):
        self.donde, self.clave, self.tipo, self.defecto = donde, clave, tipo, defecto

    def __set_name__(self, owner, name):
        self.nombre = name

    def _entidad(self):
        entidad, _, rol = self.clave.partition(":")
        return entidad, (rol or None)

    def __get__(self, obj, owner=None):
        if obj is None:
            return self
        doc = obj.doc
        if self.donde == "doc":
            return getattr(doc, self.clave)
        if self.donde == "version":
            v = cabeza(doc)
            return getattr(v, self.clave) if v is not None else self.defecto
        if self.donde == "enlace":
            return enlace_de(doc, *self._entidad())
        valor = (doc.metadatos or {}).get(self.clave)
        return self.defecto if valor is None else _de_json(valor, self.tipo)

    def __set__(self, obj, valor):
        doc = obj.doc
        if self.donde == "doc":
            setattr(doc, self.clave, valor)
        elif self.donde == "version":
            v = cabeza(doc)
            if v is None:
                raise AttributeError(f"{self.nombre}: el documento no tiene fichero")
            setattr(v, self.clave, valor)
        elif self.donde == "enlace":
            entidad, rol = self._entidad()
            poner_enlace(doc, entidad, valor, rol)
        else:
            poner_meta(doc, **{self.clave: _a_json(valor, self.tipo)})


class Vista:
    """Lo que un módulo ve de su documento, con sus nombres de siempre."""
    MODULO = ""

    id = Campo("doc", "id")
    organization_id = Campo("doc", "organization_id")
    created_at = Campo("doc", "created_at")

    def __init__(self, doc):
        self.doc = doc

    def __eq__(self, otro):
        return isinstance(otro, Vista) and otro.doc is self.doc

    def __hash__(self):
        return hash(id(self.doc))

    def __repr__(self) -> str:
        return f"<{type(self).__name__} id={self.doc.id!r}>"

    @property
    def version(self):
        return cabeza(self.doc)

    @classmethod
    def de(cls, docs) -> list:
        return [cls(d) for d in docs]

    @classmethod
    def o_nada(cls, doc):
        return cls(doc) if doc is not None else None


class AdjuntoDeConversacion(Vista):
    """Lo común de un adjunto de chat (portal y en vivo): fichero en el almacén del chat, antivirus, DLP,
    cuarentena y retirada (`eliminado_en`). Cada chat define su módulo y sus enlaces de conversación y mensaje."""
    uploaded_by_user_id = Campo("doc", "created_by")
    uploaded_by_client_id = Campo("meta", "subido_por_cliente")
    name = Campo("doc", "title")
    mime_type = Campo("version", "file_mime_type")
    size_bytes = Campo("version", "file_size", defecto=0)
    storage_provider = Campo("meta", "proveedor", defecto="local")
    storage_key = Campo("version", "file_key")
    sha256 = Campo("version", "huella")
    av_status = Campo("meta", "av", defecto="pending")
    dlp_status = Campo("meta", "dlp", defecto="pending")
    is_quarantined = Campo("meta", "cuarentena", "bool", defecto=False)
    deleted_at = Campo("doc", "eliminado_en")


def crear_de_conversacion(db, clave_modulo: str, *, org: str, conversacion: tuple, mensaje: tuple, nombre: str,
                          mime: Optional[str], guardado, user_id: Optional[str], client_id: Optional[str],
                          av_status: str, dlp_status: str, en_cuarentena: bool):
    """Un adjunto de chat (portal o en vivo) con su versión 1 en el almacén del chat. `conversacion` y `mensaje`
    son `(entidad, id)`."""
    return crear(db, clave_modulo, org=org, titulo=nombre, creado_por=user_id, enlaces=[conversacion, mensaje],
                 metadatos={"subido_por_cliente": client_id, "proveedor": guardado.storage_provider, "av": av_status,
                            "dlp": dlp_status, "cuarentena": bool(en_cuarentena)},
                 fichero={"clave": guardado.storage_key, "nombre": nombre, "tamano": guardado.size_bytes,
                          "mime": mime, "huella": guardado.sha256, "almacen": ALMACEN_CHAT})


def de_clientes(db, clave_modulo: str, org: str, client_ids) -> list:
    """Documentos del módulo que subieron esos clientes del portal (metadato `subido_por_cliente`)."""
    # import tardío: ciclo con app.models.documents
    from app.models.documents import Document
    ids = [str(i) for i in set(client_ids or []) if i]
    if not ids:
        return []
    return (consulta(db, clave_modulo, org=org)
            .filter(Document.metadatos["subido_por_cliente"].as_string().in_(ids))
            .order_by(Document.created_at, Document.id).all())


# ── Huérfanos (la ficha dueña ya no existe) ──────────────────────────────────

def _clase(ruta: tuple):
    return getattr(importlib.import_module(ruta[0]), ruta[1])


def purgar_huerfanos(db, org) -> dict:
    """Borra los documentos de módulo cuya ficha dueña ya no existe (lo que antes hacía la clave
    ajena en cascada cuando la ficha se borraba fuera del ORM), salvo los que tienen un bloqueo
    legal. Lo inmediato lo hace `app/db/adjuntos_de_modulo.py`; esto recoge lo que se borró en
    bloque o por cascada de la base."""
    # import tardío: ciclo con app.models.documents
    from app.models.documents import Document, DocumentoEnlace
    bloqueos = bloqueos_activos(db, org)
    informe = {"borrados": 0, "bloqueados": 0}
    for m in MODULOS.values():
        for entidad, ruta in m.cascada.items():
            M = _clase(ruta)
            sueltos = select(DocumentoEnlace.documento_id).where(
                DocumentoEnlace.entidad == entidad, DocumentoEnlace.organization_id == org,
                ~DocumentoEnlace.entidad_id.in_(select(M.id)))
            for doc in db.query(Document).filter(Document.organization_id == org, Document.modulo == m.clave,
                                                 Document.id.in_(sueltos)).all():
                if m.tipo_legal and _bloqueo_de(m.tipo_legal, doc, bloqueos) is not None:
                    informe["bloqueados"] += 1
                    continue
                db.delete(doc)
                informe["borrados"] += 1
    db.commit()
    if informe["borrados"]:
        logger.info("documentos de módulo huérfanos borrados en %s: %s", org, informe)
    return informe


__all__ = ["ALMACENES", "ALMACEN_CHAT", "ALMACEN_DOCUMENTOS", "AdjuntoDeConversacion", "Campo", "MODULOS",
           "Modulo", "Vista", "anadir_version", "borrar", "borrar_fichero", "cabeza", "consulta", "crear",
           "crear_de_conversacion", "de_clientes", "enlace_de", "enlazado",
           "entregar", "es_de_modulo", "ficheros_de", "leer", "meta", "modulo", "necesita_marca", "poner_enlace",
           "poner_meta", "por_clave", "purgar_huerfanos", "tipo_de", "uno"]
