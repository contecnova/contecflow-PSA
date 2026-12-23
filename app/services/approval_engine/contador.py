"""El número de «pendientes de mi aprobación» de la barra superior (PENDIENTE 78, 13-12-2026).

La barra lo pide en cada pantalla y cada minuto. Antes descargaba la bandeja entera
(`/requests/pending-my-action`, con las decisiones de cada solicitud) solo para contarla.
Ahora `/requests/pending-my-action/count` cuenta con la misma regla (`get_pending_for_user`) y
guarda el número en la caché común (`app.core.cache_compartida`: Redis si está, memoria del
proceso si no), con la clave de la empresa y de la persona, porque depende de sus permisos.

- TTL: `CACHE_COMPARTIDA_TTL_S` (ajuste común de la caché).
- Invalidación (`app.core.invalidacion_por_tablas`): al confirmar cualquier escritura en solicitudes,
  decisiones, pasos, flujos o grupos de aprobación se borran los contadores de esa empresa. Lo que
  cambia fuera de esas tablas (el responsable o la ausencia de una persona) se refleja al caducar el TTL.
- Al abrir la bandeja completa se guarda el número que se acaba de calcular.
"""
from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session

from app.core import cache_compartida as cache
from app.core.invalidacion_por_tablas import vigilar

NOMBRE = "aprobaciones.pendientes_de_mi"
vigilar(NOMBRE, {"approval_requests", "approval_decisions", "approval_request_steps",
                 "approval_workflows", "approval_steps", "approval_groups"})


def _empresa(db: Session, usuario) -> Optional[str]:
    return db.info.get("organization_id") or getattr(usuario, "organization_id", None)


def contar(db: Session, usuario) -> int:
    # import tardío: ciclo con app.services.approval_engine.requests
    from app.services.approval_engine.requests import get_pending_for_user
    return int(cache.obtener_o_calcular(NOMBRE, _empresa(db, usuario),
                                        lambda: len(get_pending_for_user(db, usuario)),
                                        partes={"u": usuario.id}))


def recordar(db: Session, usuario, total: int) -> None:
    """Guarda el número recién calculado con la bandeja completa."""
    cache.guardar(NOMBRE, _empresa(db, usuario), int(total), partes={"u": usuario.id})
