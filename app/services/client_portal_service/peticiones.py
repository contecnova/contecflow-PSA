"""Peticiones de funcionalidad del cliente y las peticiones de cambio que generan.

Parte de `app.services.client_portal_service` (auditoria 2026-11, #24): se partio por responsabilidad
sin cambiar el codigo. El paquete reexporta todos los nombres.
"""
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy.orm import Session
from app.models.billing_reports import ApprovalRequest
from app.models.client_portal import ClientUser
from app.models.client_portal import FeatureRequest, FeatureRequestStatus
from app.models.project import Project as ProjectModel
from app.models.resources import ChangeRequest, ChangeRequestStatus
from app.models.resources import ChangeRequestImpact
from app.services.approval_workflows import find_default_workflow
from app.services.notifications import publish_user_notification
from sqlalchemy.orm import joinedload
from app.core.background import spawn

from app.services.client_portal_service.serializacion import etiqueta, fr_out
from app.services.client_portal_service.autenticacion import logger
from app.core.codigos_de_error import ErrorConCodigo
import uuid
from app.core.codigos_de_error import error
from app.models.enterprise import AuditLog
from app.models.project import Project, Project as _Proyecto
from app.services.numbering import maximo_numerico, siguiente_codigo
from app.services.textos_de_salida import texto


# ── Feature Requests ──────────────────────────────────────────────────────────

def list_feature_requests(status: Optional[str], current_client, db: Session) -> list:

    accessible = current_client.get_project_ids()
    q = db.query(FeatureRequest).filter(
        FeatureRequest.project_id.in_(accessible) if len(accessible) > 1
        else FeatureRequest.project_id == accessible[0] if accessible
        else FeatureRequest.project_id == None
    )
    if status:
        q = q.filter(FeatureRequest.status == status)
    frs = q.order_by(FeatureRequest.submitted_at.desc()).all()
    result = []
    for f in frs:
        item = fr_out(f, getattr(current_client, "language", None))
        # Auditoria 2026-11: `str()` de un enum de texto da «FeatureRequestStatus.new»
        # en Python 3.12: nunca coincidia y el cliente no podia editar ni retirar.
        item["can_edit_by_client"] = f.client_id == current_client.id and getattr(f.status, "value", f.status) in {
            FeatureRequestStatus.new.value, FeatureRequestStatus.reviewing.value,
        }
        result.append(item)
    return result


def list_all_feature_requests(
    project_id: Optional[str], client_id: Optional[str],
    client_org_id: Optional[str], status: Optional[str],
    current_user, db: Session
) -> list:

    q = db.query(FeatureRequest).options(
        joinedload(FeatureRequest.client), joinedload(FeatureRequest.project)
    )
    if getattr(current_user, "organization_id", None) and not getattr(current_user, "is_superadmin", False):
        q = q.filter(FeatureRequest.project.has(ProjectModel.organization_id == current_user.organization_id))
    if project_id:
        q = q.filter(FeatureRequest.project_id == project_id)
    if client_id:
        q = q.filter(FeatureRequest.client_id == client_id)
    if client_org_id:
        q = q.filter(FeatureRequest.client.has(ClientUser.client_org_id == client_org_id))
    if status:
        q = q.filter(FeatureRequest.status == status)
    frs = q.order_by(FeatureRequest.submitted_at.desc()).all()
    crs = _peticiones_de_cambio(db, frs)
    result = []
    for f in frs:
        d = fr_out(f)
        d["project_name"] = f.project.name if f.project else "—"
        d["client_name"] = f.client.full_name if f.client else "—"
        d.update(_detalle_de_cr(crs.get(getattr(f, "change_request_id", None))))
        result.append(d)
    return result


def _peticiones_de_cambio(db: Session, frs) -> dict:
    """Las CR enlazadas a `frs`, en una consulta, por id."""
    ids = {f.change_request_id for f in frs if getattr(f, "change_request_id", None)}
    if not ids:
        return {}
    return {cr.id: cr for cr in db.query(ChangeRequest).filter(ChangeRequest.id.in_(ids)).all()}


def _detalle_de_cr(cr, idioma=None) -> dict:
    """Lo que el modal de detalle de CR del equipo lee de la peticion.

    Auditoria 2026-11: el modal pintaba impacto, coste, plazo, notas y fechas de
    la CR y `fr_out` no los mandaba, asi que salian siempre como «—». Solo va en
    el listado del equipo: las notas de resolucion son internas y `fr_out` lo
    usa tambien el portal del cliente.
    """
    if cr is None:
        return {}
    impacto = getattr(cr.impact, "value", cr.impact)
    return {
        "impact": impacto,
        "impact_label": etiqueta("cr_impacto", impacto, idioma),
        "cost_impact": cr.cost_impact,
        "schedule_impact_days": cr.schedule_impact_days,
        "resolution_notes": cr.resolution_notes,
        "approved_at": str(cr.approved_at) if cr.approved_at else None,
        "implemented_at": str(cr.implemented_at) if cr.implemented_at else None,
    }


def create_feature_request(payload, current_client, db: Session) -> dict:

    if not current_client.can_request_changes:
        raise ErrorConCodigo("sin_permiso_cambios")
    accessible = current_client.get_project_ids()
    target_project_id = getattr(payload, "project_id", None) or (accessible[0] if accessible else None)
    if not target_project_id:
        raise ErrorConCodigo("sin_proyecto_para_solicitudes")
    if target_project_id not in accessible:   # A15: sin proyectos, ninguno
        raise ErrorConCodigo("sin_acceso_proyecto")
    # Auditoría 22-11-2026 (M62): secuencia segura por empresa (antes `max(code)`
    # de texto por proyecto: FR-999 > FR-1000 y carreras entre dos altas).
    org_fr = db.query(_Proyecto.organization_id).filter(_Proyecto.id == target_project_id).scalar()
    fr_code = siguiente_codigo(db, "portal_feature_request", prefijo="FR-", relleno=3, org_id=org_fr,
                               maximo_existente=lambda: maximo_numerico(
                                   c for (c,) in db.query(FeatureRequest.code).join(
                                       _Proyecto, _Proyecto.id == FeatureRequest.project_id).filter(
                                       _Proyecto.organization_id == org_fr)))
    fr_data = payload.model_dump()
    fr_data.pop("project_id", None)
    fr = FeatureRequest(
        code=fr_code,
        project_id=target_project_id,
        client_id=current_client.id,
        **fr_data,
    )
    db.add(fr)
    db.commit()
    db.refresh(fr)
    return fr_out(fr, getattr(current_client, "language", None))


def update_feature_request(fr_id: str, payload, current_client, db: Session) -> dict:

    accessible = current_client.get_project_ids()
    fr = db.query(FeatureRequest).filter(
        FeatureRequest.id == fr_id,
        FeatureRequest.client_id == current_client.id,
        FeatureRequest.project_id.in_(accessible) if accessible else FeatureRequest.project_id == None,
    ).first()
    if not fr:
        raise ErrorConCodigo("solicitud_no_encontrada")
    if getattr(fr.status, "value", fr.status) not in {FeatureRequestStatus.new.value, FeatureRequestStatus.reviewing.value}:
        raise ErrorConCodigo("solicitud_no_editable")
    data = payload.model_dump(exclude_unset=True)
    target_project_id = data.pop("project_id", None)
    if target_project_id is not None:
        if target_project_id not in accessible:   # A15
            raise ErrorConCodigo("sin_acceso_proyecto")
        fr.project_id = target_project_id
    for key, value in data.items():
        setattr(fr, key, value)
    db.commit()
    db.refresh(fr)
    item = fr_out(fr, getattr(current_client, "language", None))
    item["can_edit_by_client"] = True
    return item


def withdraw_feature_request(fr_id: str, reason: Optional[str], current_client, db: Session) -> dict:

    accessible = current_client.get_project_ids()
    fr = db.query(FeatureRequest).filter(
        FeatureRequest.id == fr_id,
        FeatureRequest.client_id == current_client.id,
        FeatureRequest.project_id.in_(accessible) if accessible else FeatureRequest.project_id == None,
    ).first()
    if not fr:
        raise ErrorConCodigo("solicitud_no_encontrada")
    if getattr(fr.status, "value", fr.status) not in {FeatureRequestStatus.new.value, FeatureRequestStatus.reviewing.value}:
        raise ErrorConCodigo("solicitud_no_retirable")
    fr.status = FeatureRequestStatus.rejected
    fr.client_approved = False
    fr.client_rejection_reason = reason or "Retirada por el cliente desde el portal"
    fr.client_approved_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(fr)
    return fr_out(fr)


#: Estado de la solicitud → estado de la petición de cambio enlazada.
#: Auditoría 2026-09 (hallazgo 18): eran tres `elif` seguidos. Los estados que
#: no están aquí **no tocan** la petición de cambio, y eso es deliberado: una
#: solicitud en revisión no cambia nada aguas abajo.
_ESTADO_DE_CR_SEGUN_FR = {
    FeatureRequestStatus.in_development: ChangeRequestStatus.approved,
    FeatureRequestStatus.done: ChangeRequestStatus.implemented,
    FeatureRequestStatus.rejected: ChangeRequestStatus.rejected,
}


def _acotar_fr_a_la_organizacion(fr, current_user, db: Session) -> None:
    """Comprueba que la solicitud es de un proyecto de quien pregunta.

    Se responde «no encontrada» y no «prohibido»: un 403 confirmaría que esa
    solicitud existe en otra organización.
    """
    if not getattr(current_user, "organization_id", None):
        return
    if getattr(current_user, "is_superadmin", False):
        return
    proyecto = db.query(ProjectModel).filter(ProjectModel.id == fr.project_id).first()
    if not proyecto or proyecto.organization_id != current_user.organization_id:
        raise ErrorConCodigo("solicitud_no_encontrada")


def _avisar_del_cambio_de_estado(fr, cr) -> None:
    """Notifica al cliente por WebSocket. Un fallo aquí no tumba la respuesta."""
    try:
        # `spawn` conserva la referencia (auditoría 2026-08, P2-15): sin ella el
        # recolector podía descartar la notificación antes de enviarse.
        spawn(publish_user_notification(str(fr.client_id), {
            "type": "cr_state_changed",
            "feature_request_id": fr.id,
            "change_request_id": getattr(fr, "change_request_id", None),
            "fr_status": fr.status,
            "cr_status": cr.status if cr else None,
            "title": fr.title,
            "ts": datetime.now(timezone.utc).isoformat(),
        }), name="portal-notif")
    except Exception as e:
        logger.warning(f"No se pudo enviar notificación WS: {e}")


def _llevar_cr_al_estado_del_equipo(fr, cr, current_user, db: Session) -> None:
    """La CR enlazada sigue la decisión del EQUIPO, con su actor (22-11-2026).

    Antes `_ESTADO_DE_CR_SEGUN_FR` la ponía aprobada sin pasar por su
    aprobación. Ahora: con la CR pendiente en la bandeja, iniciar desarrollo o
    rechazar devuelve 409 (se decide allí); sin solicitud en la bandeja, la
    revisión la firma quien responde (`reviewed_by`/`approved_by`), nunca el cliente.
    """
    from app.services import change_service
    # import tardío: ciclo con app.services.approval_engine
    from app.services.approval_engine import fuentes
    estado_cr = getattr(cr.status, "value", cr.status)
    estado_fr = getattr(fr.status, "value", fr.status)
    if estado_fr in ("in_development", "rejected") and estado_cr in ("submitted", "under_review"):
        if fuentes.estado(db, "change_request", cr.id) == "pending":
            raise ErrorConCodigo("cr_pendiente_de_aprobacion")
        change_service.review_change_request(db, cr, approved=estado_fr == "in_development",
                                             reviewer_id=current_user.id,
                                             resolution_notes=getattr(fr, "pm_response", None)
                                             or "Revisada al responder la solicitud del portal")
    elif estado_fr == "done" and estado_cr == "approved":
        cr.status = ChangeRequestStatus.implemented
        cr.implemented_at = datetime.now(timezone.utc).date()


def respond_to_fr(fr_id: str, payload, current_user, db: Session) -> dict:
    """Responde a una solicitud de funcionalidad del portal de cliente (decisión del equipo)."""
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    fr = db.query(FeatureRequest).filter(FeatureRequest.id == fr_id).first()
    if not fr:
        raise ErrorConCodigo("solicitud_no_encontrada")
    _acotar_fr_a_la_organizacion(fr, current_user, db)
    if getattr(payload, "status", None) == "approved":
        # Solo el cliente aprueba su presupuesto (/decide).
        raise ErrorConCodigo("solicitud_no_editable")
    estado_previo = getattr(fr.status, "value", fr.status)

    # Presupuestar sin explicar el presupuesto deja al cliente con una cifra y
    # ningún motivo.
    if payload.status == "estimated" and not payload.pm_response:
        raise ErrorConCodigo("campo_obligatorio", detail="pm_response es obligatorio para presupuestar una solicitud", campo="pm_response")

    for clave, valor in payload.model_dump(exclude_unset=True, exclude_none=True).items():
        setattr(fr, clave, valor)

    cr = None
    if fr.change_request_id:
        cr = db.query(ChangeRequest).filter(ChangeRequest.id == fr.change_request_id).first()
        if cr:
            _llevar_cr_al_estado_del_equipo(fr, cr, current_user, db)

    audit_log(db, current_user, "FEATURE_REQUEST_RESPOND", "feature_requests", fr.id, fr.title,
              old_values={"status": estado_previo},
              new_values={"status": getattr(fr.status, "value", fr.status), "estimated_cost": fr.estimated_cost},
              metadata={"actor_kind": "team"})
    db.commit()
    db.refresh(fr)
    _avisar_del_cambio_de_estado(fr, cr)
    return fr_out(fr)


def _next_cr_code(project_id: str, db: Session) -> str:
    """Auditoría 22-11-2026 (M62): secuencia segura de la empresa del proyecto
    (antes `max(code)` de texto por proyecto, con carrera).

    30-11-2026 (docs/NUMERACION.md): la MISMA secuencia que el resto de altas de cambios
    (`change_service._next_code`, entidad `change_request`) en la empresa del proyecto. Antes el portal
    tenía la suya (`portal_change_request`) y dos cambios podían salir con el mismo `CR-`."""
    # import tardío: ciclo con app.services.change_service
    from app.services.change_service import _next_code
    org = db.query(Project.organization_id).filter(Project.id == project_id).scalar()
    return _next_code(db, org_id=org)


def _solicitante_interno(fr, db: Session) -> Optional[str]:
    """Quien pide internamente la CR que nace del portal (PENDIENTE 17, 06-12-2026).

    El cliente no es un usuario interno: antes la solicitud de aprobación se creaba con `requested_by=None` y un
    flujo «por responsable» no encontraba aprobador (se quedaba pendiente para siempre) y la SoD no tenía a quién
    comparar. Ahora: el jefe del proyecto; si no tiene, quien presupuestó la solicitud (su respuesta auditada).
    """
    pm = db.query(ProjectModel.pm_id).filter(ProjectModel.id == fr.project_id).scalar()
    if pm:
        return pm
    fila = (db.query(AuditLog.user_id)
            .filter(AuditLog.resource == "feature_requests", AuditLog.resource_id == fr.id,
                    AuditLog.action == "FEATURE_REQUEST_RESPOND", AuditLog.user_id.isnot(None))
            .order_by(AuditLog.created_at.desc()).first())
    return fila[0] if fila else None


def _create_cr_from_fr(fr, db: Session):
    """Create a ChangeRequest mirroring a FeatureRequest and the matching approval request."""

    solicitante = _solicitante_interno(fr, db)

    # 22-11-2026: la CR nace ENVIADA. La aprobación del cliente no es la aprobación
    # interna de Control de cambios: esa la decide el equipo (bandeja o Cambios).
    cr = ChangeRequest(
        id=str(uuid.uuid4()),
        code=_next_cr_code(fr.project_id, db),
        project_id=fr.project_id,
        title=fr.title,
        description=fr.description,
        justification=fr.business_justification,
        impact=ChangeRequestImpact[fr.priority] if fr.priority else ChangeRequestImpact.medium,
        cost_impact=fr.estimated_cost,
        schedule_impact_days=fr.estimated_delivery_weeks * 7 if fr.estimated_delivery_weeks else None,
        scope_impact=fr.affected_area,
        status=ChangeRequestStatus.submitted,
        submitted_at=datetime.now(timezone.utc),
        requested_by=solicitante,
    )
    db.add(cr)
    db.flush()
    fr.change_request_id = cr.id
    wf = find_default_workflow("change_request", db)
    if wf:
        db.add(ApprovalRequest(
            id=str(uuid.uuid4()),
            workflow_id=wf.id,
            entity_type="change_request",
            entity_id=cr.id,
            entity_summary=cr.title,
            requested_by=solicitante,
            current_step=1,
            status="pending",
        ))
    return cr


def _apply_client_fr_approval(fr, db: Session) -> None:
    """El cliente aprueba su presupuesto: la solicitud queda «aprobada por el cliente» y
    la CR se crea (o se deja) ENVIADA para la aprobación interna. Antes se ponía
    aprobada: la decisión del cliente valía como la del equipo (22-11-2026)."""
    fr.status = FeatureRequestStatus.approved
    if not fr.change_request_id:
        _create_cr_from_fr(fr, db)
    db.commit()


def _apply_client_fr_rejection(fr, db: Session) -> None:
    """El cliente rechaza el presupuesto: la solicitud queda rechazada y su CR, si aún no se ha decidido, también.

    PENDIENTE 17 (06-12-2026): antes la CR pasaba a `rejected` aunque ya estuviera aprobada o implementada (se perdía
    lo hecho) y la solicitud de aprobación de la bandeja seguía pendiente. Ahora una CR aprobada o implementada no se
    toca (409 `cr_ya_decidida`) y la aprobación pendiente se cancela con su rastro.
    """
    if fr.change_request_id:
        cr = db.query(ChangeRequest).filter(ChangeRequest.id == fr.change_request_id).first()
        if cr:
            estado = getattr(cr.status, "value", cr.status)
            if estado in ("approved", "implemented"):
                raise ErrorConCodigo("cr_ya_decidida")
            if estado != "rejected":
                cr.status = ChangeRequestStatus.rejected
                _cancelar_aprobacion_pendiente(cr, db)
    fr.status = FeatureRequestStatus.rejected


def _cancelar_aprobacion_pendiente(cr, db: Session) -> None:
    # import tardío: ciclo con app.services.approval_engine._base
    from app.services.approval_engine._base import log_financial_approval_event
    for req in (db.query(ApprovalRequest)
                .filter(ApprovalRequest.entity_type == "change_request", ApprovalRequest.entity_id == cr.id,
                        ApprovalRequest.status == "pending").all()):
        req.status = "cancelled"
        req.completed_at = datetime.now(timezone.utc)
        log_financial_approval_event(db=db, request_id=req.id, entity_type=req.entity_type,
                                     entity_id=req.entity_id, action="cancelled", actor_user_id=None,
                                     step_order=req.current_step, note=texto("aprob.portal.presupuesto_rechazado"),
                                     organization_id=getattr(cr, "organization_id", None))


def client_decide_fr(fr_id: str, payload, current_client, db: Session) -> dict:
    # 29-11-2026 (revisión multitenant, portal): aceptar un presupuesto crea un CR;
    # solo quien tiene permiso de aprobar (antes bastaba con ver el proyecto).
    if not getattr(current_client, "can_approve_deliverables", True):
        raise error(403, "sin_permiso")
    accessible = current_client.get_project_ids()
    fr = db.query(FeatureRequest).filter(
        FeatureRequest.id == fr_id,
        FeatureRequest.project_id.in_(accessible) if accessible else FeatureRequest.project_id == None
    ).first()
    if not fr:
        raise ErrorConCodigo("solicitud_no_encontrada")
    if fr.status != FeatureRequestStatus.estimated:
        raise ErrorConCodigo("solicitud_sin_estimacion")
    fr.client_approved = payload.approved
    fr.client_approved_at = datetime.now(timezone.utc)
    fr.client_rejection_reason = payload.reason
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    audit_log(db, None, "FEATURE_REQUEST_CLIENT_DECISION", "feature_requests", fr.id, fr.title,
              new_values={"approved": bool(payload.approved), "reason": payload.reason},
              metadata={"actor_kind": "client", "client_user_id": current_client.id,
                        "client_name": getattr(current_client, "full_name", None)})
    if payload.approved:
        _apply_client_fr_approval(fr, db)
    else:
        _apply_client_fr_rejection(fr, db)
    db.commit()
    return fr_out(fr)
