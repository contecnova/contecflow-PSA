"""service_desk.cmdb models — split from the former 1385-LOC god-file."""

from sqlalchemy import Column, String, DateTime, ForeignKey, Text, Boolean, Enum, Integer, UniqueConstraint, false
from sqlalchemy.orm import relationship, validates
from sqlalchemy.sql import func
import uuid
from app.db.base import Base


from app.models.service_desk._enums import CIRelationType, CIStatus, CIType
from app.models.fichas import Ficha

#: Entornos de un CI y cómo los escriben las nubes, los agentes y los ficheros importados (PENDIENTE 84). Sin unificar,
#: «prod» y «production» salían como dos entornos en las métricas y sin traducir en la pantalla.
ENTORNOS_DE_CI: dict[str, tuple[str, ...]] = {
    "production": ("prod", "pro", "prd", "live"),
    "staging": ("pre", "preprod", "pre-production", "stage", "stg", "uat"),
    "test": ("testing", "qa"),
    "development": ("dev", "develop"),
    "dr": ("disaster-recovery",),
}
_ENTORNO_UNICO = {alias: entorno for entorno, aliases in ENTORNOS_DE_CI.items() for alias in (entorno, *aliases)}


def entorno_de_ci(valor):
    """El entorno con su clave única; uno propio de la empresa se queda como está."""
    texto = str(valor or "").strip()
    return _ENTORNO_UNICO.get(texto.lower(), texto) or None


class ConfigurationItem(Base):
    __tablename__ = "sd_configuration_items"
    __ficha__ = Ficha("ci", "cmdb.ver")  # PENDIENTE 40: ficha enlazable a documentos

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)  # audit #7
    is_active = Column(Boolean, default=True, nullable=False, server_default="1", index=True)  # audit #36 soft-delete
    code = Column(String(30), nullable=False)  # unique per-tenant (ver __table_args__)
    name = Column(String(255), nullable=False)
    ci_type = Column(Enum(CIType), nullable=False)
    # Clase propia de la empresa (`sd_ci_classes.key`, migracion 174); `ci_type`
    # es su clase base. Vacio: la clase es la base.
    ci_class = Column(String(50), nullable=True, index=True)
    status = Column(Enum(CIStatus), default=CIStatus.operational)
    description = Column(Text, nullable=True)

    project_id = Column(String(36), ForeignKey("projects.id", ondelete="SET NULL"), nullable=True, index=True)
    owner_user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    environment = Column(String(50), nullable=True)

    version = Column(String(50), nullable=True)
    location = Column(String(255), nullable=True)
    vendor = Column(String(100), nullable=True)

    sla_policy_id = Column(String(36), ForeignKey("sd_sla_policies.id", ondelete="SET NULL"), nullable=True, index=True)

    # PENDIENTE 54 (migración 289): zona de seguridad IEC 62443-3-2 (`cmdb_zonas`); una sola por CI.
    zona_id = Column(String(36), ForeignKey("cmdb_zonas.id", ondelete="SET NULL"), nullable=True, index=True)

    criticality = Column(String(20), default="medium")
    notes = Column(Text, nullable=True)

    # Red y atributos por clase (JSON). Antes vivian en `cmdb_items`.
    ip_address = Column(String(45), nullable=True)
    hostname = Column(String(200), nullable=True)
    attributes = Column(Text, nullable=True)

    # Descubrimiento y deriva: lo escribe la reconciliacion (services/cmdb).
    external_id = Column(String(255), nullable=True, index=True)
    discovery_provider = Column(String(50), nullable=True)  # tipo: aws | kubernetes | agent...
    discovery_provider_id = Column(String(36), ForeignKey("cmdb_discovery_providers.id", ondelete="SET NULL"), nullable=True, index=True)
    last_discovered_at = Column(DateTime(timezone=True), nullable=True)
    is_discovered = Column(Boolean, default=False, nullable=False, server_default=false())
    config_hash = Column(String(64), nullable=True)
    drift_detected_at = Column(DateTime(timezone=True), nullable=True)
    baseline_attributes = Column(Text, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # audit #38: unique per-tenant
    __table_args__ = (
        UniqueConstraint("organization_id", "code", name="uq_sd_ci_code_per_org"),
    )

    @validates("environment")
    def _unifica_entorno(self, _campo, valor):
        return entorno_de_ci(valor)

    project = relationship("Project", foreign_keys=[project_id])
    owner = relationship("User", foreign_keys=[owner_user_id])
    sla_policy = relationship("SLAPolicy")

class CIRelation(Base):
    __tablename__ = "sd_ci_relations"

    id            = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)  # audit #7
    source_ci_id  = Column(String(36), ForeignKey("sd_configuration_items.id", ondelete="CASCADE"), nullable=False, index=True)
    target_ci_id  = Column(String(36), ForeignKey("sd_configuration_items.id", ondelete="CASCADE"), nullable=False, index=True)
    relation_type = Column(Enum(CIRelationType), nullable=False)
    notes         = Column(String(255), nullable=True)
    created_at    = Column(DateTime(timezone=True), server_default=func.now())

    source_ci = relationship("ConfigurationItem", foreign_keys=[source_ci_id])
    target_ci = relationship("ConfigurationItem", foreign_keys=[target_ci_id])


class CIClassField(Base):
    """Un dato propio de una clase de CI (SO de un servidor, motor de una BD...).

    Auditoria 2026-11: estaban escritos en la pantalla (`CI_TYPE_FIELDS`). Se
    configuran por organizacion; sin filas, la organizacion usa los de fabrica
    (`app/services/service_desk/cmdb_clases.py`). Los valores van en
    `ConfigurationItem.attributes`.
    """
    __tablename__ = "sd_ci_class_fields"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    ci_type = Column(String(30), nullable=False)
    key = Column(String(50), nullable=False)
    label = Column(String(100), nullable=True)   # vacio: la etiqueta traducida de fabrica
    field_type = Column(String(10), nullable=False, default="text")  # text | number | date
    sort_order = Column(Integer, nullable=False, default=0)

    __table_args__ = (
        UniqueConstraint("organization_id", "ci_type", "key", name="uq_sd_ci_class_field"),
    )
