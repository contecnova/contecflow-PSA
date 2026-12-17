from datetime import date as date_type
from typing import Optional

from pydantic import BaseModel, Field
from app.core.topes_de_texto import TextoCodigo, TextoLargo, TextoNombre, largo_de_columna


class SettingOut(BaseModel):
    key: str = Field(..., description="Clave identificativa del ajuste")
    value: Optional[str] = Field(None, description="Valor actual del ajuste")
    description: Optional[str] = Field(None, description="Descripción del ajuste")
    model_config = {"from_attributes": True}


class SettingUpdate(BaseModel):
    value: TextoLargo = Field(..., description="Nuevo valor a asignar al ajuste")


class ProjectTypeIn(BaseModel):
    value: str = Field(..., description="Clave técnica del tipo de proyecto", max_length=largo_de_columna("custom_project_types.value"))
    label: str = Field(..., description="Etiqueta visible del tipo de proyecto", max_length=largo_de_columna("custom_project_types.label"))
    color: str = Field("#7a8aaa", description="Color asociado en hexadecimal", max_length=largo_de_columna("custom_project_types.color"))
    sort_order: int = Field(0, description="Orden de visualización del tipo")


class ProjectTypeOut(ProjectTypeIn):
    id: str
    organization_id: Optional[str] = Field(None, description="Empresa del valor; vacío, del sistema")
    is_active: bool = Field(..., description="Indica si el tipo está activo")
    model_config = {"from_attributes": True}


class ProjectStatusIn(BaseModel):
    value: str = Field(..., description="Clave técnica del estado de proyecto", max_length=largo_de_columna("custom_project_statuses.value"))
    label: str = Field(..., description="Etiqueta visible del estado", max_length=largo_de_columna("custom_project_statuses.label"))
    color: str = Field("#7a8aaa", description="Color asociado en hexadecimal", max_length=largo_de_columna("custom_project_statuses.color"))
    is_default: bool = Field(False, description="Indica si es el estado por defecto")
    sort_order: int = Field(0, description="Orden de visualización del estado")


class ProjectStatusOut(ProjectStatusIn):
    id: str
    organization_id: Optional[str] = Field(None, description="Empresa del valor; vacío, del sistema")
    is_active: bool = Field(..., description="Indica si el estado está activo")
    model_config = {"from_attributes": True}


class TaskStatusIn(BaseModel):
    value: str = Field(..., description="Clave técnica del estado de tarea", max_length=largo_de_columna("workflow_states.value"))
    label: TextoNombre = Field(..., description="Etiqueta visible del estado")
    color: str = Field("#7a8aaa", description="Color asociado en hexadecimal", max_length=largo_de_columna("workflow_states.color"))
    is_default: bool = Field(False, description="Indica si es el estado por defecto")
    sort_order: int = Field(0, description="Orden de visualización del estado")


class TaskStatusOut(TaskStatusIn):
    id: str
    organization_id: Optional[str] = Field(None, description="Empresa del valor; vacío, del sistema")
    is_active: bool = Field(..., description="Indica si el estado está activo")
    model_config = {"from_attributes": True}


class DepartmentIn(BaseModel):
    name: str = Field(..., description="Nombre del departamento", max_length=largo_de_columna("departments.name"))
    description: Optional[str] = Field(None, description="Descripción del departamento", max_length=largo_de_columna("departments.description"))
    manager_id: Optional[str] = Field(None, description="ID del manager responsable", max_length=largo_de_columna("departments.manager_id"))
    area_id: Optional[str] = Field(None, description="Área a la que pertenece (revisión 2026-11)", max_length=largo_de_columna("departments.area_id"))


class AreaIn(BaseModel):
    name: str = Field(..., min_length=1, max_length=120, description="Nombre del área")
    description: Optional[str] = Field(None, max_length=255)
    manager_id: Optional[str] = Field(None, description="Responsable del área", max_length=largo_de_columna("areas.manager_id"))


class AreaOut(AreaIn):
    id: str
    is_active: bool = True
    departamentos: list[str] = Field(default_factory=list, description="Nombres de sus departamentos")
    model_config = {"from_attributes": True}


class DepartmentOut(DepartmentIn):
    id: str
    is_active: bool = Field(..., description="Indica si el departamento está activo")
    model_config = {"from_attributes": True}


class HolidayIn(BaseModel):
    name: str = Field(..., description="Nombre del festivo", max_length=largo_de_columna("holidays.name"))
    date: date_type = Field(..., description="Fecha del festivo")
    type: str = Field("public", description="Tipo de festivo (public, regional, company)", max_length=largo_de_columna("holidays.type"))
    applies_to: Optional[str] = Field(None, description="Ámbito al que aplica (organización, departamento, etc.)", max_length=largo_de_columna("holidays.applies_to"))
    office_id: Optional[str] = Field(None, description="Sede a la que aplica (rev. 180); sin sede ni ámbito, a toda la empresa", max_length=largo_de_columna("holidays.office_id"))


class HolidayOut(HolidayIn):
    id: str
    model_config = {"from_attributes": True}


class LogLevelPayload(BaseModel):
    level: TextoCodigo = Field(..., description="Nuevo nivel de log (DEBUG, INFO, WARNING, ERROR)")
    logger: Optional[TextoCodigo] = Field(None, description="Nombre del logger específico al que aplicar el nivel")
