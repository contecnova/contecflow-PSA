import logging
from typing import Optional

from sqlalchemy.orm import Session

from app.models.service_desk import CannedResponse
from app.models.user import User
from app.core.config import settings  # topes de tokens de IA (19-11-2026)
from app.core.codigos_de_error import error
from app.services.documentos.comun import CLASIFICACIONES, por_encima, tope_ia_externa
from app.services.service_desk.kb_sugerencias import sugerir
from app.services.service_desk.scoping import get_scoped_ticket_or_404
from app.services.traduccion.salida import idioma_del_cliente


def _compute_kb_matches(db: Session, query_text: str, current_user=None):
    """Articulos parecidos desde el índice común (F4 del gestor documental), con el permiso de quien pide."""
    return sugerir(db, query_text, solo_publico=False, limite=5, user=current_user)


def _compute_doc_matches(db: Session, current_user, query_text: str) -> list:
    """Documentos que pueden resolverlo, desde el índice común (F2 del gestor documental, 30-11-2026).

    Con los permisos de quien pide la sugerencia (los de la pantalla Documentos, en SQL antes de
    ordenar) y auditado con canal `service_desk`. Un fallo del índice no deja sin sugerencia.
    """
    try:
        from app.services.conocimiento.buscar import buscar_auditado
        return buscar_auditado(db, current_user, (query_text or "")[:1000], canal="service_desk", limite=5)["items"]
    except Exception:
        db.rollback()
        logging.getLogger(__name__).debug("sugerencia: sin documentos del índice", exc_info=True)
        return []


def _para_el_prompt(db: Session, doc_matches: list) -> list:
    """D6: al proveedor de IA (que puede ser externo) solo van los extractos hasta el tope de la empresa."""
    tope = tope_ia_externa(db, (getattr(db, "info", None) or {}).get("organization_id"))
    return [d for d in doc_matches if d.get("extracto") and not (
        d.get("clasificacion") in CLASIFICACIONES and por_encima(d["clasificacion"], tope))]


def _compute_canned_matches(db: Session, query_text: str):
    canned = db.query(CannedResponse).filter(CannedResponse.is_active == True).all()
    q_words = {w for w in query_text.lower().split() if len(w) >= 4}
    canned_scored = []
    for c in canned:
        text = f"{c.title or ''} {c.body or ''} {c.shortcut or ''}".lower()
        overlap = sum(1 for w in q_words if w in text)
        if overlap > 0:
            canned_scored.append((overlap, c))
    canned_scored.sort(key=lambda x: x[0], reverse=True)
    return [
        {
            "id": c.id,
            "title": c.title,
            "body": c.body,
            "shortcut": c.shortcut,
            "score": s,
        }
        for s, c in canned_scored[:5]
    ]


def build_ai_ticket_suggestion(db: Session, ticket_id: str, payload: Optional[dict], current_user: User) -> dict:
    # Con el acotado de tickets: sin el, un empleado leia por aqui el
    # contenido de un ticket que no puede abrir.
    ticket = get_scoped_ticket_or_404(db, current_user, ticket_id)
    # PENDIENTE 7b: el solicitante tiene limitado (o no consintió) el tratamiento con IA.
    from app.services import rgpd_tratamiento as rt
    if rt.bloqueado_ticket(db, ticket, rt.IA, "ia/sugerencia-ticket", current_user):
        raise error(422, "rgpd_ia_excluida")

    # PENDIENTE 54: la clasificación del ticket (y de su proyecto) decide si sale a la IA externa (regla D6).
    from app.services import clasificacion
    eleccion = clasificacion.para_ia(db, ticket.organization_id, ticket.clasificacion,
                                     getattr(getattr(ticket, "project", None), "clasificacion", None))

    req = payload or {}
    user_content = (req.get("content") or "").strip()
    query_text = user_content or f"{ticket.title}\n{ticket.description}"

    kb_matches = _compute_kb_matches(db, query_text, current_user)
    canned_matches = _compute_canned_matches(db, query_text)
    doc_matches = _compute_doc_matches(db, current_user, query_text)
    doc_context = "\n\n".join(
        f"[{d['titulo']}, v{d.get('version') or '-'}" + (f", p. {d['pagina']}" if d.get("pagina") else "")
        + f"] {d['extracto']}"
        for d in _para_el_prompt(db, doc_matches)
    ) or "(sin documentos relevantes)"
    kb_context = "\n\n".join(
        [f"[{k['number']}] {k['title']}\n{k.get('summary') or ''}" for k in kb_matches]
    ) or "(sin artículos KB relevantes)"
    canned_context = "\n\n".join(
        [f"[{c['title']}] {c['body']}" for c in canned_matches]
    ) or "(sin respuestas rápidas relevantes)"

    # 18-11-2026: la respuesta va en el idioma del cliente (contacto, portal o
    # detectado), luego el del ticket y, si no, el de la empresa; antes, siempre
    # en castellano.
    # import tardío: los tests sustituyen `idioma_de_salida`
    from app.services.formato_regional import idioma_de_salida, instruccion_de_idioma
    try:
        idioma_cliente = idioma_del_cliente(db, ticket=ticket)[0]
    except Exception:
        logging.getLogger(__name__).debug("idioma del cliente no legible", exc_info=True)
        idioma_cliente = None
    idioma = idioma_de_salida(db, org_id=getattr(ticket, "organization_id", None),
                              preferido=idioma_cliente or getattr(ticket, "language", None))
    system = (
        "Eres un agente senior de Service Desk ITIL. "
        "Redacta una respuesta al cliente, profesional, breve y accionable. "
        "No inventes hechos. Si faltan datos, pide información concreta. "
        + instruccion_de_idioma(idioma)
    )
    messages = [
        {
            "role": "user",
            "content": (
                f"Ticket: {ticket.number}\n"
                f"Título: {ticket.title}\n"
                f"Descripción: {ticket.description}\n\n"
                f"Contenido adicional del agente: {user_content or '(ninguno)'}\n\n"
                f"Artículos KB similares:\n{kb_context}\n\n"
                f"Canned responses sugeridas:\n{canned_context}\n\n"
                f"Documentos de la empresa (cítalos por su título y página si los usas):\n{doc_context}\n\n"
                "Devuélveme SOLO un borrador de respuesta listo para enviar al cliente."
            ),
        }
    ]

    try:
        from app.services.ai_provider_service import call_ai

        draft = call_ai(
            db,
            messages=messages,
            system=system,
            module="service_desk",
            user_id=current_user.id,
            max_tokens=settings.AI_BRIEF_ANSWER_MAX_TOKENS,
            organization_id=ticket.organization_id,
            provider_id=getattr(eleccion.proveedor, "id", None), model=eleccion.modelo,
            respaldo=not eleccion.local,
        )
        ai_error = None
        from app.services.ai_provider_service import es_aviso_de_ia
        if es_aviso_de_ia(draft):
            # Auditoria 2026-11: el aviso «no hay proveedor» se devolvia como
            # borrador y la pantalla lo pegaba en la respuesta al cliente.
            raise RuntimeError(draft)
    except Exception as exc:
        # Auditoria 2026-11: aqui se devolvia un texto generico («Estamos
        # revisando tu incidencia...») como si lo hubiera redactado la IA. Si la
        # IA no responde se dice; los articulos siguen sirviendo.
        logging.getLogger(__name__).warning("AI suggest no disponible para %s: %s", ticket_id, exc)
        draft, ai_error = None, "La IA no está disponible: revisa el proveedor en IA & Conectores."

    return {
        "ticket_id": ticket.id,
        "ticket_number": ticket.number,
        "draft": draft,
        "ai_error": ai_error,
        "kb_matches": kb_matches,
        "canned_matches": canned_matches,
        "doc_matches": doc_matches,
    }
