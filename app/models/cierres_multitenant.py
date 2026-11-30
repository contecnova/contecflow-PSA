"""Cierres de lo que quedaba abierto en el aislamiento entre empresas (29-11-2026, migración 217).

Docs: docs/seguridad/multitenant.md §5 y §6. Cinco tablas, todas con empresa
(NOT NULL, filtro del ORM y RLS como el resto):

- `vinculos_de_bot`: el vínculo de una persona de contecflow con su identidad en
  Teams (`tenant_id` + `aadObjectId`, los dos firmados por Microsoft en la
  actividad del Bot Framework). El bot identifica SOLO por este vínculo; nunca
  por el nombre visible, que pone quien escribe.
- `codigos_de_verificacion`: códigos de un solo uso (solo su huella) para
  vincular una persona desde el bot o para probar la propiedad de un
  identificador reclamable (dirección de soporte por correo; workspace de Slack
  o tenant de Teams tecleándolo en el bot, cuya petición firma el proveedor).
- `identificadores_verificados`: la prueba de propiedad de un identificador
  externo que enruta datos hacia una empresa (correo de soporte, workspace,
  tenant, número de Twilio, número de WhatsApp, dominio propio del portal).
- `enlaces_de_estado_de_proyecto`: cada enlace público de estado de proyecto
  (`portal_share`), para listarlos y revocar uno solo.
- `bi_embed_tokens`: cada token de BI embebido emitido, con su revocación. Antes
  vivían en un JSON de `app_settings` recortado a 200: revocar uno que ya había
  salido de la lista no hacía nada y el token seguía valiendo.

Los únicos llevan `organization_id` delante (guardián de únicos por empresa).
"""
from __future__ import annotations

import uuid

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, UniqueConstraint, func

from app.db.base import Base


def _uuid() -> str:
    return str(uuid.uuid4())


#: Canales de bot con vínculo por persona.
CANALES_DE_BOT = ("teams",)

#: Para qué sirve un código de verificación.
PROPOSITOS = ("vincular_bot", "verificar_identificador")


class VinculoDeBot(Base):
    __tablename__ = "vinculos_de_bot"
    __table_args__ = (
        UniqueConstraint("organization_id", "canal", "tenant_id", "external_id", name="uq_vinculo_de_bot_identidad"),
        UniqueConstraint("organization_id", "canal", "user_id", name="uq_vinculo_de_bot_usuario"),
    )

    id = Column(String(36), primary_key=True, default=_uuid)
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    canal = Column(String(20), nullable=False, default="teams")
    #: Tenant de Microsoft 365 de la actividad (firmado por el Bot Framework).
    tenant_id = Column(String(64), nullable=False)
    #: `from.aadObjectId`: el identificador estable de la persona en Entra ID.
    external_id = Column(String(64), nullable=False, index=True)
    #: Nombre visible en el momento de vincular: solo informativo, nunca identifica.
    display_name = Column(String(200), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    last_seen_at = Column(DateTime(timezone=True), nullable=True)


class CodigoDeVerificacion(Base):
    __tablename__ = "codigos_de_verificacion"

    id = Column(String(36), primary_key=True, default=_uuid)
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    proposito = Column(String(30), nullable=False)
    #: Para `verificar_identificador`: la clave reclamable (p. ej. `SD_INBOUND_ADDRESS`).
    clave = Column(String(80), nullable=True)
    #: El valor que se verifica, normalizado (la dirección, el tenant…).
    valor = Column(String(255), nullable=True)
    #: SHA-256 del código: el código en claro no se guarda.
    huella = Column(String(64), nullable=False, index=True)
    intentos = Column(Integer, nullable=False, default=0)
    expires_at = Column(DateTime(timezone=True), nullable=False, index=True)
    consumed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class IdentificadorVerificado(Base):
    __tablename__ = "identificadores_verificados"
    __table_args__ = (
        UniqueConstraint("organization_id", "clave", "valor", name="uq_identificador_verificado"),
    )

    id = Column(String(36), primary_key=True, default=_uuid)
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    clave = Column(String(80), nullable=False, index=True)
    valor = Column(String(255), nullable=False, index=True)
    #: correo | bot | proveedor | dns
    metodo = Column(String(20), nullable=False)
    verificado_por = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    verificado_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class EnlaceDeEstadoDeProyecto(Base):
    __tablename__ = "enlaces_de_estado_de_proyecto"

    #: Es el `jti` del token firmado.
    id = Column(String(36), primary_key=True, default=_uuid)
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True)
    created_by = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False, index=True)
    revoked_at = Column(DateTime(timezone=True), nullable=True)
    revoked_by = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)


class BiEmbedToken(Base):
    __tablename__ = "bi_embed_tokens"

    #: El `jti` del token firmado.
    id = Column(String(36), primary_key=True, default=_uuid)
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    dashboard_id = Column(String(120), nullable=False)
    #: `sub` del token: un usuario o «anonymous» (sin clave ajena a propósito).
    subject = Column(String(64), nullable=True)
    issued_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False, index=True)
    revoked_at = Column(DateTime(timezone=True), nullable=True)
    revoked_by = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
