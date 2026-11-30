"""Acceso del superadmin a los datos de una empresa (30-11-2026, migración 220).

Docs: docs/seguridad/multitenant.md §5.1 (decisiones B2 y A3 del 29-11-2026, hechas).

- `accesos_de_superadmin`: la «empresa elegida» de una sesión de superadmin. Para ver o
  tocar datos de empresa, el superadmin elige una (motivo obligatorio, caducidad) y su
  sesión queda en estado `empresa` (filtro del ORM, sellado, guarda de escrituras y RLS),
  con su propia identidad. Va atada a la sesión (`session_key` = claim `sid`), no al
  token: sobrevive a la rotación del refresco y muere al cerrar sesión o caducar.
- `lecturas_de_superadmin`: el acumulador del registro agregado de lecturas. Una fila por
  (empresa, superadmin, grupo de ruta, franja) con el recuento; al cerrar la franja se
  vuelca UNA entrada `SUPERADMIN_READ` en la auditoría de la empresa leída y la fila se
  borra (no es un registro: es el contador de la franja en curso).

Las dos con `organization_id` NOT NULL (filtro, RLS) y únicos encabezados por la empresa.
"""
from __future__ import annotations

import uuid

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, UniqueConstraint, func

from app.db.base import Base


def _uuid() -> str:
    return str(uuid.uuid4())


#: Por qué se cerró un acceso.
CIERRES = ("salida", "cambio", "caducado", "revocado")


class AccesoDeSuperadmin(Base):
    __tablename__ = "accesos_de_superadmin"

    id = Column(String(36), primary_key=True, default=_uuid)
    #: La empresa elegida: el acceso es suyo (lo ve su auditoría y lo filtra RLS).
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    #: El superadmin (SET NULL: el rastro sobrevive a la baja de la cuenta; queda `user_name`).
    user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    user_name = Column(String(255), nullable=True)
    #: Clave estable de la sesión (claim `sid`, `user_sessions.session_key`).
    session_key = Column(String(64), nullable=False, index=True)
    motivo = Column(String(500), nullable=False)
    minutos = Column(Integer, nullable=False)
    ip_address = Column(String(45), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False, index=True)
    closed_at = Column(DateTime(timezone=True), nullable=True, index=True)
    #: `salida`, `cambio`, `caducado` o `revocado` (CIERRES).
    cierre = Column(String(20), nullable=True)


class LecturaDeSuperadmin(Base):
    __tablename__ = "lecturas_de_superadmin"
    __table_args__ = (
        UniqueConstraint("organization_id", "user_id", "grupo", "franja_inicio", name="uq_lectura_de_superadmin_franja"),
    )

    id = Column(String(36), primary_key=True, default=_uuid)
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    user_name = Column(String(255), nullable=True)
    #: Acceso con el que se leyó (el último de la franja).
    acceso_id = Column(String(36), nullable=True)
    #: Grupo de ruta o tipo de dato («projects», «sd/tickets»...).
    grupo = Column(String(120), nullable=False)
    franja_inicio = Column(DateTime(timezone=True), nullable=False, index=True)
    franja_minutos = Column(Integer, nullable=False)
    recuento = Column(Integer, nullable=False, default=0)
    primera = Column(DateTime(timezone=True), nullable=True)
    ultima = Column(DateTime(timezone=True), nullable=True)
