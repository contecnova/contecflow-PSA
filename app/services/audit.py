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
    elevacion = (getattr(db, "info", None) or {}).get("elevacion")
    if elevacion:
        # PENDIENTE 54: lo hecho con una elevación temporal lleva su código (docs/seguridad/elevacion_temporal.md).
        metadata = {**(metadata or {}), "elevation": elevacion}
    # 23-12-2026 (PENDIENTE 128): la empresa de la sesión ya aquí (es la que sellaría `before_flush`), para que la fila
    # se inserte ya encadenada al confirmar y no haga falta un `UPDATE` de la cadena después.
    entry = AuditLog(
        organization_id=organization_id or (getattr(db, "info", None) or {}).get("organization_id"),
        user_id=user.id if user else user_id,
        user_name=(getattr(user, "full_name", None) or user_name or "System") if user else (user_name or "System"),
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


#: D-15 (30-11-2026, migración 243): marca en `metadata` de las entradas que son un REGISTRO DE
#: ACCESO (lo que antes iba a una tabla propia: `document_access_logs`, `aud_accesos_registro`). Así
#: las pantallas del registro leen solo esas entradas y no la otra entrada de auditoría que algunas
#: rutas escribían a la vez antes de unificar (las dos están en la cadena; solo una lleva la marca).
MARCA_DE_ACCESO = "registro_de_acceso"


def registros_de_acceso(db: Session, *, resources, resource_id: Optional[str] = None, actions=None,
                        user_id: Optional[str] = None, organization_id: Optional[str] = None):
    """Consulta de las entradas marcadas como registro de acceso (más recientes primero)."""
    q = db.query(AuditLog).filter(AuditLog.resource.in_(tuple(resources)), filtro_de_metadato(MARCA_DE_ACCESO, True))
    if resource_id is not None:
        q = q.filter(AuditLog.resource_id == resource_id)
    if actions:
        q = q.filter(AuditLog.action.in_(tuple(actions)))
    if user_id is not None:
        q = q.filter(AuditLog.user_id == user_id)
    if organization_id is not None:
        q = q.filter(AuditLog.organization_id == organization_id)
    return q.order_by(AuditLog.created_at.desc(), AuditLog.seq.desc())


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
