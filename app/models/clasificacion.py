"""Catálogo de niveles de clasificación de la información por empresa — PENDIENTE 54 (09-12-2026, migración 288).

Docs: docs/seguridad/clasificacion_de_la_informacion.md. Se monta ENCIMA de la clasificación D6 del gestor
documental (`app/services/documentos/comun.CLASIFICACIONES`: publico < interno < confidencial < restringido), no la
duplica: cada nivel de la empresa tiene una `base` D6 y los efectos (IA externa, exportación, acceso restringido)
se deciden con esa base. Una fila con `clave` igual a un nivel D6 personaliza ese nivel (nombre, color, exportable,
prototipo); una clave nueva (p. ej. `prototipo`) añade un nivel propio con su base.

Lo usan los proyectos y los tickets (`projects.clasificacion`, `sd_tickets.clasificacion`), las exportaciones y la
IA externa; los documentos siguen con sus cuatro niveles D6 y toman de aquí el nombre, el color y la marca de
prototipo de su nivel. Sin filas, el catálogo es el de D6 tal cual.
"""
from __future__ import annotations

import uuid

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, func

from app.db.base import Base


class NivelDeClasificacion(Base):
    __tablename__ = "niveles_de_clasificacion"
    __table_args__ = (UniqueConstraint("organization_id", "clave", name="uq_niveles_de_clasificacion_clave"),)

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    clave = Column(String(20), nullable=False)
    nombre = Column(String(80), nullable=True)                     # vacío en un nivel D6: el texto traducido
    descripcion = Column(Text, nullable=True)
    base = Column(String(20), nullable=False)                      # nivel D6 que decide los efectos
    orden = Column(Integer, nullable=False, default=0)
    color = Column(String(20), nullable=True)                      # tono del kit (info, warning, danger...)
    exportable = Column(Boolean, nullable=False, default=True)
    prototipo = Column(Boolean, nullable=False, default=False)     # TISAX: se registra cada lectura
    activo = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
