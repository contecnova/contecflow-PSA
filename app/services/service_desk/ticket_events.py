"""Bandeja de salida de eventos de ticket (`sd_ticket_events`).

Auditoria 2026-11. Ningun cambio de ticket avisaba a nadie: ni el solicitante
recibia acuse ni respuesta, ni el agente sabia que le habian asignado algo. Las
plantillas `ticket_assigned` / `ticket_replied` / `ticket_resolved` existian y
nadie las usaba, y `EventType.TICKET_*` no se emitia nunca, asi que tampoco
salian webhooks.

El evento se registra en el `before_flush` de la sesion y no en cada endpoint:
un ticket cambia por el agente, por el portal, por correo, por SMS, por un
flujo, por una regla de escalado o por la IA, y cada via nueva que se olvide
de avisar es un aviso que no llega. Aqui no se olvida ninguna, porque todas
acaban guardando el ticket.

Lo que se hace con cada evento (avisos, correo, webhooks, flujos) vive en
`ticket_event_processor.py` y corre fuera de la peticion.

D-15 (30-11-2026, migracion 242): la bandeja es solo operativa. Lo auditable de
cada evento (que paso, a que ticket, quien) se escribe a la vez en la auditoria
comun encadenada (`audit_logs`, resource RECURSO_EVENTO, action = el tipo,
resource_id = el ticket, `metadata` = el detalle, el cliente del portal si
actua uno y el id del evento de la bandeja). La fila de la bandeja se borra
cuando ya se entrego y pasaron `SD_EVENT_KEEP_DAYS` dias
(`ticket_event_processor.purgar_procesados`): no es un segundo registro.
"""
from __future__ import annotations

import json
import logging
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Iterator, Optional

from sqlalchemy import event, inspect

from app.db.session import TenantSession
from app.models.service_desk import Ticket, TicketComment, TicketEvent
from app.models.user import User

logger = logging.getLogger(__name__)

#: Campo del ticket -> tipo de evento cuando cambia.
CAMPOS_VIGILADOS = {
    "assigned_to_user_id": "assigned",
    "assigned_group_id": "group_assigned",
    "status": "status_changed",
    "priority": "priority_changed",
}

_PENDIENTES = "sd_eventos_pendientes"
RECURSO_EVENTO = "sd_ticket.event"
#: Migracion 256: valor anterior que `log_history` conoce de un campo vigilado (ticket, campo) -> valor,
#: por si el atributo ya caduco cuando se guarda el cambio.
VALOR_PREVIO = "sd_historial_valor_previo"


def _auditar_evento(session, ev: TicketEvent, ticket: Ticket, data: dict,
                    auditoria: Optional[dict] = None) -> None:
    """Lo auditable del evento, en la auditoria comun encadenada (D-15).

    `auditoria` (01-12-2026, migracion 256): marcas que hacen de esta entrada tambien una linea del
    historial del ticket (`campo`) o de la linea del SLA (`linea_sla`); ver `historial_del_ticket`.
    """
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    usuario = None
    if ev.actor_user_id:
        with session.no_autoflush:
            usuario = session.get(User, ev.actor_user_id)
    meta = {"data": data, "evento_id": ev.id, **(auditoria or {})}
    if ev.actor_client_id:
        meta["actor_client_id"] = ev.actor_client_id
    audit_log(session, usuario, ev.kind, RECURSO_EVENTO, ticket.id, getattr(ticket, "number", None),
              metadata=meta, organization_id=ev.organization_id, user_id=ev.actor_user_id, action_literal=True)


@contextmanager
def como_organizacion(db, org_id: Optional[str]) -> Iterator[None]:
    """Trabaja como la organizacion `org_id` y devuelve la sesion como estaba.

    Para el codigo que corre sin peticion (worker, webhooks): con la
    organizacion publicada el filtro de tenant acota las lecturas y el sellado
    pone la organizacion a las filas nuevas.
    """
    previo = {k: db.info.get(k) for k in ("organization_id", "is_superadmin")}
    if org_id:
        db.info["organization_id"] = org_id
        db.info["is_superadmin"] = False
    try:
        yield
    finally:
        for k, v in previo.items():
            if v is None:
                db.info.pop(k, None)
            else:
                db.info[k] = v


def _valor(v: Any) -> Any:
    return getattr(v, "value", v)


def _actor_de_la_sesion(session) -> Optional[str]:
    return getattr(session.info.get("current_user"), "id", None)


def registrar(
    session,
    ticket: Ticket,
    kind: str,
    data: Optional[dict] = None,
    *,
    actor_user_id: Optional[str] = None,
    actor_client_id: Optional[str] = None,
    auditoria: Optional[dict] = None,
) -> TicketEvent:
    """Anota un evento del ticket en la bandeja; se guarda con la transaccion.

    Para los eventos que no salen de un cambio de columna —SLA en riesgo,
    escalado, aprobacion— y para los que si, desde el escuchador.
    `auditoria`: marcas para la entrada de la cadena (ver `_auditar_evento`).
    """
    if ticket.id is None:
        ticket.id = str(uuid.uuid4())
    origen = session.info.get("sd_origen")
    if origen:
        # Lo hizo un flujo (o la escalada): sirve para no encadenar flujos.
        data = {**(data or {}), "origin": origen}
    ev = TicketEvent(
        id=str(uuid.uuid4()),
        organization_id=ticket.organization_id or session.info.get("organization_id"),
        ticket_id=ticket.id,
        kind=kind,
        data=json.dumps(data or {}, default=str),
        actor_user_id=actor_user_id if actor_user_id is not None else _actor_de_la_sesion(session),
        actor_client_id=actor_client_id,
    )
    session.add(ev)
    _auditar_evento(session, ev, ticket, data or {}, auditoria)
    session.info[_PENDIENTES] = True
    return ev


def _al_crear_ticket(session, ticket: Ticket) -> None:
    registrar(session, ticket, "created", {"source": ticket.source},
              actor_user_id=ticket.created_by_user_id,
              actor_client_id=ticket.requester_client_id)


def _al_comentar(session, comment: TicketComment) -> None:
    ticket = comment.ticket
    if ticket is None and comment.ticket_id:
        with session.no_autoflush:
            ticket = session.get(Ticket, comment.ticket_id)
    if ticket is None:
        return
    if comment.id is None:
        comment.id = str(uuid.uuid4())
    registrar(
        session, ticket, "commented",
        {"comment_id": comment.id, "is_public": bool(comment.is_public)},
        actor_user_id=comment.author_user_id,
        actor_client_id=comment.author_client_id,
    )


def _sellar_cola(ticket: Ticket) -> None:
    """Arranca el reloj del OLA de la cola en la que entra el ticket.

    Aqui y no en quien asigna: el grupo lo cambian el alta, el agente, las
    reglas de enrutado, el escalado, los formularios y la vuelta atras, y el
    reloj tiene que arrancar en todos. El vencimiento lo pone el monitor, que
    es quien tiene el calendario.
    """
    ticket.group_assigned_at = datetime.now(timezone.utc) if ticket.assigned_group_id else None
    ticket.ola_due = None
    ticket.ola_pause_base = ticket.sla_pause_minutes or 0
    ticket.ola_breached = False


ESPERA_A_TERCERO = "pending_third"


def _sellar_uc(ticket: Ticket) -> None:
    """Arranca o para el reloj del UC: corre solo mientras se espera a un tercero.

    Como el OLA: aqui, porque el estado lo cambian muchas vias. Lo vigila el
    monitor, que sabe el plazo del contrato y tiene el calendario.
    """
    esperando = _valor(ticket.status) == ESPERA_A_TERCERO
    ticket.uc_started_at = datetime.now(timezone.utc) if esperando else None
    ticket.uc_due = None
    ticket.uc_breached = False
    ticket.uc_vendor_responded_at = None
    ticket.uc_response_due = None
    ticket.uc_response_breached = False


def _al_cambiar_ticket(session, ticket: Ticket) -> None:
    estado = inspect(ticket)
    grupo = estado.attrs["assigned_group_id"].history
    if grupo.has_changes() and (grupo.deleted[:1] or [None])[0] != (grupo.added[:1] or [None])[0]:
        _sellar_cola(ticket)
    # Por el estado de ahora y no por el anterior: tras un commit el atributo
    # caduca y la historia no trae el valor de antes.
    if estado.attrs["status"].history.has_changes():
        esperando = _valor(ticket.status) == ESPERA_A_TERCERO
        if esperando != (ticket.uc_started_at is not None):
            _sellar_uc(ticket)
    contrato = estado.attrs["uc_contract_id"].history
    if contrato.has_changes() and contrato.deleted and contrato.deleted[0] is not None:
        # Se cambia un contrato que ya habia: otro plazo, que el monitor
        # recalcula; la espera sigue. Elegirlo por primera vez no reinicia nada.
        ticket.uc_due = None
        ticket.uc_breached = False
    for campo, kind in CAMPOS_VIGILADOS.items():
        hist = estado.attrs[campo].history
        if not hist.has_changes():
            continue
        previos = session.info.get(VALOR_PREVIO) or {}
        conocido = previos.pop((ticket.id, campo), None)
        # Tras un commit el atributo caduca y la historia no trae el valor de antes: lo da `log_history`.
        antes = _valor(hist.deleted[0]) if hist.deleted else conocido
        despues = _valor(hist.added[0]) if hist.added else None
        if antes == despues:
            continue
        # Migracion 256: esta entrada de la cadena es tambien la linea del historial del ticket
        # (`historial_del_ticket`); `log_history` ya no escribe otra para estos campos.
        registrar(session, ticket, kind, {"old": antes, "new": despues}, auditoria={"campo": campo})


def _antes_de_guardar(session, flush_context, instances) -> None:
    for obj in list(session.new):
        if isinstance(obj, Ticket):
            if obj.assigned_group_id and obj.group_assigned_at is None:
                _sellar_cola(obj)
            if _valor(obj.status) == ESPERA_A_TERCERO and obj.uc_started_at is None:
                _sellar_uc(obj)
            _al_crear_ticket(session, obj)
        elif isinstance(obj, TicketComment):
            _al_comentar(session, obj)
    for obj in list(session.dirty):
        if isinstance(obj, Ticket) and session.is_modified(obj, include_collections=False):
            _al_cambiar_ticket(session, obj)
    # Los valores anteriores que dio `log_history` solo valen para este guardado.
    session.info.pop(VALOR_PREVIO, None)


def _tras_confirmar(session) -> None:
    """Con la transaccion ya escrita, pide al worker que procese la bandeja.

    Si el broker no responde no pasa nada: la tarea periodica la recoge en el
    siguiente minuto. `retry=False` para no colgar la peticion esperando a
    Redis.
    """
    if not session.info.pop(_PENDIENTES, False):
        return
    try:
        from app.core.segundo_plano import enviar_tarea
        enviar_tarea("app.worker.sd_procesar_eventos_de_ticket", retry=False)
    except Exception as exc:  # motivo: sin broker: lo recoge la tarea periodica
        logger.debug("bandeja de tickets: sin broker, la recoge la tarea periodica (%s)", exc)


def _tras_deshacer(session) -> None:
    session.info.pop(_PENDIENTES, None)


event.listen(TenantSession, "before_flush", _antes_de_guardar)
event.listen(TenantSession, "after_commit", _tras_confirmar)
event.listen(TenantSession, "after_soft_rollback", lambda session, previous: _tras_deshacer(session))
