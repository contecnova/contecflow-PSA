"""Asignación de agente de un ticket: un solo orquestador.

D-14 (duplicados, 30-11-2026). Antes había cuatro caminos para decidir a quién va
un ticket y no daban lo mismo:

- el alta del ticket (`ticket_creation_service`): semántico y, si no, enrutado;
- el botón «auto-asignar» / «asignación inteligente» (`workload_service`): solo enrutado;
- la recomendación (`incident_assignment_service`): solo enrutado y, sin grupo, con los
  agentes de TODAS las empresas;
- la explicación de la IA del ticket (`ticket_read_service`): un cuarto puntuador propio
  (habilidad 40 %, carga 30 %, CSAT 30 %) con otro orden de candidatos.

Ahora todos pasan por aquí, con este orden de estrategias:

1. **Reglas** (`routing_rule_service.apply_routing_rules`): corren antes, en el alta,
   y pueden fijar grupo o agente. Una asignación ya hecha (manual o por regla) manda.
2. **Semántica** (`semantic_classifier.SemanticAssigner`): solo si la empresa la tiene
   activada (`SemConfig.auto_assign_tickets`) y el agente sugerido es candidato.
3. **Enrutado por datos** (`ml_routing_service`): disponibilidad, rapidez y CSAT
   históricos y habilidades; se prefiere a quien está disponible.

La carga de trabajo entra en el paso 3 (disponibilidad), no es un camino aparte.
"""
from __future__ import annotations

import logging
from typing import Any, Optional

from sqlalchemy.orm import Session
from app.models.service_desk import AgentGroup, AgentGroupMember
from sqlalchemy import or_

logger = logging.getLogger(__name__)

METODO_SEMANTICO = "semantic"
METODO_ENRUTADO = "ml_score_v2"


def candidatos(db: Session, ticket) -> list:
    """Los agentes elegibles para este ticket.

    Si hay grupo, sus miembros. Si no, todos los agentes de los grupos de la empresa
    del ticket, deduplicados por usuario: una persona en tres grupos aparecería tres
    veces y el enrutado la ponderaría el triple.

    Auditoría 2026-11-22 (A-SD5): sin empresa (buzón o secreto de correo global, Slack
    sin vincular, worker) no hay candidatos: el ticket queda en la cola. Antes salían
    los agentes de todas las empresas.
    """


    org_id = getattr(ticket, "organization_id", None) or db.info.get("organization_id")
    if not org_id:
        return []
    base = db.query(AgentGroupMember).join(AgentGroup, AgentGroup.id == AgentGroupMember.group_id)
    if ticket.assigned_group_id:
        # El grupo del ticket: el de su empresa o uno antiguo sin empresa (el
        # boton de auto-asignar y la recomendacion ya lo aceptaban asi).
        return base.filter(
            AgentGroupMember.group_id == ticket.assigned_group_id,
            or_(AgentGroup.organization_id == org_id, AgentGroup.organization_id.is_(None)),
        ).all()
    base = base.filter(AgentGroup.organization_id == org_id)

    vistos: set[str] = set()
    miembros = []
    for m in base.all():
        if m.user_id in vistos:
            continue
        vistos.add(m.user_id)
        miembros.append(m)
    return miembros


def sugerencia_semantica(db: Session, ticket, ids_candidatos: list[str]) -> Optional[str]:
    """El agente que sugiere el motor semántico, si está activado y es candidato.

    Deja la sugerencia en `ticket._sugerencia_semantica` para registrarla (pendiente)
    cuando la asignación se cierre (`registrar_sugerencia_semantica`).
    """
    try:
        from app.models.semantic_engine import SemConfig
        from app.services.semantic_classifier import SemanticAssigner

        cfg = db.query(SemConfig).first()
        if not cfg or not bool(getattr(cfg, "auto_assign_tickets", False)):
            return None

        prioridad = (str(ticket.priority.value) if hasattr(ticket.priority, "value")
                     else str(ticket.priority or "medium"))
        sugerencia = SemanticAssigner(db).suggest_for_ticket(
            ticket.title or "", ticket.description or "", ids_candidatos, priority=prioridad,
        )
        sugerido = sugerencia.get("suggested_user_id")
        if sugerido and sugerido in set(ids_candidatos):
            ticket._sugerencia_semantica = sugerencia
            return sugerido
    except Exception:
        logger.warning("sugerencia_semantica: excepcion ignorada", exc_info=True)
    return None


def registrar_sugerencia_semantica(db: Session, ticket) -> None:
    """La IA eligió al agente: `SemAssignment` pendiente (23-11-2026). No confirma.

    Se confirma si ese agente lo resuelve y se rechaza si se reasigna
    (`semantic_engine_service`).
    """
    sugerencia = getattr(ticket, "_sugerencia_semantica", None)
    if not sugerencia or ticket.assigned_to_user_id != sugerencia.get("suggested_user_id"):
        return
    try:
        from app.services.semantic_engine_service import registrar_sugerencia_automatica
        registrar_sugerencia_automatica(db, item_type="ticket", item_id=ticket.id, item_title=ticket.title,
                                        sugerencia=sugerencia)
    except Exception:
        logger.warning("No se pudo registrar la sugerencia de la IA del ticket %s", ticket.id, exc_info=True)


def mejor_del_ranking(ranking: list[dict[str, Any]]) -> Optional[str]:
    """El primero disponible del ranking del enrutado; si nadie lo está, el primero."""
    if not ranking:
        return None
    disponibles = [c for c in ranking if c.get("available")]
    return (disponibles or ranking)[0].get("user_id")


def elegir(db: Session, ticket, miembros: list, *, semantica: bool = True) -> dict[str, Any]:
    """Decide el agente de `ticket` entre `miembros`.

    Devuelve `{"user_id", "metodo", "ranking"}`: `ranking` es la lista del enrutado
    (mejor primero, con `composite_score` y `components`), la misma que enseñan la
    recomendación y la explicación, para que la pantalla y la decisión cuadren.
    """
    # import tardío: los tests sustituyen `get_routing_candidates`
    from app.services.service_desk.ml_routing_service import get_routing_candidates

    ranking = get_routing_candidates(db, ticket, miembros) if miembros else []
    ids = [m.user_id for m in miembros if getattr(m, "user_id", None)]
    if semantica and ids:
        sugerido = sugerencia_semantica(db, ticket, ids)
        if sugerido:
            return {"user_id": sugerido, "metodo": METODO_SEMANTICO, "ranking": ranking}
    elegido = mejor_del_ranking(ranking)
    return {"user_id": elegido, "metodo": METODO_ENRUTADO if elegido else None, "ranking": ranking}
