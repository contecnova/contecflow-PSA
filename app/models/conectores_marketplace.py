"""Lo que traen los conectores del marketplace (09-12-2026, PENDIENTE 42, migración 279).

Una fila por objeto leído de la fuente (persona, ausencia, candidato, vacante, cliente, factura,
asiento, elemento de trabajo, repositorio, usuario, evento de calendario, archivo de Drive), con lo
justo para usarlo en contecflow (minimización, RGPD art. 5.1.c): código y nombre para la pantalla,
correo solo de personas, fechas, importe y estado. El detalle mínimo de la fuente va en `datos`.

- `user_id`: la persona usuaria de contecflow con ese correo (si la hay).
- `client_id`: el cliente de contecflow conciliado (SAP S/4HANA, NetSuite).

RGPD: la copia (art. 15/20) y la supresión (art. 17) de quien no es usuario (un candidato) van por el
correo (`app/services/conectores_marketplace/rgpd.py`); retención y bloqueo legal por el tipo
`registros_de_conector` (`app/db/bloqueo_legal.py`). Se borra lo que la fuente ya no tiene y todo lo de
una instalación al desinstalarla, salvo bloqueo legal.
"""
import uuid

from sqlalchemy import Column, Date, DateTime, ForeignKey, Index, String, Text, UniqueConstraint
from sqlalchemy.sql import func

from app.db.base import Base
from app.models.money import Money


class RegistroDeConector(Base):
    __tablename__ = "registros_de_conector"
    __table_args__ = (
        UniqueConstraint("instance_id", "entidad", "id_externo", name="uq_registro_de_conector"),
        Index("ix_registros_de_conector_inst_entidad", "instance_id", "entidad"),
    )

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    instance_id = Column(String(36), ForeignKey("integration_instances.id", ondelete="CASCADE"), nullable=False,
                         index=True)
    proveedor = Column(String(40), nullable=False)          # slug del conector
    entidad = Column(String(30), nullable=False)            # persona | ausencia | candidato | vacante | cliente…
    id_externo = Column(String(255), nullable=False)        # id en la fuente (no se enseña)
    codigo = Column(String(120), nullable=True)             # código de negocio de la fuente (nº de cliente…)
    nombre = Column(String(500), nullable=True)
    correo = Column(String(320), nullable=True, index=True)  # solo personas
    user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    client_id = Column(String(36), ForeignKey("clients.id", ondelete="SET NULL"), nullable=True, index=True)
    inicio = Column(Date, nullable=True)
    fin = Column(Date, nullable=True)
    importe = Column(Money, nullable=True)
    moneda = Column(String(3), nullable=True)
    estado = Column(String(80), nullable=True)
    datos = Column(Text, nullable=True)                     # JSON mínimo de la fuente (sin secretos)
    huella = Column(String(64), nullable=True)              # sha256 de lo guardado: sin cambios, sin escritura
    visto_en = Column(DateTime(timezone=True), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
