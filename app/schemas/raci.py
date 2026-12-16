from typing import Optional, List, Literal
from datetime import date
from pydantic import BaseModel, Field
from app.core.topes_de_texto import TextoCodigo, TextoLargo, largo_de_columna
from app.schemas._fechas import FechaOpcional

class RACIEntryIn(BaseModel):
    item_type: str = Field(..., description="Tipo de elemento RACI (task, milestone, deliverable, etc.)", max_length=largo_de_columna("raci_entries.item_type"))
    item_label: str = Field(..., description="Etiqueta visible del elemento RACI", max_length=largo_de_columna("raci_entries.item_label"))
    item_id: Optional[str] = Field(None, description="ID del elemento vinculado si existe", max_length=largo_de_columna("raci_entries.item_id"))
    user_id: str = Field(..., description="ID del usuario asignado al rol", max_length=largo_de_columna("raci_entries.user_id"))
    role: Literal["R", "A", "C", "I"] = Field(..., description="Rol RACI: R (Responsible), A (Accountable), C (Consulted), I (Informed)")

class RACIBatchIn(BaseModel):
    entries: List[RACIEntryIn] = Field(..., description="Lista de entradas RACI a crear o actualizar en lote")

class RetroNotesIn(BaseModel):
    manual_notes: Optional[TextoLargo] = Field(None, description="Notas manuales de la retrospectiva")
    action_items: Optional[List[dict]] = Field(None, description="Acciones derivadas con texto y responsable")

class ChangelogEntryIn(BaseModel):
    version_tag: Optional[str] = Field(None, description="Etiqueta de versión asociada a la entrada", max_length=largo_de_columna("project_changelog_entries.version_tag"))
    entry_date: date = Field(..., description="Fecha de la entrada en el changelog")
    entry_type: TextoCodigo = Field("feature", description="Tipo de entrada (feature, bugfix, improvement, milestone, breaking)")
    title: str = Field(..., description="Título de la entrada del changelog", max_length=largo_de_columna("project_changelog_entries.title"))
    description: Optional[TextoLargo] = Field(None, description="Descripción detallada del cambio")

class ChangelogEntryPatch(BaseModel):
    version_tag: Optional[str] = Field(None, description="Nueva etiqueta de versión", max_length=largo_de_columna("project_changelog_entries.version_tag"))
    entry_date: FechaOpcional = Field(None, description="Nueva fecha de la entrada")
    entry_type: Optional[TextoCodigo] = Field(None, description="Nuevo tipo de entrada")
    title: Optional[str] = Field(None, description="Nuevo título de la entrada", max_length=largo_de_columna("project_changelog_entries.title"))
    description: Optional[TextoLargo] = Field(None, description="Nueva descripción del cambio")

class UATCaseIn(BaseModel):
    title: str = Field(..., description="Título del caso de prueba UAT", max_length=largo_de_columna("uat_cases.title"))
    description: Optional[TextoLargo] = Field(None, description="Descripción del caso de prueba")
    expected_result: Optional[TextoLargo] = Field(None, description="Resultado esperado del caso")
    actual_result: Optional[TextoLargo] = Field(None, description="Resultado obtenido al ejecutar el caso")
    status: Optional[TextoCodigo] = Field("pending", description="Estado del caso (pending, passed, failed, blocked)")
    priority: Optional[str] = Field("medium", description="Prioridad del caso (low, medium, high, critical)", max_length=largo_de_columna("uat_cases.priority"))
    task_id: Optional[str] = Field(None, description="ID de la tarea relacionada", max_length=largo_de_columna("uat_cases.task_id"))
    assigned_to_id: Optional[str] = Field(None, description="ID del usuario asignado al caso", max_length=largo_de_columna("uat_cases.assigned_to_id"))
    notes: Optional[TextoLargo] = Field(None, description="Notas adicionales del caso")
