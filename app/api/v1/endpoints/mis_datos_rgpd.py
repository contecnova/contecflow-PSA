"""«Mis datos personales (RGPD)»: autoservicio del interesado (04-12-2026).

Dos routers con la misma lógica (`app/services/rgpd_autoservicio.py`):

- `router` (`/mis-datos-rgpd`): empleados y demás personas con cuenta en la aplicación.
- `router_portal` (`/portal/mis-datos-rgpd`): contactos del portal de clientes, identificados
  por su correo (`subject_email`).

El sujeto sale de la sesión, nunca del cuerpo. La tramitación sigue siendo del administrador.
"""
from __future__ import annotations

import json
from typing import Optional

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.endpoints.client_portal import get_current_client
from app.core.deps import get_current_user
from app.core.ratelimit import limiter
from app.core.config import settings
from app.core.responses import APIResponse
from app.db.session import get_db
from app.models.client_portal import ClientUser
from app.models.user import User
from app.services import rgpd_autoservicio as _svc

router = APIRouter()
router_portal = APIRouter()


class SolicitudPropiaIn(BaseModel):
    """Qué derecho pide. Sin persona ni correo: el sujeto es quien tiene la sesión."""
    request_type: str = Field(..., max_length=20)
    notes: Optional[str] = Field(None, max_length=2000)


def _descarga(datos: dict) -> Response:
    return Response(content=json.dumps(datos, ensure_ascii=False, default=str, indent=2),
                    media_type="application/json",
                    headers={"Content-Disposition": 'attachment; filename="mis-datos.json"'})


# ── Personas de la aplicación ─────────────────────────────────────────────────

@router.get("/solicitudes", summary="Mis solicitudes RGPD")
def mis_solicitudes(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return APIResponse.ok(data=_svc.listar(db, current_user))


@router.post("/solicitudes", summary="Pedir un derecho RGPD sobre mí")
@limiter.limit(settings.RATE_LIMIT_RGPD_SOLICITUD)
def pedir_mi_derecho(payload: SolicitudPropiaIn, request: Request, db: Session = Depends(get_db),
                     current_user: User = Depends(get_current_user)):
    return APIResponse.ok(data=_svc.pedir(db, current_user, payload.request_type, payload.notes))


@router.get("/solicitudes/{solicitud_id}/copia", summary="Descargar la copia de una solicitud mía completada")
@limiter.limit(settings.RATE_LIMIT_RGPD_GESTION)
def mi_copia(solicitud_id: str, request: Request, db: Session = Depends(get_db),
             current_user: User = Depends(get_current_user)):
    return _descarga(_svc.copia_propia(db, solicitud_id, current_user))


# ── Contactos del portal de clientes ──────────────────────────────────────────

@router_portal.get("/solicitudes", summary="Mis solicitudes RGPD (portal)")
def mis_solicitudes_portal(db: Session = Depends(get_db), current_client: ClientUser = Depends(get_current_client)):
    return APIResponse.ok(data=_svc.listar(db, current_client))


@router_portal.post("/solicitudes", summary="Pedir un derecho RGPD sobre mí (portal)")
@limiter.limit(settings.RATE_LIMIT_RGPD_SOLICITUD)
def pedir_mi_derecho_portal(payload: SolicitudPropiaIn, request: Request, db: Session = Depends(get_db),
                            current_client: ClientUser = Depends(get_current_client)):
    return APIResponse.ok(data=_svc.pedir(db, current_client, payload.request_type, payload.notes))


@router_portal.get("/solicitudes/{solicitud_id}/copia", summary="Descargar la copia de una solicitud mía completada (portal)")
@limiter.limit(settings.RATE_LIMIT_RGPD_GESTION)
def mi_copia_portal(solicitud_id: str, request: Request, db: Session = Depends(get_db),
                    current_client: ClientUser = Depends(get_current_client)):
    return _descarga(_svc.copia_propia(db, solicitud_id, current_client))
