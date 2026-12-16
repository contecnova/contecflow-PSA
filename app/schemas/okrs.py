from typing import Optional

from pydantic import BaseModel, Field
from app.core.topes_de_texto import TextoCodigo, TextoLargo, largo_de_columna
from app.schemas._fechas import FechaOpcional


class ObjectiveIn(BaseModel):
    title: str = Field(..., description="Título del objetivo OKR", max_length=largo_de_columna("okr_objectives.title"))
    description: Optional[TextoLargo] = Field(None, description="Descripción detallada del objetivo")
    owner_id: Optional[str] = Field(None, description="ID del usuario responsable del objetivo", max_length=largo_de_columna("okr_objectives.owner_id"))
    team_id: Optional[str] = Field(None, description="ID del equipo asociado", max_length=largo_de_columna("okr_objectives.team_id"))
    project_id: Optional[str] = Field(None, description="ID del proyecto asociado", max_length=largo_de_columna("okr_objectives.project_id"))
    period: TextoCodigo = Field("Q1", description="Periodo del OKR (Q1, Q2, Q3, Q4, H1, H2, year)")
    year: int = Field(2025, description="Año al que pertenece el objetivo")
    status: TextoCodigo = Field("draft", description="Estado del objetivo (draft, active, achieved, missed)")


class KeyResultIn(BaseModel):
    objective_id: str = Field(..., description="ID del objetivo al que pertenece el key result", max_length=largo_de_columna("okr_key_results.objective_id"))
    title: str = Field(..., description="Título del key result", max_length=largo_de_columna("okr_key_results.title"))
    kr_type: TextoCodigo = Field("percentage", description="Tipo de KR (percentage, number, currency, boolean)")
    target_value: float = Field(100, description="Valor objetivo a alcanzar")
    current_value: float = Field(0, description="Valor actual del key result")
    unit: Optional[str] = Field(None, description="Unidad de medida del KR", max_length=largo_de_columna("okr_key_results.unit"))
    owner_id: Optional[str] = Field(None, description="ID del responsable del KR", max_length=largo_de_columna("okr_key_results.owner_id"))
    due_date: FechaOpcional = Field(None, description="Fecha límite del KR")
    notes: Optional[TextoLargo] = Field(None, description="Notas adicionales del KR")


class ObjectiveUpdate(BaseModel):
    title: Optional[str] = Field(None, description="Nuevo título del objetivo", max_length=largo_de_columna("okr_objectives.title"))
    description: Optional[TextoLargo] = Field(None, description="Nueva descripción del objetivo")
    owner_id: Optional[str] = Field(None, description="Nuevo responsable del objetivo", max_length=largo_de_columna("okr_objectives.owner_id"))
    team_id: Optional[str] = Field(None, description="Nuevo equipo asociado", max_length=largo_de_columna("okr_objectives.team_id"))
    project_id: Optional[str] = Field(None, description="Nuevo proyecto asociado", max_length=largo_de_columna("okr_objectives.project_id"))
    period: Optional[TextoCodigo] = Field(None, description="Nuevo periodo del OKR")
    year: Optional[int] = Field(None, description="Nuevo año del OKR")
    status: Optional[TextoCodigo] = Field(None, description="Nuevo estado del objetivo")


class KeyResultUpdate(BaseModel):
    title: Optional[str] = Field(None, description="Nuevo título del KR", max_length=largo_de_columna("okr_key_results.title"))
    kr_type: Optional[TextoCodigo] = Field(None, description="Nuevo tipo de KR")
    target_value: Optional[float] = Field(None, description="Nuevo valor objetivo")
    current_value: Optional[float] = Field(None, description="Nuevo valor actual")
    unit: Optional[str] = Field(None, description="Nueva unidad de medida", max_length=largo_de_columna("okr_key_results.unit"))
    owner_id: Optional[str] = Field(None, description="Nuevo responsable del KR", max_length=largo_de_columna("okr_key_results.owner_id"))
    due_date: FechaOpcional = Field(None, description="Nueva fecha límite")
    notes: Optional[TextoLargo] = Field(None, description="Nuevas notas")


class OKRCheckinIn(BaseModel):
    value: float = Field(..., description="Valor reportado en el checkin")
    note: Optional[str] = Field(None, description="Nota explicativa del checkin", max_length=largo_de_columna("okr_checkins.note"))
