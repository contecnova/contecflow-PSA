"""
integrations.py — Motor de integraciones nativas: Slack, Teams, Jira.

Funciones:
  - send_slack_message(webhook_url, text, blocks)
  - send_slack_payload(webhook_url, payload)            (Block Kit ya montado)
  - send_slack_with_config(config, text, channel)        (SlackConfig: bot o webhook)
  - send_teams_message(webhook_url, title, text, color)
  - send_teams_card(webhook_url, card)                   (tarjeta ya montada)

D-13 (DUPLICADOS.md, 30-11-2026): ÚNICA API de mensajería a Slack y Teams.
Informes programados, entregas de BI, el endpoint de Block Kit, las
notificaciones de Teams (M365), las automatizaciones y la configuración de
Slack (`slack_service`) envían por aquí; el transporte es
`entrega_saliente.enviar_a_webhook` (URL validada, SSRF). El homónimo
`slack_service.send_slack_message(config, …)` (otra firma) ya no existe:
es `send_slack_with_config`. Un vigilante (`tests/test_duplicados_bloque1.py`)
impide que vuelva a aparecer otro `send_slack_message`.
  - create_jira_issue(config, project_key, summary, description, issue_type)
  - transition_jira_issue(config, issue_key, transition_name)
  - notify_event(event_type, entity, db) → despacha a todas las integraciones activas
"""
from app.db.buscar_texto import empieza_por
from app.core.constantes import NOMBRE_DEL_PRODUCTO
from app.core.config import settings
import json
import logging
import urllib.request

from app.core.outbound_url import abrir, cabecera_basic, validate_outbound_url
import urllib.parse
from typing import Optional
from app.core import timeutil
from app.services.settings_service import outbound_http_timeout

logger = logging.getLogger(__name__)
from app.models.cab import IntegrationConfig
from app.models.project import Project
from app.models.task import Task
from app.models.task import TaskStatus, TaskPriority
from app.models.user import User
from sqlalchemy import func
from app.services.textos_de_salida import texto


# ── Slack ──────────────────────────────────────────────────────────────────────

def _resultado(r, servicio: str) -> dict:
    if r.ok:
        return {"ok": True, "response": r.texto, "status": r.status, "data": r.datos}
    logger.warning("Fallo enviando mensaje a %s: %s", servicio, r.error)
    return {"ok": False, "error": r.error, "status": r.status}


def send_slack_payload(webhook_url: str, payload: dict, *, estados_ok: Optional[tuple] = None,
                       timeout: Optional[float] = None) -> dict:
    """Envía a un Incoming Webhook de Slack un cuerpo ya montado (Block Kit)."""
    from app.services.entrega_saliente import enviar_a_webhook

    opciones = {}
    if estados_ok:
        opciones["estados_ok"] = estados_ok
    if timeout:
        opciones["timeout"] = timeout
    return _resultado(enviar_a_webhook(webhook_url, payload, **opciones), "Slack")


def send_slack_message(
    webhook_url: str,
    text: str,
    blocks: Optional[list] = None,
    username: Optional[str] = NOMBRE_DEL_PRODUCTO,
    icon_emoji: Optional[str] = ":triangular_ruler:",
    estados_ok: Optional[tuple] = None,
) -> dict:
    """Envía un mensaje a Slack via Incoming Webhook (`entrega_saliente.enviar_a_webhook`).

    `username`/`icon_emoji` a None: no se mandan (el webhook usa los suyos)."""
    from app.services.entrega_saliente import mensaje_de_slack

    return send_slack_payload(webhook_url, mensaje_de_slack(text, blocks, username=username, icon_emoji=icon_emoji),
                              estados_ok=estados_ok)


def send_slack_with_config(config, text: str, channel: Optional[str] = None) -> tuple:
    """Envía con una `SlackConfig` (Slack o Teams): bot token por la API o su webhook.

    Devuelve (enviado: bool, error: str|None). Antes era
    `slack_service.send_slack_message` (mismo nombre que el de arriba y otra
    firma: D-13). Las dos vías salen por `entrega_saliente.enviar_a_webhook`.
    """
    from app.services.entrega_saliente import enviar_a_webhook
    from app.services.textos_de_salida import nombre_de_marca

    ch = channel or config.default_channel or settings.SLACK_CANAL_POR_DEFECTO

    # D-16 (30-11-2026): el token y el webhook son la credencial cifrada de la empresa
    # (`slack.bot_token`, `slack.webhook_url` o `microsoft.teams_webhook`), ya no columnas
    # de `slack_configs`: una sola fuente para este envío, el canal del SD y los cambios.
    from sqlalchemy.orm import object_session
    from sqlalchemy.orm.exc import UnmappedInstanceError
    from app.services.slack_service import secreto_de
    try:
        sesion = object_session(config)
    except UnmappedInstanceError:   # una configuración sin fila (pruebas): sin secretos
        sesion = None
    token = secreto_de(sesion, config, "bot_token")
    webhook_url = secreto_de(sesion, config, "webhook_url")
    if config.platform == "slack" and token:
        r = enviar_a_webhook(
            f"{settings.SLACK_API_BASE}/chat.postMessage",
            # 18-11-2026: firma con el nombre de la empresa (o el del producto), no «Contecflow» fijo.
            {"channel": ch, "text": text, "username": nombre_de_marca(None, getattr(config, "organization_id", None)),
             "icon_emoji": ":rocket:"},
            headers={"Authorization": f"Bearer {token}"},
            timeout=outbound_http_timeout(sesion, default=5), campo="SLACK_API_BASE",
        )
        if r.ok:
            if (r.datos or {}).get("ok"):
                return True, None
            return False, (r.datos or {}).get("error", "Slack API error")
        logger.warning("Fallo enviando mensaje vía Slack bot token: %s", r.error)
        if not webhook_url:
            return False, r.error or "slack_error"

    if webhook_url:
        body = {"text": text} if config.platform == "teams" else {"text": text, "channel": ch}
        r = enviar_a_webhook(webhook_url, body, timeout=outbound_http_timeout(sesion, default=5),
                             estados_ok=(200, 201))
        if not r.ok:
            logger.warning("Webhook delivery failed for platform=%s: %s", config.platform, r.error)
        return r.ok, r.error

    # Ronda 2 auditoría 2026-11-22: sin token ni webhook NO se ha enviado nada.
    # Antes devolvía éxito («SIMULATED») y la prueba de conexión salía verde.
    logger.info("Slack/Teams sin token ni webhook (%s → %s): no se envía", config.platform, ch)
    return False, "slack_sin_configurar"


def build_slack_blocks(title: str, fields: list, color: str = "#00d4ff", url: str = None) -> list:
    """Construye bloques de Slack con formato rico."""
    header_block = {
        "type": "header",
        "text": {"type": "plain_text", "text": title[:150], "emoji": True}
    }
    blocks = [header_block]
    if fields:
        blocks.append({
            "type": "section",
            "fields": [{"type": "mrkdwn", "text": f"*{k}*\n{v}"} for k, v in fields[:10]]
        })
    if url:
        blocks.append({
            "type": "actions",
            "elements": [{"type": "button", "text": {"type": "plain_text", "text": texto("int.externa.ver_en", producto=NOMBRE_DEL_PRODUCTO)},
                          "url": url, "style": "primary"}]
        })
    return blocks


# ── Microsoft Teams ────────────────────────────────────────────────────────────

def send_teams_card(webhook_url: str, card: dict, *, estados_ok: Optional[tuple] = None,
                    timeout: Optional[float] = None) -> dict:
    """Envía a un Incoming Webhook de Teams una tarjeta ya montada (MessageCard o Adaptive Card)."""
    from app.services.entrega_saliente import enviar_a_webhook

    opciones = {}
    if estados_ok:
        opciones["estados_ok"] = estados_ok
    if timeout:
        opciones["timeout"] = timeout
    return _resultado(enviar_a_webhook(webhook_url, card, **opciones), "Microsoft Teams")


def send_teams_message(
    webhook_url: str,
    title: str,
    text: str,
    color: str = "0078D7",
    facts: Optional[list] = None,
    url: Optional[str] = None,
    estados_ok: Optional[tuple] = None,
) -> dict:
    """Envía un mensaje a Microsoft Teams via Incoming Webhook (`entrega_saliente`)."""
    from app.services.entrega_saliente import tarjeta_de_teams

    return send_teams_card(webhook_url, tarjeta_de_teams(title, text, url=url, hechos=facts, color=color),
                           estados_ok=estados_ok)


# ── Jira ───────────────────────────────────────────────────────────────────────

def _jira_request(config_dict: dict, method: str, path: str, body: Optional[dict] = None) -> dict:
    """Ejecuta una petición a la API REST de Jira por el cliente de `jira_service`.

    Auditoria 2026-11 (#34): tenia su propio cliente (urllib + Basic armado a
    mano) y devolvia hasta 300 caracteres del cuerpo de la respuesta remota.
    """
    import httpx
    from app.services import jira_service

    base_url   = config_dict.get("base_url", "").rstrip("/")
    email      = config_dict.get("email", "")
    api_token  = config_dict.get("api_token", "")

    if not base_url or not api_token:
        return {"ok": False, "error": texto("int.externa.jira_sin_configurar")}

    validate_outbound_url(base_url, field="URL de integración")
    cfg = {"jira_url": base_url, "jira_email": email, "jira_api_token": api_token}
    try:
        return {"ok": True, "data": jira_service.llamar_a_jira_crudo(cfg, method, f"/rest/api/3{path}", json=body)}
    except httpx.HTTPStatusError as e:
        return {"ok": False, "error": f"HTTP {e.response.status_code}"}
    except Exception as e:
        logger.warning("Fallo en petición Jira %s %s: %s", method, path, e)
        return {"ok": False, "error": texto("int.externa.sin_conexion", servicio="Jira")}


def create_jira_issue(
    config_dict: dict,
    project_key: str,
    summary: str,
    description: str = "",
    issue_type: str = "Task",
    priority: str = "Medium",
    labels: Optional[list] = None,
) -> dict:
    """Crea un issue en Jira y devuelve {ok, key, id, url}."""
    body = {
        "fields": {
            "project":   {"key": project_key},
            "summary":   summary[:255],
            "issuetype": {"name": issue_type},
            "priority":  {"name": priority},
            "description": {
                "type":    "doc",
                "version": 1,
                "content": [{"type": "paragraph", "content": [{"type": "text", "text": description[:2000]}]}]
            },
        }
    }
    if labels:
        body["fields"]["labels"] = labels

    result = _jira_request(config_dict, "POST", "/issue", body)
    if result["ok"]:
        data    = result["data"]
        base_url = config_dict.get("base_url", "").rstrip("/")
        return {"ok": True, "key": data.get("key"), "id": data.get("id"),
                "url": f"{base_url}/browse/{data.get('key')}"}
    return result


def _clave(issue_key: str) -> str:
    """M95: la clave va a la ruta: se escapa (antes `../` o `?` cambiaban la URL)."""
    from urllib.parse import quote
    return quote(str(issue_key or ""), safe="")


def get_jira_issue(config_dict: dict, issue_key: str) -> dict:
    """Obtiene un issue de Jira."""
    return _jira_request(config_dict, "GET", f"/issue/{_clave(issue_key)}")


def transition_jira_issue(config_dict: dict, issue_key: str, transition_name: str) -> dict:
    """Cambia el estado de un issue Jira buscando la transición por nombre."""
    # Obtener transiciones disponibles
    trans = _jira_request(config_dict, "GET", f"/issue/{_clave(issue_key)}/transitions")
    if not trans["ok"]: return trans

    transition_id = None
    for t in trans["data"].get("transitions", []):
        if t.get("name", "").lower() == transition_name.lower():
            transition_id = t["id"]
            break

    if not transition_id:
        available = [t["name"] for t in trans["data"].get("transitions", [])]
        return {"ok": False, "error": texto("int.externa.transicion", transicion=transition_name, disponibles=available)}

    return _jira_request(config_dict, "POST", f"/issue/{_clave(issue_key)}/transitions",
                         {"transition": {"id": transition_id}})


def search_jira_issues(config_dict: dict, jql: str, max_results: int = 50) -> dict:
    """Busca issues en Jira via JQL.

    A56 (auditoría 22-11-2026): `POST /rest/api/3/search/jql` (la ruta `/search`
    está retirada en Jira Cloud); la respuesta trae `issues`, `nextPageToken` e
    `isLast`. Aquí una página de `max_results` (el buscador de la pantalla).
    """
    return _jira_request(config_dict, "POST", "/search/jql",
                         {"jql": jql, "maxResults": max_results,
                          "fields": ["summary", "status", "priority", "assignee", "labels"]})


def get_jira_projects(config_dict: dict) -> dict:
    """Lista proyectos disponibles en Jira."""
    return _jira_request(config_dict, "GET", "/project/search?maxResults=50")


# ── Dispatcher de eventos ──────────────────────────────────────────────────────

def _rotulado(prefijo: str):
    """Valor de un campo que es un código (prioridad, estado, tipo): su rótulo del catálogo."""
    def _valor(v, idioma):
        from app.services.textos_de_salida import rotulo
        return rotulo(prefijo, v, idioma) if v not in (None, "", "—") else "—"
    return _valor


#: event_type → (emoji, clave del título en el catálogo, campos). Cada campo es
#: (clave del rótulo en `slack.campo.*`, clave del dato en la entidad, cómo se pinta el valor o None).
#: 01-12-2026 (cierre del 12d): títulos y rótulos estaban en castellano fijo y los códigos (prioridad,
#: estados, tipo) salían en crudo; ahora todo sale en el idioma de la empresa (`notify_event`).
EVENT_TEMPLATES = {
    "ticket.created":       ("🎫", "slack.evento.ticket_creado", (
        ("proyecto", "project_name", None),
        ("prioridad", "priority", _rotulado("ticket.prioridad")),
        ("solicitante", "requester", None),
    )),
    "ticket.resolved":      ("✅", "slack.evento.ticket_resuelto", (
        ("tiempo_resolucion", "resolution_time", None),
        ("agente", "agent", None),
    )),
    "project.status_changed": ("📋", "slack.evento.proyecto", (
        ("estado_anterior", "old_status", _rotulado("metricas.proyecto")),
        ("estado_nuevo", "new_status", _rotulado("metricas.proyecto")),
        ("responsable", "pm", None),
    )),
    "milestone.approved":   ("◎",  "slack.evento.hito_aprobado", (
        ("proyecto", "project_name", None),
        ("importe", "billing_amount", None),
    )),
    "invoice.generated":    ("🧾", "slack.evento.factura_generada", (
        ("cliente", "client_name", None),
        ("importe", "total", None),
    )),
    "risk.high":            ("⚠️",  "slack.evento.riesgo_alto", (
        ("proyecto", "project_name", None),
        ("impacto", "impact", _rotulado("etiqueta.riesgo_impacto")),
    )),
    "task.overdue":         ("⏰", "slack.evento.tarea_vencida", (
        ("proyecto", "project_name", None),
        ("asignado_a", "assignee", None),
        ("vencia", "due_date", None),
    )),
    "cr.approved":          ("🔄", "slack.evento.cambio_aprobado", (
        ("proyecto", "project_name", None),
        ("aprobado_por", "approver", None),
    )),
    # Revision 2026-11: la tarjeta de aprobacion existia solo en la vista previa
    # y nadie la enviaba.
    "approval.required":    ("🔔", "slack.evento.aprobacion_pendiente", (
        ("tipo", "entity_type", _rotulado("etiqueta.entidad")),
        ("paso", "step", None),
        ("solicitante", "requester", None),
    )),
}


#: A55: plantilla de los eventos sin una propia: título + resumen.
_PLANTILLA_GENERICA = ("🔔", "slack.evento.generico", (("resumen", "summary", None), ("recurso", "resource", None)))


def campos_del_evento(campos, entidad: dict, idioma: Optional[str], *, sin_vacios: bool = False) -> list:
    """[(rótulo, valor)] de una plantilla en `idioma`; los códigos, con su rótulo del catálogo."""
    from app.services.textos_de_salida import texto
    salida = []
    for clave, dato, pintar in campos:
        valor = entidad.get(dato)
        if sin_vacios and not valor:
            continue
        valor = pintar(valor, idioma) if pintar else (valor if valor not in (None, "") else "—")
        salida.append((texto(f"slack.campo.{clave}", idioma), valor))
    return salida


def notify_event(
    event_type: str,
    entity: dict,
    db,
    app_base_url: str = settings.FRONTEND_URL,
    *,
    organization_id: Optional[str] = None,
) -> list:
    """
    Despacha un evento a las integraciones activas de Slack/Teams DE LA
    ORGANIZACION que tienen el event_type suscrito.

    entity debe tener: title, id, y campos según el template.

    Auditoria 2026-11 (#29): la consulta no acotaba por organizacion y confiaba
    en el filtro de la sesion; desde un job o un superadmin (sesion sin filtro)
    el aviso de una aprobacion salia por el Slack/Teams de TODAS las
    organizaciones. `organization_id` (o la de la sesion) es obligatoria: sin
    ella no se envia nada.
    """
    org_id = organization_id or (getattr(db, "info", {}) or {}).get("organization_id")
    if not org_id:
        return []
    try:
        from app.models.cab import IntegrationConfig
    except ImportError:
        return []

    # A55 (auditoría 22-11-2026): un evento sin plantilla propia sale con la
    # genérica (antes se perdía: `policy.matched`, `alm.license_reclaim`).
    emoji, clave_del_titulo, campos = EVENT_TEMPLATES.get(event_type) or _PLANTILLA_GENERICA
    # 12d (01-12-2026): en el idioma de la empresa (el canal es de la empresa).
    from app.services.formato_regional import idioma_de_salida
    from app.services.textos_de_salida import texto
    idioma = idioma_de_salida(db, org_id=org_id)
    # M95: un campo que falta en `entity` ya no corta el envío con KeyError.
    from collections import defaultdict
    title  = f"{emoji} " + texto(clave_del_titulo, idioma).format_map(
        defaultdict(lambda: "—", {"event_type": event_type, **entity}))
    fields = campos_del_evento(campos, entity, idioma, sin_vacios=campos is _PLANTILLA_GENERICA[2])

    configs = db.query(IntegrationConfig).filter(
        IntegrationConfig.is_active == True,
        IntegrationConfig.organization_id == org_id,
        IntegrationConfig.integration_type.in_(["slack", "teams"]),
    ).all()

    results = []
    for cfg in configs:
        # D-16 resto: `webhook_url` es un secreto de la conexión (almacén común).
        from app.services.integration_credentials_service import config_de_conexion
        cfg_dict = config_de_conexion(db, cfg)

        # Verificar que el evento está suscrito
        subscribed = cfg_dict.get("events", [])
        if subscribed and event_type not in subscribed:
            continue

        webhook_url = cfg_dict.get("webhook_url", "")
        if not webhook_url:
            continue

        entity_type_map = {
            "ticket":    "service-desk",
            "project":   "projects",
            "milestone": "milestone-billing",
            "invoice":   "invoices",
            "task":      "tasks",
            "risk":      "risks",
            "cr":        "changes",
            "approval":  "approvals",
        }
        entity_section = entity_type_map.get(event_type.split(".")[0], "dashboard")
        url = f"{app_base_url}/{entity_section}"

        if cfg.integration_type == "slack":
            blocks = build_slack_blocks(title, fields, url=url)
            result = send_slack_message(webhook_url, title, blocks=blocks)
        elif cfg.integration_type == "teams":
            color_map = {
                "ticket.created": "0078D7", "risk.high": "FF0000",
                "milestone.approved": "00E5A0", "invoice.generated": "7C3AED",
            }
            result = send_teams_message(
                webhook_url, title,
                entity.get("description", ""),
                color=color_map.get(event_type, "00D4FF"),
                facts=fields, url=url,
            )
        else:
            result = {"ok": False, "error": texto("slack.tarjeta.tipo_no_soportado", idioma)}

        results.append({"integration": cfg.name, "result": result})

    return results


# ── QuickBooks / Xero Integration ─────────────────────────────────────────────

def _abrir_respetando_limites(req, timeout):
    """`abrir` repitiendo ante 429/503 con `Retry-After` (Xero: 60/min por empresa; QuickBooks: 500/min).

    PENDIENTE 47: antes el primer 429 era un error. Reintentos y espera máxima de
    `CONECTOR_REINTENTOS` y `CONECTOR_ESPERA_MAXIMA_SEGUNDOS` (`app/core/reintentos_http.py`).
    """
    from app.core import reintentos_http
    n = int(settings.CONECTOR_REINTENTOS)
    for intento in range(n + 1):
        try:
            return abrir(req, timeout=timeout)  # noqa: S310
        except urllib.error.HTTPError as e:
            if e.code not in (429, 503) or intento >= n:
                raise
            reintentos_http.dormir(reintentos_http.espera_de(
                e.headers.get("Retry-After") if e.headers else None, intento,
                float(settings.CONECTOR_ESPERA_MAXIMA_SEGUNDOS)))


def _avisar_renovacion(config_dict: dict) -> None:
    """Entrega los tokens renovados a quien los guarda (`accounting_hub_service.config_contable`)."""
    guardar = config_dict.get("_al_renovar")
    if callable(guardar):
        try:
            guardar({k: config_dict.get(k) for k in ("access_token", "refresh_token")})
        except Exception:  # noqa: BLE001 - la llamada sigue; queda en el log
            logger.exception("No se pudieron guardar los tokens renovados")


def _xero_request(config_dict: dict, method: str, path: str, body=None) -> dict:
    """Ejecuta una petición a la API de Xero."""
    import urllib.request
    import urllib.parse
    import json as _json

    base_url    = settings.XERO_API_BASE
    access_token = config_dict.get("access_token", "")
    tenant_id    = config_dict.get("tenant_id", "")

    if not access_token:
        return {"ok": False, "error": texto("ok.xero_sin_token")}

    url  = f"{base_url}{path}"
    data = _json.dumps(body).encode() if body else None
    req  = urllib.request.Request(  # noqa: S310
        validate_outbound_url(url, field="URL de integración"), data=data, method=method,
        headers={
            "Authorization": f"Bearer {access_token}",
            "Xero-tenant-id": tenant_id,
            "Content-Type":  "application/json",
            "Accept":        "application/json",
        },
    )
    try:
        with _abrir_respetando_limites(req, outbound_http_timeout(default=15)) as resp:
            return {"ok": True, "data": _json.loads(resp.read())}
    except urllib.error.HTTPError as e:
        # M16 (auditoría 22-11-2026): el access token de Xero caduca a los 30
        # minutos. Con 401 y `refresh_token`, se renueva (OAuth 2.0, grant
        # `refresh_token`, https://identity.xero.com/connect/token) y se repite
        # una vez. `config_dict` queda con los tokens nuevos: quien llama los guarda.
        if e.code == 401 and not config_dict.get("_reintentado") and _refrescar_token_xero(config_dict):
            return _xero_request({**config_dict, "_reintentado": True}, method, path, body) | {
                "tokens": {k: config_dict.get(k) for k in ("access_token", "refresh_token")}}
        logger.warning("Xero %s %s -> HTTP %s", method, path, e.code)
        return {"ok": False, "error": f"HTTP {e.code}"}   # sin el cuerpo remoto
    except Exception as e:
        logger.warning("Fallo en petición Xero %s %s: %s", method, path, e)
        return {"ok": False, "error": texto("int.externa.sin_conexion", servicio="Xero")}


def _refrescar_token_xero(config_dict: dict) -> bool:
    """Renueva el access token de Xero con el refresh token (rotatorio: Xero
    devuelve también un refresh token nuevo). True si se renovó."""
    import json as _json
    import urllib.request
    rt, cid, sec = (config_dict.get("refresh_token"), config_dict.get("client_id"),
                    config_dict.get("client_secret"))
    if not (rt and cid and sec):
        return False
    url = settings.XERO_TOKEN_URL
    req = urllib.request.Request(  # noqa: S310
        validate_outbound_url(url, field="URL de integración"), method="POST",
        data=urllib.parse.urlencode({"grant_type": "refresh_token", "refresh_token": rt}).encode(),
        headers={"Authorization": cabecera_basic(cid, sec),
                 "Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"})
    try:
        with abrir(req, timeout=outbound_http_timeout(default=15)) as resp:  # noqa: S310
            datos = _json.loads(resp.read())
    except Exception:
        logger.warning("Xero: no se pudo renovar el token", exc_info=True)
        return False
    if not datos.get("access_token"):
        return False
    config_dict["access_token"] = datos["access_token"]
    if datos.get("refresh_token"):
        config_dict["refresh_token"] = datos["refresh_token"]
    _avisar_renovacion(config_dict)   # PENDIENTE 47: el refresh token rotado se guarda
    return True


def _refrescar_token_qb(config_dict: dict) -> bool:
    """Renueva el access token de QuickBooks (1 h) con el refresh token, que Intuit también rota.

    PENDIENTE 47: antes no se renovaba. POST `QB_TOKEN_URL` con Basic client_id:client_secret y
    `grant_type=refresh_token` (OAuth 2.0 de Intuit). True si se renovó.
    """
    rt, cid, sec = (config_dict.get("refresh_token"), config_dict.get("client_id"),
                    config_dict.get("client_secret"))
    if not (rt and cid and sec):
        return False
    req = urllib.request.Request(  # noqa: S310
        validate_outbound_url(settings.QB_TOKEN_URL, field="URL de integración"), method="POST",
        data=urllib.parse.urlencode({"grant_type": "refresh_token", "refresh_token": rt}).encode(),
        headers={"Authorization": cabecera_basic(cid, sec),
                 "Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"})
    try:
        with abrir(req, timeout=outbound_http_timeout(default=15)) as resp:  # noqa: S310
            datos = json.loads(resp.read())
    except Exception:
        logger.warning("QuickBooks: no se pudo renovar el token", exc_info=True)
        return False
    if not datos.get("access_token"):
        return False
    config_dict["access_token"] = datos["access_token"]
    if datos.get("refresh_token"):
        config_dict["refresh_token"] = datos["refresh_token"]
    _avisar_renovacion(config_dict)
    return True


def _qb_request(config_dict: dict, method: str, path: str, body=None) -> dict:
    """Ejecuta una petición a la API de QuickBooks Online."""
    import urllib.request
    import json as _json

    base_url     = f"{settings.QB_API_BASE}/{config_dict.get('realm_id','')}"
    access_token = config_dict.get("access_token", "")

    if not access_token:
        return {"ok": False, "error": texto("ok.qb_sin_token")}

    sep  = "&" if "?" in path else "?"
    minor = config_dict.get("minor_version") or getattr(settings, "QB_MINOR_VERSION", 65)
    url  = f"{base_url}{path}{sep}minorversion={minor}"
    data = _json.dumps(body).encode() if body else None
    req  = urllib.request.Request(  # noqa: S310
        validate_outbound_url(url, field="URL de integración"), data=data, method=method,
        headers={
            "Authorization": f"Bearer {access_token}",
            "Accept":        "application/json",
            "Content-Type":  "application/json",
        },
    )
    try:
        with _abrir_respetando_limites(req, outbound_http_timeout(default=15)) as resp:
            return {"ok": True, "data": _json.loads(resp.read())}
    except urllib.error.HTTPError as e:
        if e.code == 401 and not config_dict.get("_reintentado") and _refrescar_token_qb(config_dict):
            return _qb_request({**config_dict, "_reintentado": True}, method, path, body)
        logger.warning("QuickBooks %s %s -> HTTP %s", method, path, e.code)
        return {"ok": False, "error": f"HTTP {e.code}"}   # M16: sin el cuerpo remoto
    except Exception as e:
        logger.warning("Fallo en petición QuickBooks %s %s: %s", method, path, e)
        return {"ok": False, "error": texto("int.externa.sin_conexion", servicio="QuickBooks")}


def _en_positivo(factura: dict) -> dict:
    """PENDIENTE 85: Xero y QuickBooks reciben la rectificativa como nota de abono, con las cantidades en positivo."""
    return {**factura, "subtotal": abs(float(factura.get("subtotal") or 0)),
            "lines": [{**linea, "quantity": abs(float(linea.get("quantity") or 0))} for linea in factura.get("lines") or []]}


def push_invoice_to_xero(config_dict: dict, invoice: dict) -> dict:
    """
    Empuja una factura de Contecflow a Xero.
    invoice: { number, client_name, client_email, issue_date, due_date,
               subtotal, tax_rate, total, lines: [{description, quantity, unit_price}] }
    """
    # M16 (auditoría 22-11-2026): importes a céntimos, moneda de la factura
    # (`CurrencyCode`, ISO 4217) y `TaxType` solo si la conexión lo configura
    # (sin él Xero aplica el impuesto por defecto de la cuenta; «OUTPUT» fijo no
    # vale para muchos países). Sin cliente no se inventa «Cliente».
    if not invoice.get("client_name"):
        return {"ok": False, "error": texto("int.externa.factura_sin_cliente")}
    tax_type = config_dict.get("tax_type")
    rectificativa = bool(invoice.get("rectificativa"))
    invoice = _en_positivo(invoice) if rectificativa else invoice
    xero_invoice = {
        "Type":         "ACCREC",
        "Contact":      {"Name": invoice["client_name"]},
        "CurrencyCode": (invoice.get("currency") or "").upper() or None,
        "InvoiceNumber": invoice.get("number", ""),
        "Date":         invoice.get("issue_date", ""),
        "DueDate":      invoice.get("due_date", invoice.get("issue_date", "")),
        "Status":       "AUTHORISED",
        "LineAmountTypes": "Exclusive",
        "LineItems": [
            {
                "Description": l.get("description", "Servicio"),
                "Quantity":    l.get("quantity", 1),
                "UnitAmount":  round(float(l.get("unit_price", 0) or 0), 2),
                **({"TaxType": tax_type} if tax_type else {}),
            }
            for l in (invoice.get("lines") or [{"description": invoice.get("notes", "Servicios"), "quantity": 1, "unit_price": invoice.get("subtotal", 0)}])
        ],
    }
    xero_invoice = {k: v for k, v in xero_invoice.items() if v is not None}
    if rectificativa:
        nota = {k: v for k, v in xero_invoice.items() if k not in ("InvoiceNumber", "DueDate")}
        nota.update({"Type": "ACCRECCREDIT", "CreditNoteNumber": invoice.get("number", "")})
        result = _xero_request(config_dict, "POST", "/CreditNotes", {"CreditNotes": [nota]})
        if result["ok"]:
            return {"ok": True, "xero_invoice_id": result["data"].get("CreditNotes", [{}])[0].get("CreditNoteID")}
        return result
    result = _xero_request(config_dict, "POST", "/Invoices", {"Invoices": [xero_invoice]})
    if result["ok"]:
        xero_id = result["data"].get("Invoices", [{}])[0].get("InvoiceID")
        return {"ok": True, "xero_invoice_id": xero_id}
    return result


def _cliente_de_quickbooks(config_dict: dict, nombre: Optional[str], correo: Optional[str] = None) -> dict:
    """{"ok", "id"}: el Customer de QuickBooks con ese DisplayName, creado si no existe.

    API de QuickBooks Online: `GET /query?query=select * from Customer where
    DisplayName = '…'` (comillas simples escapadas con barra) y `POST /customer`.
    """
    from urllib.parse import quote
    if not nombre:
        return {"ok": False, "error": texto("int.externa.factura_sin_cliente")}
    literal = str(nombre).replace("\\", "\\\\").replace("'", "\\'")
    r = _qb_request(config_dict, "GET", "/query?query=" + quote(f"select * from Customer where DisplayName = '{literal}'"))  # noqa: S608 - consulta de la API de QuickBooks (no SQL de la base), literal escapado arriba
    if not r["ok"]:
        return r
    encontrados = ((r["data"] or {}).get("QueryResponse") or {}).get("Customer") or []
    if encontrados:
        return {"ok": True, "id": encontrados[0].get("Id")}
    cuerpo = {"DisplayName": str(nombre)[:100]}
    if correo:
        cuerpo["PrimaryEmailAddr"] = {"Address": correo}
    r = _qb_request(config_dict, "POST", "/customer", cuerpo)
    if not r["ok"]:
        return r
    return {"ok": True, "id": ((r["data"] or {}).get("Customer") or {}).get("Id")}


def push_invoice_to_quickbooks(config_dict: dict, invoice: dict) -> dict:
    """
    Empuja una factura de Contecflow a QuickBooks Online.
    """

    # M16 (auditoría 22-11-2026): el cliente se busca por nombre (consulta de
    # la API de QuickBooks) y, si no existe, se crea; antes todas las facturas
    # iban al cliente «1». El artículo es el configurado (`default_item_id`):
    # sin él no se envía (antes «1», un artículo cualquiera).
    cliente = _cliente_de_quickbooks(config_dict, invoice.get("client_name"), invoice.get("client_email"))
    if not cliente.get("ok"):
        return cliente
    if not config_dict.get("default_item_id"):
        return {"ok": False, "error": texto("int.externa.qb_sin_articulo")}
    rectificativa = bool(invoice.get("rectificativa"))
    invoice = _en_positivo(invoice) if rectificativa else invoice
    qb_invoice = {
        "CustomerRef":   {"value": cliente["id"]},
        **({"CurrencyRef": {"value": invoice["currency"].upper()}} if invoice.get("currency") else {}),
        "DocNumber":     invoice.get("number", ""),
        "TxnDate":       invoice.get("issue_date", ""),
        "DueDate":       invoice.get("due_date", invoice.get("issue_date", "")),
        "Line": [
            {
                "DetailType":         "SalesItemLineDetail",
                "Amount":             round(float(l.get("quantity", 1) or 0) * float(l.get("unit_price", 0) or 0), 2),
                "Description":        l.get("description", "Servicio"),
                "SalesItemLineDetail": {
                    "ItemRef":   {"value": config_dict["default_item_id"]},
                    "Qty":       l.get("quantity", 1),
                    "UnitPrice": l.get("unit_price", 0),
                },
            }
            for l in (invoice.get("lines") or [{"description": invoice.get("notes", "Servicios"), "quantity": 1, "unit_price": invoice.get("subtotal", 0)}])
        ],
    }
    if rectificativa:
        qb_invoice.pop("DueDate")
    result = _qb_request(config_dict, "POST", "/creditmemo" if rectificativa else "/invoice", qb_invoice)
    if result["ok"]:
        qb_id = result["data"].get("CreditMemo" if rectificativa else "Invoice", {}).get("Id")
        return {"ok": True, "qb_invoice_id": qb_id}
    return result


def pull_contacts_from_xero(config_dict: dict) -> dict:
    """Importa contactos/clientes desde Xero."""
    # PENDIENTE 47: Xero pagina los contactos (`page`, `pageSize` hasta 1000); antes solo
    # llegaba la primera página. Tamaño y tope: `CONECTOR_TAM_PAGINA` y `CONECTOR_MAX_PAGINAS`.
    tam = max(1, min(int(settings.CONECTOR_TAM_PAGINA), 1000))
    contacts: list = []
    for pagina in range(1, int(settings.CONECTOR_MAX_PAGINAS) + 1):
        result = _xero_request(config_dict, "GET",
                               f"/Contacts?where=IsCustomer%3D%3Dtrue&order=Name&page={pagina}&pageSize={tam}")
        if not result["ok"]: return result
        lote = result["data"].get("Contacts", [])
        contacts += lote
        if len(lote) < tam:
            break
    return {
        "ok": True,
        "contacts": [
            {
                "xero_id":  c.get("ContactID"),
                "name":     c.get("Name", ""),
                "email":    c.get("EmailAddress", ""),
                "phone":    c.get("Phones", [{}])[0].get("PhoneNumber", "") if c.get("Phones") else "",
                "vat":      c.get("TaxNumber", ""),
            }
            for c in contacts
        ],
        "total": len(contacts),
    }


def test_xero_connection(config_dict: dict) -> dict:
    """Verifica la conexión con Xero."""
    result = _xero_request(config_dict, "GET", "/Organisation")
    if result["ok"]:
        org = result["data"].get("Organisations", [{}])[0]
        return {"ok": True, "organisation": org.get("Name"), "currency": org.get("BaseCurrency")}
    return result


def test_quickbooks_connection(config_dict: dict) -> dict:
    """Verifica la conexion con QuickBooks Online.

    Auditoria 2026-08. Esta funcion **no existia**, y su endpoint si:
    `POST /accounting/qb/test` la importaba sin `try`, asi que
    **«Verificar conexion con QuickBooks» ha devuelto siempre un 500**. Su
    gemela de Xero —`test_xero_connection`, veinte lineas mas abajo— si estaba,
    y el docstring del router anunciaba las dos.

    Escrita como espejo de la de Xero: una peticion de solo lectura al recurso
    de la propia empresa, que es la forma barata de comprobar que el token vale
    y a que cuenta apunta.

    `CompanyInfo` necesita el `realm_id` en la ruta ademas de en la URL base, y
    esa es la unica diferencia con la de Xero — de ahi que se lea de la
    configuracion en vez de fijarlo.
    """
    realm_id = config_dict.get("realm_id", "")
    if not realm_id:
        return {"ok": False, "error": texto("ok.qb_sin_empresa")}

    result = _qb_request(config_dict, "GET", f"/companyinfo/{realm_id}")
    if result["ok"]:
        info = (result["data"] or {}).get("CompanyInfo", {}) or {}
        return {
            "ok": True,
            "organisation": info.get("CompanyName"),
            "currency": info.get("Country"),
        }
    return result


def get_slack_webhook_url(db, org_id: str | None) -> str | None:
    """La URL del webhook de Slack de esa organizacion, o None si no la tiene.

    Auditoria 2026-08. Esto devolvia **siempre None**, y no por falta de
    configuracion: importaba `SlackConfig` de `app.models.slack`, modulo que NO
    EXISTE —la clase esta en `app.models.mfa`—, y el `except ImportError:
    return None` convertia el fallo en «no configurado». Con datos de Slack
    sembrados y validos, **las notificaciones no salian nunca**, y el docstring
    explicaba el silencio como una decision del usuario.

    Es la forma mas pura del patron de esta auditoria: un acceso tolerante que
    transforma un error en un resultado plausible. Se retira el `try`: si algun
    dia `SlackConfig` deja de estar donde esta, tiene que verse.
    """
    from app.models.mfa import SlackConfig
    # M95 (auditoría 22-11-2026): sin empresa no hay webhook (antes, el de
    # cualquier empresa: el aviso salía por el Slack de otra).
    if not org_id:
        return None
    cfg = db.query(SlackConfig).filter(SlackConfig.organization_id == org_id).first()
    if cfg is None:
        return None
    # D-16 (30-11-2026): de la credencial de la empresa (`slack.webhook_url`), no de una columna.
    from app.services.slack_service import secreto_de
    return secreto_de(db, cfg, "webhook_url")


# ── Hub service helpers (used by integrations_hub router) ─────────────────────

def get_active_integration(db, integration_id: str):
    """Return active IntegrationConfig by id, or None."""
    return db.query(IntegrationConfig).filter(
        IntegrationConfig.id == integration_id,
        IntegrationConfig.is_active == True,
    ).first()


def link_jira_to_task(db, task_id: str, jira_key: str) -> None:
    """Update task.jira_issue_key if the field exists, then commit."""
    task = db.query(Task).filter(Task.id == task_id).first()
    if task and hasattr(task, "jira_issue_key"):
        task.jira_issue_key = jira_key
        db.commit()


def _uno_solo(candidatos):
    """El usuario si hay exactamente uno; si no, nadie.

    Auditoria 2026-11: se buscaba por coincidencia parcial («%ana%» casaba con
    juana@…) y se cogia el primero de CUALQUIER organizacion; el comando se
    ejecutaba en nombre de otra persona. Antes «no se quien eres» que a medias.
    """
    return candidatos[0] if len(candidatos) == 1 else None


class VinculoAmbiguo(Exception):
    """El workspace de Slack / tenant de Teams esta vinculado a varias organizaciones."""


def _organizacion_vinculada(db, clave: str, valor: Optional[str], canal: str) -> Optional[str]:
    """La organizacion que declara `clave = valor` (workspace de Slack o tenant de Teams).

    Auditoria 2026-11: el usuario del bot se buscaba por nombre en TODAS las
    organizaciones, y ese nombre lo elige quien escribe. Con el vinculo, solo
    se busca dentro de la organizacion duena del workspace/tenant. Sin vinculo
    se mantiene la busqueda global (decision: no cortar los bots ya en uso) y
    se avisa en el log para que se configure.

    Segunda auditoria 2026-11 (#8): vinculado a MAS de una organizacion ya no
    cae a la busqueda global — lanza `VinculoAmbiguo` y la peticion se rechaza.
    """
    from app.db.session import sin_filtro_de_tenant
    from app.models.settings import AppSetting

    if valor:
        with sin_filtro_de_tenant(db):
            orgs = {o for (o,) in db.query(AppSetting.organization_id).filter(
                AppSetting.key == clave, AppSetting.value == valor,
                AppSetting.organization_id.isnot(None)).all()}
        if len(orgs) == 1:
            return orgs.pop()
        if len(orgs) > 1:
            # 29-11-2026 (multitenant §6.1): entre varias, la ÚNICA que ha probado la
            # propiedad (`verificar <código>` escrito al bot); si no, ninguna.
            from app.services.identificadores_reclamables import espacio_de_ajuste, organizacion_unica
            elegida = organizacion_unica(db, espacio_de_ajuste(clave), valor, orgs)
            if elegida:
                return elegida
            logger.error("%s: %s=%s esta vinculado a varias organizaciones; se rechaza", canal, clave, valor)
            raise VinculoAmbiguo(f"{clave}={valor}")
    logger.warning("%s: %s=%r sin organizacion vinculada. Configura %s en la organizacion "
                   "(y verificalo: docs/seguridad/multitenant.md §6.1).", canal, clave, valor, clave)
    return None


_NADIE = "__ninguna_organizacion__"


def _organizacion_para_buscar_usuario(db, clave: str, valor: Optional[str], canal: str) -> Optional[str]:
    """La organización en la que se busca al usuario de un bot por su NOMBRE, o `_NADIE`.

    29-11-2026 (revisión multitenant): sin vínculo (`SLACK_TEAM_ID`/`TEAMS_TENANT_ID`)
    el usuario se buscaba en TODAS las organizaciones por el nombre visible, que pone
    quien escribe: un tenant de M365 ajeno con un usuario llamado como alguien de la
    empresa B actuaba como B (ver tickets, comentar, resolver, leer su base de
    conocimiento). Ahora, sin vínculo, solo si el despliegue tiene UNA organización
    activa (lo que mantiene los bots de una sola empresa); con varias, nadie.
    """
    org = _organizacion_vinculada(db, clave, valor, canal)
    if org:
        return org
    from app.db.session import sin_filtro_de_tenant
    from app.models.mfa import Organization
    with sin_filtro_de_tenant(db):
        activas = [o for (o,) in db.query(Organization.id).filter(Organization.is_active.is_(True)).limit(2).all()]
    if len(activas) == 1:
        return activas[0]
    logger.warning("%s: %s=%r sin organizacion vinculada y hay varias organizaciones: no se identifica "
                   "a nadie por nombre", canal, clave, valor)
    return _NADIE


def organizacion_del_workspace_de_slack(db, team_id: Optional[str]) -> Optional[str]:
    """La organizacion vinculada al workspace (`SLACK_TEAM_ID`); lanza `VinculoAmbiguo`."""
    return _organizacion_vinculada(db, "SLACK_TEAM_ID", team_id, "Slack")


def secreto_de_firma_de_slack(db, org_id: Optional[str]) -> Optional[str]:
    """El signing secret con el que se verifica una peticion de Slack.

    Segunda auditoria 2026-11 (#8): el de la organizacion duena del workspace
    (credencial cifrada `slack.signing_secret` de esa organizacion; desde la
    migración 258 ya no un ajuste) y, si no tiene, el global.
    """
    from app.core.config import settings as _settings
    from app.services.integration_credentials_service import secreto_propio_de_la_organizacion

    propio = secreto_propio_de_la_organizacion(
        db, "slack", "signing_secret", "SLACK_SIGNING_SECRET", org_id) if org_id else None
    return propio or _settings.SLACK_SIGNING_SECRET


def find_user_by_slack_name(db, user_name: str, team_id: Optional[str] = None):
    """Usuario de Slack: nombre de usuario o parte local del correo, exactos y sin ambiguedad."""
    nombre = (user_name or "").strip().lower()
    if not nombre:
        return None
    consulta = db.query(User).filter(
        User.is_active == True,  # noqa: E712
        (func.lower(User.username) == nombre) | (empieza_por(func.lower(User.email), f"{nombre}@")),
    )
    try:
        org = _organizacion_para_buscar_usuario(db, "SLACK_TEAM_ID", team_id, "Slack")
    except VinculoAmbiguo:
        return None
    if org == _NADIE:
        return None
    consulta = consulta.filter(User.organization_id == org)
    return _uno_solo(consulta.limit(2).all())


# 29-11-2026 (multitenant §6.2): `find_user_by_teams_name` se ha retirado. El bot de
# Teams ya no identifica por el nombre visible (lo pone quien escribe; dos personas
# pueden llamarse igual): solo por el vínculo `(tenant, aadObjectId)` que la persona
# crea con un código de un solo uso (`app/services/vinculos_de_bot.py`).


def slack_create_task_from_text(db, text: str, user) -> dict:
    """Parse text, create a Task in the db, and return a Slack response dict."""
    import re
    import uuid

    project_match = re.search(r'#(\S+)', text)
    title = re.sub(r'#\S+', '', text).strip() or texto("int.externa.slack_tarea")
    project_id = None
    proj = None
    if project_match:
        code = project_match.group(1).upper()
        proj = db.query(Project).filter(Project.code.ilike(code)).first()
        if proj:
            project_id = proj.id

    task = Task(
        id=str(uuid.uuid4()), title=title, status=TaskStatus.todo,
        priority=TaskPriority.medium, project_id=project_id,
        assignee_id=user.id if user else None,
    )
    db.add(task)
    db.commit()
    db.refresh(task)

    location = texto("int.externa.slack_en", proyecto=proj.name) if project_id and proj else ""
    return {
        "response_type": "in_channel",
        "text": texto("int.externa.slack_tarea_creada", titulo=task.title, codigo=task.code, donde=location),
    }


def slack_log_time_from_text(db, text: str, user) -> dict:
    """Parse text, create an Imputation in the db, and return a Slack response dict.

    Auditoría 22-11-2026 (A34): creaba `Imputation(...)` a mano, sin coste, sin
    tope, sin cierre de periodo ni pertenencia, con el primer número del texto
    (también el de `#PRJ-0001`) y el proyecto buscado en todas las empresas.
    Ahora el proyecto es obligatorio y de la empresa de la persona, las horas
    son el primer número FUERA del código, y el alta pasa por
    `imputation_service.crear_imputacion_validada` (las reglas del formulario).
    """
    import re
    from app.core.errores import ErrorDeDominio
    from app.services.imputation_service.alta import crear_imputacion_validada

    if not user:
        return {"response_type": "ephemeral", "text": texto("int.externa.slack_sin_usuario", producto=NOMBRE_DEL_PRODUCTO)}

    project_match = re.search(r'#(\S+)', text)
    sin_codigo = re.sub(r'#\S+', '', text)
    hours_match = re.search(r'(\d+(?:[.,]\d+)?)', sin_codigo)
    if not hours_match or not project_match:
        return {"response_type": "ephemeral", "text": texto("int.externa.slack_tiempo_uso")}

    hours = float(hours_match.group(1).replace(',', '.'))
    description = re.sub(r'\d+(?:[.,]\d+)?', '', sin_codigo, count=1).strip() or texto("int.externa.slack_imputacion")
    q = db.query(Project).filter(Project.code == project_match.group(1).upper())
    if getattr(user, "organization_id", None):
        q = q.filter(Project.organization_id == user.organization_id)
    proj = q.first()
    if not proj:
        return {"response_type": "ephemeral", "text": texto("int.externa.slack_sin_proyecto", proyecto=project_match.group(1))}

    try:
        crear_imputacion_validada(user, db, project_id=proj.id, fecha=timeutil.today_for_user(user),
                                  horas=hours, description=description, is_billable=bool(proj.is_billable))
    except ErrorDeDominio as exc:
        db.rollback()
        return {"response_type": "ephemeral", "text": f"❌ {exc.detail}"}
    return {
        "response_type": "in_channel",
        "text": texto("int.externa.slack_horas", horas=hours, persona=user.full_name, descripcion=description),
    }


def slack_get_status_by_code(db, code: str) -> dict:
    """Query task or project by code and return a Slack response dict."""

    # PENDIENTE 35 (09-12-2026): estado y prioridad con su nombre (antes el código en crudo, y un estado
    # propio de la empresa también) y en el idioma de la empresa (Slack no manda el de la persona).
    from app.services.formato_regional import idioma_de_salida
    from app.services.rotulos import nombre_de_estado_de_tarea
    from app.services.textos_de_salida import rotulo
    task = db.query(Task).filter(Task.code.ilike(code.upper())).first()
    if task:
        idioma = idioma_de_salida(db, org_id=task.organization_id)
        return {
            "response_type": "ephemeral",
            "text": texto("int.externa.slack_estado_tarea", idioma, codigo=task.code, titulo=task.title,
                          estado=nombre_de_estado_de_tarea(db, task.status, idioma),
                          prioridad=rotulo("etiqueta.tarea_prioridad", getattr(task.priority, "value", task.priority),
                                           idioma)),
        }
    proj = db.query(Project).filter(Project.code.ilike(code.upper())).first()
    if proj:
        idioma = idioma_de_salida(db, org_id=proj.organization_id)
        return {
            "response_type": "ephemeral",
            "text": texto("int.externa.slack_estado_proyecto", idioma, codigo=proj.code, nombre=proj.name,
                          estado=rotulo("metricas.proyecto", getattr(proj.status, "value", proj.status), idioma),
                         pm=proj.project_manager.full_name if proj.project_manager else "—"),
        }
    return {"response_type": "ephemeral", "text": texto("int.externa.slack_sin_codigo", codigo=code)}


# ── Slack helpers ──────────────────────────────────────────────────────────────

def slack_help_response() -> dict:
    return {
        "response_type": "ephemeral",
        "text": texto("int.externa.slack_ayuda", producto=NOMBRE_DEL_PRODUCTO),
    }


def build_block_kit_message(event_type: str, payload: dict, idioma: Optional[str] = None,
                            marca: Optional[str] = None) -> dict:
    """Tarjeta de Slack (Block Kit) en `idioma` (sin él, el de la petición).

    01-12-2026 (cierre del 12d): los textos estaban en inglés fijo («Task Overdue», «View Task»...),
    el tipo de elemento salía en crudo (`expense` → «Expense») y el pie decía «NexusPM» (otra marca).
    Ahora salen del catálogo (`slack.tarjeta.*`, `slack.campo.*`, `etiqueta.entidad.*`) y con la marca
    de la empresa; quien envía pasa el idioma de la empresa."""
    from app.services.formato_regional import formatear_importe
    from app.services.textos_de_salida import rotulo, texto
    base_url = settings.FRONTEND_URL  # 19-11-2026: sin respaldo localhost:3000 (FRONTEND_URL se valida en producción)

    def t(clave: str, **datos) -> str:
        return texto(clave, idioma, **datos)

    def campo(clave: str, valor) -> dict:
        return {"type": "mrkdwn", "text": f"*{t('slack.campo.' + clave)}:*\n{valor if valor not in (None, '') else '—'}"}

    if event_type == "task_overdue":
        return {
            "blocks": [
                {"type": "header", "text": {"type": "plain_text", "text": "⚠️ " + t("slack.tarjeta.tarea_vencida")}},
                {"type": "section", "fields": [
                    campo("tarea", payload.get("task_title")),
                    campo("proyecto", payload.get("project_name")),
                    campo("fecha_limite", payload.get("due_date")),
                    campo("asignado_a", payload.get("assignee")),
                ]},
                {"type": "actions", "elements": [
                    {"type": "button", "text": {"type": "plain_text", "text": t("slack.tarjeta.ver_tarea")},
                     "url": f"{base_url}/tasks/{payload.get('task_id', '')}",
                     "style": "primary"},
                    {"type": "button", "text": {"type": "plain_text", "text": t("slack.tarjeta.actualizar_estado")},
                     "url": f"{base_url}/tasks/{payload.get('task_id', '')}?action=update"},
                ]},
            ]
        }
    if event_type == "invoice_paid":
        importe = formatear_importe(payload.get("amount", 0) or 0, payload.get("currency", settings.DEFAULT_CURRENCY),
                                    2, idioma)
        return {
            "blocks": [
                {"type": "header", "text": {"type": "plain_text", "text": "✅ " + t("slack.tarjeta.factura_pagada")}},
                {"type": "section", "fields": [
                    campo("factura", payload.get("invoice_number")),
                    campo("importe", importe),
                    campo("cliente", payload.get("client_name")),
                    campo("pagada_el", payload.get("paid_at")),
                ]},
            ]
        }
    if event_type == "approval_required":
        entidad = payload.get("entity_type")
        return {
            "blocks": [
                {"type": "header", "text": {"type": "plain_text", "text": "🔔 " + t("slack.tarjeta.aprobacion_requerida")}},
                {"type": "section", "text": {
                    "type": "mrkdwn",
                    "text": t("slack.tarjeta.pide_aprobacion",
                              entidad=rotulo("etiqueta.entidad", entidad, idioma) if entidad else t("slack.tarjeta.elemento"),
                              quien=payload.get("submitter") or t("etiqueta.metrica.desconocido")),
                }},
                {"type": "actions", "elements": [
                    {"type": "button", "text": {"type": "plain_text", "text": " ✅ " + t("slack.tarjeta.aprobar")},
                     "style": "primary",
                     "url": f"{base_url}/approvals?request={payload.get('request_id', '')}"},
                    {"type": "button", "text": {"type": "plain_text", "text": " ❌ " + t("slack.tarjeta.rechazar")},
                     "style": "danger",
                     "url": f"{base_url}/approvals?request={payload.get('request_id', '')}"},
                ]},
            ]
        }

    return {"blocks": [{"type": "section", "text": {"type": "mrkdwn", "text": t(
        "slack.tarjeta.aviso", marca=marca or NOMBRE_DEL_PRODUCTO,
        mensaje=payload.get("message") or t("slack.tarjeta.evento_ocurrido"))}}]}
