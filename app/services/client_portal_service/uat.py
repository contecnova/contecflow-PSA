"""Pruebas de aceptacion (UAT): campanas, casos, resultados e incidencias.

Parte de `app.services.client_portal_service` (auditoria 2026-11, #24): se partio por responsabilidad
sin cambiar el codigo. El paquete reexporta todos los nombres.
"""
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy.orm import Session
from app.models.client_portal import UATSession, UATStatus
from app.models.client_portal import UATTestCase
from app.models.client_portal import UATIssue
from app.models.project import Project as ProjectModel
from sqlalchemy.orm import joinedload

from app.services.client_portal_service.serializacion import uat_out
from app.core.codigos_de_error import ErrorConCodigo
import sqlalchemy as sa
from app.core.codigos_de_error import error
from app.models.project import Project
from app.services.numbering import maximo_numerico, siguiente_codigo


# ── UAT ───────────────────────────────────────────────────────────────────────

def list_uat_client(status: Optional[str], current_client, db: Session) -> list:

    q = db.query(UATSession).options(
        joinedload(UATSession.test_cases), joinedload(UATSession.issues)
    ).filter(
        UATSession.project_id.in_(current_client.get_project_ids())
        if current_client.get_project_ids()
        else UATSession.project_id == None
    )
    if status:
        q = q.filter(UATSession.status == status)
    return [uat_out(s) for s in q.order_by(UATSession.created_at.desc()).all()]


def list_uat_team(project_id: Optional[str], db: Session) -> list:

    q = db.query(UATSession).options(
        joinedload(UATSession.test_cases),
        joinedload(UATSession.issues),
        joinedload(UATSession.project)
    )
    if project_id:
        q = q.filter(UATSession.project_id == project_id)
    result = []
    for s in q.order_by(UATSession.created_at.desc()).all():
        d = uat_out(s)
        d["project_name"] = s.project.name if s.project else "—"
        result.append(d)
    return result


def create_uat_for_project(project_id: str, payload, db: Session) -> dict:

    # Auditoría 22-11-2026 (M62): secuencia segura de la empresa del proyecto.
    org = db.query(Project.organization_id).filter(Project.id == project_id).scalar()
    codigo = siguiente_codigo(db, "portal_uat_session", prefijo="UAT-", relleno=3, org_id=org,
                              maximo_existente=lambda: maximo_numerico(
                                  c for (c,) in db.query(UATSession.code).join(
                                      Project, Project.id == UATSession.project_id).filter(
                                      Project.organization_id == org)))
    session = UATSession(project_id=project_id, code=codigo, **payload.model_dump())
    db.add(session)
    db.commit()
    db.refresh(session)
    return uat_out(session)


def editar_uat(uat_id: str, cambios: dict, current_user, db: Session) -> dict:
    """El equipo corrige una sesión que el cliente aún no ha firmado (la firmada es evidencia)."""
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    s = db.query(UATSession).options(joinedload(UATSession.test_cases), joinedload(UATSession.issues)) \
        .filter(UATSession.id == uat_id).first()
    if s is None:
        raise error(404, "uat_no_encontrada")
    if s.completed_at is not None:
        raise error(409, "documento_ya_firmado")
    desde = cambios.get("available_from", s.available_from)
    hasta = cambios.get("deadline", s.deadline)
    if desde and hasta and hasta < desde:
        raise error(422, "valor_no_valido", valor=str(hasta))
    # Las credenciales van cifradas en la base: en la auditoría solo consta que cambiaron.
    visibles = [c for c in cambios if c != "test_credentials"]
    antes = {c: str(getattr(s, c) or "") for c in visibles}
    for campo, valor in cambios.items():
        setattr(s, campo, valor)
    audit_log(db, current_user, "UPDATE", "uat_sessions", s.id, s.code, old_values=antes,
              new_values={c: str(getattr(s, c) or "") for c in visibles},
              metadata={"credenciales_cambiadas": "test_credentials" in cambios})
    db.commit()
    db.refresh(s)
    return uat_out(s)


def add_test_case(uat_id: str, payload, db: Session) -> dict:

    tc = UATTestCase(session_id=uat_id, **payload.model_dump())
    db.add(tc)
    db.commit()
    db.refresh(tc)
    return {"id": tc.id, "title": tc.title}


#: Resultados con los que el cliente cierra una UAT y estados válidos de un caso (los del modelo).
_RESULTADOS_DE_CIERRE = (UATStatus.passed.value, UATStatus.failed.value, UATStatus.conditional.value)
_ESTADOS_DE_CASO = ("pending", "passed", "failed", "skipped")
_ESTADOS_DE_INCIDENCIA = ("open", "fixed", "deferred", "wontfix")


def submit_uat_result(uat_id: str, payload, current_client, db: Session) -> dict:
    # 29-11-2026 (revisión multitenant, portal): firmar la UAT es aprobar un entregable.
    if not getattr(current_client, "can_approve_deliverables", True):
        raise error(403, "sin_permiso")

    session = db.query(UATSession).options(
        joinedload(UATSession.test_cases)
    ).filter(
        UATSession.id == uat_id,
        UATSession.project_id.in_(current_client.get_project_ids())
        if current_client.get_project_ids()
        else UATSession.project_id == None
    ).first()
    if not session:
        raise ErrorConCodigo("uat_no_encontrada")
    # PENDIENTE 17 (06-12-2026): un resultado que no es de cierre ya no cuenta como `passed`.
    if payload.result not in _RESULTADOS_DE_CIERRE:
        raise ErrorConCodigo("uat_resultado_no_valido")
    session.client_result = payload.result
    session.client_notes = payload.notes
    session.status = UATStatus(payload.result)
    session.completed_at = datetime.now(timezone.utc)
    session.client_signed_by = current_client.id
    session.client_signed_at = datetime.now(timezone.utc)
    if payload.test_cases:
        for tc_data in payload.test_cases:
            datos = tc_data if isinstance(tc_data, dict) else tc_data.model_dump(exclude_none=True)
            tc = next((t for t in session.test_cases if t.id == datos.get("id")), None)
            if tc:
                if datos.get("status") is not None and datos["status"] not in _ESTADOS_DE_CASO:
                    raise ErrorConCodigo("uat_resultado_no_valido")
                tc.status = datos.get("status", tc.status)
                tc.actual_result = datos.get("actual_result", tc.actual_result)
                tc.notes = datos.get("notes", tc.notes)
                tc.tested_at = datetime.now(timezone.utc)
    db.commit()
    return uat_out(session)


def report_uat_issue(uat_id: str, payload, current_client, db: Session) -> dict:

    accessible = current_client.get_project_ids()
    session = db.query(UATSession).filter(
        UATSession.id == uat_id,
        UATSession.project_id.in_(accessible) if accessible else sa.false(),
    ).first()
    if not session:
        raise ErrorConCodigo("sin_acceso_uat")
    issue = UATIssue(session_id=uat_id, reported_by=current_client.id, **payload.model_dump())
    db.add(issue)
    db.commit()
    db.refresh(issue)
    return {"id": issue.id, "title": issue.title}


def update_uat_issue(issue_id: str, status: str, current_user, db: Session) -> dict:
    """Actualiza el estado de una incidencia de UAT (equipo interno).

    current_user es OBLIGATORIO: sin acotar por organización, un manager de la
    organización A podía cambiar el estado de una incidencia de la organización B
    conociendo su id (auditoría 2026-08, docs/AUDIT_2026_08_SECOND_PASS.md §7).

    El scoping va por session -> project -> organization, no por
    UATIssue.organization_id: esa columna existe pero NO se rellena al crear la
    incidencia, así que filtrar por ella dejaría fuera todas las filas.
    Mismo criterio que `respond_to_fr`.
    """
    issue = db.query(UATIssue).filter(UATIssue.id == issue_id).first()
    if not issue:
        raise ErrorConCodigo("incidencia_no_encontrada")

    if getattr(current_user, "organization_id", None) and not getattr(current_user, "is_superadmin", False):
        owner_org = (
            db.query(ProjectModel.organization_id)
            .join(UATSession, UATSession.project_id == ProjectModel.id)
            .filter(UATSession.id == issue.session_id)
            .scalar()
        )
        if owner_org and owner_org != current_user.organization_id:
            raise ErrorConCodigo("incidencia_no_encontrada")
    if status not in _ESTADOS_DE_INCIDENCIA:
        raise ErrorConCodigo("estado_no_valido")
    anterior = issue.status
    issue.status = status
    issue.fixed_at = datetime.now(timezone.utc) if status == "fixed" else None
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    audit_log(db, current_user, "UPDATE", "uat_issues", issue.id, issue.title,
              old_values={"status": anterior}, new_values={"status": status})
    db.commit()
    return {"ok": True}
