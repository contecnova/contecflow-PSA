"""Adjuntos del chat interno sobre el gestor documental (D-27, 01-12-2026; docs/DOCUMENTOS.md §28).

Antes, `collaboration_attachments` y `collaboration_attachment_versions`. Desde la migración 257 cada
adjunto es un documento del gestor propiedad del módulo `chat` (mismo id), con:

- sus versiones en `document_versions` (almacén `chat`: los bytes siguen en `collaboration._storage`, en la
  misma clave; la vigente es la de número más alto);
- enlaces con su conversación (`collab_conversation`) y, cuando lo tiene, su mensaje (`collab_message`);
- lo propio del chat en metadatos del tipo de sistema `sistema_adjunto_del_chat`: antivirus (`av`, `av_en`),
  DLP (`dlp`, `dlp_hallazgos`), cuarentena (`cuarentena`), miniatura (`vista_previa`,
  `vista_previa_estado`), texto para la búsqueda (`texto`), proveedor del almacén (`proveedor`) y, si lo
  subió un cliente del portal, `subido_por_cliente`.

Privacidad: solo los participantes de la conversación lo ven (`_permissions.assert_conversation_access`);
el gestor no lo lista ni lo indexa. `AdjuntoDelChat` expone los nombres de siempre para que la API y los
servicios del chat no cambien de forma.
"""
from __future__ import annotations

from app.db.buscar_texto import contiene
from typing import Iterable, Optional

from sqlalchemy.orm import Session

from app.services.documentos import adjuntos as _adjuntos
from app.services.documentos.adjuntos import Campo, Vista

MODULO = "chat"


class AdjuntoDelChat(Vista):
    """Un adjunto del chat interno (documento del módulo `chat`)."""
    MODULO = MODULO
    message_id = Campo("enlace", "collab_message")
    conversation_id = Campo("enlace", "collab_conversation")
    uploaded_by_user_id = Campo("doc", "created_by")
    uploaded_by_client_id = Campo("meta", "subido_por_cliente")
    name = Campo("doc", "title")
    mime_type = Campo("version", "file_mime_type")
    size_bytes = Campo("version", "file_size", defecto=0)
    storage_provider = Campo("meta", "proveedor", defecto="local")
    storage_key = Campo("version", "file_key")
    sha256 = Campo("version", "huella")
    av_status = Campo("meta", "av", defecto="pending")
    av_scanned_at = Campo("meta", "av_en", "instante")
    dlp_status = Campo("meta", "dlp", defecto="pending")
    dlp_findings = Campo("meta", "dlp_hallazgos")
    is_quarantined = Campo("meta", "cuarentena", "bool", defecto=False)
    preview_key = Campo("meta", "vista_previa")
    preview_status = Campo("meta", "vista_previa_estado", defecto="none")
    text_index = Campo("meta", "texto")

    @property
    def versiones(self) -> list:
        """Las versiones, de la 1 a la vigente (`version_num`, `file_key`, `file_size`, `huella`…)."""
        return sorted(self.doc.versions or [], key=lambda v: v.version_num or 0)


def crear(db: Session, *, org: str, conversation_id: str, message_id: Optional[str], nombre: str,
          mime_type: Optional[str], guardado, user_id: Optional[str], client_id: Optional[str] = None,
          av_status: str, dlp_status: str, dlp_findings=None, en_cuarentena: bool,
          av_scanned_at=None) -> AdjuntoDelChat:
    """El adjunto con su primera versión (el fichero ya está en el almacén del chat: `guardado`)."""
    doc = _adjuntos.crear(
        db, MODULO, org=org, titulo=nombre, creado_por=user_id,
        enlaces=[("collab_conversation", conversation_id), ("collab_message", message_id)],
        metadatos={"subido_por_cliente": client_id, "proveedor": guardado.storage_provider, "av": av_status,
                   "av_en": None, "dlp": dlp_status, "dlp_hallazgos": dlp_findings, "cuarentena": bool(en_cuarentena),
                   "vista_previa": None, "vista_previa_estado": "none", "texto": None},
        fichero={"clave": guardado.storage_key, "nombre": nombre, "tamano": guardado.size_bytes, "mime": mime_type,
                 "huella": guardado.sha256, "almacen": _adjuntos.ALMACEN_CHAT})
    adjunto = AdjuntoDelChat(doc)
    if av_scanned_at is not None:
        adjunto.av_scanned_at = av_scanned_at
    return adjunto


def uno(db: Session, attachment_id: Optional[str], org: Optional[str] = None) -> Optional[AdjuntoDelChat]:
    return AdjuntoDelChat.o_nada(_adjuntos.uno(db, MODULO, attachment_id, org))


def de_mensajes(db: Session, message_ids: Iterable[str]) -> list:
    """Los adjuntos de esos mensajes."""
    ids = [i for i in set(message_ids or []) if i]
    if not ids:
        return []
    from app.models.documents import Document
    return AdjuntoDelChat.de(_adjuntos.consulta(db, MODULO).filter(_adjuntos.enlazado("collab_message", ids))
                             .order_by(Document.created_at, Document.id).all())


def de_conversaciones(db: Session, conversation_ids, org: Optional[str] = None) -> list:
    """Los adjuntos de esas conversaciones (lista de ids o subconsulta)."""
    from app.models.documents import Document
    return AdjuntoDelChat.de(_adjuntos.consulta(db, MODULO, org=org)
                             .filter(_adjuntos.enlazado("collab_conversation", conversation_ids))
                             .order_by(Document.created_at, Document.id).all())


def de_clientes(db: Session, org: str, client_ids: Iterable[str]) -> list:
    """Los que subieron esos clientes del portal (metadato `subido_por_cliente`)."""
    ids = [str(i) for i in set(client_ids or []) if i]
    if not ids:
        return []
    from app.models.documents import Document
    return AdjuntoDelChat.de(_adjuntos.consulta(db, MODULO, org=org)
                             .filter(Document.metadatos["subido_por_cliente"].as_string().in_(ids))
                             .order_by(Document.created_at, Document.id).all())


def por_clave(db: Session, clave: str) -> Optional[AdjuntoDelChat]:
    """El adjunto cuya versión guarda esa clave del almacén del chat."""
    doc = _adjuntos.por_clave(db, _adjuntos.ALMACEN_CHAT, clave)
    return AdjuntoDelChat(doc) if doc is not None and doc.modulo == MODULO else None


def buscar(db: Session, org: str, texto: Optional[str], limite: int) -> list:
    """Los más recientes de la empresa cuyo nombre contiene `texto`."""
    from app.models.documents import Document
    q = _adjuntos.consulta(db, MODULO, org=org)
    if texto:
        q = q.filter(contiene(Document.title, texto))
    return AdjuntoDelChat.de(q.order_by(Document.created_at.desc()).limit(limite).all())


def anadir_version(db: Session, adjunto: AdjuntoDelChat, guardado, *, user_id: Optional[str],
                   notas: Optional[str]) -> int:
    """Una versión nueva (pasa a ser la vigente). Devuelve su número."""
    v = _adjuntos.anadir_version(db, adjunto.doc, clave=guardado.storage_key, nombre=adjunto.name,
                                 tamano=guardado.size_bytes, mime=adjunto.mime_type, huella=guardado.sha256,
                                 almacen=_adjuntos.ALMACEN_CHAT, creado_por=user_id, nota=notas)
    return v.version_num


def borrar(db: Session, adjunto: AdjuntoDelChat) -> None:
    """Borra el adjunto con sus versiones; sus ficheros (y la miniatura) salen del almacén al confirmar."""
    _adjuntos.borrar(db, adjunto.doc)


__all__ = ["AdjuntoDelChat", "MODULO", "anadir_version", "borrar", "buscar", "crear", "de_clientes", "de_conversaciones",
           "de_mensajes", "por_clave", "uno"]
