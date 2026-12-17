"""Cuerpo de `PATCH /templates/{id}`: lo que se cambia de una plantilla de proyecto.

Las listas que vienen sustituyen a las que había: una fila con `id` se actualiza, sin él se crea y la que falta se
borra. Lo que no viene (documentos, roles, dependencias) no se toca.
"""
from typing import List, Literal, Optional

from pydantic import BaseModel, Field

from app.core.topes_de_texto import TextoId, TextoLargo, largo_de_columna


class TareaDePlantilla(BaseModel):
    id: Optional[TextoId] = None
    title: str = Field(min_length=1, max_length=largo_de_columna("template_tasks.title"))
    description: Optional[TextoLargo] = None
    estimated_hours: Optional[float] = Field(None, ge=0)
    skill_required: Optional[str] = Field(None, max_length=largo_de_columna("template_tasks.skill_required"))
    role_name: Optional[str] = Field(None, max_length=largo_de_columna("template_tasks.role_name"))
    duration_days: Optional[int] = Field(None, ge=1, le=3650)


class FaseDePlantilla(BaseModel):
    id: Optional[TextoId] = None
    name: str = Field(min_length=1, max_length=largo_de_columna("template_phases.name"))
    description: Optional[TextoLargo] = None
    estimated_weeks: Optional[int] = Field(None, ge=0, le=520)
    estimated_hours: Optional[float] = Field(None, ge=0)
    tasks: List[TareaDePlantilla] = Field(default_factory=list, max_length=500)


class RiesgoDePlantilla(BaseModel):
    id: Optional[TextoId] = None
    title: str = Field(min_length=1, max_length=largo_de_columna("template_risks.title"))
    category: Optional[str] = Field(None, max_length=largo_de_columna("template_risks.category"))
    probability: Literal["very_low", "low", "medium", "high", "very_high"] = "medium"
    impact: Literal["negligible", "minor", "moderate", "major", "critical"] = "moderate"
    mitigation_plan: Optional[TextoLargo] = None


class EntregableDePlantilla(BaseModel):
    id: Optional[TextoId] = None
    name: str = Field(min_length=1, max_length=largo_de_columna("template_deliverables.name"))
    format: Optional[str] = Field(None, max_length=largo_de_columna("template_deliverables.format"))
    acceptance_criteria: Optional[TextoLargo] = None
    week_offset: Optional[int] = Field(None, ge=0, le=520)
    billing_pct: Optional[float] = Field(None, ge=0, le=100)


class PlantillaUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=largo_de_columna("project_templates.name"))
    description: Optional[TextoLargo] = None
    project_type: Optional[str] = Field(None, max_length=largo_de_columna("project_templates.project_type"))
    estimated_weeks: Optional[int] = Field(None, ge=0, le=520)
    estimated_hours: Optional[float] = Field(None, ge=0)
    phases: Optional[List[FaseDePlantilla]] = Field(None, max_length=100)
    risks: Optional[List[RiesgoDePlantilla]] = Field(None, max_length=200)
    deliverables: Optional[List[EntregableDePlantilla]] = Field(None, max_length=200)
