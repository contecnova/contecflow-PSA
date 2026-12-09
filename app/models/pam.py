"""Acceso privilegiado con elevación temporal (JIT) — PENDIENTE 54 (09-12-2026, migración 288).

Docs: docs/seguridad/elevacion_temporal.md. Nadie tiene privilegios de administración permanentes que no le
correspondan por su rol: una persona pide capacidades concretas con motivo y minutos; otra persona con
`pam.aprobar` la aprueba (SoD: quien pide no aprueba); la ventana caduca sola (`caduca_el`) y todo lo que se lee
y hace con esas capacidades queda en la cadena de auditoría con el código de la elevación.

Estados: `pendiente` (pedida) · `activa` (aprobada y dentro de la ventana) · `rechazada` · `cancelada` (la retira
quien la pidió antes de decidir) · `revocada` (la corta un aprobador antes de tiempo) · `caducada` (pasó la
ventana o la petición no se decidió a tiempo). Las capacidades se guardan por su nombre del catálogo
(`app/core/capacidades.py`), nunca roles enteros.
"""
from __future__ import annotations

import uuid

from sqlalchemy import JSON, Column, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, func

from app.db.base import Base

ESTADOS_DE_ELEVACION = ("pendiente", "activa", "rechazada", "cancelada", "revocada", "caducada")


class ElevacionDePrivilegios(Base):
    __tablename__ = "pam_elevaciones"
    __table_args__ = (UniqueConstraint("organization_id", "codigo", name="uq_pam_elevaciones_codigo"),)

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    codigo = Column(String(20), nullable=False)                    # ELV-0001: lo que se ve en pantalla
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    capacidades = Column(JSON, nullable=False)                     # nombres del catálogo de capacidades
    motivo = Column(Text, nullable=False)
    minutos = Column(Integer, nullable=False)
    estado = Column(String(20), nullable=False, default="pendiente", index=True)
    solicitud_caduca_el = Column(DateTime(timezone=True), nullable=False)
    decidida_por_user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    decidida_el = Column(DateTime(timezone=True), nullable=True)
    comentario = Column(Text, nullable=True)
    empieza_el = Column(DateTime(timezone=True), nullable=True)
    caduca_el = Column(DateTime(timezone=True), nullable=True, index=True)
    terminada_por_user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    terminada_el = Column(DateTime(timezone=True), nullable=True)
    motivo_fin = Column(Text, nullable=True)
    usos = Column(Integer, nullable=False, default=0)              # peticiones atendidas con la elevación
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
