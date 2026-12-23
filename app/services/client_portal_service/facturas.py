"""Facturas del cliente y enlaces publicos de estado del proyecto.

Parte de `app.services.client_portal_service` (auditoria 2026-11, #24): se partio por responsabilidad
sin cambiar el codigo. El paquete reexporta todos los nombres.
"""
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy.orm import Session
from app.core import dinero
from app.models.billing_reports import Invoice
from app.models.billing_reports import InvoiceStatus
from app.models.client_portal import ClientMessage
from app.models.financial import ProjectMilestone
from app.models.project import Project as ProjectModel
from app.models.resources import Deliverable

from app.services.client_portal_service.autenticacion import (
    PORTAL_SHARE_LINK_EXPIRE_HOURS,
    create_portal_share_token,
    decode_portal_share_claims,
)
from app.core.codigos_de_error import ErrorConCodigo
from app.db.session import exigir_organizacion_activa, publicar_empresa
from app.models.cierres_multitenant import EnlaceDeEstadoDeProyecto
from app.models.user import User
from app.services.textos_de_salida import texto
from datetime import timedelta


# ── Invoices ──────────────────────────────────────────────────────────────────

# Revisión 2026-11. Medido antes: el portal enseñaba también los borradores
# (internos hasta emitirse) sin mirar `can_view_budget`, y aprobar un borrador
# desde el portal lo marcaba como enviado. Ahora el cliente sólo ve y decide
# sobre facturas emitidas, y sólo con ese permiso; su decisión no cambia el
# estado de la factura, queda en `client_approval_status` y en las notas.
_FACTURAS_DEL_CLIENTE = (InvoiceStatus.sent, InvoiceStatus.overdue, InvoiceStatus.paid)


def list_client_invoices(status: Optional[str], current_client, db: Session) -> list:

    accessible = current_client.get_project_ids()
    if not accessible or not current_client.can_view_budget:
        return []
    q = db.query(Invoice).filter(Invoice.project_id.in_(accessible), Invoice.status.in_(_FACTURAS_DEL_CLIENTE))
    if status:
        q = q.filter(Invoice.status == status)
    invoices = q.order_by(Invoice.issue_date.desc()).limit(200).all()
    return [{
        "id": i.id, "number": i.number, "project_id": i.project_id,
        "client_name": i.client_name, "status": i.status.value if hasattr(i.status, "value") else str(i.status),
        "subtotal": dinero.a_float(i.subtotal), "tax_amount": dinero.a_float(i.tax_amount),
        "total": dinero.a_float(i.total),   # PENDIENTE 105: Decimal → número JSON
        "currency": i.currency,
        "issue_date": str(i.issue_date) if i.issue_date else None,
        "due_date": str(i.due_date) if i.due_date else None,
        "paid_date": str(i.paid_date) if i.paid_date else None,
        "notes": i.notes,
        # Auditoria 2026-11: la pantalla mostraba Aprobar/Rechazar solo con este
        # campo en «pending», y no existia: los botones no salian nunca.
        "client_approval_status": i.client_approval_status or (
            "pending" if getattr(i.status, "value", i.status) in ("sent", "overdue") and (i.total or 0) >= 0 else None),
    } for i in invoices]


def approve_client_invoice(invoice_id: str, approved: bool, reason: str, current_client, db: Session) -> dict:

    accessible = current_client.get_project_ids()
    if not accessible:
        raise ErrorConCodigo("sin_proyectos")
    inv = db.query(Invoice).filter(
        Invoice.id == invoice_id,
        Invoice.project_id.in_(accessible),
        Invoice.status.in_((InvoiceStatus.sent, InvoiceStatus.overdue)),
    ).first()
    if not inv or not current_client.can_view_budget or (inv.total or 0) < 0:   # una rectificativa no se decide
        raise ErrorConCodigo("factura_no_encontrada")

    action = "APROBADA" if approved else "RECHAZADA"
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")
    note_line = f"[{stamp}] Cliente {current_client.full_name} ({current_client.email}) {action}."
    if reason:
        note_line += f" Motivo: {reason}"

    existing = (inv.internal_notes or "").strip()
    inv.internal_notes = f"{existing}\n{note_line}".strip() if existing else note_line
    inv.client_approval_status = "approved" if approved else "rejected"

    # 18-11-2026: el asunto lo lee el equipo: en el idioma de la empresa.
    # import tardío: los tests sustituyen `idioma_de_salida`
    from app.services.formato_regional import idioma_de_salida
    _idioma = idioma_de_salida(db, org_id=getattr(inv, "organization_id", None))
    db.add(ClientMessage(
        project_id=inv.project_id,
        subject=texto("portal.factura_decidida.asunto", _idioma, numero=inv.number,
                      decision=texto("portal.factura.aprobada" if approved else "portal.factura.rechazada",
                                     _idioma)),
        body=note_line,
        sender_client_id=current_client.id,
        is_read_by_team=False,
        is_read_by_client=True,
    ))
    db.commit()
    return {
        "ok": True, "invoice_id": inv.id, "approved": approved,
        "status": inv.status.value if hasattr(inv.status, "value") else str(inv.status),
    }


# ── Share links ───────────────────────────────────────────────────────────────

# 29-11-2026 (multitenant §6.4): cada enlace tiene su fila (`enlaces_de_estado_de_proyecto`,
# id = `jti` del token). Antes era un JWT sin estado de 72 h: un enlace filtrado no se
# podía cortar sin rotar la clave de todos los clientes. Ahora se listan los activos,
# se revoca uno solo y el alta y la revocación quedan en la auditoría.

def _aware(d):
    return d.replace(tzinfo=timezone.utc) if d is not None and d.tzinfo is None else d


def create_public_share_link(project_id: str, db: Session, user=None) -> dict:
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log

    project = db.query(ProjectModel).filter(ProjectModel.id == project_id).first()
    if not project:
        raise ErrorConCodigo("proyecto_no_encontrado")
    caduca = datetime.now(timezone.utc) + timedelta(hours=PORTAL_SHARE_LINK_EXPIRE_HOURS)
    enlace = EnlaceDeEstadoDeProyecto(organization_id=project.organization_id, project_id=project.id,
                                      created_by=getattr(user, "id", None), expires_at=caduca)
    db.add(enlace)
    db.flush()
    token = create_portal_share_token(project_id, jti=enlace.id, expire=caduca)
    audit_log(db, user, "PORTAL_SHARE_CREATED", "portal_share", enlace.id, project.code,
              new_values={"project_id": project.id, "expires_at": caduca.isoformat()})
    db.commit()
    return {
        "ok": True, "id": enlace.id, "token": token,
        "url": f"/portal/view/{token}",
        "expires_in_hours": PORTAL_SHARE_LINK_EXPIRE_HOURS,
        "expires_at": caduca.isoformat(),
    }


def _nombres_de_personas(db: Session, ids: set) -> dict:
    return dict(db.query(User.id, User.full_name).filter(User.id.in_(ids)).all()) if ids else {}


def list_public_share_links(db: Session, project_id: Optional[str] = None, incluir_inactivos: bool = False) -> list:
    """Los enlaces de la empresa de la sesión (por defecto, solo los vigentes)."""
    q = db.query(EnlaceDeEstadoDeProyecto)
    if project_id:
        q = q.filter(EnlaceDeEstadoDeProyecto.project_id == project_id)
    ahora = datetime.now(timezone.utc)
    salida = []
    enlaces = q.order_by(EnlaceDeEstadoDeProyecto.created_at.desc()).limit(500).all()
    nombres = _nombres_de_personas(db, {p for e in enlaces for p in (e.created_by, e.revoked_by) if p})
    for e in enlaces:
        vigente = e.revoked_at is None and _aware(e.expires_at) > ahora
        if vigente or incluir_inactivos:
            salida.append({"id": e.id, "project_id": e.project_id, "created_by": e.created_by,
                           "created_by_name": nombres.get(e.created_by), "revoked_by_name": nombres.get(e.revoked_by),
                           "created_at": e.created_at, "expires_at": e.expires_at,
                           "revoked_at": e.revoked_at, "revoked_by": e.revoked_by, "active": vigente})
    return salida


def revoke_public_share_link(db: Session, user, enlace_id: str) -> dict:
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    enlace = db.query(EnlaceDeEstadoDeProyecto).filter(EnlaceDeEstadoDeProyecto.id == enlace_id).first()
    if enlace is None:
        raise ErrorConCodigo("enlace_no_encontrado")
    if enlace.revoked_at is None:
        enlace.revoked_at, enlace.revoked_by = datetime.now(timezone.utc), getattr(user, "id", None)
        audit_log(db, user, "PORTAL_SHARE_REVOKED", "portal_share", enlace.id, enlace.project_id,
                  new_values={"project_id": enlace.project_id})
        db.commit()
    return {"ok": True, "id": enlace.id, "revoked_at": enlace.revoked_at}


def view_public_project_status(token: str, db: Session) -> dict:

    claims = decode_portal_share_claims(token)
    project_id = (claims or {}).get("project_id")
    if not project_id or not claims.get("jti"):
        raise ErrorConCodigo("enlace_invalido")
    # Sesión de sistema (ruta anónima): la fila se lee por su id y dice la empresa.
    enlace = db.get(EnlaceDeEstadoDeProyecto, claims["jti"])
    if (enlace is None or enlace.revoked_at is not None or enlace.project_id != project_id
            or _aware(enlace.expires_at) <= datetime.now(timezone.utc)):
        raise ErrorConCodigo("enlace_invalido")
    project = db.query(ProjectModel).filter(ProjectModel.id == project_id).first()
    if not project:
        raise ErrorConCodigo("proyecto_no_encontrado")
    # Segunda auditoría 2026-11 (#10): organización desactivada → 403.
    # Auditoría 22-11-2026 (M8): el enlace firmado ya dice la empresa; desde
    # aquí la sesión filtra por ella (y corta si está desactivada).
    if not publicar_empresa(db, getattr(project, "organization_id", None)):
        exigir_organizacion_activa(db, getattr(project, "organization_id", None))
    milestones = db.query(ProjectMilestone).filter(
        ProjectMilestone.project_id == project.id
    ).order_by(ProjectMilestone.sort_order).all()
    deliverables = db.query(Deliverable).filter(
        Deliverable.project_id == project.id
    ).order_by(Deliverable.sort_order).all()
    return {
        "project": {
            "id": project.id, "code": project.code, "name": project.name,
            "status": project.status,
            "start_date": str(project.start_date) if project.start_date else None,
            "end_date_planned": str(project.end_date_planned) if project.end_date_planned else None,
        },
        "milestones": [{
            "id": m.id, "name": m.name,
            "due_date": str(m.due_date) if m.due_date else None,
            "is_completed": m.is_completed,
        } for m in milestones],
        "deliverables": [{
            "id": d.id, "name": d.name, "status": d.status,
            "planned_date": str(d.planned_date) if d.planned_date else None,
            "delivered_date": str(d.delivered_date) if d.delivered_date else None,
        } for d in deliverables],
    }
