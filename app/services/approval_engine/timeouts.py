"""approval_engine.timeouts — extracted from the former 1827-LOC god-file."""

from __future__ import annotations
from datetime import datetime, timezone
from sqlalchemy.orm import Session
from app.models.billing_reports import ApprovalRequest
from app.models.billing_reports import ApprovalDecision


from app.services.approval_engine._base import _FINANCIAL_ENTITY_TYPES
from app.models.user import User, UserRole
from app.services.flujos_comunes.reloj import plazo
from app.services.service_desk.ticket_events import como_organizacion
from app.services.textos_de_salida import TEXTOS, texto_para
from sqlalchemy.orm import object_session

# Auditoria 2026-11. Tres defectos: el rechazo por caducidad cerraba la
# solicitud pero no tocaba la entidad (el gasto seguia pendiente en su
# pantalla); auto-aprobar y escalar sumaban 1 al paso sin mirar si era el
# ultimo, y la solicitud se quedaba «pendiente» de un paso que no existe; y
# escalar se SALTABA el paso en vez de pasarselo a la persona de escalado.

def _nota(req, db: Session, clave: str, **datos) -> str:
    """Nota que deja el reloj, en el idioma de la empresa de la solicitud (30-11-2026: antes castellano fijo)."""
    return texto_para(db, clave, org_id=req.organization_id, **datos)


def _actor(req, step, db: Session):
    """Quien firma lo que decide el reloj: el aprobador del paso, la persona de
    escalado o, si no hay, un admin activo de la organizacion de la solicitud."""
    for uid in (getattr(step, "approver_user_id", None), getattr(step, "escalate_to_user_id", None)):
        if uid:
            u = db.query(User).filter(User.id == uid).first()
            if u:
                return u
    q = db.query(User).filter(User.role == UserRole.admin, User.is_active.is_(True))
    if req.organization_id:
        q = q.filter(User.organization_id == req.organization_id)
    return q.first()


def _cerrar(req, decision: str, nota: str, now: datetime, actor, db: Session) -> None:
    # import tardío: ciclo con app.services.approval_engine._base
    from app.services.approval_engine._base import _apply_entity_final_decision
    req.status = decision
    req.final_decision = decision
    req.final_note = nota
    req.completed_at = now
    db.flush()
    if actor is not None:
        _apply_entity_final_decision(req, decision, actor, db)


def _siguiente_o_cerrar(req, step, now: datetime, nota: str, db: Session) -> str:
    """Tras aprobar un paso: el siguiente aplicable o, si era el ultimo, aprobada."""
    # import tardío: ciclo con app.services.approval_engine
    from app.services.approval_engine import pasos as _pasos
    # Rev. 165: pasos del flujo y de la solicitud; en paralelo, la etapa
    # sigue esperando a las demás ramas.
    todos = _pasos.pasos_de(db, req)
    etapa_ = _pasos.etapa(todos, req.current_step)
    if any(not _pasos.rama_satisfecha(req, s, etapa_) for s in _pasos.ramas_activas(req, etapa_)
           if s.id != step.id and not _pasos.es_informativo(s)):
        return "auto_approved"
    if _pasos.avanzar(db, req, todos, req.current_step):
        return "auto_approved"
    _cerrar(req, "approved", nota, now, _actor(req, step, db), db)
    return "auto_approved"


def _ya_escalado(req, step) -> bool:
    # La nota sale en el idioma de la empresa: vale cualquiera de sus variantes.
    # Más el prefijo de las notas anteriores al 30-11-2026 (dato guardado, no texto que se muestre).
    variantes = tuple(v for v in TEXTOS["aprob.timeout.escalado"].values() if v) + ("Escalado automáticamente",)
    return any(d.step_order == step.step_order and d.decision == "delegated"
               and (d.note or "").startswith(variantes)
               for d in (req.decisions or []))


def _handle_timeout_escalate(req, step, now: datetime, info: dict, db: Session) -> str:
    """Pasa el paso a la persona de escalado (sin saltarlo). Si ya se escalo y
    vuelve a caducar, o no hay a quien escalar, se rechaza."""
    # import tardío: ciclo con app.services.approval_engine._base
    from app.services.approval_engine._base import notify_approver
    if step.escalate_to_user_id and not _ya_escalado(req, step):
        db.add(ApprovalDecision(
            request_id=req.id,
            step_order=step.step_order,
            approver_id=step.escalate_to_user_id,
            delegate_to=step.escalate_to_user_id,
            decision="delegated",
            note=_nota(req, db, "aprob.timeout.escalado"),
            decided_at=now,
        ))
        req.step_started_at = now
        req.last_reminder_at = None
        notify_approver(req, step, db, explicit_user_id=step.escalate_to_user_id)
        info["escalated_to"] = step.escalate_to_user_id
        return "escalated"
    _cerrar(req, "rejected", _nota(req, db, "aprob.timeout.rechazado_sin_escalado"), now,
            _actor(req, step, db), db)
    info["rejected"] = True
    return "rejected"


def _handle_timeout_auto_approve(req, step, now: datetime, info: dict, db: Session) -> str:
    firma = _actor(req, step, db)
    if firma is None:
        # Nadie en cuyo nombre aprobar: no se aprueba a ciegas.
        return _handle_timeout_reject(req, step, now, info, db)
    db.add(ApprovalDecision(
        request_id=req.id,
        step_order=step.step_order,
        approver_id=firma.id,
        decision="approved",
        note=_nota(req, db, "aprob.timeout.aprobado"),
        decided_at=now,
        step_ref=step.id,
    ))
    db.flush()
    db.refresh(req)
    info["auto_approved"] = True
    return _siguiente_o_cerrar(req, step, now, _nota(req, db, "aprob.timeout.aprobado"), db)


def _handle_timeout_reject(req, step, now: datetime, info: dict, db: Session) -> str:
    _cerrar(req, "rejected", _nota(req, db, "aprob.timeout.rechazado"), now, _actor(req, step, db), db)
    info["rejected"] = True
    return "rejected"

def _log_timeout_audit_event(req, step, action: str, now: datetime, db: Session) -> None:
    if req.entity_type not in _FINANCIAL_ENTITY_TYPES:
        return
    # D-15 (migración 243): a la auditoría común. La empresa va explícita: se escribe fuera
    # del contexto de la solicitud (revisión multitenant 2026-11b).
    # import tardío: ciclo con app.services.approval_engine._base
    from app.services.approval_engine._base import log_financial_approval_event
    log_financial_approval_event(
        db, req.id, req.entity_type, req.entity_id, "timeout", None, step_order=step.step_order,
        decision=action, note=_nota(req, db, "aprob.timeout.auditoria", accion=action),
        organization_id=req.organization_id,
    )

def _step_is_expired(step, req, now: datetime) -> bool:
    if not step or not step.timeout_hours or not req.step_started_at:
        return False
    inicio = req.step_started_at
    if inicio.tzinfo is None:
        inicio = inicio.replace(tzinfo=timezone.utc)
    # D-01 (FLUJOS_EN_BPM P1): el plazo común (horas de reloj o, con
    # `FLUJOS_PLAZOS_EN_HORARIO_LABORAL`, laborables del calendario SLA de la empresa).
    timeout_at = _plazo(req, inicio, step.timeout_hours)
    return now >= timeout_at


def _plazo(req, desde: datetime, horas) -> datetime:
    return plazo(desde, float(horas), db=object_session(req), org_id=getattr(req, "organization_id", None))

def _toca_recordatorio(step, req, now: datetime) -> bool:
    """`reminder_hours` del paso: se guardaba y nada lo leia (revision 2026-11).

    Se recuerda cada `reminder_hours` desde que empezo el paso (o desde el
    ultimo recordatorio), mientras siga pendiente.
    """
    horas = getattr(step, "reminder_hours", None) if step else None
    desde = req.last_reminder_at or req.step_started_at or req.created_at
    if not horas or desde is None:
        return False
    if desde.tzinfo is None:
        desde = desde.replace(tzinfo=timezone.utc)
    return now >= _plazo(req, desde, horas)


def process_approval_timeouts(db: Session) -> dict:
    """
    Procesa todas las solicitudes de aprobación pendientes y aplica la acción configurada
    (escalar, auto-aprobar o rechazar) para los pasos que superaron su timeout.
    Devuelve un resumen de las acciones realizadas.
    """
    now = datetime.now(timezone.utc)
    counters = {"escalated": 0, "auto_approved": 0, "rejected": 0}
    updated = 0
    details: list = []

    requests = db.query(ApprovalRequest).filter(ApprovalRequest.status == "pending").all()
    for req in requests:
        # Rev. 165: la rama de la etapa actual que sigue esperando (con los
        # pasos que el motor de políticas añadió a la solicitud).
        # import tardío: ciclo con app.services.approval_engine
        from app.services.approval_engine import pasos as _pasos
        etapa_ = _pasos.etapa(_pasos.pasos_de(db, req), req.current_step)
        step = next((s for s in _pasos.ramas_activas(req, etapa_)
                     if not _pasos.es_informativo(s) and not _pasos.rama_satisfecha(req, s, etapa_)),
                    etapa_[0] if etapa_ else None)
        if not _step_is_expired(step, req, now):
            if _toca_recordatorio(step, req, now):
                # import tardío: ciclo con app.services.approval_engine._base
                from app.services.approval_engine._base import notify_approver
                with como_organizacion(db, req.organization_id):
                    notify_approver(req, step, db)
                    req.last_reminder_at = now
                    db.commit()
                counters["reminded"] = counters.get("reminded", 0) + 1
            continue

        action = (step.on_timeout or "escalate").lower()
        info = {"request_id": req.id, "step": step.step_order, "action": action}
        manejador = {"escalate": _handle_timeout_escalate, "auto_approve": _handle_timeout_auto_approve,
                     "reject": _handle_timeout_reject, "auto_reject": _handle_timeout_reject}.get(action)
        if manejador is None:
            continue
        # Cada solicitud en su organizacion. Lo que se aplica a la entidad
        # (revisar un gasto…) confirma por su cuenta, asi que no cabe en un
        # savepoint: si falla se deshace lo pendiente y se sigue con las demas.
        try:
            with como_organizacion(db, req.organization_id):
                bucket = manejador(req, step, now, info, db)
                db.commit()
        except Exception:
            import logging
            db.rollback()
            logging.getLogger(__name__).exception("timeout de la aprobacion %s", req.id)
            continue

        counters[bucket] = counters.get(bucket, 0) + 1
        _log_timeout_audit_event(req, step, action, now, db)
        updated += 1
        details.append(info)

    db.commit()
    return {
        "updated": updated,
        "escalated": counters["escalated"],
        "auto_approved": counters["auto_approved"],
        "rejected": counters["rejected"],
        "details": details,
    }
