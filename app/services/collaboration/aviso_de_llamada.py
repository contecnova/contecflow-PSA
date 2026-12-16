"""Avisar de una llamada a quien puede entrar en ella (PENDIENTE 82).

Antes solo `/meet` dejaba un mensaje en la conversación, y sin forma de entrar: quien recibía la llamada tenía que
pedir la dirección de la ventana. Ahora toda llamada, venga del icono o de `/meet`:

  · deja en la conversación una tarjeta con «Unirse» (`card: "call"`), que pasa a «Terminada» al colgar;
  · avisa en la campana a los demás participantes internos, con enlace directo, si no tienen silenciada la conversación.

Con clientes del portal en la conversación no se publica la tarjeta: ellos ya reciben su aviso de llamada entrante
(`portal_chat`), y el equipo entra desde la campana.
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.collaboration import CollaborationConversation, CollaborationMessage
from app.models.user import User
from app.services.collaboration import bots, messages
from app.services.notifications import notify_user

#: Bot que firma los avisos de reuniones y llamadas de la conversación.
BOT_DE_LLAMADAS = "pulse"
TARJETA = "call"


def _tipo(call) -> str:
    return getattr(call.kind, "value", call.kind)


def ruta(call) -> str:
    return f"/chat/call/{call.id}?kind={_tipo(call)}"


def anunciar(db: Session, user, call, *, con_tarjeta: bool) -> None:
    """Tarjeta en la conversación y aviso a los demás. Confirma la transacción."""
    conv = db.get(CollaborationConversation, call.conversation_id)
    _avisar_a_los_demas(db, user, call, conv)
    db.commit()
    bot = bots._bot_for(db, call.organization_id, BOT_DE_LLAMADAS) if con_tarjeta else None
    if bot:
        bots._post_bot_message(
            db, organization_id=call.organization_id, bot=bot, conversation_id=call.conversation_id,
            body=bots._t(db, user, "llamada_iniciada"),
            metadata={"card": TARJETA, "call_id": call.id, "kind": _tipo(call)},
        )


def _avisar_a_los_demas(db: Session, user, call, conv) -> None:
    reunir = messages._DESTINATARIOS_POR_TIPO.get(conv.kind) if conv else None
    if reunir is None:
        return
    reglas = messages._reglas_por_conversacion(db, call.organization_id, conv.id)
    candidatos = {d.user_id for d in reunir(db, conv)
                  if d.user_id and d.user_id != user.id and not messages._esta_silenciado(d, reglas.get(d.user_id))}
    activos = db.query(User.id).filter(User.id.in_(candidatos), User.is_active.is_(True)).all() if candidatos else []
    nombre = user.full_name or user.username
    for (uid,) in activos:
        notify_user(db, uid, "system", nombre, resource="call", resource_id=call.id, action_url=ruta(call),
                    aviso={"titulo": f"aviso.llamada.{'video' if _tipo(call) == 'video' else 'voz'}.titulo",
                           "cuerpo": "aviso.llamada.cuerpo", "params": {"nombre": nombre}})


def dar_por_terminada(db: Session, call) -> None:
    """La tarjeta deja de ofrecer «Unirse» en cuanto la llamada acaba."""
    candidatos = db.query(CollaborationMessage).filter(
        CollaborationMessage.conversation_id == call.conversation_id,
        CollaborationMessage.type == "bot",
        CollaborationMessage.sent_at >= call.started_at,
    ).all() if call.started_at else []
    for msg in candidatos:
        meta = msg.metadata_json or {}
        if meta.get("card") != TARJETA or meta.get("call_id") != call.id:
            continue
        msg.metadata_json = {**meta, "ended": True}
        db.commit()
        messages._publish_async(messages.conv_channel(msg.conversation_id), {
            "type": "message.updated", "conversation_id": msg.conversation_id,
            "message_id": msg.id, "payload": messages._serialize_message(db, msg),
        })
