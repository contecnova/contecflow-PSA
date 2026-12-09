"""Claves de cifrado por empresa con KMS conectable — PENDIENTE 54 (09-12-2026, migración 288).

Docs: docs/seguridad/cifrado_en_reposo.md. Cifrado de sobres: cada empresa tiene claves de datos (DEK, AES-256)
que se guardan ENVUELTAS por la clave maestra (KEK) de su proveedor: `local` (clave de `.env`, `KMS_LOCAL_MASTER_KEY`),
`aws` (AWS KMS), `azure` (Azure Key Vault) o `gcp` (Google Cloud KMS). La DEK en claro nunca se guarda.

Una versión `activa` por empresa cifra lo nuevo; rotar crea otra versión y deja la anterior `retirada` (sigue
descifrando lo que cifró hasta que se recifra). `huella` es un valor de comprobación (HMAC-SHA256 de un texto fijo
con la DEK) que permite verificar que la clave desenvuelta es la correcta sin revelarla.
"""
from __future__ import annotations

import uuid

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, func

from app.db.base import Base

PROVEEDORES_KMS = ("local", "aws", "azure", "gcp")
ESTADOS_DE_CLAVE = ("activa", "retirada")


class ClaveDeCifrado(Base):
    __tablename__ = "claves_de_cifrado"
    __table_args__ = (UniqueConstraint("organization_id", "version", name="uq_claves_de_cifrado_version"),)

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    version = Column(Integer, nullable=False)
    proveedor = Column(String(20), nullable=False)
    referencia = Column(String(500), nullable=True)                # ARN, URL del Key Vault o recurso de GCP
    dek_envuelta = Column(Text, nullable=False)                    # base64 del sobre que devuelve el KMS
    huella = Column(String(64), nullable=False)
    estado = Column(String(20), nullable=False, default="activa", index=True)
    creada_por_user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    retirada_el = Column(DateTime(timezone=True), nullable=True)
    comprobada_el = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
