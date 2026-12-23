"""Asistente único del portal de clientes — `/api/v1/portal/asistente/*` (PENDIENTE 91; docs/portal/PORTAL_DE_VALOR.md §8).

Sustituye a los tres asistentes que tenía el portal (`/portal/valor/asistente`, `/sd/portal-assistant/*` y
`/portal/ai-chat`). Con la sesión del portal (`get_current_client`); el servicio acota a la empresa cliente del
usuario y a sus permisos, y nada que escriba se crea sin `.../confirmar`. Lógica en
`app/services/portal_valor/asistente_unico.py`.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.api.v1.endpoints.client_portal import get_current_client
from app.core.ratelimit import limiter
from app.core.config import settings
from app.core.responses import APIListResponse, APIResponse
from app.db.session import get_db
from app.models.client_portal import ClientUser
from app.schemas import portal_valor as s
from app.services.portal_valor import asistente_unico as asistente

router = APIRouter()


@router.post("", summary="Preguntar al asistente del portal (cuenta, proyectos, soporte y base de conocimiento)")
@limiter.limit(settings.RATE_LIMIT_IA_PREGUNTA)
def preguntar(request: Request, payload: s.PreguntaIn, db: Session = Depends(get_db),
              cliente: ClientUser = Depends(get_current_client)):
    return APIResponse.ok(data=asistente.preguntar(db, cliente, payload.mensaje, payload.sesion, payload.idioma))


@router.post("/acciones/{accion_id}/confirmar", summary="Confirmar lo que propuso el asistente (petición o ticket)")
def confirmar(accion_id: str, db: Session = Depends(get_db), cliente: ClientUser = Depends(get_current_client)):
    return APIResponse.ok(data=asistente.confirmar(db, cliente, accion_id))


@router.post("/acciones/{accion_id}/cancelar", summary="Descartar lo que propuso el asistente")
def cancelar(accion_id: str, db: Session = Depends(get_db), cliente: ClientUser = Depends(get_current_client)):
    return APIResponse.ok(data=asistente.cancelar(db, cliente, accion_id))


@router.get("/historial", summary="Mensajes de mi conversación con el asistente")
def historial(sesion: str = Query(..., max_length=36), db: Session = Depends(get_db),
              cliente: ClientUser = Depends(get_current_client)):
    return APIListResponse.ok(items=asistente.historial(db, cliente, sesion))


@router.post("/mensajes/{mensaje_id}/valoracion", summary="Valorar una respuesta del asistente (👍/👎)")
def valorar(mensaje_id: str, payload: s.ValoracionIn, db: Session = Depends(get_db),
            cliente: ClientUser = Depends(get_current_client)):
    return APIResponse.ok(data=asistente.valorar(db, cliente, mensaje_id, payload.util, payload.comentario))
