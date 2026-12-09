"""Arranque automatico de flujos del diseñador con los eventos de ticket.

Auditoria 2026-11. Los flujos solo arrancaban a mano, desde la API: un flujo
«cuando entre un P1, avisa al responsable y espera su aprobacion» no se podia
construir. Ahora el nodo de inicio declara su disparador en su configuracion:

    {"trigger": "created", "condition": "priority == p1_critical"}

`trigger` es un tipo de evento de `sd_ticket_events` y `condition` una
expresion del mini-DSL del motor (`evaluate_expression`, sin `eval`) sobre el
ticket y el evento.

Un flujo que cambia el ticket genera eventos; esos eventos no disparan flujos
(van marcados con su origen), o un flujo que cambia el estado al dispararse por
un cambio de estado se llamaria a si mismo sin fin.
"""
from __future__ import annotations

import json
import logging
from typing import Optional

from sqlalchemy.orm import Session

from app.models.service_desk import Ticket, TicketEvent
from app.models.workflow_designer import (
    WorkflowBlueprint,
    WorkflowBlueprintStatus,
    WorkflowRun,
    WorkflowRunStatus,
)

logger = logging.getLogger(__name__)

#: Eventos que un nodo de inicio puede declarar como disparador.
DISPARADORES = (
    "created", "assigned", "group_assigned", "status_changed",
    "priority_changed", "commented", "sla_warning", "sla_breached", "ola_breached", "uc_breached", "escalated",
)

ORIGEN_FLUJO = "workflow"


def contexto_de_ticket(ticket: Ticket, ev: Optional[TicketEvent] = None, data: Optional[dict] = None) -> dict:
    """Lo que ve una condicion: los campos del ticket y, si lo hay, el evento."""
    v = lambda x: getattr(x, "value", x)  # noqa: E731
    ctx = {
        "id": ticket.id,
        "number": ticket.number,
        "title": ticket.title,
        "ticket_type": v(ticket.ticket_type),
        "status": v(ticket.status),
        "priority": v(ticket.priority),
        "urgency": v(ticket.urgency),
        "impact": v(ticket.impact),
        "support_level": v(ticket.support_level),
        "source": ticket.source,
        "assigned_to_user_id": ticket.assigned_to_user_id,
        "assigned_group_id": ticket.assigned_group_id,
        "client_id": ticket.client_id,
        "service_item_id": ticket.service_item_id,
        "ci_id": ticket.ci_id,
        "tags": ticket.tags or "",
    }
    if ev is not None:
        ctx["event"] = {"kind": ev.kind, **(data or {})}
    return ctx


def _disparador(grafo: dict) -> tuple[Optional[str], str]:
    for nodo in grafo.get("nodes", []):
        if (nodo.get("type") or (nodo.get("data") or {}).get("type")) == "start":
            cfg = nodo.get("config") or (nodo.get("data") or {}).get("config") or {}
            return cfg.get("trigger") or None, cfg.get("condition") or ""
    return None, ""


def _flujo_vivo(db: Session, org: str, bp: WorkflowBlueprint, ticket: Ticket) -> bool:
    """Un flujo vivo sobre este ticket no se duplica: el segundo evento (otro comentario, otro cambio)
    no lo vuelve a arrancar. FLUJOS_EN_BPM P4: vivo en el motor BPMN común o, mientras conviven, en el viejo."""
    from app.services.flujos_comunes import en_bpmn, retirada
    if en_bpmn.sd_hay_viva(db, org, bp.id, "ticket", ticket.id):
        return True
    return bool(not retirada.retirado(db, "M5") and db.query(WorkflowRun.id).filter(
        WorkflowRun.blueprint_id == bp.id,
        WorkflowRun.target_entity_type == "ticket",
        WorkflowRun.target_entity_id == ticket.id,
        WorkflowRun.status.in_([WorkflowRunStatus.running, WorkflowRunStatus.waiting]),
    ).first())


def _arrancar_en_bpmn(db: Session, bp: WorkflowBlueprint, ticket: Ticket, ctx: dict) -> bool:
    """Dentro de la transacción del evento del ticket, sin confirmar (como el viejo), y en un punto de
    guardado: si el flujo no arranca, el ticket sigue su camino. True si arrancó."""
    from app.services.flujos_comunes import en_bpmn
    try:
        with db.begin_nested():
            en_bpmn.sd_arrancar(
                db, bp, target_entity_type="ticket", target_entity_id=ticket.id, context=ctx,
                user_id=None, organization_id=ticket.organization_id, confirmar=False,
            )
        return True
    except Exception:  # noqa: BLE001 — el evento del ticket no se pierde por un flujo
        logger.warning("flujo %s: no arranca en el motor BPMN para el ticket %s", bp.id, ticket.id,
                       exc_info=True)
        return False


def _arrancar(db: Session, bp: WorkflowBlueprint, ticket: Ticket, ctx: dict, org: str, start_run) -> bool:
    """Arranca el flujo con la marca de origen puesta (BPMN común o, si no, el motor viejo). True si arrancó."""
    from app.services.flujos_comunes import en_bpmn, retirada
    previo = db.info.get("sd_origen")
    db.info["sd_origen"] = ORIGEN_FLUJO
    try:
        arrancado = False
        if en_bpmn.usa_bpmn(db, org, "M5"):
            arrancado = _arrancar_en_bpmn(db, bp, ticket, ctx)
            if not arrancado and retirada.retirado(db, "M5"):
                return False   # retirado el motor viejo: no hay a dónde volver
        if not arrancado:
            start_run(
                db, blueprint_id=bp.id, target_entity_type="ticket",
                target_entity_id=ticket.id, context=ctx,
                organization_id=ticket.organization_id,
            )
        # Los eventos se anotan al volcar: hay que volcar con la marca
        # puesta, o los cambios del flujo saldrian sin origen.
        db.flush()
        return True
    finally:
        if previo is None:
            db.info.pop("sd_origen", None)
        else:
            db.info["sd_origen"] = previo


def lanzar_flujos_del_evento(db: Session, ev: TicketEvent, ticket: Ticket, data: dict) -> int:
    """Arranca los flujos publicados cuyo disparador encaja con el evento."""
    from app.services.service_desk.workflow_engine import (
        _get_published_version,
        evaluate_expression,
        start_run,
    )

    if data.get("origin") == ORIGEN_FLUJO or ev.kind not in DISPARADORES:
        return 0
    # Auditoria 2026-11-22 (A-SD18): un evento sin empresa arrancaba los flujos
    # de TODAS. Sin empresa (ni en el evento ni en el ticket) no se lanza nada.
    org = ev.organization_id or getattr(ticket, "organization_id", None)
    if not org:
        return 0
    q = db.query(WorkflowBlueprint).filter(
        WorkflowBlueprint.is_active == True,  # noqa: E712
        WorkflowBlueprint.status == WorkflowBlueprintStatus.published,
        WorkflowBlueprint.process_type == "ticket",
        WorkflowBlueprint.organization_id == org,
    )
    lanzados = 0
    for bp in q.all():
        version = _get_published_version(db, bp.id)
        if version is None:
            continue
        disparador, condicion = _disparador(json.loads(version.graph_json or "{}"))
        if disparador != ev.kind:
            continue
        ctx = contexto_de_ticket(ticket, ev, data)
        if not evaluate_expression(condicion, ctx):
            continue
        if _flujo_vivo(db, org, bp, ticket):
            continue
        if _arrancar(db, bp, ticket, ctx, org, start_run):
            lanzados += 1
    return lanzados
