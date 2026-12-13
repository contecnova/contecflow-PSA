"""Portal del cliente, bloque 5 (PENDIENTE 76, migración 340; docs/portal/PORTAL_SERVICIO.md §1).

Lo nuevo del «resto» del portal de valor; lo demás se reutiliza (documentos y wiki del portal, búsqueda semántica de
`conocimiento`, reuniones con acta de `reuniones`, marca blanca de `org_brandings`, notificaciones `notifications`):

- `portal_papeles`: papel de un usuario del portal en su empresa (administrador, usuario clave, responsable de
  formación o un grupo propio): manda en el autoservicio, en la asignación de formación por rol y en las alertas.
- `portal_peticiones` (`PET-`): autoservicio (alta y baja de usuarios, servicio del catálogo, horas o bolsa,
  formación, tarea de una reunión) con aprobación interna del cliente cuando toca y resolución del equipo.
- `portal_reservas`: cita pedida al equipo desde la agenda del portal (al confirmarse, reunión de `ai_meetings`).
- `portal_doc_comentarios`: comentarios sobre la documentación compartida (dato personal).
- `portal_integraciones`: avisos a Teams/Slack o a un webhook del cliente (URL y secreto cifrados).
- `portal_api_claves`: claves de API del cliente para su exportación a BI (solo el hash).
- `portal_primer_acceso`: pasos hechos del primer acceso guiado.
- `portal_push`: suscripciones de notificaciones push de la PWA del portal.
"""
from __future__ import annotations

import uuid

from sqlalchemy import (JSON, Boolean, Column, DateTime, ForeignKey, Integer, Numeric, String, Text,
                        UniqueConstraint, func)

from app.db.base import Base
from app.db.texto_cifrado import TextoCifrado
from app.models.fichas import Ficha

TIPOS_DE_PETICION = ("alta_usuario", "baja_usuario", "servicio", "horas", "bolsa", "formacion", "accion_reunion")
ESTADOS_DE_PETICION = ("pendiente_cliente", "pendiente", "en_curso", "hecha", "rechazada", "cancelada")
ESTADOS_DE_RESERVA = ("solicitada", "confirmada", "cancelada", "hecha")
TIPOS_DE_INTEGRACION = ("teams", "slack", "webhook")
EVENTOS_DE_INTEGRACION = ("alerta", "formacion", "peticion", "informe")


def _id():
    return Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))


def _org():
    return Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)


def _cliente():
    return Column(String(36), ForeignKey("clients.id", ondelete="CASCADE"), nullable=False, index=True)


def _usuario_del_portal(nula: bool = True, borrar: str = "SET NULL"):
    return Column(String(36), ForeignKey("client_users.id", ondelete=borrar), nullable=nula, index=True)


class PapelDelPortal(Base):
    """Papel de un usuario del portal en su empresa cliente (uno por fila)."""
    __tablename__ = "portal_papeles"
    __table_args__ = (UniqueConstraint("client_user_id", "papel", name="uq_portal_papeles"),)

    id = _id()
    organization_id = _org()
    client_id = _cliente()
    client_user_id = _usuario_del_portal(nula=False, borrar="CASCADE")
    papel = Column(String(40), nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class PeticionDelPortal(Base):
    """Petición de autoservicio del cliente (`PET-`)."""
    __tablename__ = "portal_peticiones"
    __ficha__ = Ficha("portal_peticion", "clientes.gestionar", ruta="/portal-autoservicio?peticion={id}",
                      codigo="codigo", nombre="titulo")
    __table_args__ = (UniqueConstraint("organization_id", "codigo", name="uq_portal_peticiones_codigo"),)

    id = _id()
    organization_id = _org()
    codigo = Column(String(30), nullable=False)
    client_id = _cliente()
    tipo = Column(String(20), nullable=False, index=True)
    titulo = Column(String(300), nullable=False)
    datos = Column(JSON, nullable=True)                 # lo que pide (nombre y correo del alta, servicio, horas…)
    estado = Column(String(20), nullable=False, default="pendiente", index=True)
    solicitado_por = _usuario_del_portal()
    aprobado_por_cliente = _usuario_del_portal()
    aprobado_cliente_at = Column(DateTime(timezone=True), nullable=True)
    nota_cliente = Column(String(500), nullable=True)
    servicio_id = Column(String(36), ForeignKey("sd_service_items.id", ondelete="SET NULL"), nullable=True)
    horas = Column(Numeric(10, 2), nullable=True)
    importe = Column(Numeric(18, 2), nullable=True)
    moneda = Column(String(3), nullable=True)
    plazo_dias = Column(Integer, nullable=True)
    resuelto_por = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    resuelto_at = Column(DateTime(timezone=True), nullable=True)
    nota_equipo = Column(String(1000), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=True)


class ReservaDelPortal(Base):
    """Cita pedida al equipo desde la agenda del portal."""
    __tablename__ = "portal_reservas"

    id = _id()
    organization_id = _org()
    client_id = _cliente()
    client_user_id = _usuario_del_portal()
    con_user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    motivo = Column(String(300), nullable=False)
    inicio = Column(DateTime(timezone=True), nullable=False, index=True)
    fin = Column(DateTime(timezone=True), nullable=False)
    estado = Column(String(12), nullable=False, default="solicitada", index=True)
    reunion_id = Column(String(36), ForeignKey("ai_meetings.id", ondelete="SET NULL"), nullable=True)
    nota = Column(String(500), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=True)


class ComentarioDeDocumento(Base):
    """Comentario sobre un documento compartido con el cliente (del cliente o del equipo). Dato personal."""
    __tablename__ = "portal_doc_comentarios"

    id = _id()
    organization_id = _org()
    document_id = Column(String(36), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True)
    client_id = _cliente()
    client_user_id = _usuario_del_portal(borrar="CASCADE")
    user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    texto = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class IntegracionDelCliente(Base):
    """Avisos del portal a una herramienta del cliente (Teams, Slack o su webhook)."""
    __tablename__ = "portal_integraciones"

    id = _id()
    organization_id = _org()
    client_id = _cliente()
    tipo = Column(String(10), nullable=False)
    nombre = Column(String(120), nullable=False)
    url = Column(TextoCifrado, nullable=False)
    secreto = Column(TextoCifrado, nullable=True)      # firma HMAC del webhook
    eventos = Column(JSON, nullable=True)
    activa = Column(Boolean, nullable=False, default=True)
    creado_por = _usuario_del_portal()
    ultimo_envio_at = Column(DateTime(timezone=True), nullable=True)
    ultimo_estado = Column(String(20), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class ClaveApiDelCliente(Base):
    """Clave de API del cliente (exportación a su BI). Solo se guarda el hash; se enseña una vez."""
    __tablename__ = "portal_api_claves"

    id = _id()
    organization_id = _org()
    client_id = _cliente()
    nombre = Column(String(120), nullable=False)
    prefijo = Column(String(16), nullable=False, index=True)
    huella = Column(String(64), nullable=False, unique=True)
    creado_por = _usuario_del_portal()
    revocada_at = Column(DateTime(timezone=True), nullable=True)
    ultimo_uso_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class PrimerAcceso(Base):
    """Pasos hechos del primer acceso guiado de un usuario del portal."""
    __tablename__ = "portal_primer_acceso"

    id = _id()
    organization_id = _org()
    client_user_id = Column(String(36), ForeignKey("client_users.id", ondelete="CASCADE"), nullable=False,
                            unique=True)
    pasos = Column(JSON, nullable=True)
    terminado_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class SuscripcionPushDelPortal(Base):
    """Suscripción web push de la PWA del portal (navegador de un usuario del portal)."""
    __tablename__ = "portal_push"

    id = _id()
    organization_id = _org()
    client_user_id = _usuario_del_portal(nula=False, borrar="CASCADE")
    endpoint = Column(Text, nullable=False)
    p256dh = Column(String(255), nullable=False)
    auth = Column(String(255), nullable=False)
    activa = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
