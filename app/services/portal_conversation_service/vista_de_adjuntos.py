"""Adjuntos del chat del portal sobre el gestor documental (D-27, 01-12-2026; docs/DOCUMENTOS.md §28).

Antes, `portal_conversation_attachments`. Desde la migración 257 cada adjunto es un documento del gestor
propiedad del módulo `chat_portal` (mismo id), con su versión en el almacén del chat (la misma clave),
enlazado con su conversación (`portal_conversation`) y su mensaje (`portal_message`); antivirus, DLP,
cuarentena y quién lo subió (persona o cliente) son metadatos, y la retirada (mensaje borrado) es
`documents.eliminado_en`. Solo lo ven los participantes de la conversación (`adjuntos.py`); el gestor no lo
lista ni lo indexa.

Módulo aparte (sin dependencias del resto del paquete) para que la serialización, el RGPD y las subidas lo
usen sin ciclos de importación.
"""
from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session

from app.services.documentos import adjuntos as _gestor
from app.services.documentos.adjuntos import AdjuntoDeConversacion, Campo

MODULO = "chat_portal"


class AdjuntoDelPortal(AdjuntoDeConversacion):
    """Imagen o fichero de un mensaje del chat del portal (documento del módulo `chat_portal`)."""
    MODULO = MODULO
    conversation_id = Campo("enlace", "portal_conversation")
    message_id = Campo("enlace", "portal_message")


def de_mensaje(message) -> list:
    """Los adjuntos de un mensaje (relación `documentos_adjuntos`), del más antiguo al más nuevo."""
    return AdjuntoDelPortal.de(getattr(message, "documentos_adjuntos", None) or [])


def de_clientes(db: Session, org: str, client_ids) -> list:
    """Los que subieron esos clientes del portal."""
    return AdjuntoDelPortal.de(_gestor.de_clientes(db, MODULO, org, client_ids))


def de_conversaciones(db: Session, conversation_ids, org: Optional[str] = None) -> list:
    from app.models.documents import Document
    return AdjuntoDelPortal.de(_gestor.consulta(db, MODULO, org=org)
                               .filter(_gestor.enlazado("portal_conversation", conversation_ids))
                               .order_by(Document.created_at, Document.id).all())


def uno(db: Session, attachment_id: Optional[str], org: Optional[str] = None) -> Optional[AdjuntoDelPortal]:
    return AdjuntoDelPortal.o_nada(_gestor.uno(db, MODULO, attachment_id, org))


__all__ = ["AdjuntoDelPortal", "MODULO", "de_clientes", "de_conversaciones", "de_mensaje", "uno"]
