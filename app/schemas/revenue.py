"""Cuerpos de edición del reconocimiento de ingresos (ASC 606)."""
from typing import Optional

from pydantic import BaseModel, Field

from app.core.topes_de_texto import TextoLargo, largo_de_columna
from app.models.revenue import ASCMethod
from app.schemas._dinero import Dinero
from app.schemas._fechas import FechaOpcional


class ContratoDeIngresosEdicionIn(BaseModel):
    """PATCH /revenue-recognition/contracts/{id}: el proyecto no se cambia (los asientos ya cuelgan de él)."""
    name: Optional[str] = Field(None, min_length=1, max_length=largo_de_columna("rev_contracts.name"))
    contract_value: Optional[Dinero] = Field(None, ge=0)
    currency: Optional[str] = Field(None, min_length=3, max_length=largo_de_columna("rev_contracts.currency"))
    method: Optional[ASCMethod] = None
    start_date: FechaOpcional = None
    end_date: FechaOpcional = None
    duration_months: Optional[int] = Field(None, ge=1, le=1200)
    is_active: Optional[bool] = None
    notes: Optional[TextoLargo] = None
