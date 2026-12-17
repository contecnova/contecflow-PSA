from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field

from app.schemas.common_enums import TaskPriority, TaskStatus
from app.schemas.users import UserPublic
from app.core.topes_de_texto import TextoDocumento, TextoId, TextoLargo, largo_de_columna
from app.schemas._fechas import FechaOpcional, MomentoOpcional


#: Restricciones de fecha del planificador (app/services/planificador/cpm.py):
#: no empezar antes de, debe empezar el, no terminar después de, debe terminar el.
RestriccionDeFecha = Literal["snet", "mso", "fnlt", "mfo"]


class TaskBase(BaseModel):
    title: str = Field(..., description="Título de la tarea", max_length=largo_de_columna("tasks.title"))
    description: Optional[TextoLargo] = Field(default=None, description="Descripción detallada de la tarea")
    project_id: str = Field(..., description="ID del proyecto al que pertenece la tarea", max_length=largo_de_columna("tasks.project_id"))
    phase_id: Optional[str] = Field(default=None, description="ID de la fase del proyecto a la que pertenece la tarea", max_length=largo_de_columna("tasks.phase_id"))
    parent_task_id: Optional[str] = Field(default=None, description="ID de la tarea padre (para subtareas)", max_length=largo_de_columna("tasks.parent_task_id"))
    assignee_id: Optional[str] = Field(default=None, description="ID del usuario asignado a la tarea", max_length=largo_de_columna("tasks.assignee_id"))
    # Migracion 189: externalizada a una empresa (excluyente con assignee_id).
    supplier_id: Optional[str] = Field(default=None, description="Empresa de outsourcing a la que se externaliza", max_length=largo_de_columna("tasks.supplier_id"))
    supplier_work_package_id: Optional[str] = Field(default=None, description="Paquete de trabajo del proveedor", max_length=largo_de_columna("tasks.supplier_work_package_id"))
    status: TaskStatus = Field(default=TaskStatus.todo, description="Estado actual de la tarea")
    priority: TaskPriority = Field(default=TaskPriority.medium, description="Prioridad de la tarea")
    estimated_hours: Optional[float] = Field(None, gt=0, description="Horas estimadas (debe ser positivo)")
    story_points: Optional[int] = Field(None, gt=0, description="Story points (debe ser positivo)")
    start_date: FechaOpcional = Field(default=None, description="Fecha de inicio planificada de la tarea")
    due_date: FechaOpcional = Field(default=None, description="Fecha límite de la tarea")
    # Auditoria 2026-11: la columna existia y ningun esquema la exponia.
    issue_type: Optional[str] = Field(default=None, description="Tipo de incidencia (catalogo /issue-types del proyecto)", max_length=largo_de_columna("tasks.issue_type"))
    # Rev. 173 (planificador)
    progress_pct: Optional[float] = Field(default=None, ge=0, le=100, description="Avance real declarado (0-100)")
    constraint_type: Optional[RestriccionDeFecha] = Field(default=None, description="snet, mso, fnlt o mfo")
    constraint_date: FechaOpcional = Field(default=None, description="Fecha de la restricción")


class TaskCreate(TaskBase):
    pass


class TaskUpdate(BaseModel):
    title: Optional[str] = Field(default=None, description="Título de la tarea", max_length=largo_de_columna("tasks.title"))
    description: Optional[TextoLargo] = Field(default=None, description="Descripción detallada de la tarea")
    phase_id: Optional[str] = Field(default=None, description="ID de la fase del proyecto a la que pertenece la tarea", max_length=largo_de_columna("tasks.phase_id"))
    assignee_id: Optional[str] = Field(default=None, description="ID del usuario asignado a la tarea", max_length=largo_de_columna("tasks.assignee_id"))
    supplier_id: Optional[str] = Field(default=None, description="Empresa de outsourcing (excluyente con assignee_id)", max_length=largo_de_columna("tasks.supplier_id"))
    supplier_work_package_id: Optional[str] = Field(default=None, description="Paquete de trabajo del proveedor", max_length=largo_de_columna("tasks.supplier_work_package_id"))
    status: Optional[TaskStatus] = Field(default=None, description="Estado actual de la tarea")
    priority: Optional[TaskPriority] = Field(default=None, description="Prioridad de la tarea")
    estimated_hours: Optional[float] = Field(None, gt=0, description="Horas estimadas (debe ser positivo)")
    # Auditoria 2026-11: la columna Task.start_date existia y el alta la aceptaba, pero
    # la edicion la descartaba en silencio.
    start_date: FechaOpcional = Field(default=None, description="Fecha de inicio planificada de la tarea")
    due_date: FechaOpcional = Field(default=None, description="Fecha límite de la tarea")
    blocked_reason: Optional[TextoLargo] = Field(default=None, description="Motivo por el cual la tarea está bloqueada")
    tags: Optional[str] = Field(default=None, description="Etiquetas asociadas a la tarea", max_length=largo_de_columna("tasks.tags"))
    issue_type: Optional[str] = Field(default=None, description="Tipo de incidencia (catalogo /issue-types del proyecto)", max_length=largo_de_columna("tasks.issue_type"))
    move_reason: Optional[str] = Field(None, max_length=500, description="Motivo del movimiento (para trazabilidad)")
    progress_pct: Optional[float] = Field(default=None, ge=0, le=100, description="Avance real declarado (0-100)")
    constraint_type: Optional[RestriccionDeFecha] = Field(default=None, description="snet, mso, fnlt o mfo")
    constraint_date: FechaOpcional = Field(default=None, description="Fecha de la restricción")


class BulkTaskUpdatePayload(BaseModel):
    task_ids: List[TextoId] = Field(..., min_length=1, max_length=200, description="Lista de IDs de tareas a actualizar")
    status: Optional[TaskStatus] = Field(default=None, description="Nuevo estado a aplicar a las tareas")
    assignee_id: Optional[str] = Field(default=None, description="Nuevo asignado a aplicar a las tareas", max_length=largo_de_columna("tasks.assignee_id"))
    priority: Optional[TaskPriority] = Field(default=None, description="Nueva prioridad a aplicar a las tareas")


class TaskCommentCreate(BaseModel):
    content: TextoDocumento = Field(..., description="Contenido del comentario")


class TaskCommentOut(BaseModel):
    id: str = Field(..., description="Identificador del comentario")
    task_id: str = Field(..., description="ID de la tarea asociada al comentario")
    author: Optional[UserPublic] = Field(default=None, description="Autor del comentario")
    content: str = Field(..., description="Contenido del comentario")
    created_at: datetime = Field(..., description="Fecha y hora de creación del comentario")

    class Config:
        from_attributes = True


class TaskOut(TaskBase):
    id: str = Field(..., description="Identificador de la tarea")
    code: str = Field(..., description="Código corto identificador de la tarea")
    assignee: Optional[UserPublic] = Field(default=None, description="Usuario asignado a la tarea")
    supplier_name: Optional[str] = Field(default=None, description="Empresa a la que está externalizada")
    reporter: Optional[UserPublic] = Field(default=None, description="Usuario que creó la tarea")
    real_hours: float = Field(default=0, description="Horas reales registradas en la tarea")
    efficiency_ratio: Optional[float] = Field(default=None, description="Ratio de eficiencia (real vs estimado)")
    jira_issue_key: Optional[str] = Field(default=None, description="Clave del issue de Jira vinculado")
    blocked_reason: Optional[str] = Field(default=None, description="Motivo por el cual la tarea está bloqueada")
    comments: List[TaskCommentOut] = Field(default=[], description="Comentarios asociados a la tarea")
    created_at: datetime = Field(..., description="Fecha y hora de creación de la tarea")
    updated_at: MomentoOpcional = Field(default=None, description="Fecha y hora de última actualización")
    # Rev. 173: lo que calcula el planificador y la línea base vigente. Antes el
    # Gantt pintaba `is_critical` y `baseline_*` pero /tasks no los mandaba.
    early_start: FechaOpcional = Field(default=None, description="Inicio temprano (CPM)")
    early_finish: FechaOpcional = Field(default=None, description="Fin temprano (CPM)")
    late_start: FechaOpcional = Field(default=None, description="Inicio tardío (CPM)")
    late_finish: FechaOpcional = Field(default=None, description="Fin tardío (CPM)")
    total_float_days: Optional[int] = Field(default=None, description="Holgura total en días laborables")
    free_float_days: Optional[int] = Field(default=None, description="Holgura libre en días laborables")
    is_critical: Optional[bool] = Field(default=False, description="En el camino crítico")
    baseline_start: FechaOpcional = Field(default=None, description="Inicio en la línea base vigente")
    baseline_end: FechaOpcional = Field(default=None, description="Fin en la línea base vigente")
    # PENDIENTE 88: dónde está la tarea, para enlazarlo en su ficha (solo en el detalle).
    project_code: Optional[str] = Field(default=None, description="Código del proyecto")
    project_name: Optional[str] = Field(default=None, description="Nombre del proyecto")
    phase_name: Optional[str] = Field(default=None, description="Fase del proyecto")
    epic_id: Optional[str] = Field(default=None, description="Épica a la que pertenece")
    epic_title: Optional[str] = Field(default=None, description="Título de la épica")
    sprint_id: Optional[str] = Field(default=None, description="Sprint más reciente que la incluye")
    sprint_name: Optional[str] = Field(default=None, description="Nombre del sprint")

    class Config:
        from_attributes = True


class TaskMovementLogOut(BaseModel):
    id: str = Field(..., description="Identificador del registro de movimiento")
    task_id: str = Field(..., description="ID de la tarea movida")
    project_id: str = Field(..., description="ID del proyecto al que pertenece la tarea")
    from_status: Optional[str] = Field(default=None, description="Estado de origen antes del movimiento")
    to_status: str = Field(..., description="Estado de destino tras el movimiento")
    reason: Optional[str] = Field(default=None, description="Motivo del movimiento")
    moved_at: datetime = Field(..., description="Fecha y hora del movimiento")
    moved_by: Optional[UserPublic] = Field(default=None, description="Usuario que realizó el movimiento")

    class Config:
        from_attributes = True
