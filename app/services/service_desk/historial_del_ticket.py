"""Historial del ticket y línea del SLA, en la auditoría común encadenada (01-12-2026, migración 256).

Antes: `sd_ticket_history` (cada cambio de campo y las notas del sistema) y `sd_sla_events` (pausas,
reanudaciones, avisos e incumplimientos de SLA, OLA y UC), dos tablas fuera de la cadena. Ahora:

- **Historial del ticket**: una entrada `sd_ticket.history` por cambio (`action` = el campo,
  `old_values`/`new_values` = `{campo: valor}`, `metadata.new_value_key`/`new_value_params` para los
  textos del sistema, migración 192). **Sin duplicar**: el estado, la prioridad, el agente y la cola ya
  dejan su entrada `sd_ticket.event` (`ticket_events`, D-15) con el antes y el después; esa entrada lleva
  `metadata.campo` y ES la línea del historial (no se escribe otra). Así se ven también los cambios que
  antes no dejaban historial (portal, flujos, correo).
- **Línea del SLA**: pausar y reanudar dejan una entrada `sd_ticket.sla` (`action` = el tipo,
  `resource_name` = qué plazo); los avisos e incumplimientos que escribe el vigilante ya son su evento de
  ticket (`sla_warning`, `sla_breached`, `ola_breached`, `uc_breached`) con `metadata.linea_sla` = el
  plazo: esa misma entrada es la línea (no se escribe otra).

Las pantallas leen con la forma de siempre (`serializar`, `linea_del_sla`). Lo importado por la 256
conserva su id original (`historiales.id_visible`).
"""
from __future__ import annotations

from typing import Any, Optional

from sqlalchemy import and_, exists, or_
from sqlalchemy.orm import Session

from app.models.enterprise import AuditLog
from app.services import historiales as H

#: Recurso de los eventos del ticket (el mismo que `ticket_events.RECURSO_EVENTO`; aquí sin importar el
#: módulo, que registra escuchadores de la sesión).
RECURSO_EVENTO = "sd_ticket.event"
#: Marca en `metadata` de un evento de ticket que es también una línea del historial (su campo).
MARCA_CAMPO = "campo"
#: Marca en `metadata` de un evento de ticket que es también una línea del SLA (su plazo).
MARCA_SLA = "linea_sla"

#: Tipo de evento de ticket → tipo de la línea del SLA (`SLAEventType`).
TIPO_DE_LINEA_POR_EVENTO = {
    "sla_warning": "breach_warn",
    "sla_breached": "breached",
    "ola_breached": "breached",
    "uc_breached": "breached",
}

_LARGO = 500


def _texto(valor: Any) -> Optional[str]:
    """El valor como se enseñaba (`log_history`: valor del enum, cadena, 500 caracteres)."""
    if valor is None:
        return None
    return str(getattr(valor, "value", valor))[:_LARGO]


def _organizacion(db: Session, ticket) -> Optional[str]:
    if ticket is None:
        return None
    if isinstance(ticket, str):
        from app.models.service_desk import Ticket
        with db.no_autoflush:
            fila = db.get(Ticket, ticket)
        return getattr(fila, "organization_id", None) or (getattr(db, "info", None) or {}).get("organization_id")
    return getattr(ticket, "organization_id", None) or (getattr(db, "info", None) or {}).get("organization_id")


def _id(ticket) -> Optional[str]:
    return ticket if isinstance(ticket, str) or ticket is None else ticket.id


# ── Escribir ──────────────────────────────────────────────────────────────────

def anotar(db: Session, ticket, campo: str, antes: Any, despues: Any, actor_id: Optional[str] = None, *,
           clave: Optional[str] = None, params: Optional[str] = None) -> AuditLog:
    """Una línea del historial del ticket (`ticket`: el objeto o su id). No confirma."""
    meta: dict = {}
    if clave:
        meta["new_value_key"] = clave
    if params is not None:
        meta["new_value_params"] = params
    return H.anotar(db, recurso=H.RECURSO_TICKET, ficha_id=_id(ticket), accion=campo,
                    organization_id=_organizacion(db, ticket), actor_id=actor_id, campo=campo,
                    antes=_texto(antes), despues=_texto(despues), metadata=meta)


def anotar_sla(db: Session, ticket, tipo: str, plazo: str = "resolution", actor_id: Optional[str] = None, *,
               nota: Optional[str] = None, clave: Optional[str] = None, params: Any = None) -> AuditLog:
    """Una línea del SLA que no es un evento de ticket (pausa, reanudación). No confirma."""
    meta: dict = {"sla_type": plazo, "note": nota}
    if clave:
        meta["note_key"] = clave
    if params is not None:
        meta["note_params"] = params
    return H.anotar(db, recurso=H.RECURSO_SLA, ficha_id=_id(ticket), accion=getattr(tipo, "value", tipo),
                    organization_id=_organizacion(db, ticket), actor_id=actor_id, con_valores=False,
                    nombre=plazo, metadata=meta)


# ── Leer: historial ───────────────────────────────────────────────────────────

class EntradaDeHistorial:
    """Una línea del historial con los atributos de la fila antigua de `sd_ticket_history`."""

    __slots__ = ("id", "ticket_id", "organization_id", "field_name", "old_value", "new_value", "new_value_key",
                 "new_value_params", "changed_by_user_id", "changed_at")

    def __init__(self, entrada: AuditLog):
        meta = H.metadatos(entrada)
        self.id = H.id_visible(entrada, meta)
        self.ticket_id = entrada.resource_id
        self.organization_id = entrada.organization_id
        self.changed_by_user_id = H.actor_id(entrada, meta)
        self.changed_at = entrada.created_at
        if entrada.resource == RECURSO_EVENTO:
            datos = meta.get("data") if isinstance(meta.get("data"), dict) else {}
            self.field_name = meta.get(MARCA_CAMPO) or entrada.action
            # `log_history` guardaba "" cuando no había valor: igual aquí.
            self.old_value = _texto(datos.get("old")) or ""
            self.new_value = _texto(datos.get("new")) or ""
            self.new_value_key = None
            self.new_value_params = None
        else:
            self.field_name = meta.get("campo") or entrada.action
            self.old_value = H.valor(entrada, "old", self.field_name)
            self.new_value = H.valor(entrada, "new", self.field_name)
            self.new_value_key = meta.get("new_value_key")
            self.new_value_params = meta.get("new_value_params")


def _consulta(db: Session, ticket_id: str, organization_id: Optional[str] = None):
    q = db.query(AuditLog).filter(AuditLog.resource_id == ticket_id, or_(
        AuditLog.resource == H.RECURSO_TICKET,
        and_(AuditLog.resource == RECURSO_EVENTO, AuditLog.metadata_.like(f'%"{MARCA_CAMPO}": "%')),
    ))
    if organization_id is not None:
        q = q.filter(AuditLog.organization_id == organization_id)
    return q


def entradas(db: Session, ticket_id: str, organization_id: Optional[str] = None) -> list[EntradaDeHistorial]:
    """El historial del ticket, del más antiguo al más reciente (como la relación de antes)."""
    salida = []
    for e in H.antiguas_primero(_consulta(db, ticket_id, organization_id)).all():
        if e.resource == RECURSO_EVENTO and not H.metadatos(e).get(MARCA_CAMPO):
            continue  # el prefiltro LIKE es aproximado: solo los eventos marcados con su campo
        salida.append(EntradaDeHistorial(e))
    return salida


def serializar(db: Session, ticket) -> list[dict]:
    """La lista `history` del detalle del ticket, con la forma de siempre."""
    filas = entradas(db, ticket.id, getattr(ticket, "organization_id", None))
    personas = H.usuarios(db, (h.changed_by_user_id for h in filas))
    sistema = H.nombre_de_sistema()
    return [{
        "field": h.field_name,
        "old_value": h.old_value,
        "new_value": h.new_value,
        # Migracion 192: texto del sistema por clave; el detalle lo pinta en el idioma de quien mira
        # (`ticket_read_service.pintar_historial`).
        "new_value_key": h.new_value_key,
        "new_value_params": h.new_value_params,
        "changed_by": (personas[h.changed_by_user_id].full_name
                       if h.changed_by_user_id in personas else sistema),
        "changed_at": str(h.changed_at)[:16],
    } for h in filas]


def cambios_de_campo(db: Session, ticket_id: str, campo: str) -> list[tuple[Optional[str], Optional[str]]]:
    """(antes, después) de cada cambio de `campo` del ticket, en orden."""
    return [(h.old_value, h.new_value) for h in entradas(db, ticket_id) if h.field_name == campo]


def anotado_sql(campo: str, ticket_id_col):
    """Condición SQL «el ticket tiene ya una línea de `campo`» (para un `exists` por ticket)."""
    return exists().where(and_(AuditLog.resource == H.RECURSO_TICKET, AuditLog.resource_id == ticket_id_col,
                               AuditLog.action == campo[:50]))


def numero_de_entradas(db: Session, ticket_id: str) -> int:
    return len(entradas(db, ticket_id))


# ── Leer: línea del SLA ───────────────────────────────────────────────────────

class LineaDeSLA:
    """Una línea del SLA con los atributos de la fila antigua de `sd_sla_events`."""

    __slots__ = ("id", "ticket_id", "organization_id", "event_type", "sla_type", "note", "note_key", "note_params",
                 "created_at", "created_by")

    def __init__(self, entrada: AuditLog):
        meta = H.metadatos(entrada)
        self.id = H.id_visible(entrada, meta)
        self.ticket_id = entrada.resource_id
        self.organization_id = entrada.organization_id
        self.created_at = entrada.created_at
        self.created_by = H.actor_id(entrada, meta)
        if entrada.resource == RECURSO_EVENTO:
            self.event_type = TIPO_DE_LINEA_POR_EVENTO.get(entrada.action, entrada.action)
            self.sla_type = meta.get(MARCA_SLA)
            self.note = self.note_key = self.note_params = None
        else:
            self.event_type = entrada.action
            self.sla_type = meta.get("sla_type") or entrada.resource_name
            self.note = meta.get("note")
            self.note_key = meta.get("note_key")
            self.note_params = meta.get("note_params")


def lineas_del_sla(db: Session, ticket_id: str, organization_id: Optional[str] = None) -> list[LineaDeSLA]:
    """La línea del SLA del ticket, de la más antigua a la más reciente."""
    q = db.query(AuditLog).filter(AuditLog.resource_id == ticket_id, or_(
        AuditLog.resource == H.RECURSO_SLA,
        and_(AuditLog.resource == RECURSO_EVENTO, AuditLog.metadata_.like(f'%"{MARCA_SLA}": "%')),
    ))
    if organization_id is not None:
        q = q.filter(AuditLog.organization_id == organization_id)
    salida = []
    for e in H.antiguas_primero(q).all():
        if e.resource == RECURSO_EVENTO and not H.metadatos(e).get(MARCA_SLA):
            continue
        salida.append(LineaDeSLA(e))
    return salida


def linea_del_sla(db: Session, ticket_id: str) -> list[dict]:
    """`GET /sd/tickets/{id}/sla/events`, con la forma de siempre."""
    from app.services.textos_guardados import idioma_del_lector, pintar
    idioma = idioma_del_lector(db)
    return [{
        "id": e.id,
        "event_type": e.event_type,
        "sla_type": e.sla_type,
        "note": pintar(e.note_key, e.note_params, e.note, idioma),
        "created_at": str(e.created_at),
    } for e in lineas_del_sla(db, ticket_id)]
