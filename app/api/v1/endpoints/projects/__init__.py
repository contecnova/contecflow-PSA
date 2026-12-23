from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session
from typing import Optional

from app.db.session import get_db
from app.core.deps import get_current_user, requiere_capacidad
from app.core.abac_enforce import enforce_abac
from app.core.responses import APIResponse, APIListResponse
from app.models.user import User, UserRole
from app.models.project import Project, ProjectStatus
from app.schemas import (
    ProjectCreate, ProjectUpdate, ProjectOut, ProjectSummary, ProjectPhaseCreate, ProjectPhaseOut,
    ProjectPhaseUpdate, ProjectMemberUpdate,
)
from app.services.project_service import (
    enrich_project,
    enrich_projects_batch,
    empty_enrichment,
    compute_budget_used_pct,
    calculate_evm,
    calculate_evm_portfolio,
    scope_projects_query,
    list_milestones_payload,
    get_project_scoped_or_404,
    get_projects_base_query,
    get_project_by_id,
    save_new_project,
    update_and_save_project,
    cancel_project_record,
    add_project_phase_record,
    update_project_phase_record,
    get_project_team_users,
    list_members_payload,
    add_member_record,
    get_member_or_404,
    update_member_record,
    remove_member_record,
)
from app.core.constantes import MAX_TAMANO_DE_PAGINA
from app.core.archivo import Archivo, filtrar as filtrar_archivo
from app.core.paginacion import Paginacion, paginacion, lista_paginada, paginar
from app.services import proyectos_listado as listado
from app.services import politica_de_visibilidad
from app.core.codigos_de_error import error_http, desde_valor
from app.services.textos_de_salida import texto
from app.services.dashboard_service import con_cache_del_panel

router = APIRouter()


def _proyectos_filtrados(db: Session, current_user: User, status, project_type, pm_id, search, archivo):
    """Proyectos visibles con los filtros de la lista: la misma consulta para la lista, su resumen y las opciones."""
    q = scope_projects_query(get_projects_base_query(db), db, current_user)
    # PENDIENTE 79 (pieza 4): sin `archivo`, lo terminado hace más de N años sale de la lista (salvo búsqueda).
    q = filtrar_archivo(q, Project, archivo, acotada=bool(search))
    return listado.filtrar(q, status=status, project_type=project_type, pm_id=pm_id, search=search)


@router.get("", response_model=APIListResponse[ProjectSummary], summary="Listar proyectos")
def list_projects(
    status: Optional[ProjectStatus] = None,
    project_type: Optional[str] = None,  # clave del catÃ¡logo (19-11-2026)
    pm_id: Optional[str] = None,
    search: Optional[str] = None,
    archivo: Optional[Archivo] = Query(None, description="activos | archivados | todos (PENDIENTE 79, app/core/archivo.py)"),
    # PENDIENTE 138: orden y cifra de cabecera en el servidor (antes el navegador ordenaba y filtraba lo cargado).
    sort: Optional[str] = Query(None, pattern=listado.PATRON_DE_ORDEN,
                                description="Clave de orden; con «-» delante, descendente"),
    cifra: Optional[str] = Query(None, pattern="^(riesgo|presupuesto)$",
                                 description="Solo los en riesgo o los sobre presupuesto (cifras de la cabecera)"),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=MAX_TAMANO_DE_PAGINA),
    response: Response = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    q = _proyectos_filtrados(db, current_user, status, project_type, pm_id, search, archivo)
    q = listado.filtrar_cifra(db, q, cifra)
    total = q.order_by(None).count()
    q = listado.ordenar(q, sort)
    projects = q.offset((page - 1) * page_size).limit(page_size).all()

    # Batch-enrich all projects in a fixed number of queries instead of N×6
    project_ids = [p.id for p in projects]
    enrichments = enrich_projects_batch(project_ids, db)

    result = []
    for p in projects:
        enriched = enrichments.get(p.id, empty_enrichment())
        budget_used_pct = compute_budget_used_pct(p, enriched)
        result.append(ProjectSummary(
            id=p.id, code=p.code, name=p.name,
            project_type=p.project_type, status=p.status,
            risk_level=p.risk_level,
            pm_name=p.project_manager.full_name if p.project_manager else None,
            client_name=p.client_name, is_billable=p.is_billable,
            department=p.department,
            budget_amount=p.budget_amount,
            total_cost_spent=enriched["total_cost_spent"],
            budget_used_pct=budget_used_pct,
            progress_pct=enriched["progress_pct"],
            team_size=enriched["team_size"],
            start_date=p.start_date,
            end_date_planned=p.end_date_planned,
        ))
    if response is not None:
        response.headers["X-Total-Count"] = str(total)
        response.headers["X-Page"] = str(page)
        response.headers["X-Page-Size"] = str(page_size)
    return APIListResponse.ok(items=result, total=total, page=page, page_size=page_size)


@router.get("/summary", response_model=APIResponse[dict], summary="Cifras de la cabecera de la lista de proyectos")
def resumen_de_proyectos(
    status: Optional[ProjectStatus] = None,
    project_type: Optional[str] = None,
    pm_id: Optional[str] = None,
    search: Optional[str] = None,
    archivo: Optional[Archivo] = Query(None, description="activos | archivados | todos (PENDIENTE 79)"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """PENDIENTE 138: total, activos, en riesgo, sobre presupuesto y recuento por estado de TODOS los proyectos con
    esos filtros, agregado en SQL. Antes salían de las filas cargadas en el navegador (todas las páginas)."""
    q = _proyectos_filtrados(db, current_user, status, project_type, pm_id, search, archivo)
    return APIResponse.ok(data=listado.resumen(db, q))


@router.get("/opciones", response_model=APIListResponse[dict], summary="Proyectos para selectores (lista ligera)")
def opciones_de_proyectos(
    response: Response,
    status: Optional[ProjectStatus] = None,
    project_type: Optional[str] = None,
    search: Optional[str] = None,
    archivo: Optional[Archivo] = Query(None, description="activos | archivados | todos (PENDIENTE 79)"),
    pagina: Paginacion = Depends(paginacion),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """PENDIENTE 138: código, nombre, estado y columnas propias de cada proyecto visible, sin coste, avance ni equipo
    (dos consultas). Sustituye al recorrido de todas las páginas de `/projects` en los selectores."""
    q = listado.ordenar(_proyectos_filtrados(db, current_user, status, project_type, None, search, archivo), "code")
    return lista_paginada(response, paginar(q, pagina, origen="proyectos.opciones").mapear(listado.opcion))


@router.get("/milestones", response_model=APIListResponse[dict], summary="Milestones cross-proyecto con filtro de fecha")
def list_all_milestones(
    date_from: Optional[str] = None,
    date_to:   Optional[str] = None,
    status:    Optional[str] = None,
    project_id: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Lista milestones de todos los proyectos con filtros opcionales.
    Usado por el Calendario global para mostrar fechas clave.
    """
    items = list_milestones_payload(db, project_id, date_from, date_to, status)
    return APIListResponse.ok(items=items, total=len(items))


@router.get("/{project_id}", response_model=APIResponse[ProjectOut], summary="Detalle de proyecto")
def get_project(
    project_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    project = get_project_scoped_or_404(db, project_id, current_user)
    enriched = enrich_project(project, db)
    out = ProjectOut.model_validate(project)
    out.total_hours_spent = enriched["total_hours_spent"]
    out.total_cost_spent = enriched["total_cost_spent"] if current_user.role in [UserRole.admin] else None
    out.budget_used_pct = compute_budget_used_pct(project, enriched)
    out.progress_pct = enriched["progress_pct"]
    out.team_size = enriched["team_size"]
    out.tasks_total = enriched["tasks_total"]
    out.tasks_done = enriched["tasks_done"]
    # PENDIENTE 54: marca de clasificación y, si es de prototipo, la lectura queda en la auditoría (TISAX).
    from app.services import clasificacion as _clasificacion
    out.marca_clasificacion = _clasificacion.marca(db, project.organization_id, project.clasificacion)
    _clasificacion.registrar_lectura(db, current_user, "projects", project.id, f"{project.code} · {project.name}",
                                     project.clasificacion)
    return APIResponse.ok(data=out)


@router.post("", response_model=APIResponse[ProjectOut], summary="Crear proyecto")
def create_project(
    payload: ProjectCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("proyectos.dirigir")),
):
    project = save_new_project(db, payload, current_user)
    return APIResponse.ok(data=ProjectOut.model_validate(project))


@router.patch("/{project_id}", response_model=APIResponse[ProjectOut], summary="Actualizar proyecto")
def update_project(
    project_id: str,
    payload: ProjectUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("proyectos.dirigir")),
):
    project = get_project_by_id(db, project_id)
    if not project:
        raise error_http(404, "no_encontrado", detail="Proyecto no encontrado", que="proyecto")

    if current_user.role == UserRole.pm and project.pm_id is not None and project.pm_id != current_user.id:
        raise error_http(403, "sin_permiso", detail="Solo puedes editar tus proyectos")

    project = update_and_save_project(db, project, payload.model_dump(exclude_unset=True))
    return APIResponse.ok(data=ProjectOut.model_validate(project))


@router.delete("/{project_id}", summary="Cancelar/archivar proyecto")
def delete_project(
    project_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("proyectos.administrar")),
):
    enforce_abac(db, current_user, "project", project_id, action="delete")
    try:
        result = cancel_project_record(db, project_id)
    except ValueError as e:
        raise desde_valor(400, e)
    return APIResponse.ok(data=result)


@router.post("/{project_id}/phases", response_model=APIResponse[ProjectPhaseOut], summary="Añadir fase a proyecto")
def add_phase(
    project_id: str,
    payload: ProjectPhaseCreate,
    db: Session = Depends(get_db),
    _: User = Depends(requiere_capacidad("proyectos.dirigir")),
):
    phase = add_project_phase_record(db, project_id, payload)
    return APIResponse.ok(data=phase)


@router.patch("/{project_id}/phases/{phase_id}", response_model=APIResponse[ProjectPhaseOut], summary="Corregir una fase del proyecto")
def update_phase(
    project_id: str,
    phase_id: str,
    payload: ProjectPhaseUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("proyectos.dirigir")),
):
    politica_de_visibilidad.exigir_proyecto_visible(db, current_user, project_id)
    return APIResponse.ok(data=update_project_phase_record(
        db, current_user, project_id, phase_id, payload.model_dump(exclude_unset=True)))


@router.get("/{project_id}/team", response_model=APIListResponse[dict], summary="Equipo activo del proyecto")
def get_project_team(
    project_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # Segunda auditoría 2026-11: el subcontratado, solo de sus proyectos y con ficha mínima.
    politica_de_visibilidad.exigir_proyecto_visible(db, current_user, project_id)
    return APIListResponse.ok(items=politica_de_visibilidad.fichas_para(
        current_user, get_project_team_users(db, project_id)))


# ── Miembros del equipo del proyecto ─────────────────────────────────────────
@router.get("/{project_id}/members", response_model=APIListResponse[dict], summary="Listar miembros del equipo")
def list_members(project_id: str, db: Session = Depends(get_db),
                 current_user: User = Depends(get_current_user)):
    politica_de_visibilidad.exigir_proyecto_visible(db, current_user, project_id)
    return APIListResponse.ok(items=politica_de_visibilidad.recortar_miembros(
        current_user, list_members_payload(db, project_id)))


@router.post("/{project_id}/members", summary="Añadir miembro al equipo")
def add_member(project_id: str, data: dict, db: Session = Depends(get_db),
               current_user: User = Depends(requiere_capacidad("proyectos.dirigir"))):
    m = add_member_record(db, project_id, data)
    return APIResponse.ok(data={"id": m.id, "user_id": m.user_id, "role": m.role,
            "allocation_pct": m.allocation_pct})


@router.patch("/{project_id}/members/{member_id}", summary="Actualizar miembro")
def update_member(project_id: str, member_id: str, data: ProjectMemberUpdate,
                  db: Session = Depends(get_db),
                  current_user: User = Depends(requiere_capacidad("proyectos.dirigir"))):
    m = get_member_or_404(db, project_id, member_id)
    m = update_member_record(db, m, data.model_dump(exclude_unset=True), current_user)
    return APIResponse.ok(data={"id": m.id, "role": m.role, "allocation_pct": m.allocation_pct})


@router.delete("/{project_id}/members/{member_id}", summary="Eliminar miembro del equipo")
def remove_member(project_id: str, member_id: str, db: Session = Depends(get_db),
                  current_user: User = Depends(requiere_capacidad("proyectos.dirigir"))):
    m = get_member_or_404(db, project_id, member_id)
    enforce_abac(db, current_user, "project_member", member_id, action="delete")
    remove_member_record(db, m)
    return APIResponse.ok(data={"ok": True, "message": texto("ok.miembro_eliminado")})


# ── EVM ───────────────────────────────────────────────────────────────────────
@router.get("/{project_id}/evm", response_model=APIResponse[dict], summary="Earned Value Management — métricas CPI/SPI/EAC/VAC/TCPI")
def get_evm(project_id: str, db: Session = Depends(get_db),
            current_user: User = Depends(get_current_user)):
    result = calculate_evm(project_id, db)
    if result is None:
        raise error_http(404, "no_encontrado", detail="Proyecto no encontrado", que="proyecto")
    return APIResponse.ok(data=result)


@router.get("/evm/portfolio", response_model=APIListResponse[dict], summary="EVM de toda la cartera activa")
def get_evm_portfolio(db: Session = Depends(get_db),
                      current_user: User = Depends(requiere_capacidad("proyectos.dirigir"))):
    return APIListResponse.ok(items=con_cache_del_panel(
        "panel.valor_ganado", db, current_user.organization_id, lambda: calculate_evm_portfolio(db)))

