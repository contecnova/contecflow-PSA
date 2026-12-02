"""
BPMN Process Registry — central store for all business processes of the tool,
modelled in BPMN 2.0 XML and editable through the in-app BPMN editor.

Two tables:
  bpmn_processes          — one row per process (name, category, source key, latest_version)
  bpmn_process_versions   — every save creates a new version with the BPMN XML payload
"""
from __future__ import annotations

import enum
import uuid

from sqlalchemy import Boolean, Column, DateTime, Enum, ForeignKey, Index, Integer, String, Text, text
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.db.base import Base


class BPMNProcessStatus(str, enum.Enum):
    draft = "draft"
    published = "published"
    archived = "archived"


class BPMNProcess(Base):
    __tablename__ = "bpmn_processes"
    # Segunda auditoria 2026-11 (#33): la unicidad de la clave estaba solo en
    # codigo (`clave_unica`) y dos altas simultaneas podian duplicarla. El
    # primer indice cubre cada organizacion; como NULL no choca con NULL en
    # PostgreSQL ni en SQLite, el catalogo global lleva el suyo, parcial.
    __table_args__ = (
        Index("uq_bpmn_processes_org_key", "organization_id", "key", unique=True),
        Index("uq_bpmn_processes_key_global", "key", unique=True,
              postgresql_where=text("organization_id IS NULL"),
              sqlite_where=text("organization_id IS NULL")),
    )

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"),
                             nullable=True, index=True)

    # Identity
    key = Column(String(120), nullable=False, index=True)        # stable slug, e.g. "incident_management"
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    category = Column(String(80), nullable=False, index=True)    # incident, change, project, finance, ai-ml…
    icon = Column(String(40), nullable=True)                     # optional emoji/icon hint
    owner = Column(String(200), nullable=True)                   # responsable (texto: rol o persona)
    sla = Column(String(120), nullable=True)                     # plazo objetivo, en texto (p. ej. «3 días hábiles»)
    # Migracion 204 (docs/BPM.md): variables declaradas del proceso, JSON
    # [{name, type, label?, required?, personal?, options?}]. El motor valida el
    # tipo al arrancar y al completar; `personal` las lleva a la copia y a la
    # supresion RGPD.
    variables_schema = Column(Text, nullable=True)

    # Source linkage — when the process is derived from an existing module
    source_kind = Column(String(40), nullable=True)              # "seeded" | "custom"
    source_ref = Column(String(255), nullable=True)              # file path or model class

    # Versioning
    latest_version = Column(Integer, default=1, nullable=False)
    status = Column(Enum(BPMNProcessStatus), default=BPMNProcessStatus.draft, nullable=False)
    is_seeded = Column(Boolean, default=False, nullable=False)   # came from initial inventory
    is_active = Column(Boolean, default=True, nullable=False)

    created_by_user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    versions = relationship(
        "BPMNProcessVersion",
        back_populates="process",
        cascade="all, delete-orphan",
        order_by="BPMNProcessVersion.version.desc()",
    )


class BPMNProcessVersion(Base):
    __tablename__ = "bpmn_process_versions"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)  # audit #7
    process_id = Column(String(36), ForeignKey("bpmn_processes.id", ondelete="CASCADE"),
                        nullable=False, index=True)
    version = Column(Integer, nullable=False)

    bpmn_xml = Column(Text, nullable=False)        # BPMN 2.0 XML
    notes = Column(String(500), nullable=True)     # change description
    is_published = Column(Boolean, default=False, nullable=False)
    published_at = Column(DateTime(timezone=True), nullable=True)
    # Migracion 204: quien publico (segregacion de funciones) y la retirada.
    # Ciclo: borrador -> publicada -> retirada. Una version retirada no arranca
    # instancias nuevas; las que ya corren en ella siguen hasta el final.
    published_by_user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    retired_at = Column(DateTime(timezone=True), nullable=True)
    retired_by_user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)

    created_by_user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    process = relationship("BPMNProcess", back_populates="versions")


# ── Ejecucion ────────────────────────────────────────────────────────────────
# Auditoria 2026-11: /bpm era un editor sin motor. `app/services/bpmn_engine.py`
# ejecuta los diagramas guardados: una instancia por arranque y un paso por
# elemento que la ficha atraviesa.

class BPMNInstance(Base):
    __tablename__ = "bpmn_instances"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    process_id = Column(String(36), ForeignKey("bpmn_processes.id", ondelete="CASCADE"), nullable=False, index=True)
    version = Column(Integer, nullable=False)
    status = Column(String(20), nullable=False, default="running", index=True)  # running | suspended | completed | cancelled | failed
    variables = Column(Text, nullable=True)       # JSON
    error = Column(String(500), nullable=True)
    # Revisión BPM 2026-11-16: el motivo del fallo como código y parámetros,
    # para que la interfaz lo traduzca (`bpm.error_<código>`); `error` queda
    # como texto legible en castellano para logs y clientes de la API.
    error_code = Column(String(60), nullable=True)
    error_params = Column(Text, nullable=True)    # JSON
    started_by_user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    started_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    ended_at = Column(DateTime(timezone=True), nullable=True)
    # Migracion 204: clave de negocio (correlacion de mensajes, busqueda),
    # instancia padre de una actividad de llamada (`callActivity`) y suspension.
    business_key = Column(String(120), nullable=True, index=True)
    parent_instance_id = Column(String(36), ForeignKey("bpmn_instances.id", ondelete="SET NULL"), nullable=True, index=True)
    parent_step_id = Column(String(36), nullable=True)
    suspended_at = Column(DateTime(timezone=True), nullable=True)
    # Migracion 239 (FLUJOS_EN_BPM P4): instancia de un flujo de otro editor que corre en este motor.
    # `origen_tipo` (automatizacion_flujo | disenador_sd) y `origen_id` (flujo o blueprint); el objeto
    # sobre el que corre (p. ej. ticket) y, en las copiadas del motor viejo al retirarlo (P6), de que
    # tabla vienen (`workflow_executions` | `sd_workflow_runs`; mismo id que la fila original).
    origen_tipo = Column(String(30), nullable=True)
    origen_id = Column(String(64), nullable=True)
    objetivo_tipo = Column(String(40), nullable=True)
    objetivo_id = Column(String(64), nullable=True)
    importado_de = Column(String(40), nullable=True)

    __table_args__ = (
        Index("ix_bpmn_instances_origen", "organization_id", "origen_tipo", "origen_id"),
        Index("ix_bpmn_instances_objetivo", "objetivo_tipo", "objetivo_id"),
    )

    steps = relationship("BPMNInstanceStep", back_populates="instance", cascade="all, delete-orphan",
                         order_by="BPMNInstanceStep.created_at")


class BPMNInstanceStep(Base):
    __tablename__ = "bpmn_instance_steps"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    instance_id = Column(String(36), ForeignKey("bpmn_instances.id", ondelete="CASCADE"), nullable=False, index=True)
    element_id = Column(String(120), nullable=False)
    element_type = Column(String(40), nullable=False)
    name = Column(String(255), nullable=True)
    # active: espera (tarea humana, temporizador, union paralela); completed: hecho.
    status = Column(String(20), nullable=False, default="active", index=True)
    candidate_role = Column(String(40), nullable=True)   # de la calle (lane) del diagrama
    # Revisión BPM 2026-11-16: por qué espera el paso. task (tarea humana),
    # decision (compuerta exclusiva sin condiciones: elige una persona),
    # timer (temporizador), join (unión paralela); NULL en los automáticos.
    # Migracion 204: message, subprocess, call, job (accion automatica en cola),
    # retry (reintento programado), incident (fallo tras los reintentos) y
    # approval (solicitud abierta en el motor de aprobaciones).
    wait_kind = Column(String(20), nullable=True)
    due_at = Column(DateTime(timezone=True), nullable=True)   # temporizadores
    arrived = Column(Integer, nullable=False, default=1)      # fichas llegadas (union paralela)
    completed_by_user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    result = Column(Text, nullable=True)          # JSON: variables que aporto quien lo completo
    # Migracion 204: asignacion (persona concreta; candidatos `role:x`,
    # `user:<id>`, `approval:<grupo>`, `team:<cola>` separados por comas), plazo
    # de la tarea (SLA) y su escalado, e intentos de una accion automatica.
    assignee_user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    candidate_groups = Column(String(1000), nullable=True)
    sla_due_at = Column(DateTime(timezone=True), nullable=True, index=True)
    escalated_at = Column(DateTime(timezone=True), nullable=True)
    attempts = Column(Integer, nullable=False, default=0, server_default="0")
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    instance = relationship("BPMNInstance", back_populates="steps")


# ── Retirada del motor viejo de M4 y M5 (migración 239, FLUJOS_EN_BPM P6) ─────
# Una fila por motor viejo: `convivencia` (sus ejecuciones en curso terminan en él; las nuevas
# arrancan en BPMN) o `retirado` (historial copiado a `bpmn_instances` y comprobado fila a fila; sus
# tablas de ejecución quedan como histórico de solo lectura). Tabla del sistema, sin empresa: el
# motor es uno para toda la instalación.

class FlujoMotorViejo(Base):
    __tablename__ = "flujos_motor_viejo"
    # 01-12-2026 (prueba general): exención declarada. Sin ella, `retirada.retirado()`
    # leído desde una petición con empresa lanzaba `TenantIsolationError`, que su
    # `except` convertía en «convivencia» para siempre (el motor viejo nunca constaba
    # retirado dentro de una petición). Solo la escribe el reloj `flujos_retirada`
    # (contexto de sistema) y ninguna ruta la expone entera: `retirada.estado()` da
    # estado, fecha y recuento, nunca `detalle`.
    _tenant_exempt = True
    _tenant_exempt_reason = ("Estado del motor viejo M4/M5 de toda la instalación (dos filas, una por motor): "
                             "no es de ninguna empresa; solo la escribe el reloj de sistema")

    motor = Column(String(4), primary_key=True)           # M4 | M5
    estado = Column(String(12), nullable=False, default="convivencia", server_default="convivencia")
    retirado_at = Column(DateTime(timezone=True), nullable=True)
    copiadas = Column(Integer, nullable=False, default=0, server_default="0")
    comprobadas = Column(Integer, nullable=False, default=0, server_default="0")
    detalle = Column(Text, nullable=True)                  # JSON: lo que no se copió y por qué
    updated_at = Column(DateTime(timezone=True), nullable=True)


# ── Flujos de otros editores en el BPM (migración 227, docs/BPM.md §12) ──────
# Cada definición de flujo de un editor del sistema (aprobaciones, automatizaciones,
# demanda, estados de proyecto, diseñador del service desk, políticas, ciclos de
# ticket) tiene aquí su vínculo con el proceso BPM que la documenta. El proceso es
# de solo lectura en el BPM (`source_kind = "flujo"`): se edita en su editor y se
# vuelve a sincronizar (`app/services/bpm/flujos`).

class BPMFlujoOrigen(Base):
    __tablename__ = "bpm_flujos_origen"
    __table_args__ = (
        Index("uq_bpm_flujos_origen_org_tipo_origen", "organization_id", "tipo", "origen_id", unique=True),
        Index("uq_bpm_flujos_origen_org_proceso", "organization_id", "process_id", unique=True),
        Index("ix_bpm_flujos_origen_org_estado", "organization_id", "estado"),
    )

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    process_id = Column(String(36), ForeignKey("bpmn_processes.id", ondelete="CASCADE"), nullable=False, index=True)
    #: aprobacion | automatizacion_regla | automatizacion_flujo | demanda | estados_proyecto |
    #: disenador_sd | politica | ciclo_ticket (`app/services/bpm/flujos/adaptadores.TIPOS`)
    tipo = Column(String(30), nullable=False)
    origen_id = Column(String(64), nullable=False)
    nombre = Column(String(255), nullable=False)
    #: Huella SHA-256 de la definición normalizada: sin cambio de huella no hay versión nueva.
    huella = Column(String(64), nullable=False)
    #: Versión propia del origen, si la tiene (demanda, diseñador, política); evidencia.
    version_origen = Column(Integer, nullable=True)
    #: Persona responsable de la definición (la que la creó o la mantiene); NULL si el origen no lo guarda.
    responsable_user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    estado = Column(String(12), nullable=False, default="activo", server_default="activo")   # activo | archivado
    archivado_at = Column(DateTime(timezone=True), nullable=True)
    sincronizado_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
