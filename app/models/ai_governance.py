"""
AI Governance DB models:
- AIGuardrailPolicyModel: per-org configurable guardrail rule
- (registro de evaluaciones: en `audit_logs`, resource `ai.guardrail`; D-15, migración 243)
"""
import uuid
from app.core.timeutil import utcnow
from sqlalchemy import (
    Column, String, Integer, Boolean, DateTime, Text, JSON,
    ForeignKey, Index,
)
from sqlalchemy.orm import synonym, relationship
from app.db.base import Base


class AIGuardrailPolicyModel(Base):
    """
    Guardrail policy: defines what to do when PII / forbidden content is
    found in a prompt or AI output for a given org / role / module combination.
    """
    __tablename__ = "ai_guardrail_policies"

    id                  = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    # B-MOD1 (migracion 200): la columna se llama `organization_id` como en el resto;
    # `org_id` queda como sinonimo para el codigo existente.
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    org_id              = synonym("organization_id")
    name                = Column(String(128), nullable=False)
    description         = Column(Text, nullable=True)

    # Scope selectors
    applies_to_modules  = Column(JSON, default=list)  # ["nexusassist", "*"]
    applies_to_roles    = Column(JSON, default=list)  # ["employee", "pm", "*"]
    scope               = Column(String(16), default="both")  # prompt | output | both

    # Action
    action              = Column(String(16), default="redact")  # block | redact | warn | log
    pii_entity_types    = Column(JSON, default=list)            # [] = all PII types
    redact_strategy     = Column(String(16), default="mask")    # mask | hash | partial | remove
    forbidden_keywords  = Column(JSON, default=list)            # lowercase exact/substring

    # Limits
    max_prompt_tokens   = Column(Integer, default=0)  # 0 = unlimited

    # Control
    is_active           = Column(Boolean, default=True, index=True)
    priority            = Column(Integer, default=0)   # higher = evaluated first
    created_by          = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    created_at          = Column(DateTime(timezone=True), default=utcnow)
    updated_at          = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    __table_args__ = (
        Index("idx_guardrail_org_active", "organization_id", "is_active"),
    )

    organization = relationship("Organization", backref="guardrail_policies")
    creator      = relationship("User", foreign_keys=[created_by])


# `AIGuardrailAuditLog` (`ai_guardrail_audit_logs`) se retiró el 30-11-2026 (D-15, migración 243):
# cada evaluación es una entrada de la auditoría común encadenada (`audit_logs`, resource
# `ai.guardrail`; ver `app/services/ai_governance.py::EvaluacionDeGuardarrail`).
