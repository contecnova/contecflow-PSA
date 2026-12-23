"""Bandeja común de avisos y alertas (01-12-2026, DUPLICADOS.md D-28 resto, migración 252).

Una sola tabla, `notifications`, para todo lo que avisa a alguien o registra una alerta. Antes había
ocho tablas: `notifications` (la campana), `collaboration_notifications` (la del chat, también la de
los clientes del portal) y seis de alertas con su propio ciclo (`alerts`, `resource_alerts`,
`imputation_alerts`, `sw_risk_alert_log`, `alm_renewal_alerts`, `sd_monitoring_alerts`).

Herencia de una sola tabla (como las auditorías de Certificaciones sobre `aud_*`): `Aviso` es la fila
común y `canal` dice de qué tipo es; cada tipo es una subclase con su `polymorphic_identity`, que
filtra sus propias filas al consultarla (la campana no ve las del chat ni las alertas, y al revés).
Los nombres de siempre de cada tipo (`kind`, `alert_type`, `acknowledged_at`, `dedupe_key`…) son
sinónimos de las columnas comunes, así que pantallas, API y servicios no cambian.

| `canal` | Clase | Antes |
|---|---|---|
| `general` | `Notification` (`app/models/enterprise.py`) | `notifications` |
| `chat` | `CollaborationNotification` (`app/models/collaboration.py`) | `collaboration_notifications` |
| `alerta` | `Alert` (`app/models/alert.py`) | `alerts` |
| `alerta_recurso` | `ResourceAlert` (`app/models/resources.py`) | `resource_alerts` |
| `alerta_imputacion` | `ImputationAlert` (`app/models/imputation.py`) | `imputation_alerts` |
| `aviso_riesgo_sw` | `RiskAlertLog` (`app/models/cmdb_riesgo.py`) | `sw_risk_alert_log` |
| `aviso_renovacion_alm` | `ALMRenewalAlert` (`app/models/alm.py`) | `alm_renewal_alerts` |
| `alerta_monitorizacion` | `MonitoringAlert` (`app/models/service_desk/ops.py`) | `sd_monitoring_alerts` |

Destinatario de dos tipos: una persona interna (`user_id`) o un usuario del portal de clientes
(`client_user_id`). Estados de alerta como atributos: `resuelta`, `resuelta_en`, `resuelta_por`,
`reconocida_en`, `reconocida_por` y `estado` (el de la monitorización). `clave_unica` + la restricción
`uq_notifications_clave_unica` sustituyen a las restricciones únicas de los registros de avisos ya
mandados (riesgo de software y renovaciones del ALM).

GRC: RGPD (copia genérica por `user_id`/`client_user_id`; supresión y baja de un usuario del portal),
retención y bloqueo legal por tipo (`app/db/bloqueo_legal.py`: `notifications` = la campana,
`sw_risk_alert_log`), sin cambios de alcance.
"""
import enum
import uuid

from sqlalchemy import (JSON, Boolean, Column, Date, DateTime, Enum, Float, ForeignKey, Index, Integer, String,
                        Text, UniqueConstraint, text)
from sqlalchemy.orm import validates
from sqlalchemy.sql import func
from sqlalchemy.types import TypeDecorator

from app.db.base import Base
from app.core.sin_emojis import sin_emojis

#: Canales (tipos de fila) de la bandeja común.
CANALES = ("general", "chat", "alerta", "alerta_recurso", "alerta_imputacion", "aviso_riesgo_sw",
           "aviso_renovacion_alm", "alerta_monitorizacion")


class TextoDeEnum(TypeDecorator):
    """Texto que acepta miembros de un `Enum` (guarda su valor) o texto tal cual.

    La columna `subtipo` es común a varios tipos con vocabularios distintos (`NotificationKind`,
    `AlertType`, `ResourceAlertType`...): por eso es texto y no un `Enum` de la base. Al leer devuelve
    el texto; como los enums son `str`, `fila.alert_type == AlertType.overload` sigue valiendo.
    """
    impl = String
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return getattr(value, "value", value)


class NotificationType(str, enum.Enum):
    """Tipo de un aviso de la campana (`canal = "general"`). Vive aquí desde D-28 (migración 252);
    `app.models.enterprise` lo reexporta con el mismo nombre."""
    task_assigned        = "task_assigned"
    task_mentioned       = "task_mentioned"
    task_due_soon        = "task_due_soon"
    task_overdue         = "task_overdue"
    sprint_started       = "sprint_started"
    sprint_ending        = "sprint_ending"
    expense_approved     = "expense_approved"
    expense_rejected     = "expense_rejected"
    ticket_assigned      = "ticket_assigned"
    ticket_replied       = "ticket_replied"
    ticket_resolved      = "ticket_resolved"
    ticket_created       = "ticket_created"
    ticket_updated       = "ticket_updated"
    ticket_sla_warning   = "ticket_sla_warning"
    ticket_sla_breached  = "ticket_sla_breached"
    ticket_escalated     = "ticket_escalated"
    approval_requested   = "approval_requested"
    milestone_approved   = "milestone_approved"   # migracion 200
    milestone_rejected   = "milestone_rejected"   # migracion 200
    project_risk_high    = "project_risk_high"
    timesheet_reminder   = "timesheet_reminder"
    timesheet_approved   = "timesheet_approved"
    budget_warning       = "budget_warning"
    mention              = "mention"
    automation           = "automation"
    system               = "system"
    # Migración 304 (PENDIENTE 55): tipos que el código ya mandaba y PostgreSQL rechazaba (login 500 por la alerta
    # de IP nueva). Vigilante: tests/test_tipos_de_aviso_en_el_enum.py.
    security_alert       = "security_alert"
    alm_onboarding       = "alm_onboarding"
    alm_offboarding      = "alm_offboarding"
    aviso_seguridad      = "aviso_seguridad"
    cierre_reapertura    = "cierre_reapertura"
    info                 = "info"
    pam_elevacion        = "pam_elevacion"


def _uuid() -> str:
    return str(uuid.uuid4())


class Aviso(Base):
    """Fila común de la bandeja (ver el docstring del módulo)."""
    __tablename__ = "notifications"
    __table_args__ = (
        UniqueConstraint("organization_id", "canal", "clave_unica", name="uq_notifications_clave_unica"),
        Index("ix_notifications_bandeja", "canal", "user_id", "is_read"),
        # PENDIENTE 79 (pieza 4, migración 373): la campana (`unread-count`, en cada pantalla) y «sin leer» solo
        # miran los no leídos de la persona; el índice no crece con los avisos leídos de todos los años.
        Index("ix_notifications_sin_leer", "user_id",
              postgresql_where=text("is_read = false AND is_active = true"),
              sqlite_where=text("is_read = 0 AND is_active = 1")),
    )

    id = Column(String(36), primary_key=True, default=_uuid)
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    canal = Column(String(30), nullable=False, default="general", server_default="general", index=True)

    # Destinatario: persona interna o usuario del portal de clientes.
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    client_user_id = Column(String(36), ForeignKey("client_users.id", ondelete="CASCADE"), nullable=True, index=True)

    # Qué es: el tipo de la campana (`type`) y el de cada canal (`subtipo`), y su gravedad.
    type = Column(Enum(NotificationType), nullable=True, index=True)
    subtipo = Column(TextoDeEnum(50), nullable=True, index=True)
    severidad = Column(TextoDeEnum(30), nullable=True)
    estado = Column(String(20), nullable=True, index=True)

    # Texto (en el idioma de quien lo escribió) y, si lo hay, por clave (se pinta en el de quien lee).
    title = Column(String(500), nullable=True)
    body = Column(Text, nullable=True)
    titulo_clave = Column(String(120), nullable=True)
    titulo_params = Column(JSON, nullable=True)
    cuerpo_clave = Column(String(120), nullable=True)
    cuerpo_params = Column(JSON, nullable=True)
    icon = Column(String(10), default="🔔")
    color = Column(String(20), default="#00d4ff")
    payload = Column(JSON, nullable=True)
    detalle = Column(Text, nullable=True)

    # A qué se refiere.
    resource = Column(String(100), nullable=True)
    resource_id = Column(String(120), nullable=True)
    action_url = Column(String(500), nullable=True)
    conversation_id = Column(String(36), ForeignKey("collaboration_conversations.id", ondelete="CASCADE"),
                             nullable=True, index=True)
    message_id = Column(String(36), ForeignKey("collaboration_messages.id", ondelete="CASCADE"), nullable=True,
                        index=True)
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=True, index=True)
    task_id = Column(String(36), ForeignKey("tasks.id", ondelete="CASCADE"), nullable=True, index=True)
    ticket_id = Column(String(36), ForeignKey("sd_tickets.id", ondelete="SET NULL"), nullable=True, index=True)
    ci_id = Column(String(36), ForeignKey("sd_configuration_items.id", ondelete="SET NULL"), nullable=True,
                   index=True)

    # Medidas de la alerta.
    valor = Column(Float, nullable=True)
    umbral = Column(Float, nullable=True)
    contador = Column(Integer, nullable=True)
    dias = Column(Integer, nullable=True)
    fecha = Column(Date, nullable=True, index=True)
    fecha_referencia = Column(Date, nullable=True)
    clave_dedup = Column(String(255), nullable=True, index=True)
    clave_unica = Column(String(255), nullable=True)

    # Estado de lectura, de la alerta y de la entrega.
    is_active = Column(Boolean, default=True, nullable=False, server_default="1", index=True)
    is_read = Column(Boolean, default=False, index=True)
    read_at = Column(DateTime(timezone=True), nullable=True)
    resuelta = Column(Boolean, nullable=True, default=False, server_default="0")
    resuelta_en = Column(DateTime(timezone=True), nullable=True)
    resuelta_por = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    reconocida_en = Column(DateTime(timezone=True), nullable=True)
    reconocida_por = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    # Nulos admitidos: las tablas de origen los tenían (la migración copia el valor tal cual).
    delivered_email = Column(Boolean, nullable=True, default=False, server_default="0")
    delivered_push = Column(Boolean, nullable=True, default=False, server_default="0")
    delivered_slack = Column(Boolean, nullable=True, default=False, server_default="0")
    enviada = Column(Boolean, nullable=True, default=False, server_default="0")
    enviado_en = Column(DateTime(timezone=True), nullable=True)
    ultima_vez = Column(DateTime(timezone=True), nullable=True)
    # PENDIENTE 148 (migración 386): columna de partición en PostgreSQL (`app/db/particiones.py`), NOT NULL; la clave
    # primaria allí es `(id, created_at)` y `uq_notifications_clave_unica` la comprueba un disparador (no admite índice
    # único sin la fecha). El ORM sigue identificando por `id`.
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)

    __mapper_args__ = {"polymorphic_on": canal, "polymorphic_identity": "aviso"}

    @validates("title")
    def _titulo_sin_emojis(self, _clave, valor):
        """Sin emojis en origen (campana, 16-11-2026): ver `app/core/sin_emojis.py`."""
        return sin_emojis(valor) if valor is not None else valor

    def __repr__(self) -> str:
        return f"<{type(self).__name__} id={self.id!r} canal={self.canal!r}>"
