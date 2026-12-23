from sqlalchemy import Column, String, Float, DateTime, ForeignKey, Text, Date, Boolean, Integer, Index, text
from app.models.money import Money, Rate
from sqlalchemy.orm import relationship, synonym
from sqlalchemy.sql import func
import uuid
from app.db.base import Base
from app.models.avisos import Aviso


class Imputation(Base):
    """
    Core table: each row = one person, one task, one day, N hours.
    This drives ALL cost and productivity calculations.
    """
    __tablename__ = "imputations"
    # Migración 360 (PENDIENTE 78, 13-12-2026): índices que cubren el coste, el equipo y la carga en bloque.
    __table_args__ = (
        Index("ix_imputaciones_proyecto_persona", "project_id", "user_id",
              postgresql_include=["organization_id", "is_active", "date", "hours", "cost_amount",
                                  "hourly_rate_snapshot"]),
        Index("ix_imputaciones_sin_importe", "project_id",
              postgresql_include=["organization_id", "user_id", "date", "hours", "cost_amount"],
              postgresql_where=text("cost_amount IS NULL OR cost_amount <= 0"),
              sqlite_where=text("cost_amount IS NULL OR cost_amount <= 0")),
        Index("ix_imputaciones_persona_fecha", "user_id", "date",
              postgresql_include=["organization_id", "project_id", "hours", "is_active"]),
        # Migración 371 (PENDIENTE 79, 13-12-2026): lo vivo de un proyecto desde una fecha (el mes en curso del panel
        # y de la lista con el resumen mensual; las horas de la semana). Sin él, con 10 años, PostgreSQL cruzaba el
        # índice de proyecto (toda su historia) con el de fecha: 43 ms → 3 ms.
        Index("ix_imputaciones_proyecto_fecha", "project_id", "date"),
    )

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)  # audit #7

    # Who
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)

    # What and where
    task_id = Column(String(36), ForeignKey("tasks.id", ondelete="SET NULL"), nullable=True, index=True)
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)

    # When. PENDIENTE 148 (migración 386): columna de partición en PostgreSQL (`app/db/particiones.py`); la clave
    # primaria allí es `(id, date)` y las claves ajenas que apuntan aquí (`timer_sessions`, `sd_ticket_time_logs`) son
    # disparadores con la misma semántica. El ORM sigue identificando por `id`.
    date = Column(Date, nullable=False, index=True)

    # How much
    hours = Column(Float, nullable=False)

    # Cost snapshot at time of imputation (denormalized for historical accuracy)
    hourly_rate_snapshot = Column(Rate, nullable=True)   # Rate at time of log
    cost_amount = Column(Money, nullable=True)            # hours × rate

    # Context
    description = Column(Text, nullable=True)

    # Approval workflow (optional)
    is_approved = Column(Boolean, default=False)
    approved_by = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    approved_at = Column(DateTime(timezone=True), nullable=True)

    # Billable flag
    is_billable = Column(Boolean, default=False)
    # Auditoria 2026-09. No existia, y la importacion de imputaciones desde CSV
    # la pasaba al constructor, asi que **fallaba fila por fila** con
    # `TypeError`. El catalogo de informes la ofrecia como campo
    # (`report_catalog_service`, retirado el 24-11-2026) y `billing_reports_service` la lee con un
    # respaldo a «development», de modo que media aplicacion ya cuenta con
    # ella: lo que faltaba era la columna.
    #
    # Nullable y sin valor por defecto en la base: quien no lo informe no tiene
    # tipo de trabajo, y el respaldo a «development» se queda donde estaba —en
    # el informe que lo necesita— en vez de inventar un dato en la fila.
    work_type = Column(String(50), nullable=True)

    # Invoicing: set to True once this imputation is included in a persisted Invoice
    is_invoiced = Column(Boolean, default=False, nullable=False)
    invoiced_invoice_id = Column(String(36), nullable=True, index=True)  # no FK — avoids circular dep

    # Jira worklog sync
    jira_worklog_id = Column(String(50), nullable=True)

    # Timer session that generated this imputation (if any)
    timer_session_id = Column(String(36), nullable=True, index=True)

    # Soft delete
    is_active = Column(Boolean, default=True, nullable=False)

    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    user = relationship("User", back_populates="imputations", foreign_keys=[user_id])
    task = relationship("Task", back_populates="imputations")
    project = relationship("Project", back_populates="imputations")
    approver = relationship("User", foreign_keys=[approved_by])  # unidireccional: nadie navega la inversa (PENDIENTE 55)

    def __repr__(self):
        return f"<Imputation user={self.user_id} task={self.task_id} date={self.date} hours={self.hours}>"


# ── Timer Sessions ─────────────────────────────────────────────────────────

class TimerSession(Base):
    """Active timer for time tracking."""
    __tablename__ = "timer_sessions"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)  # audit #7

    # Who and what
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    task_id = Column(String(36), ForeignKey("tasks.id", ondelete="SET NULL"), nullable=True, index=True)
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)

    # Timer state
    started_at = Column(DateTime(timezone=True), server_default=func.now())
    paused_at = Column(DateTime(timezone=True), nullable=True)
    paused_duration_secs = Column(Integer, default=0)  # Total pause time in seconds
    ended_at = Column(DateTime(timezone=True), nullable=True)

    # Associated imputation (once stopped)
    imputation_id = Column(String(36), ForeignKey("imputations.id", ondelete="SET NULL"), nullable=True, index=True)

    # Relationships
    user = relationship("User", foreign_keys=[user_id])  # unidireccional: nadie navega la inversa (PENDIENTE 55)
    task = relationship("Task", foreign_keys=[task_id])  # unidireccional: nadie navega la inversa (PENDIENTE 55)
    project = relationship("Project", foreign_keys=[project_id])  # unidireccional: nadie navega la inversa (PENDIENTE 55)
    imputation = relationship("Imputation", foreign_keys=[imputation_id])  # unidireccional: nadie navega la inversa (PENDIENTE 55)

    # Migración 201 (23-11-2026, M31): un solo cronómetro abierto por persona.
    # El bloqueo de `start_timer_session` solo vale en Postgres; el índice lo
    # garantiza en cualquier motor y el servicio traduce el choque a 409.
    __table_args__ = (
        # Index for efficient lookup of active timer (where ended_at IS NULL)
        Index('ix_timer_session_user_active', 'user_id', 'ended_at'),
        Index("uq_timer_sessions_un_activo_por_usuario", "user_id", unique=True,
              sqlite_where=text("ended_at IS NULL"), postgresql_where=text("ended_at IS NULL")),
    )

    def __repr__(self) -> str:
        return f"<TimerSession id={self.id!r} user_id={self.user_id!r}>"


# ── Imputation Alerts ──────────────────────────────────────────────────────

class ImputationAlert(Aviso):
    """Alerts for missing/incomplete imputations.

    D-28 resto (01-12-2026, migración 252): fila `canal = "alerta_imputacion"` de la bandeja común
    `notifications` (`app/models/avisos.py`). Antes, tabla propia `imputation_alerts` (mismos ids).
    Descartarla es reconocerla (`dismissed_at` = `reconocida_en`).
    """
    __mapper_args__ = {"polymorphic_identity": "alerta_imputacion"}

    # Alert date (which day was not fully imputed)
    alert_date = synonym("fecha")
    alert_type = synonym("subtipo")  # missing_hours | incomplete_day
    # Lifecycle
    dismissed_at = synonym("reconocida_en")  # When user dismisses/snoozes

    # Relationships
    user = relationship("User", foreign_keys="Aviso.user_id")  # unidireccional: nadie navega la inversa (PENDIENTE 55)

    def __init__(self, **kw):
        kw.setdefault("alert_type", "missing_hours")
        super().__init__(**kw)

    def __repr__(self) -> str:
        return f"<ImputationAlert id={self.id!r} alert_date={self.alert_date!r}>"


# ── Imputation Snapshots ───────────────────────────────────────────────────

# ImputationSnapshot: retirado el 23-11-2026 (auditoria 2026-11-22, M-MOD3: sin uso fuera de app/models). La tabla `imputation_snapshots` la borra la migracion de esa fecha.
