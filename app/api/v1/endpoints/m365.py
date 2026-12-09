"""
Microsoft 365 deep integration — Calendar sync + Teams notifications.

Calendar sync:
  GET  /m365/calendar/events          — list synced calendar events
  POST /m365/calendar/sync            — pull events via Microsoft Graph
  POST /m365/calendar/push-milestone  — create/update calendar event for a milestone
  DELETE /m365/calendar/events/{id}   — remove synced event

Teams notifications:
  POST /m365/teams/notify             — send adaptive card to Teams channel
  POST /m365/teams/webhooks/incoming  — receive Teams bot webhook payload
  GET  /m365/status                   — connection status + stats

Milestones auto-sync:
  POST /m365/calendar/sync-milestones — push all upcoming milestones as calendar events

NOTE: Graph calls use the ACTIVE company's own "Microsoft 365 / Graph" credential
      (tenant, client id, client secret; 23-11-2026, audit 03 A-MP3). The global
      AZURE_* are a platform credential used only with M365_PLATFORM_CREDENTIALS_ENABLED.
      When not configured, endpoints return 503 with setup instructions.
"""

from datetime import datetime, timedelta
from app.core.timeutil import utcnow
from typing import Optional
import logging
import httpx

from fastapi import APIRouter, Depends
from app.schemas.m365 import CalendarEventCreate, TeamsNotification, MilestoneSyncRequest
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.deps import get_current_user, get_db, requiere_capacidad
from app.core.responses import APIListResponse, APIResponse
from app.models.user import User
from app.core.abac_enforce import enforce_abac
from app.services import m365_service
from app.core import timeutil
from app.services.settings_service import outbound_http_timeout
from app.core.codigos_de_error import error_http
from app.services.textos_de_salida import texto
from app.core.constantes import NOMBRE_DEL_PRODUCTO

router = APIRouter()
logger = logging.getLogger(__name__)

# ── Helpers (delegated to m365_service) ──────────────────────────────────────
# Only the helpers actually referenced by the endpoints below are aliased;
# unused passthroughs (GRAPH_BASE, get_graph_token{,_sync}; graph_patch, retirado el 23-11-2026) have
# been removed — they live in m365_service and can be imported directly there.
_m365_configured = m365_service.m365_configured
_require_m365 = m365_service.require_m365
_graph_get = m365_service.graph_get
_graph_post = m365_service.graph_post
_graph_delete = m365_service.graph_delete
_graph_get_sync = m365_service.graph_get_sync
_graph_post_sync = m365_service.graph_post_sync


def _empresa(usuario) -> Optional[str]:
    """Empresa activa: sus credenciales de Graph (23-11-2026, 03 A-MP3)."""
    from app.services.service_desk.scoping import empresa_activa
    return empresa_activa(usuario)


# ── Status endpoint ──────────────────────────────────────────────────────────

@router.get("/status")
def m365_status(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    from app.services.settings_service import get_runtime_bool
    from app.services.m365_bi_embed_service import webhook_de_teams_de_la_empresa
    org_id = _empresa(current_user)
    origen = m365_service.origen_de_credenciales(db, org_id)
    configured = origen is not None
    teams_ok = bool(webhook_de_teams_de_la_empresa(db, org_id))
    return APIResponse.ok(data={
        "graph_configured":            configured,
        "calendar_sync_enabled":       get_runtime_bool(db, "M365_CALENDAR_SYNC_ENABLED", org_id),
        "teams_notifications_enabled": get_runtime_bool(db, "M365_TEAMS_NOTIFICATIONS_ENABLED", org_id),
        "teams_webhook_configured":    teams_ok,
        # 23-11-2026: `empresa` (credencial propia), `plataforma` (AZURE_* con
        # M365_PLATFORM_CREDENTIALS_ENABLED) o None.
        "credential_source":           origen,
        # Mismas claves que antes (la pantalla las pinta), pero de la EMPRESA:
        # cada campo de su credencial «Microsoft 365 / Graph», no el entorno.
        "required_env_vars": {
            **m365_service.campos_configurados(db, org_id, origen),
            "TEAMS_WEBHOOK_URL":   teams_ok,
        },
    })


# ── Calendar endpoints ────────────────────────────────────────────────────────

@router.post("/calendar/sync")
async def sync_calendar_events(
    user_upn: str,
    days: int = 14,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("integraciones.administrar")),  # auditoria 2026-09: sensible: credenciales de Microsoft 365
):
    """Pull upcoming calendar events for the given user via Microsoft Graph."""
    from app.core.async_db import run_db
    org = _empresa(_)
    await run_db(_require_m365, db, org)
    # Auditoria 2026-11 (#15): solo buzones de usuarios de la organizacion.
    user_upn = await run_db(m365_service.buzon_de_la_organizacion, db, _, user_upn)
    start = utcnow().strftime("%Y-%m-%dT%H:%M:%S")
    end   = (utcnow() + timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%S")
    try:
        # PENDIENTE 47: todas las páginas (`@odata.nextLink`); antes, solo las 50 primeras.
        data = await m365_service.todas_las_paginas(
            _graph_get,
            f"/users/{user_upn}/calendarView?startDateTime={start}Z&endDateTime={end}Z&$top=50"
            "&$select=id,subject,start,end,location,webLink,attendees",
            db=db, org_id=org,
        )
        events = data.get("value", [])
        return APIResponse.ok(data={"pulled": len(events), "events": events})
    except httpx.HTTPStatusError as e:
        logger.warning("Graph API sync failed: status=%s", e.response.status_code)
        raise error_http(e.response.status_code, "servicio_externo_fallo", detail="Graph API request failed", servicio="Microsoft Graph")


@router.post("/calendar/events")
async def create_calendar_event(
    body: CalendarEventCreate,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("integraciones.administrar")),  # auditoria 2026-09: sensible: credenciales de Microsoft 365
):
    """Create a calendar event in the specified user's Microsoft 365 calendar."""
    from app.core.async_db import run_db
    org = _empresa(_)
    await run_db(_require_m365, db, org)
    buzon = await run_db(m365_service.buzon_de_la_organizacion, db, _, body.user_upn)
    payload = {
        "subject": body.subject,
        "start": {"dateTime": body.start_dt.isoformat(), "timeZone": "UTC"},
        "end":   {"dateTime": body.end_dt.isoformat(),   "timeZone": "UTC"},
        "body":  {"contentType": "HTML", "content": body.body or ""},
        "location": {"displayName": body.location or ""},
        "attendees": [
            {"emailAddress": {"address": email}, "type": "required"}
            for email in body.attendees
        ],
    }
    try:
        result = await _graph_post(f"/users/{buzon}/events", payload, db=db, org_id=org)
        return APIResponse.ok(data={"id": result.get("id"), "webLink": result.get("webLink"), "subject": result.get("subject")})
    except httpx.HTTPStatusError as e:
        logger.warning("Graph API create event failed: status=%s", e.response.status_code)
        raise error_http(e.response.status_code, "servicio_externo_fallo", detail="Graph API request failed", servicio="Microsoft Graph")


@router.delete("/calendar/events/{event_id}")
async def delete_calendar_event(
    event_id: str,
    user_upn: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("integraciones.administrar")),  # auditoria 2026-09: sensible: credenciales de Microsoft 365
):
    # Audit #C7: ABAC enforcement reads from DB; offload to threadpool so the
    # sync ORM call does not block the event loop. The Graph API call is
    # legitimately async (httpx).
    from app.core.async_db import run_db
    await run_db(enforce_abac, db, current_user, "m365_calendar_event", event_id, action="delete")
    org = _empresa(current_user)
    await run_db(_require_m365, db, org)
    buzon = await run_db(m365_service.buzon_de_la_organizacion, db, current_user, user_upn)
    from urllib.parse import quote
    try:
        await _graph_delete(f"/users/{buzon}/events/{quote(event_id, safe='')}", db=db, org_id=org)
    except httpx.HTTPStatusError as e:
        logger.warning("Graph API delete event failed: status=%s", e.response.status_code)
        raise error_http(e.response.status_code, "servicio_externo_fallo", detail="Graph API request failed", servicio="Microsoft Graph")
    return APIResponse.ok(data={"ok": True})


@router.post("/calendar/sync-milestones")
def sync_milestones_to_calendar(
    req: MilestoneSyncRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("integraciones.administrar")),  # auditoria 2026-09: sensible: credenciales de Microsoft 365
):
    """Push upcoming project milestones as Microsoft 365 calendar events."""
    org = _empresa(current_user)
    _require_m365(db, org)
    buzon = m365_service.buzon_de_la_organizacion(db, current_user, req.user_upn)

    cutoff = timeutil.today() + timedelta(days=req.days_ahead)
    milestones = m365_service.get_upcoming_milestones(db, cutoff, limit=50)

    created = []
    errors  = []
    for ms in milestones:
        if not ms.due_date:
            continue
        start_dt = datetime.combine(ms.due_date, datetime.min.time())
        end_dt   = start_dt + timedelta(hours=1)
        payload  = {
            "subject": f"[Milestone] {ms.name}",
            "start":   {"dateTime": start_dt.isoformat(), "timeZone": "UTC"},
            "end":     {"dateTime": end_dt.isoformat(),   "timeZone": "UTC"},
            "body":    {"contentType": "text", "content": ms.description or ""},
        }
        try:
            result = _graph_post_sync(f"/users/{buzon}/events", payload, db=db, org_id=org)
            created.append({"milestone_id": ms.id, "event_id": result.get("id")})
        except Exception as e:
            logger.warning("sync_milestones_to_calendar: excepcion ignorada", exc_info=True)
            errors.append({"milestone_id": ms.id, "error": str(e)})

    return APIResponse.ok(data={"created": len(created), "errors": errors, "details": created})


# ── Teams notification endpoints ──────────────────────────────────────────────

async def _webhook_de_teams(db, usuario):
    """El webhook de Teams de la empresa activa (2026-11-22, A-MP4: antes el
    `TEAMS_WEBHOOK_URL` global, el mismo canal para todas las empresas)."""
    from app.core.async_db import run_db
    from app.services.m365_bi_embed_service import webhook_de_teams_de_la_empresa
    from app.services.service_desk.scoping import empresa_activa
    return await run_db(webhook_de_teams_de_la_empresa, db, empresa_activa(usuario))


@router.post("/teams/notify")
async def send_teams_notification(
    body: TeamsNotification,
    _: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("integraciones.administrar")),  # auditoria 2026-09: sensible: credenciales de Microsoft 365
    db: Session = Depends(get_db),
):
    """Send an Adaptive Card-style message to a Microsoft Teams channel via incoming webhook."""
    from app.core.outbound_url import validate_outbound_url
    webhook_url = body.webhook_url or await _webhook_de_teams(db, _rol)
    if not webhook_url:
        raise error_http(503, "integracion_no_configurada", detail="TEAMS_WEBHOOK_URL not configured", nombre="Teams")
    # Auditoria 2026-11 (#25): la URL llegaba del cuerpo sin validar (SSRF).
    webhook_url = validate_outbound_url(webhook_url, field="webhook_url", require_https=True)

    card = {
        "@type": "MessageCard",
        "@context": "http://schema.org/extensions",
        "themeColor": body.color,
        "summary": body.title,
        "sections": [{
            "activityTitle": body.title,
            "activityText":  body.text,
            "markdown": True,
        }],
    }
    # D-13 (30-11-2026): el envio es el de la API unica de mensajeria
    # (`integrations.send_teams_card`, por `entrega_saliente`).
    from app.core.async_db import run_db
    from app.services.integrations import send_teams_card

    r = await run_db(send_teams_card, webhook_url, card, estados_ok=(200, 202),
                     timeout=outbound_http_timeout(default=15))
    if not r["ok"]:
        logger.warning("Teams webhook notify failed: status=%s", r.get("status"))
        raise error_http(502, "webhook_entrega_fallida", detail="Teams webhook delivery failed", servicio="Teams")
    return APIResponse.ok(data={"ok": True, "status": r.get("status")})


@router.post("/teams/notify-project")
async def notify_project_milestone(
    project_name: str,
    milestone_name: str,
    due_date: str,
    _: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("integraciones.administrar")),  # auditoria 2026-09: sensible: credenciales de Microsoft 365
    db: Session = Depends(get_db),
):
    """Send a formatted Teams notification about an upcoming milestone."""
    webhook_url = await _webhook_de_teams(db, _rol)
    if not webhook_url:
        raise error_http(503, "integracion_no_configurada", detail="TEAMS_WEBHOOK_URL not configured", nombre="Teams")

    card = {
        "@type": "MessageCard",
        "@context": "http://schema.org/extensions",
        "themeColor": "FF8C00",
        "summary": texto("m365.hito.resumen", hito=milestone_name),
        "sections": [{
            "activityTitle": texto("m365.hito.titulo", proyecto=project_name),
            "activityText": texto("m365.hito.texto", hito=milestone_name, fecha=due_date),
            "markdown": True,
        }],
    }
    # 23-11-2026 (01 M7): mismo guardia que el envío síncrono (IP conectada).
    # D-13 (30-11-2026): por la API unica de mensajeria (valida la URL y la IP).
    from app.core.async_db import run_db
    from app.services.integrations import send_teams_card
    r = await run_db(send_teams_card, webhook_url, card, estados_ok=(200, 202),
                     timeout=outbound_http_timeout(default=15))

    if not r["ok"]:
        logger.warning("Teams milestone webhook notify failed: status=%s", r.get("status"))
        raise error_http(502, "webhook_entrega_fallida", detail="Teams webhook delivery failed", servicio="Teams")
    return APIResponse.ok(data={"ok": True})


@router.post("/teams/webhooks/incoming")
def receive_teams_webhook(
    payload: dict,
    _: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("integraciones.administrar")),  # auditoria 2026-09: sensible: credenciales de Microsoft 365
):
    # Audit #C7: converted async→def — no awaits inside, was unnecessarily on
    # the event loop. Now runs in FastAPI's threadpool.
    """
    Receive incoming messages from a Teams bot (e.g. task updates, commands).
    Processes: 'create_task', 'list_projects', 'log_hours' commands from Teams chat.

    NOTE (audit #94): the response strings below are *intentional* UX fallbacks
    — short bot replies that point the user to the correct NexusPM screen.
    They are NOT stub placeholders for a missing backend implementation;
    the actual data (tasks, projects, imputations) lives in their own endpoints
    and the Teams bot is only meant to be a thin shortcut. Keep them as
    constants here so the bot's surface is reviewable in one place.
    """
    text = payload.get("text", "").lower().strip()
    command = payload.get("command") or text.split()[0] if text else ""

    # 30-11-2026: respuestas del catálogo (`m365.bot.*`, antes castellano fijo y con otro nombre de producto).
    if "create_task" in command or "nueva tarea" in text:
        return {"type": "message", "text": texto("m365.bot.tarea", producto=NOMBRE_DEL_PRODUCTO)}
    if "log_hours" in command or "imputar" in text:
        return {"type": "message", "text": texto("m365.bot.horas", producto=NOMBRE_DEL_PRODUCTO)}
    if "projects" in command or "proyectos" in text:
        return {"type": "message", "text": texto("m365.bot.proyectos", producto=NOMBRE_DEL_PRODUCTO)}

    # Saludo / ayuda cuando no se reconoce la orden.
    return {"type": "message", "text": texto("m365.bot.ayuda")}


# ── User presence ──────────────────────────────────────────────────────────────

@router.get("/users/presence", summary="Presencia en tiempo real de usuarios M365")
async def get_users_presence(
    upns: str,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """
    Returns real-time presence for a comma-separated list of UPNs.
    Uses POST /v1.0/communications/getPresencesByUserId (delegated or app permissions).
    Presence availability values: Available, Busy, DoNotDisturb, Away, BeRightBack, Offline, PresenceUnknown.
    """
    from app.core.async_db import run_db
    org = _empresa(_)
    await run_db(_require_m365, db, org)
    upn_list = [u.strip() for u in upns.split(",") if u.strip()]
    if not upn_list:
        raise error_http(400, "upn_ninguno", detail="No UPNs provided")
    if len(upn_list) > 650:
        raise error_http(400, "upn_demasiados", detail="Maximum 650 UPNs per request", max=650)
    # Auditoria 2026-11 (#15): solo la presencia de usuarios de la organizacion;
    # los demas UPN se omiten.
    upn_list = await run_db(m365_service.upns_de_la_organizacion, db, _, upn_list)
    if not upn_list:
        return APIListResponse.ok(items=[])

    # First resolve UPNs → object IDs via /users
    ids = []
    for upn in upn_list:
        try:
            user_data = await _graph_get(f"/users/{upn}?$select=id,displayName", db=db, org_id=org)
            ids.append(user_data.get("id"))
        except Exception:
            logger.warning("Error resolviendo UPN M365 %s, se omite", upn, exc_info=True)

    if not ids:
        return APIListResponse.ok(items=[])

    result = await _graph_post("/communications/getPresencesByUserId", {"ids": [i for i in ids if i]},
                               db=db, org_id=org)
    return APIListResponse.ok(items=result.get("value", []))


# ── Microsoft Planner sync ─────────────────────────────────────────────────────

def _titulos_en_el_plan(plan_id: str, db=None, org_id: Optional[str] = None) -> set[str]:
    """Títulos que ya existen en el plan, en minúsculas, para no duplicar.

    Un fallo al consultarlos devuelve el conjunto vacío y no detiene la
    sincronización: el peor caso es crear un duplicado, y eso es preferible a
    no sincronizar nada porque Graph tuvo un mal momento.
    """
    try:
        respuesta = m365_service.todas_las_paginas_sync(_graph_get_sync, f"/planner/plans/{plan_id}/tasks",
                                                       db=db, org_id=org_id)   # PENDIENTE 47: todas las páginas
        return {t.get("title", "").lower() for t in respuesta.get("value", [])}
    except Exception:
        logger.warning(
            "Error obteniendo tareas existentes del plan Planner %s", plan_id, exc_info=True,
        )
        return set()


def _crear_tarea_en_planner(plan_id: str, task, db=None, org_id: Optional[str] = None) -> bool:
    """Crea una tarea en Planner. Devuelve si lo consiguió.

    La fecha de vencimiento es opcional: si no se puede formatear, la tarea se
    crea igualmente sin ella. Perder la fecha es peor que no crear la tarea,
    pero mucho menos peor.
    """
    titulo = (task.title or "").strip()
    payload = {"planId": plan_id, "title": titulo}

    if task.due_date:
        try:
            payload["dueDateTime"] = (
                datetime.combine(task.due_date, datetime.min.time()).isoformat() + "Z"
            )
        except Exception:
            logger.warning(
                "Error formateando due_date para tarea %s",
                getattr(task, "id", None), exc_info=True,
            )

    try:
        _graph_post_sync("/planner/tasks", payload, db=db, org_id=org_id)
        return True
    except Exception:
        logger.warning(
            "Error creando tarea Planner '%s' en plan %s", titulo, plan_id, exc_info=True,
        )
        return False


@router.post("/planner/tasks/sync", summary="Sincronizar tareas NexusPM a Microsoft Planner")
def sync_to_planner(
    project_id: str,
    plan_id: Optional[str] = None,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("integraciones.administrar")),  # auditoria 2026-09: sensible: credenciales de Microsoft 365
):
    """Sube las tareas activas de un proyecto a un plan de Microsoft Planner.

    Sólo crea lo que no está: las tareas que ya existen en el plan **por
    título** se saltan. Devuelve `{plan_id, created, skipped, errors}`.
    """
    org = _empresa(_)
    _require_m365(db, org)

    tareas = m365_service.get_active_tasks_for_project(db, project_id, limit=200)
    if not tareas:
        return APIResponse.ok(data={
            "plan_id": plan_id, "created": 0, "skipped": 0, "errors": 0,
            "message": "No active tasks",
        })

    # Crear un plan requiere un `group_id` de Microsoft 365 que esta aplicación
    # no tiene configurado, así que el plan lo da quien llama. Se dice cómo
    # encontrarlo en vez de fallar a secas.
    if not plan_id:
        raise error_http(400, "campo_obligatorio", campo="plan_id", detail=(
            "Provide plan_id. To find your plan ID: "
            f"{settings.MICROSOFT_GRAPH_BASE}/v1.0/me/planner/plans"
        ))

    plan_id = m365_service.id_de_graph(plan_id, "plan_id")
    existentes = _titulos_en_el_plan(plan_id, db, org)
    creadas = saltadas = fallidas = 0

    for tarea in tareas:
        titulo = (tarea.title or "").strip()
        if not titulo:
            continue
        if titulo.lower() in existentes:
            saltadas += 1
            continue
        if _crear_tarea_en_planner(plan_id, tarea, db, org):
            creadas += 1
        else:
            fallidas += 1

    return APIResponse.ok(data={
        "plan_id": plan_id,
        "created": creadas,
        "skipped": saltadas,
        "errors": fallidas,
    })

