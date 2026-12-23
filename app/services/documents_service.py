from __future__ import annotations
from sqlalchemy.orm import Session
from app.core.codigos_de_error import error
from app.core.config import settings
import hashlib
import io
import shutil
import tempfile
import uuid as _uuid
import zipfile
from app.models.ausencias import DocumentoDeAusencia
from app.models.billing_reports import ApprovalRequest as ARModel
from app.models.clients import Client
from app.models.financial import ProjectMilestone
from app.models.project import Project
from app.models.service_desk import Ticket
from app.models.task import Task
from app.services.documentos import carpetas, enlaces, eventos as _eventos, marca_de_agua, tipos
from app.services.documentos.comun import auditar, empresa_de, tiene_capacidad, validar_clasificacion
from app.services.documentos.enlaces import FK_A_ENTIDAD, QUE, de_la_ficha, fichas_de
from app.services.documentos.permisos import exigir_carpeta, exigir_documento, legibles, mapa as _mapa
from app.services.documentos.tipos import asignar, categoria_de, de_la_categoria
from app.services.etiquetas import con_alguna_libre
from app.services.service_desk.ticket_query_service import escapar_like
from defusedxml import ElementTree as ET
from sqlalchemy.orm import object_session, selectinload
# Devuelve un query filtrable y el total para paginación
def _filtros_de_listado(db, q, carpeta_id, tipo_id, clasificacion, category):
    if carpeta_id:
        q = q.filter(Document.carpeta_id == carpeta_id)
    if tipo_id:
        q = q.filter(Document.tipo_id == tipo_id)
    if clasificacion:
        q = q.filter(Document.clasificacion == clasificacion)
    # Tarea #25: los documentos de ausencias (partes médicos…) no salen en el
    # repositorio general; se ven en su ausencia, con su control de acceso.
    q = q.filter(~Document.id.in_(db.query(DocumentoDeAusencia.document_id)))
    if category:
        # F5 (§27.6): la categoría es la clave del tipo documental.
        q = q.filter(de_la_categoria(category))
    return q


def _filtros_de_ficha(q, fichas: dict):
    """Gestor documental F4 (D13): las lecturas por ficha van por `documentos_enlaces`."""
    for tipo, ficha_id in fichas.items():
        if ficha_id:
            q = q.filter(de_la_ficha(tipo, ficha_id))
    return q


def _filtros_de_texto(q, tags, search):
    if tags:
        # Auditoria 2026-11: se aceptaba y se ignoraba. Coma = cualquiera de las etiquetas.
        nombres = [t.strip() for t in str(tags).split(",") if t.strip()]
        if nombres:
            q = q.filter(Document.id.in_(con_alguna_libre("documento", nombres)))
    if search:
        patron = f"%{escapar_like(search)}%"
        q = q.filter(or_(Document.title.ilike(patron, escape="\\"), Document.description.ilike(patron, escape="\\")))
    return q


def query_documents(db: Session, current_user, category=None, tags=None, search=None, project_id=None, is_archived=False, task_id=None, ticket_id=None,
                    carpeta_id=None, tipo_id=None, clasificacion=None, client_id=None, milestone_id=None, m=None):
    # Gestor documental F1 (30-11-2026): lo de la papelera no se lista aquí (`/documents/papelera`).
    # D-27 (docs/DOCUMENTOS.md §28): ni lo que es propiedad de un módulo (lo lista su módulo).
    q = db.query(Document).filter(Document.is_archived == is_archived, Document.eliminado_en.is_(None),
                                  Document.modulo.is_(None))
    q = _filtros_de_listado(db, q, carpeta_id, tipo_id, clasificacion, category)
    q = _filtros_de_ficha(q, {"project": project_id, "task": task_id, "ticket": ticket_id,
                              "client": client_id, "milestone": milestone_id})
    q = _filtros_de_texto(q, tags, search)
    # Gestor documental F1 (30-11-2026): la regla única de lectura (autor, concesión del documento,
    # herencia de carpeta con excepciones, dirección y proyecto salvo «restringido»), en SQL.
    # Antes: dirección todo; el resto, lo suyo y lo concedido a su persona (ni rol, ni
    # departamento, ni proyecto: la lista y la ficha no coincidían).
    q = q.filter(legibles(db, current_user, m))   # `m`: el mapa que el listado ya cargó (PENDIENTE 60)
    # M82 (auditoría 22-11-2026): la empresa es la del documento (`organization_id`),
    # la misma regla que al abrir uno (`get_document_or_404`); antes el listado la
    # deducía del autor o de cualquiera con permiso y no coincidía con el acceso.
    q = _de_la_empresa(db, q, current_user)
    total = q.count()
    # PENDIENTE 60 (caso 6): el autor y quien subió cada versión, en lote (antes uno por persona distinta).
    q = q.options(selectinload(Document.creator), selectinload(Document.versions).selectinload(DocumentVersion.uploader))
    return q.order_by(Document.created_at.desc()), total

def _reserva_para(doc, user):
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.reserva_de_documentos import para_mostrar
    return para_mostrar(doc, user)


def _reserva_vigente(doc):
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.reserva_de_documentos import vigente
    return vigente(doc)


def _del_gestor(doc, m=None) -> dict:
    # import tardío: ciclo con app.services.documentos.servicio
    from app.services.documentos.servicio import resumen_para_lista
    return resumen_para_lista(doc, m)


def _requiere_marca(doc, m=None) -> bool:
    """F5 (§27.3): ¿llega su clasificación efectiva al umbral de la marca de agua?"""
    db = object_session(doc)
    if db is None:
        return True   # ante la duda, sin enlace directo
    try:
        return marca_de_agua.necesita(db, doc, m)
    except Exception:
        logger.debug("_requiere_marca: excepcion ignorada", exc_info=True)
        return True


def _url_de_descarga(doc, file_key, requiere_marca=None):
    """F5 (§27.3): URL directa (presignada o con token) solo si el documento no va con marca."""
    if not file_key or (_requiere_marca(doc) if requiere_marca is None else requiere_marca):
        return None
    return file_storage.generate_presigned_url(file_key)


def _categoria(doc):
    """F5 (§27.6): la categoría de la API de siempre, desde la clave del tipo documental."""
    return categoria_de(doc)


def _fichas(doc) -> dict:
    """F5 (§27.6): `project_id`, `client_id`, … de la API de siempre, desde los enlaces (D13)."""
    return fichas_de(doc)


# Serializador compacto para listados
def serialize_doc_list_item(doc, m=None):
    latest = doc.versions[0] if doc.versions else None
    requiere_marca = _requiere_marca(doc, m)   # una vez por documento y con el mapa del listado
    return {
        "id": doc.id,
        "title": doc.title,
        "category": _categoria(doc),
        "requires_approval": doc.requires_approval,
        "approval_status": doc.approval_status,
        "is_archived": doc.is_archived,
        "created_by_name": doc.creator.full_name if doc.creator else "Unknown",
        "created_at": str(doc.created_at)[:16] if doc.created_at else None,
        "tags": doc.nombres_de_etiquetas,
        "version_count": len(doc.versions),
        "checkout": _reserva_vigente(doc),
        # Gestor documental F1: carpeta, tipo, clasificación, metadatos y versión vigente.
        **_del_gestor(doc, m),
        "requiere_marca": requiere_marca,
        "latest_version": {
            "id": latest.id,
            "version_num": latest.version_num,
            "file_name": latest.file_name,
            "file_size": latest.file_size,
            "file_mime_type": latest.file_mime_type,
            # F5 (§27.3): sin enlace directo para lo que va con marca de agua (solo la ruta marcada).
            "download_url": _url_de_descarga(doc, latest.file_key, requiere_marca),
            "uploader_id": latest.created_by,
            "uploader_name": latest.uploader.full_name if latest.uploader else "Unknown",
            "created_at": latest.created_at,
            "estado": latest.estado,
        } if latest else None,
    }

"""
Documents service — business logic extracted from documents.py endpoint.
Covers: MIME validation, upload validation, document access checks,
        serialization, and entity-filtered listing helpers.
"""

import logging
from datetime import datetime, timezone, timedelta
from typing import Optional
from app.core.security import decode_token
from app.models.documents import Document
from app.models.documents import DocumentAccessLevel
from app.models.documents import DocumentPermission
from app.models.documents import DocumentVersion
from app.models.documents import ApprovalStatus
from app.models.documents import DocumentCategory
from app.models.user import UserRole
from app.models.user import User
from app.schemas.documents import DocumentOut, DocumentVersionOut, DocumentPermissionOut
from app.services.s3_service import file_storage
from sqlalchemy import or_
from sqlalchemy import and_

logger = logging.getLogger(__name__)

# ── MIME / extension config ───────────────────────────────────────────────────
# Auditoría 2026-08 (P1-8): la validación de subidas se movió a
# app/core/uploads.py. Es una preocupación transversal de seguridad, no de este
# dominio: aquí sólo la usaban los 2 endpoints de documentos, mientras los otros
# 4 endpoints con UploadFile del proyecto improvisaban su propia validación (o
# ninguna). Se re-exporta para no romper a los llamadores ni a los tests que la
# importan desde aquí, pero la implementación única vive en el core.
from app.core.uploads import (  # noqa: F401 — re-export por compatibilidad
    ALLOWED_EXTENSIONS,
    ALLOWED_MIME_TYPES,
    BLOCKED_ARCHIVE_EXTENSIONS,
    BLOCKED_MAGIC_BYTES,
    UploadProfile,
    detect_mime_from_magic,
    read_and_validate_upload,
    validate_upload,
)


# ── Document access helpers ───────────────────────────────────────────────────

def _de_la_empresa(db, q, current_user):
    """M82: documentos de la empresa de quien mira: por `Document.organization_id`
    y, en filas antiguas sin empresa, por la del autor. Sin empresa (y sin ser
    superadmin), ninguno."""
    if current_user is None or getattr(current_user, "is_superadmin", False):
        return q
    org = getattr(current_user, "organization_id", None)
    if not org:
        return q.filter(Document.id.is_(None))
    org_user_ids = db.query(User.id).filter(User.organization_id == org).scalar_subquery()
    return q.filter(or_(Document.organization_id == org,
                        and_(Document.organization_id.is_(None), Document.created_by.in_(org_user_ids))))


def _validar_vinculos(db, current_user, **ids) -> None:
    """M82: proyecto, cliente, tarea y ticket vinculados existen y son de la empresa."""
    modelos = {"project_id": Project, "client_id": Client, "task_id": Task, "ticket_id": Ticket,
               "milestone_id": ProjectMilestone}
    org = getattr(current_user, "organization_id", None)
    for campo, valor in ids.items():
        if not valor or campo not in modelos:
            continue
        m = modelos[campo]
        q = db.query(m.id).filter(m.id == valor)
        if org and not getattr(current_user, "is_superadmin", False) and hasattr(m, "organization_id"):
            q = q.filter(m.organization_id == org)
        if q.first() is None:
            # F5: el nombre de la ficha, el que la interfaz traduce (`proyecto`, `hito`, …).
            raise error(404, "no_encontrado", detail=f"{campo} not found",
                        que=QUE.get(FK_A_ENTIDAD.get(campo, ""), campo.replace("_id", "")))


def get_document_or_404(db, doc_id: str, current_user=None, *, incluir_papelera: bool = False):
    """Fetch a document by id.

    Audit #62: when current_user is supplied and is NOT a superadmin, the
    query is scoped to the user's organization (via Document.created_by ->
    User.organization_id). Returns 404 (not 403) for cross-tenant access
    attempts to avoid leaking existence.
    """
    # D-27 (docs/DOCUMENTOS.md §28): un documento propiedad de un módulo no existe para el gestor.
    q = _de_la_empresa(db, db.query(Document).filter(Document.id == doc_id, Document.modulo.is_(None)), current_user)
    if not incluir_papelera:
        # Gestor documental F1: lo que está en la papelera solo se ve desde la papelera.
        q = q.filter(Document.eliminado_en.is_(None))
    doc = q.first()
    if not doc:
        raise error(404, "no_encontrado", detail="Document not found", que="documento")
    return doc


#: De menos a mas, y el orden ES la jerarquia: la comparacion de niveles se
#: hace por posicion en esta lista.
_NIVELES = [DocumentAccessLevel.viewer, DocumentAccessLevel.editor,
            DocumentAccessLevel.admin]


def _nivel_concedido(doc, user) -> int:
    """La posicion del permiso mas fuerte que aplica a este usuario, o -1.

    Auditoria 2026-09: esto vivia dentro de `check_document_access`, que con
    ello llegaba a complejidad 14. Es una pregunta con nombre propio —«que nivel
    tiene esta persona sobre este documento»— y separarla deja la funcion que
    autoriza en tres lineas legibles.

    Un permiso concede por **uno** de tres sujetos: usuario concreto, rol o
    departamento. Las tres condiciones se comprueban en negativo —«si declara un
    usuario y no es este, fuera»— para que un permiso que declara rol Y
    departamento tenga que cumplir los dos, que es lo que hacia y lo razonable:
    cuanto mas concreto es el permiso, mas condiciones pide.

    Un permiso que no declara ninguno de los tres esta **mal formado** y se
    descarta, no se aplica a todo el mundo. Es la diferencia entre un fallo de
    datos y un agujero.

    Gana el nivel mas alto, no el primero que encaje: si alguien tiene permiso
    de lector por su departamento y de editor por su nombre, es editor.
    """
    rol = user.role.value if hasattr(user.role, "value") else str(user.role)
    departamento = ((user.department or "").strip().lower()
                    if getattr(user, "department", None) else "")
    ahora = datetime.now(timezone.utc)

    mejor = -1
    for permiso in doc.permissions:
        if permiso.user_id and permiso.user_id != user.id:
            continue
        if permiso.role and permiso.role != rol:
            continue
        if permiso.department and permiso.department.strip().lower() != departamento:
            continue
        if not (permiso.user_id or permiso.role or permiso.department):
            continue

        # Las filas guardadas antes de que las fechas llevaran zona se comparan
        # como UTC; sin esto, restar reventaria.
        caduca = (permiso.expires_at
                  if permiso.expires_at is None or permiso.expires_at.tzinfo
                  else permiso.expires_at.replace(tzinfo=timezone.utc))
        if caduca and caduca < ahora:
            continue
        if getattr(permiso, "team", None):
            continue    # el equipo lo resuelve `documentos.permisos` (con sesión)
        if getattr(permiso, "denegar", False):
            return -1   # gestor documental F1: la excepción gana

        mejor = max(mejor, _NIVELES.index(permiso.access_level))
    return mejor


def check_document_access(doc, user, required_level=None) -> None:
    if required_level is None:
        required_level = DocumentAccessLevel.viewer
    # Tarea #25: un documento de una ausencia sigue SU regla (categoría especial
    # de salud: ni un administrador lo abre por /documents si no tiene acceso).
    # import tardío: ciclo con app.services.ausencias.documentos
    from app.services.ausencias.documentos import acceso_por_el_repositorio
    sesion = object_session(doc)
    de_ausencia = acceso_por_el_repositorio(sesion, user, doc.id) if sesion is not None else None
    if de_ausencia is not None:
        if de_ausencia:
            return
        raise error(403, "documento_acceso_insuficiente", detail="Insufficient access level to this document")
    if sesion is None:
        # Sin sesión no se puede heredar de la carpeta: la regla de antes (autor, dirección,
        # concesión directa), que nunca da más que la completa.
        if doc.created_by == user.id or user.role == UserRole.admin:
            return
        if _nivel_concedido(doc, user) >= _NIVELES.index(required_level):
            return
        raise error(403, "documento_acceso_insuficiente", detail="Insufficient access level to this document")
    # Gestor documental F1 (30-11-2026, docs/DOCUMENTOS.md §3): herencia por carpeta, excepciones
    # (denegar), clasificación «restringido» y equipo como sujeto. Misma regla que el listado.
    exigir_documento(sesion, user, doc, required_level)


# ── Serialization ─────────────────────────────────────────────────────────────

def serialize_document(db, doc, user, generate_s3_urls: bool = True):

    visible_perms = [
        p for p in doc.permissions
        if user.role == UserRole.admin or p.user_id == user.id or doc.created_by == user.id
    ]

    versions_out = []
    # F5 (§27.3): lo que va con marca de agua no lleva enlace directo (ni se guarda en caché).
    requiere_marca = _requiere_marca(doc)
    for v in doc.versions:
        s3_url = None
        if generate_s3_urls and v.file_key and requiere_marca:
            if v.s3_url:
                v.s3_url, v.s3_url_expires_at = None, None
                db.add(v)
        elif generate_s3_urls and v.file_key:
            if v.s3_url and v.s3_url_expires_at:
                expires = v.s3_url_expires_at if v.s3_url_expires_at.tzinfo else v.s3_url_expires_at.replace(tzinfo=timezone.utc)
                if datetime.now(timezone.utc) < expires:
                    s3_url = v.s3_url
                else:
                    s3_url = file_storage.generate_presigned_url(v.file_key)
                    v.s3_url = s3_url
                    v.s3_url_expires_at = datetime.now(timezone.utc) + timedelta(hours=settings.DOCUMENTOS_URL_FIRMADA_HORAS)
                    db.add(v)
            else:
                s3_url = file_storage.generate_presigned_url(v.file_key)
                v.s3_url = s3_url
                v.s3_url_expires_at = datetime.now(timezone.utc) + timedelta(hours=settings.DOCUMENTOS_URL_FIRMADA_HORAS)
                db.add(v)
        versions_out.append(DocumentVersionOut(
            id=v.id, version_num=v.version_num, file_name=v.file_name,
            file_size=v.file_size, file_mime_type=v.file_mime_type,
            change_note=v.change_note, uploader_id=v.created_by,
            uploader_name=v.uploader.full_name if v.uploader else "Unknown",
            created_at=v.created_at, download_url=s3_url, s3_url=s3_url,
            estado=v.estado, vigente_desde=v.vigente_desde, huella=v.huella,
        ))
    db.commit()
    gestor = _del_gestor(doc, _mapa(db, user, org=doc.organization_id))
    return DocumentOut(
        **gestor, requiere_marca=requiere_marca,
        id=doc.id, title=doc.title, description=doc.description,
        category=_categoria(doc), **_fichas(doc), requires_approval=doc.requires_approval,
        approval_status=doc.approval_status, is_archived=doc.is_archived,
        created_by=doc.created_by,
        created_by_name=doc.creator.full_name if doc.creator else "Unknown",
        updated_by=doc.updated_by,
        updated_by_name=doc.updater.full_name if doc.updater else None,
        approved_by=doc.approved_by,
        approved_by_name=doc.approver.full_name if doc.approver else None,
        approved_at=doc.approved_at,
        created_at=doc.created_at, updated_at=doc.updated_at,
        ai_summary=doc.ai_summary,
        versions=versions_out,
        permissions=[DocumentPermissionOut(
            id=p.id, user_id=p.user_id,
            user_name=(p.user.full_name if p.user else None),
            role=p.role,
            department=p.department,
            team=p.team, denegar=bool(p.denegar),
            access_level=p.access_level,
            granted_by_name=p.grantor.full_name if p.grantor else None,
            granted_at=p.granted_at, expires_at=p.expires_at,
        ) for p in visible_perms],
        tags=doc.nombres_de_etiquetas,
        approval_request=_serialize_approval_request(db, doc),
        checkout=_reserva_para(doc, user),
    )


def _serialize_approval_request(db, doc) -> Optional[dict]:
    """Serialize current approval workflow state for a document."""
    if not getattr(doc, 'approval_request_id', None):
        return None
    try:
        from app.models.billing_reports import ApprovalRequest, ApprovalDecision as ADec
        ar = db.query(ApprovalRequest).filter(ApprovalRequest.id == doc.approval_request_id).first()
        if not ar:
            return None
        wf = ar.workflow
        steps = sorted(wf.steps, key=lambda s: s.step_order) if wf else []
        current_step_obj = next((s for s in steps if s.step_order == ar.current_step), None)
        decisions = db.query(ADec).filter(ADec.request_id == ar.id).order_by(ADec.decided_at).all()
        return {
            "id": ar.id,
            "status": ar.status,
            "workflow_name": wf.name if wf else None,
            "total_steps": len(steps),
            "current_step": ar.current_step,
            "current_step_name": current_step_obj.name if current_step_obj else None,
            "current_approver_type": current_step_obj.approver_type if current_step_obj else None,
            "current_approver_role": current_step_obj.approver_role if current_step_obj else None,
            "current_approver_user_id": current_step_obj.approver_user_id if current_step_obj else None,
            "current_approver_name": (
                current_step_obj.approver.full_name
                if current_step_obj and current_step_obj.approver else None
            ),
            "requested_at": ar.created_at.isoformat() if ar.created_at else None,
            "completed_at": ar.completed_at.isoformat() if ar.completed_at else None,
            "decisions": [
                {
                    "step_order": d.step_order,
                    "approver_id": d.approver_id,
                    "approver_name": d.approver.full_name if d.approver else None,
                    "decision": d.decision,
                    "note": d.note,
                    "decided_at": d.decided_at.isoformat() if d.decided_at else None,
                }
                for d in decisions
            ],
        }
    except Exception:
        logger.warning("Failed to serialize approval_request for doc %s", doc.id, exc_info=True)
        return None


# ── Entity-list helper ────────────────────────────────────────────────────────

# ── AI summary extraction ─────────────────────────────────────────────────────

_MAX_SUMMARY_SOURCE_CHARS = 8000
_VISUAL_MARKER = "[ANALISIS_VISUAL]"


def _normalize_extracted_text(text: str) -> str:
    """Normalize extracted text and collapse excessive whitespace."""
    normalized = " ".join((text or "").split())
    return normalized[:_MAX_SUMMARY_SOURCE_CHARS]


def _classify_basic_color(rgb: tuple[int, int, int]) -> str:
    palette = {
        "negro": (20, 20, 20),
        "gris": (128, 128, 128),
        "blanco": (235, 235, 235),
        "rojo": (190, 60, 60),
        "naranja": (215, 130, 50),
        "amarillo": (220, 200, 70),
        "verde": (70, 150, 80),
        "azul": (70, 110, 180),
        "morado": (140, 95, 170),
        "marron": (130, 95, 65),
    }
    best_name = "gris"
    best_dist = None
    r, g, b = rgb
    for name, (pr, pg, pb) in palette.items():
        dist = (r - pr) ** 2 + (g - pg) ** 2 + (b - pb) ** 2
        if best_dist is None or dist < best_dist:
            best_dist = dist
            best_name = name
    return best_name


def _describe_pil_image(image, *, file_name: str) -> str:
    # import tardío: PIL no se carga al arrancar
    from PIL import ImageFilter, ImageStat

    rgb = image.convert("RGB")
    width, height = rgb.size
    orientation = "horizontal" if width > height else ("vertical" if height > width else "cuadrada")

    # Reduce to make statistics stable and fast.
    sample = rgb.resize((min(width, 240), min(height, 240)))
    stat = ImageStat.Stat(sample)
    avg_rgb = tuple(int(v) for v in stat.mean[:3])
    brightness = sum(avg_rgb) / 3.0
    contrast = sum(stat.stddev[:3]) / 3.0

    quantized = sample.quantize(colors=5)
    ranked = sorted((quantized.getcolors() or []), key=lambda x: x[0], reverse=True)
    palette = quantized.getpalette() or []
    dominant = []
    for _count, color_idx in ranked[:3]:
        base = color_idx * 3
        if base + 2 < len(palette):
            name = _classify_basic_color((palette[base], palette[base + 1], palette[base + 2]))
            if name not in dominant:
                dominant.append(name)

    edges = sample.convert("L").filter(ImageFilter.FIND_EDGES)
    edge_strength = ImageStat.Stat(edges).mean[0]
    complexity = "alta" if edge_strength > 38 else ("media" if edge_strength > 20 else "baja")

    brightness_label = "alta" if brightness > 170 else ("media" if brightness > 95 else "baja")
    contrast_label = "alto" if contrast > 55 else ("medio" if contrast > 30 else "bajo")
    colors_label = ", ".join(dominant) if dominant else "sin predominio claro"

    return (
        f"{_VISUAL_MARKER}\n"
        f"Archivo: {file_name or 'imagen'}\n"
        f"Tipo: imagen\n"
        f"Resolucion: {width}x{height} px\n"
        f"Orientacion: {orientation}\n"
        f"Colores dominantes aproximados: {colors_label}\n"
        f"Luminosidad: {brightness_label}\n"
        f"Contraste: {contrast_label}\n"
        f"Complejidad visual: {complexity}\n"
        "Nota: este analisis es visual y aproximado; no usa reconocimiento semantico avanzado de objetos."
    )


def _visual_summary_from_image_bytes(raw: bytes, *, file_name: str) -> str:
    # import tardío: PIL no se carga al arrancar
    from PIL import Image

    with Image.open(io.BytesIO(raw)) as image:
        return _describe_pil_image(image, file_name=file_name)


def _visual_summary_from_pdf_first_page(raw: bytes, *, file_name: str) -> str:

    try:
        import pypdfium2 as pdfium
    except Exception:
        logger.debug("_visual_summary_from_pdf_first_page: excepcion ignorada", exc_info=True)
        return ""

    with tempfile.NamedTemporaryFile(suffix=".pdf") as tmp:
        tmp.write(raw)
        tmp.flush()
        pdf = pdfium.PdfDocument(tmp.name)
        if len(pdf) == 0:
            pdf.close()
            return ""
        page = pdf[0]
        bitmap = page.render(scale=1.8)
        pil_image = bitmap.to_pil()
        try:
            summary = _describe_pil_image(pil_image, file_name=file_name)
        finally:
            pil_image.close()
            bitmap.close()
            page.close()
            pdf.close()
        return summary


def _extract_text_from_pdf(raw: bytes, max_pages: int = 10) -> str:
    # import tardío: pypdf no se carga al arrancar
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(raw))
    chunks = []
    for page in reader.pages[:max_pages]:
        txt = page.extract_text() or ""
        if txt:
            chunks.append(txt)
    return "\n".join(chunks)


def _ocr_pdf_bytes(raw: bytes, max_pages: int = 5) -> str:
    """OCR fallback for scanned PDFs using pypdfium2 + pytesseract when available."""

    if shutil.which("tesseract") is None:
        logger.info("Skipping PDF OCR fallback: tesseract binary not found")
        return ""

    try:
        import pypdfium2 as pdfium
        import pytesseract
    except Exception:
        logger.info("Skipping PDF OCR fallback: OCR python dependencies are missing")
        return ""

    text_chunks = []
    with tempfile.NamedTemporaryFile(suffix=".pdf") as tmp:
        tmp.write(raw)
        tmp.flush()
        pdf = pdfium.PdfDocument(tmp.name)
        page_count = min(len(pdf), max_pages)
        for page_index in range(page_count):
            page = pdf[page_index]
            bitmap = page.render(scale=2.0)
            pil_image = bitmap.to_pil()
            text = (pytesseract.image_to_string(pil_image, lang="spa+eng") or "").strip()
            if text:
                text_chunks.append(text)
            pil_image.close()
            bitmap.close()
            page.close()
        pdf.close()
    return "\n".join(text_chunks)


def _ocr_image_bytes(raw: bytes) -> str:
    """OCR helper for common image formats."""

    if shutil.which("tesseract") is None:
        return ""

    try:
        from PIL import Image
        import pytesseract
    except Exception:
        logger.debug("_ocr_image_bytes: excepcion ignorada", exc_info=True)
        return ""

    image = Image.open(io.BytesIO(raw))
    try:
        return (pytesseract.image_to_string(image, lang="spa+eng") or "").strip()
    finally:
        image.close()

def _texto_de_pdf(raw: bytes, file_name: str) -> Optional[str]:
    """Texto de un PDF, por tres caminos en orden de fiabilidad.

    Primero la capa de texto; si sale demasiado corta —60 caracteres— casi
    seguro que es un escaneo, y se pasa a OCR. Si el OCR tampoco da nada, se
    describe visualmente la primera página: peor que el texto, pero mejor que
    nada para un resumen.
    """
    try:
        texto = _normalize_extracted_text(_extract_text_from_pdf(raw, max_pages=10))
        if len(texto) >= 60:
            return texto

        ocr = _normalize_extracted_text(_ocr_pdf_bytes(raw, max_pages=5))
        if ocr:
            logger.info("PDF OCR fallback used for document file=%s", file_name)
            return ocr

        visual = _visual_summary_from_pdf_first_page(raw, file_name=file_name)
        if visual:
            logger.info("PDF visual-analysis fallback used for document file=%s", file_name)
            return visual
    except Exception:
        logger.warning("Failed to extract text from PDF for AI summary", exc_info=True)
    return None


def _texto_de_imagen(raw: bytes, file_name: str) -> Optional[str]:
    """Texto de una imagen: OCR y, si no basta, descripción visual."""
    try:
        ocr = _normalize_extracted_text(_ocr_image_bytes(raw))
        if len(ocr) >= 40:
            logger.info("Image OCR used for document file=%s", file_name)
            return ocr

        visual = _visual_summary_from_image_bytes(raw, file_name=file_name)
        if not visual:
            return None
        logger.info("Image visual-analysis fallback used for document file=%s", file_name)
        if ocr:
            # El OCR corto se conserva como pista: puede llevar el número de
            # factura o el nombre del cliente aunque no sea texto completo.
            return f"{visual}\nTexto detectado parcialmente (OCR): {ocr[:400]}"
        return visual
    except Exception:
        logger.warning("Failed to OCR image for AI summary", exc_info=True)
    return None


#: Extensiones que se tratan como imagen aunque el MIME no lo diga.
_EXTENSIONES_DE_IMAGEN = (".png", ".jpg", ".jpeg", ".tiff", ".tif", ".webp")

#: Extensiones que se tratan como texto plano aunque el MIME no lo diga.
_EXTENSIONES_DE_TEXTO = (".md", ".txt", ".csv")

# Ofimática (18-11-2026): Word, Excel, PowerPoint y OpenDocument son ZIP con
# XML dentro; el texto se saca de ese XML sin dependencias nuevas. Antes un
# .docx daba «No se pudo extraer texto» y el resumen IA nunca funcionaba.
_EXTENSIONES_DE_OFIMATICA = (".docx", ".docm", ".xlsx", ".xlsm", ".pptx", ".pptm", ".odt", ".ods", ".odp")
#: Partes del ZIP con texto, por formato (prefijo de la ruta dentro del ZIP).
_PARTES_DE_OFIMATICA = (
    "word/document.xml", "word/header", "word/footer", "word/footnotes.xml", "word/endnotes.xml",
    "word/comments.xml", "ppt/slides/slide", "ppt/notesSlides/notesSlide", "xl/sharedStrings.xml",
    "xl/worksheets/sheet", "content.xml",
)
#: Etiquetas que cierran un párrafo, fila o celda: se separan con salto o tab.
_FIN_DE_BLOQUE = {"p", "tr", "br", "row", "h", "list-item", "table-row"}
_FIN_DE_CELDA = {"tc", "c", "tab", "table-cell"}
#: Tope de lectura: un documento enorme no debe tumbar el proceso.
_MAX_BYTES_XML = 20 * 1024 * 1024


def _texto_de_xml(xml: bytes) -> str:
    # PENDIENTE 70 (ruff S314): el XML viene de un documento subido; defusedxml
    # rechaza entidades y DTD (bomba de expansión, XXE). Está en requirements.
    partes: list[str] = []

    def recorrer(e) -> None:
        local = e.tag.rsplit("}", 1)[-1] if isinstance(e.tag, str) else ""
        if e.text and local in ("t", "v", "span", "p", "h", "a"):
            partes.append(e.text)
        for hijo in e:
            recorrer(hijo)
            if hijo.tail and local in ("p", "span", "h"):
                partes.append(hijo.tail)
        if local in _FIN_DE_BLOQUE:
            partes.append("\n")
        elif local in _FIN_DE_CELDA:
            partes.append("\t")

    recorrer(ET.fromstring(xml))
    return "".join(partes)


def _texto_de_ofimatica(raw: bytes) -> Optional[str]:
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            nombres = sorted(n for n in z.namelist() if n.startswith(_PARTES_DE_OFIMATICA) and n.endswith(".xml"))
            textos, leidos = [], 0
            for n in nombres:
                info = z.getinfo(n)
                leidos += info.file_size
                if leidos > _MAX_BYTES_XML:
                    break
                textos.append(_texto_de_xml(z.read(n)))
    except Exception:
        logger.warning("No se pudo leer el documento de ofimática para el resumen IA", exc_info=True)
        return None
    return _normalize_extracted_text("\n".join(textos)) or None


def extract_document_text(file_key: str, file_name: str, file_mime_type: str) -> Optional[str]:
    """Intenta sacar texto de un fichero guardado, para resumirlo con IA.

    Devuelve `None` cuando no hay nada aprovechable, y **nunca levanta**: un
    fichero del que no se puede extraer texto no es un error del documento, es
    un documento sin resumen.
    """
    try:
        raw = file_storage.get_file_bytes(file_key)
    except Exception:
        logger.warning("Failed to read document file content for AI summary", exc_info=True)
        return None

    mime = file_mime_type or ""
    nombre = (file_name or "").lower()

    if "text" in mime or nombre.endswith(_EXTENSIONES_DE_TEXTO):
        return _normalize_extracted_text(raw.decode("utf-8", errors="ignore")) or None
    if "pdf" in mime:
        return _texto_de_pdf(raw, file_name)
    if mime.startswith("image/") or nombre.endswith(_EXTENSIONES_DE_IMAGEN):
        return _texto_de_imagen(raw, file_name)
    if nombre.endswith(_EXTENSIONES_DE_OFIMATICA) or "officedocument" in mime or "opendocument" in mime:
        return _texto_de_ofimatica(raw)
    return None


# ── Approval-engine helpers ─────────────────────────────────────────────────

def _auto_create_approval_request(db, doc, current_user):
    """Find the best workflow for this document and open an ApprovalRequest.

    Returns the created ApprovalRequest id, or None if no workflow is configured.
    """

    # Gestor documental F1: el flujo del tipo documental o, si no tiene, el de su clave (que
    # para los 8 tipos sembrados es la categoría de siempre).
    # import tardío: ciclo con app.services.documentos.versiones
    from app.services.documentos.versiones import flujo_para
    wf = flujo_para(db, doc)
    if not wf:
        return None

    steps = sorted(wf.steps or [], key=lambda s: s.step_order)
    if not steps:
        return None

    ar = ARModel(
        id=str(_uuid.uuid4()),
        workflow_id=wf.id,
        entity_type="document",
        entity_id=doc.id,
        entity_summary=doc.title,
        requested_by=current_user.id,
        status="pending",
        current_step=steps[0].step_order,
        step_started_at=datetime.now(timezone.utc),
    )
    db.add(ar)
    db.flush()
    doc.approval_request_id = ar.id
    db.add(doc)
    db.flush()

    # Notify first approver
    try:
        from app.services.approval_engine import notify_approver
        notify_approver(ar, steps[0], db)
    except Exception:
        logger.warning("Could not notify first approver for document %s", doc.id, exc_info=True)

    return ar.id


# ── Gestor documental F1: carpeta, tipo, metadatos, clasificación y enlaces al crear ──

def _ubicar(db, doc, current_user, *, categoria=None, fichas=None, carpeta_id=None, tipo_id=None, metadatos=None,
            clasificacion=None) -> None:
    """Coloca un documento recién creado en el gestor (docs/DOCUMENTOS.md §2).

    Sin carpeta: la de su proyecto, la de su cliente o la raíz (como antes, sin pedir permiso
    de carpeta: el autor es su administrador). Con carpeta: hay que poder editarla. Sin tipo: el
    por defecto de la carpeta o el de su `categoria` de siempre. Las `fichas` de la API de siempre
    (`{"project_id": …, "client_id": …}`) se guardan como enlaces en `documentos_enlaces` (D13; F5,
    §27.6: aquí, ya no el modelo) y el alta, con ellas, queda en la auditoría encadenada.
    """
    org = doc.organization_id or empresa_de(db, current_user)
    fichas = {k: v for k, v in (fichas or {}).items() if v}
    enlaces.asegurar_fichas(db, doc, current_user, **fichas)
    if carpeta_id:
        carpeta = carpetas.obtener(db, carpeta_id)
        if not tiene_capacidad(db, current_user, "documentos.administrar"):
            exigir_carpeta(db, current_user, carpeta.id, "editor")
    else:
        carpeta = carpetas.destino_por_defecto(db, org, project_id=fichas.get("project_id"),
                                               client_id=fichas.get("client_id"))
    doc.carpeta_id = carpeta.id
    if tipo_id:
        tipo = tipos.obtener(db, tipo_id)
        if not tipo.activo:
            raise error(409, "documentos_tipo_inactivo")
    elif carpeta.tipo_por_defecto_id and tipos.clave_de(categoria) == "other":
        # La categoría «otro» es el valor por defecto de la API de siempre: manda la carpeta.
        tipo = tipos.obtener(db, carpeta.tipo_por_defecto_id)
    else:
        tipo = tipos.obtener(db, tipos.tipo_de_clave(db, org, categoria))
    doc.tipo_id, doc.tipo = tipo.id, tipo
    doc.metadatos = tipos.validar_metadatos(db, tipo, metadatos) or None
    doc.clasificacion = validar_clasificacion(clasificacion)
    db.flush()
    auditar(db, current_user, "CREATE", "documents", doc.id, doc.title,
            despues={"carpeta_id": doc.carpeta_id, "tipo_id": doc.tipo_id, "clasificacion": doc.clasificacion,
                     **fichas})


# ── CRUD service functions ────────────────────────────────────────────────────

def create_document(db, payload, current_user):
    # F5 (§27.6): las fichas de la API de siempre son enlaces y la categoría, el tipo.
    fichas = {"project_id": payload.project_id, "client_id": payload.client_id,
              "milestone_id": payload.milestone_id}
    _validar_vinculos(db, current_user, **fichas)
    doc = Document(
        organization_id=getattr(current_user, "organization_id", None),
        title=payload.title,
        description=payload.description,
        requires_approval=payload.requires_approval,
        created_by=current_user.id,
    )
    db.add(doc)
    db.flush()
    _ubicar(db, doc, current_user, categoria=payload.category, fichas=fichas,
            carpeta_id=getattr(payload, "carpeta_id", None),
            tipo_id=getattr(payload, "tipo_id", None), metadatos=getattr(payload, "metadatos", None),
            clasificacion=getattr(payload, "clasificacion", None))
    if doc.requires_approval:
        _auto_create_approval_request(db, doc, current_user)
    db.commit()
    db.refresh(doc)
    return serialize_document(db, doc, current_user)


# D-15 (30-11-2026, migración 242): cada vista o descarga de un documento es una entrada de la
# auditoría común encadenada (`audit_logs`, resource `documents`, acción VIEW | DOWNLOAD,
# resource_id = documento) y no de `document_access_logs` (retirada). Antes la descarga del gestor
# escribía las dos cosas (fila de acceso + `DOWNLOAD` en la auditoría): ahora es una sola entrada.
ACCIONES_DE_ACCESO = ("VIEW", "DOWNLOAD")


def _registrar_acceso(db, accion: str, doc_id: str, user_id: str, ip_address, nombre=None, metadatos=None):
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import MARCA_DE_ACCESO, audit_log
    usuario = db.get(User, user_id) if user_id else None
    audit_log(db, usuario, accion, "documents", doc_id, nombre, metadata={**(metadatos or {}), MARCA_DE_ACCESO: True},
              ip_address=ip_address, user_id=user_id)
    db.commit()


def log_document_view(db, doc_id: str, user_id: str, ip_address, *, nombre=None, metadatos=None):
    _registrar_acceso(db, "VIEW", doc_id, user_id, ip_address, nombre, metadatos)


def update_document(db, doc, payload, current_user):
    data = payload.model_dump(exclude_unset=True)
    if "category" in data:
        # F5 (§27.6): cambiar la categoría de la API de siempre es cambiar al tipo de esa clave
        # en la empresa del documento.
        asignar(db, doc, data.pop("category"))
    for field, value in data.items():
        setattr(doc, field, value)
    doc.updated_by = current_user.id
    db.commit()
    db.refresh(doc)
    return serialize_document(db, doc, current_user)


def archive_document(db, doc):
    doc.is_archived = True
    db.commit()


def create_document_version(db, doc, doc_id: str, file: object, change_note, current_user, s3_key: str, file_size: int,
                            huella: Optional[str] = None):
    # Auditoría 22-11-2026 (§5): fuera el argumento `content` (no se usaba).
    version_num = max([v.version_num for v in doc.versions], default=0) + 1
    version = DocumentVersion(
        document_id=doc_id,
        version_num=version_num,
        file_key=s3_key,
        file_name=file.filename,
        file_size=file_size,
        file_mime_type=file.content_type,
        change_note=change_note,
        created_by=current_user.id,
        huella=huella,
    )
    db.add(version)
    db.flush()
    # Gestor documental F1: estado inicial (vigente, o borrador y a aprobación si el documento o
    # su tipo lo piden), auditoría y evento para el índice de F2.
    # import tardío: ciclo con app.services.documentos.versiones
    from app.services.documentos.versiones import al_subir
    al_subir(db, doc, version, current_user)
    auditar(db, current_user, "VERSION", "documents", doc.id, doc.title,
            despues={"version": version_num, "estado": version.estado, "huella": huella})
    try:
        db.commit()
    except Exception:
        logger.exception("Failed to commit new document version for doc=%s", doc_id)
        db.rollback()
        raise
    db.refresh(version)
    return version


def _sujeto_valido(db, payload):
    """La persona (si se concede a una) y el rol, si lo hay, comprobados."""
    user = None
    if payload.user_id:
        user = db.query(User).filter(User.id == payload.user_id).first()
        if not user:
            raise error(404, "no_encontrado", detail="User not found", que="usuario")
    if payload.role:
        valid_roles = {r.value for r in UserRole}
        if payload.role not in valid_roles:
            raise error(400, "valor_no_valido", detail=f"Invalid role: {payload.role}", valor=payload.role)
    return user


def _concesion_existente(db, doc_id: str, payload, team):
    """La concesión que ya hay para el mismo destino (persona, rol, departamento o equipo)."""
    q = db.query(DocumentPermission).filter(DocumentPermission.document_id == doc_id)
    if payload.user_id:
        q = q.filter(DocumentPermission.user_id == payload.user_id)
    elif payload.role:
        q = q.filter(DocumentPermission.role == payload.role)
    elif payload.department:
        q = q.filter(DocumentPermission.department == payload.department)
    elif team:
        q = q.filter(DocumentPermission.team == team)
    return q.first()


def add_document_permission(db, doc_id: str, payload, current_user):
    """Grant access to a document. payload must specify exactly ONE of
    user_id / role / department / team (gestor documental F1: equipo y `denegar`)."""
    team = (getattr(payload, "team", None) or None)
    subjects = [bool(payload.user_id), bool(payload.role), bool(payload.department), bool(team)]
    if sum(subjects) != 1:
        raise error(400, "documento_acceso_un_destino", detail="Provide exactly one of user_id, role, department or team")

    user = _sujeto_valido(db, payload)
    if _concesion_existente(db, doc_id, payload, team):
        raise error(409, "documento_acceso_ya_existe", detail="A grant already exists for this subject")

    perm = DocumentPermission(
        document_id=doc_id,
        user_id=payload.user_id,
        role=payload.role,
        department=payload.department,
        team=team,
        denegar=bool(getattr(payload, "denegar", False)),
        access_level=payload.access_level,
        granted_by=current_user.id,
        expires_at=payload.expires_at,
    )
    db.add(perm)
    db.flush()
    # M82 (auditoría 22-11-2026): dar o quitar acceso a un documento queda auditado.
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    audit_log(db, current_user, "GRANT", "document_permissions", doc_id, None,
              new_values={"user_id": payload.user_id, "role": payload.role, "department": payload.department,
                          "team": team, "denegar": perm.denegar,
                          "access_level": getattr(payload.access_level, "value", payload.access_level)})
    _eventos.emitir(db, "permisos", perm.organization_id or getattr(current_user, "organization_id", None),
                    documento_id=doc_id)
    db.commit()
    db.refresh(perm)
    return perm, user


def list_document_permissions(db, doc_id: str):
    """Return all permission rows for a document, with subject names hydrated."""
    perms = db.query(DocumentPermission).filter(DocumentPermission.document_id == doc_id).all()
    out = []
    for p in perms:
        user_name = None
        granted_by_name = None
        if p.user_id and p.user:
            user_name = p.user.full_name
        if p.granted_by and p.grantor:
            granted_by_name = p.grantor.full_name
        out.append({
            "id": p.id,
            "user_id": p.user_id,
            "user_name": user_name,
            "role": p.role,
            "department": p.department,
            "team": p.team,
            "denegar": bool(p.denegar),
            "access_level": p.access_level,
            "granted_by_name": granted_by_name,
            "granted_at": p.granted_at,
            "expires_at": p.expires_at,
        })
    return out


def remove_document_permission(db, doc_id: str, perm_id: str, current_user=None):
    perm = db.query(DocumentPermission).filter(
        and_(
            DocumentPermission.id == perm_id,
            DocumentPermission.document_id == doc_id,
        )
    ).first()
    if not perm:
        raise error(404, "no_encontrado", detail="Permission not found", que="permiso")
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    audit_log(db, current_user, "REVOKE", "document_permissions", doc_id, None,
              old_values={"user_id": perm.user_id, "role": perm.role, "department": perm.department,
                          "team": perm.team, "denegar": bool(perm.denegar)})
    _eventos.emitir(db, "permisos", perm.organization_id, documento_id=doc_id)
    db.delete(perm)
    db.commit()


def approve_document(db, doc, payload, current_user):
    if not doc.requires_approval:
        raise error(400, "documento_sin_aprobacion", detail="This document does not require approval")

    if doc.approval_request_id:
        # Route through the multi-level workflow engine
        # import tardío: ciclo con app.services.approval_engine
        from app.services.approval_engine import decide_approval_request
        decision_str = payload.status.value if hasattr(payload.status, 'value') else str(payload.status)
        note = getattr(payload, 'note', None) or getattr(payload, 'notes', None)
        decide_approval_request(doc.approval_request_id, decision_str, note, None, db, current_user)
        db.refresh(doc)
        return serialize_document(db, doc, current_user)

    # Legacy path: no workflow linked — direct approval
    # import tardío: ciclo con app.services.approval_engine._base
    from app.services.approval_engine._base import exigir_que_no_sea_suyo
    exigir_que_no_sea_suyo(db, doc.created_by, current_user, "document", doc.id)
    # Gestor documental F1: la versión en aprobación tampoco la aprueba quien la subió o la
    # envió, y la decisión la lleva a vigente (o a borrador si se rechaza).
    # import tardío: ciclo con app.services.documentos.versiones
    from app.services.documentos.versiones import aplicar_decision, pendiente_de_decision
    pendiente = pendiente_de_decision(doc)
    if pendiente is not None:
        for solicitante in {pendiente.created_by, pendiente.enviada_por} - {None}:
            exigir_que_no_sea_suyo(db, solicitante, current_user, "document", doc.id)
    if payload.status in (ApprovalStatus.approved, ApprovalStatus.rejected):
        aplicar_decision(db, doc, payload.status.value, current_user,
                         nota=getattr(payload, "note", None) or getattr(payload, "notes", None))
    else:
        doc.approval_status = payload.status
    db.commit()
    db.refresh(doc)
    return serialize_document(db, doc, current_user)


def submit_for_approval(db, doc, current_user):
    """Submit a document for approval.

    Allowed when:
      - The document requires approval AND has no current request, OR
      - The previous request finished as rejected (resubmission case). The old
        request is preserved as history; the document is reset to pending and a
        new ApprovalRequest is opened.
    """
    if not doc.requires_approval:
        raise error(400, "documento_sin_aprobacion", detail="This document does not require approval")

    if doc.approval_request_id:
        prev = db.get(ARModel, doc.approval_request_id)
        prev_status = (getattr(prev, "status", None) or "").lower() if prev else None
        if prev and prev_status not in ("rejected", "cancelled"):
            raise error(409, "documento_aprobacion_en_curso", detail="Document already has an active approval request")
        # Reset document to allow a fresh submission. The previous request stays
        # in the DB as audit trail; we just unlink it from the document.
        doc.approval_request_id = None
        doc.approval_status = ApprovalStatus.pending
        doc.approved_by = None
        doc.approved_at = None
        db.add(doc)
        db.flush()

    ar_id = _auto_create_approval_request(db, doc, current_user)
    if not ar_id:
        raise error(422, "documento_sin_flujo_aprobacion", detail="No approval workflow configured for this document category. Please configure a workflow in Settings > Approval Workflows.")
    # Gestor documental F1: la última versión en borrador pasa a «en aprobación».
    # import tardío: ciclo con app.services.documentos.versiones
    from app.services.documentos.versiones import marcar_enviada
    marcar_enviada(db, doc, current_user)
    db.commit()
    db.refresh(doc)
    return serialize_document(db, doc, current_user)


def create_and_upload_document(db, current_user, file, content: bytes, title: str, description, category: str,
                                project_id, client_id, task_id, ticket_id, requires_approval: bool,
                                tags, change_note, s3_key: str, file_size: int,
                                carpeta_id=None, tipo_id=None, metadatos=None, clasificacion=None,
                                milestone_id=None):
    try:
        cat_enum = DocumentCategory(category)
    except ValueError:
        cat_enum = DocumentCategory.other
    # F5 (§27.6): las fichas de la API de siempre son enlaces (los crea `_ubicar`).
    fichas = {"project_id": project_id, "client_id": client_id, "task_id": task_id, "ticket_id": ticket_id,
              "milestone_id": milestone_id}
    # M82: vínculos de la empresa; si algo falla, el fichero ya subido se borra
    # (antes quedaba huérfano en el almacén).
    try:
        _validar_vinculos(db, current_user, **fichas)
    except Exception:
        _borrar_fichero(s3_key)
        raise
    doc = Document(
        organization_id=getattr(current_user, "organization_id", None),
        title=title,
        description=description,
        requires_approval=requires_approval,
        created_by=current_user.id,
    )
    db.add(doc)
    db.flush()
    # import tardío: ciclo con app.services.documentos.versiones
    from app.services.documentos.versiones import al_subir
    try:
        # Gestor documental F1: carpeta, tipo, metadatos, clasificación y enlaces; la versión 1
        # nace vigente o, si el documento o su tipo piden aprobación, en borrador y enviada.
        _ubicar(db, doc, current_user, categoria=cat_enum, fichas=fichas, carpeta_id=carpeta_id, tipo_id=tipo_id,
                metadatos=metadatos, clasificacion=clasificacion)
        version = DocumentVersion(
            document_id=doc.id,
            version_num=1,
            file_key=s3_key,
            file_name=file.filename or "document",
            file_size=file_size,
            file_mime_type=file.content_type,
            change_note=change_note or "Initial version",
            created_by=current_user.id,
            huella=hashlib.sha256(content).hexdigest() if content else None,
        )
        db.add(version)
        db.flush()
        al_subir(db, doc, version, current_user)
    except Exception:
        db.rollback()
        _borrar_fichero(s3_key)
        raise
    if tags:
        from app.services import etiquetas   # D-26: etiquetas comunes libres
        for tag in [t.strip() for t in tags.split(",") if t.strip()]:
            etiquetas.poner_libre(db, "documento", doc.id, tag[:100], organization_id=doc.organization_id,
                                  usuario_id=current_user.id)
    try:
        db.commit()
    except Exception:
        db.rollback()
        _borrar_fichero(s3_key)
        raise
    db.refresh(doc)
    return serialize_document(db, doc, current_user)


def _borrar_fichero(clave) -> None:
    if not clave:
        return
    try:
        file_storage.delete_file(clave)
    except Exception:
        logger.warning("documentos: no se pudo borrar el fichero huérfano %s", clave, exc_info=True)


def resolve_file_access_token(token: str, file_key: str) -> bool:
    payload = decode_token(token)
    if not payload or payload.get("type") != "access":
        return False
    if not payload.get("document_file_access"):
        return False
    return payload.get("file_key") == file_key


def get_version_by_file_key(db, file_key: str):
    return db.query(DocumentVersion).filter(DocumentVersion.file_key == file_key).first()


def documento_de_la_version(db, version):
    """El documento de una versión, sin comprobar acceso (lo hace quien llama). 02-12-2026: antes en la API."""
    return db.get(Document, version.document_id) if version is not None else None


def log_document_download(db, doc_id: str, user_id: str, ip_address, *, nombre=None, metadatos=None):
    _registrar_acceso(db, "DOWNLOAD", doc_id, user_id, ip_address, nombre, metadatos)


def docs_by_ticket(db, ticket_id: str):
    return db.query(Document).filter(
        de_la_ficha("ticket", ticket_id),
        Document.is_archived == False,
    ).order_by(Document.created_at.desc()).all()


# D-26 (01-12-2026, migración 244): las etiquetas de un documento son enlaces de etiquetas comunes
# libres (`app/services/etiquetas.py`); antes, filas de `document_tags`.

def add_tag(db, doc_id: str, tag_name: str, usuario_id=None):
    from app.services import etiquetas
    doc = db.get(Document, doc_id)
    etiquetas.poner_libre(db, "documento", doc_id, tag_name[:100],
                          organization_id=getattr(doc, "organization_id", None), usuario_id=usuario_id)
    db.commit()


def remove_tag(db, doc_id: str, tag_name: str):
    from app.services import etiquetas
    doc = db.get(Document, doc_id)
    if not etiquetas.quitar_libre(db, "documento", doc_id, tag_name,
                                  organization_id=getattr(doc, "organization_id", None)):
        raise error(404, "no_encontrado", detail="Tag not found", que="etiqueta")
    db.commit()


def save_ai_summary(db, doc, summary_text: str):
    doc.ai_summary = summary_text
    db.commit()
