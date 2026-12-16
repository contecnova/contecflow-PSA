from app.models.resources import SkillCategory
from typing import List, Optional

from pydantic import BaseModel, Field
from app.core.topes_de_texto import TextoCodigo, largo_de_columna
from app.schemas._fechas import FechaOpcional


class SkillIn(BaseModel):
    name: str = Field(..., description="Nombre de la skill", max_length=largo_de_columna("skills.name"))
    # PENDIENTE 55 [A2]: el enum (un valor desconocido daba 500 al guardar; medido con el ZAP autenticado).
    category: SkillCategory = Field(..., description="Categoría a la que pertenece la skill")
    description: Optional[str] = Field(None, description="Descripción de la skill", max_length=largo_de_columna("skills.description"))


class UserSkillIn(BaseModel):
    skill_id: str = Field(..., description="ID de la skill asignada al usuario", max_length=largo_de_columna("user_skills.skill_id"))
    level: TextoCodigo = Field(..., description="Nivel de dominio (beginner, intermediate, advanced, expert)")
    years_experience: Optional[float] = Field(None, description="Años de experiencia con la skill")
    certified: bool = Field(False, description="Indica si el usuario está certificado")
    cert_name: Optional[str] = Field(None, description="Nombre de la certificación", max_length=largo_de_columna("user_skills.cert_name"))
    cert_expiry: FechaOpcional = Field(None, description="Fecha de expiración de la certificación")
    notes: Optional[str] = Field(None, description="Notas adicionales sobre la skill del usuario", max_length=largo_de_columna("user_skills.notes"))


class StaffingQuery(BaseModel):
    skill_ids: List[str] = Field(..., description="Lista de IDs de skills requeridas")
    min_level: str = Field("basic", description="Nivel mínimo exigido para todas las skills")
    available_from: FechaOpcional = Field(None, description="Fecha mínima de disponibilidad")
    available_weeks: int = Field(1, description="Semanas mínimas de disponibilidad requeridas")
