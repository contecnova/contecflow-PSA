"""
tasks/queries.py — Pure query helpers for tasks (no side-effects).

Exports:
    get_task_by_id
    get_tasks_for_project
    get_project_member_ids
    task_query_for_user
    project_for_user
    build_task_list_query
    con_empresas, anotar_horas_reales, opciones_de_listado
"""
from __future__ import annotations

from app.db.buscar_texto import contiene
from typing import Optional, TYPE_CHECKING

from sqlalchemy.orm import Session, joinedload, lazyload, selectinload

from app.models.project import Project
from app.models.task import Task, TaskStatus
from app.core import timeutil

if TYPE_CHECKING:
    pass


def con_empresas(ruta) -> tuple:
    """Opciones para una persona que se serializa como `UserPublic` (`organizations`, `organization_ids` y
    `manager_name`): sus empresas, pertenencias y responsable en lote. Sin ellas, dos consultas por persona
    distinta (PENDIENTE 60) y otra más por su responsable (PENDIENTE 78: 17 en una página de /tasks)."""
    from app.models.user import User
    return (ruta.selectinload(User.organizations), ruta.selectinload(User.organization_memberships),
            ruta.selectinload(User.manager))


def opciones_de_listado(ruta=None) -> list:
    """Lo que serializa `TaskOut` en un listado, en lote: responsable, autor y comentarios con su autor
    (con sus empresas); las imputaciones NO (`lazyload`): `real_hours` llega con `anotar_horas_reales`.
    `ruta`: la de la tarea desde otro modelo (p. ej. `joinedload(Imputation.task)`)."""
    from app.models.epics import ThreadedComment
    base = (lambda rel: ruta.joinedload(rel)) if ruta is not None else joinedload
    sel = (lambda rel: ruta.selectinload(rel)) if ruta is not None else selectinload
    perezosa = ruta.lazyload(Task.imputations) if ruta is not None else lazyload(Task.imputations)
    autor = sel(Task.comments).joinedload(ThreadedComment.author)
    return [perezosa, *con_empresas(base(Task.assignee)), *con_empresas(base(Task.reporter)), *con_empresas(autor)]


def anotar_horas_reales(db: Session, tareas) -> None:
    """`Task.real_hours` de una página de tareas con una consulta de dos columnas (antes, todas las
    imputaciones enteras de cada tarea por `selectin`). Misma suma y mismo filtro de empresa (la sesión)."""
    from app.models.imputation import Imputation
    ids = list({t.id for t in tareas if t is not None and "imputations" not in t.__dict__})
    if not ids:
        return
    horas: dict = {}
    for tarea_id, h in db.query(Imputation.task_id, Imputation.hours).filter(Imputation.task_id.in_(ids)):
        horas.setdefault(tarea_id, []).append(h)
    for t in tareas:
        if t is not None and t.id in ids:
            t.__dict__["_horas_reales"] = sum(horas.get(t.id, []))


def tareas_del_backlog(db: Session, project_id: str) -> list:
    """Las tareas en backlog de un proyecto, por prioridad y antiguedad.

    Auditoria 2026-08 (hallazgo 22): la consulta estaba en el endpoint. No
    lleva filtro de organizacion y es correcto: se busca por `project_id` de un
    proyecto que el endpoint ya verifico con `get_project_scoped_or_404`, asi
    que el ambito llega por la clave padre.
    """
    return (
        db.query(Task)
        .filter(Task.project_id == project_id,
                Task.status == TaskStatus.backlog)
        .order_by(Task.priority.desc(), Task.created_at.asc())
        .all()
    )


def task_query_for_user(db: Session, current_user):
    """Return a Task query scoped to the current user's organization.

    Superadmin bypass: ver project_for_user para la justificación.
    """
    q = db.query(Task).join(Project, Task.project_id == Project.id)
    is_super = bool(getattr(current_user, "is_superadmin", False))
    if not is_super and current_user.organization_id:
        q = q.filter(Project.organization_id == current_user.organization_id)
    return q


def project_for_user(db: Session, project_id: str, current_user) -> Optional[Project]:
    """Return a Project scoped to the current user's organization or None.

    Superadmin bypass: si el user es superadmin se omite el filtro de
    organización (mismo patrón que pipeline_service, approval_engine,
    ai_provider_service). Antes este query devolvía None para un superadmin
    de la org "default" intentando acceder a proyectos de otra tenancy,
    rompiendo la vista de kanban con 404 "Proyecto no encontrado".
    """
    q = db.query(Project).filter(Project.id == project_id)
    is_super = bool(getattr(current_user, "is_superadmin", False))
    if not is_super and current_user.organization_id:
        q = q.filter(Project.organization_id == current_user.organization_id)
    return q.first()


def get_task_by_id(db: Session, task_id: str, org_id: Optional[str] = None) -> Optional[Task]:
    """Una tarea por id; con `org_id`, acotada a esa organizacion (join con Project).

    D-07 (DUPLICADOS.md, 30-11-2026): la unica implementacion (`task_service`
    tenia otra con el acotado por empresa; se conserva aqui como parametro)."""
    q = db.query(Task)
    if org_id:
        q = q.join(Project, Task.project_id == Project.id).filter(Project.organization_id == org_id)
    return q.filter(Task.id == task_id).first()


def get_tasks_for_project(db: Session, project_id: str) -> list:
    """Return all non-cancelled top-level tasks for a project."""
    from app.models.task import TaskStatus
    return (
        db.query(Task)
        .options(joinedload(Task.assignee))
        .filter(
            Task.project_id == project_id,
            Task.status != TaskStatus.cancelled,
            Task.parent_task_id == None,
        )
        .all()
    )


def get_project_member_ids(db: Session, project_id: str) -> list:
    """Los user_ids de los miembros ACTIVOS de un proyecto.

    D-07 (DUPLICADOS.md, 30-11-2026): habia tres copias (esta, `task_service`
    con la firma al reves y `semantic_engine_service`), y solo la de
    `task_service` descartaba a los miembros dados de baja. Queda una, con ese
    filtro: un miembro inactivo no es candidato a nada."""
    from app.models.project import ProjectMember
    members = db.query(ProjectMember).filter(
        ProjectMember.project_id == project_id,
        ProjectMember.is_active.is_(True),
    ).all()
    return [m.user_id for m in members if getattr(m, "user_id", None)]


def _filtrar_por_asignado(q, current_user, assigned_to_me: bool, assignee_id):
    """A quién se le ven las tareas.

    Empleados y subcontratistas ven **sólo las suyas**, pidan lo que pidan: el
    `assignee_id` de la petición no puede ampliar lo que uno ve, sólo acotarlo.
    """
    from app.models.user import UserRole

    if assigned_to_me or getattr(current_user, "role", None) in (
        UserRole.employee, UserRole.subcontractor,
    ):
        return q.filter(Task.assignee_id == current_user.id)
    if assignee_id:
        return q.filter(Task.assignee_id == assignee_id)
    return q


def _filtrar_por_sprint(q, db: Session, sprint_id: str):
    """Tareas de un sprint.

    Auditoría 2026-08: `Task.sprint_id` **no existe**; el enlace es la tabla
    `sprint_tasks`. Ver `task_service.get_tasks_for_sprint`.
    """
    from app.models.sprints import SprintTask

    return q.filter(Task.id.in_(
        db.query(SprintTask.task_id)
        .filter(SprintTask.sprint_id == sprint_id)
        .scalar_subquery()
    ))


def _filtrar_por_estado(q, status: str):
    """Uno o varios estados, separados por comas.

    Con un solo valor se usa igualdad y no `IN`: es la misma respuesta y el
    plan de consulta es mejor.
    """
    valores = [v.strip() for v in status.split(",") if v.strip()]
    if len(valores) == 1:
        return q.filter(Task.status == valores[0])
    if valores:
        return q.filter(Task.status.in_(valores))
    return q


def build_task_list_query(
    db: Session,
    current_user,
    *,
    assigned_to_me: bool = False,
    assignee_id: Optional[str] = None,
    project_id: Optional[str] = None,
    phase_id: Optional[str] = None,
    status: Optional[str] = None,
    priority=None,
    search: Optional[str] = None,
    overdue_only: bool = False,
    sprint_id: Optional[str] = None,
    parent_task_id: Optional[str] = None,
):
    """Consulta de tareas filtrada y acotada a la organización del usuario.

    Centraliza la lógica de filtros de los endpoints de lista, para que el
    endpoint sólo se ocupe de lo suyo: paginación y cabeceras.
    """
    q = task_query_for_user(db, current_user).options(
        joinedload(Task.assignee),
        joinedload(Task.reporter),
    )
    q = _filtrar_por_asignado(q, current_user, assigned_to_me, assignee_id)

    for valor, columna in (
        (project_id, Task.project_id),
        (phase_id, Task.phase_id),
        (parent_task_id, Task.parent_task_id),
        (priority, Task.priority),
    ):
        if valor:
            q = q.filter(columna == valor)

    if sprint_id:
        q = _filtrar_por_sprint(q, db, sprint_id)
    if status:
        q = _filtrar_por_estado(q, status)
    if search:
        q = q.filter(contiene(Task.title, search) | contiene(Task.code, search))
    if overdue_only:
        # Vencida es «pasó la fecha y sigue viva»: una tarea hecha tarde ya no
        # está vencida, está hecha.
        q = q.filter(
            Task.due_date < timeutil.today(),
            Task.status.not_in([TaskStatus.done, TaskStatus.cancelled]),
        )

    return q
