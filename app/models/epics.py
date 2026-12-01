"""
Contecflow v19 — 5 módulos del roadmap:
  1. Wiki / Editor de documentos
  2. Épicas y Roadmap visual
  3. Búsqueda avanzada NQL
  4. Cumulative Flow Diagram
  5. @Menciones y comentarios threaded
"""
import uuid
from sqlalchemy import Index, Column, String, Boolean, Integer, Text, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.db.base import Base


# ─── 1. WIKI ──────────────────────────────────────────────────────────────────

class WikiSpace(Base):
    """Espacio wiki que agrupa páginas relacionadas (por proyecto u organizacional)."""
    __tablename__ = "wiki_spaces"
    # Unico por organizacion (revision multitenant 2026-11): antes era global y
    # una segunda empresa no podia repetir el codigo/nombre de otra.
    __table_args__ = (Index("uq_wiki_spaces_org_slug", "organization_id", "slug", unique=True),)
    id          = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)  # audit #7
    project_id  = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=True, index=True)
    name        = Column(String(200), nullable=False)
    slug        = Column(String(100), nullable=False, index=True)
    is_active   = Column(Boolean, default=True)
    description = Column(Text, nullable=True)
    is_public   = Column(Boolean, default=False)
    created_by  = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    created_at  = Column(DateTime(timezone=True), server_default=func.now())
    pages       = relationship("WikiPage", back_populates="space", cascade="all, delete-orphan")


class WikiPage(Base):
    """Página de un espacio wiki, con jerarquía padre/hijos y versionado."""
    __tablename__ = "wiki_pages"
    id           = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)  # audit #7
    space_id     = Column(String(36), ForeignKey("wiki_spaces.id", ondelete="CASCADE"), nullable=False, index=True)
    parent_id    = Column(String(36), ForeignKey("wiki_pages.id",  ondelete="SET NULL"),  nullable=True,  index=True)
    title        = Column(String(500), nullable=False)
    slug         = Column(String(200), nullable=False)
    is_active    = Column(Boolean, default=True)
    content      = Column(Text, nullable=True)       # JSON blocks
    visibility   = Column(String(20), default='team')   # team | portal | public (client-visible)
    content_text = Column(Text, nullable=True)       # texto plano para búsqueda
    is_published = Column(Boolean, default=True)
    sort_order   = Column(Integer, default=0)
    created_by   = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    updated_by   = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    created_at   = Column(DateTime(timezone=True), server_default=func.now())
    updated_at   = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    space    = relationship("WikiSpace",   back_populates="pages")
    children = relationship("WikiPage",    foreign_keys=[parent_id])
    versions = relationship("WikiVersion", back_populates="page", cascade="all, delete-orphan")
    # D-26 (01-12-2026): borrar la página por el ORM borra también sus enlaces de etiquetas, aunque la
    # base no aplique el `ON DELETE CASCADE` (SQLite sin `foreign_keys`). Sin columnas nuevas.
    etiquetas_enlaces = relationship("EtiquetaEnlace", foreign_keys="EtiquetaEnlace.wiki_page_id",
                                     cascade="all, delete-orphan")
    # D-02 (30-11-2026, migración 229): los comentarios de la página son hilos de
    # `threaded_comments` con `entity_type = "wiki_page"` (`wiki_comments` ya no existe).


class WikiVersion(Base):
    __tablename__ = "wiki_versions"
    id           = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)  # audit #7
    page_id      = Column(String(36), ForeignKey("wiki_pages.id", ondelete="CASCADE"), nullable=False, index=True)
    version_num  = Column(Integer, nullable=False, default=1)
    title        = Column(String(500), nullable=False)
    content      = Column(Text, nullable=True)
    content_text = Column(Text, nullable=True)
    change_note  = Column(String(500), nullable=True)
    created_by   = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    created_at   = Column(DateTime(timezone=True), server_default=func.now())
    page         = relationship("WikiPage", back_populates="versions")


class WikiTemplate(Base):
    __tablename__ = "wiki_templates"
    id          = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)  # audit #7
    name        = Column(String(200), nullable=False)
    description = Column(String(500), nullable=True)
    icon        = Column(String(10),  nullable=True)
    content     = Column(Text, nullable=True)   # JSON blocks de la plantilla
    is_system   = Column(Boolean, default=False)
    created_by  = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    created_at  = Column(DateTime(timezone=True), server_default=func.now())


# `WikiComment` (`wiki_comments`) ya no existe: D-02, migración 229. Sus filas están en
# `threaded_comments` (`entity_type = "wiki_page"`, `entity_id` = la página), con los mismos ids.


# ─── 2. ÉPICAS Y ROADMAP ──────────────────────────────────────────────────────

class Epic(Base):
    """Épica: agrupación de alto nivel de tareas dentro del roadmap de un proyecto."""
    __tablename__ = "epics"
    id          = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)  # audit #7
    project_id  = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    title       = Column(String(500), nullable=False)
    is_active   = Column(Boolean, default=True)
    description = Column(Text, nullable=True)
    color       = Column(String(20), default="#7c3aed")
    status      = Column(String(30), default="open")    # open, in_progress, done, cancelled
    priority    = Column(String(20), default="medium")  # low, medium, high, critical
    start_date  = Column(String(10), nullable=True)
    end_date    = Column(String(10), nullable=True)
    sort_order  = Column(Integer, default=0)
    created_by  = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    created_at  = Column(DateTime(timezone=True), server_default=func.now())
    updated_at  = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    epic_tasks  = relationship("EpicTask",       back_populates="epic", cascade="all, delete-orphan")
    dependencies= relationship("EpicDependency", foreign_keys="EpicDependency.epic_id",
                               back_populates="epic", cascade="all, delete-orphan")

    def __repr__(self) -> str:
        return f"<Epic id={self.id!r} title={self.title!r}>"


class EpicTask(Base):
    __tablename__ = "epic_tasks"
    id       = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)  # audit #7
    epic_id  = Column(String(36), ForeignKey("epics.id", ondelete="CASCADE"), nullable=False, index=True)
    task_id  = Column(String(36), ForeignKey("tasks.id",     ondelete="CASCADE"), nullable=False, index=True)
    is_active = Column(Boolean, default=True)
    epic     = relationship("Epic", back_populates="epic_tasks")


class EpicDependency(Base):
    __tablename__ = "epic_dependencies"
    id            = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)  # audit #7
    epic_id       = Column(String(36), ForeignKey("epics.id", ondelete="CASCADE"), nullable=False, index=True)
    depends_on_id = Column(String(36), ForeignKey("epics.id", ondelete="CASCADE"), nullable=False, index=True)
    is_active     = Column(Boolean, default=True)
    epic          = relationship("Epic", foreign_keys=[epic_id],       back_populates="dependencies")
    depends_on    = relationship("Epic", foreign_keys=[depends_on_id])


# ─── 3. BÚSQUEDA NQL ──────────────────────────────────────────────────────────

class SavedFilter(Base):
    __tablename__ = "saved_filters"
    id          = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)  # audit #7
    name        = Column(String(200), nullable=False)
    entity_type = Column(String(30), nullable=False, index=True)  # task, ticket, project, epic
    nql_query   = Column(Text, nullable=False, default="", server_default="")
    is_active   = Column(Boolean, default=True)
    is_shared   = Column(Boolean, default=False)
    created_by  = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    created_at  = Column(DateTime(timezone=True), server_default=func.now())
    # Rev. 173: un solo modelo de vista guardada. Un filtro NQL es una vista sin
    # disposición; las vistas de Tareas (tabla, línea temporal, calendario,
    # carga) guardan además su tipo y su configuración (columnas, agrupación,
    # orden y filtros) y, si se quiere, el proyecto al que pertenecen.
    view_type   = Column(String(20), nullable=True)   # kanban | list | table | timeline | calendar | workload
    config      = Column(Text, nullable=True)         # JSON
    project_id  = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=True, index=True)
    updated_at  = Column(DateTime(timezone=True), nullable=True, onupdate=func.now())


# ─── 4. CUMULATIVE FLOW DIAGRAM ───────────────────────────────────────────────

class TaskStateSnapshot(Base):
    __tablename__ = "task_state_snapshots"
    id         = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)  # audit #7
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    sprint_id  = Column(String(36), ForeignKey("sprints.id",  ondelete="CASCADE"), nullable=True,  index=True)
    snap_date  = Column(String(10), nullable=False, index=True)   # YYYY-MM-DD
    status     = Column(String(50), nullable=False)
    count      = Column(Integer,    default=0)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


# ─── 5. MENCIONES Y COMENTARIOS THREADED ─────────────────────────────────────

class Mention(Base):
    """Mención @usuario vinculada a una entidad (task, ticket, wiki, comment)."""
    __tablename__ = "mentions"
    id             = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)  # audit #7
    mentioned_user = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    mentioned_by   = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    entity_type    = Column(String(30), nullable=False)   # task, ticket, wiki_page, comment
    entity_id      = Column(String(36), nullable=False, index=True)
    context_text   = Column(String(500), nullable=True)
    is_read        = Column(Boolean, default=False, index=True)
    created_at     = Column(DateTime(timezone=True), server_default=func.now())

    def __repr__(self) -> str:
        return f"<Mention id={self.id!r} entity_type={self.entity_type!r}>"


class ThreadedComment(Base):
    """Comentario en hilo: LA tabla de comentarios de tareas, páginas wiki, épicas y proyectos.

    D-02 (docs/propuestas/DUPLICADOS.md, 30-11-2026, migración 229): absorbió `task_comments`
    (`entity_type = "task"`) y `wiki_comments` (`"wiki_page"`) con los mismos ids. Los tickets
    ya no van aquí: su hilo es `sd_ticket_comments` (SLA, nota interna, primera respuesta), y los
    comentarios de ticket que había se movieron allí como notas internas.
    """
    __tablename__ = "threaded_comments"
    id          = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)  # audit #7
    entity_type = Column(String(30), nullable=False, index=True)  # task, ticket
    entity_id   = Column(String(36), nullable=False, index=True)
    parent_id   = Column(String(36), ForeignKey("threaded_comments.id", ondelete="CASCADE"), nullable=True, index=True)
    content     = Column(Text, nullable=False)
    is_active   = Column(Boolean, default=True)
    is_resolved = Column(Boolean, default=False)
    created_by  = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    created_at  = Column(DateTime(timezone=True), server_default=func.now())
    updated_at  = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    # D-02 (migración 229): de dónde vino la fila si la copió la migración (`task_comments`,
    # `wiki_comments`); NULL si nació aquí. Sirve para deshacer la migración sin perder nada.
    origen      = Column(String(30), nullable=True)
    replies     = relationship("ThreadedComment", foreign_keys=[parent_id])
    author      = relationship("User", foreign_keys=[created_by], lazy="selectin")

    # Compatibilidad de lectura con la forma de `task_comments` (`TaskCommentOut`).
    @property
    def task_id(self):
        return self.entity_id if self.entity_type == "task" else None

    @property
    def author_id(self):
        return self.created_by

    @property
    def page_id(self):
        return self.entity_id if self.entity_type == "wiki_page" else None


#: Tipos de entidad de `threaded_comments` (D-02). Los tickets NO (van a `sd_ticket_comments`).
ENTIDADES_CON_HILO = ("task", "wiki_page", "epic", "project")

#: Tabla de la entidad dueña -> `entity_type` de su hilo.
_TABLA_A_ENTIDAD = {"tasks": "task", "wiki_pages": "wiki_page", "epics": "epic", "projects": "project"}


def _borrar_hilo_de_la_entidad(mapper, connection, target):  # noqa: ARG001
    """Al borrar de verdad una tarea, página wiki, épica o proyecto, su hilo se va con ella.

    `task_comments` y `wiki_comments` tenían clave ajena `ON DELETE CASCADE`; un hilo
    polimórfico no puede tenerla, así que lo hace el ORM (D-02). Lo normal es la baja lógica
    (`is_active`), que conserva el hilo; esto solo cubre el borrado físico.
    """
    entidad = _TABLA_A_ENTIDAD.get(getattr(target, "__tablename__", ""))
    if entidad and getattr(target, "id", None):
        connection.execute(
            ThreadedComment.__table__.delete().where(
                ThreadedComment.__table__.c.entity_type == entidad,
                ThreadedComment.__table__.c.entity_id == target.id,
            )
        )


def _registrar_limpieza_de_hilos() -> None:
    from sqlalchemy import event
    from sqlalchemy.orm import Mapper
    if not event.contains(Mapper, "after_delete", _borrar_hilo_de_la_entidad):
        event.listen(Mapper, "after_delete", _borrar_hilo_de_la_entidad)


_registrar_limpieza_de_hilos()
