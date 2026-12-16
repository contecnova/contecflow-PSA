from datetime import datetime
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field
from app.core.topes_de_texto import TextoCodigo, TextoLargo, TextoNombre, largo_de_columna
from app.schemas._fechas import MomentoOpcional

class AttributeDefinitionSchema(BaseModel):
    id: str = Field(max_length=largo_de_columna("abac_attribute_definitions.id"))
    attribute_key: str = Field(max_length=largo_de_columna("abac_attribute_definitions.attribute_key"))
    attribute_type: str = Field(max_length=largo_de_columna("abac_attribute_definitions.attribute_type"))
    description: Optional[TextoLargo]
    possible_values: Optional[List[Any]]
    operators: List[TextoCodigo]
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True

class UserAttributeAssignSchema(BaseModel):
    attribute_key: str = Field(..., description="e.g., 'project_ids', 'region'", max_length=largo_de_columna("user_attributes.attribute_key"))
    attribute_value: Any = Field(..., description="Value: string, list, or structured data")
    reason: Optional[TextoLargo] = Field(None, description="Audit reason")
    expires_at: MomentoOpcional = Field(None, description="When attribute expires")

class UserAttributeSchema(BaseModel):
    id: str
    user_id: str
    attribute_key: str
    attribute_value: Any
    expires_at: MomentoOpcional
    reason: Optional[str]
    created_at: datetime
    assigned_by: Optional[str]

    class Config:
        from_attributes = True

class ABACRuleSchema(BaseModel):
    attribute: TextoNombre = Field(..., description="Attribute key to match")
    operator: TextoCodigo = Field(
        ...,
        description="Operator: equals, in, not_in, contains, regex, gte, lte, is_empty, etc."
    )
    value: Any = Field(..., description="Value to match against")

class ABACPolicyCreateSchema(BaseModel):
    policy_name: str = Field(..., description="Human-readable policy name", max_length=largo_de_columna("abac_policies.policy_name"))
    description: Optional[TextoLargo] = None
    effect: str = Field("allow", description="'allow' or 'deny'", max_length=largo_de_columna("abac_policies.effect"))
    rules: List[ABACRuleSchema] = Field(..., description="Conditions that must match")
    resource_types: Optional[List[TextoCodigo]] = Field(
        None,
        description="If specified, policy applies only to these resources (e.g., ['timesheets', 'expenses'])"
    )
    applicable_roles: Optional[List[TextoCodigo]] = Field(
        None,
        description="If specified, policy applies only to users with these roles"
    )
    subject_users: Optional[List[TextoLargo]] = Field(
        None,
        description="If specified, policy applies only to these users"
    )
    priority: int = Field(50, description="0-100, higher = evaluated first")
    expires_at: MomentoOpcional = Field(None, description="When policy expires")

class ABACPolicySchema(BaseModel):
    id: str
    policy_name: str
    description: Optional[str]
    effect: str
    rules: List[Dict[str, Any]]
    resource_types: List[str]
    applicable_roles: List[str]
    subject_users: List[str]
    priority: int
    starts_at: MomentoOpcional
    expires_at: MomentoOpcional
    is_active: bool
    created_at: datetime
    created_by: Optional[str]

    class Config:
        from_attributes = True

class AccessEvaluationRequestSchema(BaseModel):
    resource_type: Optional[TextoCodigo] = Field(None, description="Type of resource being accessed")
    resource_id: Optional[str] = Field(None, description="ID of resource being accessed", max_length=largo_de_columna("audit_logs.resource_id"))
    action: str = Field("read", description="Action being performed", max_length=largo_de_columna("audit_logs.action"))
    context: Optional[Dict[str, Any]] = Field(None, description="Additional context attributes")

class AccessEvaluationResponseSchema(BaseModel):
    decision: bool = Field(..., description="True if access is allowed")
    matched_policies: List[str] = Field(..., description="Policies that matched")
    details: Dict[str, Any] = Field(..., description="Evaluation details")
