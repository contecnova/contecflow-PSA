"""
Document Management API Endpoints.
Handles CRUD operations, versioning, permissions, and file uploads.
Works with both S3 (when configured) and local filesystem storage.
"""
from fastapi import APIRouter, Depends, Query, UploadFile, File, Body, Form, Request, Response
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from typing import Optional
import logging
import mimetypes

from app.core.deps import get_db, get_current_user, requiere_capacidad
from app.core.network import ip_del_cliente
from app.core.config import settings
from app.core.abac_enforce import enforce_abac
from app.core.responses import APIListResponse, APIResponse
from app.models.user import User
from app.models.documents import (
    DocumentCategory, DocumentAccessLevel
)
from app.schemas.documents import (
    DocumentCreate, DocumentUpdate, DocumentOut, DocumentListOut, DocumentVersionOut,
    DocumentPermissionCreate, DocumentPermissionOut, DocumentApprovalPayload
)
from app.services.s3_service import file_storage
from app.services.ai_provider_service import PresupuestoDeIAAgotado, call_ai
from app.services import documents_service as doc_svc
from app.services.documentos import marca_de_agua

from app.services import reserva_de_documentos as _reserva
from app.core.constantes import MAX_TAMANO_DE_PAGINA
from app.core.codigos_de_error import error as error_con_codigo
from app.core.codigos_de_error import error_http

router = APIRouter(prefix="/documents", tags=["documents"])

# PENDIENTE 23 (06-12-2026, decisión del usuario): las rutas de siempre piden `documentos.ver`, como las del gestor
# (`documentos_gestor.py`). Antes bastaba la sesión y el permiso del documento: un externo con una concesión abría el
# documento por la API aunque no tiene la pantalla. Lo sigue decidiendo además el permiso de cada documento. Los
# ficheros (`/file/...`) con el token firmado de su módulo (D-27, p. ej. un justificante de gasto) no cambian.
_LECTOR = requiere_capacidad("documentos.ver")


def _exigir_lector(db: Session, user: User) -> None:
    """Con sesión (sin token de módulo), el fichero de un documento también pide `documentos.ver`."""
    from app.core.capacidades import tiene
    if not tiene(db, user, "documentos.ver"):
        raise error_http(403, "sin_permiso", detail="Access denied")
logger = logging.getLogger(__name__)

# P0-2: MIME type whitelist — blocks executables and dangerous file types
ALLOWED_MIME_TYPES = {
    # Documents
    "application/pdf",
    "application/msword",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/vnd.ms-excel",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "application/vnd.ms-powerpoint",
    "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    "application/vnd.oasis.opendocument.text",
    "application/vnd.oasis.opendocument.spreadsheet",
    "text/plain",
    "text/csv",
    "text/markdown",
    "application/json",
    "application/xml",
    "text/xml",
    # Images
    "image/jpeg",
    "image/png",
    "image/gif",
    "image/webp",
    "image/svg+xml",
    "image/tiff",
    # Video / audio (for meeting recordings)
    "video/mp4",
    "video/webm",
    "audio/mpeg",
    "audio/mp4",
    "audio/webm",
}

ALLOWED_EXTENSIONS = {
    ".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx",
    ".odt", ".ods", ".txt", ".csv", ".md", ".json", ".xml",
    ".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg", ".tiff", ".tif",
    ".mp4", ".webm", ".mp3", ".m4a",
}

BLOCKED_MAGIC_BYTES = {
    b"MZ",          # Windows PE exe/dll
    b"\x7fELF",     # Linux ELF binary
    b"\xfe\xed\xfa\xce",  # macOS Mach-O binary
    b"\xfe\xed\xfa\xcf",  # macOS Mach-O binary (64-bit)
    b"#!/",         # Shell script
    b"#!",          # Shebang
}

BLOCKED_ARCHIVE_EXTENSIONS = {".zip", ".gz", ".tar", ".tgz", ".7z", ".rar"}


_detect_mime_from_magic = doc_svc.detect_mime_from_magic


_validate_upload = doc_svc.validate_upload


# ── Helper Functions ───────────────────────────────────────────────────────

get_document_or_404   = doc_svc.get_document_or_404
check_document_access = doc_svc.check_document_access


serialize_document = doc_svc.serialize_document


# ── CRUD Endpoints ─────────────────────────────────────────────────────────

@router.post("", response_model=APIResponse[DocumentOut], summary="Create document")
def create_document(
    payload: DocumentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(_LECTOR),
):
    """Create new document."""
    enforce_abac(db, current_user, "document", action="create")
    return APIResponse.ok(data=doc_svc.create_document(db, payload, current_user))



@router.get("", response_model=APIListResponse[DocumentListOut], summary="List documents with filters")
def list_documents(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=MAX_TAMANO_DE_PAGINA),
    category: Optional[DocumentCategory] = None,
    tags: Optional[str] = None,
    search: Optional[str] = None,
    project_id: Optional[str] = None,
    is_archived: bool = False,
    carpeta_id: Optional[str] = Query(None, description="Gestor documental: solo los de esta carpeta"),
    tipo_id: Optional[str] = Query(None, description="Gestor documental: solo los de este tipo"),
    clasificacion: Optional[str] = Query(None, description="Gestor documental: clasificación propia"),
    response: Response = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(_LECTOR),
):
    """List documents with optional filters and paginación obligatoria."""
    from app.services.documentos.permisos import mapa as _mapa
    m = _mapa(db, current_user)   # uno para filtrar y serializar (PENDIENTE 60)
    docs_q, total = doc_svc.query_documents(db, current_user, category, tags, search, project_id, is_archived,
                                            carpeta_id=carpeta_id, tipo_id=tipo_id, clasificacion=clasificacion, m=m)
    docs = docs_q.offset((page - 1) * page_size).limit(page_size).all()
    if response is not None:
        response.headers["X-Total-Count"] = str(total)
        response.headers["X-Page"] = str(page)
        response.headers["X-Page-Size"] = str(page_size)
    items = [doc_svc.serialize_doc_list_item(doc, m) for doc in docs]
    return APIListResponse.ok(items=items, total=total, page=page, page_size=page_size)


@router.get("/{doc_id}", response_model=APIResponse[DocumentOut], summary="Get document detail")
def get_document(
    doc_id: str,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(_LECTOR),
):
    """Get document with full details and version history."""
    enforce_abac(db, current_user, "document", doc_id, action="read")
    doc = get_document_or_404(db, doc_id, current_user)
    check_document_access(doc, current_user)
    doc_svc.log_document_view(db, doc.id, current_user.id, ip_del_cliente(request))
    return APIResponse.ok(data=serialize_document(db, doc, current_user))


@router.patch("/{doc_id}", response_model=APIResponse[DocumentOut], summary="Update document metadata")
def update_document(
    doc_id: str,
    payload: DocumentUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(_LECTOR),
):
    """Update document metadata (title, category, etc)."""
    doc = get_document_or_404(db, doc_id, current_user)
    check_document_access(doc, current_user, DocumentAccessLevel.editor)
    _reserva.exigir_libre(doc, current_user)
    return APIResponse.ok(data=doc_svc.update_document(db, doc, payload, current_user))


@router.delete("/{doc_id}", summary="Archive document (soft delete)")
def delete_document(
    doc_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(_LECTOR),
):
    """Soft delete document (mark as archived)."""
    enforce_abac(db, current_user, "document", doc_id, action="delete")
    doc = get_document_or_404(db, doc_id, current_user)
    check_document_access(doc, current_user, DocumentAccessLevel.admin)
    _reserva.exigir_libre(doc, current_user)
    doc_svc.archive_document(db, doc)
    return APIResponse.ok(data={"status": "archived"})


# ── Reserva para editar: check-out / check-in (revisión 2026-11) ──────────────

@router.post("/{doc_id}/checkout", summary="Reservar el documento para editarlo (check-out)")
def checkout_document(doc_id: str, db: Session = Depends(get_db), current_user: User = Depends(_LECTOR)):
    doc = get_document_or_404(db, doc_id, current_user)
    return APIResponse.ok(data=_reserva.reservar(db, doc, current_user))


@router.post("/{doc_id}/checkin", summary="Liberar la reserva (check-in); force=true para quien administra el documento")
def checkin_document(doc_id: str, force: bool = Query(False), db: Session = Depends(get_db),
                     current_user: User = Depends(_LECTOR)):
    doc = get_document_or_404(db, doc_id, current_user)
    _reserva.liberar(db, doc, current_user, forzar=force)
    return APIResponse.ok(data={"checkout": None})


# ── Version Management ─────────────────────────────────────────────────────

@router.post("/{doc_id}/versions", response_model=DocumentVersionOut, summary="Upload new document version")
def upload_version(
    doc_id: str,
    file: UploadFile = File(...),
    change_note: Optional[str] = Form(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(_LECTOR),
):
    """Upload new version of document."""
    doc = get_document_or_404(db, doc_id, current_user)
    check_document_access(doc, current_user, DocumentAccessLevel.editor)
    _reserva.exigir_libre(doc, current_user)

    # Check file size (convert MB to bytes)
    from app.services.settings_service import get_runtime_int
    org_id = getattr(current_user, "organization_id", None)
    _max_mb = get_runtime_int(db, "MAX_FILE_SIZE_MB", org_id) or settings.MAX_FILE_SIZE_MB
    max_file_size_bytes = _max_mb * 1024 * 1024
    from app.core.uploads import read_upload_within_limit_sync
    content = read_upload_within_limit_sync(file, max_file_size_bytes)
    # content already holds the complete file bytes — no need to re-read

    # P0-2: Validate MIME type and magic bytes
    _validate_upload(file.filename or "", file.content_type or "", content)

    # Upload file (S3 when configured, local filesystem otherwise)
    try:
        # 29-11-2026 (revisión multitenant): nombre limpio y la empresa del documento en la ruta.
        from app.core.uploads import safe_filename
        s3_key, file_size = file_storage.upload_file(
            file_content=content,
            file_name=safe_filename(file.filename, fallback="document"),
            document_id=doc_id,
            version_num=len(doc.versions) + 1,
            content_type=file.content_type or "application/octet-stream",
            organization_id=doc.organization_id,
        )
    except ValueError as exc:
        # ValueError aquí indica rechazo del backend de almacenamiento por la
        # entrada (tipo no permitido, key inválido…), por lo que es un error
        # del cliente, no un fallo del servidor.
        logger.warning("Storage rejected upload for doc=%s: %s", doc_id, exc)
        raise error_http(400, "almacenamiento_rechaza_archivo", detail=f"Archivo rechazado por el sistema de almacenamiento: {exc}")

    # Create version record (gestor documental F1: con su huella SHA-256 y su estado)
    import hashlib
    try:
        version = doc_svc.create_document_version(db, doc, doc_id, file, change_note, current_user, s3_key, file_size,
                                                  huella=hashlib.sha256(content).hexdigest())
    except Exception:
        logger.exception("DB write failed for new version of doc=%s; rolling back storage upload", doc_id)
        # Prevent storage/DB split-brain when upload succeeds but DB fails.
        try:
            file_storage.delete_file(s3_key)
        except Exception:
            logger.warning("Failed to cleanup orphaned uploaded file key %s", s3_key, exc_info=True)
        raise

    return DocumentVersionOut(
        id=version.id,
        version_num=version.version_num,
        file_name=version.file_name,
        file_size=version.file_size,
        file_mime_type=version.file_mime_type,
        change_note=version.change_note,
        uploader_id=version.created_by,
        uploader_name=current_user.full_name,
        created_at=version.created_at,
        # F5 (§27.3): sin enlace directo para lo que va con marca de agua.
        download_url=marca_de_agua.url_de_descarga(db, doc, s3_key),
        s3_url=marca_de_agua.url_de_descarga(db, doc, s3_key),
        estado=version.estado, vigente_desde=version.vigente_desde, huella=version.huella,
    )


@router.get("/{doc_id}/versions", response_model=APIListResponse[DocumentVersionOut], summary="Get version history")
def get_versions(
    doc_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(_LECTOR),
):
    """Get all versions of a document."""
    doc = get_document_or_404(db, doc_id, current_user)
    check_document_access(doc, current_user)

    items = [DocumentVersionOut(
        id=v.id,
        version_num=v.version_num,
        file_name=v.file_name,
        file_size=v.file_size,
        file_mime_type=v.file_mime_type,
        change_note=v.change_note,
        uploader_id=v.created_by,
        uploader_name=v.uploader.full_name if v.uploader else "Unknown",
        created_at=v.created_at,
        download_url=marca_de_agua.url_de_descarga(db, doc, v.file_key),
        s3_url=marca_de_agua.url_de_descarga(db, doc, v.file_key),
        estado=v.estado, vigente_desde=v.vigente_desde, huella=v.huella,
    ) for v in doc.versions]
    return APIListResponse.ok(items=items, total=len(items))


# ── Permission Management ──────────────────────────────────────────────────

@router.post("/{doc_id}/permissions", response_model=APIResponse[DocumentPermissionOut], summary="Grant document access")
def add_permission(
    doc_id: str,
    payload: DocumentPermissionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(_LECTOR),
):
    """Grant access to document — by user, role or department (exactly one)."""
    doc = get_document_or_404(db, doc_id, current_user)
    check_document_access(doc, current_user, DocumentAccessLevel.admin)

    perm, user = doc_svc.add_document_permission(db, doc_id, payload, current_user)
    return APIResponse.ok(data=DocumentPermissionOut(
        id=perm.id,
        user_id=perm.user_id,
        user_name=user.full_name if user else None,
        role=perm.role,
        department=perm.department,
        team=perm.team, denegar=bool(perm.denegar),
        access_level=perm.access_level,
        granted_by_name=current_user.full_name,
        granted_at=perm.granted_at,
        expires_at=perm.expires_at,
    ))


@router.get("/{doc_id}/permissions", response_model=APIListResponse[DocumentPermissionOut], summary="List document permissions")
def list_permissions(
    doc_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(_LECTOR),
):
    """List explicit grants on this document."""
    doc = get_document_or_404(db, doc_id, current_user)
    check_document_access(doc, current_user, DocumentAccessLevel.viewer)
    items = doc_svc.list_document_permissions(db, doc_id)
    return APIListResponse.ok(items=items, total=len(items))


@router.delete("/{doc_id}/permissions/{perm_id}", summary="Revoke document access")
def remove_permission(
    doc_id: str,
    perm_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(_LECTOR),
):
    """Revoke user access to document."""
    enforce_abac(db, current_user, "document_permission", perm_id, action="delete")
    doc = get_document_or_404(db, doc_id, current_user)
    check_document_access(doc, current_user, DocumentAccessLevel.admin)

    doc_svc.remove_document_permission(db, doc_id, perm_id, current_user)   # M82: auditado
    return APIResponse.ok(data={"status": "revoked"})


# ── Approval Workflow ──────────────────────────────────────────────────────

@router.post("/{doc_id}/approve", response_model=APIResponse[DocumentOut], summary="Approve document")
def approve_document(
    doc_id: str,
    payload: DocumentApprovalPayload,
    db: Session = Depends(get_db),
    current_user: User = Depends(_LECTOR),
):
    """Approve or reject document — routes through multi-level workflow engine when a workflow is linked."""
    doc = get_document_or_404(db, doc_id, current_user)
    check_document_access(doc, current_user, DocumentAccessLevel.admin)

    return APIResponse.ok(data=doc_svc.approve_document(db, doc, payload, current_user))


@router.post("/{doc_id}/submit-approval", response_model=APIResponse[DocumentOut], summary="Submit document for approval")
def submit_for_approval(
    doc_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(_LECTOR),
):
    """Explicitly open an approval request for a document that requires_approval=True but has no active workflow yet."""
    doc = get_document_or_404(db, doc_id, current_user)
    check_document_access(doc, current_user, DocumentAccessLevel.editor)

    return APIResponse.ok(data=doc_svc.submit_for_approval(db, doc, current_user))


# ── Combined create + upload in one request ────────────────────────────────

@router.post("/upload", summary="Create document and upload file in one step")
def create_and_upload(
    file: UploadFile = File(...),
    title: str = Form(...),
    description: Optional[str] = Form(None),
    category: str = Form("other"),
    project_id: Optional[str] = Form(None),
    client_id: Optional[str] = Form(None),
    task_id: Optional[str] = Form(None),
    ticket_id: Optional[str] = Form(None),
    # F5 (docs/DOCUMENTOS.md §27.6): el hito también se enlaza al subir (pantalla de hito).
    milestone_id: Optional[str] = Form(None),
    requires_approval: bool = Form(False),
    tags: Optional[str] = Form(None),
    change_note: Optional[str] = Form(None),
    carpeta_id: Optional[str] = Form(None),
    tipo_id: Optional[str] = Form(None),
    metadatos: Optional[str] = Form(None, description="JSON con los metadatos del tipo"),
    clasificacion: Optional[str] = Form(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(_LECTOR),
):
    """Create a document record and upload the first file version in a single multipart request."""
    enforce_abac(db, current_user, "document", action="create")
    from app.services.settings_service import get_runtime_int
    _max_mb = get_runtime_int(db, "MAX_FILE_SIZE_MB", getattr(current_user, "organization_id", None)) or settings.MAX_FILE_SIZE_MB
    max_bytes = _max_mb * 1024 * 1024
    from app.core.uploads import read_upload_within_limit_sync
    content = read_upload_within_limit_sync(file, max_bytes)

    # P0-2: Validate MIME type and magic bytes
    _validate_upload(file.filename or "", file.content_type or "", content)

    # Validate category
    try:
        DocumentCategory(category)
    # intentional: best-effort fallback, log noise outweighs diagnostic value
    except ValueError:
        pass
    # Gestor documental F1: los metadatos llegan como JSON en el formulario.
    metadatos_dict = None
    if metadatos:
        import json as _json
        try:
            metadatos_dict = _json.loads(metadatos)
        except ValueError:
            raise error_http(422, "documento_metadato_no_valido", campo="metadatos")
        if not isinstance(metadatos_dict, dict):
            raise error_http(422, "documento_metadato_no_valido", campo="metadatos")

    # Upload file
    try:
        # 29-11-2026 (revisión multitenant): nombre limpio y la empresa en la ruta; antes
        # todas las empresas compartían `documents/pending/v1/` con 32 bits de azar.
        from app.core.uploads import safe_filename
        file_key, file_size = file_storage.upload_file(
            file_content=content,
            file_name=safe_filename(file.filename, fallback="document"),
            document_id="pending",
            version_num=1,
            content_type=file.content_type or "application/octet-stream",
            organization_id=db.info.get("organization_id") or getattr(current_user, "organization_id", None),
        )
    except Exception:
        # Fallo upstream del backend de almacenamiento (S3 / FS) — no es un
        # error de la petición del cliente, sino indisponibilidad del servicio.
        logger.exception("File upload to storage failed for user=%s file=%s", current_user.id, file.filename)
        raise error_http(503, "almacenamiento_no_disponible", detail="El servicio de almacenamiento no está disponible temporalmente. Inténtalo de nuevo en unos minutos.")

    return doc_svc.create_and_upload_document(
        db, current_user, file, content, title, description, category,
        project_id, client_id, task_id, ticket_id, requires_approval,
        tags, change_note, file_key, file_size,
        carpeta_id=carpeta_id, tipo_id=tipo_id, metadatos=metadatos_dict, clasificacion=clasificacion,
        milestone_id=milestone_id,
    )


# ── Serve local files ──────────────────────────────────────────────────────

def _documento_del_fichero(db: Session, version, current_user: Optional[User], token_ok: bool):
    """(documento, es de módulo) del fichero, comprobado el acceso; sin sesión ni módulo, (None, False).

    D-27 (docs/DOCUMENTOS.md §28): el fichero de un documento de módulo (p. ej. un justificante de gasto) solo
    sale con el token que firmó su módulo tras comprobar SU permiso; el gestor no lo concede por sesión."""
    doc_de_modulo = doc_svc.documento_de_la_version(db, version)
    es_de_modulo = bool(doc_de_modulo is not None and doc_de_modulo.modulo)
    if es_de_modulo and not token_ok:
        raise error_http(404, "no_encontrado", detail="File not found", que="fichero")
    if current_user is not None and not es_de_modulo:
        _exigir_lector(db, current_user)
        doc = get_document_or_404(db, version.document_id, current_user)
        check_document_access(doc, current_user)  # raises 403 if no access
        return doc, False
    if es_de_modulo:
        # Con solo el token, la descarga corre en la empresa del documento (como la del chat).
        from app.db.session import publicar_empresa
        publicar_empresa(db, doc_de_modulo.organization_id)
        return doc_de_modulo, True
    return None, False


def _bytes_del_fichero(file_key: str) -> bytes:
    try:
        return file_storage.get_file_bytes(file_key)
    except PermissionError:
        raise error_http(403, "sin_permiso", detail="Access denied")
    except FileNotFoundError:
        raise error_http(404, "no_encontrado", detail="File not found", que="fichero")


def _entrega_con_marca(db: Session, current_user: Optional[User], doc_de_la_version, version, content: bytes,
                       file_key: str):
    """(contenido, estado de la marca de agua, nombre, tipo MIME) de lo que se entrega."""
    estado_marca = "no-necesaria"
    mime_type, _ = mimetypes.guess_type(file_key)
    mime_type = mime_type or "application/octet-stream"
    filename = file_key.split("/")[-1]
    if doc_de_la_version is not None:
        if current_user is None and marca_de_agua.necesita(db, doc_de_la_version):
            raise error_http(403, "documento_descarga_directa_no_permitida")
        content, estado_marca, nombre_marcado, mime_marcado = marca_de_agua.preparar_entrega(
            db, current_user, doc_de_la_version, version, content)
        if estado_marca == "marcada-pdf":
            filename, mime_type = nombre_marcado, mime_marcado
    return content, estado_marca, filename, mime_type


@router.get("/file/{file_key:path}", summary="Download / stream a locally stored document file")
def serve_local_file(
    file_key: str,
    request: Request,
    access: Optional[str] = Query(default=None, description="Short-lived scoped access token for this file URL"),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user),
):
    """Serve a file stored on the local filesystem.

    The file_key is the relative path returned by LocalFileStorage (e.g.
    ``documents/{doc_id}/v1/abc123.pdf``).  Not used when S3 is active
    (those URLs are direct pre-signed S3 links).

    Access control: verifies the requesting user has at least viewer access
    to the document that owns this file version.

    Authentication: accepts either the standard session/auth header/cookie
    or a short-lived scoped ``?access=`` token generated with the download URL.
    """
    token_ok = bool(access and doc_svc.resolve_file_access_token(access, file_key))
    if current_user is None and not token_ok:
        raise error_http(401, "no_autenticado", detail="No autenticado")
    from app.services.s3_service import LocalFileStorage
    if not isinstance(file_storage.plataforma, LocalFileStorage):   # PENDIENTE 52: el de la plataforma
        raise error_http(404, "documentos_solo_local", detail="Direct file serving only available in local-storage mode")

    # Verify the file exists and access constraints.
    version = doc_svc.get_version_by_file_key(db, file_key)
    if not version:
        raise error_http(404, "no_encontrado", detail="File not found", que="fichero")
    doc, es_de_modulo = _documento_del_fichero(db, version, current_user, token_ok)
    content = _bytes_del_fichero(file_key)

    # Gestor documental F4 (§26): lo confidencial o superior sale con marca de agua. F5 (§27.3): también
    # imágenes y ofimática (convertida a PDF), y con solo el token del enlace (sin sesión) no se entrega.
    doc_de_la_version = doc if current_user is not None else doc_svc.documento_de_la_version(db, version)
    content, estado_marca, filename, mime_type = _entrega_con_marca(db, current_user, doc_de_la_version, version,
                                                                    content, file_key)

    # Audit trail for file download
    if current_user is not None:
        doc_svc.log_document_download(db, doc.id, current_user.id, ip_del_cliente(request))
    elif es_de_modulo:
        # D-27: la descarga con solo el token de su módulo también queda en la auditoría común.
        doc_svc.log_document_download(db, doc.id, None, ip_del_cliente(request))
    # SVG served inline allows JS execution (XSS); force download for SVG
    disposition = "attachment" if mime_type == "image/svg+xml" else "inline"
    return StreamingResponse(
        iter([content]),
        media_type=mime_type,
        headers={"Content-Disposition": f'{disposition}; filename="{filename}"', "X-Marca-De-Agua": estado_marca},
    )


@router.head("/file/{file_key:path}", summary="Probe metadata for a locally stored document file")
def head_local_file(
    file_key: str,
    access: Optional[str] = Query(default=None, description="Short-lived scoped access token for this file URL"),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user),
):
    """Return metadata headers for a locally stored file without streaming the body."""
    token_ok = bool(access and doc_svc.resolve_file_access_token(access, file_key))
    if current_user is None and not token_ok:
        raise error_http(401, "no_autenticado", detail="No autenticado")
    from app.services.s3_service import LocalFileStorage
    if not isinstance(file_storage.plataforma, LocalFileStorage):   # PENDIENTE 52: el de la plataforma
        raise error_http(404, "documentos_solo_local", detail="Direct file serving only available in local-storage mode")

    version = doc_svc.get_version_by_file_key(db, file_key)
    if not version:
        raise error_http(404, "no_encontrado", detail="File not found", que="fichero")
    if current_user is not None:
        if not token_ok:   # PENDIENTE 23: sin el token firmado, como el GET
            _exigir_lector(db, current_user)
        doc = get_document_or_404(db, version.document_id, current_user)
        check_document_access(doc, current_user)

    file_size = file_storage.get_file_size(file_key)
    if file_size is None:
        raise error_http(404, "no_encontrado", detail="File not found", que="fichero")

    mime_type, _ = mimetypes.guess_type(file_key)
    mime_type = mime_type or "application/octet-stream"
    filename = file_key.split("/")[-1]
    disposition = "attachment" if mime_type == "image/svg+xml" else "inline"

    return Response(
        status_code=200,
        headers={
            "Content-Type": mime_type,
            "Content-Disposition": f'{disposition}; filename="{filename}"',
            "Content-Length": str(file_size),
        },
    )


# ── Documents filtered by entity ──────────────────────────────────────────


@router.get("/by-project/{project_id}", response_model=APIListResponse[DocumentListOut], summary="List documents linked to a project")
def docs_by_project(
    project_id: str,
    archived: bool = False,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=MAX_TAMANO_DE_PAGINA),
    response: Response = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(_LECTOR),
):
    docs_q, total = doc_svc.query_documents(db, current_user, project_id=project_id, is_archived=archived)
    docs = docs_q.offset((page - 1) * page_size).limit(page_size).all()
    if response is not None:
        response.headers["X-Total-Count"] = str(total)
        response.headers["X-Page"] = str(page)
        response.headers["X-Page-Size"] = str(page_size)
    items = [doc_svc.serialize_doc_list_item(doc) for doc in docs]
    return APIListResponse.ok(items=items, total=total, page=page, page_size=page_size)



def _por_ficha(db, current_user, response, page: int, page_size: int, **ficha):
    """F4 (D13): documentos enlazados con una ficha (`documentos_enlaces`), con el permiso único."""
    docs_q, total = doc_svc.query_documents(db, current_user, **ficha)
    docs = docs_q.offset((page - 1) * page_size).limit(page_size).all()
    if response is not None:
        response.headers["X-Total-Count"] = str(total)
        response.headers["X-Page"] = str(page)
        response.headers["X-Page-Size"] = str(page_size)
    return APIListResponse.ok(items=[doc_svc.serialize_doc_list_item(doc) for doc in docs], total=total, page=page,
                              page_size=page_size)


@router.get("/by-client/{client_id}", response_model=APIListResponse[DocumentListOut],
            summary="Documentos enlazados con un cliente (F4, D13)")
def docs_by_client(
    client_id: str,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=MAX_TAMANO_DE_PAGINA),
    response: Response = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(_LECTOR),
):
    return _por_ficha(db, current_user, response, page, page_size, client_id=client_id)


@router.get("/by-milestone/{milestone_id}", response_model=APIListResponse[DocumentListOut],
            summary="Documentos enlazados con un hito (F4, D13)")
def docs_by_milestone(
    milestone_id: str,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=MAX_TAMANO_DE_PAGINA),
    response: Response = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(_LECTOR),
):
    return _por_ficha(db, current_user, response, page, page_size, milestone_id=milestone_id)


@router.get("/by-task/{task_id}", response_model=APIListResponse[DocumentListOut], summary="List documents linked to a task")
def docs_by_task(
    task_id: str,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=MAX_TAMANO_DE_PAGINA),
    response: Response = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(_LECTOR),
):
    docs_q, total = doc_svc.query_documents(db, current_user, task_id=task_id)
    docs = docs_q.offset((page - 1) * page_size).limit(page_size).all()
    if response is not None:
        response.headers["X-Total-Count"] = str(total)
        response.headers["X-Page"] = str(page)
        response.headers["X-Page-Size"] = str(page_size)
    items = [doc_svc.serialize_doc_list_item(doc) for doc in docs]
    return APIListResponse.ok(items=items, total=total, page=page, page_size=page_size)



@router.get("/by-ticket/{ticket_id}", summary="List documents linked to a ticket")
def docs_by_ticket(
    ticket_id: str,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=MAX_TAMANO_DE_PAGINA),
    response: Response = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(_LECTOR),
):
    try:
        docs_q, total = doc_svc.query_documents(db, current_user, ticket_id=ticket_id)
        docs = docs_q.offset((page - 1) * page_size).limit(page_size).all()
        if response is not None:
            response.headers["X-Total-Count"] = str(total)
            response.headers["X-Page"] = str(page)
            response.headers["X-Page-Size"] = str(page_size)
        items = [doc_svc.serialize_doc_list_item(doc) for doc in docs]
        return APIListResponse.ok(items=items, total=total, page=page, page_size=page_size)
    except Exception:
        logger.exception("docs_by_ticket failed for ticket_id=%s", ticket_id)
        if response is not None:
            response.headers["X-Total-Count"] = "0"
            response.headers["X-Page"] = str(page)
            response.headers["X-Page-Size"] = str(page_size)
        return APIListResponse.ok(items=[], total=0, page=page, page_size=page_size)


# ── Tag management ─────────────────────────────────────────────────────────

@router.post("/{doc_id}/tags", summary="Add tag to document")
def add_tag(
    doc_id: str,
    payload: dict = Body(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(_LECTOR),
):
    doc = get_document_or_404(db, doc_id, current_user)
    check_document_access(doc, current_user, DocumentAccessLevel.editor)
    tag_name = (payload.get("tag") or "").strip().lower()
    if not tag_name:
        raise error_http(400, "campo_obligatorio", detail="tag required", campo="tag")
    if tag_name in doc.nombres_de_etiquetas:
        raise error_http(409, "etiqueta_ya_existe", detail="Tag already exists")
    doc_svc.add_tag(db, doc_id, tag_name, usuario_id=current_user.id)
    return APIResponse.ok(data={"ok": True})


@router.delete("/{doc_id}/tags/{tag_name}", summary="Remove tag from document")
def remove_tag(
    doc_id: str,
    tag_name: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(_LECTOR),
):
    enforce_abac(db, current_user, "document_tag", f"{doc_id}:{tag_name}", action="delete")
    doc = get_document_or_404(db, doc_id, current_user)
    check_document_access(doc, current_user, DocumentAccessLevel.editor)
    doc_svc.remove_tag(db, doc_id, tag_name)
    return APIResponse.ok(data={"ok": True})


# ── AI document summary ────────────────────────────────────────────────────

@router.post("/{doc_id}/ai-summary", summary="Generate AI summary for a document")
def ai_summary(
    doc_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(_LECTOR),
):
    """Use the configured AI provider to generate a short summary of the document.

    Only works for text-extractable files (PDF text layer, .txt, .md).
    The latest version is used.
    """
    doc = get_document_or_404(db, doc_id, current_user)
    check_document_access(doc, current_user)

    if not doc.versions:
        raise error_con_codigo(400, "documento_sin_versiones")

    latest = doc.versions[0]
    if not latest.file_key:
        raise error_con_codigo(400, "documento_sin_archivo")
    # Gestor documental F1 (D6): por encima del tope de clasificación no sale a un proveedor externo.
    # PENDIENTE 50: entonces va SOLO al proveedor local (si la empresa tiene uno); sin él, 409 como antes.
    from app.services.documentos.servicio import ia_para_documento
    eleccion = ia_para_documento(db, doc)

    text_content = doc_svc.extract_document_text(latest.file_key, latest.file_name or "", latest.file_mime_type or "")

    if not text_content:
        raise error_con_codigo(422, "documento_sin_texto")

    visual_marker = "[ANALISIS_VISUAL]"
    is_visual_source = isinstance(text_content, str) and text_content.startswith(visual_marker)
    source_payload = text_content.replace(visual_marker, "", 1).strip() if is_visual_source else text_content

    user_prompt = (
        (
            "Genera una descripcion visual panoramica (entre 180 y 320 palabras, en 2-4 parrafos) "
            "a partir del analisis visual proporcionado, indicando: "
            "(1) que tipo de imagen o documento visual parece ser, "
            "(2) que elementos visuales principales contiene, "
            "(3) para que podria servir dentro de un contexto empresarial, "
            "(4) si hay texto parcial OCR, que sugiere de forma general. "
            "Si hay incertidumbre, dilo explicitamente sin inventar detalles. "
            "El objetivo es ayudar a decidir si merece abrir/revisar el archivo completo.\n\n"
            "Analisis visual:\n" + source_payload
        )
        if is_visual_source else
        (
            "Genera un resumen panorámico (entre 250 y 400 palabras, en 3-5 párrafos) "
            "de este documento, indicando: (1) qué tipo de documento es, "
            "(2) cuál es su propósito y a qué área de negocio aplica, "
            "(3) qué temas o secciones cubre a alto nivel, "
            "(4) por qué tendría utilidad consultarlo. "
            "El objetivo es ayudar a alguien a decidir si abrir el documento sin tener que leerlo.\n\n"
            "Documento:\n" + source_payload
        )
    )

    # 18-11-2026: el resumen en el idioma de quien lo pide (antes, castellano
    # fijo en el visual y el idioma del documento en el de texto).
    from app.services.formato_regional import instruccion_de_idioma_para
    _idioma_salida = instruccion_de_idioma_para(db, user_id=current_user.id) + " "
    system_prompt = (
        (
            "Eres un asistente experto en descripcion visual de documentos empresariales. "
            + _idioma_salida +
            "No inventes detalles no soportados por el analisis de entrada; expresa la incertidumbre cuando aplique. "
            "No incluyas datos sensibles ni suposiciones de personas concretas, importes exactos, fechas concretas, "
            "nombres reales de clientes/proveedores o identificadores privados."
        )
        if is_visual_source else
        (
            "Eres un asistente experto en análisis de documentos empresariales. "
            + _idioma_salida +
            "REGLA DE PRIVACIDAD ESTRICTA: NO incluyas en el resumen ningún dato sensible "
            "del contenido — específicamente: nombres propios de personas, importes o cifras "
            "concretas, fechas concretas, números de identificación (NIF/IBAN/IDs), nombres "
            "comerciales de clientes/proveedores específicos, ni transcribas literalmente "
            "cláusulas, condiciones o párrafos. Habla siempre a alto nivel y en términos "
            "genéricos (\"el cliente\", \"el importe pactado\", \"la fecha de vigencia\", etc.). "
            "Si el documento es muy técnico, describe los temas tratados sin reproducir "
            "fórmulas, parámetros o configuraciones específicas."
        )
    )

    try:
        summary_text = call_ai(
            db,
            messages=[{
                "role": "user",
                "content": user_prompt,
            }],
            system=system_prompt,
            module="document_summary",
            user_id=current_user.id,
            max_tokens=settings.AI_MEDIUM_ANSWER_MAX_TOKENS,
            provider_id=eleccion.proveedor.id if eleccion.local else None,
            model=eleccion.modelo if eleccion.local else None,
            respaldo=not eleccion.local,
        )
    except PresupuestoDeIAAgotado:
        raise  # 429 con su mensaje (manejador de app/main.py)
    except Exception:
        # Barrido final 2026-11: el error del proveedor de IA (puede citar parte
        # de la clave) se registra; ya no se devuelve al cliente.
        logger.warning("AI summary failed for doc=%s", doc_id, exc_info=True)
        raise error_http(503, "ia_resumen_no_disponible", detail="AI summary unavailable")

    from app.services.ai_provider_service import es_aviso_de_ia
    if eleccion.local and es_aviso_de_ia(summary_text):
        # PENDIENTE 50: la IA local no respondió; lo confidencial no prueba otra (sin respaldo externo).
        raise error_http(503, "ia_resumen_no_disponible", detail="AI summary unavailable")
    doc_svc.save_ai_summary(db, doc, summary_text)
    return APIResponse.ok(data={"document_id": doc_id, "summary": summary_text})
