"""BI Bookmarks service.

Allows users and organizations to save named dashboard states:
- Period (days range)
- Active tab / section
- Widget-level filter configuration (JSON blob)
- Shared / private flag

State persisted in AppSetting JSON, scoped by organization.
"""
from __future__ import annotations
import logging

import json
import uuid
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.models.settings import AppSetting
from app.models.user import User
import secrets
from app.db.session import publicar_empresa
from datetime import datetime, timedelta, timezone

BOOKMARKS_KEY = "bi.bookmarks"


def _iso_now() -> str:
    # import tardío: los tests sustituyen `utcnow_aware`
    from app.core.timeutil import utcnow_aware  # PENDIENTE 146: un único reloj
    return utcnow_aware().isoformat()


def _setting_row(db: Session, key: str, organization_id: Optional[str]) -> Optional[AppSetting]:
    q = db.query(AppSetting).filter(AppSetting.key == key)
    if organization_id:
        q = q.filter(AppSetting.organization_id == organization_id)
    else:
        q = q.filter(AppSetting.organization_id.is_(None))
    return q.first()


def _get_json(db: Session, key: str, organization_id: Optional[str], default: Any) -> Any:
    row = _setting_row(db, key, organization_id)
    if not row or not row.value:
        return default
    try:
        return json.loads(row.value)
    except Exception:
        logging.getLogger(__name__).debug("_get_json: excepcion ignorada", exc_info=True)
        return default


def _set_json(db: Session, key: str, organization_id: Optional[str], value: Any, description: str) -> None:
    payload = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    row = _setting_row(db, key, organization_id)
    if not row:
        row = AppSetting(key=key, organization_id=organization_id, description=description, value=payload)
        db.add(row)
    else:
        row.value = payload
    db.commit()


# ── CRUD ───────────────────────────────────────────────────────────────────────

def list_bookmarks(
    db: Session,
    *,
    organization_id: Optional[str],
    user_id: Optional[str] = None,
) -> list[dict[str, Any]]:
    all_bm = _get_json(db, BOOKMARKS_KEY, organization_id, default=[])
    # Return shared + user's own private bookmarks
    if user_id:
        return [b for b in all_bm if b.get("shared") or b.get("created_by") == user_id]
    return all_bm


def create_bookmark(
    db: Session,
    *,
    organization_id: Optional[str],
    payload: dict[str, Any],
    current_user: User,
) -> dict[str, Any]:
    bookmarks = _get_json(db, BOOKMARKS_KEY, organization_id, default=[])
    name = str(payload.get("name", "")).strip()
    if not name:
        raise ValueError("name_required")

    row: dict[str, Any] = {
        "id": str(uuid.uuid4()),
        "name": name,
        "description": str(payload.get("description", "")).strip(),
        "period_days": int(payload.get("period_days", 30)),
        "active_tab": str(payload.get("active_tab", "executive")).strip(),
        "filters": payload.get("filters") or {},
        "widget_states": payload.get("widget_states") or {},
        "chart_types": payload.get("chart_types") or {},
        "shared": bool(payload.get("shared", False)),
        "created_by": current_user.id,
        "created_at": _iso_now(),
        "updated_at": _iso_now(),
    }
    bookmarks.append(row)
    _set_json(db, BOOKMARKS_KEY, organization_id, bookmarks, description="BI dashboard bookmarks (JSON)")
    return row


def update_bookmark(
    db: Session,
    *,
    organization_id: Optional[str],
    bookmark_id: str,
    payload: dict[str, Any],
    current_user: User,
) -> dict[str, Any]:
    bookmarks = _get_json(db, BOOKMARKS_KEY, organization_id, default=[])
    target = next((b for b in bookmarks if b.get("id") == bookmark_id), None)
    if not target:
        raise ValueError("bookmark_not_found")
    # Only owner or if shared
    if target.get("created_by") != current_user.id and not target.get("shared"):
        raise ValueError("access_denied")

    for field in ("name", "description", "period_days", "active_tab", "filters",
                  "widget_states", "chart_types", "shared"):
        if field in payload and payload[field] is not None:
            target[field] = payload[field]
    target["updated_at"] = _iso_now()
    _set_json(db, BOOKMARKS_KEY, organization_id, bookmarks, description="BI dashboard bookmarks (JSON)")
    return target


def delete_bookmark(
    db: Session,
    *,
    organization_id: Optional[str],
    bookmark_id: str,
    current_user: User,
) -> bool:
    bookmarks = _get_json(db, BOOKMARKS_KEY, organization_id, default=[])
    target = next((b for b in bookmarks if b.get("id") == bookmark_id), None)
    if not target:
        return False
    if target.get("created_by") != current_user.id:
        raise ValueError("access_denied")
    new_bookmarks = [b for b in bookmarks if b.get("id") != bookmark_id]
    _set_json(db, BOOKMARKS_KEY, organization_id, new_bookmarks, description="BI dashboard bookmarks (JSON)")
    return True


def get_bookmark(
    db: Session,
    *,
    organization_id: Optional[str],
    bookmark_id: str,
    current_user: User,
) -> dict[str, Any]:
    bookmarks = _get_json(db, BOOKMARKS_KEY, organization_id, default=[])
    target = next((b for b in bookmarks if b.get("id") == bookmark_id), None)
    if not target:
        raise ValueError("bookmark_not_found")
    if not target.get("shared") and target.get("created_by") != current_user.id:
        raise ValueError("access_denied")
    return target


# ── Shareable URL ──────────────────────────────────────────────────────────────

SHARE_TOKENS_KEY = "bi.bookmarks.share_tokens"


def generate_share_token(
    db: Session,
    *,
    organization_id: Optional[str],
    bookmark_id: str,
    current_user: User,
) -> dict[str, Any]:
    """Create a public share token for a bookmark.

    The token is stored in a separate AppSetting blob
    (``bi.bookmarks.share_tokens.<org_id>``).  The endpoint
    ``GET /bi/bookmarks/shared/{token}`` can be accessed without auth.
    """
    # Verify access
    bookmarks = _get_json(db, BOOKMARKS_KEY, organization_id, default=[])
    target = next((b for b in bookmarks if b.get("id") == bookmark_id), None)
    if not target:
        raise ValueError("bookmark_not_found")
    if target.get("created_by") != current_user.id:
        raise ValueError("access_denied")

    # M56 (auditoría 22-11-2026): el token lleva delante su ámbito
    # (`<empresa>.<aleatorio>`) para buscarlo en UN blob, no con LIKE en los de
    # todas las empresas; caduca (`BI_BOOKMARK_SHARE_DAYS`) y se puede revocar
    # (`revoke_share_token`). Un marcador tiene un solo enlace vivo.
    # import tardío: los tests sustituyen `get_runtime_int`
    from app.services.settings_service import get_runtime_int
    dias = int(get_runtime_int(db, "BI_BOOKMARK_SHARE_DAYS", organization_id) or 0)
    ambito = organization_id or "global"
    token = f"{ambito}.{secrets.token_urlsafe(24)}"
    token_key = f"bi.bookmarks.share_tokens.{ambito}"
    tokens_map = _get_json(db, token_key, None, default={})
    for viejo in [t for t, e in tokens_map.items() if e.get("bookmark_id") == bookmark_id]:
        tokens_map.pop(viejo, None)
    tokens_map[token] = {
        "bookmark_id": bookmark_id,
        "organization_id": organization_id,
        "created_by": current_user.id,
        "created_at": _iso_now(),
        "expires_at": (datetime.now(timezone.utc) + timedelta(days=dias)).isoformat() if dias else None,
    }
    _set_json(db, token_key, None, tokens_map, description="BI bookmark share tokens")

    # Mark bookmark as shared
    target["shared"] = True
    target["share_token"] = token
    target["updated_at"] = _iso_now()
    _set_json(db, BOOKMARKS_KEY, organization_id, bookmarks, description="BI dashboard bookmarks (JSON)")

    return {
        "bookmark_id": bookmark_id,
        "share_token": token,
        "share_url": f"/bi/bookmarks/shared/{token}",
    }


def revoke_share_token(db: Session, *, organization_id: Optional[str], bookmark_id: str,
                       current_user: User) -> dict[str, Any]:
    """M56: deja de compartir un marcador (borra su enlace público). Solo su autor."""
    bookmarks = _get_json(db, BOOKMARKS_KEY, organization_id, default=[])
    target = next((b for b in bookmarks if b.get("id") == bookmark_id), None)
    if not target:
        raise ValueError("bookmark_not_found")
    if target.get("created_by") != current_user.id:
        raise ValueError("access_denied")
    token_key = f"bi.bookmarks.share_tokens.{organization_id or 'global'}"
    tokens_map = _get_json(db, token_key, None, default={})
    quitados = [t for t, e in tokens_map.items() if e.get("bookmark_id") == bookmark_id]
    for t in quitados:
        tokens_map.pop(t, None)
    _set_json(db, token_key, None, tokens_map, description="BI bookmark share tokens")
    target["shared"] = False
    target["share_token"] = None
    target["updated_at"] = _iso_now()
    _set_json(db, BOOKMARKS_KEY, organization_id, bookmarks, description="BI dashboard bookmarks (JSON)")
    return {"bookmark_id": bookmark_id, "revoked": len(quitados)}


def get_bookmark_by_share_token(db: Session, token: str) -> dict[str, Any]:
    """Public lookup — no auth required.

    M56: el token dice en qué blob está (`<empresa>.<aleatorio>`); solo los
    antiguos sin prefijo se buscan en todos. Caducado → no encontrado.
    """

    if "." in (token or ""):
        rows = db.query(AppSetting).filter(
            AppSetting.key == f"bi.bookmarks.share_tokens.{token.split('.', 1)[0]}").all()
    else:
        rows = db.query(AppSetting).filter(AppSetting.key.like("bi.bookmarks.share_tokens.%")).all()

    for row in rows:
        try:
            tokens_map: dict = json.loads(row.value or "{}")
        except (json.JSONDecodeError, TypeError):
            continue
        if token not in tokens_map:
            continue

        entry = tokens_map[token]
        caduca = entry.get("expires_at")
        if caduca and datetime.fromisoformat(caduca) < datetime.now(timezone.utc):
            break
        org_id = entry.get("organization_id")
        bookmark_id = entry.get("bookmark_id")
        # 29-11-2026 (revisión multitenant): lo que sigue, en la empresa del token
        # (y una empresa desactivada deja de servir sus enlaces).
        if org_id:
            publicar_empresa(db, org_id)
        bookmarks = _get_json(db, BOOKMARKS_KEY, org_id, default=[])
        bm = next((b for b in bookmarks if b.get("id") == bookmark_id), None)
        if bm and bm.get("shared"):
            return bm

    raise ValueError("share_token_not_found")
