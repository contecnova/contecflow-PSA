"""Movimientos de tareas en la auditoría común encadenada (01-12-2026, migración 256).

Antes `task_movement_logs` (quién movió la tarea, cuándo, desde qué estado, a cuál y por qué), fuera de la
cadena y borrada en cascada con la tarea o el proyecto. Ahora cada movimiento es una entrada `task.movement`
de `audit_logs`: `resource_id` = la tarea, `action` = `moved`, `old_values`/`new_values` =
`{"status": ...}`, `metadata` = proyecto y motivo.

`GET /tasks/{id}/movement-log` lee con la forma de siempre (`TaskMovementLogOut`).
"""
from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session

from app.models.enterprise import AuditLog
from app.services import historiales as H

RECURSO = H.RECURSO_TAREA
ACCION = "moved"


def anotar_movimiento(db: Session, task, actor_id: Optional[str], desde: Optional[str], hasta: str,
                      motivo: Optional[str] = None) -> AuditLog:
    """Un movimiento de la tarea. No confirma."""
    return H.anotar(db, recurso=RECURSO, ficha_id=task.id, accion=ACCION,
                    organization_id=getattr(task, "organization_id", None)
                    or (getattr(db, "info", None) or {}).get("organization_id"),
                    actor_id=actor_id, campo="status", antes=desde, despues=hasta,
                    metadata={"project_id": task.project_id, "reason": motivo})


class MovimientoDeTarea:
    """Un movimiento con los atributos de la fila antigua (`TaskMovementLogOut` lo lee tal cual)."""

    __slots__ = ("id", "organization_id", "task_id", "project_id", "moved_by_id", "moved_by", "from_status",
                 "to_status", "reason", "moved_at")

    def __init__(self, entrada: AuditLog, personas: dict):
        meta = H.metadatos(entrada)
        self.id = H.id_visible(entrada, meta)
        self.organization_id = entrada.organization_id
        self.task_id = entrada.resource_id
        self.project_id = meta.get("project_id")
        self.moved_by_id = H.actor_id(entrada, meta)
        self.moved_by = personas.get(self.moved_by_id)
        self.from_status = H.valor(entrada, "old", "status")
        self.to_status = H.valor(entrada, "new", "status")
        self.reason = meta.get("reason")
        self.moved_at = entrada.created_at


def movimientos(db: Session, task_id: str, limite: int = 50) -> list[MovimientoDeTarea]:
    """Del más reciente al más antiguo."""
    org = (getattr(db, "info", None) or {}).get("organization_id")
    filas = H.recientes_primero(H.consulta(db, RECURSO, task_id, organization_id=org)).limit(limite).all()
    personas = H.usuarios(db, (H.actor_id(e) for e in filas))
    return [MovimientoDeTarea(e, personas) for e in filas]
