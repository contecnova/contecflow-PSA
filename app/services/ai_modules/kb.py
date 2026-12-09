"""ai_modules.kb — artículos de la base de conocimiento generados por IA.

Gestor documental F4 (30-11-2026, deuda #62): ya no hay una segunda base. Lo que vivía en
`ai_kb_articles` está en `sd_kb_articles` (migración 226, mismos ids) con `is_ai_generated = True`
y su categoría libre en `categoria_ia`. Las rutas `/ai-modules/kb*` siguen igual (misma forma de
respuesta) sobre esa única base:

- `list_kb`: los artículos generados por IA (todos o los publicados).
- `generate_kb_from_ticket`: un BORRADOR interno (no público) con número `KB-xxxx`, su primera
  versión y su indexado; lo publica quien revisa, como cualquier artículo.
- `search_kb`: el buscador de la KB (`kb_sugerencias.sugerir`), que va al índice común con el
  permiso de quien busca. Sin modelo de frases busca por texto (antes devolvía vacío: regresión de
  F2 arreglada).
- `rebuild_kb_embeddings`: reindexa la KB de la empresa en el índice común.
- `update_kb`: cambia un artículo generado por IA (con versión, auditoría de versiones e índice).
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session

from app.core.config import settings  # topes de tokens de IA (19-11-2026)
from app.models.service_desk import KBArticle, KBStatus, Ticket
from app.services.ai_modules._base import call_ai_unified, log_action
from app.services.textos_de_salida import texto

_log = logging.getLogger(__name__)


def _etiquetas(texto: Optional[str]) -> list[str]:
    return [t.strip() for t in (texto or "").split(",") if t.strip()]


def _a_texto(etiquetas) -> Optional[str]:
    if isinstance(etiquetas, str):
        etiquetas = [etiquetas]
    limpio = ",".join(str(t).strip().replace(",", " ") for t in (etiquetas or []) if str(t).strip())
    return limpio[:500] or None


def _publicado(a: KBArticle) -> bool:
    return getattr(a.status, "value", a.status) == KBStatus.published.value


def list_kb(db: Session, published_only: bool = False, category=None):
    q = db.query(KBArticle).filter(KBArticle.is_ai_generated.is_(True))
    if published_only:
        q = q.filter(KBArticle.status == KBStatus.published)
    if category:
        q = q.filter(KBArticle.categoria_ia == category)
    articles = q.order_by(KBArticle.created_at.desc()).limit(100).all()
    return [{
        "id": a.id, "number": a.number, "title": a.title, "category": a.categoria_ia,
        "tags": _etiquetas(a.tags),
        "view_count": a.view_count, "helpful_votes": a.helpful_count,
        "is_published": _publicado(a), "is_ai_generated": True,
        "source_ticket_id": a.created_from_ticket_id,
        "created_at": str(a.created_at)[:10],
    } for a in articles]


def generate_kb_from_ticket(db: Session, ticket_id: str, current_user) -> dict:
    import re

    from app.services.service_desk.kb_service import _snapshot_kb_version
    from app.services.service_desk.kb_sugerencias import al_indice
    from app.services.sla_service import next_kb_number

    ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
    if not ticket:
        raise ValueError("not_found")

    title = texto("kb.borrador.titulo", titulo=ticket.title)
    content = ""
    tags: list = []
    category = ticket.ticket_type or "General"
    # PENDIENTE 7b: el solicitante tiene limitado (o no consintió) el tratamiento con IA.
    from app.services import rgpd_tratamiento as rt
    if rt.bloqueado_ticket(db, ticket, rt.IA, "ia/kb-desde-ticket", current_user):
        from app.core.codigos_de_error import error
        raise error(422, "rgpd_ia_excluida")

    try:
        prompt = f"""Crea un artículo de base de conocimiento profesional basado en este ticket de soporte resuelto.

Título del ticket: {ticket.title}
Descripción: {ticket.description or 'Sin descripción'}
Categoría: {ticket.ticket_type or 'General'}
Prioridad: {ticket.priority or 'medium'}

Responde SOLO con JSON:
{{
  "title": "Cómo [resolver/configurar/solucionar] ...",
  "content": "## Síntoma\\n...\\n## Causa\\n...\\n## Solución\\n...\\n## Pasos\\n1. ...\\n## Verificación\\n...",
  "tags": ["tag1", "tag2"],
  "category": "..."
}}"""
        text = call_ai_unified(
            db, [{"role": "user", "content": prompt}],
            module="knowledge_base", user_id=current_user.id, max_tokens=settings.AI_LONG_ANSWER_MAX_TOKENS
        )
        match = re.search(r'\{.*\}', text, re.DOTALL)
        if match:
            try:
                data = json.loads(match.group())
            except json.JSONDecodeError:
                data = json.loads(re.sub(r",\s*([}\]])", r"\1", match.group()))
            title = data.get("title", title)
            content = data.get("content", "")
            tags = data.get("tags", [])
            category = data.get("category") or category
    except Exception as e:
        _log.exception("KB article generation failed for title=%s", title)
        content = f"Error generando artículo: {str(e)[:100]}"

    article = KBArticle(
        number=next_kb_number(db), title=(title or "")[:500], body=content or "", summary=(ticket.title or "")[:200],
        tags=_a_texto(tags), categoria_ia=str(category)[:100] if category else None,
        created_from_ticket_id=ticket_id, author_id=current_user.id,
        is_ai_generated=True, is_public=False, status=KBStatus.draft,
    )
    db.add(article)
    db.flush()
    _snapshot_kb_version(db, article, current_user.id, change_note="generado por IA")
    al_indice(db, article)
    log_action(db, current_user.id, "knowledge_base", "generate_from_ticket",
               f"ticket={ticket_id}", f"title={title}")
    db.commit()
    db.refresh(article)
    return {"article_id": article.id, "number": article.number, "title": article.title,
            "is_published": _publicado(article)}


def search_kb(db: Session, query: str, current_user=None) -> list:
    from app.services.service_desk.kb_sugerencias import sugerir
    encontrados = sugerir(db, query, solo_publico=False, limite=10, user=current_user)
    por_id = {a.id: a for a in db.query(KBArticle).filter(KBArticle.id.in_([e["id"] for e in encontrados] or [""]))}
    salida = []
    for e in encontrados:
        a = por_id.get(e["id"])
        if a is None:
            continue
        a.view_count = (a.view_count or 0) + 1
        salida.append({"id": a.id, "number": a.number, "title": a.title, "category": a.categoria_ia,
                       "content_preview": (a.body or "")[:300], "tags": _etiquetas(a.tags),
                       "score": e["score"], "method": e["method"]})
    db.commit()
    return salida


def rebuild_kb_embeddings(db: Session) -> dict:
    """Reindexa la KB de la empresa en el índice común (forzado). Lo que pase del lote queda
    pendiente y lo termina la tarea `conocimiento-reintentar`."""
    from app.services.conocimiento import ajustes, indice
    from app.services.conocimiento.fuentes import kb
    org = db.info.get("organization_id")
    if not org:
        return {"rebuilt": 0, "failed": 0, "pending": 0}
    ids = kb.todos(db, org)
    lote = ajustes.de_indice(db, org).lote
    rehechos = fallidos = 0
    for i in ids[:lote]:
        try:
            r = indice.indexar(db, org, kb.FUENTE, i, forzar=True)
            db.commit()
            if r.get("estado") in ("indexado", "sin_texto", "sin_cambios"):
                rehechos += 1
            else:
                fallidos += 1
        except Exception:  # noqa: BLE001  uno roto no frena el resto
            db.rollback()
            _log.warning("kb: no se pudo reindexar %s", i, exc_info=True)
            fallidos += 1
    for i in ids[lote:]:
        indice.marcar_pendiente(db, org, kb.FUENTE, i)
    db.commit()
    return {"rebuilt": rehechos, "failed": fallidos, "pending": max(0, len(ids) - lote)}


def update_kb(db: Session, article_id: str, payload: dict, current_user) -> dict:
    from app.services.service_desk.kb_calidad import cerrar_al_publicar
    from app.services.service_desk.kb_service import _snapshot_kb_version
    from app.services.service_desk.kb_sugerencias import al_indice
    article = db.query(KBArticle).filter(KBArticle.id == article_id, KBArticle.is_ai_generated.is_(True)).first()
    if not article:
        raise ValueError("not_found")
    if "title" in payload:
        article.title = str(payload["title"] or "")[:500]
    if "content" in payload:
        article.body = payload["content"] or ""
    if "category" in payload:
        article.categoria_ia = (str(payload["category"])[:100] or None) if payload["category"] else None
    if "tags" in payload:
        article.tags = _a_texto(payload["tags"])
    if "is_published" in payload:
        if payload["is_published"]:
            antes = _publicado(article)
            article.status = KBStatus.published
            article.reviewer_id = current_user.id
            article.published_at = article.published_at or datetime.now(timezone.utc)
            if not antes:
                cerrar_al_publicar(db, article, current_user.id)
        else:
            article.status = KBStatus.draft
    _snapshot_kb_version(db, article, current_user.id, change_note="edición (IA)")
    al_indice(db, article)
    db.commit()
    return {"ok": True}
