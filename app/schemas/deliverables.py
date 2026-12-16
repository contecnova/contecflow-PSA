from typing import Optional

from pydantic import BaseModel, Field
from app.schemas._enlaces import EnlaceSeguro  # auditoría 22-11-2026: solo http(s)
from app.core.topes_de_texto import TextoCodigo, TextoLargo, largo_de_columna
from app.schemas._fechas import FechaOpcional


class DeliverableIn(BaseModel):
    name: str = Field(..., description="Nombre del entregable", max_length=largo_de_columna("deliverables.name"))
    description: Optional[TextoLargo] = Field(None, description="Descripción detallada del entregable")
    format: Optional[str] = Field(None, description="Formato del entregable (pdf, docx, código, etc.)", max_length=largo_de_columna("deliverables.format"))
    planned_date: FechaOpcional = Field(None, description="Fecha planificada de entrega")
    owner_id: Optional[str] = Field(None, description="ID del usuario responsable del entregable", max_length=largo_de_columna("deliverables.owner_id"))
    client_contact: Optional[str] = Field(None, description="Contacto del cliente que recibe/valida el entregable", max_length=largo_de_columna("deliverables.client_contact"))
    acceptance_criteria: Optional[TextoLargo] = Field(None, description="Criterios de aceptación que debe cumplir el entregable")
    milestone_id: Optional[str] = Field(None, description="ID del hito al que está asociado el entregable", max_length=largo_de_columna("deliverables.milestone_id"))
    phase_id: Optional[str] = Field(None, description="ID de la fase del proyecto a la que pertenece el entregable", max_length=largo_de_columna("deliverables.phase_id"))
    sort_order: int = Field(0, description="Orden de ordenación dentro de la lista de entregables")


class DeliverableUpdate(BaseModel):
    name: Optional[str] = Field(None, description="Nombre del entregable", max_length=largo_de_columna("deliverables.name"))
    description: Optional[TextoLargo] = Field(None, description="Descripción detallada del entregable")
    format: Optional[str] = Field(None, description="Formato del entregable (pdf, docx, código, etc.)", max_length=largo_de_columna("deliverables.format"))
    status: Optional[TextoCodigo] = Field(None, description="Estado actual del entregable (pendiente, en curso, entregado, aceptado, rechazado)")
    planned_date: FechaOpcional = Field(None, description="Fecha planificada de entrega")
    delivered_date: FechaOpcional = Field(None, description="Fecha real en la que se entregó al cliente")
    accepted_date: FechaOpcional = Field(None, description="Fecha en la que el cliente aceptó el entregable")
    owner_id: Optional[str] = Field(None, description="ID del usuario responsable del entregable", max_length=largo_de_columna("deliverables.owner_id"))
    client_contact: Optional[str] = Field(None, description="Contacto del cliente que recibe/valida el entregable", max_length=largo_de_columna("deliverables.client_contact"))
    acceptance_criteria: Optional[TextoLargo] = Field(None, description="Criterios de aceptación que debe cumplir el entregable")
    rejection_reason: Optional[TextoLargo] = Field(None, description="Motivo del rechazo si el cliente no acepta el entregable")
    document_url: EnlaceSeguro = Field(None, description="URL del documento asociado al entregable", max_length=largo_de_columna("deliverables.document_url"))
    sort_order: Optional[int] = Field(None, description="Orden de ordenación dentro de la lista de entregables")
