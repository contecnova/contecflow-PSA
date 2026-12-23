"""Registro de auditoria (consulta, estadisticas, exportacion firmada) y permisos por proyecto.

Parte de `app.services.enterprise_service` (auditoria 2026-11, #24): se partio por responsabilidad
sin cambiar el codigo. El paquete reexporta todos los nombres.
"""
from __future__ import annotations

from datetime import datetime
from sqlalchemy import func
from sqlalchemy.orm import Session
from app.models.enterprise import AuditLog
from app.models.enterprise import ProjectPermission, ProjectPermissionLevel
from app.models.project import Project
from app.models.user import User
from app.services.audit import audit_log
from app.services.notifications import notify_user
from datetime import timedelta
from datetime import datetime as _dt
from sqlalchemy.orm import joinedload
from app.core import timeutil
from app.core.codigos_de_error import ErrorConCodigo, error
from app.services.textos_de_salida import texto
from app.services.textos_de_salida import rotulo, texto_para
from app.services.formato_regional import idioma_de_salida
import json as _json
from app.db import cadena_auditoria


def compute_audit_stats(db: Session, days: float, desde: datetime | None = None,
                        hasta: datetime | None = None) -> dict:
    """Resumen del registro de auditoria.

    Periodo libre (16-11-2026): con `desde`/`hasta` la ventana es `[desde, hasta)`;
    sin ellos, los ultimos `days` dias. `period_days` es la duracion en dias.
    """
    since = desde or timeutil.utcnow_aware() - timedelta(days=days)
    ventana = [AuditLog.created_at >= since, *([AuditLog.created_at < hasta] if hasta is not None else [])]

    # PENDIENTE 60 (caso 10): contado en SQL (`GROUP BY`, 4 consultas de pocas filas). Antes se cargaban
    # todas las filas del periodo con sus valores antiguos y nuevos: 60 000 objetos y 2,7 s en un año de
    # una empresa mediana. Empates: por nombre (antes, en el orden en que llegaban, que no era fijo).
    def _top(columna, *filtro) -> dict:
        n = func.count(AuditLog.id)
        filas = (db.query(columna, n).filter(*ventana, *filtro).group_by(columna)
                 .order_by(n.desc(), columna).limit(10).all())
        return {k: c for k, c in filas}

    return {
        "total_events": db.query(func.count(AuditLog.id)).filter(*ventana).scalar() or 0,
        "period_days": days,
        "by_action": _top(AuditLog.action),
        "by_resource": _top(AuditLog.resource),
        "top_users": _top(AuditLog.user_name, AuditLog.user_name.isnot(None), AuditLog.user_name != ""),
    }


# ── Audit log ─────────────────────────────────────────────────────────────────

def get_audit_log(db: Session, resource, resource_id, user_id, action, date_from, date_to, page, page_size) -> dict:
    q = db.query(AuditLog)
    if resource:    q = q.filter(AuditLog.resource == resource)
    if resource_id: q = q.filter(AuditLog.resource_id == resource_id)
    if user_id:     q = q.filter(AuditLog.user_id == user_id)
    if action:      q = q.filter(AuditLog.action == action.upper())
    if date_from:   q = q.filter(AuditLog.created_at >= date_from)
    if date_to:     q = q.filter(AuditLog.created_at <= _dt.combine(date_to, _dt.max.time()))
    total = q.count()
    logs = q.order_by(AuditLog.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return {
        "total": total, "page": page, "pages": -(-total // page_size),
        "logs": [{
            "id": l.id, "user_name": l.user_name, "ip_address": l.ip_address,
            "action": l.action, "resource": l.resource,
            "resource_id": l.resource_id, "resource_name": l.resource_name,
            "old_values": _json.loads(l.old_values) if l.old_values else None,
            "new_values": _json.loads(l.new_values) if l.new_values else None,
            "created_at": str(l.created_at)[:19],
        } for l in logs],
    }


# ── Project Permissions ───────────────────────────────────────────────────────

def get_project_permissions(project_id: str, db: Session) -> list:
    perms = db.query(ProjectPermission).options(
        joinedload(ProjectPermission.user)
    ).filter(
        ProjectPermission.project_id == project_id,
        ProjectPermission.is_active == True,
    ).all()
    return [{
        "id": p.id, "user_id": p.user_id,
        "user_name": p.user.full_name if p.user else None,
        "user_email": p.user.email if p.user else None,
        "user_role": p.user.role if p.user else None,
        "level": p.level, "can_see_financials": p.can_see_financials,
        "can_see_rates": p.can_see_rates, "can_export": p.can_export,
        "granted_by": p.granted_by,
        "granted_at": str(p.granted_at)[:10] if p.granted_at else None,
        "expires_at": str(p.expires_at)[:10] if p.expires_at else None,
        "note": p.note,
    } for p in perms]


def grant_project_permission(project_id: str, payload, current_user, db: Session) -> dict:
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise ErrorConCodigo("no_encontrado", detail="Proyecto no encontrado", que="proyecto")
    existing = db.query(ProjectPermission).filter(
        ProjectPermission.project_id == project_id,
        ProjectPermission.user_id == payload.user_id,
        ProjectPermission.is_active == True,
    ).first()
    if existing:
        for k, v in payload.model_dump(exclude_unset=True).items():
            setattr(existing, k, v)
    else:
        existing = ProjectPermission(project_id=project_id, granted_by=current_user.id, **payload.model_dump())
        db.add(existing)
    audit_log(db, current_user, "GRANT_PERMISSION", "projects", project_id, project.name,
              new_values={"user_id": payload.user_id, "level": payload.level})
    db.commit()
    user = db.query(User).filter(User.id == payload.user_id).first()
    if user:
        notify_user(db, user.id, "system",
                    texto_para(db, "proyecto.acceso_concedido", user_id=user.id, proyecto=project.name),
                    texto_para(db, "proyecto.acceso_concedido_cuerpo", user_id=user.id, persona=current_user.full_name,
                               nivel=rotulo("proyecto.nivel", payload.level, idioma_de_salida(db, user_id=user.id))),
                    resource="projects", resource_id=project_id, action_url="/projects")
        db.commit()
    return {"ok": True}


def update_project_permission(project_id: str, permission_id: str, payload, db: Session, current_user=None) -> dict:
    perm = db.query(ProjectPermission).filter(
        ProjectPermission.id == permission_id,
        ProjectPermission.project_id == project_id,
        ProjectPermission.is_active == True,
    ).first()
    if not perm:
        raise ValueError("not_found")
    cambios = payload.model_dump(exclude_unset=True)
    # PENDIENTE 90: un nivel que no existe (o vacío) llegaba a la columna y la petición acababa en 500.
    if "level" in cambios:
        try:
            cambios["level"] = ProjectPermissionLevel(cambios["level"])
        except ValueError:
            raise error(400, "valor_no_valido", detail=f"Nivel inválido: {cambios['level']}", valor=cambios["level"])
    antes = {k: getattr(perm, k) for k in cambios}
    for k, v in cambios.items():
        setattr(perm, k, v)
    if current_user is not None:
        # Cambiar el nivel es un cambio de privilegios: con su valor de antes y el de después, como conceder y revocar.
        audit_log(db, current_user, "UPDATE_PERMISSION", "projects", project_id,
                  old_values={"user_id": perm.user_id, **{k: str(getattr(v, "value", v)) for k, v in antes.items()}},
                  new_values={"user_id": perm.user_id, **{k: str(getattr(v, "value", v)) for k, v in cambios.items()}})
    db.commit()
    return {"ok": True}


def revoke_project_permission(project_id: str, permission_id: str, current_user, db: Session) -> dict:
    perm = db.query(ProjectPermission).filter(
        ProjectPermission.id == permission_id,
        ProjectPermission.project_id == project_id,
        ProjectPermission.is_active == True,
    ).first()
    if not perm:
        raise ValueError("not_found")
    audit_log(db, current_user, "REVOKE_PERMISSION", "projects", project_id,
              new_values={"user_id": perm.user_id})
    perm.is_active = False
    db.commit()
    return {"ok": True, "message": texto("ok.permiso_revocado")}


def exportar_cadena_de_auditoria(db: Session, current_user) -> dict:
    """Exportacion firmada del registro de auditoria; deja traza de la exportacion y confirma."""
    # import tardío: los tests sustituyen `get_runtime_int`
    from app.services.settings_service import get_runtime_int
    limite = int(get_runtime_int(db, "AUDIT_EXPORT_MAX_ROWS", current_user.organization_id) or 0) or 1
    doc = cadena_auditoria.exportar(db, current_user.organization_id, limite)
    audit_log(db, current_user, "EXPORT", "audit_chain", resource_name="signed export",
              metadata={"rows": len(doc["entries"]), "head": doc["head"], "ok": doc["verification"]["ok"]})
    db.commit()
    return doc
