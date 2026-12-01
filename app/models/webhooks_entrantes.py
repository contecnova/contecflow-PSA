"""Webhooks entrantes en un solo sitio (01-12-2026, DUPLICADOS.md D-17; migración 251).

- `WebhookEntrante` (`webhooks_entrantes`): el **registro** de los webhooks entrantes que da de alta
  la empresa. Une los dos que había, con los mismos ids:
  - `destino = "flujo"` (antes `webhook_triggers`, CAB → Disparadores): URL pública con `slug`, firma
    HMAC-SHA256 con `secret` (cifrado), dispara un flujo multipaso (`workflow_id`) o una regla.
  - `destino = "canal_chat"` (antes `collaboration_webhooks`, chat interno): un sistema externo empuja
    mensajes a un canal (`target_channel_id`) autenticándose con un token del que solo se guarda la
    huella SHA-256 (`secret_token_hash`) y una máscara (`secret_token`).
- `WebhookEntranteRecepcion` (`webhooks_entrantes_recepciones`): **cada llamada recibida**, la de un
  webhook del registro o la de un proveedor (GitHub, GitLab, Stripe, Jira, DocuSign, Adobe Sign,
  Slack, WhatsApp, Teams, alertas de monitorización, correo entrante…). Une `webhook_trigger_logs`
  (mismos ids). Sirve para el historial, para descartar los reenvíos del emisor (`id_externo`) y
  para los reintentos propios (`status = "error"`, `intentos`, `siguiente_intento_at`).

El servicio común es `app.services.webhooks_entrantes` (registro, verificación de firma, recepción,
reintentos y auditoría en la cadena común `audit_logs`). Retención y bloqueo legal: tipo
`webhooks_entrantes_recepciones` de `app.db.bloqueo_legal.TIPOS`.
"""
import uuid

from sqlalchemy import JSON, Boolean, Column, DateTime, ForeignKey, Index, Integer, String, Text, text
from sqlalchemy.orm import relationship, synonym
from sqlalchemy.sql import func

from app.db.base import Base


def _uid() -> str:
    return str(uuid.uuid4())


#: Destinos de un webhook del registro.
DESTINO_FLUJO = "flujo"
DESTINO_CANAL_CHAT = "canal_chat"
DESTINOS = (DESTINO_FLUJO, DESTINO_CANAL_CHAT)


class WebhookEntrante(Base):
    """Un webhook entrante dado de alta por la empresa (flujo o canal del chat)."""
    __tablename__ = "webhooks_entrantes"

    id = Column(String(36), primary_key=True, default=_uid)
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    destino = Column(String(20), nullable=False, index=True)          # flujo | canal_chat
    name = Column(String(255), nullable=False)
    # ── Destino «flujo» (URL pública /webhooks/fire/{slug}, firma HMAC) ──────────
    slug = Column(String(100), nullable=True, unique=True, index=True)
    slug_rotated_at = Column(DateTime(timezone=True), nullable=True)
    slug_expires_at = Column(DateTime(timezone=True), nullable=True)
    secret = Column(String(255), nullable=True)        # secreto HMAC, cifrado (`encrypt_value`)
    workflow_id = Column(String(36), ForeignKey("automation_workflows.id", ondelete="SET NULL"), nullable=True, index=True)
    rule_id = Column(String(36), ForeignKey("automation_rules.id", ondelete="SET NULL"), nullable=True, index=True)
    field_mapping = Column(Text, nullable=True)        # JSON: {"project_id": "$.project.id"}
    # ── Destino «canal_chat» (token propio, se guarda la huella) ────────────────
    workspace_id = Column(String(36), ForeignKey("collaboration_workspaces.id", ondelete="CASCADE"), nullable=True, index=True)
    target_channel_id = Column(String(36), ForeignKey("collaboration_channels.id", ondelete="SET NULL"), nullable=True, index=True)
    direction = Column(String(20), nullable=True)      # chat: «incoming» (los salientes se retiraron, A23)
    url = Column(String(800), nullable=True)
    secret_token = Column(String(160), nullable=True)  # chat: máscara («••••» + 4 últimos)
    secret_token_hash = Column(String(64), nullable=True, index=True)   # chat: SHA-256 del token
    events = Column(JSON, nullable=True)
    # ── Común ────────────────────────────────────────────────────────────────
    is_active = Column(Boolean, nullable=False, default=True)
    last_fired_at = Column(DateTime(timezone=True), nullable=True)
    last_called_at = synonym("last_fired_at")          # nombre que usaba el chat
    fire_count = Column(Integer, nullable=False, default=0)
    failure_count = Column(Integer, nullable=False, default=0)
    created_by = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    workflow = relationship("AutomationWorkflow")
    creator = relationship("User", foreign_keys=[created_by])


class WebhookEntranteRecepcion(Base):
    """Una llamada recibida por un webhook entrante (del registro o de un proveedor)."""
    __tablename__ = "webhooks_entrantes_recepciones"
    __table_args__ = (
        # Un reenvío del emisor (mismo id de entrega) no se procesa dos veces.
        Index("uq_webhooks_entrantes_recepciones_externo", "organization_id", "proveedor", "id_externo",
              unique=True, postgresql_where=text("id_externo IS NOT NULL"),
              sqlite_where=text("id_externo IS NOT NULL")),
        Index("ix_webhooks_entrantes_recepciones_pendientes", "status", "siguiente_intento_at"),
    )

    id = Column(String(36), primary_key=True, default=_uid)
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    webhook_id = Column(String(36), ForeignKey("webhooks_entrantes.id", ondelete="CASCADE"), nullable=True, index=True)
    proveedor = Column(String(40), nullable=False, index=True)   # disparador | chat | github | stripe | jira | …
    evento = Column(String(120), nullable=True)
    id_externo = Column(String(200), nullable=True)
    payload = Column(Text, nullable=True)        # cuerpo recibido (recortado)
    headers = Column(Text, nullable=True)        # cabeceras, sin credenciales
    status = Column(String(20), nullable=False, default="ok")   # ok | error | rechazada | duplicada | agotada
    error = Column(String(500), nullable=True)
    intentos = Column(Integer, nullable=False, default=1)
    siguiente_intento_at = Column(DateTime(timezone=True), nullable=True)
    received_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)
    procesado_at = Column(DateTime(timezone=True), nullable=True)

    webhook = relationship("WebhookEntrante")
