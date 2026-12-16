"""
Document schemas for request/response validation.
"""
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
from enum import Enum
from app.core.topes_de_texto import TextoId, TextoLargo, largo_de_columna
from app.schemas._fechas import MomentoOpcional


class DocumentCategory(str, Enum):
    contract = "contract"
    deliverable = "deliverable"
    proposal = "proposal"
    sop = "sop"
    requirements = "requirements"
    meeting_notes = "meeting_notes"
    legal = "legal"
    other = "other"


class DocumentAccessLevel(str, Enum):
    viewer = "viewer"
    editor = "editor"
    admin = "admin"


class ApprovalStatus(str, Enum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"


# ── Version Schemas ───────────────────────────────────────────────────────

class DocumentVersionOut(BaseModel):
    id: str = Field(..., description="Identificador único de la versión")
    version_num: int = Field(..., description="Número secuencial de la versión")
    file_name: str = Field(..., description="Nombre del archivo subido")
    file_size: Optional[int] = Field(default=None, description="Tamaño del archivo en bytes")
    file_mime_type: Optional[str] = Field(default=None, description="Tipo MIME del archivo")
    change_note: Optional[str] = Field(default=None, description="Nota de cambio asociada a la versión")
    uploader_id: str = Field(..., description="ID del usuario que subió la versión")
    uploader_name: str = Field(..., description="Nombre del usuario que subió la versión")
    created_at: datetime = Field(..., description="Fecha de creación de la versión")
    # download_url is the canonical field used by the frontend.
    # s3_url is kept for backward compatibility (same value).
    download_url: Optional[str] = Field(default=None, description="URL de descarga del archivo")
    s3_url: Optional[str] = Field(default=None, description="URL S3 mantenida por compatibilidad")
    # Gestor documental F1 (docs/DOCUMENTOS.md §5): estado de la versión.
    estado: Optional[str] = Field(default=None, description="borrador, en_aprobacion, vigente u obsoleto")
    vigente_desde: MomentoOpcional = Field(default=None, description="Desde cuándo es la versión vigente")
    huella: Optional[str] = Field(default=None, description="SHA-256 del fichero")

    class Config:
        from_attributes = True


# ── Permission Schemas ─────────────────────────────────────────────────────

class DocumentPermissionOut(BaseModel):
    id: str = Field(..., description="Identificador único del permiso")
    # One of these three identifies the subject of the grant
    user_id: Optional[str] = Field(default=None, description="ID del usuario beneficiario del permiso")
    user_name: Optional[str] = Field(default=None, description="Nombre del usuario beneficiario del permiso")
    role: Optional[str] = Field(default=None, description="Rol al que se concede el permiso")
    department: Optional[str] = Field(default=None, description="Departamento al que se concede el permiso")
    team: Optional[str] = Field(default=None, description="Equipo (users.team) al que se concede el permiso")
    denegar: bool = Field(default=False, description="Excepción: deniega en vez de conceder")
    access_level: DocumentAccessLevel = Field(..., description="Nivel de acceso concedido")
    granted_by_name: Optional[str] = Field(default=None, description="Nombre de quien concedió el permiso")
    granted_at: datetime = Field(..., description="Fecha en que se concedió el permiso")
    expires_at: MomentoOpcional = Field(default=None, description="Fecha de expiración del permiso")

    class Config:
        from_attributes = True


class DocumentPermissionCreate(BaseModel):
    """Grant access to a document. Provide exactly ONE of user_id / role / department."""
    user_id: Optional[str] = Field(default=None, description="ID del usuario al que se concede acceso", max_length=largo_de_columna("document_permissions.user_id"))
    role: Optional[str] = Field(default=None, description="Rol al que se concede acceso (p. ej. pm, team_lead)", max_length=largo_de_columna("document_permissions.role"))
    department: Optional[str] = Field(default=None, description="Departamento al que se concede acceso", max_length=largo_de_columna("document_permissions.department"))
    team: Optional[str] = Field(default=None, description="Equipo (users.team) al que se concede acceso", max_length=largo_de_columna("document_permissions.team"))
    denegar: bool = Field(default=False, description="Excepción: deniega a este sujeto aunque herede acceso")
    access_level: DocumentAccessLevel = Field(..., description="Nivel de acceso a otorgar")
    expires_at: MomentoOpcional = Field(default=None, description="Fecha de expiración del permiso")


# ── Main Document Schemas ──────────────────────────────────────────────────

class DocumentBase(BaseModel):
    title: str = Field(..., min_length=1, max_length=255, description="Título del documento")
    description: Optional[TextoLargo] = Field(default=None, description="Descripción del documento")
    category: DocumentCategory = Field(default=DocumentCategory.other, description="Categoría del documento")
    requires_approval: bool = Field(default=False, description="Indica si el documento requiere aprobación")


class DocumentCreate(DocumentBase):
    project_id: Optional[TextoId] = Field(default=None, description="ID del proyecto asociado al documento")
    client_id: Optional[TextoId] = Field(default=None, description="ID del cliente asociado al documento")
    milestone_id: Optional[TextoId] = Field(default=None, description="ID del milestone asociado al documento")
    # Gestor documental F1: dónde va, de qué tipo es, sus metadatos y su clasificación (D6).
    carpeta_id: Optional[str] = Field(default=None, description="Carpeta (sin ella: la del proyecto, la del cliente o la raíz)", max_length=largo_de_columna("documents.carpeta_id"))
    tipo_id: Optional[str] = Field(default=None, description="Tipo documental (sin él: el de la carpeta o el de la categoría)", max_length=largo_de_columna("documents.tipo_id"))
    metadatos: Optional[dict] = Field(default=None, description="Metadatos, validados contra el tipo")
    clasificacion: Optional[str] = Field(default=None, description="publico, interno, confidencial o restringido", max_length=largo_de_columna("documents.clasificacion"))


class DocumentUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=255, description="Título del documento")
    description: Optional[TextoLargo] = Field(default=None, description="Descripción del documento")
    category: Optional[DocumentCategory] = Field(default=None, description="Categoría del documento")
    requires_approval: Optional[bool] = Field(default=None, description="Indica si requiere aprobación")
    is_archived: Optional[bool] = Field(default=None, description="Indica si el documento está archivado")


class DocumentOut(DocumentBase):
    id: str = Field(..., description="Identificador único del documento")
    project_id: Optional[str] = Field(default=None, description="ID del proyecto asociado")
    client_id: Optional[str] = Field(default=None, description="ID del cliente asociado")
    milestone_id: Optional[str] = Field(default=None, description="ID del milestone asociado")
    # F5 (docs/DOCUMENTOS.md §27.6): las fichas salen de `documentos_enlaces` (la más antigua de
    # cada clase) y la categoría de la clave del tipo; el documento ya no tiene esos atributos.
    task_id: Optional[str] = Field(default=None, description="ID de la tarea asociada")
    ticket_id: Optional[str] = Field(default=None, description="ID del ticket asociado")
    # 13-12-2026: vacío en los documentos que no piden aprobación (antes el listado entero daba 500).
    approval_status: Optional[ApprovalStatus] = Field(default=None, description="Estado de aprobación del documento")
    requires_approval: bool = Field(..., description="Indica si el documento requiere aprobación")
    is_archived: bool = Field(..., description="Indica si el documento está archivado")
    created_by: str = Field(..., description="ID del usuario que creó el documento")
    created_by_name: str = Field(..., description="Nombre del usuario que creó el documento")
    updated_by: Optional[str] = Field(default=None, description="ID del último usuario que actualizó el documento")
    updated_by_name: Optional[str] = Field(default=None, description="Nombre del último usuario que actualizó el documento")
    approved_by: Optional[str] = Field(default=None, description="ID del usuario que aprobó el documento")
    approved_by_name: Optional[str] = Field(default=None, description="Nombre del usuario que aprobó el documento")
    approved_at: MomentoOpcional = Field(default=None, description="Fecha de aprobación del documento")
    created_at: datetime = Field(..., description="Fecha de creación del documento")
    updated_at: MomentoOpcional = Field(default=None, description="Fecha de la última actualización")
    ai_summary: Optional[str] = Field(default=None, description="Resumen generado por IA del documento")
    versions: List[DocumentVersionOut] = Field(default=[], description="Lista de versiones del documento")
    permissions: List[DocumentPermissionOut] = Field(default=[], description="Lista de permisos sobre el documento")
    tags: List[str] = Field(default=[], description="Etiquetas asociadas al documento")
    approval_request: Optional[dict] = Field(default=None, description="Datos de la solicitud de aprobación si existe")
    checkout: Optional[dict] = Field(default=None, description="Reserva para editar vigente: quién, desde y hasta cuándo, y si es tuya")
    # Gestor documental F1 (docs/DOCUMENTOS.md)
    carpeta_id: Optional[str] = Field(default=None, description="Carpeta del documento")
    tipo_id: Optional[str] = Field(default=None, description="Tipo documental")
    clasificacion: Optional[str] = Field(default=None, description="Clasificación propia")
    clasificacion_efectiva: Optional[str] = Field(default=None, description="La más alta de la propia, la de la carpeta, la mínima del tipo y la de la empresa")
    metadatos: dict = Field(default_factory=dict, description="Metadatos del tipo")
    version_vigente: Optional[int] = Field(default=None, description="Número de la versión vigente")
    eliminado_en: MomentoOpcional = Field(default=None, description="En la papelera desde")
    estado_indice: Optional[str] = Field(default=None, description="Estado en el índice de conocimiento (F2)")
    proxima_revision: Optional[str] = Field(default=None, description="Próxima revisión periódica (AAAA-MM-DD)")
    requiere_marca: bool = Field(default=False, description="F5: va con marca de agua; sin URL directa (descarga marcada)")

    class Config:
        from_attributes = True


class DocumentListOut(BaseModel):
    id: str = Field(..., description="Identificador único del documento")
    title: str = Field(..., description="Título del documento")
    category: DocumentCategory = Field(..., description="Categoría del documento")
    is_archived: bool = Field(..., description="Indica si el documento está archivado")
    requires_approval: bool = Field(default=False, description="Indica si el documento requiere aprobación")
    # 13-12-2026: vacío en los documentos que no piden aprobación (antes el listado entero daba 500).
    approval_status: Optional[ApprovalStatus] = Field(default=None, description="Estado de aprobación del documento")
    created_by_name: str = Field(..., description="Nombre del usuario que creó el documento")
    created_at: datetime = Field(..., description="Fecha de creación del documento")
    updated_at: MomentoOpcional = Field(default=None, description="Fecha de la última actualización")
    latest_version: Optional[DocumentVersionOut] = Field(default=None, description="Última versión disponible del documento")
    checkout: Optional[dict] = Field(default=None, description="Reserva para editar vigente (quién y hasta cuándo)")
    # Auditoria 2026-11: los serializadores del listado los calculaban y el esquema los
    # descartaba, asi que las etiquetas, el filtro por etiqueta y la insignia «vN» no salian.
    tags: List[str] = Field(default=[], description="Etiquetas asociadas al documento")
    version_count: int = Field(default=0, description="Número de versiones del documento")
    # Gestor documental F1 (docs/DOCUMENTOS.md)
    carpeta_id: Optional[str] = Field(default=None, description="Carpeta del documento")
    tipo_id: Optional[str] = Field(default=None, description="Tipo documental")
    clasificacion: Optional[str] = Field(default=None, description="Clasificación propia")
    clasificacion_efectiva: Optional[str] = Field(default=None, description="La más alta de la propia, la de la carpeta, la mínima del tipo y la de la empresa")
    metadatos: dict = Field(default_factory=dict, description="Metadatos del tipo")
    version_vigente: Optional[int] = Field(default=None, description="Número de la versión vigente")
    eliminado_en: MomentoOpcional = Field(default=None, description="En la papelera desde")
    estado_indice: Optional[str] = Field(default=None, description="Estado en el índice de conocimiento (F2)")
    proxima_revision: Optional[str] = Field(default=None, description="Próxima revisión periódica (AAAA-MM-DD)")
    requiere_marca: bool = Field(default=False, description="F5: va con marca de agua; sin URL directa (descarga marcada)")

    class Config:
        from_attributes = True


# ── File Upload Schemas ────────────────────────────────────────────────────

class DocumentApprovalPayload(BaseModel):
    status: ApprovalStatus = Field(default=ApprovalStatus.approved, description="Estado final de la aprobación")
    note: Optional[TextoLargo] = Field(default=None, description="Nota o comentario de la decisión de aprobación")
    notes: Optional[TextoLargo] = Field(default=None, description="Notas adicionales sobre la aprobación")


# ── Search/Filter Schemas ──────────────────────────────────────────────────
