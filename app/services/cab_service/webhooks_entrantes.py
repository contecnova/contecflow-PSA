"""Disparadores por webhook entrante: alta, rotacion del slug, registro y ejecucion del flujo.

Parte de `app.services.cab_service` (auditoria 2026-11, #24): se partio por responsabilidad
sin cambiar el codigo. El paquete reexporta todos los nombres.

D-17 (01-12-2026, migración 251): los disparadores son filas del registro común de webhooks
entrantes (`WebhookEntrante` con `destino = "flujo"`) y cada llamada, una recepción común
(`webhooks_entrantes_recepciones`, con auditoría en `audit_logs` y reintentos del encolado si
falla): `app.services.webhooks_entrantes`.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from sqlalchemy.orm import Session, joinedload
from app.models.webhooks_entrantes import DESTINO_FLUJO, WebhookEntrante

from app.core.codigos_de_error import error, ErrorConCodigo


def _disparadores(db: Session):
    return db.query(WebhookEntrante).filter(WebhookEntrante.destino == DESTINO_FLUJO)


def trigger_out(t: WebhookEntrante) -> dict:
    return {
        "id": t.id, "name": t.name, "slug": t.slug,
        "workflow_id": t.workflow_id,
        "is_active": t.is_active,
        "fire_count": t.fire_count or 0,
        "last_fired_at": str(t.last_fired_at)[:16] if t.last_fired_at else None,
        "slug_rotated_at": str(t.slug_rotated_at)[:19] if t.slug_rotated_at else None,
        "slug_expires_at": str(t.slug_expires_at)[:19] if t.slug_expires_at else None,
        "endpoint": f"/api/v1/webhooks/fire/{t.slug}",
    }


# ─── Webhook CRUD ─────────────────────────────────────────────────────────────

def list_webhook_triggers(db: Session) -> list:
    triggers = _disparadores(db).options(joinedload(WebhookEntrante.workflow)).all()
    return [trigger_out(t) for t in triggers]


def create_webhook_trigger(payload, current_user_id: str, db: Session) -> dict:
    import secrets as _secrets
    # El slug es la URL pública: único entre TODOS los webhooks del registro.
    existing = db.query(WebhookEntrante).filter(WebhookEntrante.slug == payload.slug).first()
    if existing:
        raise ErrorConCodigo("slug_en_uso", detail=f"Slug '{payload.slug}' ya está en uso", slug=payload.slug)
    secret = payload.secret or _secrets.token_hex(32)
    # 23-11-2026 (02 M67): el secreto HMAC se guardaba en claro; ahora cifrado
    # (se devuelve en claro solo esta vez, al crearlo).
    from app.core.encryption import encrypt_value
    t = WebhookEntrante(
        destino=DESTINO_FLUJO,
        name=payload.name, slug=payload.slug,
        secret=encrypt_value(secret),
        workflow_id=payload.workflow_id,
        rule_id=payload.rule_id,
        field_mapping=json.dumps(payload.field_mapping) if payload.field_mapping else None,
        created_by=current_user_id,
    )
    db.add(t); db.commit()
    return {"ok": True, "id": t.id, "secret": secret,
            "endpoint": f"/api/v1/webhooks/fire/{t.slug}"}


def get_active_webhook_trigger_by_slug(db: Session, slug: str) -> WebhookEntrante:
    trigger = _disparadores(db).filter(
        WebhookEntrante.slug == slug,
        WebhookEntrante.is_active == True,
    ).first()
    if not trigger:
        raise error(404, "no_encontrado", detail="Webhook trigger no encontrado", que="disparador")
    # Una empresa desactivada no recibe webhooks (revision multitenant 2026-11b).
    from app.db.session import exigir_organizacion_activa
    exigir_organizacion_activa(db, trigger.organization_id)
    if trigger.slug_expires_at and trigger.slug_expires_at < datetime.now(timezone.utc):
        raise error(410, "webhook_slug_caducado", detail="Webhook trigger slug expirado — rota el slug para reactivarlo")
    return trigger


def verificar_firma_del_disparador(trigger: WebhookEntrante, cuerpo: bytes, firma: str | None) -> str | None:
    """Código de error si la firma no vale; `None` si vale.

    Todos los disparadores van firmados: `X-Contecflow-Signature: sha256=<HMAC-SHA256 hex>`. Sin
    secreto o sin firma, el MISMO código (01 B8: respuestas distintas permitían enumerar slugs).
    """
    from app.core.encryption import decrypt_value
    from app.services.webhooks_entrantes import firma as _firma
    secreto = decrypt_value(trigger.secret) if trigger.secret else None
    if not secreto or not firma:
        return "webhook_no_autorizado"
    if not _firma.verificar_hmac(secreto, cuerpo, firma, prefijo="sha256="):
        return "firma_no_valida"
    return None


def rotate_webhook_trigger_slug(trigger_id: str, expires_in_days: int | None, db: Session) -> dict:
    """Generate a new random slug for the trigger, invalidating the old one immediately.

    expires_in_days: if provided, sets slug_expires_at that many days from now.
                     Pass None (or omit) for a non-expiring slug.
    """
    import secrets as _secrets
    t = _disparadores(db).filter(WebhookEntrante.id == trigger_id).first()
    if not t:
        raise ErrorConCodigo("no_encontrado", detail="Trigger no encontrado", que="disparador")
    new_slug = _secrets.token_urlsafe(16)
    # Ensure uniqueness (collision extremely unlikely but guard anyway)
    while db.query(WebhookEntrante).filter(WebhookEntrante.slug == new_slug).first():
        new_slug = _secrets.token_urlsafe(16)
    t.slug = new_slug
    t.slug_rotated_at = datetime.now(timezone.utc)
    if expires_in_days is not None:
        from datetime import timedelta
        t.slug_expires_at = t.slug_rotated_at + timedelta(days=expires_in_days)
    else:
        t.slug_expires_at = None
    db.commit()
    return {
        "ok": True, "id": t.id, "slug": t.slug,
        "slug_rotated_at": str(t.slug_rotated_at)[:19],
        "slug_expires_at": str(t.slug_expires_at)[:19] if t.slug_expires_at else None,
        "endpoint": f"/api/v1/webhooks/fire/{t.slug}",
    }


def get_webhook_logs(trigger_id: str, db: Session) -> list:
    from app.services.webhooks_entrantes import historial
    if not _disparadores(db).filter(WebhookEntrante.id == trigger_id).first():
        return []
    return historial(db, trigger_id)


def delete_webhook_trigger(trigger_id: str, db: Session) -> dict:
    t = _disparadores(db).filter(WebhookEntrante.id == trigger_id).first()
    if not t:
        raise ErrorConCodigo("no_encontrado", detail="Trigger no encontrado", que="disparador")
    db.delete(t); db.commit()
    return {"ok": True}
