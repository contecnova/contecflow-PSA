"""
v14 models — all P2 pending items:
  VotoDeComite / MaintenanceWindow : Change Management CAB flow (votos de los dos CAB, D-18)
  (webhooks entrantes: app/models/webhooks_entrantes.py, D-17)
  EmailTemplate / EmailLog     : SMTP email actions
  GDPRRequest                  : Right to erasure + data export
  IntegrationConfig            : GitHub/GitLab/Jira/Calendar/QuickBooks connectors
  CommitLink                   : Task ↔ commit/PR links
  (ingresos: el motor ASC 606 vive en app/models/revenue.py)
  DashboardWidget              : Per-user dashboard personalisation
  OnboardingState              : Onboarding wizard progress
  ProjectRiskScore             : ML-style risk prediction per project
"""
from sqlalchemy import (
    CheckConstraint, Index,
    Column, String, Float, DateTime, ForeignKey, Text,
    Boolean, Integer, Enum, Date
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import enum
import uuid
from app.db.base import Base


# ── CAB (Change Advisory Board) ───────────────────────────────────────────────

class VotoDeComite(Base):
    """El voto de un miembro de un comité de cambios (D-18 / FLUJOS_EN_BPM P3, migración 238).

    Una sola tabla para los dos CAB, que guardaban la misma fila en dos sitios: `cab_votes` (CAB de
    las peticiones de cambio de proyecto) y `sd_change_approvals` (CAB de los cambios ITIL). Los
    dominios NO se fusionan (proyecto e ITIL son cosas distintas): cada voto apunta a SU cambio con
    su clave ajena (borrar el cambio borra sus votos) y `comite` dice cuál es. Las cuentas (quórum,
    mayoría) y la segregación de funciones son las comunes (`flujos_comunes.aprobaciones`).

    `decision`: pending (invitado, aún sin votar; solo ITIL) | approved | rejected | abstained.
    """
    __tablename__ = "votos_de_comite"
    __table_args__ = (
        CheckConstraint(
            "(comite = 'proyecto' AND change_request_id IS NOT NULL AND sd_change_id IS NULL) OR "
            "(comite = 'itil' AND sd_change_id IS NOT NULL AND change_request_id IS NULL)",
            name="ck_votos_de_comite_un_cambio"),
        Index("ix_votos_de_comite_votante_cambio", "votante_id", "change_request_id", "sd_change_id"),
    )

    id                = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id   = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    comite            = Column(String(20), nullable=False, index=True)   # proyecto | itil
    change_request_id = Column(String(36), ForeignKey("change_requests.id", ondelete="CASCADE"), nullable=True, index=True)
    sd_change_id      = Column(String(36), ForeignKey("sd_change_requests.id", ondelete="CASCADE"), nullable=True, index=True)
    votante_id        = Column(String(36), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True)
    decision          = Column(String(20), nullable=False, default="pending")
    nota              = Column(Text, nullable=True)
    decidido_en       = Column(DateTime(timezone=True), nullable=True)
    creado_en         = Column(DateTime(timezone=True), server_default=func.now())

    change_request = relationship("ChangeRequest", foreign_keys=[change_request_id])
    votante        = relationship("User", foreign_keys=[votante_id])


class MaintenanceWindow(Base):
    """Scheduled maintenance windows for change implementation."""
    __tablename__ = "maintenance_windows"

    id              = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    name        = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    start_dt    = Column(DateTime(timezone=True), nullable=False, index=True)
    end_dt      = Column(DateTime(timezone=True), nullable=False)
    environment = Column(String(50), default="production")  # production | staging | all
    is_recurring = Column(Boolean, default=False)
    recurrence  = Column(String(50), nullable=True)  # weekly_sunday_02am etc.
    created_by  = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    created_at  = Column(DateTime(timezone=True), server_default=func.now())
    # PENDIENTE 76 (migración 330): el mantenimiento de un cliente o de uno de sus despliegues, visible en su página
    # de estado del portal (`visible_en_portal`); sin cliente ni despliegue y visible, es general (todos los clientes).
    client_id   = Column(String(36), ForeignKey("clients.id", ondelete="SET NULL"), nullable=True, index=True)
    despliegue_id = Column(String(36), ForeignKey("cliente_despliegues.id", ondelete="SET NULL"), nullable=True, index=True)
    visible_en_portal = Column(Boolean, nullable=False, default=False, server_default="0")
    impacto     = Column(String(12), nullable=True)    # sin_corte | degradado | corte
    nota_cliente = Column(Text, nullable=True)

    creator     = relationship("User", foreign_keys=[created_by])
    # Link to change requests scheduled in this window
    changes     = relationship("ChangeRequestWindow", back_populates="window",
                               cascade="all, delete-orphan")


class ChangeRequestWindow(Base):
    """Links a change request to a maintenance window."""
    __tablename__ = "change_request_windows"

    id                 = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)  # audit #7
    change_request_id  = Column(String(36), ForeignKey("change_requests.id", ondelete="CASCADE"),
                                nullable=False, index=True)
    window_id          = Column(String(36), ForeignKey("maintenance_windows.id", ondelete="CASCADE"),
                                nullable=False, index=True)
    rollback_plan      = Column(Text, nullable=True)
    test_plan          = Column(Text, nullable=True)
    created_at         = Column(DateTime(timezone=True), server_default=func.now())

    window         = relationship("MaintenanceWindow", back_populates="changes")
    change_request = relationship("ChangeRequest")


# ── Webhooks entrantes ─────────────────────────────────────────────────────────
# D-17 (01-12-2026, migración 251): `WebhookTrigger` y `WebhookTriggerLog` pasaron a
# `app.models.webhooks_entrantes` (`WebhookEntrante` con destino «flujo» y
# `WebhookEntranteRecepcion`), con los mismos ids.


# ── Email Templates & Logs ────────────────────────────────────────────────────

class EmailTemplate(Base):
    """Reusable HTML email templates for automation actions (per tenant)."""
    __tablename__ = "email_templates"

    id              = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    name        = Column(String(255), nullable=False)
    subject     = Column(String(500), nullable=False)
    body_html   = Column(Text, nullable=False)    # Jinja2-compatible HTML
    body_text   = Column(Text, nullable=True)     # Plain text fallback
    category    = Column(String(50), default="automation")  # automation|alert|report|invoice
    variables   = Column(Text, nullable=True)     # JSON: list of available {{variables}}
    # Plantillas que el sistema busca por su papel, no por su nombre (que el
    # usuario puede cambiar): p. ej. «sd.created.requester». Una fila con
    # `code` sustituye, para su organización e idioma, al texto por defecto.
    code        = Column(String(80), nullable=True, index=True)
    language    = Column(String(10), nullable=True)   # NULL = cualquier idioma
    is_active   = Column(Boolean, default=True, nullable=False)
    is_system   = Column(Boolean, default=False)
    created_by  = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    created_at  = Column(DateTime(timezone=True), server_default=func.now())
    updated_at  = Column(DateTime(timezone=True), onupdate=func.now())

    creator = relationship("User", foreign_keys=[created_by])


class EmailLog(Base):
    """Audit trail for every email sent by the system."""
    __tablename__ = "email_logs"

    id           = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)  # audit #7
    to_address   = Column(String(255), nullable=False, index=True)
    cc_addresses = Column(Text, nullable=True)    # JSON array
    subject      = Column(String(500), nullable=False)
    template_id  = Column(String(36), ForeignKey("email_templates.id", ondelete="SET NULL"), nullable=True, index=True)
    body_preview = Column(String(500), nullable=True)  # First 500 chars
    status       = Column(String(20), default="queued")  # queued|sent|failed|bounced|simulated
    error        = Column(String(500), nullable=True)
    sent_at      = Column(DateTime(timezone=True), nullable=True)
    opened_at    = Column(DateTime(timezone=True), nullable=True)
    source       = Column(String(50), nullable=True)  # automation|report|invoice|alert
    source_id    = Column(String(36), nullable=True)
    created_at   = Column(DateTime(timezone=True), server_default=func.now())

    template = relationship("EmailTemplate")


# ── GDPR ──────────────────────────────────────────────────────────────────────

class GDPRRequestType(str, enum.Enum):
    erasure = "erasure"        # Art. 17 — right to be forgotten
    portability = "portability"  # Art. 20 — data export
    access = "access"          # Art. 15 — access to personal data
    rectification = "rectification"  # Art. 16
    restriction = "restriction"      # Art. 18 — limitación del tratamiento (migración 263)


class GDPRRequestStatus(str, enum.Enum):
    pending    = "pending"
    processing = "processing"
    completed  = "completed"
    rejected   = "rejected"


class GDPRRequest(Base):
    """GDPR data subject request tracking."""
    __tablename__ = "gdpr_requests"

    id           = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)  # audit #7
    request_type = Column(Enum(GDPRRequestType), nullable=False, index=True)
    subject_user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    subject_email = Column(String(255), nullable=True)  # For deleted users
    # Migración 263 (PENDIENTE 7): interesado que solo existe en el registro de consentimientos de BI (no es
    # persona de la aplicación ni contacto). Antes iba a un registro paralelo en `AppSetting` (`bi.gdpr.dsr`).
    subject_ref = Column(String(200), nullable=True)
    requestor_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    status       = Column(Enum(GDPRRequestStatus), default=GDPRRequestStatus.pending)
    notes        = Column(Text, nullable=True)
    # For portability: link to generated export file
    export_url   = Column(String(500), nullable=True)
    export_data  = Column(Text, nullable=True)  # JSON summary of exported/anonymised fields
    deadline     = Column(Date, nullable=True)   # 30 days from request
    completed_at = Column(DateTime(timezone=True), nullable=True)
    processed_by = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    created_at   = Column(DateTime(timezone=True), server_default=func.now())

    subject_user  = relationship("User", foreign_keys=[subject_user_id])
    requestor     = relationship("User", foreign_keys=[requestor_id])
    processor     = relationship("User", foreign_keys=[processed_by])


class RgpdLimitacion(Base):
    """Limitación del tratamiento (art. 18 RGPD) de un interesado, mientras esté vigente (migración 263).

    Los datos se conservan, pero no se tratan salvo para conservarlos o para reclamaciones: la analítica (BI)
    y la IA los excluyen, y no se graban ni transcriben (`app/services/rgpd_tratamiento.py`, PENDIENTE 7b). Se levanta con fecha y quién (art. 18.3: se avisa
    al interesado antes de levantarla).
    """
    __tablename__ = "rgpd_limitaciones"

    id              = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    request_id      = Column(String(36), ForeignKey("gdpr_requests.id", ondelete="SET NULL"), nullable=True, index=True)
    subject_user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    subject_email   = Column(String(255), nullable=True, index=True)
    subject_ref     = Column(String(200), nullable=True, index=True)
    motivo          = Column(Text, nullable=True)
    desde           = Column(DateTime(timezone=True), server_default=func.now())
    levantada_at    = Column(DateTime(timezone=True), nullable=True)
    levantada_por   = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    motivo_levantamiento = Column(Text, nullable=True)


# ── External Integrations ─────────────────────────────────────────────────────

class IntegrationType(str, enum.Enum):
    github     = "github"
    gitlab     = "gitlab"
    jira       = "jira"
    google_calendar = "google_calendar"
    outlook    = "outlook"
    quickbooks = "quickbooks"
    xero       = "xero"
    slack      = "slack"
    teams      = "teams"


class IntegrationConfig(Base):
    """OAuth/API config for external service integrations (per tenant)."""
    __tablename__ = "integration_configs"

    id              = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    integration_type = Column(Enum(IntegrationType), nullable=False, index=True)
    name            = Column(String(255), nullable=False)
    is_active       = Column(Boolean, default=True)

    # Auth: D-16 resto (01-12-2026, migración 253): los tokens y los secretos de `config` viven en el almacén común
    # (`integration_credentials`, proveedor `conexion.integracion`, `conexion_id` = id de esta fila).
    token_expires_at = Column(DateTime(timezone=True), nullable=True)

    # Config (JSON: org_name, repo, project_key, calendar_id, etc.)
    config          = Column(Text, nullable=True)

    # Sync state
    last_sync_at    = Column(DateTime(timezone=True), nullable=True)
    sync_errors     = Column(Integer, default=0)
    last_error      = Column(String(500), nullable=True)

    created_by      = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    created_at      = Column(DateTime(timezone=True), server_default=func.now())
    updated_at      = Column(DateTime(timezone=True), onupdate=func.now())

    creator = relationship("User", foreign_keys=[created_by])


class CommitLink(Base):
    """Links a git commit or PR to a Contecflow task."""
    __tablename__ = "commit_links"

    id              = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)  # audit #7
    task_id         = Column(String(36), ForeignKey("tasks.id", ondelete="CASCADE"),
                             nullable=False, index=True)
    integration_id  = Column(String(36), ForeignKey("integration_configs.id", ondelete="SET NULL"), nullable=True, index=True)
    link_type       = Column(String(20), default="commit")  # commit | pr | branch | issue
    external_id     = Column(String(255), nullable=True)    # SHA / PR number
    title           = Column(String(500), nullable=True)
    url             = Column(String(1000), nullable=True)
    author          = Column(String(255), nullable=True)
    state           = Column(String(20), nullable=True)     # open | merged | closed
    created_at_ext  = Column(DateTime(timezone=True), nullable=True)  # Date in git system
    synced_at       = Column(DateTime(timezone=True), server_default=func.now())

    task        = relationship("Task")
    integration = relationship("IntegrationConfig")


class CalendarEvent(Base):
    """Synced calendar event from Google Calendar or Outlook."""
    __tablename__ = "calendar_events"

    id              = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)  # audit #7
    integration_id  = Column(String(36), ForeignKey("integration_configs.id", ondelete="SET NULL"), nullable=True, index=True)
    external_id     = Column(String(255), nullable=True, index=True)  # Google/Outlook event ID
    user_id         = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    title           = Column(String(500), nullable=False)
    start_dt        = Column(DateTime(timezone=True), nullable=False, index=True)
    end_dt          = Column(DateTime(timezone=True), nullable=False)
    all_day         = Column(Boolean, default=False)
    description     = Column(Text, nullable=True)
    location        = Column(String(500), nullable=True)
    # Links to Contecflow objects
    project_id      = Column(String(36), ForeignKey("projects.id", ondelete="SET NULL"), nullable=True, index=True)
    sprint_id       = Column(String(36), ForeignKey("sprints.id", ondelete="SET NULL"), nullable=True, index=True)
    milestone_id    = Column(String(36), ForeignKey("project_milestones.id", ondelete="SET NULL"), nullable=True, index=True)
    sync_direction  = Column(String(10), default="pull")  # pull | push | both
    last_synced_at  = Column(DateTime(timezone=True), server_default=func.now())

    integration = relationship("IntegrationConfig")
    user        = relationship("User", foreign_keys=[user_id])
    project     = relationship("Project")


# ── Revenue Recognition (ASC 606 / IFRS 15) ──────────────────────────────────

# El motor antiguo de ingresos (reglas por proyecto) se retiró en 2026-11 (migración 156):
# un solo motor, el ASC 606 de `app/models/revenue.py`.

class DashboardWidget(Base):
    """Per-user dashboard widget configuration."""
    __tablename__ = "dashboard_widgets"

    id          = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)  # audit #7
    user_id     = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"),
                         nullable=False, index=True)
    widget_type = Column(String(50), nullable=False)   # kpi_hours | chart_margin | list_tasks...
    title       = Column(String(255), nullable=True)
    position_x  = Column(Integer, default=0)           # Grid column (0-3)
    position_y  = Column(Integer, default=0)           # Grid row
    width       = Column(Integer, default=1)            # 1 | 2 | 3 | 4 columns
    height      = Column(Integer, default=1)            # 1 | 2 rows
    config      = Column(Text, nullable=True)           # JSON: filters, chart_type, etc.
    is_visible  = Column(Boolean, default=True)
    created_at  = Column(DateTime(timezone=True), server_default=func.now())
    updated_at  = Column(DateTime(timezone=True), onupdate=func.now())

    user = relationship("User", foreign_keys=[user_id])


# ── Onboarding Wizard ─────────────────────────────────────────────────────────

class OnboardingState(Base):
    """Tracks onboarding wizard progress for each user."""
    __tablename__ = "onboarding_states"

    id              = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)  # audit #7
    user_id         = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"),
                             nullable=False, unique=True, index=True)
    current_step    = Column(Integer, default=0)       # 0=not started, 5=complete
    completed_steps = Column(Text, default="[]")       # JSON: list of completed step IDs
    is_complete     = Column(Boolean, default=False)
    dismissed_at    = Column(DateTime(timezone=True), nullable=True)  # If user skipped
    started_at      = Column(DateTime(timezone=True), server_default=func.now())
    completed_at    = Column(DateTime(timezone=True), nullable=True)

    user = relationship("User", foreign_keys=[user_id])


# ── Project Risk Score (prediction) ──────────────────────────────────────────

class ProjectRiskScore(Base):
    """Computed risk score and prediction for a project."""
    __tablename__ = "project_risk_scores"

    id              = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)  # audit #7
    project_id      = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"),
                             nullable=False, index=True)
    computed_at     = Column(DateTime(timezone=True), server_default=func.now(), index=True)

    # Score components (0-100)
    schedule_risk   = Column(Float, default=0)   # Late delivery risk
    budget_risk     = Column(Float, default=0)   # Budget overrun risk
    resource_risk   = Column(Float, default=0)   # Key person dependency / overload
    scope_risk      = Column(Float, default=0)   # Number of open change requests
    overall_score   = Column(Float, default=0)   # Weighted composite (0-100)

    # Prediction
    delay_probability_pct = Column(Float, default=0)   # % chance of > 2 week delay
    predicted_delay_weeks = Column(Float, nullable=True)
    predicted_overrun_pct = Column(Float, nullable=True)  # Budget overrun %

    # Context used to compute
    pct_complete    = Column(Float, nullable=True)
    days_elapsed_pct = Column(Float, nullable=True)
    budget_consumed_pct = Column(Float, nullable=True)
    open_risks_count = Column(Integer, default=0)
    open_cr_count   = Column(Integer, default=0)
    overloaded_members = Column(Integer, default=0)

    level           = Column(String(10), default="low")  # low | medium | high | critical (estado actual, reglas)
    recommendation  = Column(Text, nullable=True)

    # D-32 (01-12-2026, migración 254): una sola puntuación con dos componentes
    # (`app.services.riesgo_de_proyecto`): la previsión de desvío y el semáforo único.
    prevision_nivel      = Column(String(10), nullable=True)   # low | medium | high | critical
    prevision_coste_prob = Column(Float, nullable=True)        # 0-1
    prevision_plazo_prob = Column(Float, nullable=True)        # 0-1
    prevision_motor      = Column(String(12), nullable=True)   # modelo | heuristica
    nivel                = Column(String(10), nullable=True)   # el peor de `level` y `prevision_nivel`

    project = relationship("Project")
