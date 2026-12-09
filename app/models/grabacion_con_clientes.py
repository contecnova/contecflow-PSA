"""Consentimiento de grabación de las llamadas con clientes del portal (24-11-2026, migración 214).

Docs: docs/portal/CHAT_DEL_PORTAL.md §11. Una fila por cliente y por «ronda»
(cada vez que el operador propone grabar una llamada). Es la EVIDENCIA del
consentimiento: quién, cuándo, para qué llamada, qué texto aceptó (y su huella),
en qué idioma se le enseñó, desde qué IP y navegador, y cuándo lo retiró.

Sirve a los tres chats del portal (`channel`):

- `colaboracion`: pestaña «Chat» (`collaboration_calls`); la grabación es la
  `collaboration_recordings` de siempre (`recording_id`) y la transcripción la
  `collaboration_transcripts` / el asistente de reuniones;
- `conversacion`: conversaciones formales (`portal_conversation_calls`);
- `en_vivo`: chat en vivo de Soporte (`sd_channel_calls`).

`call_id` no lleva clave ajena: apunta a una de las tres tablas según `channel`.
`client_user_id` pasa a NULL si se borra la cuenta (la supresión RGPD borra la
fila, salvo bloqueo legal).
"""
from __future__ import annotations

import uuid

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, func

from app.db.base import Base

#: Los tres chats del portal.
CANALES = ("colaboracion", "conversacion", "en_vivo")
#: Estados de una fila: pendiente de respuesta, concedido, denegado, retirado
#: (lo retiró el cliente durante la llamada) o cancelado (la ronda acabó sin
#: grabar: otro cliente dijo que no, el operador la retiró o colgaron).
ESTADOS = ("pending", "granted", "denied", "withdrawn", "cancelled")
#: Para qué se pide: solo grabar, o grabar y transcribir.
FINALIDADES = ("recording", "recording_transcript")


class PortalCallRecordingConsent(Base):
    __tablename__ = "portal_call_recording_consents"
    __table_args__ = (
        UniqueConstraint("organization_id", "channel", "call_id", "client_user_id", "round",
                         name="uq_portal_rec_consent_round"),
    )

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    channel = Column(String(20), nullable=False, index=True)
    call_id = Column(String(36), nullable=False, index=True)
    conversation_id = Column(String(36), nullable=False, index=True)
    round = Column(Integer, nullable=False, default=1)
    client_user_id = Column(String(36), ForeignKey("client_users.id", ondelete="SET NULL"), nullable=True, index=True)
    proposed_by_user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    proposed_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    purpose = Column(String(30), nullable=False, default="recording")
    notice_text = Column(Text, nullable=False)
    notice_sha256 = Column(String(64), nullable=False)
    notice_lang = Column(String(10), nullable=True)
    status = Column(String(20), nullable=False, default="pending", index=True)
    decided_at = Column(DateTime(timezone=True), nullable=True)
    withdrawn_at = Column(DateTime(timezone=True), nullable=True)
    ip_address = Column(String(64), nullable=True)
    user_agent = Column(String(400), nullable=True)
    recording_started_at = Column(DateTime(timezone=True), nullable=True)
    recording_ended_at = Column(DateTime(timezone=True), nullable=True, index=True)
    recording_id = Column(String(36), nullable=True, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)


#: PENDIENTE 51 (09-12-2026, migración 286): estados de la grabación en el servidor (egress de LiveKit).
#: `starting` pedida a LiveKit; `active` grabando; `ending` parada pedida; `stored` fichero guardado en el gestor;
#: `failed` LiveKit o la descarga fallaron (motivo en `error_code`).
ESTADOS_EN_SERVIDOR = ("starting", "active", "ending", "stored", "failed")
#: Estados de la transcripción en el servidor: no pedida, pendiente, hecha, sin STT permitido o fallida.
ESTADOS_DE_TRANSCRIPCION = ("none", "pending", "done", "no_stt", "failed")


class PortalCallServerRecording(Base):
    """Grabación EN EL SERVIDOR de una ronda con consentimiento (PENDIENTE 51, docs/portal/CHAT_DEL_PORTAL.md §12.1).

    Una fila por ronda que se grabó con el egress de LiveKit de la empresa. El audio y la transcripción son
    documentos del gestor del módulo `grabacion_portal` (`recording_document_id`, `transcript_document_id`) con su
    clasificación, retención y bloqueo legal (tipo `portal_call_server_recordings`); se borran con la fila.
    """
    __tablename__ = "portal_call_server_recordings"
    __table_args__ = (
        UniqueConstraint("organization_id", "egress_id", name="uq_portal_call_server_rec_egress"),
        UniqueConstraint("organization_id", "channel", "call_id", "round", name="uq_portal_call_server_rec_round"),
    )

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    channel = Column(String(20), nullable=False)
    call_id = Column(String(36), nullable=False, index=True)
    conversation_id = Column(String(36), nullable=False)
    round = Column(Integer, nullable=False, default=1)
    room = Column(String(160), nullable=False)
    egress_id = Column(String(120), nullable=True)
    status = Column(String(20), nullable=False, default="starting", index=True)
    error_code = Column(String(80), nullable=True)
    purpose = Column(String(30), nullable=False, default="recording")
    requested_by_user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    started_at = Column(DateTime(timezone=True), nullable=True)
    stop_requested_at = Column(DateTime(timezone=True), nullable=True)
    stop_reason = Column(String(40), nullable=True)
    ended_at = Column(DateTime(timezone=True), nullable=True, index=True)
    recording_document_id = Column(String(36), ForeignKey("documents.id", ondelete="SET NULL"), nullable=True)
    transcript_status = Column(String(20), nullable=False, default="none")
    transcript_document_id = Column(String(36), ForeignKey("documents.id", ondelete="SET NULL"), nullable=True)
    transcript_provider = Column(String(100), nullable=True)
    transcript_local = Column(Boolean, nullable=True)
    transcript_attempts = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=True)
