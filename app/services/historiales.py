"""Historiales de producto en la auditoría común encadenada (01-12-2026, DUPLICADOS.md D-15, historiales).

Cada ficha tenía su tabla de historial, fuera de la cadena de `audit_logs` (sin huella, sin triggers de
solo añadir y con su propia retención): el ticket (`sd_ticket_history`), su línea de SLA
(`sd_sla_events`), la CMDB (`cmdb_changelog`), los activos de ALM (`alm_asset_history`), los pasos de
licencias y activos (`alm_eventos`), los movimientos de tareas (`task_movement_logs`) y los niveles de
competencia (`skill_history`). Desde la migración `256_historiales_de_producto_en_cadena` cada cambio es
UNA entrada de `audit_logs` y las pantallas leen de ahí con la forma de siempre.

Forma común de una entrada de historial:

- `resource` = el historial (constantes `RECURSO_*`), `resource_id` = la ficha (ticket, CI, activo, tarea,
  persona…), `action` = el campo o el paso (literal, 50 caracteres; el completo en `metadata.campo`);
- `old_values` / `new_values` = `{campo: valor}` (el valor tal cual se enseñaba);
- `metadata` = lo propio de cada historial (nota, resumen, claves de texto…); lo importado lleva además
  `importado_de`, `id_original` y `bloque` (la migración 256).

Las pantallas siguen viendo el id de siempre en lo importado (`id_visible`).
"""
from __future__ import annotations

import json
from typing import Any, Iterable, Optional

from sqlalchemy.orm import Session

from app.models.enterprise import AuditLog

#: Revisión que importó los historiales antiguos (sus entradas llevan `metadata.bloque` = esto).
BLOQUE_DE_IMPORTACION = "256_historiales_de_producto_en_cadena"

RECURSO_TICKET = "sd_ticket.history"
RECURSO_SLA = "sd_ticket.sla"
RECURSO_CI = "cmdb.ci.history"
RECURSO_ACTIVO_ALM = "alm.asset.history"
RECURSO_EVENTO_ALM = "alm.event"
RECURSO_TAREA = "task.movement"
RECURSO_COMPETENCIA = "skill.level"

#: Todos los historiales de producto que viven en la cadena (los lee la documentación y los tests).
RECURSOS = (RECURSO_TICKET, RECURSO_SLA, RECURSO_CI, RECURSO_ACTIVO_ALM, RECURSO_EVENTO_ALM, RECURSO_TAREA,
            RECURSO_COMPETENCIA)


def anotar(db: Session, *, recurso: str, ficha_id: Optional[str], accion: str, organization_id: Optional[str],
           actor_id: Optional[str] = None, campo: Optional[str] = None, antes: Any = None, despues: Any = None,
           con_valores: bool = True, nombre: Optional[str] = None, metadata: Optional[dict] = None) -> AuditLog:
    """Una entrada de historial en la cadena común. No confirma (la confirma quien guarda el cambio).

    `con_valores`: si se guardan `old_values`/`new_values` como `{campo: valor}` (aunque el valor sea
    `None`). `organization_id` explícita: los barridos de fondo trabajan sin empresa en la sesión.
    """
    from app.models.user import User
    from app.services.audit import audit_log
    usuario = None
    if actor_id:
        with db.no_autoflush:
            usuario = db.get(User, actor_id)
    meta = dict(metadata or {})
    clave = campo if campo is not None else "valor"
    if campo is not None:
        meta.setdefault("campo", campo)
    if actor_id and usuario is None:
        # La clave ajena de `audit_logs.user_id` no admite a quien no existe: el id va al metadata.
        meta["actor_id"] = actor_id
    return audit_log(
        db, usuario, (accion or "")[:50], recurso, ficha_id, nombre,
        old_values={clave: antes} if con_valores else None,
        new_values={clave: despues} if con_valores else None,
        metadata=meta or None, organization_id=organization_id, action_literal=True,
    )


def metadatos(entrada: AuditLog) -> dict:
    from app.services.audit import metadatos as _m
    return _m(entrada)


def valor(entrada: AuditLog, lado: str, clave: Optional[str]) -> Any:
    """El valor `clave` de `old_values` (`lado="old"`) o `new_values` (`lado="new"`)."""
    from app.services.audit import valores
    bruto = valores(entrada.old_values if lado == "old" else entrada.new_values)
    if not isinstance(bruto, dict):
        return None
    return bruto.get(clave if clave is not None else "valor")


def actor_id(entrada: AuditLog, meta: Optional[dict] = None) -> Optional[str]:
    """Quién lo hizo: `user_id` o, si la persona ya no existía al anotarlo, `metadata.actor_id`."""
    meta = metadatos(entrada) if meta is None else meta
    return entrada.user_id or meta.get("actor_id")


def id_visible(entrada: AuditLog, meta: Optional[dict] = None) -> str:
    """El id que enseñan las pantallas: el de la fila original en lo importado; si no, el de la entrada."""
    meta = metadatos(entrada) if meta is None else meta
    if meta.get("bloque") == BLOQUE_DE_IMPORTACION and meta.get("id_original"):
        return str(meta["id_original"])
    return entrada.id


def consulta(db: Session, recurso, ficha_id: Optional[str] = None, *, organization_id: Optional[str] = None):
    """Las entradas de uno o varios historiales (sin ordenar)."""
    recursos = (recurso,) if isinstance(recurso, str) else tuple(recurso)
    q = db.query(AuditLog).filter(AuditLog.resource.in_(recursos))
    if ficha_id is not None:
        q = q.filter(AuditLog.resource_id == ficha_id)
    if organization_id is not None:
        q = q.filter(AuditLog.organization_id == organization_id)
    return q


def recientes_primero(q):
    return q.order_by(AuditLog.created_at.desc(), AuditLog.seq.desc(), AuditLog.id.desc())


def antiguas_primero(q):
    return q.order_by(AuditLog.created_at.asc(), AuditLog.seq.asc(), AuditLog.id.asc())


def usuarios(db: Session, ids: Iterable[Optional[str]]) -> dict:
    """id → `User` de los actores de un lote de entradas (una consulta)."""
    from app.models.user import User
    ids = {i for i in ids if i}
    if not ids:
        return {}
    # Solo los actores de entradas ya acotadas por empresa (tenant): no lista personas de otra.
    return {u.id: u for u in db.query(User).filter(User.id.in_(list(ids))).all()}


def nombre_de_sistema(idioma: Optional[str] = None) -> str:
    """Quién figura cuando no hay persona (barridos, integraciones): por el catálogo de textos."""
    from app.services.textos_de_salida import texto
    return texto("historial.sistema", idioma)


def json_o_texto(valor_: Any) -> Any:
    """Lo guardado como texto JSON, como objeto (o el texto si no es JSON)."""
    if valor_ in (None, ""):
        return None
    if isinstance(valor_, (dict, list)):
        return valor_
    try:
        return json.loads(valor_)
    except (TypeError, ValueError):
        return valor_
