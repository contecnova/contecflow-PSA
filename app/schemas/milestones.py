from typing import Optional

from pydantic import BaseModel, Field
from app.core.topes_de_texto import TextoLargo, largo_de_columna
from app.schemas._dinero import Dinero
from app.schemas._fechas import FechaOpcional


class MilestoneIn(BaseModel):
    name: str = Field(..., description="Nombre del hito del proyecto", max_length=largo_de_columna("project_milestones.name"))
    description: Optional[TextoLargo] = Field(None, description="Descripción detallada del hito")
    due_date: FechaOpcional = Field(None, description="Fecha objetivo de finalización del hito")
    billing_amount: Optional[Dinero] = Field(None, description="Importe a facturar al cumplir el hito")
    billing_pct: Optional[float] = Field(None, description="Porcentaje del total a facturar al cumplir el hito")
    sort_order: int = Field(0, description="Orden de visualización del hito")
    is_go_live: bool = Field(False, description="Puesta en marcha (go-live): al completarlo se programa la PIR")


class MilestoneEdicionIn(BaseModel):
    """Lo que se edita de un hito (PATCH /milestones/{id}): completar, aprobar y facturar van por su flujo."""
    name: Optional[str] = Field(None, min_length=1, max_length=largo_de_columna("project_milestones.name"))
    description: Optional[TextoLargo] = None
    due_date: FechaOpcional = None
    billing_amount: Optional[Dinero] = Field(None, ge=0)
    billing_pct: Optional[float] = Field(None, ge=0, le=100)
    sort_order: Optional[int] = None
    is_go_live: Optional[bool] = None


class MilestoneOut(MilestoneIn):
    id: str
    project_id: str = Field(..., description="ID del proyecto al que pertenece el hito")
    is_completed: bool = Field(..., description="Indica si el hito está marcado como completado")
    completed_date: FechaOpcional = Field(None, description="Fecha en que se completó el hito")
    is_billed: bool = Field(..., description="Indica si el hito ya ha sido facturado")
    billed_at: FechaOpcional = Field(None, description="Fecha en que se facturó el hito")
    model_config = {"from_attributes": True}


class MilestoneUpdate(BaseModel):
    is_completed: Optional[bool] = Field(None, description="Actualiza el estado de completitud")
    completed_date: FechaOpcional = Field(None, description="Nueva fecha de completitud")
    is_billed: Optional[bool] = Field(None, description="Actualiza el estado de facturación")
    billed_at: FechaOpcional = Field(None, description="Nueva fecha de facturación")
    name: Optional[str] = Field(None, description="Nuevo nombre del hito", max_length=largo_de_columna("project_milestones.name"))
    due_date: FechaOpcional = Field(None, description="Nueva fecha objetivo")
    billing_amount: Optional[Dinero] = Field(None, description="Nuevo importe a facturar")


class MilestoneApprovalRequestIn(BaseModel):
    message: Optional[TextoLargo] = Field(None, description="Mensaje justificativo de la solicitud de aprobación")


class MilestoneApprovalDecisionIn(BaseModel):
    approved: bool = Field(..., description="Indica si la aprobación del hito se concede")
    rejection_reason: Optional[TextoLargo] = Field(None, description="Motivo del rechazo si no se aprueba")
