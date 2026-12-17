"""Integraciones externas (git, calendario, contabilidad, Jira): alta, sincronizacion y datos traidos.

Parte de `app.services.cab_service` (auditoria 2026-11, #24): se partio por responsabilidad
sin cambiar el codigo. El paquete reexporta todos los nombres.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional
from urllib.parse import quote
from sqlalchemy.orm import Session, joinedload
from app.models.cab import CalendarEvent
from app.models.task import Task
# D-16 resto (01-12-2026, migración 253): tokens y secretos de la configuración en el almacén común
# (`integration_credentials` con `conexion_id` = id de la fila).
from app.services import integration_credentials_service as _cred
from app.models.cab import IntegrationConfig
from app.models.cab import CalendarEvent as CE
from app.models.cab import CommitLink as CL
from app.models.sprints import Sprint
from app.services.integrations import get_jira_issue
from app.core.codigos_de_error import error, ErrorConCodigo


# ─── Integraciones de Enterprise ──────────────────────────────────────────────

def desactivar_integracion(db, integration_id: str) -> dict:
    """Desactiva una integracion OAuth. Es el boton de borrar de la interfaz.

    Auditoria 2026-08 (hallazgo 37): `DELETE /oauth-integrations/{id}` **no
    existia** — habia `GET` y `POST`, asi que se podia configurar una
    integracion y no quitarla.

    **No borra la fila**: `IntegrationConfig` tiene `is_active`, que es la
    convencion de borrado logico de este repositorio, y la fila guarda el
    historial de sincronizacion (`last_sync_at`, `sync_errors`, `last_error`)
    que sirve para diagnosticar. Se desactiva y **se borran los tokens**, que es
    lo que de verdad hay que quitar: dejar un `access_token` de un tercero en
    una fila desactivada es guardar una credencial que ya no se usa.
    """

    fila = (
        db.query(IntegrationConfig)
        .filter(IntegrationConfig.id == integration_id)
        .first()
    )
    if not fila:
        raise error(404, "no_encontrado", detail="Integración no encontrada", que="integracion")

    fila.is_active = False
    _cred.guardar_secreto_de_conexion(db, proveedor=_cred.CONEXION_INTEGRACION, conexion_id=fila.id,
                                      clave="access_token", valor=None, organization_id=fila.organization_id)
    _cred.guardar_secreto_de_conexion(db, proveedor=_cred.CONEXION_INTEGRACION, conexion_id=fila.id,
                                      clave="refresh_token", valor=None, organization_id=fila.organization_id)
    fila.token_expires_at = None
    db.commit()
    return {"ok": True, "id": integration_id, "deactivated": True}


# ─── Integration sync helpers ─────────────────────────────────────────────────

# Revision 2026-11: `sync_git_commits`, `sync_calendar` y `sync_accounting`
# eran simulaciones: creaban enlaces a commits inventados
# («abc123def456», «developer@empresa.com») en las cinco primeras tareas,
# eventos de calendario que no se enviaban a ningun sitio y una cuenta de
# facturas que no se mandaban. `sync_jira` reescribia el titulo y nunca traia
# el estado. Ahora cada una llama al servicio de verdad, o dice que no puede.

def _config_de(db: Session, config) -> dict:
    """La configuracion de la integracion, con sus secretos (del almacén común, D-16)."""
    if config.integration_type in ("xero", "quickbooks"):
        from app.services.accounting_hub_service import config_contable
        cfg = config_contable(db, config)   # PENDIENTE 47: guarda los tokens rotados
    else:
        cfg = _cred.config_de_conexion(db, config)
    if not cfg.get("access_token"):
        token = _cred.secreto_de_conexion(db, _cred.CONEXION_INTEGRACION, config.id, "access_token")
        if token:
            cfg["access_token"] = token
    return cfg


def _espera(db: Session) -> float:
    from app.services.settings_service import outbound_http_timeout
    return outbound_http_timeout(db)


def _pedir_github(url: str, *, params: dict, headers: dict, timeout: float):
    """GET a la API de GitHub o de un GitHub Enterprise Server (`api_base` que
    escribe el admin de la empresa).

    23-11-2026 (auditoría 01 M7, DNS rebinding): antes `httpx.get` tras
    `validate_outbound_url`: el nombre se resolvía dos veces y la segunda podía
    dar una IP interna. Ahora `cliente_httpx` valida la URL, cada redirección y
    la IP a la que se conecta de verdad. Es la costura que sustituyen los tests
    (`tests/test_integraciones_reales.py`)."""
    from app.core.outbound_url import cliente_httpx
    with cliente_httpx(timeout=timeout) as cliente:
        return cliente.get(url, params=params, headers=headers)


def sync_git_commits(db: Session, config, payload: dict):
    """GitHub: trae los pull requests del repositorio y los procesa como el webhook."""
    import httpx
    from app.services.git_service import handle_github_pr
    if config.integration_type != "github":
        return 0, [texto("cab.calendario.gitlab")]
    cfg = _config_de(db, config)
    repo, token = (cfg.get("repo") or "").strip(), cfg.get("access_token")
    if not repo or not token:
        return 0, [texto("cab.calendario.falta_repo")]
    try:
        from app.core.comprobacion_de_produccion import github_api_base
        from app.core.outbound_url import validate_outbound_url
        # SSRF: api_base de la integración (GHES): URL validada aquí (error claro)
        # y, al conectar, IP comprobada por `cliente_httpx` (`_pedir_github`).
        validate_outbound_url(github_api_base(cfg), field="api_base")
        r = _pedir_github(f"{github_api_base(cfg)}/repos/{quote(repo, safe='/')}/pulls",  # GHES (19-11-2026)
                          params={"state": "all", "per_page": 50},
                          headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"},
                          timeout=_espera(db))
    except (httpx.HTTPError, PermissionError, RuntimeError) as exc:
        # La clase, no el texto: el de una conexión bloqueada lleva la IP interna.
        return 0, [f"GitHub: {type(exc).__name__}"]
    if r.status_code != 200:
        return 0, [f"GitHub HTTP {r.status_code}"]
    synced = 0
    for pr in r.json():
        pr = dict(pr, merged=bool(pr.get("merged_at")))
        handle_github_pr(db, {"action": "closed" if pr.get("closed_at") else "opened",
                              "pull_request": pr, "repository": {"full_name": repo}})
        synced += 1
    db.flush()
    return synced, []


def sync_calendar(db: Session, config, payload: dict):
    """Google Calendar: publica los sprints con fechas como eventos de dia completo.

    Cada evento se recuerda por su id de Google: la siguiente vez se actualiza
    en vez de duplicarse.
    """
    import httpx
    if config.integration_type != "google_calendar":
        return 0, [texto("cab.calendario.outlook")]
    cfg = _config_de(db, config)
    calendario, token = (cfg.get("calendar_id") or "primary").strip(), cfg.get("access_token")
    if not token:
        return 0, [texto("cab.calendario.falta_google")]
    # SSRF: host fijo de plataforma (www.googleapis.com)
    # PENDIENTE 55 [A2]: el id de calendario lo escribe la empresa; se escapa para que no cambie la ruta.
    base = f"https://www.googleapis.com/calendar/v3/calendars/{quote(calendario, safe='')}/events"
    cabeceras = {"Authorization": f"Bearer {token}"}
    # PENDIENTE 55 [A2]: solo los sprints de la empresa de la integración (antes, todos los de la instalación).
    sprints = db.query(Sprint).filter(Sprint.organization_id == config.organization_id,
                                      Sprint.start_date != None, Sprint.end_date != None).all()  # noqa: E711
    ya = {e.sprint_id: e for e in db.query(CalendarEvent).filter(
        CalendarEvent.organization_id == config.organization_id,
        CalendarEvent.integration_id == config.id, CalendarEvent.sprint_id != None).all()}  # noqa: E711
    synced, errors = 0, []
    for sprint in sprints:
        cuerpo = {"summary": texto("cab.calendario.sprint", nombre=sprint.name),
                  "start": {"date": sprint.start_date.isoformat()},
                  "end": {"date": (sprint.end_date + timedelta(days=1)).isoformat()}}
        previo = ya.get(sprint.id)
        try:
            if previo:
                r = httpx.put(f"{base}/{previo.external_id}", json=cuerpo, headers=cabeceras, timeout=_espera(db))
            else:
                r = httpx.post(base, json=cuerpo, headers=cabeceras, timeout=_espera(db))
        except httpx.HTTPError as exc:
            errors.append(f"Google: {exc}"[:200])
            continue
        if r.status_code not in (200, 201):
            errors.append(f"Google {r.status_code}: {r.text[:150]}")
            continue
        if previo is None:
            db.add(CalendarEvent(
                organization_id=config.organization_id,   # PENDIENTE 55 [A2]: antes sin empresa
                integration_id=config.id, external_id=r.json().get("id"),
                title=cuerpo["summary"], all_day=True, sprint_id=sprint.id, project_id=sprint.project_id,
                start_dt=datetime.combine(sprint.start_date, datetime.min.time()),
                end_dt=datetime.combine(sprint.end_date, datetime.min.time()),
                sync_direction="push",
            ))
        synced += 1
    db.flush()
    return synced, errors


def sync_accounting(db: Session, config, payload: dict):
    """Xero / QuickBooks: envia las facturas pendientes (lo mismo que Contabilidad)."""
    from app.services.accounting_hub_service import enviar_facturas_pendientes
    filas = enviar_facturas_pendientes(db, config.integration_type, _config_de(db, config))
    errores = [f"{f['invoice_number']}: {f.get('error')}"[:200] for f in filas if f["status"] == "error"]
    return sum(1 for f in filas if f["status"] == "synced"), errores


# Auditoria 2026-11 (#34): el mapa comun de `jira_service` (antes, una copia con cuatro estados).
from app.services.jira_service import JIRA_STATUS_MAP as _ESTADO_DESDE_JIRA  # noqa: E402
from app.services.textos_de_salida import texto


def sync_jira(db: Session, config, payload: dict):
    """Jira → Contecflow con la conexion de la organizacion (segunda auditoria 2026-11, #23)."""
    from app.services.jira_service import credenciales_del_hub
    return sincronizar_tareas_con_jira(db, credenciales_del_hub(db, config.organization_id),
                                       config.organization_id)


def sincronizar_tareas_con_jira(db: Session, cfg_dict: dict, org_id: str):
    """Jira → Contecflow: el estado de cada incidencia enlazada pasa a su tarea.

    Solo las tareas de `org_id`, la organizacion duena de `cfg_dict` (segunda
    auditoria 2026-11, #10): la consulta no filtraba y dependia del filtro
    automatico de tenant, que no corre para superadmin ni en sesiones sin
    inicializar; con el Jira de una organizacion se reescribia el estado de las
    tareas de otras.
    """
    synced, errors = 0, []
    if not org_id:
        return synced, errors
    tareas = (db.query(Task)
              .filter(Task.organization_id == org_id, Task.jira_issue_key != None)  # noqa: E711
              .limit(200).all())
    for task in tareas:
        result = get_jira_issue(cfg_dict, task.jira_issue_key)
        if not result.get("ok"):
            errors.append(f"{task.jira_issue_key}: {str(result.get('error', ''))[:100]}")
            continue
        nombre = (result["data"].get("fields", {}).get("status", {}).get("name") or "").lower()
        nuevo = _ESTADO_DESDE_JIRA.get(nombre)
        if nuevo and str(getattr(task.status, "value", task.status)) != nuevo:
            task.status = nuevo
        synced += 1
    db.flush()
    return synced, errors[:5]


# ─── Integrations ─────────────────────────────────────────────────────────────

def list_integrations(db: Session) -> list:
    # Jira ya no vive aqui (segunda auditoria 2026-11, #23): `/integrations-hub/jira/config`.
    configs = db.query(IntegrationConfig).options(
        joinedload(IntegrationConfig.creator)
    ).filter(IntegrationConfig.integration_type != "jira").all()
    return [{
        "id": c.id, "integration_type": c.integration_type,
        "name": c.name, "is_active": c.is_active,
        "last_sync_at": str(c.last_sync_at)[:16] if c.last_sync_at else None,
        "sync_errors": c.sync_errors or 0,
        "last_error": c.last_error,
        "config": _cred.config_de_conexion(db, c) if c.config or _cred.secretos_de_conexion(
            db, _cred.CONEXION_INTEGRACION, c.id) else {},
        "has_token": _cred.tiene_secreto_de_conexion(db, _cred.CONEXION_INTEGRACION, c.id, "access_token"),
        "created_by": c.creator.full_name if c.creator else None,
    } for c in configs]


def create_integration(payload, current_user_id: str, db: Session, organization_id: Optional[str] = None) -> dict:
    if payload.integration_type == "jira":
        # Segunda auditoria 2026-11 (#23): Jira se guarda en la `JiraConfig` de la organizacion.
        from app.services.jira_service import guardar_desde_hub
        cfg = payload.config or {}
        config = guardar_desde_hub(
            db, organization_id, base_url=cfg.get("base_url") or "", email=cfg.get("email") or "",
            api_token=cfg.get("api_token") or payload.access_token or None,
            project_key=cfg.get("project_key"), name=payload.name, user_id=current_user_id)
        return {"ok": True, "id": config.id, "updated": True, "jira_config": True}
    existing = db.query(IntegrationConfig).filter(
        IntegrationConfig.integration_type == payload.integration_type
    ).first()
    if existing:
        existing.name = payload.name
        _guardar_secretos(db, existing, payload, current_user_id)
        existing.is_active = True
        db.commit()
        return {"ok": True, "id": existing.id, "updated": True}

    c = IntegrationConfig(
        integration_type=payload.integration_type,
        name=payload.name,
        created_by=current_user_id,
    )
    if organization_id:
        c.organization_id = organization_id
    db.add(c)
    db.flush()   # el id de la conexión es la clave de sus secretos
    _guardar_secretos(db, c, payload, current_user_id)
    db.commit()
    return {"ok": True, "id": c.id, "updated": False}


def _guardar_secretos(db: Session, fila, payload, actor_id: Optional[str]) -> None:
    """Tokens y configuración de la conexión: secretos al almacén común (D-16), el resto en la fila."""
    for clave in ("access_token", "refresh_token"):
        valor = getattr(payload, clave, None)
        if not valor:
            continue   # sin escribirlo de nuevo, se conserva el guardado (quitarlo es desactivar la integración)
        _cred.guardar_secreto_de_conexion(db, proveedor=_cred.CONEXION_INTEGRACION, conexion_id=fila.id, clave=clave,
                                          valor=valor,
                                          organization_id=fila.organization_id, actor_id=actor_id)
    _cred.guardar_config_de_conexion(db, fila, payload.config or None, actor_id=actor_id)


def run_integration_sync(integration_id: str, payload: dict, db: Session) -> dict:
    config = db.query(IntegrationConfig).filter(IntegrationConfig.id == integration_id).first()
    if not config:
        raise ErrorConCodigo("no_encontrado", detail="Integración no encontrada", que="integracion")
    if not config.is_active:
        raise ErrorConCodigo("integracion_inactiva")

    synced = 0
    errors = []
    if config.integration_type in ["github", "gitlab"]:
        synced, errors = sync_git_commits(db, config, payload)
    elif config.integration_type in ["google_calendar", "outlook"]:
        synced, errors = sync_calendar(db, config, payload)
    elif config.integration_type in ["quickbooks", "xero"]:
        synced, errors = sync_accounting(db, config, payload)
    elif config.integration_type == "jira":
        synced, errors = sync_jira(db, config, payload)
    else:
        # Slack y Teams solo envian avisos: no hay nada que sincronizar.
        raise ErrorConCodigo("integracion_sin_sincronizacion", nombre=config.integration_type)

    config.last_sync_at = datetime.now(timezone.utc)
    config.sync_errors = len(errors)
    config.last_error = errors[0] if errors else None
    db.commit()
    if errors and not synced:
        # Antes respondia «ok» y la pantalla decia «Sincronización completada».
        raise ErrorConCodigo("sincronizacion_fallida", detail=str(errors[0]))
    return {"ok": True, "synced": synced, "errors": errors[:5]}


def get_calendar_events(user_id: str, from_date, to_date, db: Session) -> list:
    q = db.query(CE).options(joinedload(CE.project))
    q = q.filter(CE.user_id == user_id)
    if from_date:
        q = q.filter(CE.start_dt >= datetime.combine(from_date, datetime.min.time()))
    if to_date:
        q = q.filter(CE.start_dt <= datetime.combine(to_date, datetime.max.time()))
    events = q.order_by(CE.start_dt).limit(100).all()
    return [{
        "id": e.id, "title": e.title,
        "start_dt": str(e.start_dt)[:16], "end_dt": str(e.end_dt)[:16],
        "all_day": e.all_day, "description": e.description,
        "project_name": e.project.name if e.project else None,
        "sprint_id": e.sprint_id, "milestone_id": e.milestone_id,
    } for e in events]


def get_commit_links(integration_id: str, task_id: Optional[str], db: Session) -> list:
    q = db.query(CL).options(
        joinedload(CL.task).joinedload(Task.project)
    ).filter(CL.integration_id == integration_id)
    if task_id:
        q = q.filter(CL.task_id == task_id)
    links = q.order_by(CL.created_at_ext.desc()).limit(50).all()
    return [{
        "id": l.id, "link_type": l.link_type,
        "task_id": l.task_id,
        "task_code": l.task.code if l.task else None,
        "task_title": l.task.title if l.task else None,
        "project_code": l.task.project.code if l.task and l.task.project else None,
        "external_id": l.external_id,
        "title": l.title, "url": l.url, "author": l.author,
        "state": l.state,
        "synced_at": str(l.synced_at)[:16] if l.synced_at else None,
    } for l in links]
