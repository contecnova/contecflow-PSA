"""Integracion con Slack: configuracion y registro (el envio, en `integrations`: D-13).

Auditoria 2026-08 (hallazgo 22). Este codigo vivia en `mfa_service.py`, un
fichero de 1.435 lineas que contenia OCHO dominios sin relacion entre si —MFA,
organizaciones, Slack, presupuestos, planificacion asistida, escenarios, PDF y
tokens de BI— servidos ademas por un unico router llamado `mfa.py` con 38 rutas.

El reparto se pudo hacer mecanicamente porque los ocho dominios nunca estuvieron
acoplados, solo apilados: se comprobo por AST que no habia ni una llamada entre
grupos ni un solo ciclo. Los cuerpos se movieron verbatim.
"""

import json
import logging
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy.orm import Session
from app.core.config import settings
from app.models.mfa import (
    SlackConfig, SlackNotificationLog,
)
from app.core.codigos_de_error import ErrorConCodigo

_logger = logging.getLogger(__name__)


def _enviar(config: SlackConfig, text: str, channel: str = None) -> tuple:
    """D-13 (DUPLICADOS.md, 30-11-2026): el envío es el de la API única de
    mensajería (`integrations.send_slack_with_config`). Aquí había un
    `send_slack_message(config, …)` con el mismo nombre y otra firma que
    `integrations.send_slack_message(webhook_url, …)`; este módulo queda para la
    configuración y el registro."""
    # import tardío: ciclo con app.services.integrations
    from app.services.integrations import send_slack_with_config
    return send_slack_with_config(config, text, channel)


# ── Secretos: UNA fuente, la credencial de la empresa (D-16, 30-11-2026) ─────────
#
# Antes el token del bot y la URL del webhook estaban en `slack_configs` Y en la
# credencial `slack.*` (que leen el canal de Slack del service desk y los avisos de
# cambios): dos valores que podían no coincidir. La migración 232 los pasó a la
# credencial y quitó las columnas. Teams usa `microsoft.teams_webhook`.

#: (plataforma, campo) → (proveedor, clave) de `integration_credentials` y el ajuste de
#: ejecución de la empresa que hace de respaldo (el mismo que leen el canal de Slack del
#: service desk y los avisos de cambios: `secreto_propio_de_la_organizacion`).
SECRETOS_DE_PLATAFORMA = {
    ("slack", "bot_token"): ("slack", "bot_token", "SLACK_BOT_TOKEN"),
    ("slack", "webhook_url"): ("slack", "webhook_url", "SLACK_WEBHOOK_URL"),
    ("teams", "webhook_url"): ("microsoft", "teams_webhook", "TEAMS_WEBHOOK_URL"),
}


def secreto_de(db: Session, config: SlackConfig, campo: str) -> Optional[str]:
    """El `bot_token` o el `webhook_url` de esa configuración, de la credencial de SU empresa.

    Sin empresa, la credencial global (o el entorno). `None` si la plataforma no usa ese campo.
    """
    destino = SECRETOS_DE_PLATAFORMA.get(((config.platform or "slack"), campo))
    if destino is None or db is None:
        return None
    from app.services import integration_credentials_service as cred
    if config.organization_id:
        valor = cred.secreto_propio_de_la_organizacion(db, destino[0], destino[1], destino[2], config.organization_id)
    else:
        valor = cred.get_credential(db, destino[0], destino[1], None)
    return str(valor) if valor else None


def _guardar_secretos(db: Session, platform: str, payload_dict: dict, organization_id, actor_id=None) -> None:
    """Escribe en la credencial lo que venga en el formulario (con auditoría y guardia SSRF).

    Campo ausente: se conserva. Cadena vacía: se borra (vuelve al global o al entorno).
    """
    from app.services import integration_credentials_service as cred
    for campo in ("bot_token", "webhook_url"):
        if campo not in payload_dict:
            continue
        destino = SECRETOS_DE_PLATAFORMA.get((platform, campo))
        if destino is None:
            continue
        valor = (payload_dict.get(campo) or "").strip() or None
        cred.set_credential(db, destino[0], destino[1], valor, organization_id, updated_by=actor_id)


def get_slack_config(db: Session) -> list:
    configs = db.query(SlackConfig).all()
    return [{
        "id": c.id, "platform": c.platform,
        "workspace_name": c.workspace_name,
        "default_channel": c.default_channel,
        "is_active": c.is_active,
        "has_token": bool(secreto_de(db, c, "bot_token")),
        "has_webhook": bool(secreto_de(db, c, "webhook_url")),
        "subscriptions": json.loads(c.subscriptions or "[]"),
        "last_ping_at": str(c.last_ping_at)[:16] if c.last_ping_at else None,
    } for c in configs]


def create_or_update_slack_config(payload_dict: dict, db: Session, organization_id=None, actor_id=None) -> dict:
    """Crea o actualiza la configuración de Slack/Teams de UNA organización.

    Auditoría 2026-08 §7 — aquí había dos fallos de tenencia:

    1. La búsqueda de la config existente se hacía solo por `platform`, sin acotar
       por organización, así que configurar Slack en la organización B **sobrescribía
       la de la A** (incluido su webhook y su bot_token).
    2. `organization_id` no se rellenaba al crear, pero `get_slack_webhook_url()` sí
       filtra por esa columna. Resultado: el webhook nunca se encontraba cuando se
       consultaba acotado por organización, y las notificaciones no salían.
    """
    platform = payload_dict.get("platform", "slack")
    subs = json.dumps(payload_dict.get("subscriptions") or ["task_overdue", "budget_alert", "ticket_sla"])
    q = db.query(SlackConfig).filter(SlackConfig.platform == platform)
    if organization_id:
        q = q.filter(SlackConfig.organization_id == organization_id)
    else:
        # Sin organización sólo se puede tocar la config que tampoco la tiene, para
        # no pisar la de un tenant concreto.
        q = q.filter(SlackConfig.organization_id.is_(None))
    existing = q.first()
    # D-16: los secretos van a la credencial cifrada de la empresa (cifrado, rotación y
    # auditoría comunes; la URL pasa el guardia SSRF al guardarse). Sin el campo en el
    # formulario se conserva el guardado (la pantalla nunca lo recibe de vuelta).
    _guardar_secretos(db, platform, payload_dict, organization_id, actor_id)
    if existing:
        existing.workspace_name = payload_dict.get("workspace_name")
        existing.default_channel = payload_dict.get("default_channel") or settings.SLACK_CANAL_POR_DEFECTO
        existing.subscriptions = subs
        existing.is_active = True
        db.commit()
        return {"ok": True, "id": existing.id, "updated": True}
    config = SlackConfig(
        platform=platform,
        organization_id=organization_id,
        workspace_name=payload_dict.get("workspace_name"),
        default_channel=payload_dict.get("default_channel") or settings.SLACK_CANAL_POR_DEFECTO,
        subscriptions=subs,
    )
    db.add(config); db.commit()
    return {"ok": True, "id": config.id, "updated": False}


def test_slack_config(config_id: str, message: str, channel: str, db: Session) -> dict:
    config = db.query(SlackConfig).filter(SlackConfig.id == config_id).first()
    if not config:
        raise ValueError("not_found")
    sent, error = _enviar(config, message, channel)
    log = SlackNotificationLog(
        config_id=config.id,
        channel=channel,
        event_type="test",
        message=message,
        status="sent" if sent else "failed",
        error=error,
    )
    db.add(log)
    if sent:
        config.last_ping_at = datetime.now(timezone.utc)
    db.commit()
    return {"ok": sent, "error": error, "platform": config.platform}


def notify_slack(event_type: str, message: str, channel: Optional[str], source_id: Optional[str], db: Session) -> dict:
    config = db.query(SlackConfig).filter(SlackConfig.is_active == True).first()
    if not config:
        raise ErrorConCodigo("integracion_no_configurada", detail="No hay integración Slack/Teams activa", nombre="Slack/Teams")
    subs = json.loads(config.subscriptions or "[]")
    if event_type not in subs and event_type != "manual":
        return {"ok": True, "skipped": True, "reason": f"Event '{event_type}' not subscribed"}
    sent, error = _enviar(config, message, channel or config.default_channel)
    db.add(SlackNotificationLog(
        config_id=config.id, channel=channel or config.default_channel,
        event_type=event_type, message=message[:500],
        status="sent" if sent else "failed", error=error, source_id=source_id,
    ))
    db.commit()
    return {"ok": sent, "error": error}

