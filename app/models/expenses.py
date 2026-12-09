"""
Expense tracking — project-linked expense management with approval workflow.
"""
from sqlalchemy import Column, String, DateTime, ForeignKey, Text, Boolean, Enum, Date, Float, Integer, Index
from app.models.money import Money
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import enum
import uuid
from app.db.base import Base
from app.core.config import settings
from app.models.fichas import Ficha


class ExpenseCategory(str, enum.Enum):
    travel       = "travel"
    accommodation = "accommodation"
    meals        = "meals"
    software     = "software"
    hardware     = "hardware"
    training     = "training"
    subcontract  = "subcontract"
    other        = "other"


class ExpenseStatus(str, enum.Enum):
    draft     = "draft"
    submitted = "submitted"
    approved  = "approved"
    rejected  = "rejected"
    reimbursed = "reimbursed"


class Expense(Base):
    """Gasto del usuario imputado a un proyecto, con flujo de aprobación y reembolso."""
    __tablename__ = "expenses"
    __ficha__ = Ficha("expense", "gastos.responsables")  # PENDIENTE 40: ficha enlazable a documentos

    id          = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)  # audit #7
    code        = Column(String(20), nullable=False)       # EXP-0001

    # Who / What
    user_id     = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    project_id  = Column(String(36), ForeignKey("projects.id", ondelete="SET NULL"), nullable=True, index=True)
    contract_id = Column(String(36), ForeignKey("contracts.id", ondelete="SET NULL"), nullable=True, index=True)

    # Expense details
    category    = Column(String(50), nullable=False)  # clave de `custom_expense_categories` (19-11-2026)
    description = Column(String(500), nullable=False)
    amount      = Column(Money, nullable=False)
    currency    = Column(String(3), default=settings.DEFAULT_CURRENCY)
    expense_date = Column(Date, nullable=False)
    # Rev. 165 (motor de politicas #26): donde se hizo el gasto, para las
    # tablas de referencia por pais y ciudad. El formulario lo expone en #27.
    country     = Column(String(2), nullable=True)    # ISO 3166-1 alfa-2
    city        = Column(String(120), nullable=True)
    # Rev. 166 (#27): asistentes (comidas por persona; incluye a quien paga) y
    # viaje (agrupa los gastos de un mismo viaje para los topes por viaje).
    attendees   = Column(Integer, nullable=True)
    trip        = Column(String(120), nullable=True)
    is_billable = Column(Boolean, default=True)     # Charge to client?

    # Receipt
    receipt_url  = Column(String(500), nullable=True)
    receipt_name = Column(String(255), nullable=True)

    # Approval workflow
    status       = Column(Enum(ExpenseStatus), default=ExpenseStatus.draft, nullable=False, index=True)
    submitted_at = Column(DateTime(timezone=True), nullable=True)
    reviewed_by  = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    reviewed_at  = Column(DateTime(timezone=True), nullable=True)
    rejection_reason = Column(String(500), nullable=True)
    reimbursed_at = Column(DateTime(timezone=True), nullable=True)

    notes        = Column(Text, nullable=True)
    # Revisión 2026-11: kilometraje (el importe lo calcula el servidor con la
    # tarifa por km del país, o EXPENSE_MILEAGE_RATE). Rev. 166: `policy_flags`
    # es el resumen de la evaluación del motor de políticas al enviar (JSON).
    km           = Column(Float, nullable=True)
    policy_flags = Column(Text, nullable=True)
    created_at   = Column(DateTime(timezone=True), server_default=func.now())
    updated_at   = Column(DateTime(timezone=True), onupdate=func.now())

    is_active    = Column(Boolean, default=True, nullable=False, server_default="1", index=True)  # audit #36 soft-delete

    user         = relationship("User", foreign_keys=[user_id])
    reviewer     = relationship("User", foreign_keys=[reviewed_by])
    project      = relationship("Project")
    contract     = relationship("Contract")

    def __repr__(self) -> str:
        return f"<Expense id={self.id!r} code={self.code!r}>"


# ── Revisión 2026-11: justificantes, reparto y políticas ─────────────────────

# `ExpenseAttachment` (`expense_attachments`) se retiró el 01-12-2026 (D-27, migración 257): cada justificante es un
# documento del gestor propiedad del módulo `gastos` (`documents.modulo`), enlazado con su gasto; su tipo de
# documento (rev. 166, `POLICY_DOCUMENT_TYPES`) es el metadato `tipo_de_documento`. Vista y servicio:
# `app/services/gastos_avanzados.py` (`Justificante`) sobre `app/services/documentos/adjuntos.py`.


class ExpenseAllocation(Base):
    """Reparto del gasto entre proyectos, en porcentaje (suman 100)."""
    __tablename__ = "expense_allocations"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    expense_id = Column(String(36), ForeignKey("expenses.id", ondelete="CASCADE"), nullable=False, index=True)
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    percentage = Column(Float, nullable=False)

    project = relationship("Project")
    # 01-12-2026: sin relación con el gasto, el ORM no sabe que el gasto va antes y, con las claves
    # ajenas activas, un gasto y su reparto guardados en el mismo volcado podían insertarse al revés.
    expense = relationship("Expense")
