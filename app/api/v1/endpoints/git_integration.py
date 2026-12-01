"""
Git integration — bidirectional GitHub/GitLab webhook handler + query API.

Inbound webhooks:
  POST /git/webhooks/github  — GitHub PR + deployment events
  POST /git/webhooks/gitlab  — GitLab MR + deployment events

Query:
  GET  /git/pull-requests            — list PRs (filter by task/project/status)
  GET  /git/pull-requests/{pr_id}    — PR detail
  GET  /git/deployments              — list deployments
  GET  /git/tasks/{task_id}/pr-status — summary for a task modal

Task linkage convention (auto-detect):
  Branch name or PR title must contain a task code like "PROJ-123" or "#123".
  The system looks up matching tasks and links automatically.
"""

import logging
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Header, Query, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session
from app.db.session import sesion_de_sistema

from app.core.deps import get_current_user, get_db, requiere_capacidad
from app.core.async_db import run_db
from app.core.responses import APIListResponse, APIResponse
from app.models.user import User
from app.services.git_service import (
    get_pull_request,
    get_task,
    get_task_pr_status,
    list_deployments as svc_list_deployments,
    list_pull_requests,
    process_github_webhook,
    process_gitlab_webhook,
    suggest_branch_name,
    verify_github_signature as _verify_github_signature,
    verify_gitlab_token as _verify_gitlab_token,
)
from app.core.constantes import MAX_TAMANO_DE_PAGINA
from app.core.codigos_de_error import error_http

router = APIRouter()
_logger = logging.getLogger(__name__)


# ── Webhooks ───────────────────────────────────────────────────────────────────
#
# Revisión 2026-11. Antes había una sola dirección y un solo secreto para toda
# la instalación: el evento no decía de qué empresa era, las filas quedaban sin
# empresa y el código de la tarea se buscaba en todas (un PR fusionado en una
# cerraba la tarea homónima de otra). Ahora cada empresa tiene su dirección
# `/git/webhooks/{github|gitlab}/{slug}` con su propio secreto (Credenciales →
# Inbound webhooks, guardado PARA esa empresa) y el evento se procesa como ella.
# Las direcciones sin empresa sólo valen si la instalación tiene una única.

def _empresa(db: Session, slug: Optional[str]) -> str:
    from app.services import git_service as gs
    org = gs.empresa_por_slug(db, slug) if slug else gs.unica_empresa(db)
    if not org:
        if slug:
            raise error_http(404, "no_encontrado", detail="Empresa no encontrada", que="empresa")
        raise error_http(409, "varias_empresas", detail="Hay varias empresas: usa /git/webhooks/{proveedor}/{empresa}")
    return org


async def _github(request: Request, evento: str, firma: str, db: Session, slug: Optional[str]):
    from app.services import git_service as gs
    # Auditoria 2026-11: las dos consultas, al pool de hilos.
    org = await run_db(_empresa, db, slug)
    secreto = (await run_db(gs.secreto_de_la_empresa, db, "github", org)) if slug else None
    if slug and not secreto:
        raise error_http(403, "webhook_secreto_no_configurado", detail="La empresa no tiene secreto de GitHub (Credenciales → Inbound webhooks)", servicio="GitHub")
    body = await request.body()
    if not _verify_github_signature(body, firma, secreto):
        raise error_http(403, "git_firma_no_valida", detail="Invalid GitHub webhook signature", servicio="GitHub")
    try:
        payload = await request.json()
    except Exception:
        _logger.warning("GitHub webhook rejected: invalid JSON payload event=%s", evento, exc_info=True)
        raise error_http(400, "json_no_valido", detail="Invalid JSON payload")
    # D-17: la llamada se anota en el sitio común (recepción + auditoría); un reenvío de GitHub con el
    # mismo X-GitHub-Delivery ya procesado no se procesa otra vez.
    from app.services.webhooks_entrantes import procesar_de_proveedor
    try:
        await run_db(lambda: procesar_de_proveedor(
            db, proveedor="github", organization_id=org, evento=evento,
            id_externo=request.headers.get("X-GitHub-Delivery"), cuerpo=body, cabeceras=request.headers,
            ip=request.client.host if request.client else None,
            funcion=lambda: process_github_webhook(db, evento, payload, org)))
    except Exception:
        _logger.exception("GitHub webhook processing failed event=%s", evento)
        raise error_http(500, "webhook_error_procesando", detail="Error procesando webhook GitHub", servicio="GitHub")  # GitHub reintenta
    return {"status": "ok"}


async def _gitlab(request: Request, token: str, db: Session, slug: Optional[str]):
    from app.services import git_service as gs
    # Auditoria 2026-11: las dos consultas, al pool de hilos.
    org = await run_db(_empresa, db, slug)
    secreto = (await run_db(gs.secreto_de_la_empresa, db, "gitlab", org)) if slug else None
    if slug and not secreto:
        raise error_http(403, "webhook_secreto_no_configurado", detail="La empresa no tiene secreto de GitLab (Credenciales → Inbound webhooks)", servicio="GitLab")
    if not _verify_gitlab_token(token, secreto):
        raise error_http(403, "git_firma_no_valida", detail="Invalid GitLab webhook token", servicio="GitLab")
    try:
        payload = await request.json()
    except Exception:
        _logger.warning("GitLab webhook rejected: invalid JSON payload", exc_info=True)
        raise error_http(400, "json_no_valido", detail="Invalid JSON payload")
    from app.services.webhooks_entrantes import procesar_de_proveedor
    try:
        await run_db(lambda: procesar_de_proveedor(
            db, proveedor="gitlab", organization_id=org, evento=payload.get("object_kind", ""),
            id_externo=request.headers.get("X-Gitlab-Event-UUID"), cuerpo=payload, cabeceras=request.headers,
            ip=request.client.host if request.client else None,
            funcion=lambda: process_gitlab_webhook(db, payload.get("object_kind", ""), payload, org)))
    except Exception:
        _logger.exception("GitLab webhook processing failed kind=%s", payload.get("object_kind"))
        raise error_http(500, "webhook_error_procesando", detail="Error procesando webhook GitLab", servicio="GitLab")
    return {"status": "ok"}


@router.post("/webhooks/github/{slug}", summary="Eventos de GitHub de una empresa (PR / despliegue)")
async def github_webhook_empresa(slug: str, request: Request, x_github_event: str = Header(default=""),
                                 x_hub_signature_256: str = Header(default=""), db: Session = Depends(sesion_de_sistema("git: firma del webhook de GitHub"))):
    return await _github(request, x_github_event, x_hub_signature_256, db, slug)


@router.post("/webhooks/github", summary="Eventos de GitHub (sólo instalaciones de una empresa)")
async def github_webhook(request: Request, x_github_event: str = Header(default=""),
                         x_hub_signature_256: str = Header(default=""), db: Session = Depends(sesion_de_sistema("git: firma del webhook de GitHub"))):
    return await _github(request, x_github_event, x_hub_signature_256, db, None)


@router.post("/webhooks/gitlab/{slug}", summary="Eventos de GitLab de una empresa (MR / despliegue)")
async def gitlab_webhook_empresa(slug: str, request: Request, x_gitlab_token: str = Header(default=""),
                                 db: Session = Depends(sesion_de_sistema("git: token del webhook de GitLab"))):
    return await _gitlab(request, x_gitlab_token, db, slug)


@router.post("/webhooks/gitlab", summary="Eventos de GitLab (sólo instalaciones de una empresa)")
async def gitlab_webhook(request: Request, x_gitlab_token: str = Header(default=""), db: Session = Depends(sesion_de_sistema("git: token del webhook de GitLab"))):
    return await _gitlab(request, x_gitlab_token, db, None)


@router.get("/webhooks", summary="Direcciones de webhook de mi empresa y si tienen secreto")
def mis_webhooks(db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("integraciones.gestionar"))):
    from app.services.git_service import direcciones_de_la_empresa
    return APIResponse.ok(data=direcciones_de_la_empresa(db, current_user.organization_id))


# ── Query endpoints ──────────────────────────────────────────────────────────

# Segunda auditoria 2026-11: los ids (PR, despliegue, tarea, proyecto) son UUID
# en `String(36)`. Tipados `int`, validar la respuesta daba 500 en cuanto habia
# un PR, y las rutas con `{pr_id}`/`{task_id}` respondian 422 a un id real.

class PROut(BaseModel):
    id: str
    provider: str
    repo_full_name: str
    pr_number: int
    pr_title: Optional[str]
    pr_url: Optional[str]
    author_login: Optional[str]
    source_branch: Optional[str]
    target_branch: Optional[str]
    status: str
    task_id: Optional[str]
    # Sin ids a la vista (30-11-2026): el código de la tarea vinculada (TSK-00042).
    task_code: Optional[str] = None
    project_id: Optional[str]
    merged_at: Optional[datetime]
    created_at: datetime

    class Config:
        from_attributes = True


class DeployOut(BaseModel):
    id: str
    provider: str
    repo_full_name: Optional[str]
    environment: Optional[str]
    deploy_url: Optional[str]
    status: str
    sha: Optional[str]
    task_id: Optional[str]
    task_code: Optional[str] = None
    deployed_at: Optional[datetime]
    created_at: datetime

    class Config:
        from_attributes = True


def _con_codigo_de_tarea(db: Session, usuario: User, items: list) -> list:
    """Sin ids a la vista (30-11-2026): cada fila con el código de su tarea (atributo no mapeado)."""
    from app.models.task import Task
    ids = {getattr(i, "task_id", None) for i in items} - {None}
    codigos = dict(db.query(Task.id, Task.code).filter(
        Task.id.in_(ids), Task.organization_id == usuario.organization_id).all()) if ids else {}
    for i in items:
        i.task_code = codigos.get(getattr(i, "task_id", None))
    return items


@router.get("/pull-requests", response_model=APIListResponse[PROut], summary="Listar Pull Requests")
def list_prs(
    task_id:    Optional[str] = Query(None),
    project_id: Optional[str] = Query(None),
    status:     Optional[str] = Query(None),
    provider:   Optional[str] = Query(None),
    limit:      int           = Query(50, le=MAX_TAMANO_DE_PAGINA),
    page:       int           = Query(1, ge=1),
    page_size:  int           = Query(50, ge=1, le=MAX_TAMANO_DE_PAGINA),
    db:         Session       = Depends(get_db),
    current_user: User        = Depends(get_current_user),
):
    items = list_pull_requests(db, current_user, task_id=task_id, project_id=project_id, status=status, provider=provider, limit=limit)
    return APIListResponse.ok(items=_con_codigo_de_tarea(db, current_user, list(items)), page=page, page_size=page_size)


@router.get("/pull-requests/{pr_id}", response_model=APIResponse[PROut], summary="Detalle de PR")
def get_pr(
    pr_id: str,
    db:    Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    pr = get_pull_request(db, pr_id, current_user)
    if not pr:
        raise error_http(404, "no_encontrado", detail="Pull request not found", que="pull_request")
    return APIResponse.ok(data=pr)


@router.get("/deployments", response_model=APIListResponse[DeployOut], summary="Listar deployments")
def list_deployments(
    task_id:    Optional[str] = Query(None),
    project_id: Optional[str] = Query(None),
    status:     Optional[str] = Query(None),
    limit:      int           = Query(50, le=MAX_TAMANO_DE_PAGINA),
    page:       int           = Query(1, ge=1),
    page_size:  int           = Query(50, ge=1, le=MAX_TAMANO_DE_PAGINA),
    db:         Session       = Depends(get_db),
    current_user: User        = Depends(get_current_user),
):
    items = svc_list_deployments(db, current_user, task_id=task_id, project_id=project_id, status=status, limit=limit)
    return APIListResponse.ok(items=_con_codigo_de_tarea(db, current_user, list(items)), page=page, page_size=page_size)


@router.post("/tasks/{task_id}/branch", summary="Sugerir nombre de rama para una tarea")
def suggest_branch(
    task_id: str,
    db:      Session = Depends(get_db),
    _:       User    = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("integraciones.administrar")),  # auditoria 2026-09: sensible: integracion con el repositorio
):
    task = get_task(db, task_id)
    if not task:
        raise error_http(404, "no_encontrado", detail="Task not found", que="tarea")
    return APIResponse.ok(data=suggest_branch_name(task))


@router.get("/tasks/{task_id}/pr-status", summary="Estado de PR/Deploy para una tarea")
def task_pr_status(
    task_id: str,
    db:      Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Returns the latest PR and latest deployment linked to a task."""
    pr, dep = get_task_pr_status(db, task_id, current_user)

    return APIResponse.ok(data={
        "task_id":    task_id,
        "pr": {
            "id":          pr.id           if pr else None,
            "pr_number":   pr.pr_number    if pr else None,
            "pr_title":    pr.pr_title     if pr else None,
            "pr_url":      pr.pr_url       if pr else None,
            "status":      pr.status       if pr else None,
            "source_branch": pr.source_branch if pr else None,
            "repo":        pr.repo_full_name if pr else None,
        } if pr else None,
        "deployment": {
            "id":          dep.id          if dep else None,
            "environment": dep.environment if dep else None,
            "status":      dep.status      if dep else None,
            "deploy_url":  dep.deploy_url  if dep else None,
            "deployed_at": dep.deployed_at if dep else None,
            "sha":         dep.sha         if dep else None,
        } if dep else None,
    })
