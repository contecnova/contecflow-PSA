"""
milestone_service.py — Lógica de negocio para el flujo SOW → Completado → Factura.

Funciones exportadas:
  complete_milestone(milestone_id, current_user, db)
  uncomplete_milestone(milestone_id, current_user, db)
  request_milestone_approval(milestone_id, message, current_user, db)
  decide_milestone_approval(milestone_id, approved, rejection_reason, current_user, db)
  generate_milestone_invoice(milestone_id, current_user, db)
  compute_billing_amount(milestone, db) -> float | None
"""
from __future__ import annotations
from app.services import numbering as _numeracion  # prefijos por defecto (§6)

import logging
import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.services.numbering import next_numbered_code

from app.services.settings_service.por_empresa import iva_de_empresa, moneda_de_empresa
from app.db.transactions import atomic
from app.models.user import User
from app.models.billing_reports import Invoice, InvoiceLine
from app.models.financial import ProjectMilestone
from app.models.pipeline import Contract
from app.models.project import Project
from app.models.project import Project as Proj
from app.services.notifications import notify_user
from app.core import dinero, timeutil
from app.core.errores import ErrorDeDominio
from app.core.codigos_de_error import error

# Estados de facturacion del hito (`ProjectMilestone.billing_status`; ronda 2
# auditoria 2026-11-22, §6: antes cadenas sueltas en cada funcion).
HITO_PENDIENTE, HITO_COMPLETADO, HITO_PENDIENTE_DE_APROBAR = "pending", "completed", "pending_approval"
HITO_APROBADO, HITO_RECHAZADO, HITO_FACTURADO = "approved", "rejected", "invoiced"
from app.services.textos_de_salida import aviso_de, texto_para
from app.services.approval_engine._base import exigir_que_no_sea_suyo
from app.services.pir.programacion import al_completar_hito

logger = logging.getLogger(__name__)


# ── CRUD helpers ──────────────────────────────────────────────────────────────

def list_milestones_by_project(db: Session, project_id: str):
    return (
        db.query(ProjectMilestone)
        .filter(ProjectMilestone.project_id == project_id, ProjectMilestone.is_active == True)
        .order_by(ProjectMilestone.sort_order, ProjectMilestone.due_date)
        .all()
    )


def create_milestone(db: Session, project_id: str, **kwargs):
    m = ProjectMilestone(
        id=str(uuid.uuid4()),
        project_id=project_id,
        billing_status=HITO_PENDIENTE,
        **kwargs,
    )
    db.add(m)
    db.commit()
    db.refresh(m)
    return m


def get_milestone_by_id(db: Session, milestone_id: str):
    return db.query(ProjectMilestone).filter(
        ProjectMilestone.id == milestone_id,
        ProjectMilestone.is_active == True,
    ).first()


def update_milestone_fields(db: Session, m, fields: dict, usuario=None):
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    cambios = {k: v for k, v in fields.items()
               if v != getattr(m, k) and (v is not None or k in ("description", "due_date", "billing_amount", "billing_pct"))}
    if not cambios:
        return m
    # Lo que ya se pidió aprobar (o se aprobó o facturó) no cambia de importe por detrás.
    if cambios.keys() & {"billing_amount", "billing_pct"} and m.billing_status in (
            HITO_PENDIENTE_DE_APROBAR, HITO_APROBADO, HITO_FACTURADO):
        raise error(400, "hito_importe_no_editable", estado=m.billing_status)
    antes = {k: getattr(m, k) for k in cambios}
    for k, v in cambios.items():
        setattr(m, k, v)
    audit_log(db, usuario, "UPDATE", "project_milestones", m.id, m.name,
              old_values={k: str(v) for k, v in antes.items()}, new_values={k: str(v) for k, v in cambios.items()})
    db.commit()
    return m


def delete_milestone(db: Session, m) -> None:
    m.is_active = False
    db.commit()


def get_pending_milestones_dashboard(db: Session):
    ms = (
        db.query(ProjectMilestone)
        .filter(
            ProjectMilestone.is_active == True,
            ProjectMilestone.billing_status.in_([HITO_COMPLETADO, HITO_PENDIENTE_DE_APROBAR, HITO_APROBADO]),
        )
        .order_by(ProjectMilestone.due_date)
        .all()
    )
    proj_ids = list({m.project_id for m in ms if m.project_id})
    projects_map = (
        {p.id: p for p in db.query(Project).filter(Project.id.in_(proj_ids)).all()}
        if proj_ids else {}
    )
    return ms, projects_map


# ── Amount helper ──────────────────────────────────────────────────────────────

def compute_billing_amount(milestone, db: Session) -> Optional[float]:
    if milestone.billing_amount:
        return milestone.billing_amount
    if milestone.billing_pct:
        proj = db.query(Project).filter(Project.id == milestone.project_id).first()
        if proj:
            # Auditoria 2026-11-22 (A-MP10): la base de un hito por % es lo
            # FACTURABLE (contratos del proyecto o su `contract_amount`), nunca
            # `budget_amount`, que es el presupuesto de COSTE: un 30 % del coste
            # facturaba de menos (o de mas) al cliente. Sin base facturable no
            # hay importe (y `generate_milestone_invoice` da `hito_sin_importe`).
            total = (
                db.query(func.sum(Contract.total_amount)).filter(
                    Contract.project_id == proj.id
                ).scalar()
                or getattr(proj, "contract_amount", None)
                or 0
            )
            if not total:
                return None
            return dinero.a_float(dinero.porcentaje(total, milestone.billing_pct))   # PENDIENTE 105
    return None


# ── Complete ───────────────────────────────────────────────────────────────────

def complete_milestone(milestone_id: str, current_user: User, db: Session):

    m = db.query(ProjectMilestone).filter(
        ProjectMilestone.id == milestone_id,
        ProjectMilestone.is_active == True,
    ).first()
    if not m:
        raise ErrorDeDominio(404)
    if m.billing_status not in (HITO_PENDIENTE, HITO_RECHAZADO):
        raise error(400, "hito_no_completable", detail=f"No se puede completar en estado '{m.billing_status}'", estado=m.billing_status)

    m.is_completed = True
    m.completed_date = timeutil.today()
    m.completed_by = current_user.id
    m.billing_status = HITO_COMPLETADO
    # Migración 206 (docs/PIR.md): la puesta en marcha programa la PIR del proyecto.
    al_completar_hito(db, m, current_user)
    db.commit()

    # ASC 606: trigger revenue recognition for milestone-method contracts
    try:
        from app.services.revenue_service import recognize_on_milestone
        recognize_on_milestone(db, milestone_id, current_user.id)
    except Exception:
        logger.warning("Revenue recognition failed (non-blocking) for milestone=%s user=%s", milestone_id, current_user.id, exc_info=True)

    return m


def uncomplete_milestone(milestone_id: str, current_user: User, db: Session):

    m = db.query(ProjectMilestone).filter(
        ProjectMilestone.id == milestone_id,
        ProjectMilestone.is_active == True,
    ).first()
    if not m:
        raise ErrorDeDominio(404)
    if m.billing_status in (HITO_APROBADO, HITO_FACTURADO):
        raise error(400, "hito_no_revertible", detail="No se puede revertir un milestone aprobado o facturado")

    m.is_completed = False
    m.completed_date = None
    m.completed_by = None
    m.billing_status = HITO_PENDIENTE
    db.commit()
    return m


# ── Request approval ───────────────────────────────────────────────────────────

def request_milestone_approval(
    milestone_id: str,
    message: Optional[str],
    current_user: User,
    db: Session,
):

    m = db.query(ProjectMilestone).filter(
        ProjectMilestone.id == milestone_id,
        ProjectMilestone.is_active == True,
    ).first()
    if not m:
        raise ErrorDeDominio(404)
    if m.billing_status != HITO_COMPLETADO:
        raise error(400, "hito_no_completado", detail="El milestone debe estar completado antes de solicitar aprobación")

    m.billing_status = HITO_PENDIENTE_DE_APROBAR
    m.approval_requested_at = datetime.now(timezone.utc)
    m.approval_requested_by = current_user.id
    m.approved_at = None
    m.rejected_at = None
    m.rejection_reason = None
    db.commit()

    _notify_pm_approval_requested(m, message, current_user, db)
    return m


# ── Approve / reject ───────────────────────────────────────────────────────────

def decide_milestone_approval(
    milestone_id: str,
    approved: bool,
    rejection_reason: Optional[str],
    current_user: User,
    db: Session,
):

    m = db.query(ProjectMilestone).filter(
        ProjectMilestone.id == milestone_id,
        ProjectMilestone.is_active == True,
    ).first()
    if not m:
        raise ErrorDeDominio(404)
    if m.billing_status != HITO_PENDIENTE_DE_APROBAR:
        raise error(400, "hito_no_pendiente", detail=f"El milestone no está pendiente de aprobación (estado: {m.billing_status})", estado=m.billing_status)
    # Revisión 2026-11: quien pidió la aprobación no la decide (segregación de funciones).
    exigir_que_no_sea_suyo(db, m.approval_requested_by, current_user, "milestone", m.id)

    if approved:
        m.billing_status = HITO_APROBADO
        m.approved_at = datetime.now(timezone.utc)
        m.approved_by = current_user.id
        m.rejected_at = None
        m.rejection_reason = None
        db.commit()
        _notify_requester_approved(m, current_user, db)
    else:
        if not rejection_reason:
            raise error(400, "motivo_de_rechazo_obligatorio")
        m.billing_status = HITO_RECHAZADO
        m.rejected_at = datetime.now(timezone.utc)
        m.rejected_by = current_user.id
        m.rejection_reason = rejection_reason
        m.approved_at = None
        db.commit()
        _notify_requester_rejected(m, rejection_reason, current_user, db)

    return m


# ── Generate invoice ───────────────────────────────────────────────────────────

def generate_milestone_invoice(milestone_id: str, current_user: User, db: Session) -> dict:

    # Lock the milestone row to prevent a double-invoice race (two concurrent
    # callers both passing the check-then-act on m.invoice_id). On Postgres this
    # serializes the requests via SELECT ... FOR UPDATE; sqlite ignores the lock
    # but the defensive re-check below still guards single-process test runs.
    m = db.query(ProjectMilestone).filter(
        ProjectMilestone.id == milestone_id,
        ProjectMilestone.is_active == True,
    ).with_for_update().first()
    if not m:
        raise ErrorDeDominio(404)
    if m.billing_status != HITO_APROBADO:
        raise error(400, "hito_no_aprobado", detail=f"El milestone debe estar aprobado para facturar (estado: {m.billing_status})", estado=m.billing_status)
    # Re-check under the lock: if a concurrent transaction already invoiced this
    # milestone, bail out idempotently.
    if m.invoice_id:
        raise error(400, "hito_ya_facturado", detail="Este milestone ya tiene una factura generada")

    proj = db.query(Project).filter(Project.id == m.project_id).first()
    if not proj:
        raise error(404, "no_encontrado", detail="Proyecto no encontrado", que="proyecto")

    amount = compute_billing_amount(m, db)
    if not amount or amount <= 0:
        raise error(400, "hito_sin_importe", detail="El milestone no tiene importe de facturación definido")

    invoice_num = _next_invoice_number(db)
    # 18-11-2026: IVA y moneda de la empresa del proyecto (antes `settings.DEFAULT_TAX_RATE`
    # global: una empresa con otro IVA facturaba sus hitos al del entorno).
    iva = iva_de_empresa(db, registro=proj)
    moneda = (getattr(proj, "currency", None) or moneda_de_empresa(db, registro=proj))

    # Atomic: invoice header + line + milestone status flip must all land or none
    # do — a partial write would leave a milestone marked invoiced with no/empty
    # invoice (or vice versa). atomic() commits on success, rolls back on error.
    # PENDIENTE 105: base, IVA y total en Decimal con un solo redondeo comercial (total = base + cuota).
    base, cuota, total = dinero.totales([amount], iva)
    with atomic(db):
        inv = Invoice(
            id=str(uuid.uuid4()),
            organization_id=getattr(proj, "organization_id", None),
            project_id=proj.id,
            client_id=getattr(proj, "client_id", None),
            client_name=getattr(proj, "client_name", ""),
            number=invoice_num,
            issue_date=timeutil.today(),
            subtotal=base,
            tax_rate=iva,
            tax_amount=cuota,
            total=total,
            currency=moneda,
            status="draft",
            notes=texto_para(db, "milestone.nota_factura", user_id=current_user.id, nombre=m.name),
            notes_key="milestone.nota_factura", notes_params={"nombre": m.name},
            created_by=current_user.id,
        )
        db.add(inv)
        db.flush()

        line = InvoiceLine(
            id=str(uuid.uuid4()),
            invoice_id=inv.id,
            description=f"Milestone: {m.name}",
            quantity=1.0,
            unit_price=base,
            amount=base,
            source_type="milestone",
            source_ids=f'["{m.id}"]',
        )
        db.add(line)

        m.invoice_id = inv.id
        # Revisión 2026-11: lo facturado queda fijo en el hito; uno sólo con
        # porcentaje sumaba 0 en Rentabilidad, que suma `billing_amount`.
        m.billing_amount = amount
        m.is_billed = True
        m.billed_at = timeutil.today()
        m.billing_status = HITO_FACTURADO

    return {
        "invoice_id": inv.id,
        "invoice_number": inv.number,
        "amount": dinero.a_float(inv.subtotal),
        "total_with_tax": dinero.a_float(inv.total),
        "status": inv.status,
    }


# ── Private helpers ────────────────────────────────────────────────────────────

def _next_invoice_number(db: Session) -> str:
    return next_numbered_code(
        db,
        "invoice",
        prefix=_numeracion.PREFIJO_FACTURA,
        padding=4,
        include_year=True,
        reset_yearly=True,
        year_separator="-",
    )


def _notify_pm_approval_requested(m, message, current_user, db: Session) -> None:

    try:
        proj = db.query(Proj).filter(Proj.id == m.project_id).first()
        if proj and proj.pm_id:
            notify_user(
                db,
                proj.pm_id,
                "system",
                **aviso_de(db, proj.pm_id, "milestone.aprobacion.titulo", "milestone.aprobacion.cuerpo",
                           nombre=m.name, quien=current_user.full_name, proyecto=proj.code,
                           nota=(texto_para(db, "milestone.aprobacion.nota", user_id=proj.pm_id, mensaje=message)
                                 if message else "")),
                resource="milestones",
                resource_id=m.id,
            )
            db.commit()
    except Exception:
        logger.warning("Failed to notify approver(s) for milestone=%s", m.id, exc_info=True)
        db.rollback()


def _notify_requester_approved(m, current_user, db: Session) -> None:

    if m.approval_requested_by:
        try:
            notify_user(
                db,
                m.approval_requested_by,
                "milestone_approved",
                **aviso_de(db, m.approval_requested_by, "milestone.aprobado.titulo", "milestone.aprobado.cuerpo",
                           nombre=m.name, quien=current_user.full_name),
                resource="milestones",
                resource_id=m.id,
            )
            db.commit()
        except Exception:
            logger.warning("Failed to notify requester of approval for milestone=%s", m.id, exc_info=True)
            db.rollback()


def _notify_requester_rejected(m, rejection_reason: str, current_user, db: Session) -> None:

    if m.approval_requested_by:
        try:
            notify_user(
                db,
                m.approval_requested_by,
                "milestone_rejected",
                **aviso_de(db, m.approval_requested_by, "milestone.rechazado.titulo", "milestone.rechazado.cuerpo",
                           nombre=m.name, quien=current_user.full_name, motivo=rejection_reason),
                resource="milestones",
                resource_id=m.id,
            )
            db.commit()
        except Exception:
            logger.warning("Failed to notify requester of rejection for milestone=%s", m.id, exc_info=True)
            db.rollback()


# ── Serialization helper ───────────────────────────────────────────────────

def serialize_milestone(m, db=None) -> dict:
    billing_amount = compute_billing_amount(m, db) if db else m.billing_amount
    return {
        "id": m.id, "project_id": m.project_id,
        "name": m.name, "description": m.description,
        "due_date": str(m.due_date) if m.due_date else None,
        "sort_order": m.sort_order,
        "is_go_live": bool(getattr(m, "is_go_live", False)),
        "billing_status": m.billing_status or "pending",
        "is_completed": m.is_completed,
        "completed_date": str(m.completed_date) if m.completed_date else None,
        "billing_amount": billing_amount,
        "billing_pct": m.billing_pct,
        "is_billed": m.is_billed,
        "invoice_id": m.invoice_id,
        "approved_at": str(m.approved_at)[:16] if m.approved_at else None,
        "rejected_at": str(m.rejected_at)[:16] if m.rejected_at else None,
        "rejection_reason": m.rejection_reason,
        "approval_requested_at": str(m.approval_requested_at)[:16] if m.approval_requested_at else None,
    }
