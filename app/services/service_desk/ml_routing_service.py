"""ITSM-P07 — Data-driven Routing Service (heuristic + histórico)

**Sobre el nombre "ML"** (item #61): este módulo se llama históricamente
"ML routing" pero en realidad es **scoring rule-based con features
históricas** (avg resolution time, CSAT) — NO entrena ni infiere un modelo.
Mantenemos el nombre por compatibilidad de imports; cualquier
funcionalidad ML real (predicción supervisada del mejor agente) iría en un
módulo aparte llamado, por ejemplo, ``ml_routing_classifier.py``.

Replaces the heuristic skill-keyword + load routing with a data-driven
scoring que aprovecha el histórico almacenado en ``sd_routing_feedback``.

Composite score formula (0-1):
  - Availability     30%  — respects user.status (vacation/leave → 0); load-based
  - Historical speed 35%  — resolution time vs. global avg for same bucket
  - Historical CSAT  20%  — avg CSAT from feedback for agent × bucket
  - Skill match      15%  — keyword overlap (existing logic, kept as tie-breaker)

Public API:
  get_routing_candidates(db, ticket, members) → list[AgentScore]
  predict_best_agent(db, ticket, members) → str  (user_id)
  record_routing_event(db, ticket) → None
  record_routing_outcome(db, ticket) → None
  run_outcome_scan(db) → dict
  get_routing_stats(db) → dict
"""
from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import func as sqlfunc
from sqlalchemy.orm import Session

from app.models.service_desk import RoutingFeedback, Ticket, TicketStatus
from app.models.user import User, UserStatus

_logger = logging.getLogger(__name__)

# Weights must sum to 1.0
_W_AVAILABILITY = 0.30
_W_SPEED        = 0.35
_W_CSAT         = 0.20
_W_SKILL        = 0.15

_MAX_OPEN_TICKETS = 12  # capacity ceiling for availability calc
_MIN_SAMPLES      = 3   # minimum feedback rows needed to trust historical stats


# ── Histórico y score compuesto ───────────────────────────────────────────────

def _global_avg_resolution_minutes(
    db: Session, ticket_type: str | None, category_id: str | None,
    organization_id: str | None = None,
) -> float:
    """Return global average resolution_minutes for the bucket (all agents).

    Multi-tenant: ``organization_id`` restringe el cálculo al tenant.
    """
    q = db.query(sqlfunc.avg(RoutingFeedback.resolution_minutes)).filter(
        RoutingFeedback.resolution_minutes.isnot(None)
    )
    if ticket_type:
        q = q.filter(RoutingFeedback.ticket_type == ticket_type)
    if category_id:
        q = q.filter(RoutingFeedback.category_id == category_id)
    if organization_id and hasattr(RoutingFeedback, "organization_id"):
        q = q.filter(RoutingFeedback.organization_id == organization_id)
    avg = q.scalar()
    # Fallback: 480 minutes (8h) if no data
    return float(avg) if avg is not None else 480.0


def score_agent_for_ticket_ml(db: Session, user: User, ticket: Ticket) -> dict[str, Any]:
    """Compute the full ML composite score for assigning *ticket* to *user*.

    Returns a dict with component breakdown and final composite score.
    """
    return _Lote(db, [user], ticket).puntuar(user)


# ── Public API ────────────────────────────────────────────────────────────────

def get_routing_candidates(
    db: Session, ticket: Ticket, members: list
) -> list[dict[str, Any]]:
    """Score all members and return a ranked list (best first).

    *members* is a list of AgentGroupMember ORM objects.
    """
    ids = list(dict.fromkeys(m.user_id for m in members))
    if not ids:
        return []
    usuarios = {u.id: u for u in db.query(User).filter(User.id.in_(ids)).all()}
    lote = _Lote(db, [usuarios[i] for i in ids if i in usuarios], ticket)
    results = [lote.puntuar(usuarios[m.user_id]) for m in members if m.user_id in usuarios]
    results.sort(key=lambda x: x["composite_score"], reverse=True)
    return results


class _Lote:
    """PENDIENTE 78 (13-12-2026): las cuatro componentes del score para todos los
    agentes de un grupo con consultas agrupadas (antes ~8 consultas por agente:
    573 para un grupo de 72). Mismas reglas y mismos filtros que las funciones
    de un agente (`_availability_score`, `_speed_score`, `_csat_score`,
    `_skill_match`, que eran sus versiones de un agente y se retiraron)."""

    def __init__(self, db: Session, usuarios: list, ticket: Ticket):
        self.ticket_type, self.category_id = _cubo_del_ticket(db, ticket)
        self.org_id = getattr(ticket, "organization_id", None)
        ids = [u.id for u in usuarios]
        self.abiertos = self._abiertos(db, ids)
        self.velocidad = self._medias(db, ids, RoutingFeedback.resolution_minutes, por_tipo=True)
        self.csat = self._medias(db, ids, RoutingFeedback.csat_score, por_tipo=False)
        self.csat_tickets = dict(self._filtro_org(
            db.query(Ticket.assigned_to_user_id, sqlfunc.avg(Ticket.csat_score)).filter(
                Ticket.assigned_to_user_id.in_(ids), Ticket.csat_score.isnot(None)), Ticket)
            .group_by(Ticket.assigned_to_user_id).all())
        self._media_global = None
        self.palabras = _palabras_de_categoria(db, self.category_id)
        self.db = db

    def _filtro_org(self, q, modelo):
        if self.org_id and hasattr(modelo, "organization_id"):
            q = q.filter(modelo.organization_id == self.org_id)
        return q

    def _abiertos(self, db: Session, ids: list) -> dict:
        return dict(db.query(Ticket.assigned_to_user_id, sqlfunc.count(Ticket.id)).filter(
            Ticket.assigned_to_user_id.in_(ids),
            Ticket.status.not_in([TicketStatus.resolved, TicketStatus.closed, TicketStatus.cancelled]),
        ).group_by(Ticket.assigned_to_user_id).all())

    def _medias(self, db: Session, ids: list, columna, *, por_tipo: bool) -> dict:
        """{agente: (muestras, media)}. Como en las funciones de un agente, las
        muestras no filtran por categoría (ni por tipo, en el CSAT) y la media sí."""
        tipo = RoutingFeedback.ticket_type == self.ticket_type if self.ticket_type else None
        cat = RoutingFeedback.category_id == self.category_id if self.category_id else None
        cuenta = sqlfunc.count(RoutingFeedback.id)
        if por_tipo and tipo is not None:
            cuenta = sqlfunc.count(RoutingFeedback.id).filter(tipo)
        media_cond = [c for c in (tipo, cat) if c is not None]
        media = sqlfunc.avg(columna).filter(*media_cond) if media_cond else sqlfunc.avg(columna)
        q = db.query(RoutingFeedback.assigned_agent_id, cuenta, media).filter(
            RoutingFeedback.assigned_agent_id.in_(ids), columna.isnot(None))
        q = self._filtro_org(q, RoutingFeedback)
        return {a: (n or 0, m) for a, n, m in q.group_by(RoutingFeedback.assigned_agent_id).all()}

    def _disponibilidad(self, user: User) -> float:
        if user.status in (UserStatus.vacation, UserStatus.leave):
            return 0.0
        if user.status != UserStatus.active:
            return 0.1
        return max(0.0, (_MAX_OPEN_TICKETS - (self.abiertos.get(user.id) or 0)) / _MAX_OPEN_TICKETS)

    def _velocidad(self, user: User) -> float:
        n, media = self.velocidad.get(user.id, (0, None))
        if n < _MIN_SAMPLES or media is None:
            return 0.5
        agente = float(media)
        if agente <= 0:
            return 1.0
        if self._media_global is None:
            self._media_global = _global_avg_resolution_minutes(
                self.db, self.ticket_type, self.category_id, organization_id=self.org_id)
        return min(1.0, max(0.0, (self._media_global / agente) / 1.5))

    def _csat(self, user: User) -> float:
        n, media = self.csat.get(user.id, (0, None))
        if n < _MIN_SAMPLES:
            avg_t = self.csat_tickets.get(user.id)
            return float(avg_t) / 5.0 if avg_t is not None else 0.6
        return float(media) / 5.0 if media is not None else 0.6

    def puntuar(self, user: User) -> dict[str, Any]:
        return _resultado(user, self._disponibilidad(user), self._velocidad(user), self._csat(user),
                          _encaje_de_habilidades(user, self.palabras))


def _cubo_del_ticket(db: Session, ticket: Ticket) -> tuple:
    """(tipo, categoría) del ticket: el «cubo» del histórico con el que se compara."""
    tipo = getattr(ticket.ticket_type, "value", ticket.ticket_type)
    category_id = None
    try:
        if ticket.service_item_id:
            from app.models.service_desk import ServiceItem
            si = db.query(ServiceItem).filter(ServiceItem.id == ticket.service_item_id).first()
            if si:
                category_id = si.category_id
    # intentional: best-effort fallback, log noise outweighs diagnostic value
    except Exception:
        _logger.debug("_cubo_del_ticket: fallo best-effort ignorado", exc_info=True)
    return (str(tipo) if ticket.ticket_type else None), category_id


def _palabras_de_categoria(db: Session, category_id: str | None):
    """Las palabras del nombre de la categoría; None si no hay categoría (encaje neutro)."""
    if not category_id:
        return None
    from app.models.service_desk import ServiceCategory
    cat = db.query(ServiceCategory).filter(ServiceCategory.id == category_id).first()
    return set(((cat.name if cat else "") or "").lower().split())


def _encaje_de_habilidades(user: User, palabras) -> float:
    """Palabras del nombre de la categoría contenidas en las habilidades del agente."""
    if palabras is None:
        return 0.5
    skills = getattr(user, "skills", []) or []
    if not skills:
        return 0.5
    nombres = [(getattr(s, "name", "") or "").lower() for s in skills]
    if any(any(w in n for w in palabras) for n in nombres):
        return 1.0
    if any(any(w in n for w in palabras if len(w) > 3) for n in nombres):
        return 0.7
    return 0.3


def _resultado(user: User, avail: float, speed: float, csat: float, skill: float) -> dict[str, Any]:
    composite = avail * _W_AVAILABILITY + speed * _W_SPEED + csat * _W_CSAT + skill * _W_SKILL
    return {
        "user_id": user.id,
        "user_name": user.full_name if hasattr(user, "full_name") else user.username,
        "composite_score": round(composite, 4),
        "components": {
            "availability": round(avail, 4),
            "historical_speed": round(speed, 4),
            "historical_csat": round(csat, 4),
            "skill_match": round(skill, 4),
        },
        "user_status": str(user.status.value) if user.status else "unknown",
        "available": avail > 0.0,
    }


def predict_best_agent(db: Session, ticket: Ticket, members: list) -> str | None:
    """Return the user_id of the best available agent for *ticket*.

    Prefers available agents (availability > 0). Falls back to lowest-load
    if everyone is unavailable.
    """
    from app.services.service_desk.asignacion import mejor_del_ranking
    return mejor_del_ranking(get_routing_candidates(db, ticket, members))


def record_routing_event(db: Session, ticket: Ticket) -> None:
    """Write a RoutingFeedback row when a ticket is assigned.

    Call this after `ticket.assigned_to_user_id` is set.
    Skips gracefully if feedback already exists for this ticket.
    """
    def _enum_val(v: Any) -> Any:
        return v.value if hasattr(v, "value") else v

    if not ticket.assigned_to_user_id:
        return
    try:
        existing = (
            db.query(RoutingFeedback)
            .filter(RoutingFeedback.ticket_id == ticket.id)
            .first()
        )
        if existing:
            # Update agent in case of re-assignment
            existing.assigned_agent_id = ticket.assigned_to_user_id
            existing.ticket_type = str(_enum_val(ticket.ticket_type)) if ticket.ticket_type else None
            db.flush()
            return

        category_id = None
        try:
            if ticket.service_item_id:
                from app.models.service_desk import ServiceItem
                si = db.query(ServiceItem).filter(ServiceItem.id == ticket.service_item_id).first()
                if si:
                    category_id = si.category_id
        # intentional: best-effort fallback, log noise outweighs diagnostic value
        except Exception:
            _logger.debug("_enum_val: fallo best-effort ignorado", exc_info=True)

        row = RoutingFeedback(
            id=str(uuid.uuid4()),
            # Se persiste la organización del ticket porque las consultas de arriba
            # filtran por RoutingFeedback.organization_id. Sin rellenarla, ese filtro
            # no encontraba NINGUNA fila y las métricas de rendimiento por agente
            # quedaban vacías en silencio: el scoping multi-tenant estaba a medias
            # (auditoría 2026-08 §7).
            organization_id=getattr(ticket, "organization_id", None),
            ticket_id=ticket.id,
            assigned_agent_id=ticket.assigned_to_user_id,
            ticket_type=str(_enum_val(ticket.ticket_type)) if ticket.ticket_type else None,
            category_id=category_id,
            priority=str(_enum_val(ticket.priority)) if ticket.priority else None,
            support_level=str(_enum_val(ticket.support_level)) if ticket.support_level else None,
        )
        db.add(row)
        db.flush()
    except Exception as exc:
        _logger.warning("record_routing_event failed for ticket %s: %s", ticket.id, exc)


def record_routing_outcome(db: Session, ticket: Ticket) -> None:
    """Fill in resolution outcome on the RoutingFeedback row when ticket closes.

    Call this when ticket status transitions to resolved/closed.
    """
    if not ticket.assigned_to_user_id:
        return
    try:
        row = (
            db.query(RoutingFeedback)
            .filter(RoutingFeedback.ticket_id == ticket.id)
            .first()
        )
        if not row:
            # Create retroactively
            record_routing_event(db, ticket)
            row = (
                db.query(RoutingFeedback)
                .filter(RoutingFeedback.ticket_id == ticket.id)
                .first()
            )
            if not row:
                return

        row.resolution_minutes = ticket.resolution_minutes
        row.csat_score = ticket.csat_score
        row.outcome_recorded_at = datetime.now(timezone.utc)
        db.flush()
    except Exception as exc:
        _logger.warning("record_routing_outcome failed for ticket %s: %s", ticket.id, exc)


def run_outcome_scan(db: Session, batch: int = 200) -> dict:
    """Batch job: fill in outcome data for recently closed tickets missing it.

    Processes up to *batch* tickets where outcome_recorded_at IS NULL.
    Returns {processed, updated, errors}.
    """
    stats = {"processed": 0, "updated": 0, "errors": 0}
    try:
        rows = (
            db.query(RoutingFeedback)
            .filter(RoutingFeedback.outcome_recorded_at.is_(None))
            .limit(batch)
            .all()
        )
        for row in rows:
            try:
                stats["processed"] += 1
                ticket = db.query(Ticket).filter(Ticket.id == row.ticket_id).first()
                if not ticket:
                    continue
                if ticket.status not in (TicketStatus.resolved, TicketStatus.closed):
                    continue
                row.resolution_minutes = ticket.resolution_minutes
                row.csat_score = ticket.csat_score
                row.outcome_recorded_at = datetime.now(timezone.utc)
                db.commit()
                stats["updated"] += 1
            except Exception as exc:
                _logger.error("outcome_scan error on row %s: %s", row.id, exc)
                db.rollback()
                stats["errors"] += 1
    except Exception as exc:
        _logger.error("run_outcome_scan failed: %s", exc)
    return stats


def get_routing_stats(db: Session) -> dict:
    """Return aggregate ML routing statistics for the dashboard."""
    try:
        total_routed = db.query(sqlfunc.count(RoutingFeedback.id)).scalar() or 0
        total_with_outcome = (
            db.query(sqlfunc.count(RoutingFeedback.id))
            .filter(RoutingFeedback.outcome_recorded_at.isnot(None))
            .scalar()
        ) or 0
        avg_resolution = (
            db.query(sqlfunc.avg(RoutingFeedback.resolution_minutes))
            .filter(RoutingFeedback.resolution_minutes.isnot(None))
            .scalar()
        )
        avg_csat = (
            db.query(sqlfunc.avg(RoutingFeedback.csat_score))
            .filter(RoutingFeedback.csat_score.isnot(None))
            .scalar()
        )

        # Top 5 agents by avg resolution speed (min samples)
        top_agents = (
            db.query(
                RoutingFeedback.assigned_agent_id,
                sqlfunc.avg(RoutingFeedback.resolution_minutes).label("avg_minutes"),
                sqlfunc.count(RoutingFeedback.id).label("total"),
            )
            .filter(RoutingFeedback.resolution_minutes.isnot(None))
            .group_by(RoutingFeedback.assigned_agent_id)
            .having(sqlfunc.count(RoutingFeedback.id) >= _MIN_SAMPLES)
            .order_by(sqlfunc.avg(RoutingFeedback.resolution_minutes))
            .limit(5)
            .all()
        )

        return {
            "total_routing_events": total_routed,
            "total_with_outcome": total_with_outcome,
            "coverage_pct": round((total_with_outcome / total_routed) * 100, 1) if total_routed else 0,
            "global_avg_resolution_minutes": round(float(avg_resolution), 1) if avg_resolution else None,
            "global_avg_csat": round(float(avg_csat), 2) if avg_csat else None,
            "top_agents_by_speed": [
                {
                    "agent_id": row.assigned_agent_id,
                    "avg_resolution_minutes": round(float(row.avg_minutes), 1),
                    "total_tickets": row.total,
                }
                for row in top_agents
            ],
        }
    except Exception as exc:
        _logger.error("get_routing_stats failed: %s", exc)
        return {"error": str(exc)}
