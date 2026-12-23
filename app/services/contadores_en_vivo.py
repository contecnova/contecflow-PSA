"""Contadores de la barra superior por WebSocket (PENDIENTE 139, 22-12-2026).

Antes cada pestaña sondeaba avisos, alertas, aprobaciones pendientes y menciones cada minuto (y el chat y la campana
por su lado): unas 6 peticiones por minuto y pestaña aunque nada cambiara. Ahora, cuando cambia algo que mueve uno
de esos números, a las personas afectadas les llega por el WebSocket de avisos (`/ws/notifications`) un mensaje

    {"type": "contadores", "claves": ["aprobaciones", "avisos", ...]}

y su navegador vuelve a pedir SOLO esos contadores. El sondeo queda de respaldo, lento, mientras el socket está caído.

Cómo se detecta: un oyente `after_flush` (como el del cronómetro en `notifications.py`) mira lo que la sesión crea,
cambia o borra:

| Cambio | Clave | A quién |
|---|---|---|
| Aviso de la campana (`Notification`) | `avisos` (+ `aprobaciones`/`menciones` según su tipo) | su destinatario |
| Alerta (`Alert`) | `alertas` | su destinatario o, si es de la empresa, quien ve alertas (admin, pm, rrhh) |
| Mención | `menciones` | la persona mencionada |
| Solicitud o decisión de aprobación | `aprobaciones` | quienes pueden decidir el paso en curso y el anterior (y sus delegados) |

El mensaje sale al confirmar la transacción (`_empujar_al_confirmar`); si se deshace, no sale. Un mensaje por persona
y transacción, con las claves juntas. Nunca rompe la escritura: si algo falla, se anota y el respaldo sondea.

Lo que cambia con `UPDATE` masivo (`query.update`, p. ej. «marcar todo como leído») no pasa por los objetos de la
sesión: la pestaña que lo hace se refresca sola; las demás, con el siguiente mensaje o al volver el foco.
"""
from __future__ import annotations

import logging

from sqlalchemy import event, inspect
from sqlalchemy.orm import Session
from app.db.session import _miembros_de
from app.models.alert import Alert
from app.models.avisos import Aviso
from app.models.billing_reports import ApprovalDecision, ApprovalRequest, ApprovalStep
from app.models.enterprise import Notification
from app.models.epics import Mention
from app.models.user import User

logger = logging.getLogger(__name__)

#: Tipo del mensaje por WebSocket.
TIPO = "contadores"

#: Claves que entiende el navegador (`frontend/src/hooks/useContadoresEnVivo.ts`).
AVISOS, ALERTAS, APROBACIONES, MENCIONES = "avisos", "alertas", "aprobaciones", "menciones"

#: Roles que ven las alertas de la empresa (capacidad `alertas.ver`, `app/core/capacidades.py`).
_ROLES_DE_ALERTAS = ("admin", "pm", "hr")


def _anotar(destinos: dict, user_id, *claves: str) -> None:
    if user_id:
        destinos.setdefault(str(user_id), set()).update(claves)


def _por_aviso(sesion, obj, destinos: dict, empresas_con_alertas: set) -> None:
    if isinstance(obj, Alert):
        if obj.user_id:
            _anotar(destinos, obj.user_id, ALERTAS)
        elif getattr(obj, "organization_id", None):
            empresas_con_alertas.add(obj.organization_id)
    elif isinstance(obj, Notification):
        tipo = str(getattr(obj.type, "value", obj.type) or "")
        extra = (APROBACIONES,) if tipo == "approval_requested" else (MENCIONES,) if tipo in ("mention", "task_mentioned") else ()
        _anotar(destinos, obj.user_id, AVISOS, *extra)


def _pasos_tocados(obj) -> set:
    """`(solicitud, paso)` del paso en curso y, si acaba de cambiar, del anterior."""
    pasos = {obj.current_step}
    historia = inspect(obj).attrs.current_step.history
    pasos.update(historia.deleted or ())
    return {(obj, p) for p in pasos if p is not None}


def _aprobadores(sesion, tocados: set) -> set:
    # import tardío: ciclo con app.services.approval_engine._base
    from app.services.approval_engine._base import aprobadores_del_paso
    ids: set = set()
    for solicitud, orden in tocados:
        if not solicitud.workflow_id:
            continue
        paso = (sesion.query(ApprovalStep)
                .filter(ApprovalStep.workflow_id == solicitud.workflow_id, ApprovalStep.step_order == orden).first())
        ids |= aprobadores_del_paso(solicitud, paso, sesion)
    if ids:
        ids |= {d for (d,) in sesion.query(User.away_delegate_id)
                .filter(User.id.in_(ids), User.away_delegate_id.isnot(None)).all()}
    return {i for i in ids if i}


def _de_alertas(sesion, empresas: set) -> set:
    ids: set = set()
    for org in empresas:
        ids |= {u for (u,) in sesion.query(User.id).filter(User.is_active.is_(True), _miembros_de(User, org),
                                                         User.role.in_(_ROLES_DE_ALERTAS)).all()}
    return ids


def destinos_de_la_sesion(sesion) -> dict:
    """``{user_id: {claves}}`` de lo que esta sesión acaba de escribir."""
    destinos: dict = {}
    empresas_con_alertas: set = set()
    solicitudes: set = set()
    with sesion.no_autoflush:  # las consultas de aquí no pueden disparar otro flush
        for obj in (*sesion.new, *sesion.dirty, *sesion.deleted):
            if isinstance(obj, Aviso):
                _por_aviso(sesion, obj, destinos, empresas_con_alertas)
            elif isinstance(obj, Mention):
                _anotar(destinos, obj.mentioned_user, MENCIONES)
            elif isinstance(obj, ApprovalRequest):
                solicitudes |= _pasos_tocados(obj)
            elif isinstance(obj, ApprovalDecision) and obj.request_id:
                solicitud = sesion.get(ApprovalRequest, obj.request_id)
                if solicitud is not None:
                    solicitudes |= _pasos_tocados(solicitud)
                    _anotar(destinos, obj.approver_id, APROBACIONES)
                    _anotar(destinos, obj.delegate_to, APROBACIONES)
        for uid in _aprobadores(sesion, solicitudes):
            _anotar(destinos, uid, APROBACIONES)
        for uid in _de_alertas(sesion, empresas_con_alertas):
            _anotar(destinos, uid, ALERTAS)
    return destinos


@event.listens_for(Session, "after_flush")
def _contadores_cambiados(sesion, flush_context) -> None:
    try:
        destinos = destinos_de_la_sesion(sesion)
    except Exception:
        logger.debug("contadores en vivo: no se pudieron calcular los destinos", exc_info=True)
        return
    if not destinos:
        return
    # import tardío: ciclo con app.services.notifications
    from app.services.notifications import _PENDIENTES, _empujar_al_confirmar
    pendientes = {uid: carga for uid, carga in (sesion.info.get(_PENDIENTES) or ())
                  if isinstance(carga, dict) and carga.get("type") == TIPO}
    for uid, claves in destinos.items():
        if uid in pendientes:  # un mensaje por persona y transacción, con todas sus claves
            pendientes[uid]["claves"] = sorted(set(pendientes[uid]["claves"]) | claves)
        else:
            _empujar_al_confirmar(sesion, uid, {"type": TIPO, "claves": sorted(claves)})
