"""Integracion con Slack.

Auditoria 2026-08 (hallazgo 22). Estas rutas vivian en
`app/api/v1/endpoints/mfa.py`, un fichero de 640 lineas con **38 rutas de ocho
dominios** —MFA, organizaciones, Slack, presupuestos, planificacion asistida,
escenarios, PDF y tokens de BI— servidas por un router llamado «mfa».

La mala ubicacion no fue solo desorden: el CRUD de organizaciones estaba
escondido ahi, y por eso nadie noto que a esos endpoints les faltaba la guarda de
superadministrador que su propio `summary` anunciaba. Fue la causa proxima del P0
numero 1 de la auditoria.

**Los paths no han cambiado.** ABAC y GRC derivan el modulo de la ruta, asi que
tocarlos alteraria los permisos en silencio.
"""
from app.schemas._enlaces import UrlHttpOpcional
from fastapi import APIRouter, Depends, Body
from sqlalchemy.orm import Session
from typing import Optional, List
from pydantic import BaseModel
from app.db.session import get_db
from app.core.deps import requiere_capacidad
from app.models.user import User
from app.core.responses import APIListResponse, APIResponse
import app.services.slack_service as _slack
from app.core.codigos_de_error import desde_valor, error_http
from app.schemas.auth_payloads import (
    SlackTestIn, SlackNotifyIn,
)
from app.core.topes_de_texto import TextoNombre, TextoSecreto, largo_de_columna
from pydantic import Field

router = APIRouter()


@router.get("/slack/config", summary="Configuración Slack/Teams")
def get_slack_config(
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("integraciones.administrar")),
):
    return APIListResponse.ok(items=_slack.get_slack_config(db))


class SlackConfigCreate(BaseModel):
    platform: str = Field("slack", max_length=largo_de_columna("slack_configs.platform"))
    workspace_name: Optional[str] = Field(None, max_length=largo_de_columna("slack_configs.workspace_name"))
    bot_token: Optional[TextoSecreto] = None
    webhook_url: UrlHttpOpcional = None
    default_channel: str = Field("#contecflow-alerts", max_length=largo_de_columna("slack_configs.default_channel"))
    subscriptions: Optional[List[TextoNombre]] = None


@router.post("/slack/config", summary="Crear/actualizar configuración Slack")
def create_slack_config(
    payload: SlackConfigCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("integraciones.administrar")),
):
    return APIResponse.ok(data=_slack.create_or_update_slack_config(
        # exclude_unset: sin `bot_token` en el formulario se conserva el guardado (cifrado).
        payload.model_dump(exclude_unset=True), db, organization_id=getattr(current_user, "organization_id", None),
        actor_id=current_user.id,   # D-16: los secretos van a la credencial, con su auditoría
    ))


@router.post("/slack/test", summary="Enviar mensaje de prueba a Slack/Teams")
def test_slack(
    payload: SlackTestIn = Body(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("integraciones.administrar")),
):
    try:
        config_id = payload.config_id
        message = payload.message or "🔔 Mensaje de prueba desde Contecflow v15"
        channel = payload.channel or "#contecflow-alerts"
        return APIResponse.ok(data=_slack.test_slack_config(config_id, message, channel, db))
    except ValueError:
        raise error_http(404, "no_encontrado", que="configuracion")


@router.post("/slack/notify", summary="Enviar notificación de evento Slack")
def slack_notify(
    payload: SlackNotifyIn = Body(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("integraciones.responsables")),
):
    try:
        return APIResponse.ok(data=_slack.notify_slack(
            payload.event_type or "manual",
            payload.message or "Notificación de Contecflow",
            payload.channel,
            payload.source_id,
            db,
        ))
    except ValueError as e:
        raise desde_valor(400, e)

