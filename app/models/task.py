from sqlalchemy import Column, String, Float, Integer, DateTime, Enum, Text, ForeignKey, Date, Boolean, Index, UniqueConstraint, text
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import enum
import uuid
from app.db.base import Base
from app.models.fichas import Ficha


class TaskStatus(str, enum.Enum):
    backlog = "backlog"
    todo = "todo"
    in_progress = "in_progress"
    blocked = "blocked"
    in_review = "in_review"
    done = "done"
    cancelled = "cancelled"


#: Tarea terminada (hecha o cancelada); lo demas esta pendiente. Barrido 2026-11:
#: antes `("done", "cancelled")` en cada servicio, y a veces con un "closed" que
#: una tarea no puede tener.
ESTADOS_DE_TAREA_TERMINADOS = (TaskStatus.done.value, TaskStatus.cancelled.value)


class TaskPriority(str, enum.Enum):
    critical = "critical"
    high = "high"
    medium = "medium"
    low = "low"


class Task(Base):
    """Tarea de proyecto: unidad básica de trabajo asignable y trackeable."""
    __tablename__ = "tasks"
    __ficha__ = Ficha("task", "proyectos.responsables", ruta="/tasks?task={id}")  # PENDIENTE 40: ficha enlazable a documentos

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)  # audit #7
    is_active = Column(Boolean, default=True, nullable=False, server_default="1", index=True)  # audit #36 soft-delete
    code = Column(String(30), nullable=False, index=True)  # e.g. TSK-001 (unique per-tenant — ver __table_args__)

    # Hierarchy
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    phase_id = Column(String(36), ForeignKey("project_phases.id", ondelete="SET NULL"), nullable=True, index=True)
    parent_task_id = Column(String(36), ForeignKey("tasks.id", ondelete="SET NULL"), nullable=True, index=True)

    # Content
    title = Column(String(500), nullable=False)
    description = Column(Text)
    acceptance_criteria = Column(Text)
    tags = Column(String(500))

    # Assignment
    assignee_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    # Migracion 189: tarea externalizada a una empresa (outsourcing), excluyente
    # con `assignee_id`. Reglas: `app/services/proveedores/asignabilidad.py`.
    supplier_id = Column(String(36), ForeignKey("subcontractors.id", ondelete="SET NULL"), nullable=True, index=True)
    supplier_work_package_id = Column(String(36), ForeignKey("supplier_work_packages.id", ondelete="SET NULL"),
                                      nullable=True, index=True)
    reporter_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)

    # Status and priority
    status = Column(Enum(TaskStatus), default=TaskStatus.todo, nullable=False, index=True)
    priority = Column(Enum(TaskPriority), default=TaskPriority.medium, nullable=False)

    # Time tracking
    estimated_hours = Column(Float, nullable=True)
    story_points = Column(Integer, nullable=True)
    issue_type   = Column(String(50), nullable=True, index=True)  # IssueType.value v20

    # Dates
    start_date = Column(Date, nullable=True)
    due_date   = Column(Date, nullable=True)
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    # ── Planificador (rev. 173, 16-11-2026) ──────────────────────────────────
    # Avance real declarado (0-100). Es lo que usa el valor ganado: antes solo
    # contaban como ganadas las tareas terminadas.
    progress_pct = Column(Float, nullable=True)
    # Restricción de fecha: snet (no empezar antes de), mso (debe empezar el),
    # fnlt (no terminar después de), mfo (debe terminar el). Ver planificador/cpm.py.
    constraint_type = Column(String(10), nullable=True)
    constraint_date = Column(Date, nullable=True)
    # Resultado del último cálculo del camino crítico (planificador/servicio.py).
    # Se guarda para que /tasks y el Gantt lo lean sin recalcular en cada lista.
    early_start = Column(Date, nullable=True)
    early_finish = Column(Date, nullable=True)
    late_start = Column(Date, nullable=True)
    late_finish = Column(Date, nullable=True)
    total_float_days = Column(Integer, nullable=True)
    free_float_days = Column(Integer, nullable=True)
    is_critical = Column(Boolean, nullable=False, default=False, server_default="0")
    schedule_computed_at = Column(DateTime(timezone=True), nullable=True)

    # Jira sync
    jira_issue_key = Column(String(50), nullable=True, index=True)
    jira_issue_id = Column(String(50), nullable=True)
    jira_synced_at = Column(DateTime(timezone=True), nullable=True)

    # Blocker info
    blocked_reason = Column(Text, nullable=True)
    # PENDIENTE 75 (migración 313, docs/FDE.md §5): «hecho solo para este cliente» (parche por cliente, deuda de fork).
    solo_para_cliente = Column(Boolean, nullable=False, default=False, server_default="0")

    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    created_by = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    # Optimistic locking (P1-5)
    version = Column(Integer, default=1, nullable=False)

    # audit #38: unique per-tenant (no global) — preserva semántica multi-tenant.
    __table_args__ = (
        UniqueConstraint("organization_id", "code", name="uq_task_code_per_org"),
        # Migración 360 (PENDIENTE 78): cuentas de tareas por proyecto y estado.
        Index("ix_tareas_proyecto_estado", "project_id", "status",
              postgresql_include=["organization_id", "due_date"]),
        # PENDIENTE 79 (pieza 4, migración 373): las abiertas de una persona (Mi trabajo, carga, sprints) sin recorrer
        # sus terminadas de todos los años; el índice solo tiene lo abierto y no crece con el histórico.
        Index("ix_tareas_abiertas_por_persona", "assignee_id",
              postgresql_where=text("status NOT IN ('done', 'cancelled')"),
              sqlite_where=text("status NOT IN ('done', 'cancelled')")),
    )

    # Relationships
    project = relationship("Project", back_populates="tasks")
    phase = relationship("ProjectPhase", back_populates="tasks")
    assignee = relationship("User", back_populates="task_assignments", foreign_keys=[assignee_id])
    reporter = relationship("User", foreign_keys=[reporter_id])
    creator = relationship("User", foreign_keys=[created_by])
    # Migracion 189: empresa a la que se externaliza (selectin: TaskOut lee `supplier_name`).
    supplier = relationship("Subcontractor", foreign_keys=[supplier_id], lazy="selectin")
    subtasks = relationship("Task", backref="parent", remote_side=[id])
    # audit #56-57: selectin eager-loading evita N+1 cuando TaskOut serializa real_hours
    # (que itera self.imputations) en list_tasks. Un único IN-load reemplaza N queries.
    imputations = relationship("Imputation", back_populates="task", lazy="selectin")
    # audit #56-57: comments también se serializa en TaskOut → mismo patrón N+1 en listados.
    # D-02 (30-11-2026, migración 229): un solo hilo por tarea, `threaded_comments`
    # (`entity_type = "task"`). `task_comments` ya no existe; sus filas se copiaron con los
    # mismos ids. Solo lectura: se escribe con `ThreadedComment(...)`; al borrar la tarea,
    # `app.models.epics` limpia su hilo (no hay clave ajena polimórfica).
    comments = relationship(
        "ThreadedComment",
        primaryjoin="and_(foreign(ThreadedComment.entity_id) == Task.id, "
                    "ThreadedComment.entity_type == 'task', ThreadedComment.is_active == True)",
        order_by="ThreadedComment.created_at",
        viewonly=True,
        lazy="selectin",
    )

    # Fechas de la línea base vigente del proyecto. No son columnas: las pone
    # `planificador.lineas_base.anotar_linea_base` al listar (una consulta para
    # toda la página) y TaskOut las serializa.
    baseline_start = None
    baseline_end = None

    @property
    def real_hours(self):
        # PENDIENTE 60 (caso 6): los listados las traen sumadas en lote (`tasks.queries.anotar_horas_reales`,
        # solo columnas) y no cargan las imputaciones enteras de cada tarea; si no, como siempre.
        anotadas = self.__dict__.get("_horas_reales")
        return anotadas if anotadas is not None else sum(i.hours for i in self.imputations)

    @property
    def supplier_name(self):
        return self.supplier.name if self.supplier is not None else None

    @property
    def efficiency_ratio(self):
        if self.estimated_hours and self.real_hours:
            return round(self.estimated_hours / self.real_hours, 2)
        return None

    def __repr__(self):
        return f"<Task {self.code}: {self.title[:40]}>"


# `TaskComment` (`task_comments`) ya no existe: D-02, migración 229. Los comentarios de una
# tarea son `ThreadedComment` con `entity_type = "task"` (`Task.comments`).
