from datetime import datetime
from app.schemas._enlaces import UrlHttpOpcional
from typing import List, Optional
from pydantic import BaseModel, Field
from app.core.topes_de_texto import TextoCodigo, TextoEmail, TextoLargo, TextoNombre, largo_de_columna

class CalendarEventCreate(BaseModel):
    subject: TextoNombre = Field(..., description="Asunto del evento de calendario")
    start_dt: datetime = Field(..., description="Fecha y hora de inicio del evento")
    end_dt: datetime = Field(..., description="Fecha y hora de fin del evento")
    body: Optional[TextoLargo] = Field(None, description="Cuerpo o descripción del evento")
    location: Optional[str] = Field(None, description="Ubicación física o virtual del evento", max_length=largo_de_columna("calendar_events.location"))
    attendees: List[TextoNombre] = Field([], description="Lista de emails (UPN) de los asistentes")
    user_upn: TextoEmail = Field(..., description="UPN del usuario propietario del calendario")

class TeamsNotification(BaseModel):
    title: TextoNombre = Field(..., description="Título de la notificación en Teams")
    text: TextoLargo = Field(..., description="Texto de la notificación")
    color: TextoCodigo = Field("0078D4", description="Color de la tarjeta en formato hexadecimal")
    webhook_url: UrlHttpOpcional = Field(None, description="URL del webhook de Teams destino")

class MilestoneSyncRequest(BaseModel):
    user_upn: TextoEmail = Field(..., description="UPN del usuario al que sincronizar los hitos")
    days_ahead: int = Field(30, description="Días hacia adelante a considerar para la sincronización")
