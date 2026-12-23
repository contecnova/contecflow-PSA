"""Audit logger for settings + integration-credential changes.

Every write through ``settings_service.set_runtime_value`` and
``integration_credentials_service.set_credential`` calls ``record_change``
here. Secret values are never persisted — only keyed hashes of (old, new)
let an auditor verify after the fact "was this the value at time T?" without
exposing the secret again.

D-15 (duplicados, 30-11-2026): las filas van a la auditoria comun encadenada
(`audit_logs`, `app/services/audit.py`), no a una tabla propia
(`settings_audit_log`, retirada por la migracion 229 copiando su historico).
Antes este rastro no tenia cadena de hash ni triggers de solo anadir: quien
tuviera la base podia cambiar quien toco una credencial. Forma en `audit_logs`:

- `resource`: ``settings.runtime`` | ``settings.integration``;
- `action`: ``SETTING_SET`` | ``SETTING_CLEAR``;
- `resource_name`: la clave; `old_values`/`new_values`: ``{"value": ...}`` si no
  es secreta, ``{"value_hash": ...}`` si lo es;
- `metadata`: ``scope``, ``provider``, ``key``, ``is_secret``.

Read access goes through :func:`query_audit_log` and is admin-only at the
endpoint layer; :func:`serialize` devuelve la misma forma que antes.
"""
from __future__ import annotations

import hashlib
import logging
from datetime import datetime
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.models.enterprise import AuditLog
import hmac
from app.services.audit import filtro_de_metadato, metadatos, valores

logger = logging.getLogger("contecflow.settings.audit")

#: Prefijo de `resource` de estas filas en `audit_logs`.
RECURSO = "settings"
ACCION = {"set": "SETTING_SET", "clear": "SETTING_CLEAR"}
_ACCION_INVERSA = {v: k for k, v in ACCION.items()}


def _hash(value: Optional[str]) -> Optional[str]:
    """HMAC-SHA256 (clave `SECRET_KEY`) del valor, o None si esta vacio.

    Ronda 2 auditoria 2026-11-22: era SHA-256 sin sal; con la tabla de
    auditoria se probaban por diccionario claves y contrasenas cortas. El HMAC
    conserva lo util (dos filas con el mismo valor dan el mismo codigo) sin
    poder adivinarse sin la clave del servidor. Mismo largo (64 hex).
    """
    if value is None or value == "":
        return None
    from app.core.config import settings
    return hmac.new(str(settings.SECRET_KEY).encode("utf-8"), str(value).encode("utf-8"),
                    hashlib.sha256).hexdigest()


def _nombre_del_actor(db: Session, actor_id: Optional[str]) -> Optional[str]:
    if not actor_id:
        return None
    try:
        from app.models.user import User
        return db.query(User.full_name).filter(User.id == actor_id).scalar()
    except Exception:
        logger.debug("_nombre_del_actor: sin nombre", exc_info=True)
        return None


def _anotar(db: Session, scope, key, is_secret, old_value, new_value, actor_id, actor_ip, actor_ua,
            organization_id, provider) -> AuditLog:
    """Anade la entrada a la sesion (sin confirmar)."""
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log

    old_s = None if old_value is None else str(old_value)
    new_s = None if new_value is None else str(new_value)
    accion = "clear" if new_s in (None, "") else "set"
    if is_secret:
        antes = {"value_hash": _hash(old_s)}
        despues = {"value_hash": _hash(new_s)}
    else:
        antes = {"value": old_s}
        despues = {"value": new_s}
    return audit_log(
        db, None, ACCION[accion], f"{RECURSO}.{scope}", None, key,
        old_values=antes, new_values=despues,
        metadata={"scope": scope, "provider": provider, "key": key, "is_secret": bool(is_secret)},
        ip_address=actor_ip, user_agent=actor_ua,
        organization_id=organization_id, user_id=actor_id,
        user_name=_nombre_del_actor(db, actor_id) or actor_id,
        action_literal=True,
    )


def record_change(
    db: Session,
    *,
    scope: str,                      # "runtime" | "integration"
    key: str,
    is_secret: bool,
    old_value: Optional[Any],
    new_value: Optional[Any],
    actor_id: Optional[str] = None,
    actor_ip: Optional[str] = None,
    actor_ua: Optional[str] = None,
    organization_id: Optional[str] = None,
    provider: Optional[str] = None,
    en_la_transaccion: bool = False,
) -> None:
    """Anade la entrada a la auditoria comun. Never raises into the caller.

    M93 (auditoría 22-11-2026): con `en_la_transaccion=True` la fila se añade a
    la transacción de quien llama (sin commit propio ni tragar errores): el
    cambio y su auditoría se confirman o se deshacen JUNTOS.
    """
    if en_la_transaccion:
        _anotar(db, scope, key, is_secret, old_value, new_value, actor_id, actor_ip, actor_ua,
                organization_id, provider)
        return
    try:
        if scope not in ("runtime", "integration"):
            return
        _anotar(db, scope, key, is_secret, old_value, new_value, actor_id, actor_ip, actor_ua,
                organization_id, provider)
        db.commit()
    except Exception as exc:
        # Audit must not block business writes — log and swallow.
        try:
            db.rollback()
        except Exception:
            logger.warning("record_change: rollback fallido tras error de auditoria de ajustes", exc_info=True)
        logger.warning("settings audit log failed (scope=%s key=%s): %s", scope, key, exc)


def query_audit_log(
    db: Session,
    *,
    scope: Optional[str] = None,
    key: Optional[str] = None,
    provider: Optional[str] = None,
    actor_id: Optional[str] = None,
    organization_id: Optional[str] = None,
    since: Optional[datetime] = None,
    limit: int = 100,
    offset: int = 0,
) -> tuple[list[AuditLog], int]:
    """Return (rows, total). Most-recent first. Caller enforces RBAC."""

    q = db.query(AuditLog)
    if scope:
        q = q.filter(AuditLog.resource == f"{RECURSO}.{scope}")
    else:
        q = q.filter(AuditLog.resource.in_([f"{RECURSO}.runtime", f"{RECURSO}.integration"]))
    if key:
        q = q.filter(AuditLog.resource_name == key)
    if provider:
        q = q.filter(filtro_de_metadato("provider", provider))
    if actor_id:
        q = q.filter(AuditLog.user_id == actor_id)
    if organization_id:
        q = q.filter(AuditLog.organization_id == organization_id)
    if since:
        q = q.filter(AuditLog.created_at >= since)
    total = q.count()
    rows = (
        q.order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
        .offset(max(0, offset))
        .limit(max(1, min(limit, 500)))
        .all()
    )
    return rows, total


def serialize(row: AuditLog) -> dict:
    """La misma forma que tenia la fila de `settings_audit_log`."""

    meta = metadatos(row)
    antes = valores(row.old_values) or {}
    despues = valores(row.new_values) or {}
    antes = antes if isinstance(antes, dict) else {}
    despues = despues if isinstance(despues, dict) else {}
    return {
        "id": meta.get("id_original") or row.id,
        "created_at": row.created_at.isoformat() if row.created_at else None,
        "scope": meta.get("scope") or (row.resource or "").split(".", 1)[-1],
        "provider": meta.get("provider"),
        "key": meta.get("key") or row.resource_name,
        "action": _ACCION_INVERSA.get(row.action, (row.action or "").lower()),
        "is_secret": bool(meta.get("is_secret")),
        "old_value": antes.get("value"),
        "new_value": despues.get("value"),
        "old_value_hash": antes.get("value_hash"),
        "new_value_hash": despues.get("value_hash"),
        "actor_id": row.user_id,
        "actor_ip": row.ip_address,
        "actor_ua": row.user_agent,
        "organization_id": row.organization_id,
    }


__all__ = ["record_change", "query_audit_log", "serialize"]
