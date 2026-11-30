"""
audit.py — Centralized audit logging service.

Usage in any endpoint:
    from app.services.audit import audit_log
    audit_log(db, user, "UPDATE", "projects", project.id, project.name,
              old_values={"status": "planning"}, new_values={"status": "active"})
"""
import json
from typing import Optional
from sqlalchemy.orm import Session
from app.models.enterprise import AuditLog
from app.models.user import User


def audit_log(
    db: Session,
    user: Optional[User],
    action: str,
    resource: str,
    resource_id: Optional[str] = None,
    resource_name: Optional[str] = None,
    old_values: Optional[dict] = None,
    new_values: Optional[dict] = None,
    metadata: Optional[dict] = None,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
    *,
    organization_id: Optional[str] = None,
    user_id: Optional[str] = None,
    user_name: Optional[str] = None,
    action_literal: bool = False,
) -> AuditLog:
    """
    Write an audit log entry. Call this on every significant state change.

    Actions: CREATE, UPDATE, DELETE, LOGIN, LOGOUT, EXPORT, APPROVE,
             REJECT, SUBMIT, ASSIGN, ESCALATE, VIEW_FINANCIAL

    D-15 (duplicados, 30-11-2026): las bitacoras que eran auditoria de verdad
    (ajustes, GRC, conversaciones del portal) escriben aqui. Para ellas:
    `organization_id` explicita (si no, la sella la sesion), `user_id` y
    `user_name` cuando no hay objeto `User` a mano, y `action_literal` para
    guardar la accion tal cual (sin pasarla a mayusculas).
    """
    suplantador = (getattr(db, "info", None) or {}).get("suplantado_por")
    if suplantador:
        # «Entrar como» (revision multitenant 2026-11b): la accion figura a nombre
        # del usuario suplantado, y aqui queda quien la hizo de verdad.
        metadata = {**(metadata or {}), "impersonated_by": suplantador}
    entry = AuditLog(
        organization_id=organization_id,
        user_id=user.id if user else user_id,
        user_name=user.full_name if user else (user_name or "System"),
        action=(action if action_literal else action.upper())[:50],
        resource=resource,
        resource_id=resource_id,
        resource_name=resource_name,
        old_values=json.dumps(old_values, default=str) if old_values else None,
        new_values=json.dumps(new_values, default=str) if new_values else None,
        metadata_=json.dumps(metadata, default=str) if metadata else None,
        ip_address=(ip_address[:45] if ip_address else None),
        user_agent=(user_agent[:500] if user_agent else None),
    )
    db.add(entry)
    # Note: caller is responsible for db.commit()
    return entry


def metadatos(entry: AuditLog) -> dict:
    """El `metadata` de una entrada como dict (vacio si no hay o no es JSON)."""
    try:
        valor = json.loads(entry.metadata_) if entry.metadata_ else {}
    except (TypeError, ValueError):
        return {}
    return valor if isinstance(valor, dict) else {}


def valores(texto: Optional[str]):
    """`old_values` / `new_values` como objeto (None si no hay o no es JSON)."""
    if not texto:
        return None
    try:
        return json.loads(texto)
    except (TypeError, ValueError):
        return texto


def filtro_de_metadato(clave: str, valor: str):
    """Condicion SQL «el metadata lleva `clave` = `valor`» (aproximada: LIKE).

    `audit_log` guarda el metadata con `json.dumps` y sus separadores por
    defecto (`"clave": "valor"`). Es un prefiltro: quien necesite exactitud
    comprueba despues con `metadatos(entry).get(clave) == valor`.
    """
    bruto = f'"{clave}": {json.dumps(valor, default=str)}'
    for c in ("!", "%", "_"):
        bruto = bruto.replace(c, "!" + c)
    return AuditLog.metadata_.like(f"%{bruto}%", escape="!")


def auditar_y_confirmar(db: Session, *args, **kwargs) -> AuditLog:
    """`audit_log` + commit, para cuando el servicio ya confirmó su cambio.

    Segunda auditoría 2026-11: los endpoints hacían `db.commit()` tras auditar
    (si no, la entrada se perdía), contra la regla de que la API no confirma.
    """
    entry = audit_log(db, *args, **kwargs)
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise
    return entry
