"""Auditorías: utilidades comunes (empresa, fila propia y auditoría encadenada)."""
from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session

from app.core.codigos_de_error import error

#: Recurso de `audit_log` del módulo (el detalle va en `resource_name` y en los metadatos).
RECURSO = "auditorias"


def org_de(usuario) -> str:
    org = getattr(usuario, "organization_id", None)
    if not org:
        raise error(403, "aud_sin_empresa")
    return org


def propio(db: Session, modelo, id_: Optional[str], usuario, que: str):
    """La fila `id_` de `modelo` si es de la empresa del usuario; 404 si no (no se distingue «ajena»)."""
    fila = db.get(modelo, id_) if id_ else None
    if fila is None or fila.organization_id != org_de(usuario):
        raise error(404, "no_encontrado", que=f"aud_{que}")
    return fila


def auditar(db: Session, usuario, accion: str, que: str, id_: Optional[str], nombre: Optional[str] = None,
            antes: Optional[dict] = None, despues: Optional[dict] = None, meta: Optional[dict] = None) -> None:
    """Cada cambio del módulo queda en el registro de auditoría encadenado (recurso `auditorias`)."""
    from app.services.audit import audit_log
    audit_log(db, usuario, accion, RECURSO, id_, f"{que}:{nombre or id_ or ''}"[:255],
              old_values=antes, new_values=despues, metadata={"entidad": que, **(meta or {})})


def texto(nombres: Optional[dict], idioma: str = "es") -> str:
    """El texto en el idioma pedido, si no en castellano, si no el primero que haya."""
    nombres = nombres or {}
    return nombres.get(idioma) or nombres.get("es") or next(iter(nombres.values()), "")
