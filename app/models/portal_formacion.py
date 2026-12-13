"""Formación del portal: asignaciones y reglas (PENDIENTE 76, bloque 7; migración 340; docs/portal/FORMACION_DEL_PORTAL.md).

Reutiliza el catálogo de siempre (`training_courses`, `training_enrollments`, `user_certifications`, ampliados con el
destinatario «usuario del portal»). Aquí solo lo nuevo:

- `portal_formacion_asignaciones`: qué curso va a quién, en 4 niveles (`todos` los clientes, un `cliente`, un `rol`
  o grupo del cliente —su papel en `portal_papeles`—, una `persona`), recomendada u obligatoria, con plazo. Cada
  asignación se materializa en inscripciones (`training_enrollments.client_user_id`), también para quien entre luego.
- `portal_formacion_reglas`: asignaciones automáticas por evento (`alta_usuario`: ruta de bienvenida; `alerta`:
  curso asociado a una alerta de un tipo; `despliegue`: formación de uso al crear un despliegue del FDE).
"""
from __future__ import annotations

import uuid

from sqlalchemy import Boolean, Column, Date, DateTime, ForeignKey, Integer, String, func

from app.db.base import Base

NIVELES_DE_ASIGNACION = ("todos", "cliente", "rol", "persona")
ORIGENES_DE_ASIGNACION = ("manual", "alta_usuario", "alerta", "despliegue", "peticion")
EVENTOS_DE_REGLA = ("alta_usuario", "alerta", "despliegue")


def _id():
    return Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))


def _org():
    return Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)


class AsignacionDeFormacion(Base):
    """Un curso asignado a todos, a un cliente, a un papel de un cliente (o de todos) o a una persona."""
    __tablename__ = "portal_formacion_asignaciones"

    id = _id()
    organization_id = _org()
    course_id = Column(String(36), ForeignKey("training_courses.id", ondelete="CASCADE"), nullable=False, index=True)
    nivel = Column(String(10), nullable=False, index=True)
    client_id = Column(String(36), ForeignKey("clients.id", ondelete="CASCADE"), nullable=True, index=True)
    papel = Column(String(40), nullable=True)
    client_user_id = Column(String(36), ForeignKey("client_users.id", ondelete="CASCADE"), nullable=True, index=True)
    obligatoria = Column(Boolean, nullable=False, default=False)
    plazo_dias = Column(Integer, nullable=True)        # desde que se le asigna a cada persona
    plazo = Column(Date, nullable=True)                # o una fecha fija
    origen = Column(String(12), nullable=False, default="manual")
    regla_id = Column(String(36), ForeignKey("portal_formacion_reglas.id", ondelete="SET NULL"), nullable=True)
    alerta_id = Column(String(36), ForeignKey("portal_alertas.id", ondelete="SET NULL"), nullable=True)
    activa = Column(Boolean, nullable=False, default=True, index=True)
    creado_por = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=True)


class ReglaDeFormacion(Base):
    """Asignación automática: al dar de alta un usuario, al publicar una alerta de un tipo o al crear un despliegue."""
    __tablename__ = "portal_formacion_reglas"

    id = _id()
    organization_id = _org()
    evento = Column(String(15), nullable=False, index=True)
    course_id = Column(String(36), ForeignKey("training_courses.id", ondelete="CASCADE"), nullable=False, index=True)
    tipo_alerta = Column(String(20), nullable=True)     # evento `alerta`: solo las de este tipo (vacío: todas)
    obligatoria = Column(Boolean, nullable=False, default=True)
    plazo_dias = Column(Integer, nullable=True)
    activa = Column(Boolean, nullable=False, default=True, index=True)
    creado_por = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
