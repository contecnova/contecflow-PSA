from sqlalchemy import Index, Column, String, Float, Integer, DateTime, Enum, Text, ForeignKey, Boolean, Date, event, select
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import enum
import uuid
from app.db.base import Base
from app.models.money import Money, Rate
from app.core.config import settings
from app.models.fichas import Ficha



#: `billing_type` de los proyectos con cuota mensual (ronda 2 auditoria 2026-11-22:
#: antes la cadena escrita en `trabajos_de_fondo`).
FACTURACION_RETAINER = "recurring_retainer"
#: `billing_type` de los proyectos con un importe cerrado: su ingreso sale del contrato, no de las horas (PENDIENTE 173).
FACTURACION_PRECIO_CERRADO = "fixed_price"

class ProjectType(str, enum.Enum):
    development = "development"
    maintenance = "maintenance"
    rd = "rd"
    internal = "internal"
    consulting = "consulting"


class ProjectStatus(str, enum.Enum):
    planning   = "planning"
    active     = "active"
    on_hold    = "on_hold"
    paused     = "paused"
    completed  = "completed"
    closed     = "closed"
    cancelled  = "cancelled"
    archived   = "archived"


#: Estados en los que un proyecto ya no cuenta como «en riesgo» ni «sobre presupuesto» (PENDIENTE 109), ni se factura.
TERMINADOS = (ProjectStatus.completed, ProjectStatus.closed, ProjectStatus.cancelled, ProjectStatus.archived)


class ProjectRisk(str, enum.Enum):
    low = "low"
    medium = "medium"
    high = "high"
    critical = "critical"


class Project(Base):
    """Proyecto: entidad principal de planificación. Agrupa fases,
    tareas, miembros, imputaciones y presupuesto. Soporta multi-tenancy
    por organización y diferentes modos de facturación."""
    __tablename__ = "projects"
    __ficha__ = Ficha("project", "proyectos.responsables", ruta="/projects/{id}")  # PENDIENTE 40: ficha enlazable a documentos
    # Unico por organizacion (revision multitenant 2026-11): antes era global y
    # una segunda empresa no podia repetir el codigo/nombre de otra.
    __table_args__ = (Index("uq_projects_org_code", "organization_id", "code", unique=True),)

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))

    # Multi-tenancy: row-level org isolation
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="SET NULL"), nullable=False, index=True)
    is_active = Column(Boolean, default=True, nullable=False, server_default="1", index=True)  # audit #36 soft-delete

    code = Column(String(20), nullable=False, index=True)  # e.g. PRJ-001
    name = Column(String(255), nullable=False)
    description = Column(Text)
    # PENDIENTE 54 (migración 288): nivel del catálogo de clasificación de la empresa (`niveles_de_clasificacion`;
    # vacío: el de la empresa por defecto). Decide la marca, la exportación y la IA externa.
    clasificacion = Column(String(20), nullable=True)

    # Classification
    project_type = Column(String(50), nullable=False, index=True)  # clave de `custom_project_types` (19-11-2026)
    status = Column(Enum(ProjectStatus), default=ProjectStatus.planning, nullable=False, index=True)
    risk_level = Column(Enum(ProjectRisk), default=ProjectRisk.low)

    # Client / billing
    client_name = Column(String(255))          # Nombre libre (fallback si no hay client_id)
    client_id   = Column(String(36), ForeignKey("clients.id", ondelete="SET NULL"), nullable=True, index=True)
    department = Column(String(100), nullable=True)  # Internal department
    # Sin decirlo al crear: facturable si tiene cliente externo (`_facturable_por_defecto`, al final del fichero).
    is_billable = Column(Boolean, default=False)
    billing_rate = Column(Rate, nullable=True) # €/hour billed to client
    contract_amount = Column(Money, nullable=True)  # Total contract value €
    billing_type = Column(String(20), default="time_material")  # time_material | fixed_price | hourly_bag | recurring_retainer
    # Recurring retainer fields (only used when billing_type = recurring_retainer)
    retainer_amount = Column(Money, nullable=True)   # Fixed €/month invoiced automatically
    retainer_day    = Column(Integer, nullable=True) # Day of month to generate invoice (1-28)

    # Budget
    budget_hours = Column(Float, nullable=True)
    budget_amount = Column(Money, nullable=True)  # € total budget
    currency = Column(String(3), default=settings.DEFAULT_CURRENCY)

    # Dates
    start_date = Column(Date, nullable=True)
    end_date_planned = Column(Date, nullable=True)
    end_date_real = Column(Date, nullable=True)

    # People
    pm_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)

    # Jira integration
    jira_project_key = Column(String(50), nullable=True)
    jira_board_id = Column(Integer, nullable=True)

    # Tags for filtering
    tags = Column(String(500), nullable=True)  # comma-separated

    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    created_by = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    # Optimistic locking (P1-5): incremented on every PATCH
    version = Column(Integer, default=1, nullable=False)

    # Relationships
    organization    = relationship("Organization", foreign_keys=[organization_id])  # unidireccional: nadie navega la inversa (PENDIENTE 55)
    project_manager = relationship("User", back_populates="managed_projects", foreign_keys=[pm_id])
    client          = relationship("Client", back_populates="projects", foreign_keys=[client_id])
    # audit #56-57: phases iterado SIEMPRE en serializers (advanced_config_service, billing_reports_service)
    # → selectin evita N+1 al listar templates/proyectos con sus fases.
    phases = relationship("ProjectPhase", back_populates="project", cascade="all, delete-orphan", order_by="ProjectPhase.order", lazy="selectin")
    tasks   = relationship("Task",          back_populates="project")
    members = relationship("ProjectMember", back_populates="project", cascade="all, delete-orphan")
    # NOTE: imputations se accede vía SQL aggregation (ver total_hours_spent doc); NO selectin (puede ser miles de filas).
    imputations = relationship("Imputation", back_populates="project")

    @property
    def total_hours_spent(self):
        # Returns None intentionally — compute via SQL aggregation in the API
        # (see _enrich_project() in projects.py).  Accessing self.imputations
        # here would trigger an N+1 lazy-load for every Project in a list.
        return None

    @property
    def total_cost_spent(self):
        # Returns None intentionally — see total_hours_spent above.
        return None

    def __repr__(self):
        return f"<Project {self.code}: {self.name}>"


class ProjectPhase(Base):
    """Fase dentro de un proyecto. Permite dividir el trabajo en bloques
    cronológicos con su propio presupuesto de horas y rango de fechas."""
    __tablename__ = "project_phases"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)  # audit #7
    is_active = Column(Boolean, default=True, nullable=False, server_default="1", index=True)  # audit #36 soft-delete
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(255), nullable=False)
    description = Column(Text)
    order = Column(Integer, default=0)

    budget_hours = Column(Float, nullable=True)
    start_date = Column(Date, nullable=True)
    end_date = Column(Date, nullable=True)

    status = Column(Enum(ProjectStatus), default=ProjectStatus.planning)

    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    project = relationship("Project", back_populates="phases")
    # PENDIENTE 60 (09-12-2026, caso 6): sin `selectin`. Ningún serializador lee `fase.tasks` (el
    # `sum(len(p.tasks) ...)` que lo justificaba es de las plantillas, `TemplatePhase.tasks`), y con él
    # leer un proyecto cargaba en cascada todas sus tareas con sus imputaciones y comentarios: el listado
    # de 40 proyectos traía 36 227 objetos para no usarlos (medido en `docs/propuestas/RENDIMIENTO.md`).
    tasks = relationship("Task", back_populates="phase")

    def __repr__(self):
        return f"<Phase {self.name} (project={self.project_id})>"


class ProjectMemberRole(str, enum.Enum):
    lead       = "lead"        # Tech lead / responsable técnico
    developer  = "developer"   # Desarrollador
    designer   = "designer"    # Diseñador UX/UI
    qa         = "qa"          # QA / tester
    analyst    = "analyst"     # Analista funcional
    devops     = "devops"      # DevOps / infraestructura
    stakeholder= "stakeholder" # Stakeholder / interesado
    other      = "other"       # Otro


class ProjectMember(Base):
    """Miembros explícitos asignados a un proyecto."""
    __tablename__ = "project_members"

    id         = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)  # audit #7
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id    = Column(String(36), ForeignKey("users.id",    ondelete="CASCADE"), nullable=False, index=True)
    is_active  = Column(Boolean, default=True)
    role       = Column(Enum(ProjectMemberRole), default=ProjectMemberRole.developer)
    allocation_pct = Column(Integer, default=100)   # % de dedicación 1-100
    start_date = Column(Date, nullable=True)
    end_date   = Column(Date, nullable=True)
    notes      = Column(String(500), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    project = relationship("Project", back_populates="members")
    user    = relationship("User")  # unidireccional: nadie navega la inversa (PENDIENTE 55)


def _facturable_por_defecto(_mapper, conexion, proyecto) -> None:
    """Quién decide si un proyecto nuevo es facturable cuando nadie lo dice (decisión del usuario, 16-12-2026).

    Lo es si tiene un cliente externo o un retainer recurrente; un departamento o una filial (cliente interno) no se
    factura. Va en el modelo porque un proyecto nace por muchas vías (formulario, oportunidad, demanda, cartera,
    plantilla, importación) y antes solo algunas lo marcaban: sus horas no llegaban ni a la factura ni al margen.
    """
    if proyecto.is_billable is not None:
        return
    proyecto.is_billable = proyecto.billing_type == FACTURACION_RETAINER
    if proyecto.client_id and not proyecto.is_billable:
        # import tardío: ciclo con app.models.clients
        from app.models.clients import Client
        tipo = conexion.execute(select(Client.kind).where(Client.id == proyecto.client_id)).scalar()
        proyecto.is_billable = tipo is not None and tipo != "interno"


event.listen(Project, "before_insert", _facturable_por_defecto)
