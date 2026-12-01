"""
Contecflow v18 — Modelos adicionales para:
  1. (D-03, migración 229) Los campos por proyecto viven en `custom_fields` (advanced_config.py)
  2. Workflows personalizados (estados + transiciones por proyecto)
  3. Permisos granulares por proyecto (ya en enterprise.py — solo helpers aquí)
"""
import uuid
from sqlalchemy import JSON, Column, String, Boolean, Integer, Text, DateTime, ForeignKey, Index, text
from sqlalchemy.orm import relationship, synonym
from sqlalchemy.sql import func
from app.db.base import Base


# ══════════════════════════════════════════════════════════════════════════════
# WORKFLOWS PERSONALIZADOS
# ══════════════════════════════════════════════════════════════════════════════

class WorkflowState(Base):
    """Un estado de tarea: del catálogo de la empresa o del flujo de un proyecto (D-29, migración 250).

    Un solo modelo de estados de tarea (01-12-2026, DUPLICADOS.md D-29). Antes había dos tablas:
    `custom_task_statuses` (catálogo de la empresa, Ajustes) y esta (flujo opcional de un proyecto).
    Ahora las dos son filas de esta tabla y se distinguen por un atributo:

    - **Catálogo** (`project_id` NULL): la lista de estados de tarea de la empresa (o de fábrica, con
      `organization_id` NULL, común a todas: `_tenant_filter_include_global`). `is_default` marca el
      estado con el que nace una tarea. La lee Ajustes (`settings_service/catalogos`), las listas y el tablero.
    - **Flujo de un proyecto** (`project_id` con valor): la máquina de estados opcional del proyecto, con
      sus transiciones (`workflow_transitions`: rol requerido, comentario obligatorio). `catalogo_id`
      enlaza cada estado del flujo con el estado del catálogo del que salió (`init_default_workflow`).

    `label` es sinónimo de `name` (la API del catálogo sigue usando `label`).
    """
    # Las filas de fábrica del catálogo no tienen empresa: el filtro de tenant lee
    # `org == X OR org IS NULL` (mismo criterio que tenía `custom_task_statuses`). Las filas de un
    # flujo de proyecto siempre llevan empresa y se filtran además por proyecto.
    _tenant_filter_include_global = True

    __tablename__ = "workflow_states"
    __table_args__ = (
        # Un valor activo por empresa en el catálogo (era `uq_task_status_value_active`).
        Index("uq_workflow_states_catalogo_valor", "organization_id", "value", unique=True,
              postgresql_where=text("is_active = true AND project_id IS NULL"),
              sqlite_where=text("is_active = 1 AND project_id IS NULL")),
    )

    id          = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=True, index=True)  # NULL = catálogo de fábrica
    project_id  = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=True, index=True)  # NULL = catálogo
    # Estado del catálogo del que sale este estado del flujo de un proyecto (D-29).
    catalogo_id = Column(String(36), ForeignKey("workflow_states.id", ondelete="SET NULL"), nullable=True, index=True)
    name        = Column(String(100), nullable=False)       # "En revisión QA"
    label       = synonym("name")
    # Migracion 200: texto de serie por clave de `textos_de_salida` y sus datos;
    # se pinta al leer en el idioma de quien mira (`textos_guardados`).
    texto_clave  = Column(String(120), nullable=True)
    texto_params = Column(JSON, nullable=True)
    value       = Column(String(50), nullable=False)        # "qa_review"
    color       = Column(String(20), default="#7a8aaa")     # hex color
    icon        = Column(String(10), nullable=True)         # emoji
    is_default  = Column(Boolean, default=False, nullable=False)  # catálogo: estado con el que nace una tarea
    is_initial  = Column(Boolean, default=False)            # flujo: estado de inicio
    is_final    = Column(Boolean, default=False)            # flujo: estado de cierre (cuenta como completado)
    is_active   = Column(Boolean, default=True, nullable=False)             # Soft delete
    sort_order  = Column(Integer, default=0)
    created_at  = Column(DateTime(timezone=True), server_default=func.now())

    transitions_from = relationship("WorkflowTransition", foreign_keys="WorkflowTransition.from_state_id", back_populates="from_state", cascade="all, delete-orphan")
    transitions_to   = relationship("WorkflowTransition", foreign_keys="WorkflowTransition.to_state_id",   back_populates="to_state")


class WorkflowTransition(Base):
    """Transición permitida entre dos estados de un workflow."""
    __tablename__ = "workflow_transitions"

    id              = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)  # audit #7
    project_id      = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    from_state_id   = Column(String(36), ForeignKey("workflow_states.id", ondelete="CASCADE"), nullable=False, index=True)
    to_state_id     = Column(String(36), ForeignKey("workflow_states.id", ondelete="CASCADE"), nullable=False, index=True)
    label           = Column(String(100), nullable=True)           # "Enviar a QA"
    # Migracion 200: texto de serie por clave de `textos_de_salida` y sus datos;
    # se pinta al leer en el idioma de quien mira (`textos_guardados`).
    texto_clave  = Column(String(120), nullable=True)
    texto_params = Column(JSON, nullable=True)
    required_role   = Column(String(50), nullable=True)            # solo este rol puede ejecutar
    requires_comment= Column(Boolean, default=False)               # obliga a añadir comentario
    is_active       = Column(Boolean, default=True, nullable=False)                # Soft delete
    created_at      = Column(DateTime(timezone=True), server_default=func.now())

    from_state = relationship("WorkflowState", foreign_keys=[from_state_id], back_populates="transitions_from")
    to_state   = relationship("WorkflowState", foreign_keys=[to_state_id],   back_populates="transitions_to")


# ══════════════════════════════════════════════════════════════════════════════
# CAMPOS PERSONALIZADOS POR PROYECTO: ya no hay tabla propia
# ══════════════════════════════════════════════════════════════════════════════
# D-03 (docs/propuestas/DUPLICADOS.md, 30-11-2026, migración 229): `project_custom_fields`
# y `project_custom_field_values` se fundieron en `custom_fields` (`entity = "task"` con
# `project_id`) y `custom_field_values` (`entity_id` = la tarea), con los mismos ids. Modelo:
# `app.models.advanced_config.CustomField`; servicio: `app.services.custom_fields_service`.

