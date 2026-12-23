"""Incident Intelligence Service — Fase 1 ITSM Enhancement.

Provides:
- Auto-resolution scoring (KB similarity + historical + urgency)
- Alert deduplication / correlation window
- SLA breach prediction (proactive at 60% time consumed)
- ML incident routing score (extends workload_service)
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.service_desk import (
    KBArticle,
    KBStatus,
    ServiceItem,
    Ticket,
    TicketStatus,
)

logger = logging.getLogger(__name__)


# ── Constants ─────────────────────────────────────────────────────────────────

# Score threshold above which a ticket is auto-resolved via KB
# Auditoria 2026-09: el mismo accesor estaba escrito aqui y en
# `alert_correlation_service`. Ahora es uno solo; el alias conserva el nombre
# local para no tocar los dos sitios de llamada.
from app.services.service_desk.ticket_category import (
    ticket_category as _ticket_category_value,
)
import hashlib
from app.services.conocimiento.vectores import codificar_uno_o_trigramas, coseno
from app.services.service_desk.historial_del_ticket import anotar as anotar_historial
from app.services.textos_guardados import en_idioma, por_clave


#: Umbral por defecto si no se puede leer el de la empresa (`threshold_auto`).
AUTO_RESOLVE_CONFIDENCE_THRESHOLD = 0.85

# Time window (minutes) for alert deduplication grouping by CI + category
ALERT_DEDUP_WINDOW_MINUTES = 5

# Min identical tickets in period to flag a potential Problem
PROBLEM_DETECTION_THRESHOLD = 3
PROBLEM_DETECTION_WINDOW_HOURS = 24


# ── KB similarity helpers ─────────────────────────────────────────────────────

def _cosine_similarity(v1: list[float], v2: list[float]) -> float:
    """Similitud coseno (0.0 si las dimensiones no casan).

    D-31 (DUPLICADOS.md, 30-11-2026): la única, `conocimiento.vectores.coseno`.
    """
    return coseno(v1, v2)


def _embed_text(text: str) -> list[float]:
    """Vector del texto: el modelo local del servicio único de vectores o, sin modelo,
    el respaldo de trigramas (D-31: los dos viven en `conocimiento.vectores`)."""
    return codificar_uno_o_trigramas(text)


#: Embeddings de articulos ya calculados: (id, huella del texto) → vector.
#: Auditoria 2026-11-22 (servicios m-z, 4.3): se recalculaban los de todo el
#: KB en cada llamada (cada ticket analizado). La huella del texto invalida la
#: entrada cuando el articulo cambia; el tope evita crecer sin limite.
_EMBEDDINGS_DE_KB: "dict[tuple[str, str], list[float]]" = {}
_TOPE_DE_EMBEDDINGS_DE_KB = 5000
_CERROJO_DE_EMBEDDINGS = __import__("threading").Lock()


def embedding_de_articulo(article) -> Optional[list[float]]:
    """Vector del articulo (titulo, resumen y cuerpo), de la cache si no ha cambiado."""
    text = f"{article.title or ''}\n{article.summary or ''}\n{article.body or ''}".strip()
    if not text:
        return None
    clave = (str(article.id), hashlib.sha256(text.encode("utf-8")).hexdigest())
    with _CERROJO_DE_EMBEDDINGS:
        vector = _EMBEDDINGS_DE_KB.get(clave)
    if vector is not None:
        return vector
    vector = _embed_text(text)
    with _CERROJO_DE_EMBEDDINGS:
        if len(_EMBEDDINGS_DE_KB) >= _TOPE_DE_EMBEDDINGS_DE_KB:
            _EMBEDDINGS_DE_KB.clear()
        _EMBEDDINGS_DE_KB[clave] = vector
    return vector


def _get_top_kb_similarity(db: Session, query_text: str,
                           organization_id: Optional[str] = None) -> tuple[float, Optional[str]]:
    """Return (best_similarity_score, kb_article_id) against published KB.

    Returns (0.0, None) when no articles exist.

    30-11-2026 (multitenant): filtro EXPLÍCITO por empresa, sin depender solo de la
    sesión de tenant (una sesión de sistema o del superadmin sin empresa leería la KB
    de todas). La empresa es `organization_id` (la del ticket) o la de la sesión; sin
    ninguna, no hay KB con la que comparar: (0.0, None).
    """
    org = organization_id or (getattr(db, "info", None) or {}).get("organization_id")
    if not org:
        return 0.0, None
    articles = (
        db.query(KBArticle)
        .filter(KBArticle.organization_id == org, KBArticle.status == KBStatus.published)
        .all()
    )
    if not articles:
        return 0.0, None

    q_emb = _embed_text(query_text)
    best_score = 0.0
    best_id = None

    for article in articles:
        a_emb = embedding_de_articulo(article)
        if a_emb is None:
            continue
        sim = _cosine_similarity(q_emb, a_emb)
        if sim > best_score:
            best_score = sim
            best_id = article.id

    return best_score, best_id


# ── Auto-resolution scoring ───────────────────────────────────────────────────

def score_auto_resolution(db: Session, ticket: Ticket) -> dict:
    """Confianza de auto-resolucion del ticket, en 0-100, con la accion que toca.

    D-14 (duplicados, 30-11-2026): ya no es una formula propia (KB 40 %, historico de
    cierres rapidos 30 %, prioridad 30 %). Es la confianza unica de
    `ai_auto_resolution_service.confianza_de_auto_resolucion` y el umbral de la
    empresa (`threshold_auto`), los mismos con los que decide la auto-resolucion con
    IA. Lo usan el agente autonomo de playbooks y la explicacion de la IA del ticket.

    Devuelve: score (0-100), action ('auto_resolve' | 'suggest_kb' | 'escalate'),
    kb_article_id, kb_similarity, historical_rate, threshold (0-100) y blocked_by
    ('p1' | 'seguridad' | None).
    """
    # import tardío: ciclo con app.services.service_desk.ai_auto_resolution_service
    from app.services.service_desk.ai_auto_resolution_service import (
        confianza_de_auto_resolucion,
        get_auto_resolution_config,
    )

    c = confianza_de_auto_resolucion(db, ticket)
    score = c["confianza"] * 100.0
    try:
        umbral = float(get_auto_resolution_config(db, getattr(ticket, "organization_id", None))["threshold_auto"])
    except Exception:
        logger.debug("score_auto_resolution: umbral por defecto", exc_info=True)
        umbral = AUTO_RESOLVE_CONFIDENCE_THRESHOLD

    if c["bloqueo"] is None and score >= umbral * 100 and c["kb_article_id"]:
        action = "auto_resolve"
    elif c["kb_article_id"] and c["kb_similarity"] > 0.50:
        action = "suggest_kb"
    else:
        action = "escalate"

    return {
        "score": round(score, 2),
        "action": action,
        "kb_article_id": c["kb_article_id"],
        "kb_similarity": round(c["kb_similarity"], 4),
        "historical_rate": round(c["historical_rate"], 2),
        "threshold": round(umbral * 100, 2),
        "blocked_by": c["bloqueo"],
    }


# ── Alert deduplication ───────────────────────────────────────────────────────

def find_duplicate_alert(db: Session, ticket: Ticket) -> Optional[Ticket]:
    """Find an existing open ticket that is likely a duplicate of *ticket*.

    Criteria (all must match):
    - Same category
    - Same priority
    - Same CI (if set)
    - Created within ALERT_DEDUP_WINDOW_MINUTES of each other
    - Not the same ticket id
    - Status not resolved/closed/cancelled
    """
    # FIX: usamos helper en lugar de ticket.category (no existe en el modelo).
    cat_value = _ticket_category_value(ticket)
    if not cat_value:
        return None

    window_start = (ticket.created_at or datetime.now(timezone.utc)) - timedelta(
        minutes=ALERT_DEDUP_WINDOW_MINUTES
    )

    q = (
        db.query(Ticket)
        .filter(
            Ticket.id != ticket.id,
            Ticket.priority == ticket.priority,
            Ticket.status.not_in(
                [TicketStatus.resolved, TicketStatus.closed, TicketStatus.cancelled]
            ),
            Ticket.created_at >= window_start,
        )
    )

    # FIX: filtrar por categoría vía service_item.category_id (si aplica) o
    # ticket_type como fallback.
    si_cat_id = getattr(getattr(ticket, "service_item", None), "category_id", None)
    if si_cat_id:
        q = q.join(ServiceItem, Ticket.service_item_id == ServiceItem.id).filter(
            ServiceItem.category_id == si_cat_id
        )
    elif getattr(ticket, "ticket_type", None) is not None:
        q = q.filter(Ticket.ticket_type == ticket.ticket_type)

    if ticket.ci_id:
        q = q.filter(Ticket.ci_id == ticket.ci_id)

    return q.order_by(Ticket.created_at.asc()).first()


def deduplicate_new_ticket(
    db: Session,
    ticket: Ticket,
    acting_user_id: Optional[str] = None,
) -> dict:
    """Check if *ticket* is a duplicate and, if so, link it to the parent.

    Returns dict: {is_duplicate, parent_ticket_id, parent_number}
    Does NOT commit — caller must commit.
    """
    parent = find_duplicate_alert(db, ticket)
    if not parent:
        return {"is_duplicate": False, "parent_ticket_id": None, "parent_number": None}

    # Link via TicketLink (relates_to) if model available
    try:
        from app.models.service_desk import TicketLink, TicketLinkType
        existing_link = (
            db.query(TicketLink)
            # Auditoria 2026-08: las columnas son `source_id`, `target_id` y
            # `created_by`. Con los nombres viejos, la consulta reventaba con
            # `AttributeError` y el constructor con `TypeError` — y el `except`
            # de abajo lo registraba en `debug` y seguia, asi que **el enlace
            # de duplicado nunca se creaba**: el ticket se marcaba como
            # duplicado sin quedar enlazado a su original.
            .filter(
                TicketLink.source_id == ticket.id,
                TicketLink.target_id == parent.id,
            )
            .first()
        )
        if not existing_link:
            db.add(TicketLink(
                source_id=ticket.id,
                target_id=parent.id,
                link_type=TicketLinkType.duplicates,
                created_by=acting_user_id,
            ))
    except Exception as exc:
        logger.warning("Could not create TicketLink for dedup: %s", exc)

    # Migracion 192: antes en ingles fijo; ahora por clave, en el idioma de quien mira.
    # import tardío: los tests sustituyen `idioma_de_salida`
    from app.services.formato_regional import idioma_de_salida
    clave_dup, params_dup = por_clave("historial.posible_duplicado", numero=parent.number or "")
    # Migracion 256: la linea va a la auditoria comun encadenada.
    anotar_historial(
        db, ticket, "deduplication", "",
        en_idioma(clave_dup, idioma_de_salida(db, org_id=ticket.organization_id), numero=parent.number or "")[:500],
        acting_user_id, clave=clave_dup, params=params_dup,
    )

    logger.info(
        "Ticket %s flagged as possible duplicate of %s",
        ticket.number,
        parent.number,
    )
    return {
        "is_duplicate": True,
        "parent_ticket_id": parent.id,
        "parent_number": parent.number,
    }


# ── SLA Breach Prediction ─────────────────────────────────────────────────────

# ── Problem auto-detection ─────────────────────────────────────────────────────

def detect_recurring_incidents(db: Session) -> list[dict]:
    """Identify category+priority combinations with >= PROBLEM_DETECTION_THRESHOLD
    open tickets created in the last PROBLEM_DETECTION_WINDOW_HOURS hours.

    These groups are candidates for Problem creation. Does NOT auto-create problems
    — returns data for the `problem_auto_detect_task` Celery task to act on.
    """
    since = datetime.now(timezone.utc) - timedelta(hours=PROBLEM_DETECTION_WINDOW_HOURS)

    # Auditoria 2026-08: `Ticket.category` **no existe**. Esta funcion
    # reventaba con `AttributeError`, asi que la deteccion automatica de
    # problemas a partir de incidencias repetidas **no funciono nunca**.
    #
    # La clasificacion de un ticket en este esquema es `service_item_id`, el
    # elemento del catalogo de servicios, y es lo que se agrupa. **Esto es una
    # lectura de la intencion, no un renombrado**: si el concepto que se queria
    # agrupar era otro —las etiquetas, por ejemplo— hay que cambiarlo aqui. La
    # clave `category` de la respuesta se conserva para no romper el contrato.
    abiertos = Ticket.status.not_in([TicketStatus.resolved, TicketStatus.closed, TicketStatus.cancelled])
    # Auditoria 2026-11: se agrupa tambien por organizacion. La tarea corre sin
    # filtro de tenant, y los tickets sin servicio de clientes distintos
    # acababan en el mismo problema.
    rows = (
        db.query(
            Ticket.organization_id,
            Ticket.service_item_id.label("category"),
            Ticket.priority,
            func.count(Ticket.id).label("cnt"),
        )
        .filter(
            Ticket.ticket_type == "incident",
            Ticket.created_at >= since,
            abiertos,
            Ticket.problem_id.is_(None),  # not already linked to a problem
        )
        .group_by(Ticket.organization_id, Ticket.service_item_id, Ticket.priority)
        .having(func.count(Ticket.id) >= PROBLEM_DETECTION_THRESHOLD)
        .all()
    )

    def _igual(col, valor):
        # `= NULL` no casa con nada: sin servicio, la lista salia vacia.
        return col.is_(None) if valor is None else col == valor

    result = []
    for row in rows:
        ticket_ids = [
            t.id
            for t in db.query(Ticket.id)
            .filter(
                _igual(Ticket.organization_id, row.organization_id),
                _igual(Ticket.service_item_id, row.category),
                Ticket.priority == row.priority,
                Ticket.ticket_type == "incident",
                Ticket.created_at >= since,
                abiertos,
                Ticket.problem_id.is_(None),
            )
            .all()
        ]
        result.append({
            "organization_id": row.organization_id,
            "category": row.category,
            # El valor del enum: `str()` daba «TicketPriority.p2_high».
            "priority": getattr(row.priority, "value", row.priority),
            "ticket_count": row.cnt,
            "ticket_ids": ticket_ids,
        })

    return result
