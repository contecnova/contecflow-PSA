from typing import Annotated, Literal, Optional, List
from pydantic import BaseModel, Field, StringConstraints
from app.core.topes_de_texto import TextoCodigo

#: Niveles de riesgo de una regla SoD. Revisión GRC 16-11-2026: era texto libre
#: y la pantalla pintaba color y nombre sólo para estos cuatro.
NivelDeRiesgo = Literal["critical", "high", "medium", "low"]

#: Nombre de una regla SoD (PENDIENTE 95a, migración 379): obligatorio y sin espacios sueltos («  » es vacío).
NombreDeReglaSod = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class PermissionUpdate(BaseModel):
    allowed: bool = Field(..., description="Indica si el permiso queda concedido o revocado")


class SodRuleIn(BaseModel):
    """Alta de una regla SoD. El código («SOD-001») lo pone la numeración común; no se envía."""
    name: NombreDeReglaSod = Field(..., description="Nombre de la regla (obligatorio)")
    module_a: str = Field(..., min_length=1, max_length=80, description="Módulo de la primera acción del conflicto SoD")
    action_a: str = Field(..., min_length=1, max_length=30, description="Acción del primer módulo en conflicto")
    module_b: str = Field(..., min_length=1, max_length=80, description="Módulo de la segunda acción del conflicto SoD")
    action_b: str = Field(..., min_length=1, max_length=30, description="Acción del segundo módulo en conflicto")
    risk: NivelDeRiesgo = Field("high", description="Nivel de riesgo del conflicto (low, medium, high, critical)")
    description: Optional[str] = Field(None, max_length=2000, description="Descripción del riesgo SoD")
    roles_conflict: List[TextoCodigo] = Field([], max_length=20, description="Roles que entran en conflicto bajo esta regla")
    mitigated_by_workflow_id: Optional[str] = Field(None, max_length=36,
                                                    description="Workflow de aprobación que mitiga el riesgo")


class SodRuleUpdate(BaseModel):
    """PATCH de una regla SoD: sólo los campos enviados.

    Revisión GRC 16-11-2026: era un `dict` sin validar (cualquier `risk`, un
    `is_active` de cualquier tipo) y los módulos y acciones se ignoraban en
    silencio aunque la pantalla de edición dejaba cambiarlos.
    """
    name: Optional[NombreDeReglaSod] = None
    module_a: Optional[str] = Field(None, min_length=1, max_length=80)
    action_a: Optional[str] = Field(None, min_length=1, max_length=30)
    module_b: Optional[str] = Field(None, min_length=1, max_length=80)
    action_b: Optional[str] = Field(None, min_length=1, max_length=30)
    risk: Optional[NivelDeRiesgo] = None
    description: Optional[str] = Field(None, max_length=2000)
    is_active: Optional[bool] = None
    roles_conflict: Optional[List[TextoCodigo]] = Field(None, max_length=20)
    mitigated_by_workflow_id: Optional[str] = Field(None, max_length=36)


class ViolationResolveIn(BaseModel):
    resolution_note: Optional[str] = Field(None, max_length=2000,
                                           description="Nota explicativa de la resolución de la violación")
