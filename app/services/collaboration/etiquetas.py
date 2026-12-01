"""Etiquetas legibles del registro de auditoría del chat (30-11-2026).

Sin ids a la vista: la tabla de auditoría de «Administración del chat» pintaba
los 8 primeros caracteres del UUID de la entidad y de la persona. Ahora el
servidor devuelve, junto al id, `entity_label` (nombre del canal, del equipo,
del grupo, del adjunto; para un mensaje o una conversación, el canal o grupo
donde está) y `actor_name`. Multitenant: todo filtra por la empresa.
"""
from __future__ import annotations

import logging
from typing import Optional

from sqlalchemy.orm import Session

_logger = logging.getLogger(__name__)


def _por_conversacion(db: Session, org: str, conv_ids: set) -> dict:
    from app.models.collaboration import CollaborationChannel, CollaborationGroupConversation
    if not conv_ids:
        return {}
    salida = {}
    for cid, nombre in db.query(CollaborationChannel.conversation_id, CollaborationChannel.name).filter(
            CollaborationChannel.conversation_id.in_(conv_ids), CollaborationChannel.organization_id == org).all():
        if nombre:
            salida[cid] = f"#{nombre}"
    for cid, titulo in db.query(CollaborationGroupConversation.conversation_id,
                                CollaborationGroupConversation.title).filter(
            CollaborationGroupConversation.conversation_id.in_(conv_ids),
            CollaborationGroupConversation.organization_id == org).all():
        if titulo:
            salida[cid] = titulo
    return salida


def etiquetas_de_auditoria(db: Session, org: Optional[str], filas: list) -> tuple[dict, dict]:
    """({(tipo, id): etiqueta}, {user_id: nombre}) para las filas del registro. Nunca lanza."""
    from app.services.etiquetas_legibles import etiquetas
    entidades: dict = {}
    personas: dict = {}
    try:
        from app.models.collaboration import (
            CollaborationChannel, CollaborationGroupConversation,
            CollaborationMessage, CollaborationTeam, CollaborationWorkspace,
        )
        from app.models.documents import Document
        por_tipo: dict = {}
        for r in filas:
            if r.entity_id:
                por_tipo.setdefault(r.entity_type, set()).add(r.entity_id)
        simples = {"channel": (CollaborationChannel, "name"), "team": (CollaborationTeam, "name"),
                   "workspace": (CollaborationWorkspace, "name"), "group": (CollaborationGroupConversation, "title"),
                   "attachment": (Document, "title")}     # D-27: el adjunto es un documento del gestor
        for tipo, ids in por_tipo.items():
            if tipo in simples:
                modelo, campo = simples[tipo]
                q = db.query(modelo.id, getattr(modelo, campo)).filter(modelo.id.in_(ids))
                if org and hasattr(modelo, "organization_id"):
                    q = q.filter(modelo.organization_id == org)
                entidades.update({(tipo, i): n for i, n in q.all() if n})
            elif tipo == "conversation":
                entidades.update({("conversation", c): n for c, n in _por_conversacion(db, org, ids).items()})
            elif tipo == "message":
                q = db.query(CollaborationMessage.id, CollaborationMessage.conversation_id).filter(
                    CollaborationMessage.id.in_(ids))
                if org:
                    q = q.filter(CollaborationMessage.organization_id == org)
                de_mensaje = dict(q.all())
                donde = _por_conversacion(db, org, set(de_mensaje.values()))
                entidades.update({("message", m): donde[c] for m, c in de_mensaje.items() if c in donde})
            else:
                entidades.update({(tipo, i): n for i, n in etiquetas(db, org, tipo, ids).items()})
        personas = etiquetas(db, org, "user", [r.actor_user_id for r in filas])
    except Exception:  # noqa: BLE001 - una etiqueta nunca rompe el registro
        _logger.debug("etiquetas de auditoría del chat no resueltas", exc_info=True)
    return entidades, personas
