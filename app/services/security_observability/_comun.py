"""Reloj UTC, logger y organizacion de la peticion, compartidos.

Parte de `app.services.security_observability` (auditoria 2026-11, #24): se partio por responsabilidad
sin cambiar el codigo. El paquete reexporta todos los nombres.
"""
from __future__ import annotations

import logging
from datetime import timezone
from app.core.timeutil import utcnow_aware as _utcnow_aware
from app.core.codigos_de_error import error


logger = logging.getLogger("contecflow.soc")

_UTC = timezone.utc


# PENDIENTE 146: un único reloj (app/core/timeutil.py); el nombre local se conserva por compatibilidad.
_utcnow = _utcnow_aware


# ── Tenant helpers ─────────────────────────────────────────────────────────

def get_org_id(user) -> str:
    if not user.organization_id:
        raise error(400, "sin_empresa", detail="User has no organization")
    return str(user.organization_id)
