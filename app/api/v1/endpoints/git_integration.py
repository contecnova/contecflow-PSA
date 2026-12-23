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
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from app.core.network import ip_del_cliente  # 01-12-2026: la IP real tras el proxy (01 B9)
from app.db.session import publicar_empresa, sesion_de_sistema

from app.core.deps import get_current_user, get_db, requiere_capacidad
from app.core.async_db import run_db
from app.core.responses import APIListResponse, APIResponse
from app.models.user import User
from app.services.git_service import (
    con_codigo_de_tarea,
    get_deployment,
    get_pull_request,
    get_task,
    get_task_pr_status,
    list_deployments as svc_list_deployments,
    list_pull_requests,
    process_github_webhook,
    process_gitlab_webhook,
    resumen_por_estado,
    suggest_branch_name,
    verify_github_signature as _verify_github_signature,
    verify_gitlab_token as _verify_gitlab_token,
    vincular_a_tarea,
)
from app.core.constantes import MAX_TAMANO_DE_PAGINA
from app.core.codigos_de_error import error_http
from app.schemas._fechas import MomentoOpcional
from app.services.git_service import direcciones_de_la_empresa
from app.services.webhooks_entrantes import procesar_de_proveedor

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
    # PENDIENTE 106 (22-12-2026): verificada la firma, la empresa del webhook manda en el resto de la petición
    # (registro de la llamada y proceso: filtro y RLS), no solo dentro de `como_organizacion`.
    await run_db(publicar_empresa, db, org)
    try:
        payload = await request.json()
    except Exception:
        _logger.warning("GitHub webhook rejected: invalid JSON payload event=%s", evento, exc_info=True)
        raise error_http(400, "json_no_valido", detail="Invalid JSON payload")
    # D-17: la llamada se anota en el sitio común (recepción + auditoría); un reenvío de GitHub con el
    # mismo X-GitHub-Delivery ya procesado no se procesa otra vez.
    try:
        await run_db(lambda: procesar_de_proveedor(
            db, proveedor="github", organization_id=org, evento=evento,
            id_externo=request.headers.get("X-GitHub-Delivery"), cuerpo=body, cabeceras=request.headers,
            ip=ip_del_cliente(request),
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
    # PENDIENTE 106 (22-12-2026): verificada la firma, la empresa del webhook manda en el resto de la petición
    # (registro de la llamada y proceso: filtro y RLS), no solo dentro de `como_organizacion`.
    await run_db(publicar_empresa, db, org)
    try:
        payload = await request.json()
    except Exception:
        _logger.warning("GitLab webhook rejected: invalid JSON payload", exc_info=True)
        raise error_http(400, "json_no_valido", detail="Invalid JSON payload")
    try:
        await run_db(lambda: procesar_de_proveedor(
            db, proveedor="gitlab", organization_id=org, evento=payload.get("object_kind", ""),
            id_externo=request.headers.get("X-Gitlab-Event-UUID"), cuerpo=payload, cabeceras=request.headers,
            ip=ip_del_cliente(request),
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
    task_title: Optional[str] = None
    project_id: Optional[str]
    project_code: Optional[str] = None
    project_name: Optional[str] = None
    merged_at: MomentoOpcional
    closed_at: MomentoOpcional = None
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
    task_title: Optional[str] = None
    project_id: Optional[str] = None
    project_code: Optional[str] = None
    project_name: Optional[str] = None
    pr_number: Optional[int] = None
    pr_title: Optional[str] = None
    pr_url: Optional[str] = None
    deployed_at: MomentoOpcional
    created_at: datetime

    class Config:
        from_attributes = True


class VinculoConTarea(BaseModel):
    """El código de la tarea (TSK-00042); vacío o null la desenlaza."""
    task_code: Optional[str] = Field(None, max_length=50)


@router.get("/summary", summary="PR y despliegues por estado (todos los visibles)")
def resumen(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return APIResponse.ok(data=resumen_por_estado(db, current_user))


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
    # PENDIENTE 88: `page` se aceptaba y se ignoraba (siempre los 50 primeros).
    items = list_pull_requests(db, current_user, task_id=task_id, project_id=project_id, status=status, provider=provider,
                               limit=min(limit, page_size), desde=(page - 1) * min(limit, page_size))
    return APIListResponse.ok(items=con_codigo_de_tarea(db, current_user, list(items)), page=page, page_size=page_size)


@router.get("/pull-requests/{pr_id}", response_model=APIResponse[PROut], summary="Detalle de PR")
def get_pr(
    pr_id: str,
    db:    Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    pr = get_pull_request(db, pr_id, current_user)
    if not pr:
        raise error_http(404, "no_encontrado", detail="Pull request not found", que="pull_request")
    return APIResponse.ok(data=con_codigo_de_tarea(db, current_user, [pr])[0])


@router.patch("/pull-requests/{pr_id}", response_model=APIResponse[PROut], summary="Enlazar un PR con una tarea")
def vincular_pr(pr_id: str, payload: VinculoConTarea, db: Session = Depends(get_db),
                current_user: User = Depends(requiere_capacidad("tareas.gestionar"))):
    pr = get_pull_request(db, pr_id, current_user)
    if not pr:
        raise error_http(404, "no_encontrado", detail="Pull request not found", que="pull_request")
    pr = vincular_a_tarea(db, current_user, pr, payload.task_code)
    return APIResponse.ok(data=con_codigo_de_tarea(db, current_user, [pr])[0])


@router.patch("/deployments/{despliegue_id}", response_model=APIResponse[DeployOut], summary="Enlazar un despliegue con una tarea")
def vincular_despliegue(despliegue_id: str, payload: VinculoConTarea, db: Session = Depends(get_db),
                        current_user: User = Depends(requiere_capacidad("tareas.gestionar"))):
    d = get_deployment(db, despliegue_id, current_user)
    if not d:
        raise error_http(404, "no_encontrado", detail="Despliegue no encontrado", que="despliegue")
    d = vincular_a_tarea(db, current_user, d, payload.task_code)
    return APIResponse.ok(data=con_codigo_de_tarea(db, current_user, [d])[0])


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
    items = svc_list_deployments(db, current_user, task_id=task_id, project_id=project_id, status=status,
                                 limit=min(limit, page_size), desde=(page - 1) * min(limit, page_size))
    return APIListResponse.ok(items=con_codigo_de_tarea(db, current_user, list(items)), page=page, page_size=page_size)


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
