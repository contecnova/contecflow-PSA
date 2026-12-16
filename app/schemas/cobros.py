"""Entrada de cobros y pagos (PENDIENTE 74, docs/FACTURACION_COBROS.md)."""
from __future__ import annotations

from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, Field
from app.schemas._fechas import FechaOpcional


class CobroIn(BaseModel):
    """Un cobro o pago: importe exacto (> 0, hasta lo pendiente), fecha (hoy si no se da), medio y referencia."""
    importe: Decimal = Field(..., gt=0, max_digits=18, decimal_places=2)
    fecha: FechaOpcional = None
    medio: str = Field("transferencia", max_length=20)
    referencia: Optional[str] = Field(None, max_length=120)
    nota: Optional[str] = Field(None, max_length=500)


class ConciliacionIn(BaseModel):
    conciliado: bool = True
