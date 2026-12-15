"""Ficha de una solicitud de aprobación (15-12-2026, encargo del usuario).

En la bandeja de Aprobaciones cada solicitud era solo una tarjeta con «Aprobar» y «Rechazar»: no se veía qué se
aprobaba ni el circuito. La ficha (`GET /approvals/requests/{id}/detail`) junta:

- **qué se aprueba**: los datos clave de la entidad (importe, fechas, proyecto…) por tipo, y la pantalla donde está;
- **el circuito**: cada paso del flujo (y los que añadieron las políticas) con su estado — hecho (quién, cuándo,
  nota), en curso (quién puede decidirlo), pendiente o no alcanzado — y los votos de cada uno;
- **cuánto lleva** esperando el paso actual.

Quién la ve: quien la pidió, quien puede o pudo decidir algún paso (también por delegación) y la dirección
(`aprobaciones.administrar`). A los demás, 404 (no se revela que existe). Nada de identificadores: nombres y códigos.
"""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Callable, Optional

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.billing_reports import ApprovalRequest
from app.models.user import User

# Pantalla donde vive cada tipo de entidad (las rutas de `frontend/src/permisos/navegacion.ts`).
PANTALLA_DE: dict[str, str] = {
    "expense": "/expenses", "leave": "/absences", "timesheet": "/timesheets", "overtime": "/overtime",
    "invoice": "/invoices", "budget": "/budgets", "budget_transfer": "/budgets", "change_request": "/changes",
}


def _dato(clave: str, valor, tipo: str = "texto", moneda: Optional[str] = None) -> Optional[dict]:
    if valor is None or valor == "":
        return None
    if isinstance(valor, Decimal):
        valor = float(valor)
    elif hasattr(valor, "isoformat"):
        valor = valor.isoformat()
    d = {"clave": clave, "tipo": tipo, "valor": valor}
    if moneda:
        d["moneda"] = moneda
    return d


def _proyecto(db: Session, project_id) -> Optional[str]:
    if not project_id:
        return None
    from app.models.project import Project
    p = db.query(Project.code, Project.name).filter(Project.id == project_id).first()
    return " · ".join(x for x in (p.code, p.name) if x) if p else None


def _gasto(db: Session, entidad_id: str) -> list:
    from app.models.expenses import Expense
    e = db.query(Expense).filter(Expense.id == entidad_id).first()
    if not e:
        return []
    return [_dato("importe", e.amount, "dinero", e.currency), _dato("categoria", e.category),
            _dato("descripcion", e.description), _dato("fecha", e.expense_date, "fecha"),
            _dato("proyecto", _proyecto(db, e.project_id)), _dato("facturable", bool(e.is_billable), "si_no"),
            _dato("justificante", bool(e.receipt_url or e.receipt_name), "si_no"),
            _dato("ciudad", ", ".join(x for x in (e.city, e.country) if x) or None), _dato("km", e.km, "numero")]


def _ausencia(db: Session, entidad_id: str) -> list:
    from app.models.resources import Absence
    a = db.query(Absence).filter(Absence.id == entidad_id).first()
    if not a:
        return []
    tipo = getattr(a, "absence_type", None)
    return [_dato("tipo", getattr(tipo, "nombre", None)), _dato("desde", a.start_date, "fecha"),
            _dato("hasta", a.end_date, "fecha"), _dato("dias", a.working_days, "numero"),
            _dato("horas", a.hours, "numero"), _dato("motivo", a.reason)]


def _parte(db: Session, entidad_id: str) -> list:
    from app.models.financial import Timesheet
    t = db.query(Timesheet).filter(Timesheet.id == entidad_id).first()
    if not t:
        return []
    return [_dato("desde", t.week_start, "fecha"), _dato("hasta", t.week_end, "fecha"),
            _dato("horas", t.total_hours, "numero"), _dato("horas_facturables", t.billable_hours, "numero")]


def _factura(db: Session, entidad_id: str) -> list:
    from app.models.billing_reports import Invoice
    f = db.query(Invoice).filter(Invoice.id == entidad_id).first()
    if not f:
        return []
    return [_dato("numero", f.number), _dato("cliente", f.client_name),
            _dato("importe", f.total, "dinero", f.currency), _dato("fecha", f.issue_date, "fecha"),
            _dato("vencimiento", f.due_date, "fecha"), _dato("proyecto", _proyecto(db, f.project_id))]


def _presupuesto(db: Session, entidad_id: str) -> list:
    from app.models.mfa import Budget
    b = db.query(Budget).filter(Budget.id == entidad_id).first()
    if not b:
        return []
    return [_dato("nombre", b.name), _dato("anio", b.year, "numero"), _dato("version", b.version, "numero"),
            _dato("importe", b.total_amount, "dinero", b.currency), _dato("proyecto", _proyecto(db, b.project_id))]


def _cambio(db: Session, entidad_id: str) -> list:
    from app.models.resources import ChangeRequest
    c = db.query(ChangeRequest).filter(ChangeRequest.id == entidad_id).first()
    if not c:
        return []
    return [_dato("codigo", c.code), _dato("titulo", c.title), _dato("proyecto", _proyecto(db, c.project_id)),
            _dato("justificacion", c.justification), _dato("impacto_coste", c.cost_impact, "dinero"),
            _dato("impacto_plazo", c.schedule_impact_days, "numero")]


def _horas_extra(db: Session, entidad_id: str) -> list:
    from app.models.horas_extra import PeticionDeHorasExtra
    p = db.query(PeticionDeHorasExtra).filter(PeticionDeHorasExtra.id == entidad_id).first()
    if not p:
        return []
    franja = f"{p.hora_inicio:%H:%M}–{p.hora_fin:%H:%M}" if p.hora_inicio and p.hora_fin else None
    return [_dato("fecha", p.fecha, "fecha"), _dato("franja", franja), _dato("horas", p.horas, "numero"),
            _dato("motivo", p.motivo), _dato("proyecto", _proyecto(db, p.project_id))]


DATOS_DE: dict[str, Callable[[Session, str], list]] = {
    "expense": _gasto, "leave": _ausencia, "timesheet": _parte, "invoice": _factura, "budget": _presupuesto,
    "change_request": _cambio, "overtime": _horas_extra,
}


def _nombres(db: Session, ids) -> dict:
    ids = [i for i in ids if i]
    if not ids:
        return {}
    return {u.id: u.full_name for u in db.query(User.id, User.full_name).filter(User.id.in_(ids)).all()}


def _decisiones_del_paso(req, paso, etapa: list) -> list:
    unica = len(etapa) == 1
    return [d for d in (req.decisions or []) if d.step_order == paso.step_order
            and (getattr(d, "step_ref", None) == paso.id or (unica and not getattr(d, "step_ref", None)))]


def _estado_del_paso(req, paso, decisiones: list) -> str:
    if any(d.decision == "rejected" for d in decisiones):
        return "rechazado"
    if any(d.decision == "approved" for d in decisiones):
        return "aprobado"
    if req.status == "pending":
        if paso.step_order == req.current_step:
            return "en_curso"
        return "omitido" if paso.step_order < req.current_step else "pendiente"
    return "omitido" if req.status == "approved" else "no_alcanzado"


def _puede_ver(db: Session, req, pasos: list, usuario: User) -> bool:
    if usuario.is_superadmin or req.requested_by == usuario.id:
        return True
    if any(usuario.id in (d.approver_id, getattr(d, "delegate_to", None)) for d in (req.decisions or [])):
        return True
    from app.core import capacidades
    if capacidades.tiene(db, usuario, "aprobaciones.administrar"):
        return True
    from app.services.approval_engine._base import _is_authorized
    return any(_is_authorized(p, usuario, req.requested_by, db, req) for p in pasos)


def detalle(db: Session, request_id: str, usuario: User) -> Optional[dict]:
    """La ficha, o `None` si no existe o este usuario no la puede ver."""
    from app.services.approval_engine._base import _is_authorized, aprobadores_del_paso, scope_request_query
    from app.services.approval_engine.pasos import es_informativo, pasos_de

    req = scope_request_query(db.query(ApprovalRequest), db, usuario).filter(ApprovalRequest.id == request_id).first()
    if not req:
        return None
    pasos = pasos_de(db, req)
    if not _puede_ver(db, req, pasos, usuario):
        return None

    candidatos = {p.id: (aprobadores_del_paso(req, p, db) if p.step_order >= (req.current_step or 1)
                         and req.status == "pending" else set()) for p in pasos}
    nombres = _nombres(db, {u for s in candidatos.values() for u in s}
                       | {d.approver_id for d in req.decisions or []} | {d.delegate_to for d in req.decisions or []})

    circuito = []
    for p in pasos:
        etapa = [x for x in pasos if x.step_order == p.step_order]
        decisiones = _decisiones_del_paso(req, p, etapa)
        quienes = sorted(nombres.get(u) or "" for u in candidatos[p.id])
        circuito.append({
            "orden": p.step_order, "nombre": p.name, "informativo": es_informativo(p),
            "origen": getattr(p, "origen", None),
            "estado": _estado_del_paso(req, p, decisiones),
            "votos_necesarios": (p.required_approvals or 1) if getattr(p, "parallel_quorum", False) else 1,
            "pueden_decidir": [q for q in quienes if q][:settings.APPROVAL_DETAIL_MAX_NAMES],
            "pueden_decidir_total": len(candidatos[p.id]),
            "decisiones": [{
                "quien": (nombres.get(d.approver_id) if d.approver_id else
                          getattr(getattr(d, "approver_client", None), "full_name", None)),
                "externo": bool(getattr(d, "approver_client_user_id", None)),
                "decision": d.decision, "nota": d.note, "delegado_en": nombres.get(d.delegate_to),
                "cuando": d.decided_at.isoformat() if d.decided_at else None,
            } for d in sorted(decisiones, key=lambda d: d.decided_at or datetime.min.replace(tzinfo=timezone.utc))],
        })

    extraer = DATOS_DE.get(req.entity_type)
    datos = [d for d in (extraer(db, req.entity_id) if extraer else []) if d]
    desde = req.step_started_at or req.created_at
    return {
        "id": req.id, "tipo": req.entity_type, "resumen": req.entity_summary,
        "solicitante": req.requester.full_name if req.requester else None,
        "creada": req.created_at.isoformat() if req.created_at else None,
        "estado": req.status, "paso_actual": req.current_step,
        "paso_actual_desde": desde.isoformat() if desde and req.status == "pending" else None,
        "terminada": req.completed_at.isoformat() if req.completed_at else None,
        "nota_final": req.final_note,
        "flujo": req.workflow.name if req.workflow else None,
        "datos": datos, "pantalla": PANTALLA_DE.get(req.entity_type),
        "circuito": circuito,
        "puedo_decidir": req.status == "pending" and req.requested_by != usuario.id and any(
            _is_authorized(p, usuario, req.requested_by, db, req) for p in pasos if p.step_order == req.current_step),
    }
