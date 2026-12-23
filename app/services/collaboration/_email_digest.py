"""Daily / weekly email digest of collaboration notifications.

Reglas:
  - Por usuario, según `collaboration_notification_rules.email_digest`:
      off    → no enviamos
      daily  → resumen diario (cada 24h)
      weekly → resumen semanal (cada 168h)
  - Por defecto (sin regla) = weekly
  - Sólo notificaciones no leídas
  - Se marca `delivered_email=True` para no repetir

Llamado por scheduler externo o manualmente vía endpoint admin
`POST /collaboration/admin/email-digest/run` (incluye dry-run).
"""
from __future__ import annotations

import logging
from datetime import timedelta
from app.core.timeutil import utcnow
from typing import Optional

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.constantes import NOMBRE_DEL_PRODUCTO
from app.services.settings_service import outbound_http_timeout
from app.core.comprobacion_de_produccion import url_publica_de_la_app
from app.models.collaboration import CollaborationNotification, CollaborationNotificationRule
from app.models.user import User
from app.services.textos_de_salida import texto

logger = logging.getLogger(__name__)


def _send(to_email: str, subject: str, html: str, db: Optional[Session] = None,
          org_id: Optional[str] = None) -> bool:
    """Por el emisor comun (auditoria 2026-11, hallazgo 20), con el SMTP de la empresa de la persona y el de
    la plataforma de respaldo (PENDIENTE 55 [A2]: antes siempre el global del `.env`)."""
    if not to_email:
        return False
    # import tardío: los tests sustituyen `enviar_correo`
    from app.services.notification_service import ServidorSmtp, enviar_correo
    timeout = outbound_http_timeout(default=30.0)
    servidor = (ServidorSmtp.de_organizacion(db, org_id, timeout=timeout) if db is not None
                else ServidorSmtp.del_entorno(timeout=timeout))
    if not servidor.configurado:
        return False
    return enviar_correo(
        to_email, subject, html, servidor=servidor,
        remitente=servidor.remitente or settings.SMTP_FROM or settings.NOTIFICATION_EMAIL_FROM,
    ).enviado


def _render(notifs, user_name: str, idioma: Optional[str] = None) -> str:
    """30-11-2026: en el idioma de quien lo recibe (`idioma`), del catálogo `chat.resumen.*`."""
    lines = []
    lines.append(f"<p>{texto('chat.resumen.saludo', idioma, nombre=user_name or '')}</p>")
    lines.append(f"<p>{texto('chat.resumen.sin_leer', idioma, n=len(notifs), producto=NOMBRE_DEL_PRODUCTO)}</p>")
    lines.append("<ul>")
    for n in notifs[:50]:
        title = (n.title or texto("chat.resumen.notificacion", idioma)).replace("<", "&lt;")
        body = (n.body or "")[:160].replace("<", "&lt;")
        lines.append(f"<li><b>{title}</b><br><span style='color:#666'>{body}</span></li>")
    lines.append("</ul>")
    base_url = url_publica_de_la_app()  # APP_PUBLIC_URL o FRONTEND_URL (19-11-2026)
    lines.append(f"<p><a href='{base_url}/chat'>{texto('chat.resumen.abrir', idioma)}</a></p>")
    lines.append(f"<p style='color:#999;font-size:12px'>{texto('chat.resumen.configura', idioma)}</p>")
    return "\n".join(lines)


def run(db: Session, *, dry_run: bool = False, frequency: Optional[str] = None) -> dict:
    """Ejecuta el digest. `frequency` = 'daily'|'weekly'|None (todas)."""

    now = utcnow()
    cutoff_daily = now - timedelta(days=1)
    cutoff_weekly = now - timedelta(weeks=1)
    sent = 0
    skipped = 0
    candidates: dict[str, str] = {}

    # Determine frequencies per user via rules (global scope row)
    rules = {
        r.user_id: r.email_digest
        for r in db.query(CollaborationNotificationRule).filter(
            CollaborationNotificationRule.scope == "global"
        ).all()
    }

    # User base: any user with unread notifs
    user_ids = {
        r[0]
        for r in db.query(CollaborationNotification.user_id).filter(
            CollaborationNotification.user_id.isnot(None),
            CollaborationNotification.is_read == False,
            CollaborationNotification.delivered_email == False,
        ).distinct().all()
    }

    for uid in user_ids:
        freq = rules.get(uid, "weekly")
        if freq == "off":
            skipped += 1
            continue
        if frequency and frequency != freq:
            continue
        cutoff = cutoff_daily if freq == "daily" else cutoff_weekly
        notifs = db.query(CollaborationNotification).filter(
            CollaborationNotification.user_id == uid,
            CollaborationNotification.is_read == False,
            CollaborationNotification.delivered_email == False,
            CollaborationNotification.created_at >= cutoff,
        ).order_by(CollaborationNotification.created_at.desc()).limit(100).all()
        if not notifs:
            continue
        u = db.query(User).filter(User.id == uid).first()
        if not u or not u.email:
            continue
        # import tardío: los tests sustituyen `idioma_de_salida`
        from app.services.formato_regional import idioma_de_salida
        idioma = idioma_de_salida(db, user_id=u.id)
        html = _render(notifs, u.full_name or u.username or "", idioma)
        subject = texto("chat.resumen.asunto", idioma, producto=NOMBRE_DEL_PRODUCTO, n=len(notifs),
                        frecuencia=texto(f"chat.resumen.frecuencia.{freq}", idioma))
        candidates[u.email] = html
        if dry_run:
            sent += 1
            continue
        if _send(u.email, subject, html, db, u.organization_id):
            for n in notifs:
                n.delivered_email = True
            db.commit()
            sent += 1
        else:
            skipped += 1

    return {"sent": sent, "skipped": skipped, "dry_run": dry_run, "candidates": list(candidates.keys())}
