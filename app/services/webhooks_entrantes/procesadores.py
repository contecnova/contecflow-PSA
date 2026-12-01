"""Procesadores de los webhooks del registro (D-17): lo que se hace con cada llamada aceptada.

Se ejecutan al recibir (en segundo plano para los disparadores, en línea para el canal del chat) y
los reintenta el beat si fallan (`recepciones.reintentar_pendientes`), siempre con el cuerpo
guardado en la recepción. Idempotencia: cada recepción se procesa hasta quedar `ok` una sola vez.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models.webhooks_entrantes import WebhookEntrante, WebhookEntranteRecepcion
from app.services.webhooks_entrantes.recepciones import procesador


def _cuerpo(rec: WebhookEntranteRecepcion) -> dict:
    try:
        datos = json.loads(rec.payload or "{}")
    except (TypeError, ValueError):
        return {}
    return datos if isinstance(datos, dict) else {"datos": datos}


def _webhook(db: Session, rec: WebhookEntranteRecepcion) -> WebhookEntrante:
    w = db.get(WebhookEntrante, rec.webhook_id) if rec.webhook_id else None
    if w is None:
        raise LookupError("webhook_borrado")
    return w


@procesador("disparador")
def encolar_flujo(db: Session, rec: WebhookEntranteRecepcion) -> None:
    """Encola el flujo multipaso del disparador con el cuerpo recibido como contexto."""
    from app.models.bookings import WorkflowQueueItem
    w = _webhook(db, rec)
    if not w.workflow_id:
        return
    db.add(WorkflowQueueItem(
        workflow_id=w.workflow_id, trigger_data=json.dumps(_cuerpo(rec)),
        execute_at=datetime.now(timezone.utc), status="pending", organization_id=w.organization_id,
    ))
    db.flush()


@procesador("chat")
def publicar_en_canal(db: Session, rec: WebhookEntranteRecepcion) -> None:
    """Publica en el canal destino el mensaje empujado por el sistema externo."""
    from app.services.collaboration.webhooks import publicar_mensaje_del_webhook
    publicar_mensaje_del_webhook(db, _webhook(db, rec), _cuerpo(rec))
