"""Centro de alertas del portal (PENDIENTE 76, bloque 6; migración 340; docs/portal/PORTAL_SERVICIO.md §2).

Una alerta (`ALR-0001`) es un aviso de seguridad o de servicio que el equipo redacta en el back y que solo llega al
portal tras el circuito obligatorio: borrador → revisión → **aprobación** (motor común `approval_engine`, tipo
`portal_alerta`, con SoD: quien redacta no aprueba) → publicada → caducada o retirada. Al publicarla se resuelven sus
destinatarios (todos, unos clientes, los afectados por la CMDB o los despliegues del FDE, un papel del cliente o
personas) y cada usuario del portal tiene su acuse (`portal_alerta_acuses`: avisada, leída y, si se pide, «medida
aplicada»). El historial de cada cambio de estado va a la cadena HMAC (`audit_logs`), no a tablas sueltas.
"""
from __future__ import annotations

import uuid

from sqlalchemy import (JSON, Boolean, Column, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, func)

from app.db.base import Base
from app.models.fichas import Ficha

TIPOS_DE_ALERTA = ("amenaza", "vulnerabilidad", "phishing", "mantenimiento", "novedad", "buenas_practicas")
GRAVEDADES = ("info", "aviso", "critica")
ESTADOS_DE_ALERTA = ("borrador", "revision", "aprobada", "publicada", "caducada", "retirada")
#: A quién va: todos los clientes, una lista, los afectados (CMDB/despliegues), un papel del cliente o personas.
MODOS_DE_DESTINO = ("todos", "clientes", "afectados", "rol", "personas")
FUENTES_DE_ALERTA = ("propio", "cve", "cert", "fabricante")


def _id():
    return Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))


def _org():
    return Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)


def _usuario():
    return Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)


class AlertaDelPortal(Base):
    """Alerta de seguridad o aviso para los clientes del portal (`ALR-`)."""
    __tablename__ = "portal_alertas"
    __ficha__ = Ficha("portal_alerta", "portal.alertas.gestionar", ruta="/portal-alertas?alerta={id}",
                      codigo="codigo", nombre="titulo")
    __table_args__ = (UniqueConstraint("organization_id", "codigo", name="uq_portal_alertas_codigo"),)

    id = _id()
    organization_id = _org()
    codigo = Column(String(30), nullable=False)
    tipo = Column(String(20), nullable=False, default="novedad", index=True)
    gravedad = Column(String(10), nullable=False, default="info", index=True)
    idioma = Column(String(5), nullable=False, default="es")        # idioma en que se redactó
    titulo = Column(String(300), nullable=False)
    cuerpo = Column(Text, nullable=True)
    pasos = Column(Text, nullable=True)                               # qué tiene que hacer el usuario
    enlaces = Column(JSON, nullable=True)                             # [{"texto", "url"}]
    traducciones = Column(JSON, nullable=True)                        # {idioma: {titulo, cuerpo, pasos}}
    fuente = Column(String(12), nullable=False, default="propio")
    fuente_ref = Column(String(80), nullable=True, index=True)       # CVE-2021-44228, aviso del CERT…
    fuente_url = Column(String(500), nullable=True)
    vigente_desde = Column(DateTime(timezone=True), nullable=True)
    vigente_hasta = Column(DateTime(timezone=True), nullable=True)
    pide_medida = Column(Boolean, nullable=False, default=False)      # pide el acuse «medida aplicada»
    estado = Column(String(12), nullable=False, default="borrador", index=True)
    destino = Column(JSON, nullable=True)                             # {modo, clientes, productos, despliegues, papeles, personas}
    propuesta = Column(JSON, nullable=True)                           # destinatarios propuestos por la fuente (CMDB)
    curso_id = Column(String(36), ForeignKey("training_courses.id", ondelete="SET NULL"), nullable=True)
    approval_request_id = Column(String(36), nullable=True, index=True)
    automatica = Column(Boolean, nullable=False, default=False)       # entró de una fuente (solo borrador)
    creado_por = _usuario()
    enviado_por = _usuario()
    enviado_at = Column(DateTime(timezone=True), nullable=True)
    aprobado_por = _usuario()
    aprobado_at = Column(DateTime(timezone=True), nullable=True)
    nota_aprobacion = Column(Text, nullable=True)
    publicado_por = _usuario()
    publicado_at = Column(DateTime(timezone=True), nullable=True)
    retirado_por = _usuario()
    retirado_at = Column(DateTime(timezone=True), nullable=True)
    motivo_retirada = Column(String(500), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=True)


class AcuseDeAlerta(Base):
    """Acuse de una alerta por un usuario del portal: avisada, leída y medida aplicada. Dato personal."""
    __tablename__ = "portal_alerta_acuses"
    __table_args__ = (UniqueConstraint("alerta_id", "client_user_id", name="uq_portal_alerta_acuses"),)

    id = _id()
    organization_id = _org()
    alerta_id = Column(String(36), ForeignKey("portal_alertas.id", ondelete="CASCADE"), nullable=False, index=True)
    client_id = Column(String(36), ForeignKey("clients.id", ondelete="CASCADE"), nullable=False, index=True)
    client_user_id = Column(String(36), ForeignKey("client_users.id", ondelete="CASCADE"), nullable=False,
                            index=True)
    avisado_at = Column(DateTime(timezone=True), nullable=True)
    leida_at = Column(DateTime(timezone=True), nullable=True)
    aplicada_at = Column(DateTime(timezone=True), nullable=True)
    nota = Column(String(500), nullable=True)                         # lo que dice al marcar «medida aplicada»
    reenvios = Column(Integer, nullable=False, default=0)
    reenviada_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
