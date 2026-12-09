"""Almacenamiento S3 por empresa (PENDIENTE 52, 09-12-2026; migración 284; docs/ALMACENAMIENTO.md).

- `AlmacenDeEmpresa`: dónde escribe la empresa sus ficheros (`plataforma` o `propio`) y con qué cifrado en reposo.
  Las credenciales y el destino (bucket, región, endpoint, claves) NO están aquí: van en el registro de credenciales
  cifrado por empresa (`integration_credentials`, proveedor `almacen_empresa`), nunca en el código ni en el `.env`.
- `MigracionDeAlmacen`: el traslado de los ficheros de la empresa de un destino a otro, con su progreso y su cursor
  (reanudable). Un código legible (`MIG-0001`) en pantalla, nunca el id.

Los cambios de las dos quedan en la cadena de auditoría (`audit_logs`); se borran en cascada con la empresa.
"""
import uuid

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.sql import func

from app.db.base import Base

MODO_PLATAFORMA = "plataforma"
MODO_PROPIO = "propio"
MODOS = (MODO_PLATAFORMA, MODO_PROPIO)


def _id() -> str:
    return str(uuid.uuid4())


class AlmacenDeEmpresa(Base):
    __tablename__ = "almacenes_de_empresa"

    id = Column(String(36), primary_key=True, default=_id)
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False,
                             unique=True, index=True)
    modo = Column(String(20), nullable=False, default=MODO_PLATAFORMA, server_default=MODO_PLATAFORMA)
    #: `AES256` (SSE-S3), `aws:kms` (SSE-KMS, con `kms_key_id` en el registro) o vacío (el del bucket).
    cifrado = Column(String(20), nullable=True)
    verificado_en = Column(DateTime(timezone=True), nullable=True)
    verificacion_ok = Column(Boolean, nullable=True)
    verificacion_detalle = Column(Text, nullable=True)
    updated_by = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class MigracionDeAlmacen(Base):
    __tablename__ = "almacen_migraciones"

    id = Column(String(36), primary_key=True, default=_id)
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False,
                             index=True)
    codigo = Column(String(20), nullable=False)
    origen = Column(String(20), nullable=False)
    destino = Column(String(20), nullable=False)
    #: pendiente | en_curso | terminada | interrumpida | fallida
    estado = Column(String(20), nullable=False, default="pendiente", server_default="pendiente", index=True)
    total = Column(Integer, nullable=False, default=0, server_default="0")
    copiados = Column(Integer, nullable=False, default=0, server_default="0")
    omitidos = Column(Integer, nullable=False, default=0, server_default="0")     # ya estaban en el destino
    retenidos = Column(Integer, nullable=False, default=0, server_default="0")    # bloqueo legal: origen conservado
    fallidos = Column(Integer, nullable=False, default=0, server_default="0")
    #: Cursor: la última versión tratada (por id). Reanudar sigue desde aquí.
    cursor = Column(String(36), nullable=True)
    error = Column(Text, nullable=True)
    creada_por = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    terminada_en = Column(DateTime(timezone=True), nullable=True)

    __table_args__ = (UniqueConstraint("organization_id", "codigo", name="uq_almacen_migraciones_codigo"),)
