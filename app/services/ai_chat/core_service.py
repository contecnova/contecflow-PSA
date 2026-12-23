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
import logging as _logging
from app.db.empresa_obligatoria import empresa_para_registro
from app.models.project import Project
from app.models.service_desk import Ticket
from app.models.user import User, User as _Usuario
from app.services.conocimiento.preguntar import citas_usadas
from app.services.formato_regional import instruccion_de_idioma_para
from app.services.service_desk.kb_calidad import contexto as contexto_kb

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
    org = empresa_para_registro(db)
    if not org and user_id:
        with db.no_autoflush:
            org = getattr(db.get(_Usuario, user_id), "organization_id", None)
    if not org:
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
    # import tardío: los tests sustituyen `Sprint`
    from app.models.sprints import Sprint
    modelos = {"project": Project, "ticket": Ticket, "sprint": Sprint}
    modelo = modelos.get(context_type)
    fila = db.query(modelo).filter(modelo.id == context_id).first() if modelo else None
    if fila is None:
        return ""
    datos = {k: str(getattr(fila, k)) for k in ("code", "number", "name", "title", "status", "priority",
                                                  "start_date", "end_date", "end_date_planned", "goal")
             if getattr(fila, k, None) not in (None, "")}
    return (f"\n\nEl usuario esta viendo este {context_type} (id interno {context_id}: solo para las "
            f"herramientas, nunca lo cites; nombralo por su codigo y nombre); "
            f"si pregunta por «este», se refiere a el: {json.dumps(datos, ensure_ascii=False)}")


def _instruccion_de_idioma(db: Session, user_id: str) -> str:
    """Idioma de la respuesta (18-11-2026): el del usuario, con su idioma/empresa de respaldo.

    Va detras de la plantilla (que puede venir personalizada de la base) para
    que ninguna plantilla antigua con «Responde siempre en español» mande.
    """
    return instruccion_de_idioma_para(db, user_id=user_id, conversacional=True)


#: Fuentes del índice común que NexusAssist cita con [n] (la KB va aparte, con [KB-n]).
FUENTES_CITABLES = ("documento", "wiki", "leccion", "cuaderno")


def citas_del_indice(db: Session, user, mensaje: str) -> dict:
    """`{prompt, citas}` para NexusAssist (F5). Nunca lanza: sin índice, sin citas.

    - Permisos ANTES de ordenar (`conocimiento.buscar`, el predicado de cada fuente).
    - D6: el proveedor de NexusAssist puede ser externo; al prompt solo van los fragmentos que no
      pasan del tope de la IA externa. Lo demás no se cita (la persona lo pregunta en Documentos).
    - `CONOCIMIENTO_NEXUSASSIST_CITAS` lo apaga por empresa.
    """
    vacio = {"prompt": "", "citas": []}
    if user is None or not (mensaje or "").strip():
        return vacio
    try:
        from app.services.conocimiento import ajustes
        from app.services.conocimiento.buscar import buscar
        from app.services.documentos.comun import CLASIFICACIONES, empresa_de, por_encima, tope_ia_externa
        org = empresa_de(db, user)
        if not org or not ajustes.booleano(db, "CONOCIMIENTO_NEXUSASSIST_CITAS", org):
            return vacio
        aj = ajustes.de_busqueda(db, org)
        tope = tope_ia_externa(db, org)
        with db.begin_nested():
            b = buscar(db, user, mensaje, limite=min(aj.top_k, 6), org=org, fuentes_solo=FUENTES_CITABLES)
        resultados = [r for r in b.resultados
                      if not (r.clasificacion in CLASIFICACIONES and por_encima(r.clasificacion, tope))]
        if not resultados:
            return vacio
        citas = [r.cita(n, aj.extracto) for n, r in enumerate(resultados, start=1)]
        bloques = "\n\n".join(f"[{c['n']}] «{c.get('titulo') or c['fuente']}»\n{r.texto[:1200]}"
                               for c, r in zip(citas, resultados, strict=False))
        prompt = ("\n\nFRAGMENTOS DEL ÍNDICE COMÚN (documentos, wiki, lecciones, cuaderno) que la persona puede "
                  "leer. Si los usas, cita su número entre corchetes, p. ej. [1]. No inventes números:\n\n" + bloques)
        return {"prompt": prompt, "citas": citas}
    except Exception:  # el índice no debe tumbar el chat
        import logging
        logging.getLogger(__name__).warning("NexusAssist: sin citas del índice", exc_info=True)
        return vacio


#: Lo que se guarda de cada cita en el mensaje (30-11-2026, docs/DOCUMENTOS.md §27.4.1): la
#: referencia y el enlace, NUNCA el extracto (minimización RGPD: el texto citado puede llevar datos
#: personales y el permiso sobre lo citado puede cambiar; el enlace lo abre con el de ese momento).
CAMPOS_DE_CITA_GUARDADA = ("n", "fuente", "fuente_id", "documento_id", "titulo", "version_id", "version",
                           "pagina", "parrafo", "hoja", "segundo", "segundo_fin", "fragmento_id",
                           "clasificacion", "enlace")


def citas_para_guardar(citas: Optional[list]) -> Optional[str]:
    """JSON de las citas para `ai_messages.citas` (sin extracto), o None si no hay."""
    filas = [{k: c.get(k) for k in CAMPOS_DE_CITA_GUARDADA} for c in (citas or []) if isinstance(c, dict)]
    return json.dumps(filas, ensure_ascii=False) if filas else None


def citas_guardadas(valor: Optional[str]) -> list:
    """Las citas guardadas de un mensaje, con la forma de las de en vivo (extracto vacío)."""
    if not valor:
        return []
    try:
        filas = json.loads(valor)
    except (TypeError, ValueError):
        return []
    return [{**{k: f.get(k) for k in CAMPOS_DE_CITA_GUARDADA}, "extracto": None, "extracto_retenido": False,
             "guardada": True} for f in filas if isinstance(f, dict)]


def citas_usadas_en(texto: str, citas: list) -> list:
    """Las citas que la respuesta usa de verdad (`[n]` dentro de rango), en orden de aparición."""
    por_n = {c["n"]: c for c in citas or []}
    return [por_n[n] for n in citas_usadas(texto or "", max(por_n) if por_n else 0) if n in por_n]


def prepare_chat(db: Session, conversation_id, user_id: str, context_type=None, context_id=None,
                  effective_message: str = "", system_template: str = "", commit: bool = False):
    """Create/get conversation, persist user message, build history + system prompt.
    Returns (conv, messages, system)."""
    # import tardío: ciclo con app.services.ai_chat.conversation_service
    from app.services.ai_chat.conversation_service import get_or_create_conversation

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
    kb = contexto_kb(db, effective_message, solo_publico=False, user=user)
    # F5 del gestor documental (docs/DOCUMENTOS.md §27.4): también documentos, wiki, lecciones y
    # cuaderno del índice común, con el permiso de la persona y numerados [n] para citarlos.
    indice = citas_del_indice(db, user, effective_message)
    conv.fuentes_kb = {"sources": kb["sources"], "correction": kb["correction"], "citas": indice["citas"]}
    kb = {**kb, "prompt": kb["prompt"] + indice["prompt"]}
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
    citas: Optional[list] = None,
):
    """Persist assistant message and action log after chat call.

    ``citas`` (30-11-2026, migración 233): las citas [n] que usa la respuesta
    (`citas_usadas_en`); se guardan sin extracto (`citas_para_guardar`) para que
    salgan al recuperar la conversación del historial.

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
        citas=citas_para_guardar(citas),
    )
    db.add(ai_msg)
    log_action(db, user_id, "nexusassist", "chat",
               original_message[:200], assistant_text[:200], latency=latency)
    db.commit()
    return ai_msg.id   # revisión 2026-11: el panel lo usa para valorar la respuesta

