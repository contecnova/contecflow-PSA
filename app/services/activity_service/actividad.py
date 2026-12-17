"""Actividad y menciones: eventos, avisos de mencion y feeds.

Parte de `app.services.activity_service` (auditoria 2026-11, #24): se partio por responsabilidad
sin cambiar el codigo. El paquete reexporta todos los nombres.
"""
from __future__ import annotations

import re
from datetime import datetime
from typing import Optional, List
from sqlalchemy.orm import Session
from app.models.user import User
from app.models.enterprise import Notification
from app.models.enterprise import NotificationType
from app.models.epics import Mention, ThreadedComment
from app.core.errores import ErrorDeDominio
from app.core.paginacion import Pagina, Paginacion, paginar


# ═══════════════════════════════════════════════════════════════════════════════
# LOW-LEVEL HELPERS (create_notification, parse_and_store_mentions)
# ═══════════════════════════════════════════════════════════════════════════════

def create_notification(
    db: Session,
    user_id: str,
    notif_type,
    title: str,
    body: str,
    resource: Optional[str] = None,
    resource_id: Optional[str] = None,
    action_url: Optional[str] = None,
) -> None:
    n = Notification(
        user_id=user_id,
        type=notif_type,
        title=title,
        body=body,
        resource=resource,
        resource_id=resource_id,
        action_url=action_url,
        icon="💬",
        color="#7c3aed",
    )
    db.add(n)


def parse_and_store_mentions(
    db: Session,
    content: str,
    actor: User,
    entity_type: str,
    entity_id: str,
    action_url: Optional[str] = None,
) -> List[str]:
    """
    Extract @<user_id> or @<username> tags from content, persist Mention rows
    and create Notifications for each mentioned user.
    Returns list of mentioned user_ids found.
    """

    pattern = r"@([A-Za-z0-9_\-\.]+)"
    tokens = re.findall(pattern, content)
    if not tokens:
        return []

    mentioned_ids: List[str] = []
    for token in tokens:
        user = (
            db.query(User).filter(
                (User.id == token) | (User.username == token)
            ).first()
        )
        if not user or user.id == actor.id:
            continue
        if user.id in mentioned_ids:
            continue
        mentioned_ids.append(user.id)

        mention = Mention(
            mentioned_user=user.id,
            mentioned_by=actor.id,
            entity_type=entity_type,
            entity_id=entity_id,
            context_text=content[:500],
        )
        db.add(mention)

        snippet = content[:120] + ("…" if len(content) > 120 else "")
        # 18-11-2026: en el idioma de quien recibe la mencion.
        from app.services.notifications import texto_de_aviso
        titulo, _ = texto_de_aviso(db, user.id, {"titulo": "aviso.mencion.titulo",
                                                 "params": {"autor": actor.full_name or actor.email}},
                                   f"{actor.full_name or actor.email} te ha mencionado", None)
        create_notification(
            db, user.id, NotificationType.mention,
            title=titulo,
            body=snippet,
            resource=entity_type,
            resource_id=entity_id,
            action_url=action_url,
        )

    if mentioned_ids:
        db.commit()
    return mentioned_ids


# ═══════════════════════════════════════════════════════════════════════════════
# SSE LIVE UPDATES HELPERS
# ═══════════════════════════════════════════════════════════════════════════════

def get_new_notifications(db: Session, user_id: str, since: datetime) -> list:
    return (
        db.query(Notification)
        .filter(Notification.user_id == user_id, Notification.created_at > since)
        .order_by(Notification.created_at)
        .all()
    )


# PENDIENTE 30 (07-12-2026, migración 270): el feed de actividad (`activity_events`, `emit_activity`, las
# rutas `/activity/{tipo}/{id}` y `/activity/project/{id}` y el evento `activity` del SSE) se retiró: no lo
# escribía nadie ni lo pintaba ninguna pantalla. La actividad de una ficha está en la auditoría común.


# ═══════════════════════════════════════════════════════════════════════════════
# MENTIONS
# ═══════════════════════════════════════════════════════════════════════════════

def paginas_de_comentarios_wiki(db: Session, comentarios: List[str]) -> dict:
    """{comentario: página} de los comentarios de la wiki, en una consulta."""
    if not comentarios:
        return {}
    return dict(db.query(ThreadedComment.id, ThreadedComment.entity_id).filter(
        ThreadedComment.id.in_(comentarios), ThreadedComment.entity_type == "wiki_page").all())


def my_mentions_payload(
    db: Session,
    current_user: User,
    unread_only: bool,
    pagina: Optional[Paginacion] = None,
) -> Pagina:
    """Las menciones de quien pregunta, paginadas con el mecanismo comun.

    Segunda auditoria 2026-11:
    - Se cortaba en `limit` (30 por defecto, maximo 100) sin forma de pedir
      la pagina siguiente ni saber el total. Ahora `page`/`page_size` y el
      total en `meta.total` / `X-Total-Count` (`app/core/paginacion.py`).
    - El texto de la mencion salia como `context` aqui y `context_text` en
      `GET /epics/mentions`. La clave canonica es `context_text` (la columna
      del modelo); `context` se mantiene como alias obsoleto para clientes
      externos de la API y desaparecera en una version mayor.
    """
    q = db.query(Mention).filter(Mention.mentioned_user == current_user.id)
    if unread_only:
        q = q.filter(Mention.is_read == False)
    resultado = paginar(q.order_by(Mention.created_at.desc(), Mention.id), pagina, "mentions.my")

    actor_ids = {m.mentioned_by for m in resultado.items if m.mentioned_by}
    actors = {u.id: u.full_name for u in db.query(User).filter(User.id.in_(actor_ids)).all()}

    from app.services.etiquetas_legibles import anotar
    paginas = paginas_de_comentarios_wiki(db, [m.entity_id for m in resultado.items if m.entity_type == "wiki_comment"])
    fichas = {m.id: {"tipo": "wiki_page" if m.entity_id in paginas else m.entity_type,
                     "ficha_id": paginas.get(m.entity_id, m.entity_id)} for m in resultado.items}
    anotar(db, current_user.organization_id, list(fichas.values()), "ficha_id", campo_tipo="tipo", destino="rotulo")

    return resultado.mapear(lambda m: {
        "id": m.id,
        "entity_type": m.entity_type,
        "entity_id": m.entity_id,
        # PENDIENTE 88: qué se abre (la página, si la mención está en un comentario de la wiki) y con qué nombre.
        "entity_label": fichas[m.id]["rotulo"],
        "page_id": paginas.get(m.entity_id),
        "mentioned_by": m.mentioned_by,
        "mentioned_by_name": actors.get(m.mentioned_by, "—"),
        "context_text": m.context_text,
        "context": m.context_text,  # obsoleto: alias de `context_text`
        "is_read": m.is_read,
        "created_at": m.created_at.isoformat() if m.created_at else None,
    })


def mark_mention_read_record(db: Session, mention_id: str, current_user: User) -> dict:
    m = db.query(Mention).filter(
        Mention.id == mention_id,
        Mention.mentioned_user == current_user.id,
    ).first()
    if not m:
        raise ErrorDeDominio(404)
    m.is_read = True
    db.commit()
    return {"ok": True}
