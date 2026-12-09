"""Zonas y conductos de la CMDB (IEC 62443-3-2) — PENDIENTE 54 (09-12-2026, migración 289), docs/CMDB_ZONAS_Y_CONDUCTOS.md.

Una **zona** agrupa elementos de la CMDB con los mismos requisitos de seguridad; cada CI pertenece a una sola
(`sd_configuration_items.zona_id`). Un **conducto** une dos zonas (canal de comunicación con sus protocolos). Las dos
llevan su nivel de seguridad **objetivo** (SL-T) y **alcanzado** (SL-A) por requisito fundamental de la 62443-3-3
(FR1 IAC … FR7 RA), de 0 a 4; la diferencia es la brecha que guía las medidas.
"""
from __future__ import annotations

import uuid

from sqlalchemy import JSON, Boolean, Column, DateTime, ForeignKey, String, Text, UniqueConstraint, func

from app.db.base import Base
from app.models.fichas import Ficha

#: Requisitos fundamentales de IEC 62443-3-3 (identificadores del estándar; el nombre lo traduce la pantalla).
REQUISITOS_FUNDAMENTALES = ("iac", "uc", "si", "dc", "rdf", "tre", "ra")


class ZonaDeSeguridad(Base):
    __tablename__ = "cmdb_zonas"
    __ficha__ = Ficha("cmdb_zona", "cmdb.zonas")
    __table_args__ = (UniqueConstraint("organization_id", "code", name="uq_cmdb_zonas_code"),)

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    code = Column(String(30), nullable=False)
    name = Column(String(255), nullable=False)
    descripcion = Column(Text, nullable=True)
    sl_objetivo = Column(JSON, nullable=False)        # {fr: 0-4}
    sl_alcanzado = Column(JSON, nullable=False)       # {fr: 0-4}
    responsable_user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class ConductoDeSeguridad(Base):
    __tablename__ = "cmdb_conductos"
    __ficha__ = Ficha("cmdb_conducto", "cmdb.zonas")
    __table_args__ = (UniqueConstraint("organization_id", "code", name="uq_cmdb_conductos_code"),)

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    code = Column(String(30), nullable=False)
    name = Column(String(255), nullable=False)
    descripcion = Column(Text, nullable=True)
    zona_origen_id = Column(String(36), ForeignKey("cmdb_zonas.id", ondelete="CASCADE"), nullable=False, index=True)
    zona_destino_id = Column(String(36), ForeignKey("cmdb_zonas.id", ondelete="CASCADE"), nullable=False, index=True)
    protocolos = Column(String(255), nullable=True)   # «HTTPS/443, OPC UA/4840»
    cifrado = Column(Boolean, nullable=False, default=False)
    sl_objetivo = Column(JSON, nullable=False)
    sl_alcanzado = Column(JSON, nullable=False)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
