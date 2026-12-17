"""Comite de cambios (CAB): cambios pendientes, votos y ventanas de mantenimiento.

Parte de `app.services.cab_service` (auditoria 2026-11, #24): se partio por responsabilidad
sin cambiar el codigo. El paquete reexporta todos los nombres.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional
from sqlalchemy.orm import Session, joinedload
from app.models.resources import ChangeRequest
from app.models.cab import ChangeRequestWindow, VotoDeComite
from app.models.cab import MaintenanceWindow
from app.services.audit import audit_log
from collections import defaultdict
from app.core.codigos_de_error import ErrorConCodigo, error
from app.core.timeutil import as_utc


# ─── CAB Vote helpers ─────────────────────────────────────────────────────────
#
# D-18 / FLUJOS_EN_BPM P3 (30-11-2026): los votos van en la tabla común de los dos comités
# (`votos_de_comite`, `comite = "proyecto"`) y las cuentas, la mayoría y la segregación de
# funciones son las comunes (`flujos_comunes.aprobaciones`). La API sigue hablando de
# approve / reject / abstain.

_A_API = {"approved": "approve", "rejected": "reject", "abstained": "abstain"}


def _votos_de(db: Session, cr_ids: list) -> list:
    return db.query(VotoDeComite).filter(VotoDeComite.comite == "proyecto",
                                         VotoDeComite.change_request_id.in_(cr_ids)).all()

def get_cab_pending_changes(db: Session, current_user_id: str) -> list:
    crs = db.query(ChangeRequest).options(
        joinedload(ChangeRequest.project),
        joinedload(ChangeRequest.requester),
    ).filter(
        ChangeRequest.status.in_(["submitted", "under_review"])
    ).order_by(ChangeRequest.created_at.desc()).all()

    cr_ids = [cr.id for cr in crs]
    if cr_ids:
        all_votes = _votos_de(db, cr_ids)
        all_windows = db.query(ChangeRequestWindow).filter(
            ChangeRequestWindow.change_request_id.in_(cr_ids)
        ).all()
    else:
        all_votes, all_windows = [], []

    votes_by_cr: dict = defaultdict(list)
    for _v in all_votes:
        votes_by_cr[_v.change_request_id].append(_v)
    windows_by_cr: dict = defaultdict(list)
    for _w in all_windows:
        windows_by_cr[_w.change_request_id].append(_w)

    result = []
    for cr in crs:
        votes = votes_by_cr[cr.id]
        approvals = sum(1 for v in votes if v.decision == "approved")
        rejections = sum(1 for v in votes if v.decision == "rejected")
        windows = windows_by_cr[cr.id]
        my_vote = next((_A_API.get(v.decision) for v in votes if v.votante_id == current_user_id), None)
        result.append({
            "id": cr.id, "code": cr.code, "title": cr.title,
            "status": cr.status,
            "impact": cr.impact,
            "cost_impact": cr.cost_impact,
            "schedule_impact_days": cr.schedule_impact_days,
            "project_id": cr.project_id,
            "project_name": cr.project.name if cr.project else None,
            "project_code": cr.project.code if cr.project else None,
            "requester": cr.requester.full_name if cr.requester else None,
            "created_at": str(cr.created_at)[:10] if cr.created_at else None,
            "votes": {"approve": approvals, "reject": rejections, "total": len(votes)},
            "my_vote": my_vote,
            "has_window": len(windows) > 0,
            "rollback_plan": windows[0].rollback_plan if windows else None,
        })
    return result


def cast_cab_vote(cr_id: str, vote: str, comment: Optional[str], current_user, db: Session) -> dict:
    cr = db.query(ChangeRequest).filter(ChangeRequest.id == cr_id).first()
    if not cr:
        raise ErrorConCodigo("no_encontrado", detail="CR no encontrada", que="solicitud_de_cambio")
    if cr.status not in ["submitted", "under_review"]:
        raise ErrorConCodigo("cab_no_se_puede_votar", detail=f"No se puede votar en estado '{cr.status}'", estado=cr.status)
    if vote not in ["approve", "reject", "abstain"]:
        raise ErrorConCodigo("cab_voto_no_valido", detail="Voto debe ser: approve, reject o abstain")

    # D-18: quien pidió el cambio no lo vota (antes el CAB de proyecto no lo comprobaba;
    # el ITIL sí). 403 y la infracción en el registro SoD, como en todos los flujos.
    from app.services.flujos_comunes import aprobaciones as A
    A.exigir_segregacion(db, cr.requested_by, current_user, "change_request", cr.id)

    existing = db.query(VotoDeComite).filter(
        VotoDeComite.comite == A.COMITE_PROYECTO,
        VotoDeComite.change_request_id == cr_id,
        VotoDeComite.votante_id == current_user.id,
    ).first()
    momento = datetime.now(timezone.utc)
    if existing:
        existing.decision = A.normalizar(vote)
        existing.nota = comment
        existing.decidido_en = momento
    else:
        db.add(VotoDeComite(
            organization_id=cr.organization_id,
            comite=A.COMITE_PROYECTO,
            change_request_id=cr_id,
            votante_id=current_user.id,
            decision=A.normalizar(vote),
            nota=comment,
            decidido_en=momento,
        ))

    if cr.status == "submitted":
        cr.status = "under_review"

    audit_log(db, current_user, "CAB_VOTE", "change_requests", cr_id, cr.code,
              new_values={"vote": vote})
    db.commit()

    cuenta = A.recuento((v.decision for v in _votos_de(db, [cr_id])), necesarias=1)
    return {"ok": True, "vote": vote, "approvals": cuenta.a_favor, "rejections": cuenta.en_contra}


def close_cab_vote(cr_id: str, decision: str, reason: Optional[str], current_user, db: Session) -> dict:
    cr = db.query(ChangeRequest).filter(ChangeRequest.id == cr_id).first()
    if not cr:
        raise ErrorConCodigo("no_encontrado", detail="CR no encontrada", que="solicitud_de_cambio")
    if decision not in ["approved", "rejected"]:
        raise ErrorConCodigo("decision_aprobada_o_rechazada", detail="decision debe ser approved o rejected")
    # Revisión 2026-11: sólo se cierra una votación abierta, y una decisión que
    # va contra el recuento (o con empate) necesita su motivo, que queda auditado.
    estado = str(getattr(cr.status, "value", cr.status))
    if estado not in ("submitted", "under_review"):
        raise ErrorConCodigo("cab_votacion_no_abierta", detail=f"Sólo se cierra una votación abierta; esta CR está «{estado}»", estado=estado)
    from app.services.flujos_comunes import aprobaciones as A
    cuenta = A.recuento((v.decision for v in _votos_de(db, [cr_id])), necesarias=1)
    a_favor, en_contra = cuenta.a_favor, cuenta.en_contra
    mayoria = A.mayoria(a_favor, en_contra)
    if decision != mayoria and not (reason or "").strip():
        raise ErrorConCodigo("cab_decision_contra_votacion", a_favor=a_favor, en_contra=en_contra)
    cr.status = decision
    audit_log(db, current_user, "CAB_CLOSE", "change_requests", cr_id, cr.code,
              new_values={"decision": decision, "reason": reason, "a_favor": a_favor, "en_contra": en_contra})
    db.commit()
    return {"ok": True, "new_status": cr.status}


# ─── Maintenance windows ──────────────────────────────────────────────────────

def list_maintenance_windows(upcoming_only: bool, db: Session) -> list:
    q = db.query(MaintenanceWindow).options(joinedload(MaintenanceWindow.creator))
    if upcoming_only:
        # La que está en marcha también cuenta: lo que manda es que no haya terminado.
        q = q.filter(MaintenanceWindow.end_dt >= datetime.now(timezone.utc)).order_by(MaintenanceWindow.start_dt)
    else:
        q = q.order_by(MaintenanceWindow.start_dt.desc())
    windows = q.limit(50).all()
    return [{
        "id": w.id, "name": w.name, "description": w.description,
        "start_dt": as_utc(w.start_dt).isoformat(), "end_dt": as_utc(w.end_dt).isoformat(),
        "environment": w.environment,
        "is_recurring": w.is_recurring,
        "creator": w.creator.full_name if w.creator else None,
        "created_at": str(w.created_at)[:10] if w.created_at else None,
    } for w in windows]


_CAMPOS_DE_VENTANA = ("name", "description", "start_dt", "end_dt", "environment")


def _foto_de_ventana(w: MaintenanceWindow) -> dict:
    return {c: str(getattr(w, c)) if getattr(w, c) is not None else None for c in _CAMPOS_DE_VENTANA}


def _exigir_fechas_de_ventana(w: MaintenanceWindow) -> None:
    if as_utc(w.end_dt) <= as_utc(w.start_dt):
        raise error(422, "valor_no_valido", campo="end_dt")


def _ventana(window_id: str, db: Session) -> MaintenanceWindow:
    w = db.query(MaintenanceWindow).filter(MaintenanceWindow.id == window_id).first()
    if not w:
        raise error(404, "no_encontrado", que="ventana_de_mantenimiento")
    return w


def create_maintenance_window(payload, actor, db: Session) -> dict:
    w = MaintenanceWindow(**payload.model_dump(), created_by=actor.id)
    _exigir_fechas_de_ventana(w)
    db.add(w)
    db.flush()
    audit_log(db, actor, "CREATE", "maintenance_windows", w.id, w.name, new_values=_foto_de_ventana(w))
    db.commit()
    return {"ok": True, "id": w.id}


def update_maintenance_window(window_id: str, datos: dict, actor, db: Session) -> dict:
    w = _ventana(window_id, db)
    antes = _foto_de_ventana(w)
    for campo, valor in datos.items():
        setattr(w, campo, valor)
    _exigir_fechas_de_ventana(w)
    audit_log(db, actor, "UPDATE", "maintenance_windows", w.id, w.name, old_values=antes, new_values=_foto_de_ventana(w))
    db.commit()
    return {"ok": True, "id": w.id}


def delete_maintenance_window(window_id: str, actor, db: Session) -> dict:
    """Con cambios programados no se borra: se perdería cuándo se hizo cada uno."""
    w = _ventana(window_id, db)
    if db.query(ChangeRequestWindow.id).filter(ChangeRequestWindow.window_id == w.id).first():
        raise error(409, "ventana_con_cambios")
    audit_log(db, actor, "DELETE", "maintenance_windows", w.id, w.name, old_values=_foto_de_ventana(w))
    db.delete(w)
    db.commit()
    return {"ok": True}


def ventanas_de_cambio(db: Session, cr_id: str) -> list:
    """Las ventanas en las que está programado un cambio, con sus planes de vuelta atrás y de prueba."""
    filas = (db.query(ChangeRequestWindow).options(joinedload(ChangeRequestWindow.window))
             .filter(ChangeRequestWindow.change_request_id == cr_id).order_by(ChangeRequestWindow.created_at.desc()).limit(50))
    return [{"id": f.window_id, "name": f.window.name, "start_dt": as_utc(f.window.start_dt).isoformat(),
             "end_dt": as_utc(f.window.end_dt).isoformat(), "rollback_plan": f.rollback_plan, "test_plan": f.test_plan}
            for f in filas if f.window]


def schedule_cr_in_window(cr_id: str, window_id: str, rollback_plan: Optional[str], test_plan: Optional[str], db: Session, actor=None) -> dict:
    cr = db.query(ChangeRequest).filter(ChangeRequest.id == cr_id).first()
    if not cr:
        raise ErrorConCodigo("no_encontrado", detail="CR no encontrada", que="solicitud_de_cambio")
    if not db.query(MaintenanceWindow).filter(MaintenanceWindow.id == window_id).first():
        raise ErrorConCodigo("no_encontrado", detail="Ventana de mantenimiento no encontrada", que="ventana_de_mantenimiento")
    # Volver a programarlo en la misma ventana corrige los planes; no lo duplica.
    crw = db.query(ChangeRequestWindow).filter(ChangeRequestWindow.change_request_id == cr_id,
                                               ChangeRequestWindow.window_id == window_id).first()
    if crw is None:
        crw = ChangeRequestWindow(change_request_id=cr_id, window_id=window_id)
        db.add(crw)
    crw.rollback_plan, crw.test_plan = rollback_plan, test_plan
    if actor is not None:
        audit_log(db, actor, "CAB_SCHEDULE", "change_requests", cr_id, cr.code,
                  new_values={"window_id": window_id, "rollback_plan": rollback_plan, "test_plan": test_plan})
    db.commit()
    return {"ok": True}
