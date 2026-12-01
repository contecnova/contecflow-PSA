"""Historiales de ALM en la auditoría común encadenada (01-12-2026, migración 256).

Antes, dos tablas fuera de la cadena:

- `alm_asset_history`: cada cambio de campo de un activo (estado, titular, ubicación, CI, fechas…),
  borrado en cascada con el activo;
- `alm_eventos`: los pasos de licencias y activos («quién tuvo qué, cuándo y por qué»: asignar,
  prestar, devolver, reparar, dar de baja, renovar…), inmutable por un escuchador del ORM.

Ahora cada uno es una entrada de `audit_logs` (inmutable de verdad: triggers de solo añadir y cadena HMAC):

- `alm.asset.history`: `resource_id` = el activo, `action` = el campo, `old_values`/`new_values` =
  `{campo: valor}`, `metadata.note` = la nota (la acción o el origen del inventario);
- `alm.event`: `action` = el paso (`alm_asignaciones.EVENTOS`), `resource_name` = license/asset,
  `resource_id` = la licencia, el activo o el contrato; en `metadata`, los ids (licencia, activo,
  contrato, asignación), el titular (tipo, id y nombre en ese momento salvo si es una persona: RGPD, su
  nombre sale de su ficha al leer), el motivo y los datos.

La ficha del activo y el historial de ALM leen con la forma de siempre (`historial_de_activo`,
`historial_de_eventos`).
"""
from __future__ import annotations

from datetime import date
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.models.enterprise import AuditLog
from app.services import historiales as H
from app.services.audit import filtro_de_metadato

RECURSO_ACTIVO = H.RECURSO_ACTIVO_ALM
RECURSO_EVENTO = H.RECURSO_EVENTO_ALM

_LARGO = 500


def _empresa(db: Session) -> Optional[str]:
    """La empresa de la sesión (además del filtro de `TenantSession`): la cadena guarda todas."""
    return (getattr(db, "info", None) or {}).get("organization_id")


def texto_de_valor(v) -> Optional[str]:
    """Como se enseñaba el valor en el historial del activo (fecha ISO, valor del enum, 500 caracteres)."""
    if v is None:
        return None
    v = getattr(v, "value", v)
    return (v.isoformat() if isinstance(v, date) else str(v))[:_LARGO]


# ── Historial de campos del activo ───────────────────────────────────────────

def anotar_campo(db: Session, *, organization_id: Optional[str], asset_id: str, campo: str, antes: Any,
                 despues: Any, actor_id: Optional[str] = None, nota: Optional[str] = None) -> AuditLog:
    """Una entrada del historial del activo (los valores ya como texto). No confirma."""
    return H.anotar(db, recurso=RECURSO_ACTIVO, ficha_id=asset_id, accion=campo, organization_id=organization_id,
                    actor_id=actor_id, campo=campo, antes=antes, despues=despues,
                    metadata={"note": (nota or None) and nota[:255]})


def historial_de_activo(db: Session, activo_id: str) -> list[dict]:
    """`GET /alm/assets/{id}/history`: lo más reciente primero, con la forma de siempre."""
    filas = H.recientes_primero(H.consulta(db, RECURSO_ACTIVO, activo_id, organization_id=_empresa(db))).all()
    metas = {e.id: H.metadatos(e) for e in filas}
    personas = H.usuarios(db, (H.actor_id(e, metas[e.id]) for e in filas))
    salida = []
    for e in filas:
        meta = metas[e.id]
        campo = meta.get("campo") or e.action
        actor = H.actor_id(e, meta)
        salida.append({
            "id": H.id_visible(e, meta), "field": campo,
            "old_value": H.valor(e, "old", campo), "new_value": H.valor(e, "new", campo),
            "note": meta.get("note"),
            "user_name": personas[actor].full_name if actor in personas else None,
            "changed_at": e.created_at.isoformat() if e.created_at else None,
        })
    return salida


# ── Pasos de licencias y activos ─────────────────────────────────────────────

def anotar_evento(db: Session, *, organization_id: Optional[str], evento: str, resource_type: str,
                  license_id: Optional[str] = None, asset_id: Optional[str] = None,
                  contract_id: Optional[str] = None, assignment_id: Optional[str] = None,
                  holder_type: Optional[str] = None, holder_id: Optional[str] = None,
                  holder_name: Optional[str] = None, actor_id: Optional[str] = None, motivo: Optional[str] = None,
                  datos: Optional[dict] = None) -> AuditLog:
    """Un paso del historial inmutable de ALM. No confirma."""
    meta = {
        "resource_type": resource_type, "license_id": license_id, "asset_id": asset_id,
        "contract_id": contract_id, "assignment_id": assignment_id, "holder_type": holder_type,
        "holder_id": holder_id, "holder_name": holder_name, "reason": motivo, "data": datos or None,
    }
    return H.anotar(db, recurso=RECURSO_EVENTO, ficha_id=license_id or asset_id or contract_id, accion=evento,
                    organization_id=organization_id, actor_id=actor_id, con_valores=False,
                    nombre=resource_type, metadata=meta)


class EventoDeALM:
    """Un paso leído de `audit_logs` con los atributos de la fila antigua de `alm_eventos`."""

    __slots__ = ("id", "organization_id", "event", "resource_type", "license_id", "asset_id", "contract_id",
                 "assignment_id", "holder_type", "holder_id", "holder_name", "actor_id", "reason", "data",
                 "created_at")

    def __init__(self, entrada: AuditLog):
        meta = H.metadatos(entrada)
        self.id = H.id_visible(entrada, meta)
        self.organization_id = entrada.organization_id
        self.event = entrada.action
        self.resource_type = meta.get("resource_type") or entrada.resource_name
        self.license_id = meta.get("license_id")
        self.asset_id = meta.get("asset_id")
        self.contract_id = meta.get("contract_id")
        self.assignment_id = meta.get("assignment_id")
        self.holder_type = meta.get("holder_type")
        self.holder_id = meta.get("holder_id")
        self.holder_name = meta.get("holder_name")
        self.actor_id = H.actor_id(entrada, meta)
        self.reason = meta.get("reason")
        self.data = H.json_o_texto(meta.get("data"))
        self.created_at = entrada.created_at


def consulta_de_eventos(db: Session, *, license_id=None, asset_id=None, contract_id=None, assignment_id=None,
                        holder_type=None, holder_id=None):
    """Los pasos que cumplen los filtros (ids exactos en `metadata`), lo más reciente primero."""
    q = H.consulta(db, RECURSO_EVENTO, organization_id=_empresa(db))
    for clave, valor_ in (("license_id", license_id), ("asset_id", asset_id), ("contract_id", contract_id),
                          ("assignment_id", assignment_id), ("holder_type", holder_type)):
        if valor_:
            # El valor va entre comillas en el JSON: el LIKE es exacto para ids y códigos.
            q = q.filter(filtro_de_metadato(clave, valor_))
    if holder_type and holder_id:
        q = q.filter(filtro_de_metadato("holder_id", holder_id))
    return H.recientes_primero(q)


def historial_de_eventos(db: Session, *, license_id=None, asset_id=None, contract_id=None, holder_type=None,
                         holder_id=None, pagina=None):
    """`GET /alm/history`: quién tuvo qué, cuándo y por qué, con la forma de siempre (paginado)."""
    from app.core.paginacion import paginar
    q = consulta_de_eventos(db, license_id=license_id, asset_id=asset_id, contract_id=contract_id,
                            holder_type=holder_type, holder_id=holder_id)
    cache: dict = {}

    def fila(e: AuditLog) -> dict:
        ev = EventoDeALM(e)
        faltan = [i for i in (ev.actor_id, ev.holder_id if ev.holder_type == "user" else None)
                  if i and i not in cache]
        if faltan:
            cache.update(H.usuarios(db, faltan))
        actor = cache.get(ev.actor_id)
        titular = ev.holder_name
        if titular is None and ev.holder_type == "user" and ev.holder_id in cache:
            # RGPD: de una persona solo se guarda el id; el nombre sale de su ficha (seudonimizada si se suprimió).
            titular = cache[ev.holder_id].full_name
        return {"id": ev.id, "event": ev.event, "resource_type": ev.resource_type, "license_id": ev.license_id,
                "asset_id": ev.asset_id, "contract_id": ev.contract_id, "assignment_id": ev.assignment_id,
                "holder_type": ev.holder_type, "holder_id": ev.holder_id, "holder_name": titular,
                "actor_id": ev.actor_id, "actor_name": actor.full_name if actor is not None else None,
                "reason": ev.reason, "data": ev.data if isinstance(ev.data, (dict, list)) else None,
                "created_at": ev.created_at.isoformat() if ev.created_at else None}
    return paginar(q, pagina, "alm.history").mapear(fila)


def eventos(db: Session, **filtros) -> list[EventoDeALM]:
    """Los pasos que cumplen los filtros, como objetos (lo usan los servicios y los tests)."""
    return [EventoDeALM(e) for e in consulta_de_eventos(db, **filtros).all()]
