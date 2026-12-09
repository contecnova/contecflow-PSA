"""
Document Management models – central document repository with versioning and access control.

Gestor documental F1 (30-11-2026, migración 222, docs/DOCUMENTOS.md): árbol de carpetas con
permisos heredados (`DocumentoCarpeta`, `DocumentoPermisoCarpeta`), tipos documentales con
metadatos por empresa (`DocumentoTipo`), enlaces a fichas (`DocumentoEnlace`, D13), papelera,
clasificación (D6) y estados de versión sobre `documents` y `document_versions`.
"""
from sqlalchemy import Column, String, DateTime, Date, ForeignKey, Text, Boolean, Integer, Enum, Index, JSON, UniqueConstraint
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import enum
import uuid
from app.core.timeutil import utcnow_aware
from app.db.base import Base


# ── Enums ──────────────────────────────────────────────────────────────────

class DocumentCategory(str, enum.Enum):
    contract = "contract"
    deliverable = "deliverable"
    proposal = "proposal"
    sop = "sop"
    requirements = "requirements"
    meeting_notes = "meeting_notes"
    legal = "legal"
    other = "other"


class DocumentAccessLevel(str, enum.Enum):
    viewer = "viewer"      # Read-only
    editor = "editor"      # Can edit metadata and upload versions
    admin = "admin"        # Full control including permissions


class ApprovalStatus(str, enum.Enum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"


# ── Main Document ─────────────────────────────────────────────────────────

class Document(Base):
    """
    Central document entity. Can be linked to projects, clients, milestones.
    Supports versioning and granular access control.
    """
    __tablename__ = "documents"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)  # audit #7

    # Metadata
    # D-27 (01-12-2026, migración 257): 500 (los adjuntos del chat llegaban con nombres de hasta 500).
    title = Column(String(500), nullable=False, index=True)
    description = Column(Text, nullable=True)
    # Gestor documental F4 (30-11-2026, migración 226, D13): `category` y las 5 FK de ficha
    # (`project_id`, `client_id`, `milestone_id`, `task_id`, `ticket_id`) ya NO son columnas, y en
    # F5 (docs/DOCUMENTOS.md §27.6) tampoco atributos: la categoría es la clave del tipo documental
    # (`tipo_id`; `documentos.tipos.asignar`/`categoria_de`/`de_la_categoria`) y cada ficha es un
    # enlace en `documentos_enlaces` (`documentos.enlaces.asegurar`/`ficha_de`/`de_la_ficha`).

    # Approval workflow (optional per document)
    requires_approval = Column(Boolean, default=False)
    approval_status = Column(Enum(ApprovalStatus), default=ApprovalStatus.pending)
    approved_by = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    approved_at = Column(DateTime(timezone=True), nullable=True)
    # Link to the active ApprovalRequest in the multi-level approval engine
    approval_request_id = Column(String(36), ForeignKey("approval_requests.id", ondelete="SET NULL"), nullable=True, index=True)

    # Metadata
    is_archived = Column(Boolean, default=False, index=True)
    ai_summary = Column(Text, nullable=True)
    # D-27 (migración 257): puede quedar vacío (lo subió un cliente del portal, o la persona se borró:
    # la clave ajena ya era SET NULL).
    created_by = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    updated_by = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)

    # Timestamps
    # Cierre 01-12-2026: la hora la pone la aplicación (microsegundos). Con sólo
    # `server_default`, SQLite guarda CURRENT_TIMESTAMP con resolución de SEGUNDO y
    # dos adjuntos subidos en el mismo segundo empataban; el desempate por id
    # (uuid4, aleatorio) los listaba en orden al azar («del más antiguo al más
    # nuevo» dejaba de cumplirse). El `server_default` queda para inserciones SQL.
    created_at = Column(DateTime(timezone=True), default=utcnow_aware, server_default=func.now(), index=True)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Reserva para editar (check-out, revisión 2026-11): ver app/services/reserva_de_documentos.py
    checked_out_by = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    checked_out_at = Column(DateTime(timezone=True), nullable=True)
    checkout_expires_at = Column(DateTime(timezone=True), nullable=True)

    # Gestor documental F1 (migración 222, docs/DOCUMENTOS.md). Manda `tipo_id` (F4: sin `category`).
    carpeta_id = Column(String(36), ForeignKey("documentos_carpetas.id", ondelete="SET NULL"), nullable=True, index=True)
    tipo_id = Column(String(36), ForeignKey("documentos_tipos.id", ondelete="SET NULL"), nullable=True, index=True)
    metadatos = Column(JSON, nullable=True)                     # validados contra `tipo.campos`
    clasificacion = Column(String(20), nullable=True)           # propia; la efectiva es el máximo (D6)
    eliminado_en = Column(DateTime(timezone=True), nullable=True, index=True)   # papelera
    eliminado_por = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    eliminado_lote = Column(String(36), nullable=True, index=True)   # lo que se tiró junto (carpeta)
    # Enganche de F2 (pendiente/indexado/fallido; F5 `transcripcion_pendiente`, 23 caracteres: 30 desde la migración 282).
    estado_indice = Column(String(30), nullable=True)
    proxima_revision = Column(Date, nullable=True, index=True)  # revisión periódica del tipo
    revision_avisada_en = Column(DateTime(timezone=True), nullable=True)
    disposicion_pendiente_desde = Column(DateTime(timezone=True), nullable=True)
    conservar_hasta = Column(Date, nullable=True)               # decisión de disposición «conservar»
    # D-27 (01-12-2026, migración 257; docs/DOCUMENTOS.md §28): documento PROPIEDAD DE UN MÓDULO
    # (`gastos`, `cuaderno`, `chat`, `chat_portal`, `chat_en_vivo`, `portal_cliente`, `proveedores`).
    # Vacío: documento del gestor. Con módulo no sale en las listas, la búsqueda, el índice de
    # conocimiento, la papelera ni las carpetas del gestor; su permiso lo decide el módulo
    # (`app/services/documentos/adjuntos.py`).
    modulo = Column(String(30), nullable=True, index=True)
    # D-27 (migración 257): fin de vigencia del documento (certificados, pólizas, acuerdos). Lo usan la
    # caducidad de los documentos de proveedor y su retención (`bloqueo_legal.TIPOS["supplier_documents"]`).
    caduca_en = Column(Date, nullable=True, index=True)

    # Relationships
    creator = relationship("User", foreign_keys=[created_by], primaryjoin="Document.created_by == User.id")  # unidireccional: nadie navega la inversa (PENDIENTE 55)
    updater = relationship("User", foreign_keys=[updated_by], primaryjoin="Document.updated_by == User.id")  # unidireccional: nadie navega la inversa (PENDIENTE 55)
    approver = relationship("User", foreign_keys=[approved_by], primaryjoin="Document.approved_by == User.id")  # unidireccional: nadie navega la inversa (PENDIENTE 55)
    checkout_user = relationship("User", foreign_keys=[checked_out_by], primaryjoin="Document.checked_out_by == User.id")
    # audit #56-57: versions/permissions/tags iterados SIEMPRE en _serialize_doc (documents_service.py)
    # → selectin colapsa N×3 queries en 3 IN-loads al listar documentos.
    versions = relationship("DocumentVersion", back_populates="document", cascade="all, delete-orphan", order_by="DocumentVersion.version_num.desc()", lazy="selectin")
    permissions = relationship("DocumentPermission", back_populates="document", cascade="all, delete-orphan", lazy="selectin")
    # D-26 (01-12-2026, migración 244): las etiquetas libres viven en `etiquetas` + `etiquetas_enlaces`
    # (`app/models/etiquetas.py`; servicio `app/services/etiquetas.py`). Solo lectura: se escriben con el servicio.
    etiquetas_enlaces = relationship("EtiquetaEnlace", viewonly=True, lazy="selectin",
                                     primaryjoin="Document.id == foreign(EtiquetaEnlace.documento_id)")
    carpeta = relationship("DocumentoCarpeta", foreign_keys=[carpeta_id])
    tipo = relationship("DocumentoTipo", foreign_keys=[tipo_id])
    enlaces = relationship("DocumentoEnlace", back_populates="document", cascade="all, delete-orphan",
                           lazy="selectin")

    @property
    def nombres_de_etiquetas(self) -> list[str]:
        """Los nombres de sus etiquetas libres (D-26), en el orden en que se pusieron."""
        enlaces = sorted(self.etiquetas_enlaces or [], key=lambda e: (e.created_at is None, e.created_at, e.id))
        return [e.etiqueta.nombre for e in enlaces if e.etiqueta is not None]

    def __repr__(self) -> str:
        return f"<Document id={self.id!r} title={self.title!r}>"


# ── Document Version ───────────────────────────────────────────────────────

class DocumentVersion(Base):
    """
    Immutable version history. Each upload creates a new version.
    Stores S3 file key for retrieval.
    """
    __tablename__ = "document_versions"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)  # audit #7
    document_id = Column(String(36), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True)

    # Version number (1, 2, 3, ...)
    version_num = Column(Integer, nullable=False)

    # File metadata (D-27, migración 257: anchos de los adjuntos de los módulos)
    file_key = Column(String(800), nullable=False)  # S3 object key (not full URL)
    file_name = Column(String(500), nullable=False)
    file_size = Column(Integer, nullable=True)  # bytes
    file_mime_type = Column(String(160), nullable=True)  # e.g., application/pdf
    # D-27 (migración 257): en qué almacén está `file_key`: `documentos` (`s3_service.file_storage`,
    # el de siempre) o `chat` (`collaboration._storage`, el de los chats). Así los adjuntos que
    # pasaron al gestor siguen con sus bytes donde estaban (no se copian).
    almacen = Column(String(20), nullable=False, default="documentos", server_default="documentos")

    # Pre-signed URL (generated on-demand, expires in 24 hours)
    s3_url = Column(String(1000), nullable=True)
    s3_url_expires_at = Column(DateTime(timezone=True), nullable=True)

    # Change tracking
    change_note = Column(Text, nullable=True)  # Why this version was uploaded (D-27, 257: texto libre, como las notas del chat)
    # D-27 (migración 257): vacío si la subió un cliente del portal o la persona se borró (SET NULL).
    created_by = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)

    # Gestor documental F1: estado de la versión (borrador, en_aprobacion, vigente, obsoleto).
    # Solo una vigente por documento; aprobarla pasa la anterior a obsoleta.
    estado = Column(String(20), nullable=False, default="vigente", server_default="vigente", index=True)
    vigente_desde = Column(DateTime(timezone=True), nullable=True)
    obsoleto_desde = Column(DateTime(timezone=True), nullable=True)
    huella = Column(String(64), nullable=True)                  # SHA-256 del fichero
    enviada_por = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    aprobada_por = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    aprobada_en = Column(DateTime(timezone=True), nullable=True)

    # Relationships
    document = relationship("Document", back_populates="versions")
    uploader = relationship("User", foreign_keys=[created_by])  # unidireccional: nadie navega la inversa (PENDIENTE 55)

    def __repr__(self) -> str:
        return f"<DocumentVersion id={self.id!r} version_num={self.version_num!r}>"


# ── Document Permission ────────────────────────────────────────────────────

class DocumentPermission(Base):
    """
    Granular access control. Three subject types (exactly one is set per row):
      - user_id: a single user
      - role: a UserRole (e.g. "pm" → all PMs)
      - department: a free-text department name (matches User.department)
    Three access levels: viewer, editor, admin.
    """
    __tablename__ = "document_permissions"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)  # audit #7
    document_id = Column(String(36), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True)

    # Subject — exactly one of these three is populated.
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    role = Column(String(40), nullable=True, index=True)
    department = Column(String(100), nullable=True, index=True)
    # Gestor documental F1: equipo (`users.team`) como cuarto sujeto y la excepción que
    # deniega (gana a lo heredado de la carpeta y a los accesos implícitos; docs/DOCUMENTOS.md §3).
    team = Column(String(100), nullable=True, index=True)
    denegar = Column(Boolean, nullable=False, default=False, server_default="0")

    # Access level
    access_level = Column(Enum(DocumentAccessLevel), nullable=False)

    # Audit
    granted_by = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    granted_at = Column(DateTime(timezone=True), server_default=func.now())
    expires_at = Column(DateTime(timezone=True), nullable=True)  # Temporary access

    # Relationships
    document = relationship("Document", back_populates="permissions", foreign_keys=[document_id])
    user = relationship("User", foreign_keys=[user_id])  # unidireccional: nadie navega la inversa (PENDIENTE 55)
    grantor = relationship("User", foreign_keys=[granted_by])  # unidireccional: nadie navega la inversa (PENDIENTE 55)

    __table_args__ = (
        Index('ix_doc_perm_document_user', 'document_id', 'user_id'),
        Index('ix_doc_perm_document_role', 'document_id', 'role'),
        Index('ix_doc_perm_document_department', 'document_id', 'department'),
    )

    def __repr__(self) -> str:
        return f"<DocumentPermission id={self.id!r}>"


# ── Document Tag ───────────────────────────────────────────────────────────

# `DocumentTag` (`document_tags`) se retiró el 01-12-2026 (D-26, migración 244): cada etiqueta de un
# documento es un enlace de la etiqueta común (`etiquetas`, ámbito `libre`, contexto `documentos`).


# ── Document Access Log ───────────────────────────────────────────────────

# `DocumentAccessLog` (`document_access_logs`) se retiró el 30-11-2026 (D-15, migración 243): cada
# vista o descarga es una entrada de la auditoría común encadenada (`audit_logs`, resource
# `documents`, acción VIEW | DOWNLOAD; `documents_service.log_document_view/download`).


# ── Gestor documental F1 (30-11-2026, migración 222, docs/DOCUMENTOS.md) ─────

class DocumentoTipo(Base):
    """Tipo documental de una empresa: nombre traducible, metadatos definibles y políticas.

    Sustituye al enum fijo `DocumentCategory` (los 8 valores se siembran como tipos con la
    misma `clave`, así los flujos de aprobación por categoría siguen encontrándose).
    `campos` es la lista de metadatos: `{clave, tipo, obligatorio, opciones, etiquetas{es,en,zh}}`.
    """
    __tablename__ = "documentos_tipos"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    clave = Column(String(60), nullable=False)
    nombres = Column(JSON, nullable=False)                      # {es, en, zh}
    descripciones = Column(JSON, nullable=True)                 # {es, en, zh}
    campos = Column(JSON, nullable=True)                        # [{clave, tipo, obligatorio, opciones, etiquetas}]
    clasificacion_minima = Column(String(20), nullable=True)
    retencion_dias = Column(Integer, nullable=True)
    disposicion = Column(String(20), nullable=False, default="papelera", server_default="papelera")
    requiere_aprobacion = Column(Boolean, nullable=False, default=False, server_default="0")
    flujo_aprobacion_id = Column(String(36), ForeignKey("approval_workflows.id", ondelete="SET NULL"), nullable=True)
    revision_meses = Column(Integer, nullable=True)
    activo = Column(Boolean, nullable=False, default=True, server_default="1")
    orden = Column(Integer, nullable=False, default=0, server_default="0")
    # D-27 (migración 257): tipo de sistema de un módulo (los adjuntos que el módulo guarda en el gestor:
    # justificante de gasto, adjunto del cuaderno, del chat, documento del portal, certificado de
    # proveedor…). Lo crea y mantiene `app/services/documentos/adjuntos.py`; no sale en la lista de
    # tipos del gestor ni se edita desde allí.
    modulo = Column(String(30), nullable=True, index=True)
    created_by = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    __table_args__ = (UniqueConstraint("organization_id", "clave", name="uq_documentos_tipos_org_clave"),)

    def __repr__(self) -> str:
        return f"<DocumentoTipo clave={self.clave!r}>"


class DocumentoCarpeta(Base):
    """Carpeta del árbol. `ruta` materializada (`/id/id/…/id/`) para heredar y filtrar.

    `hereda_permisos=False` corta la herencia: desde aquí hacia abajo solo cuentan las
    concesiones de esta carpeta y de las de debajo. `entidad`/`entidad_id` marcan la carpeta
    de la empresa (`organizacion`), los contenedores (`proyectos`, `clientes`) y la de una
    ficha (`project`, `client`): únicas por empresa.
    """
    __tablename__ = "documentos_carpetas"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    padre_id = Column(String(36), ForeignKey("documentos_carpetas.id", ondelete="CASCADE"), nullable=True, index=True)
    nombre = Column(String(255), nullable=False)
    ruta = Column(String(2000), nullable=False, index=True)
    profundidad = Column(Integer, nullable=False, default=0, server_default="0")
    tipo_por_defecto_id = Column(String(36), ForeignKey("documentos_tipos.id", ondelete="SET NULL"), nullable=True)
    clasificacion = Column(String(20), nullable=True)           # vacía: la hereda
    retencion_dias = Column(Integer, nullable=True)             # vacía: la hereda
    hereda_permisos = Column(Boolean, nullable=False, default=True, server_default="1")
    entidad = Column(String(30), nullable=True)
    entidad_id = Column(String(36), nullable=True)
    eliminado_en = Column(DateTime(timezone=True), nullable=True, index=True)
    eliminado_por = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    eliminado_lote = Column(String(36), nullable=True, index=True)
    created_by = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    __table_args__ = (
        UniqueConstraint("organization_id", "entidad", "entidad_id", name="uq_documentos_carpetas_org_entidad"),
    )

    def __repr__(self) -> str:
        return f"<DocumentoCarpeta nombre={self.nombre!r}>"


class DocumentoPermisoCarpeta(Base):
    """Concesión sobre una carpeta; vale para ella, sus subcarpetas y sus documentos.

    Mismos sujetos y niveles que `document_permissions` (persona, rol, departamento o
    equipo; lector, editor, administrador) más `denegar` (la excepción).
    """
    __tablename__ = "documentos_permisos"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    carpeta_id = Column(String(36), ForeignKey("documentos_carpetas.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    role = Column(String(40), nullable=True)
    department = Column(String(100), nullable=True)
    team = Column(String(100), nullable=True)
    access_level = Column(Enum(DocumentAccessLevel), nullable=False)
    denegar = Column(Boolean, nullable=False, default=False, server_default="0")
    granted_by = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    granted_at = Column(DateTime(timezone=True), server_default=func.now())
    expires_at = Column(DateTime(timezone=True), nullable=True)

    user = relationship("User", foreign_keys=[user_id])

    def __repr__(self) -> str:
        return f"<DocumentoPermisoCarpeta carpeta={self.carpeta_id!r}>"


class DocumentoFavorito(Base):
    """Documento marcado como favorito por una persona (PENDIENTE 40, 09-12-2026; migración 275).

    Preferencia personal: solo la ve su dueño; se borra en cascada con el documento, con la persona y con la empresa;
    entra en la copia RGPD genérica por `user_id`. Marcar y quitar quedan en la cadena de auditoría."""
    __tablename__ = "documentos_favoritos"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    documento_id = Column(String(36), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        UniqueConstraint("organization_id", "user_id", "documento_id", name="uq_documentos_favoritos"),
    )


class DocumentoEnlace(Base):
    """Enlace de un documento con una ficha (D13): ticket, proyecto, cliente, hito, tarea,
    contrato, artículo, lección, gasto, presupuesto. Las 5 FK de `documents` se copian aquí y
    se mantienen una versión por compatibilidad (su retirada es de F4)."""
    __tablename__ = "documentos_enlaces"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    documento_id = Column(String(36), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True)
    entidad = Column(String(30), nullable=False)
    entidad_id = Column(String(36), nullable=False)
    # D-27 (migración 257): papel del documento en esa ficha (p. ej. en ALM la clase de adjunto:
    # `photo`, `disposal_certificate`, `invoice`, `other`). Vacío: sin papel propio.
    rol = Column(String(30), nullable=True)
    created_by = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    document = relationship("Document", back_populates="enlaces")

    __table_args__ = (
        UniqueConstraint("organization_id", "documento_id", "entidad", "entidad_id", name="uq_documentos_enlaces"),
        Index("ix_documentos_enlaces_entidad", "organization_id", "entidad", "entidad_id"),
    )
