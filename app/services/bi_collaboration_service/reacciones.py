"""Reacciones en comentarios, elementos y paneles de BI.

30-11-2026 (D4, una sola pieza por función): venían de `bi_dashboard_collab_service.py`, una
segunda colaboración de paneles (rutas `/bi/collab/*`) que repetía comentarios y vistas sobre las
mismas tablas. Lo único que tenía y esta no eran las reacciones; se traen aquí con la MISMA clave
y forma de `app_settings` (`bi.collab.reactions`, un JSON por empresa), así que no hay datos que
migrar:

    {"<target_type>:<target_id>:<emoji>": {"target_id", "target_type", "emoji",
                                           "users": [user_id, ...], "count": n}}

RGPD: guarda ids de usuario (quién reaccionó), igual que los comentarios de panel guardan
autor; desde el 30-11-2026 los recorren la copia y el borrado RGPD (`rgpd.py` de este paquete).
Una reacción que se queda sin personas se borra del JSON.
"""
from __future__ import annotations

from typing import Any, Optional

from sqlalchemy.orm import Session

from app.services.bi_collaboration_service._comun import _get_json, _set_json

REACTIONS_KEY = "bi.collab.reactions"
TIPOS_DE_OBJETIVO = ("comment", "widget", "dashboard")


def _todas(db: Session, organization_id: Optional[str]) -> dict[str, Any]:
    datos = _get_json(db, REACTIONS_KEY, organization_id, default={})
    return datos if isinstance(datos, dict) else {}


def toggle_reaction(
    db: Session,
    *,
    organization_id: Optional[str],
    target_id: str,
    target_type: str,
    user_id: str,
    emoji: str,
) -> dict[str, Any]:
    """Pone o quita la reacción `emoji` de la persona sobre el objetivo."""
    if target_type not in TIPOS_DE_OBJETIVO:
        raise ValueError("invalid_target_type")
    reacciones = _todas(db, organization_id)
    clave = f"{target_type}:{target_id}:{emoji}"
    fila = reacciones.setdefault(clave, {"target_id": target_id, "target_type": target_type,
                                         "emoji": emoji, "users": []})
    usuarios: list = fila.setdefault("users", [])
    if user_id in usuarios:
        usuarios.remove(user_id)
        accion = "removed"
    else:
        usuarios.append(user_id)
        accion = "added"
    fila["count"] = len(usuarios)
    if not usuarios:
        reacciones.pop(clave, None)
    _set_json(db, REACTIONS_KEY, organization_id, reacciones, description="BI dashboard reactions")
    return {"key": clave, "emoji": emoji, "count": len(usuarios), "action": accion, "users": usuarios}


def list_reactions(
    db: Session,
    *,
    organization_id: Optional[str],
    target_id: str,
    target_type: str,
) -> list[dict[str, Any]]:
    return [r for r in _todas(db, organization_id).values()
            if r.get("target_id") == target_id and r.get("target_type") == target_type]


def resumen_por_objetivo(
    db: Session,
    *,
    organization_id: Optional[str],
    target_type: str,
    user_id: Optional[str] = None,
) -> dict[str, list[dict[str, Any]]]:
    """`{target_id: [{"emoji", "count", "mine"}]}` de un tipo, en UNA lectura (para listas)."""
    salida: dict[str, list[dict[str, Any]]] = {}
    for r in _todas(db, organization_id).values():
        if r.get("target_type") != target_type or not r.get("users"):
            continue
        usuarios = r.get("users") or []
        salida.setdefault(str(r.get("target_id")), []).append(
            {"emoji": r.get("emoji"), "count": len(usuarios), "mine": bool(user_id and user_id in usuarios)}
        )
    return salida

