"""Multi-channel Service — Unified inbound/outbound message routing.

Routes inbound messages from any supported channel (email, SMS, web) to ticket
creation or updates, and dispatches outbound notifications via the requester's
preferred channel.

Supported channels:
  - email   — via inbound_email_service + notification_service (SMTP)
  - sms     — via sms_service (Twilio)
  - web     — native portal (no routing needed)

Configuration stored in AppSetting JSON blob key: sd.multichannel.config
"""
from __future__ import annotations

import json
import logging
from typing import Optional

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.settings import AppSetting
from app.services.notification_service import NotificationService
from app.services.service_desk.sms_service import (
    build_sms_ticket_notification,
    send_sms,
)
from app.core.constantes import NOMBRE_DEL_PRODUCTO
from app.services.textos_de_salida import texto
from app.models.client_portal import ClientUser
from app.models.service_desk import Ticket
from app.models.user import User
from app.services.git_service import unica_empresa
from app.services.service_desk.inbound_email_service import process_inbound_email
from app.services.service_desk.sms_service import organizacion_del_numero_de_twilio
from app.services.service_desk.ticket_events import como_organizacion
from app.services.traduccion.salida import idioma_del_cliente

logger = logging.getLogger(__name__)

_CONFIG_KEY = "sd.multichannel.config"


# ── AppSetting helpers ────────────────────────────────────────────────────────

def _idioma_del_ticket(db, ticket) -> str:
    """Idioma del solicitante (o del ticket / la empresa) para lo que se le manda (30-11-2026)."""
    # import tardío: los tests sustituyen `idioma_de_salida`
    from app.services.formato_regional import idioma_de_salida
    try:
        cliente = idioma_del_cliente(db, ticket=ticket)[0]
    except Exception:
        logger.debug("_idioma_del_ticket: idioma del cliente no legible", exc_info=True)
        cliente = None
    return idioma_de_salida(db, org_id=getattr(ticket, "organization_id", None),
                            preferido=cliente or getattr(ticket, "language", None))


def get_multichannel_config(db: Session, org_id: Optional[str]) -> dict:
    row = (
        db.query(AppSetting)
        .filter(AppSetting.key == _CONFIG_KEY, AppSetting.organization_id == org_id)
        .first()
    )
    if not row or not row.value:
        return _default_config()
    try:
        return json.loads(row.value)
    except Exception:
        logger.debug("get_multichannel_config: excepcion ignorada", exc_info=True)
        return _default_config()


def save_multichannel_config(db: Session, org_id: Optional[str], config: dict) -> dict:
    row = (
        db.query(AppSetting)
        .filter(AppSetting.key == _CONFIG_KEY, AppSetting.organization_id == org_id)
        .first()
    )
    payload = json.dumps(config, ensure_ascii=False)
    if not row:
        row = AppSetting(
            key=_CONFIG_KEY,
            organization_id=org_id,
            value=payload,
            description="Multi-channel portal configuration",
        )
        db.add(row)
    else:
        row.value = payload
    db.commit()
    return config


def _default_config() -> dict:
    return {
        "email": {"enabled": True, "inbound_secret": "", "auto_create_tickets": True},
        "sms": {"enabled": False, "inbound_webhook_enabled": False, "auto_create_tickets": True},
        "web": {"enabled": True},
        "default_notification_channel": "email",
    }


# ── Inbound SMS → ticket ──────────────────────────────────────────────────────

def _organizacion_por_numero(db: Session, to_phone: Optional[str]) -> Optional[str]:
    """La organizacion cuyo numero de Twilio recibio el SMS.

    Segunda auditoria 2026-11 (#19): la misma resolucion que la voz
    (`TWILIO_PHONE_NUMBERS` o `twilio.from_number`); un numero declarado por
    dos organizaciones ya no se asigna a la primera que devuelva la consulta.
    """

    return organizacion_del_numero_de_twilio(db, to_phone)


def process_inbound_sms(db: Session, from_phone: str, body: str, to_phone: Optional[str] = None) -> dict:
    """Un SMS entrante abre un ticket, con las mismas reglas que el resto de canales.

    Auditoria 2026-11: el ticket se montaba a mano (`SMS-xxxx` fuera de la
    numeracion, el primer administrador como agente, sin organizacion). Ahora
    la organizacion sale del numero que lo recibio y quien escribe se reconoce
    por su telefono si es contacto del portal o usuario.
    """
    # import tardío: los tests sustituyen `build_channel_ticket`
    from app.services.service_desk.ticket_creation_service import build_channel_ticket

    org_id = _organizacion_por_numero(db, to_phone)
    if org_id is None:
        # Revision multitenant 2026-11b: sin empresa la sesion queda sin filtro y
        # el telefono se buscaba entre los contactos y usuarios de TODAS: el
        # ticket quedaba enlazado al contacto (y al SLA) de otra empresa. Con una
        # sola empresa activa, es esa; si no, el remitente queda sin identificar.
        org_id = unica_empresa(db)
    if org_id is None:
        # 24-11-2026 (migración 208, `organization_id` obligatorio): sin empresa
        # del número receptor y con varias empresas no se abre nada (el ticket
        # sin empresa no lo veía nadie y ahora cortaría el guardado). Twilio
        # recibe 200: reintentar no lo arreglaría. Sin teléfonos en el log (RGPD).
        logger.warning("SMS entrante sin empresa del número receptor: ignorado")
        return {"ticket_id": None, "ticket_number": None, "source": "sms", "ignored": True,
                "reason": texto("sd.sin_empresa_destinataria")}
    with como_organizacion(db, org_id):
        cliente = usuario = None
        if org_id is not None:
            cliente = db.query(ClientUser).filter(ClientUser.phone == from_phone,
                                                  ClientUser.is_active == True).first()
            usuario = None if cliente else db.query(User).filter(
                User.phone == from_phone, User.is_active == True).first()
        nombre = (cliente.full_name if cliente else usuario.full_name if usuario else from_phone)
        ticket = build_channel_ticket(
            db, org_id=org_id, titulo=body.strip()[:100] or "(SMS sin cuerpo)",
            descripcion=f"SMS de {nombre} ({from_phone}):\n\n{body[:2000]}", source="sms",
            requester_user=usuario, requester_client=cliente, requester_name=nombre,
            requester_email=cliente.email if cliente else (usuario.email if usuario else None),
            requester_phone=from_phone,
        )


    # Confirm receipt via SMS
    try:
        send_sms(
            from_phone,
            f"[{NOMBRE_DEL_PRODUCTO}] Ticket {ticket.number} creado. Seguimiento: "
            f"{settings.FRONTEND_URL.rstrip('/')}/portal?ticket={ticket.id}",
            db=db, org_id=org_id,
        )
    except Exception as exc:
        logger.warning("Could not send SMS confirmation to %s: %s", from_phone, exc)

    return {
        "ticket_id": ticket.id,
        "ticket_number": ticket.number,
        "source": "sms",
        "from_phone": from_phone,
    }


# ── Lo que confirman los webhooks de entrada ─────────────────────────────────

def procesar_sms_entrante(db: Session, from_phone: str, body: str, to_phone: Optional[str] = None) -> dict:
    """`process_inbound_sms` y confirma (webhook de Twilio)."""
    result = process_inbound_sms(db, from_phone=from_phone, body=body, to_phone=to_phone)
    db.commit()
    return result


def procesar_correo_entrante(db: Session, payload: dict, provided_secret: Optional[str]):
    """`process_inbound_email` y confirma (webhook de correo entrante)."""

    r = process_inbound_email(db, payload, provided_secret=provided_secret)
    db.commit()
    return r


# ── Outbound notification routing ────────────────────────────────────────────

def notify_requester(
    db: Session,
    ticket_id: str,
    message: str,
    channels: Optional[list[str]] = None,
) -> dict:
    """Send a notification to the ticket requester via their preferred channel(s).

    Args:
        ticket_id: ID of the ticket to notify about.
        message:   Notification body.
        channels:  List of channels to use. If None, uses ticket source channel.

    Returns:
        Dict with per-channel send status.
    """

    ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
    if not ticket:
        return {"error": "Ticket not found"}

    # Determine channels
    if channels is None:
        source = getattr(ticket, "source", "web") or "web"
        channels = [source] if source in ("email", "sms") else ["email"]

    results: dict[str, bool] = {}

    for channel in channels:
        try:
            if channel == "email" and getattr(ticket, "requester_email", None):
                # 18-11-2026: el asunto en el idioma del cliente (o el del ticket / la empresa).
                from app.services.formato_regional import idioma_de_salida
                from app.services.textos_de_salida import texto
                from app.services.traduccion.salida import idioma_del_cliente
                try:
                    _cliente = idioma_del_cliente(db, ticket=ticket)[0]
                except Exception:
                    logger.debug("notify_requester: excepcion ignorada", exc_info=True)
                    _cliente = None
                _idioma = idioma_de_salida(db, org_id=getattr(ticket, "organization_id", None),
                                           preferido=_cliente or getattr(ticket, "language", None))
                ok = NotificationService.send_email(
                    to=ticket.requester_email,
                    subject=texto("ticket.actualizacion.asunto", _idioma, numero=ticket.number),
                    html_body=f"<p>{message}</p>",
                )
                results["email"] = ok
            elif channel == "sms":
                phone = getattr(ticket, "requester_phone", None)
                if phone:
                    sms_body = build_sms_ticket_notification(
                        ticket_number=ticket.number,
                        title=ticket.title or "",
                        status=str(getattr(ticket.status, "value", ticket.status)),
                        idioma=_idioma_del_ticket(db, ticket),
                    )
                    ok = send_sms(phone, sms_body, db=db, org_id=getattr(ticket, "organization_id", None))
                    results["sms"] = ok
                else:
                    results["sms"] = False
            else:
                results[channel] = False
        except Exception as exc:
            logger.warning("Notification via %s failed for ticket %s: %s", channel, ticket_id, exc)
            results[channel] = False

    return {"ticket_id": ticket_id, "notifications_sent": results}


def get_channel_status(db: Session, org_id: Optional[str]) -> list[dict]:
    """Return status of each configured notification channel."""
    # import tardío: los tests sustituyen `_get_twilio_config`
    from app.services.service_desk.sms_service import _get_twilio_config
    config = get_multichannel_config(db, org_id)

    from app.core.config import settings

    channels = [
        {
            "channel": "email",
            "enabled": config.get("email", {}).get("enabled", True),
            "configured": bool(getattr(settings, "SMTP_HOST", None)),
            "inbound": config.get("email", {}).get("auto_create_tickets", False),
        },
        {
            "channel": "sms",
            "enabled": config.get("sms", {}).get("enabled", False),
            # PENDIENTE 55 [A2]: la credencial de la empresa (o la de la plataforma), no solo el `.env`.
            "configured": all(_get_twilio_config(db, org_id)),
            "inbound": config.get("sms", {}).get("inbound_webhook_enabled", False),
        },
        {
            "channel": "web",
            "enabled": config.get("web", {}).get("enabled", True),
            "configured": True,
            "inbound": True,
        },
    ]
    return channels
