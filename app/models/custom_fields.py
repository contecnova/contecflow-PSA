"""
Contecflow v18 — Modelos adicionales para:
  1. (D-03, migración 229) Los campos por proyecto viven en `custom_fields` (advanced_config.py)
  2. Workflows personalizados (estados + transiciones por proyecto)
  3. Permisos granulares por proyecto (ya en enterprise.py — solo helpers aquí)
"""
import uuid
from sqlalchemy import JSON, Column, String, Boolean, Integer, Text, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.db.base import Base


# ══════════════════════════════════════════════════════════════════════════════
# WORKFLOWS PERSONALIZADOS
# ══════════════════════════════════════════════════════════════════════════════

class WorkflowState(Base):
    """Un estado dentro de un workflow personalizado de proyecto."""
    __tablename__ = "workflow_states"

    id          = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)  # audit #7
    project_id  = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    name        = Column(String(100), nullable=False)       # "En revisión QA"
    # Migracion 200: texto de serie por clave de `textos_de_salida` y sus datos;
    # se pinta al leer en el idioma de quien mira (`textos_guardados`).
    texto_clave  = Column(String(120), nullable=True)
    texto_params = Column(JSON, nullable=True)
    value       = Column(String(50), nullable=False)        # "qa_review"
    color       = Column(String(20), default="#7a8aaa")     # hex color
    icon        = Column(String(10), nullable=True)         # emoji
    is_initial  = Column(Boolean, default=False)            # estado de inicio
    is_final    = Column(Boolean, default=False)            # estado de cierre (cuenta como completado)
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

