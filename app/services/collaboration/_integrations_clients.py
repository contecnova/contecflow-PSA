"""Wrappers de las APIs externas (Jira / GitHub / GitLab / Google / M365).

Expuestos via slash commands del bot Bridge.
Funciones devuelven dict con `ok` y resultado, o `error` si falla.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Optional

import httpx

from app.services.settings_service import outbound_http_timeout
from app.core.config import settings
from app.services.textos_de_salida import texto
from app.core.resumen_de_error import resumen_de_error
from app.services.integration_credentials_service import CONEXION_COLABORACION, secreto_de_conexion
from sqlalchemy.orm import object_session

logger = logging.getLogger(__name__)

# §5 (auditoría 22-11-2026): `jira_create_issue`, `github_create_issue`,
# `gitlab_create_issue`, `google_calendar_create` y `m365_send_mail` no los
# llamaba nadie (ningún slash command): retirados. Quedan los listados de
# calendario, que sí usan `admin` y el panel.


def _token_for(integration, clave: str = "access_token") -> Optional[str]:
    """Token OAuth de la integración. D-16 resto (migración 253): en el almacén común de credenciales
    (`conexion.colaboracion`, `conexion_id` = id de la integración), cifrado con `encrypt_value`."""
    if not integration:
        return None
    db = object_session(integration)
    if db is None:
        return None
    return secreto_de_conexion(db, CONEXION_COLABORACION, integration.id, clave)


# ── Refresco del token (PENDIENTE 24, 06-12-2026) ───────────────────────────
# Antes nadie usaba el `refresh_token`: al caducar el `access_token` la integración devolvía 401 y el calendario
# salía vacío sin avisar a nadie. Ahora se refresca poco antes de caducar y tras un 401; si el proveedor ya no lo
# acepta (permiso retirado, refresco caducado), la integración queda marcada `requiere_autorizar` y quien la creó
# recibe un aviso en su idioma (una vez, hasta que se vuelva a autorizar).

#: Margen antes de `token_expires_at` en el que ya se refresca.
MARGEN_DE_REFRESCO = timedelta(seconds=settings.INTEGRACIONES_REFRESCO_MARGEN_S)
MARCA_DE_AUTORIZAR = "requiere_autorizar"


def _caduca_ya(integration) -> bool:
    caduca = getattr(integration, "token_expires_at", None)
    if caduca is None:
        return False
    if caduca.tzinfo is None:
        caduca = caduca.replace(tzinfo=timezone.utc)
    return caduca - MARGEN_DE_REFRESCO <= datetime.now(timezone.utc)


def _pedir_autorizacion(integration) -> None:
    """Marca la integración y avisa a quien la creó (solo la primera vez). No lanza."""
    db = object_session(integration)
    if db is None or (integration.config or {}).get(MARCA_DE_AUTORIZAR):
        return
    try:
        integration.config = {**(integration.config or {}), MARCA_DE_AUTORIZAR: True}
        if integration.created_by:
            from app.services.notifications import notify_user
            nombre = integration.name or ""
            notify_user(db, integration.created_by, "system",
                        texto("aviso.integracion_autorizar.titulo", nombre=nombre),
                        texto("aviso.integracion_autorizar.cuerpo"),
                        "collaboration_integration", integration.id, "/settings/chat-admin",
                        aviso={"titulo": "aviso.integracion_autorizar.titulo",
                               "cuerpo": "aviso.integracion_autorizar.cuerpo", "params": {"nombre": nombre}})
        db.commit()
    except Exception:
        db.rollback()
        logger.warning("integración %s: aviso de volver a autorizar no guardado", integration.id, exc_info=True)


async def _token_vigente(integration, *, forzar: bool = False) -> Optional[str]:
    """El `access_token` vigente; lo refresca si está a punto de caducar (o con `forzar`, tras un 401)."""
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.collaboration.admin import guardar_tokens_de_oauth
    token = _token_for(integration)
    if token and not forzar and not _caduca_ya(integration):
        return token
    # import tardío: los tests sustituyen `refrescar_tokens`
    from app.services.collaboration._integrations import refrescar_tokens
    refresco = _token_for(integration, "refresh_token")
    datos = await refrescar_tokens(getattr(integration.kind, "value", integration.kind), refresco)
    if not datos:
        _pedir_autorizacion(integration)
        return None
    datos.setdefault("refresh_token", refresco)   # Google no repite el refresh_token
    guardar_tokens_de_oauth(object_session(integration), integration.id, datos, integration.organization_id)
    return datos["access_token"]


async def _consultar(integration, url: str, params: Optional[dict] = None) -> dict:
    """GET con el token vigente; tras un 401 refresca una vez y repite."""
    token = await _token_vigente(integration)
    if not token:
        return {"error": texto("chat.oauth.requiere_autorizar")}
    async with httpx.AsyncClient(timeout=outbound_http_timeout(default=15)) as c:
        r = await c.get(url, headers={"Authorization": f"Bearer {token}"}, params=params)
        if r.status_code == 401:
            token = await _token_vigente(integration, forzar=True)
            if not token:
                return {"error": texto("chat.oauth.requiere_autorizar")}
            r = await c.get(url, headers={"Authorization": f"Bearer {token}"}, params=params)
    return {"ok": r.status_code < 400, "status": r.status_code, "body": r.json()}


# ── Jira ────────────────────────────────────────────────────────────────────
async def google_calendar_list(
    integration,
    max_results: int = 10,
    *,
    desde_iso: Optional[str] = None,
    hasta_iso: Optional[str] = None,
) -> dict:
    """Eventos del calendario primario, opcionalmente acotados a una ventana.

    Auditoría 2026-08. `orderBy=startTime` ordena ascendente desde el principio
    del calendario, así que sin `timeMin` esto devolvía los eventos MÁS
    ANTIGUOS —los de hace años— presentándolos como «próximos». La ventana no es
    un extra: es lo que hace que el orden ascendente signifique lo que dice.
    """
    url = "https://www.googleapis.com/calendar/v3/calendars/primary/events"
    params: dict = {
        "maxResults": max_results,
        "orderBy": "startTime",
        "singleEvents": True,
    }
    if desde_iso:
        params["timeMin"] = desde_iso
    if hasta_iso:
        params["timeMax"] = hasta_iso
    try:
        # SSRF: host fijo de plataforma (www.googleapis.com)
        return await _consultar(integration, url, params)
    except Exception as exc:
        logger.warning("google_calendar_list: excepcion ignorada", exc_info=True)
        return {**resumen_de_error(exc, codigo="servicio_externo_fallido", servicio="Google Calendar")}


async def m365_calendar_list(
    integration,
    top: int = 10,
    *,
    desde_iso: Optional[str] = None,
    hasta_iso: Optional[str] = None,
) -> dict:
    """Eventos del calendario del usuario, opcionalmente acotados a una ventana.

    Auditoría 2026-08: mismo defecto que en Google. `$orderby=start/dateTime`
    con `$top` y sin filtro devuelve los eventos más antiguos de la cuenta.

    Se usa `calendarView`, que es el recurso que Graph destina a una ventana
    temporal, y no `events` con `$filter`: `calendarView` expande las series
    periódicas en sus apariciones concretas, mientras que `events` devuelve la
    serie maestra con su fecha de inicio original —una reunión semanal creada en
    2024 aparecería como un evento de 2024 y no en la semana que viene—.
    """
    if desde_iso and hasta_iso:
        url = (
            f"{settings.MICROSOFT_GRAPH_BASE}/v1.0/me/calendarView"
            f"?startDateTime={desde_iso}&endDateTime={hasta_iso}"
            f"&$top={top}&$orderby=start/dateTime"
        )
    else:
        url = f"{settings.MICROSOFT_GRAPH_BASE}/v1.0/me/events?$top={top}&$orderby=start/dateTime"
    try:
        # SSRF: host fijo de plataforma (settings.MICROSOFT_GRAPH_BASE)
        return await _consultar(integration, url)
    except Exception as exc:
        logger.warning("m365_calendar_list: excepcion ignorada", exc_info=True)
        return {**resumen_de_error(exc, codigo="servicio_externo_fallido", servicio="Microsoft 365")}
