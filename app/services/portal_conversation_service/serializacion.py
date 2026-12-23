"""Como se presentan conversaciones, participantes y mensajes (tambien los hilos antiguos).

Parte de `app.services.portal_conversation_service` (auditoria 2026-11, #24): se partio por responsabilidad
sin cambiar el codigo. El paquete reexporta todos los nombres.
"""
from app.models.client_portal import ClientMessage
from app.models.portal_conversations import (
    PortalConversation,
    PortalConversationGRCStatus,
    PortalConversationMessage,
    PortalConversationParticipant,
)

from app.services.portal_conversation_service._comun import (
    _enum_value,
    _is_past,
    _legacy_conversation_id,
)
from app.services.portal_conversation_service.politicas import _policy_out
from app.services.portal_conversation_service.vista_de_adjuntos import de_mensaje
from app.services.textos_de_salida import texto


def _participant_out(participant: PortalConversationParticipant) -> dict:
    if participant.user:
        display_name = participant.user.full_name
    elif participant.client_user:
        display_name = participant.client_user.full_name
    elif participant.client_org:
        display_name = participant.client_org.name
    else:
        display_name = participant.role_key or "Participante"
    return {
        "id": participant.id,
        "participant_type": _enum_value(participant.participant_type),
        "user_id": participant.user_id,
        "client_user_id": participant.client_user_id,
        "client_org_id": participant.client_org_id,
        "role_key": participant.role_key,
        "role_in_conversation": _enum_value(participant.role_in_conversation),
        "display_name": display_name,
        "can_read": participant.can_read,
        "can_write": participant.can_write,
        "can_invite": participant.can_invite,
        "can_close": participant.can_close,
        "joined_at": str(participant.joined_at)[:16] if participant.joined_at else None,
        "removed_at": str(participant.removed_at)[:16] if participant.removed_at else None,
    }


def _remitente(message: PortalConversationMessage) -> tuple[str, str]:
    if message.sender_user:
        return message.sender_user.full_name, "team"
    if message.sender_client:
        return message.sender_client.full_name, "client"
    return "Sistema", "system"


def _adjunto_out(adjunto) -> dict:
    """Sin clave de almacén ni enlace: se descarga por la API con la sesión."""
    return {
        "id": adjunto.id,
        "name": adjunto.name,
        "mime_type": adjunto.mime_type,
        "size_bytes": adjunto.size_bytes,
        "is_image": (adjunto.mime_type or "").startswith("image/"),
        "is_quarantined": bool(adjunto.is_quarantined),
        "av_status": adjunto.av_status,
        "dlp_status": adjunto.dlp_status,
        "created_at": str(adjunto.created_at)[:16] if adjunto.created_at else None,
    }


def _cita_out(message: PortalConversationMessage, *, para_cliente: bool, client_id) -> dict | None:
    """El mensaje citado (responder): quién y un trozo, si quien mira puede verlo."""
    padre = message.parent_message
    if padre is None:
        return None
    if para_cliente:
        # import tardío: ciclo con app.services.portal_conversation_service._comun
        from app.services.portal_conversation_service._comun import visible_para_cliente
        if not visible_para_cliente(padre, client_id):
            return None
    nombre, tipo = _remitente(padre)
    return {
        "id": padre.id,
        "sender_name": nombre,
        "sender_type": tipo,
        "body": "" if padre.deleted_at else (padre.body or "")[:200],
        "is_deleted": padre.deleted_at is not None,
    }


def _message_out(message: PortalConversationMessage, *, para_cliente: bool = False, client_id=None) -> dict:
    """Un mensaje como lo ve el equipo o, con `para_cliente`, el cliente.

    24-11-2026 (chat del portal completo): adjuntos, reacciones, cita, edición y
    borrado. Para el cliente: sin `raw_body` (texto antes de ocultar los datos
    sensibles) ni notas de moderación; un mensaje borrado sale sin texto ni
    adjuntos (el rastro lo ve solo el equipo, `GET .../versions`).
    """
    sender_name, sender_type = _remitente(message)
    borrado = message.deleted_at is not None
    adjuntos = [] if borrado else [
        _adjunto_out(a) for a in de_mensaje(message) if a.deleted_at is None]   # D-27: documentos del gestor
    reacciones = [] if borrado else [
        {"emoji": r.emoji, "user_id": r.user_id, "client_user_id": r.client_user_id}
        for r in (message.reactions or [])]
    salida = {
        "id": message.id,
        "source": "native",
        "conversation_id": message.conversation_id,
        "project_id": message.project_id,
        "parent_message_id": message.parent_message_id,
        "sender_type": sender_type,
        "sender_name": sender_name,
        "sender_user_id": message.sender_user_id,
        "sender_client_id": message.sender_client_id,
        "message_type": _enum_value(message.message_type),
        "body": message.body,
        "raw_body": message.raw_body,
        "is_internal_note": message.is_internal_note,
        "classification": _enum_value(message.classification),
        "grc_status": _enum_value(message.grc_status),
        "is_redacted": message.is_redacted,
        "moderation_notes": message.moderation_notes,
        "approval_request_id": message.approval_request_id,
        "legacy_message_id": message.legacy_message_id,
        "created_at": str(message.created_at)[:16],
        "delivered_at": str(message.delivered_at)[:16] if message.delivered_at else None,
        "read_at": str(message.read_at)[:16] if message.read_at else None,
        "edited_at": str(message.edited_at)[:16] if message.edited_at else None,
        "deleted_at": str(message.deleted_at)[:16] if message.deleted_at else None,
        "is_deleted": borrado,
        "attachments": adjuntos,
        "reactions": reacciones,
        "reply_to": _cita_out(message, para_cliente=para_cliente, client_id=client_id),
    }
    if borrado:
        salida["body"] = ""
        salida["raw_body"] = None
    if para_cliente:
        salida["raw_body"] = None
        salida["moderation_notes"] = None
        salida["approval_request_id"] = None
    return salida


def _legacy_message_out(message: ClientMessage) -> dict:
    sender_name = message.sender_client.full_name if message.sender_client else (message.sender_user.full_name if message.sender_user else "Sistema")
    sender_type = "client" if message.sender_client_id else ("team" if message.sender_user_id else "system")
    return {
        "id": message.id,
        "source": "legacy_client_message",
        "conversation_id": _legacy_conversation_id(message.thread_id or message.id),
        "project_id": message.project_id,
        "parent_message_id": message.parent_id,
        "sender_type": sender_type,
        "sender_name": sender_name,
        "sender_user_id": message.sender_user_id,
        "sender_client_id": message.sender_client_id,
        "message_type": "text",
        "body": message.body,
        "raw_body": message.body,
        "is_internal_note": message.is_internal,
        "classification": "public_client" if not message.is_internal else "internal_restricted",
        "grc_status": "allowed",
        "is_redacted": False,
        "moderation_notes": None,
        "approval_request_id": None,
        "legacy_message_id": message.id,
        "created_at": str(message.created_at)[:16],
        "delivered_at": str(message.created_at)[:16] if message.created_at else None,
        "read_at": None,
        "edited_at": None,
        "deleted_at": None,
        "is_deleted": False,
        "attachments": [],
        "reactions": [],
        "reply_to": None,
    }


def _conversation_out(conversation: PortalConversation, *, para_cliente: bool = False, client_id=None) -> dict:
    participants = [_participant_out(participant) for participant in conversation.participants if participant.removed_at is None]
    # 24-11-2026: para el cliente, el último mensaje que PUEDE ver (antes podía
    # salir en la lista una nota interna o un mensaje pendiente de aprobación).
    if para_cliente:
        # import tardío: ciclo con app.services.portal_conversation_service._comun
        from app.services.portal_conversation_service._comun import visible_para_cliente
        visibles = [m for m in conversation.messages if visible_para_cliente(m, client_id)]
        last_message = _message_out(visibles[-1], para_cliente=True, client_id=client_id) if visibles else None
    else:
        last_message = _message_out(conversation.messages[-1]) if conversation.messages else None
    unread_for_team = sum(1 for message in conversation.messages if message.sender_client_id and not message.read_at and message.grc_status != PortalConversationGRCStatus.blocked)
    unread_for_client = sum(1 for message in conversation.messages if message.sender_user_id and not message.read_at and not message.is_internal_note and message.grc_status not in (PortalConversationGRCStatus.blocked, PortalConversationGRCStatus.pending_review))
    pending_reviews = sum(1 for message in conversation.messages if message.grc_status == PortalConversationGRCStatus.pending_review)
    is_sla_breached = bool(conversation.first_response_due_at and not conversation.first_response_at and _is_past(conversation.first_response_due_at))
    return {
        "id": conversation.id,
        "source": _enum_value(conversation.source),
        "legacy_thread_id": conversation.legacy_thread_id,
        "organization_id": conversation.organization_id,
        "client_org_id": conversation.client_org_id,
        "project_id": conversation.project_id,
        "topic_type": conversation.topic_type,
        "source_resource_type": conversation.source_resource_type,
        "source_resource_id": conversation.source_resource_id,
        "title": conversation.title,
        "status": _enum_value(conversation.status),
        "assignment_mode": _enum_value(conversation.assignment_mode),
        "visibility_policy_key": conversation.visibility_policy_key,
        "sla_policy_id": conversation.sla_policy_id,
        "policy": _policy_out(conversation.policy) if conversation.policy else None,
        "policy_id": conversation.policy_id,
        "assigned_group_id": conversation.assigned_group_id,
        "assigned_group_name": conversation.assigned_group.name if conversation.assigned_group else None,
        "assigned_role_key": conversation.assigned_role_key,
        "first_response_due_at": str(conversation.first_response_due_at)[:16] if conversation.first_response_due_at else None,
        "first_response_at": str(conversation.first_response_at)[:16] if conversation.first_response_at else None,
        "escalated_at": str(conversation.escalated_at)[:16] if conversation.escalated_at else None,
        "is_sla_breached": is_sla_breached,
        "pending_review_count": pending_reviews,
        "created_by_user_id": conversation.created_by_user_id,
        "created_by_client_id": conversation.created_by_client_id,
        "created_at": str(conversation.created_at)[:16],
        "last_message_at": str(conversation.last_message_at)[:16] if conversation.last_message_at else None,
        "participants": participants,
        "message_count": len(conversation.messages),
        "unread_for_team": unread_for_team,
        "unread_for_client": unread_for_client,
        "last_message": last_message,
    }


def _legacy_conversation_out(root: ClientMessage, replies: list[ClientMessage]) -> dict:
    all_messages = [root, *replies]
    unread_for_team = sum(1 for message in all_messages if message.sender_client_id and not message.is_read_by_team)
    unread_for_client = sum(1 for message in all_messages if message.sender_user_id and not message.is_read_by_client and not message.is_internal)
    last_message = _legacy_message_out(all_messages[-1]) if all_messages else None
    return {
        "id": _legacy_conversation_id(root.thread_id or root.id),
        "source": "legacy_client_message",
        "legacy_thread_id": root.thread_id or root.id,
        "organization_id": root.project.organization_id if root.project else None,
        "client_org_id": root.sender_client.client_org_id if root.sender_client else None,
        "project_id": root.project_id,
        "topic_type": "project",
        "source_resource_type": None,
        "source_resource_id": None,
        "title": root.subject or (root.body[:60] if root.body else texto("portal.conversacion.sin_asunto")),
        "status": "active",
        "assignment_mode": "manual",
        "visibility_policy_key": None,
        "sla_policy_id": None,
        "policy": None,
        "policy_id": None,
        "assigned_group_id": None,
        "assigned_group_name": None,
        "assigned_role_key": None,
        "first_response_due_at": None,
        "first_response_at": None,
        "escalated_at": None,
        "is_sla_breached": False,
        "pending_review_count": 0,
        "created_by_user_id": root.sender_user_id,
        "created_by_client_id": root.sender_client_id,
        "created_at": str(root.created_at)[:16] if root.created_at else None,
        "last_message_at": str(all_messages[-1].created_at)[:16] if all_messages and all_messages[-1].created_at else None,
        "participants": [],
        "message_count": len(all_messages),
        "unread_for_team": unread_for_team,
        "unread_for_client": unread_for_client,
        "last_message": last_message,
    }
