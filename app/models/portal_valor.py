"""Portal de valor del cliente, bloques 1-4 (PENDIENTE 76, migración 330; docs/portal/PORTAL_DE_VALOR.md).

El portal pasa de «servicio» a «valor»: el cliente ve lo conseguido, recibe su informe ejecutivo, aprueba y firma
desde el móvil, paga sus facturas, ve el estado de su servicio y su proyecto en vivo, pregunta a un asistente sobre
SU cuenta y vota peticiones. Lo que ya existía se reutiliza:

- valor publicado, despliegues y salud de la cuenta: el módulo FDE (`app/services/fde/`), sin copiarlos;
- aprobaciones: el motor común (`approval_engine`) con un tipo de aprobador externo (`cliente`): aquí solo la ficha
  de lo que se aprueba y la firma; la decisión es una `approval_decisions` con `approver_client_user_id`;
- mantenimientos (`maintenance_windows`), riesgos (`risks`) y entregas (`deliverables`): columnas nuevas, no tablas;
- ficheros (PDF del informe): siempre `app/services/s3_service.py`, aquí solo la clave y su huella;
- historial: cadena HMAC `audit_logs` (generar, revisar, publicar, enviar, decidir, pagar, votar), sin tablas sueltas.
"""
from __future__ import annotations

import uuid

from sqlalchemy import (JSON, Boolean, Column, Date, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint,
                        func)

from app.db.base import Base
from app.models.fichas import Ficha
from app.models.money import Money

ESTADOS_DE_INFORME = ("borrador", "publicado", "retirado")
MOTORES_DE_INFORME = ("ia", "plantilla")
TIPOS_DE_APROBACION = ("presupuesto", "cambio_alcance", "hito", "acta", "pase_produccion")
ESTADOS_DE_APROBACION = ("pendiente", "aprobada", "rechazada", "retirada")
ESTADOS_DE_PAGO = ("iniciado", "completado", "fallido", "cancelado")
IMPACTOS_DE_MANTENIMIENTO = ("sin_corte", "degradado", "corte")


def _id():
    return Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))


def _org():
    return Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)


def _cliente():
    return Column(String(36), ForeignKey("clients.id", ondelete="CASCADE"), nullable=False, index=True)


class InformeEjecutivo(Base):
    """Informe ejecutivo mensual de un cliente (`INF-`). Borrador → publicado (FDE, un clic) → enviado (programado)."""
    __tablename__ = "portal_informes_ejecutivos"
    __table_args__ = (UniqueConstraint("organization_id", "codigo", name="uq_portal_informes_ejecutivos_codigo"),
                      UniqueConstraint("organization_id", "client_id", "periodo", name="uq_portal_informes_periodo"))

    id = _id()
    organization_id = _org()
    codigo = Column(String(30), nullable=False)
    client_id = _cliente()
    periodo = Column(String(7), nullable=False, index=True)            # AAAA-MM
    estado = Column(String(12), nullable=False, default="borrador", index=True)
    idioma = Column(String(5), nullable=True)
    datos = Column(JSON, nullable=True)                                 # foto de las cifras del mes
    texto = Column(Text, nullable=True)                                 # redacción (IA o plantilla), editable
    motor = Column(String(10), nullable=False, default="plantilla")
    pdf_clave = Column(String(500), nullable=True)                      # clave en el almacén (s3_service)
    pdf_sha256 = Column(String(64), nullable=True)
    generado_at = Column(DateTime(timezone=True), nullable=True)
    generado_por = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    publicado_at = Column(DateTime(timezone=True), nullable=True)
    publicado_por = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    enviar_desde = Column(DateTime(timezone=True), nullable=True)
    enviado_at = Column(DateTime(timezone=True), nullable=True)
    enviados = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=True)


class DestinatarioDeInforme(Base):
    """A quién manda el cliente su informe (lo elige un usuario del portal). Dato personal: retención por ajuste."""
    __tablename__ = "portal_informe_destinatarios"
    __table_args__ = (UniqueConstraint("organization_id", "client_id", "email", name="uq_portal_informe_destinatarios"),)

    id = _id()
    organization_id = _org()
    client_id = _cliente()
    email = Column(String(255), nullable=False)
    nombre = Column(String(255), nullable=True)
    activo = Column(Boolean, nullable=False, default=True)
    creado_por_client_user_id = Column(String(36), ForeignKey("client_users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class AprobacionDelCliente(Base):
    """Lo que el equipo somete a la aprobación del cliente (`APC-`), con su solicitud del motor común y la firma."""
    __tablename__ = "portal_aprobaciones"
    __ficha__ = Ficha("portal_aprobacion", "fde.trabajo", ruta="/fde?pestana=portal&aprobacion={id}",
                      codigo="codigo", nombre="titulo")
    __table_args__ = (UniqueConstraint("organization_id", "codigo", name="uq_portal_aprobaciones_codigo"),)

    id = _id()
    organization_id = _org()
    codigo = Column(String(30), nullable=False)
    client_id = _cliente()
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="SET NULL"), nullable=True, index=True)
    tipo = Column(String(20), nullable=False)
    titulo = Column(String(255), nullable=False)
    descripcion = Column(Text, nullable=True)
    importe = Column(Money, nullable=True)
    moneda = Column(String(3), nullable=True)
    referencia_tipo = Column(String(40), nullable=True)
    referencia_id = Column(String(36), nullable=True)
    documento_id = Column(String(36), ForeignKey("documents.id", ondelete="SET NULL"), nullable=True, index=True)
    approval_request_id = Column(String(36), ForeignKey("approval_requests.id", ondelete="SET NULL"), nullable=True,
                                 index=True)
    esign_envelope_id = Column(String(36), ForeignKey("esign_envelopes.id", ondelete="SET NULL"), nullable=True)
    estado = Column(String(12), nullable=False, default="pendiente", index=True)
    fecha_limite = Column(Date, nullable=True)
    solicitado_por = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    decidido_por_client_user_id = Column(String(36), ForeignKey("client_users.id", ondelete="SET NULL"), nullable=True,
                                         index=True)
    decidido_at = Column(DateTime(timezone=True), nullable=True)
    nota_decision = Column(Text, nullable=True)
    firma = Column(JSON, nullable=True)        # nombre, cargo, IP, agente, huella SHA-256 de lo aprobado, sobre esign
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=True)


class PagoDelPortal(Base):
    """Pago online de una factura por la pasarela configurada (`PAG-`). Nunca datos de tarjeta: los lleva la pasarela."""
    __tablename__ = "portal_pagos"
    __table_args__ = (UniqueConstraint("organization_id", "codigo", name="uq_portal_pagos_codigo"),)

    id = _id()
    organization_id = _org()
    codigo = Column(String(30), nullable=False)
    client_id = _cliente()
    invoice_id = Column(String(36), ForeignKey("invoices.id", ondelete="CASCADE"), nullable=False, index=True)
    client_user_id = Column(String(36), ForeignKey("client_users.id", ondelete="SET NULL"), nullable=True, index=True)
    pasarela = Column(String(30), nullable=False)
    referencia_externa = Column(String(255), nullable=True)
    importe = Column(Money, nullable=False)
    moneda = Column(String(3), nullable=False)
    estado = Column(String(12), nullable=False, default="iniciado", index=True)
    url_pago = Column(String(1000), nullable=True)
    error = Column(String(255), nullable=True)
    completado_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=True)


class VotoDelPortal(Base):
    """Voto de un usuario del portal a una petición de su empresa (uno por persona y petición). Dato personal."""
    __tablename__ = "portal_votos"
    __table_args__ = (UniqueConstraint("feature_request_id", "client_user_id", name="uq_portal_votos"),)

    id = _id()
    organization_id = _org()
    client_id = _cliente()
    feature_request_id = Column(String(36), ForeignKey("feature_requests.id", ondelete="CASCADE"), nullable=False,
                                index=True)
    client_user_id = Column(String(36), ForeignKey("client_users.id", ondelete="CASCADE"), nullable=False, index=True)
    avisado_at = Column(DateTime(timezone=True), nullable=True)   # aviso «ya ha salido» enviado
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
