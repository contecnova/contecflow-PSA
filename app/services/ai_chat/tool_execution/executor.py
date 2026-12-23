"""Dispatcher central: ``execute_tool`` enruta cada llamada a su handler."""
from __future__ import annotations

import logging
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models.user import User, UserRole
from app.services.ai_chat.tool_execution.textos import mensaje as _msg
from app.services.ai_chat.tool_execution import (
    analitica,
    crm,
    delivery,
    documentos,
    finance,
    meetings,
    okrs,
    projects,
    resources,
    risks,
    software,
    system,
    tasks,
    tickets,
)
from app.core.resumen_de_error import resumen_de_error

_logger = logging.getLogger("v16_core")

# Registro tool_name -> handler(tool_input, db, user, now, is_financial_role).
_HANDLERS: dict = {}
for _mod in (
    projects,
    risks,
    tasks,
    tickets,
    delivery,
    finance,
    okrs,
    resources,
    crm,
    system,
    meetings,   # 19-11-2026: asistente de reuniones
    software,   # 19-11-2026: CMDB de software y vulnerabilidades
    analitica,  # 29-11-2026 (F4): motor analítico (métricas, pregunta y explicar cambio)
    documentos,  # 30-11-2026 (F2 gestor documental): buscar y preguntar a los documentos con cita
):
    _HANDLERS.update(_mod.HANDLERS)


def execute_tool(tool_name: str, tool_input: dict, db: Session, user: User) -> dict:
    """Execute a tool call from the agent."""
    # Segunda auditoría 2026-11: el acceso lo decide `politica.denegacion`; este
    # indicador sigue en la firma de los handlers, pero ya no lo usa ninguno.
    is_financial_role = (
        getattr(user, "is_superadmin", False)
        or getattr(user, "role", None) in (UserRole.admin, UserRole.hr)
    )
    now = datetime.now(timezone.utc)
    try:
        handler = _HANDLERS.get(tool_name)
        if handler is None:
            return {"error": _msg(db, user, "herramienta_desconocida", nombre=tool_name)}
        # Segunda auditoría 2026-11: la guarda de rol y la matriz GRC del
        # endpoint REST equivalente (`politica.POLITICAS`), antes de ejecutar.
        from app.services.ai_chat.tool_execution.politica import denegacion
        motivo = denegacion(db, user, tool_name)
        if motivo:
            return {"error": motivo}
        return handler(tool_input, db, user, now, is_financial_role)
    except Exception as e:
        _logger.warning("execute_tool: excepcion ignorada", exc_info=True)
        return {**resumen_de_error(e)}
