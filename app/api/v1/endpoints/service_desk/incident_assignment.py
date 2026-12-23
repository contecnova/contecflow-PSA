"""
incident_assignment.py — ML-enhanced incident assignment REST endpoints.

Routes:
  POST /sd/tickets/{ticket_id}/recommend-assignment — get ML recommendation
  GET  /sd/assignment/stats                         — assignment model stats
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, requiere_capacidad
from app.core.ratelimit import limiter
from app.core.config import settings
from app.core.responses import APIResponse
from app.db.session import get_db
from app.models.user import User
from app.services.service_desk.incident_assignment_service import (
    get_assignment_stats,
    recommend_assignment,
)
from app.core.topes_de_texto import TextoCodigo, TextoId, TextoLargo, TextoNombre

router = APIRouter(tags=["Service Desk - ML Assignment"])


class CandidateAgentIn(BaseModel):
    user_id: TextoId
    name: TextoNombre = ""
    active_tickets: int = 0
    capacity: int = 10
    specializations: list[TextoNombre] = Field(default_factory=list)
    is_on_call: bool = False
    group_id: Optional[TextoId] = None


class AssignmentRequestIn(BaseModel):
    title: str = Field(default="", max_length=500)
    description: TextoLargo = ""
    priority: TextoCodigo = "p3_medium"
    ticket_type: TextoCodigo = "incident"
    candidate_agents: list[CandidateAgentIn] = Field(default_factory=list, max_length=50)


@router.post(
    "/tickets/{ticket_id}/recommend-assignment",
    summary="Recomendación ML de asignación de ticket",
)
@router.post(
    "/incidents/{ticket_id}/assign/recommend",
    summary="Recomendación ML de asignación de ticket (compat)",
)
@limiter.limit(settings.RATE_LIMIT_IA_ANALISIS)
def recommend_ticket_assignment(
    request: Request,
    ticket_id: str,
    body: AssignmentRequestIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("sd.completo")),  # auditoria 2026-09: dominio: operacion diaria del service desk
):
    org_id = getattr(current_user, "organization_id", None)
    return APIResponse.ok(data=recommend_assignment(
        db,
        ticket_id=ticket_id,
        title=body.title,
        description=body.description,
        priority=body.priority,
        ticket_type=body.ticket_type,
        org_id=org_id,
        candidate_agents=[a.model_dump() for a in body.candidate_agents],
    ))


# 10-12-2026 (PENDIENTE 62): la retirada de PENDIENTE 33 (08-12-2026) debía quitar solo el alias obsoleto
# `/incidents/assign/stats` (docs/integraciones/RUTAS_OBSOLETAS.md lo da como sustituto de ESTA ruta), pero se llevó
# también la ruta buena y el panel de asignación del service desk (`IncidentAssignmentPanel`) recibía 404.
@router.get("/assignment/stats", summary="Estadísticas del motor de asignación ML")
@limiter.limit(settings.RATE_LIMIT_LECTURA)
def assignment_stats(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    org_id = getattr(current_user, "organization_id", None)
    return APIResponse.ok(data=get_assignment_stats(db, org_id=org_id))
