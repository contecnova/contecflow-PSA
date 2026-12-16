from typing import List, Optional

from pydantic import BaseModel, Field
from app.core.topes_de_texto import TextoCodigo, TextoId, TextoLargo, largo_de_columna
from app.schemas._fechas import FechaOpcional


class SprintCreate(BaseModel):
    name: str = Field(..., description="Nombre del sprint", max_length=largo_de_columna("sprints.name"))
    goal: Optional[TextoLargo] = Field(default=None, description="Objetivo del sprint")
    start_date: FechaOpcional = Field(default=None, description="Fecha de inicio del sprint")
    end_date: FechaOpcional = Field(default=None, description="Fecha de fin del sprint")


class SprintUpdate(BaseModel):
    name: Optional[str] = Field(default=None, description="Nombre del sprint", max_length=largo_de_columna("sprints.name"))
    goal: Optional[TextoLargo] = Field(default=None, description="Objetivo del sprint")
    start_date: FechaOpcional = Field(default=None, description="Fecha de inicio del sprint")
    end_date: FechaOpcional = Field(default=None, description="Fecha de fin del sprint")
    status: Optional[TextoCodigo] = Field(default=None, description="Estado del sprint")
    went_well: Optional[TextoLargo] = Field(default=None, description="Aspectos positivos identificados en la retrospectiva")
    to_improve: Optional[TextoLargo] = Field(default=None, description="Aspectos a mejorar identificados en la retrospectiva")
    action_items: Optional[TextoLargo] = Field(default=None, description="Acciones acordadas en la retrospectiva")


class AddTasksToSprint(BaseModel):
    task_ids: List[TextoId] = Field(..., description="Lista de IDs de tareas a añadir al sprint")


class ReorderBacklog(BaseModel):
    task_ids: List[TextoId] = Field(..., description="Lista de IDs de tareas en el orden deseado del backlog")
