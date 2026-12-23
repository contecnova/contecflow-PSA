"""Plantillas de correo del sistema, render, envio y registro de envios.

Parte de `app.services.cab_service` (auditoria 2026-11, #24): se partio por responsabilidad
sin cambiar el codigo. El paquete reexporta todos los nombres.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy.orm import Session, joinedload
from app.models.cab import EmailTemplate
from app.models.cab import EmailLog

from app.services.cab_service._comun import logger
from app.core.codigos_de_error import error
from app.core.constantes import NOMBRE_DEL_PRODUCTO
from app.services.audit import audit_log
from app.services.textos_de_salida import texto as _texto_de_salida
from app.services.textos_de_salida import texto


# ─── Email helpers ────────────────────────────────────────────────────────────

#: «[Contecflow]» al principio del asunto de los correos del sistema.
_PREFIJO_DE_ASUNTO = f"[{NOMBRE_DEL_PRODUCTO}]"

#: 23-11-2026: `name` y `subject` de las plantillas de serie son claves de `textos_de_salida`
#: (`plantilla_correo.<id>.nombre|asunto`); `plantillas_de_serie(idioma)` las devuelve ya escritas
#: y `subject_prefijo` pone «[Producto]» delante. Antes eran castellano fijo.
SYSTEM_EMAIL_TEMPLATES = [
    {
        "id": "tpl_task_overdue",
        "name": "plantilla_correo.tpl_task_overdue.nombre",
        "subject": "plantilla_correo.tpl_task_overdue.asunto",
        "subject_prefijo": True,
        "category": "automation",
        "variables": ["task_title", "project_name", "assignee_name", "due_date"],
        "is_system": True,
    },
    {
        "id": "tpl_budget_alert",
        "name": "plantilla_correo.tpl_budget_alert.nombre",
        "subject": "plantilla_correo.tpl_budget_alert.asunto",
        "subject_prefijo": True,
        "category": "alert",
        "variables": ["project_name", "budget_total", "budget_used", "pct_used"],
        "is_system": True,
    },
    {
        "id": "tpl_invoice_sent",
        "name": "plantilla_correo.tpl_invoice_sent.nombre",
        "subject": "plantilla_correo.tpl_invoice_sent.asunto",
        "category": "invoice",
        "variables": ["invoice_number", "client_name", "amount", "due_date"],
        "is_system": True,
    },
    {
        "id": "tpl_sla_breach",
        "name": "plantilla_correo.tpl_sla_breach.nombre",
        "subject": "plantilla_correo.tpl_sla_breach.asunto",
        "subject_prefijo": True,
        "category": "alert",
        "variables": ["ticket_number", "ticket_title", "assignee_name", "sla_due"],
        "is_system": True,
    },
    {
        "id": "tpl_new_ticket",
        "name": "plantilla_correo.tpl_new_ticket.nombre",
        "subject": "plantilla_correo.tpl_new_ticket.asunto",
        "category": "automation",
        "variables": ["ticket_number", "ticket_title", "priority", "requester"],
        "is_system": True,
    },
    {
        "id": "tpl_report_ready",
        "name": "plantilla_correo.tpl_report_ready.nombre",
        "subject": "plantilla_correo.tpl_report_ready.asunto",
        "subject_prefijo": True,
        "category": "report",
        "variables": ["report_name", "generated_at", "period"],
        "is_system": True,
    },
]


def render_template(template_str: str, variables: dict) -> str:
    """Simple {{variable}} substitution — no Jinja2 required."""
    for key, value in (variables or {}).items():
        template_str = template_str.replace(f"{{{{{key}}}}}", str(value))
    return template_str


ESTADO_ENVIADO, ESTADO_FALLIDO, ESTADO_SIMULADO = "sent", "failed", "simulated"


def send_email_smtp(to: list, subject: str, body_html: str, cc: list = None, db: Optional[Session] = None,
                    org_id: Optional[str] = None) -> str:
    """Envia el correo por el emisor comun (`notification_service.enviar_correo`).

    Con el SMTP de la empresa y el de la plataforma de respaldo (PENDIENTE 55 [A2]: antes siempre el global).
    Devuelve el estado: `sent`, `failed` o `simulated`. Sin servidor no envia nada y lo dice (`simulated`):
    antes devolvia True y el registro quedaba como «enviado» (PENDIENTE 55 [A3]). Auditoria 2026-11
    (hallazgo 20): ya no abre SMTP aqui. Sin los destinatarios ni el asunto en el log (datos personales).
    """
    # import tardío: los tests sustituyen `enviar_correo`
    from app.services.notification_service import ServidorSmtp, enviar_correo
    servidor = ServidorSmtp.de_organizacion(db, org_id) if db is not None else ServidorSmtp.del_entorno()
    if not (servidor.host and servidor.user):
        logger.warning("[EMAIL SIMULATED] %d destinatarios (SMTP sin configurar)", len(to or []))
        return ESTADO_SIMULADO
    resultado = enviar_correo(to, subject, body_html, cc=cc or None,
                              remitente=servidor.remitente or servidor.user, servidor=servidor)
    if not resultado.enviado:
        logger.error("SMTP error sending email: %s", resultado.error)
    return ESTADO_ENVIADO if resultado.enviado else ESTADO_FALLIDO


# ─── Email templates + send ───────────────────────────────────────────────────

def _idioma_de_la_sesion(db: Session) -> str:
    # import tardío: los tests sustituyen `idioma_de_salida`
    from app.services.formato_regional import idioma_de_salida
    return idioma_de_salida(db, org_id=(db.info or {}).get("organization_id"))


def plantillas_de_serie(idioma: Optional[str] = None) -> list:
    """Las plantillas de serie con nombre y asunto en `idioma`."""
    salida = []
    for t in SYSTEM_EMAIL_TEMPLATES:
        c = {k: v for k, v in t.items() if k != "subject_prefijo"}
        c["name"] = texto(t["name"], idioma)
        asunto = texto(t["subject"], idioma)
        c["subject"] = f"{_PREFIJO_DE_ASUNTO} {asunto}" if t.get("subject_prefijo") else asunto
        salida.append(c)
    return salida


def list_email_templates(db: Session) -> dict:
    custom = db.query(EmailTemplate).options(joinedload(EmailTemplate.creator)).all()
    return {
        "system": plantillas_de_serie(_idioma_de_la_sesion(db)),
        "custom": [{
            "id": t.id, "name": t.name, "subject": t.subject,
            "category": t.category, "body_html": t.body_html, "body_text": t.body_text,
            "variables": json.loads(t.variables) if t.variables else [],
            "is_system": False,
            "created_by": t.creator.full_name if t.creator else None,
        } for t in custom],
    }


def _plantilla_propia(db: Session, template_id: str) -> EmailTemplate:
    t = db.query(EmailTemplate).filter(EmailTemplate.id == template_id).first()
    if not t:
        raise error(404, "no_encontrado", que="plantilla")
    return t


def update_email_template(db: Session, template_id: str, cambios: dict, user) -> dict:
    """Cambia una plantilla propia (PENDIENTE 88). Las de serie no están en la base y no se tocan."""
    t = _plantilla_propia(db, template_id)
    if "variables" in cambios:
        cambios["variables"] = json.dumps(cambios["variables"]) if cambios["variables"] else None
    antes = {k: getattr(t, k) for k in cambios}
    for campo, valor in cambios.items():
        setattr(t, campo, valor)
    audit_log(db, user, "UPDATE", "email_templates", t.id, t.name, old_values=antes, new_values=cambios)
    db.commit()
    return {"ok": True, "id": t.id}


def delete_email_template(db: Session, template_id: str, user) -> dict:
    t = _plantilla_propia(db, template_id)
    # El historial de envíos se queda: solo deja de apuntar a la plantilla.
    db.query(EmailLog).filter(EmailLog.template_id == t.id).update({"template_id": None}, synchronize_session=False)
    audit_log(db, user, "DELETE", "email_templates", t.id, t.name, old_values={"subject": t.subject, "category": t.category})
    db.delete(t)
    db.commit()
    return {"ok": True}


def create_email_template(payload, current_user_id: str, db: Session) -> dict:
    t = EmailTemplate(
        name=payload.name, subject=payload.subject,
        body_html=payload.body_html, body_text=payload.body_text,
        category=payload.category,
        variables=json.dumps(payload.variables) if payload.variables else None,
        created_by=current_user_id,
    )
    db.add(t); db.commit()
    return {"ok": True, "id": t.id}


def _resolve_email_template(db: Session, template_id: Optional[str], variables: dict,
                             default_subject: str, default_body: str) -> tuple:
    """Resolve template_id to (subject, body_html) using custom DB tpl or system tpl."""
    subject = default_subject
    body_html = default_body
    if not template_id:
        return subject, body_html
    custom_tpl = db.query(EmailTemplate).filter(EmailTemplate.id == template_id).first()
    if custom_tpl:
        subject = render_template(custom_tpl.subject, variables or {})
        body_html = render_template(custom_tpl.body_html, variables or {})
        return subject, body_html
    sys_tpl = next((t for t in plantillas_de_serie(_idioma_de_la_sesion(db)) if t["id"] == template_id), None)
    if sys_tpl:
        subject = render_template(sys_tpl["subject"], variables or {})
        body_html = f"<p>{subject}</p>"
    return subject, body_html


def send_email_action(payload, db: Session) -> dict:
    subject, body_html = _resolve_email_template(
        db, payload.template_id, payload.variables or {},
        payload.subject or _texto_de_salida("correo.notificacion_asunto", _idioma_de_la_sesion(db), producto=NOMBRE_DEL_PRODUCTO),
        payload.body_html or "<p>" + _texto_de_salida("correo.notificacion_cuerpo", _idioma_de_la_sesion(db),
                                                      producto=NOMBRE_DEL_PRODUCTO) + "</p>",
    )
    template_id_ref = payload.template_id

    estado = send_email_smtp(payload.to, subject, body_html, payload.cc, db=db,
                             org_id=(db.info or {}).get("organization_id"))
    sent = estado == ESTADO_ENVIADO

    resolved_template_id = template_id_ref if db.query(EmailTemplate).filter(
        EmailTemplate.id == template_id_ref
    ).first() else None

    for addr in payload.to:
        log = EmailLog(
            to_address=addr,
            cc_addresses=json.dumps(payload.cc) if payload.cc else None,
            subject=subject[:500],
            template_id=resolved_template_id,
            body_preview=body_html[:500],
            status=estado,
            sent_at=datetime.now(timezone.utc) if sent else None,
            source=payload.source,
            source_id=payload.source_id,
        )
        db.add(log)
    db.commit()
    return {"ok": True, "sent": sent, "simulated": estado == ESTADO_SIMULADO, "status": estado,
            "to": payload.to, "subject": subject}


def get_email_logs(limit: int, status: Optional[str], db: Session) -> list:
    q = db.query(EmailLog).order_by(EmailLog.created_at.desc())
    if status:
        q = q.filter(EmailLog.status == status)
    logs = q.limit(limit).all()
    return [{
        "id": l.id, "to": l.to_address, "subject": l.subject,
        "cc": json.loads(l.cc_addresses) if l.cc_addresses else [], "body_preview": l.body_preview,
        "status": l.status, "source": l.source,
        "sent_at": str(l.sent_at)[:16] if l.sent_at else None,
        "created_at": str(l.created_at)[:16] if l.created_at else None,
    } for l in logs]
