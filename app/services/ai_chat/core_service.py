"""
ai_core_service — Core AI chat functions: action logging, demo responses, chat persistence.
"""
import json
import logging
from typing import Optional
from sqlalchemy.orm import Session

from app.models.ai_chat import AIActionLog, AIMessage
from app.schemas.ai_chat import (
    serialize_tool_calls,
    serialize_tool_results,
)
from app.services.ai_chat.prompt_service import get_prompt
from app.services.ai_chat.context_service import build_tenant_context

_logger = logging.getLogger("v16_core")


def log_action(
    db: Session,
    user_id: str,
    module: str,
    action_type: str,
    input_s: str = None,
    output_s: str = None,
    entities: list = None,
    tokens: int = 0,
    latency: int = 0,
    status: str = "success",
    ip_address: str = None,
) -> None:
    """Log an AI action to the audit log (la única implementación; con empresa, baja 22-11-2026).

    23-11-2026: `ip_address` opcional (MCP la registra; retención `ai_action_logs`).
    24-11-2026 (migración 208): sin empresa en la sesión, la del usuario; sin
    ninguna, no se registra (cortaría el guardado de la acción misma).
    """
    from app.db.empresa_obligatoria import empresa_para_registro
    org = empresa_para_registro(db)
    if not org and user_id:
        from app.models.user import User as _Usuario
        with db.no_autoflush:
            org = getattr(db.get(_Usuario, user_id), "organization_id", None)
    if not org:
        import logging as _logging
        _logging.getLogger(__name__).warning("Acción de IA sin empresa (%s/%s): no se registra", module, action_type)
        return
    db.add(AIActionLog(
        organization_id=org,
        user_id=user_id, module=module, action_type=action_type,
        input_summary=(input_s or "")[:300],
        output_summary=(output_s or "")[:300],
        entities_affected=json.dumps(entities or []),
        tokens_used=tokens, latency_ms=latency, status=status,
        ip_address=(ip_address or None) and str(ip_address)[:45],
    ))


def _pagina_del_usuario(db: Session, context_type, context_id) -> str:
    """Lo que el usuario tiene abierto (proyecto, ticket, sprint) para el prompt.

    El panel lo enviaba y se guardaba en la conversacion, pero nunca llegaba al
    modelo: «¿como va este proyecto?» no sabia de que proyecto hablaba.
    """
    if not context_type or not context_id:
        return ""
    from app.models.project import Project
    from app.models.service_desk import Ticket
    from app.models.sprints import Sprint
    modelos = {"project": Project, "ticket": Ticket, "sprint": Sprint}
    modelo = modelos.get(context_type)
    fila = db.query(modelo).filter(modelo.id == context_id).first() if modelo else None
    if fila is None:
        return ""
    datos = {k: str(getattr(fila, k)) for k in ("code", "number", "name", "title", "status", "priority",
                                                  "start_date", "end_date", "end_date_planned", "goal")
             if getattr(fila, k, None) not in (None, "")}
    return (f"\n\nEl usuario esta viendo este {context_type} (id {context_id}); "
            f"si pregunta por «este», se refiere a el: {json.dumps(datos, ensure_ascii=False)}")


def _instruccion_de_idioma(db: Session, user_id: str) -> str:
    """Idioma de la respuesta (18-11-2026): el del usuario, con su idioma/empresa de respaldo.

    Va detras de la plantilla (que puede venir personalizada de la base) para
    que ninguna plantilla antigua con «Responde siempre en español» mande.
    """
    from app.services.formato_regional import instruccion_de_idioma_para
    return instruccion_de_idioma_para(db, user_id=user_id, conversacional=True)


def prepare_chat(db: Session, conversation_id, user_id: str, context_type=None, context_id=None,
                  effective_message: str = "", system_template: str = "", commit: bool = False):
    """Create/get conversation, persist user message, build history + system prompt.
    Returns (conv, messages, system)."""
    from app.services.ai_chat.conversation_service import get_or_create_conversation
    from app.models.user import User

    conv = get_or_create_conversation(db, conversation_id, user_id, context_type, context_id)

    user_msg = AIMessage(conversation_id=conv.id, role="user", content=effective_message)
    db.add(user_msg); db.flush()

    # Obtener el objeto User para pasar a build_tenant_context
    user = db.query(User).filter(User.id == user_id).first()
    ctx = build_tenant_context(db, user)
    # Revisión 2026-11: la base del Service Desk (antes `ai_kb_articles`, vacía),
    # con la corrección del experto delante y los artículos para citar.
    # Gestor documental F4 (30-11-2026): los artículos salen del índice común con el permiso de la
    # persona (la KB de IA ya está fusionada en la del Service Desk).
    from app.services.service_desk.kb_calidad import contexto as contexto_kb
    kb = contexto_kb(db, effective_message, solo_publico=False, user=user)
    conv.fuentes_kb = {"sources": kb["sources"], "correction": kb["correction"]}
    system = get_prompt(db, "contecflowassist", system_template).format(
        context=json.dumps(ctx, ensure_ascii=False)
    ) + kb["prompt"] + "\n\n" +_instruccion_de_idioma(db, user_id) + _pagina_del_usuario(  # la pagina de ahora; si no llega, la de la conversacion
        db, context_type or conv.context_type, context_id if context_type else conv.context_id)

    if conv.context_type == "inline_editor":
        history = []  # cada reescritura es independiente de las anteriores
    else:
        history = db.query(AIMessage).filter(
            AIMessage.conversation_id == conv.id,
            AIMessage.id != user_msg.id,
        ).order_by(AIMessage.created_at.desc()).limit(10).all()
        history.reverse()

    messages = [{"role": m.role, "content": m.content} for m in history]
    messages.append({"role": "user", "content": effective_message})

    if not conv.title:
        conv.title = effective_message[:60] + ("..." if len(effective_message) > 60 else "")

    if commit:
        db.commit()

    return conv, messages, system


def persist_chat_response(
    db: Session,
    conv_id: str,
    user_id: str,
    original_message: str,
    assistant_text: str,
    latency: int,
    tool_calls: Optional[list] = None,
    tool_results: Optional[list] = None,
):
    """Persist assistant message and action log after chat call.

    ``tool_calls`` and ``tool_results`` are validated via Pydantic schemas
    (audit #61) before being serialized to the JSON-as-Text columns. Pass raw
    dicts shaped as ``{"name": ..., "arguments": {...}}`` /
    ``{"tool_use_id": ..., "content": ..., "is_error": False}``.
    """
    ai_msg = AIMessage(
        conversation_id=conv_id, role="assistant",
        content=assistant_text, tokens_used=0, latency_ms=latency,
        tool_calls=serialize_tool_calls(tool_calls),
        tool_results=serialize_tool_results(tool_results),
    )
    db.add(ai_msg)
    log_action(db, user_id, "nexusassist", "chat",
               original_message[:200], assistant_text[:200], latency=latency)
    db.commit()
    return ai_msg.id   # revisión 2026-11: el panel lo usa para valorar la respuesta

