"""Tenant-aware traffic control helpers.

Stores lightweight counters in AppSetting JSON to enforce
per-tenant/per-scope rate limits without schema migrations.
"""

from __future__ import annotations
import logging

import hashlib
import json
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session

from app.models.settings import AppSetting


def _bucket_now(window_seconds: int) -> int:
    now_ts = int(datetime.now(timezone.utc).timestamp())
    return now_ts - (now_ts % max(window_seconds, 1))


def _key(scope: str, tenant_id: Optional[str], subject: str) -> str:
    """Clave del contador. Con dos UUID no cabe en `app_settings.key` (PENDIENTE 165: PostgreSQL la rechazaba y el
    webhook no se encolaba): si se pasa del ancho de la columna, empresa y sujeto van en una huella estable."""
    tenant = tenant_id or "global"
    clave = f"traffic.ctrl.{scope}.{tenant}.{subject}"
    largo = AppSetting.key.type.length
    if len(clave) <= largo:
        return clave
    huella = hashlib.sha256(clave.encode("utf-8")).hexdigest()
    prefijo = f"traffic.ctrl.{scope}"[:largo - len(huella) - 1]
    return f"{prefijo}.{huella}"


def consume_quota(
    db: Session,
    *,
    scope: str,
    tenant_id: Optional[str],
    subject: str,
    limit: int,
    window_seconds: int = 60,
) -> dict:
    """Consume one unit from a per-scope quota.

    Returns: {allowed, retry_after, remaining, limit, count, window_start}

    Ronda 2 auditoria 2026-11-22: el contador va en una sesion PROPIA sobre la
    mismo motor y con el contexto de empresa del llamante y la fila se bloquea con
    FOR UPDATE. Antes hacia `db.commit()` de la sesion del llamante: confirmaba
    a medias su trabajo pendiente.
    """
    # Misma clase y mismo contexto de empresa que el llamante (filtro ORM y RLS).
    propia = type(db)(bind=db.get_bind())
    propia.info.update({k: v for k, v in db.info.items() if not str(k).startswith("_rls")})
    try:
        return _consumir(propia, scope=scope, tenant_id=tenant_id, subject=subject,
                         limit=limit, window_seconds=window_seconds)
    except Exception:
        propia.rollback()
        raise
    finally:
        propia.close()


def _consumir(db: Session, *, scope: str, tenant_id: Optional[str], subject: str,
              limit: int, window_seconds: int) -> dict:
    app_key = _key(scope, tenant_id, subject)
    current_bucket = _bucket_now(window_seconds)

    row = db.query(AppSetting).filter(AppSetting.key == app_key).with_for_update().first()
    if row and row.value:
        try:
            payload = json.loads(row.value)
        except Exception:
            logging.getLogger(__name__).debug("consume_quota: excepcion ignorada", exc_info=True)
            payload = {"window_start": current_bucket, "count": 0}
    else:
        payload = {"window_start": current_bucket, "count": 0}

    window_start = int(payload.get("window_start") or current_bucket)
    count = int(payload.get("count") or 0)

    if window_start != current_bucket:
        window_start = current_bucket
        count = 0

    allowed = count < max(limit, 1)
    if allowed:
        count += 1
        payload = {"window_start": window_start, "count": count}
        serialized = json.dumps(payload, ensure_ascii=True, separators=(",", ":"))
        if not row:
            row = AppSetting(
                key=app_key,
                organization_id=tenant_id,
                description=f"Traffic counter for {scope}:{subject}",
                value=serialized,
            )
            db.add(row)
        else:
            row.value = serialized
    db.commit()     # la sesion es propia: confirma el contador (o suelta el bloqueo)

    now_ts = int(datetime.now(timezone.utc).timestamp())
    retry_after = max(0, (window_start + window_seconds) - now_ts)

    return {
        "allowed": allowed,
        "retry_after": retry_after,
        "remaining": max(0, limit - count),
        "limit": limit,
        "count": count,
        "window_start": window_start,
    }
