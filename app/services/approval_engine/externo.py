"""Aprobador externo: el cliente decide un paso desde su portal (PENDIENTE 76, migración 330).

Un paso con `approver_type = "cliente"` no lo decide nadie de dentro (`_aprobadores_por_tipo` no devuelve a nadie y
`_is_authorized` no lo autoriza): lo deciden los usuarios del portal de la empresa cliente de la solicitud
(`contexto.client_id`, sacado de la entidad real) con el permiso `can_approve_deliverables`. Lo demás es el motor de
siempre: la decisión es una fila de `approval_decisions` (con `approver_client_user_id` en vez de `approver_id`), el
paso avanza con `pasos.avanzar`, la decisión final vuelve a la entidad con `fuentes.aplicar` y el rastro va a la
cadena HMAC.
"""
from __future__ import annotations

import logging
import uuid
from typing import Optional

from sqlalchemy.orm import Session, joinedload

from app.core.codigos_de_error import error
from app.models.billing_reports import ApprovalDecision, ApprovalWorkflow

logger = logging.getLogger(__name__)

TIPO = "cliente"


def avisar_al_cliente_aprobador(request, step, db: Session) -> None:
    """Aviso de «pendiente de su aprobación» en la campana del portal de los que pueden decidir."""
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.approval_engine.pasos import contexto_de
    try:
        from app.services.approval_engine.pasos import contexto_de
        from app.services.portal_valor import comun
        client_id = (contexto_de(request) or {}).get("client_id")
        if client_id:
            comun.avisar(db, request.organization_id, client_id, "pv.aviso.aprobacion", "aprobaciones",
                         permiso="can_approve_deliverables", titulo=request.entity_summary or "")
    except Exception:
        logger.warning("aprobación %s: no se pudo avisar al cliente", getattr(request, "id", None), exc_info=True)


def paso_del_cliente(db: Session, req):
    """(flujo, pasos, paso) si la etapa actual tiene un paso del cliente; 409 si no."""
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.approval_engine import pasos as _pasos
    wf = db.query(ApprovalWorkflow).options(joinedload(ApprovalWorkflow.steps)) \
        .filter(ApprovalWorkflow.id == req.workflow_id).first() if req.workflow_id else None
    todos = _pasos.pasos_de(db, req, wf)
    etapa = _pasos.ramas_activas(req, _pasos.etapa(todos, req.current_step))
    paso = next((s for s in etapa if s.approver_type == TIPO), None)
    if paso is None:
        raise error(409, "portal_aprobacion_no_es_del_cliente")
    return wf, todos, paso


def decidir_como_cliente(db: Session, req, cliente, client_id: str, decision: str, nota: Optional[str]) -> None:
    """Anota la decisión del usuario del portal y deja que el motor siga (sin `commit` de la entidad aquí)."""
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.approval_engine.pasos import contexto_de
    from app.services.approval_engine.requests import _apply_approved_decision  # import tardío: ídem
    from app.services.approval_engine.requests import _apply_rejected_decision  # import tardío: ídem
    if decision not in ("approved", "rejected"):
        raise error(422, "valor_no_valido", campo="decision")
    if req.status != "pending":
        raise error(409, "solicitud_ya_en_estado", estado=req.status)
    if req.organization_id != cliente.organization_id \
            or (contexto_de(req) or {}).get("client_id") != client_id:
        raise error(404, "no_encontrado", que="solicitud")
    if not getattr(cliente, "can_approve_deliverables", False):
        raise error(403, "portal_sin_permiso", permiso="can_approve_deliverables")
    wf, todos, paso = paso_del_cliente(db, req)
    if any(d.step_order == req.current_step and d.approver_client_user_id == cliente.id for d in req.decisions or []):
        raise error(400, "voto_ya_emitido")
    db.add(ApprovalDecision(id=str(uuid.uuid4()), organization_id=req.organization_id, request_id=req.id,
                            step_order=req.current_step, approver_id=None, approver_client_user_id=cliente.id,
                            decision=decision, note=nota, step_ref=paso.id))
    db.flush()
    db.refresh(req)
    if decision == "rejected":
        _apply_rejected_decision(req, nota, cliente, db)
    else:
        _apply_approved_decision(req, wf, todos, paso, cliente, db)
