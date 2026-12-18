from typing import Optional, List
from pydantic import BaseModel, Field
from app.core.topes_de_texto import TextoCodigo, TextoDocumento, TextoId, TextoNombre, TextoToken, largo_de_columna

class MeetingProcessPayload(BaseModel):
    title: Optional[str] = Field(None, description="Título de la reunión", max_length=largo_de_columna("ai_meetings.title"))
    project_id: Optional[str] = Field(None, description="ID del proyecto asociado a la reunión", max_length=largo_de_columna("ai_meetings.project_id"))
    platform: str = Field("upload", description="Plataforma de origen (upload, teams, zoom, meet)", max_length=largo_de_columna("ai_meetings.platform"))
    transcript: TextoDocumento = Field(..., description="Transcripción literal de la reunión")
    participants: Optional[List[TextoNombre]] = Field(None, description="Lista de participantes identificados")
    meeting_date: Optional[TextoCodigo] = Field(None, description="Fecha de la reunión en formato ISO")
    duration_min: Optional[int] = Field(None, description="Duración de la reunión en minutos")

class ContractAnalyzePayload(BaseModel):
    project_id: Optional[str] = Field(None, description="ID del proyecto al que se asocia el contrato", max_length=largo_de_columna("ai_contracts.project_id"))
    client_name: Optional[str] = Field(None, description="Nombre del cliente contraparte", max_length=largo_de_columna("ai_contracts.client_name"))
    filename: Optional[str] = Field(None, description="Nombre del archivo original del contrato", max_length=largo_de_columna("ai_contracts.filename"))
    contract_text: TextoDocumento = Field(..., description="Texto completo del contrato a analizar")

class ContractLinkPayload(BaseModel):
    """PENDIENTE 90: contrato de la aplicación al que corresponde un análisis (`null` quita el enlace)."""
    contract: Optional[str] = Field(None, description="Contrato de la aplicación", max_length=largo_de_columna("ai_contracts.contract_id"))

class VoiceCommandPayload(BaseModel):
    transcript: TextoDocumento = Field(..., description="Transcripción del comando de voz")
    confidence: Optional[float] = Field(None, description="Nivel de confianza de la transcripción (0-1)")
    # Si False (default), el comando se interpreta pero NO se ejecuta —
    # devuelve `pending_action` para que el cliente muestre confirmación
    # humana antes de hacer write. Si True, ejecuta directamente.
    confirm: bool = Field(False, description="Si es True ejecuta la propuesta firmada (`accion_firmada`); si no, devuelve la propuesta")
    # Auditoría 22-11-2026 (A6): confirmar ejecuta EXACTAMENTE la propuesta que
    # se enseñó (`pending_action.token`), sin volver a llamar al LLM.
    accion_firmada: Optional[TextoToken] = Field(None, description="`pending_action.token` de la propuesta que se confirma")

class SmartScheduleRequest(BaseModel):
    project_id: Optional[TextoId] = Field(None, description="ID del proyecto a planificar")
    max_tasks: int = Field(20, description="Número máximo de tareas a considerar en la planificación")
