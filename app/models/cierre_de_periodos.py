"""Cierre de periodos común — PENDIENTE 54 (09-12-2026, migración 289), docs/CIERRE_DE_PERIODOS.md.

Generaliza el cierre del reconocimiento de ingresos (`rev_period_closes`, que sigue siendo el de `ingresos`): un mes
cerrado de imputaciones, gastos o facturas no admite altas, cambios ni bajas venga de donde venga (guarda
`app/db/periodos_cerrados.py`). Para corregir se pide una reapertura con motivo que aprueba OTRA persona.
"""
from __future__ import annotations

import uuid

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, func

from app.db.base import Base

#: Ámbitos del cierre. `ingresos` se guarda en `rev_period_closes` (el de siempre); los demás aquí.
AMBITOS = ("imputaciones", "gastos", "facturas", "ingresos")
ESTADOS_DE_REAPERTURA = ("pendiente", "aprobada", "rechazada", "caducada")


class PeriodoCerrado(Base):
    __tablename__ = "periodos_cerrados"
    __table_args__ = (UniqueConstraint("organization_id", "ambito", "anio", "mes", name="uq_periodos_cerrados"),)

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    ambito = Column(String(20), nullable=False)
    anio = Column(Integer, nullable=False)
    mes = Column(Integer, nullable=False)
    cerrado_por_user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    notas = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class ReaperturaDePeriodo(Base):
    __tablename__ = "reaperturas_de_periodo"
    __table_args__ = (UniqueConstraint("organization_id", "codigo", name="uq_reaperturas_de_periodo_codigo"),)

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    codigo = Column(String(20), nullable=False)                    # RPE-0001
    ambito = Column(String(20), nullable=False)
    anio = Column(Integer, nullable=False)
    mes = Column(Integer, nullable=False)
    motivo = Column(Text, nullable=False)
    estado = Column(String(20), nullable=False, default="pendiente", index=True)
    pedida_por_user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    solicitud_caduca_el = Column(DateTime(timezone=True), nullable=False)
    decidida_por_user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    decidida_el = Column(DateTime(timezone=True), nullable=True)
    comentario = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
