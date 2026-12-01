"""Historial de cada CI de la CMDB, en la auditoría común encadenada (01-12-2026, migración 256).

Antes `cmdb_changelog` (alta, cambios de campo, baja, software instalado o retirado, cambios que trae el
descubrimiento), fuera de la cadena y borrado en cascada con el CI. Ahora cada cambio es una entrada
`cmdb.ci.history` de `audit_logs` (`resource_id` = el CI, `action` = created/updated/deleted, campo en
`metadata.campo`, valores en `old_values`/`new_values`, resumen por clave del catálogo de textos de salida
en `metadata.summary_key`/`summary_params` y su texto de respaldo en `metadata.summary`).

Las pantallas (`GET /sd/cmdb/{id}/changelog`, la deriva del descubrimiento y la vista por
máquina del catálogo de software) leen con la forma de siempre; el resumen sale en el idioma de quien mira.
"""
from __future__ import annotations

from typing import Any, Optional

from sqlalchemy.orm import Session

from app.models.enterprise import AuditLog
from app.services import historiales as H

RECURSO = H.RECURSO_CI


def _texto(valor: Any, largo: int) -> Optional[str]:
    if valor is None:
        return None
    return str(getattr(valor, "value", valor))[:largo]


def anotar(db: Session, ci, accion: str, campo: Optional[str], antes: Any, despues: Any, *,
           actor_id: Optional[str] = None, clave: Optional[str] = None, params: Optional[dict] = None,
           resumen: Optional[str] = None, largo: int = 4000) -> Optional[AuditLog]:
    """Una entrada del historial del CI (`ci`: el objeto o su id). No confirma."""
    from app.services.textos_de_salida import texto
    if ci is None:
        return None
    ci_id = ci if isinstance(ci, str) else ci.id
    org = None if isinstance(ci, str) else getattr(ci, "organization_id", None)
    if org is None:
        from app.models.service_desk import ConfigurationItem
        with db.no_autoflush:
            fila = db.get(ConfigurationItem, ci_id)
        org = getattr(fila, "organization_id", None) or (getattr(db, "info", None) or {}).get("organization_id")
    datos = dict(params or {})
    respaldo = resumen if resumen is not None else (texto(clave, None, **datos) if clave else None)
    meta: dict = {"summary": (respaldo or "")[:500] or None}
    if clave:
        meta["summary_key"] = clave
        if datos:
            meta["summary_params"] = datos
    return H.anotar(db, recurso=RECURSO, ficha_id=ci_id, accion=accion, organization_id=org, actor_id=actor_id,
                    campo=campo, antes=_texto(antes, largo), despues=_texto(despues, largo),
                    con_valores=campo is not None or antes is not None or despues is not None, metadata=meta)


class EntradaDeCI:
    """Una entrada con los atributos de la fila antigua de `cmdb_changelog`."""

    __slots__ = ("id", "organization_id", "item_id", "user_id", "action", "field", "old_value", "new_value",
                 "summary", "summary_key", "summary_params", "created_at")

    def __init__(self, entrada: AuditLog):
        meta = H.metadatos(entrada)
        self.id = H.id_visible(entrada, meta)
        self.organization_id = entrada.organization_id
        self.item_id = entrada.resource_id
        self.user_id = H.actor_id(entrada, meta)
        self.action = entrada.action
        self.field = meta.get("campo")
        self.old_value = H.valor(entrada, "old", self.field) if entrada.old_values else None
        self.new_value = H.valor(entrada, "new", self.field) if entrada.new_values else None
        self.summary = meta.get("summary")
        self.summary_key = meta.get("summary_key")
        self.summary_params = meta.get("summary_params")
        self.created_at = entrada.created_at

    def resumen(self, idioma: Optional[str]) -> Optional[str]:
        from app.services.textos_guardados import pintar
        return pintar(self.summary_key, self.summary_params, self.summary, idioma)


def entradas(db: Session, ci_id: str, *, limite: Optional[int] = None, organization_id: Optional[str] = None,
             campo_empieza_por: Optional[str] = None) -> list[EntradaDeCI]:
    """Del más reciente al más antiguo. `campo_empieza_por`: solo los campos con ese prefijo («software»)."""
    q = H.recientes_primero(H.consulta(db, RECURSO, ci_id, organization_id=organization_id))
    if campo_empieza_por is None:
        filas = q.limit(limite).all() if limite else q.all()
        return [EntradaDeCI(e) for e in filas]
    # El campo va en `metadata.campo` y en `action` solo el tipo: prefiltro por LIKE y comprobación exacta.
    q = q.filter(AuditLog.metadata_.like(f'%"campo": "{campo_empieza_por}%'))
    salida = []
    for e in q.all():
        fila = EntradaDeCI(e)
        if (fila.field or "").startswith(campo_empieza_por):
            salida.append(fila)
            if limite and len(salida) >= limite:
                break
    return salida


def serializar(db: Session, filas: list[EntradaDeCI], *, con_usuario: bool = True, iso: bool = True) -> list[dict]:
    """La forma de `GET /cmdb/{id}/changelog` (con `id`, `action` y `user_name`)."""
    from app.services.textos_guardados import idioma_del_lector
    idioma = idioma_del_lector(db)
    personas = H.usuarios(db, (f.user_id for f in filas)) if con_usuario else {}
    salida = []
    for f in filas:
        d = {"id": f.id, "action": f.action, "field": f.field, "old_value": f.old_value, "new_value": f.new_value,
             "summary": f.resumen(idioma),
             "created_at": (f.created_at.isoformat() if f.created_at else None) if iso else f.created_at}
        if con_usuario:
            d["user_name"] = personas[f.user_id].full_name if f.user_id in personas else None
        salida.append(d)
    return salida
