from typing import Optional

from pydantic import BaseModel, Field
from app.core.topes_de_texto import TextoCodigo, TextoLargo, largo_de_columna
from app.schemas._dinero import Dinero
from app.schemas._fechas import FechaOpcional


class RiskIn(BaseModel):
    title: str = Field(..., description="Título del riesgo identificado", max_length=largo_de_columna("risks.title"))
    description: Optional[TextoLargo] = Field(None, description="Descripción detallada del riesgo")
    category: Optional[str] = Field(None, description="Categoría del riesgo (técnico, financiero, etc.)", max_length=largo_de_columna("risks.category"))
    probability: TextoCodigo = Field(..., description="Probabilidad cualitativa (low, medium, high, very_high)")
    impact: TextoCodigo = Field(..., description="Impacto cualitativo (low, medium, high, critical)")
    status: TextoCodigo = Field("identified", description="Estado del riesgo (identified, analyzing, mitigated, closed)")
    mitigation_plan: Optional[TextoLargo] = Field(None, description="Plan de mitigación del riesgo")
    contingency_plan: Optional[TextoLargo] = Field(None, description="Plan de contingencia si el riesgo se materializa")
    response_type: Optional[str] = Field(None, description="Tipo de respuesta (avoid, transfer, mitigate, accept)", max_length=largo_de_columna("risks.response_type"))
    owner_id: Optional[str] = Field(None, description="ID del propietario del riesgo", max_length=largo_de_columna("risks.owner_id"))
    review_date: FechaOpcional = Field(None, description="Fecha de próxima revisión del riesgo")
    cost_impact_min: Optional[Dinero] = Field(None, description="Impacto económico mínimo estimado")
    cost_impact_max: Optional[Dinero] = Field(None, description="Impacto económico máximo estimado")
    schedule_impact_days: Optional[int] = Field(None, description="Impacto en días sobre el cronograma")
    notes: Optional[TextoLargo] = Field(None, description="Notas internas adicionales")


class RiskUpdate(RiskIn):
    title: Optional[str] = Field(None, description="Nuevo título del riesgo", max_length=largo_de_columna("risks.title"))
    probability: Optional[TextoCodigo] = Field(None, description="Nueva probabilidad cualitativa")
    impact: Optional[TextoCodigo] = Field(None, description="Nuevo impacto cualitativo")
    closed_date: FechaOpcional = Field(None, description="Fecha de cierre del riesgo")
