"""Registro de cumplimiento del chat interno, sobre la auditoría común encadenada.

D-15 (30-11-2026, migración 242). Antes era una tabla propia (`collaboration_audit_events`) con su
propia cadena de hash (`integrity_hash` + `prev_event_id`, HMAC con el llavero desde la 201) y sus
propios cerrojos por empresa. Era la misma idea que `audit_logs` repetida: otra cadena, otra clave,
otro verificador y otra retención. Ahora cada evento es una entrada de `audit_logs`:

- `resource` = RECURSO (``collaboration``), `resource_name` = el tipo de entidad
  (`conversation`, `message`, `attachment`, `call`...), `resource_id` = su id;
- `action` = la acción tal cual (`message.sent`, `decision.recorded`...);
- `user_id` = quien actúa si es una persona interna; `metadata` = ``payload``, ``entity_type`` y,
  si actúa un cliente del portal, ``actor_client_id`` (su id seudónimo, nunca el nombre);
- `ip_address` y `user_agent` como en el resto de la auditoría.

La cadena (seq, prev_hash, HMAC con la clave del despliegue) y el cerrojo por empresa los pone
`app/db/cadena_auditoria.py` al insertar; `verify_chain` verifica esa cadena (la de la empresa
entera, que incluye estos eventos) y responde con la forma de siempre. Las filas antiguas se
copiaron como bloque marcado (`metadata.importado_de` = `collaboration_audit_events`) con su
huella, su HMAC y su enlace originales en `metadata.cadena_original`, para poder demostrar que no
se tocaron antes de pasar.

GRC: `audit_logs` es evidencia (solo añadir; fuera de la retención; RGPD art. 17.3.b/e): el
registro del chat deja de purgarse por la retención del tipo `collaboration_audit_events`, que se
retira. Ver docs/propuestas/DUPLICADOS.md D-15.
"""
from __future__ import annotations

import logging
from typing import Optional

from sqlalchemy.orm import Session
from app.db.cadena_auditoria import verificar
from app.models.enterprise import AuditLog
from app.models.user import User
from app.services.audit import metadatos

logger = logging.getLogger(__name__)

RECURSO = "collaboration"


class EventoDeColaboracion:
    """Un evento leído de `audit_logs` con los atributos de la fila antigua."""

    __slots__ = ("id", "organization_id", "actor_user_id", "actor_client_id", "action", "entity_type",
                 "entity_id", "payload", "ip_address", "user_agent", "created_at")

    def __init__(self, entrada):
        meta = metadatos(entrada)
        self.id = entrada.id
        self.organization_id = entrada.organization_id
        self.actor_user_id = entrada.user_id
        self.actor_client_id = meta.get("actor_client_id")
        self.action = entrada.action
        self.entity_type = meta.get("entity_type") or entrada.resource_name
        self.entity_id = meta.get("entity_id") or entrada.resource_id
        self.payload = meta.get("payload") or {}
        self.ip_address = entrada.ip_address
        self.user_agent = entrada.user_agent
        self.created_at = entrada.created_at


def eventos(db: Session, organization_id: str):
    """Consulta base de los eventos del chat de la empresa (más recientes primero)."""
    return (db.query(AuditLog)
            .filter(AuditLog.organization_id == organization_id, AuditLog.resource == RECURSO)
            .order_by(AuditLog.created_at.desc(), AuditLog.seq.desc()))


def write(
    db: Session,
    *,
    organization_id: str,
    actor_user_id: Optional[str],
    actor_client_id: Optional[str],
    action: str,
    entity_type: str,
    entity_id: Optional[str],
    payload: Optional[dict] = None,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
) -> EventoDeColaboracion:
    """Escribe el evento en la auditoría común (misma firma de siempre)."""
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    usuario = db.get(User, actor_user_id) if actor_user_id else None
    eid = str(entity_id) if entity_id is not None else None
    meta = {"entity_type": entity_type, "payload": payload or {}}
    if actor_client_id:
        meta["actor_client_id"] = actor_client_id
    if eid and len(eid) > 36:
        meta["entity_id"] = eid
    entrada = audit_log(
        db, usuario, action, RECURSO, eid[:36] if eid else None, (entity_type or "")[:255],
        metadata=meta, ip_address=ip_address, user_agent=user_agent,
        organization_id=organization_id, user_id=actor_user_id, action_literal=True,
    )
    # Como antes: el evento queda escrito (y encadenado) al volver.
    db.flush([entrada])
    return EventoDeColaboracion(entrada)


def verify_chain(db: Session, organization_id: str) -> dict:
    """Verifica la cadena común de la empresa (incluye el chat) con la forma de respuesta de siempre."""
    r = verificar(db, organization_id)
    return {"total": r["rows_checked"], "chains": 1 if r["rows_checked"] else 0, "breaks": r["breaks"],
            "unverifiable": [], "is_valid": r["ok"], "head": r["head"], "checked_at": r["checked_at"]}


# Public alias
audit_log = type("AuditLog", (), {"write": staticmethod(write), "verify_chain": staticmethod(verify_chain)})
