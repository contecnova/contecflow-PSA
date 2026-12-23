"""Documentos del portal y su firma.

Parte de `app.services.client_portal_service` (auditoria 2026-11, #24): se partio por responsabilidad
sin cambiar el codigo. El paquete reexporta todos los nombres.

D-27 (01-12-2026, migración 257): cada documento del portal es un documento del gestor propiedad del módulo
`portal_cliente` (antes `client_documents`, mismo id), enlazado con su proyecto. Su fichero es un enlace (no hay
versión) y la publicación y la evidencia de firma (visible, requiere firma, firmado, fecha, firmante, cargo, IP,
PDF firmado y su huella) son metadatos del tipo de sistema `sistema_documento_del_portal` (`DocumentoDelPortal`).
"""
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy.orm import Session
from app.models.project import Project as ProjectModel
from app.services.documentos import adjuntos as _gestor
from app.services.documentos.adjuntos import Campo, Vista

from app.services.client_portal_service.serializacion import doc_out
from app.services.client_portal_service.autenticacion import logger
from app.core.codigos_de_error import ErrorConCodigo
import base64
import hashlib
import os
from app.core.codigos_de_error import error
from app.core.constantes import NOMBRE_DEL_PRODUCTO
from app.models.documents import Document


# ── Documents ─────────────────────────────────────────────────────────────────

MODULO = "portal_cliente"


class DocumentoDelPortal(Vista):
    """Documento publicado al cliente (documento del gestor del módulo `portal_cliente`, D-27)."""
    MODULO = MODULO
    project_id = Campo("enlace", "project")
    title = Campo("doc", "title")
    description = Campo("doc", "description")
    category = Campo("meta", "categoria")
    file_url = Campo("meta", "url")
    file_name = Campo("meta", "nombre_de_fichero")
    file_size_kb = Campo("meta", "tamano_kb")
    is_visible_to_client = Campo("meta", "visible_para_el_cliente")
    requires_signature = Campo("meta", "requiere_firma")
    signed_by_client = Campo("meta", "firmado")
    signed_at = Campo("meta", "firmado_en", "instante")
    signed_by_name = Campo("meta", "firmante")
    signed_by_job_title = Campo("meta", "cargo_del_firmante")
    signature_ip = Campo("meta", "ip_de_firma")
    signed_pdf_path = Campo("meta", "pdf_firmado")
    signed_pdf_sha256 = Campo("meta", "huella_del_pdf_firmado")
    uploaded_by = Campo("doc", "created_by")


def documentos_de_proyectos(db: Session, project_ids) -> list:
    """Los documentos del portal de esos proyectos, del más nuevo al más antiguo."""
    ids = [p for p in (project_ids or []) if p]
    if not ids:
        return []
    return DocumentoDelPortal.de(_gestor.consulta(db, MODULO).filter(_gestor.enlazado("project", ids))
                                 .order_by(Document.created_at.desc(), Document.id).all())


def documento_del_portal(db: Session, doc_id: str) -> Optional[DocumentoDelPortal]:
    return DocumentoDelPortal.o_nada(_gestor.uno(db, MODULO, doc_id))


def get_client_documents(project_id: Optional[str], current_client, db: Session) -> list:

    accessible = current_client.get_project_ids()
    if project_id:
        # Auditoría 22-11-2026 (A15): sin proyectos asignados no ve ninguno
        # (antes `if accessible and ...` daba acceso a todos los de la empresa).
        if project_id not in accessible:
            raise ErrorConCodigo("sin_acceso_proyecto")
        docs = documentos_de_proyectos(db, [project_id])
    elif accessible:
        docs = documentos_de_proyectos(db, list(accessible))
    else:
        docs = []
    docs = [d for d in docs if d.is_visible_to_client is True]
    return [doc_out(d, getattr(current_client, "language", None)) for d in docs]


def get_all_documents(project_id: str, db: Session) -> list:

    return [doc_out(d) for d in documentos_de_proyectos(db, [project_id])]


def upload_document(payload, project_id: str, current_user, db: Session) -> dict:

    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.conocimiento.eventos import fuente_cambiada
    proyecto = db.query(ProjectModel).filter(ProjectModel.id == project_id).first()
    if proyecto is None:
        raise error(404, "no_encontrado", que="proyecto")
    datos = payload.model_dump()
    doc = DocumentoDelPortal(_gestor.crear(
        db, MODULO, org=proyecto.organization_id, titulo=datos.get("title") or "", creado_por=current_user.id,
        descripcion=datos.get("description"), enlaces=[("project", project_id)],
        metadatos={"categoria": datos.get("category") or "general", "url": datos.get("file_url"),
                   "nombre_de_fichero": datos.get("file_name"), "tamano_kb": datos.get("file_size_kb"),
                   "visible_para_el_cliente": True, "requiere_firma": bool(datos.get("requires_signature")),
                   "firmado": False, "firmado_en": None, "firmante": None, "cargo_del_firmante": None,
                   "ip_de_firma": None, "pdf_firmado": None, "huella_del_pdf_firmado": None}))
    # Gestor documental F5 (docs/DOCUMENTOS.md §27.1): entra en el índice del portal tras confirmar.
    fuente_cambiada(db, "portal_documento", doc.id, getattr(doc, "organization_id", None))
    db.commit()
    db.refresh(doc.doc)
    return doc_out(doc)


def editar_documento(doc_id: str, cambios: dict, current_user, db: Session) -> dict:
    """Corrige un documento publicado o lo retira del portal (`is_visible_to_client=False`, reversible).

    Lo que el cliente ya firmó es evidencia: no se cambia ni se retira."""
    # import tardío: los tests sustituyen `audit_log`
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.conocimiento.eventos import fuente_cambiada
    from app.services.audit import audit_log  # import tardío: ídem
    doc = documento_del_portal(db, doc_id)
    if doc is None:
        raise error(404, "no_encontrado", que="documento")
    if doc.signed_by_client:
        raise error(409, "documento_ya_firmado")
    cambios = {c: v for c, v in cambios.items() if v is not None or c in ("description", "file_url", "file_name")}
    antes = {c: getattr(doc, c) for c in cambios}
    for campo, valor in cambios.items():
        setattr(doc, campo, valor)
    audit_log(db, current_user, "UPDATE", "portal_documents", doc.id, doc.title, old_values=antes, new_values=cambios)
    fuente_cambiada(db, "portal_documento", doc.id, getattr(doc, "organization_id", None))
    db.commit()
    db.refresh(doc.doc)
    return doc_out(doc)


def _load_signable_document(doc_id: str, current_client, db: Session):
    _acc = current_client.get_project_ids()
    if not _acc:
        raise ErrorConCodigo("sin_proyectos")
    # Auditoría 22-11-2026 (A17): solo lo que el cliente puede ver se puede firmar.
    doc = documento_del_portal(db, doc_id)
    if doc is not None and (doc.project_id not in _acc or doc.is_visible_to_client is not True):
        doc = None
    if not doc:
        raise ErrorConCodigo("documento_no_encontrado")
    if doc.signed_by_client:
        raise ErrorConCodigo("documento_ya_firmado")
    return doc


def _apply_signature_metadata(doc, signer_name: str, signer_job_title: Optional[str], ip: str, now: datetime) -> None:
    doc.signed_by_client    = True
    doc.signed_at           = now
    doc.signed_by_name      = signer_name
    doc.signed_by_job_title = signer_job_title
    doc.signature_ip        = ip


def _resolve_doc_project_name(doc, db: Session) -> str:
    try:
        proj = db.query(ProjectModel).filter(ProjectModel.id == doc.project_id).first()
        if proj:
            return proj.name
    except Exception:
        logger.warning("Failed to resolve project name for portal doc=%s", getattr(doc, "id", None), exc_info=True)
    return "—"


def _generate_and_store_signature_pdf(
    doc, doc_id: str, signer_name: str, signer_email: str, signer_job_title: Optional[str],
    ip: str, signature_pdf_path_root: str, project_name: str, now: datetime,
    paleta=None, **regional,
) -> Optional[str]:
    """Generate the signature PDF, persist it on disk, set doc.signed_pdf_path,
    and return the base64-encoded PDF bytes. Logs (and swallows) generation
    errors but propagates ValueError for explicit invalid-path conditions."""
    try:
        from app.services.signature_pdf import generate_signed_pdf, huella_del_documento
        from pathlib import Path
        import base64

        # 2026-11-22 (A-RZ5): el codigo del certificado incluye el documento.
        regional.setdefault("huella_del_documento", huella_del_documento(doc))
        pdf_bytes = generate_signed_pdf(
            document_title=doc.title,
            document_description=doc.description or "",
            signer_name=signer_name,
            signer_email=signer_email,
            signer_job_title=signer_job_title or "",
            project_name=project_name,
            signed_at=now,
            signature_ip=ip,
            original_file_name=doc.file_name or "",
            paleta=paleta,
            **regional,
        )
        pdf_dir = Path(signature_pdf_path_root)
        pdf_dir.mkdir(parents=True, exist_ok=True)
        pdf_path = (pdf_dir / f"signed_{doc_id}.pdf").resolve()
        if pdf_dir.resolve() not in pdf_path.parents:
            raise ErrorConCodigo("ruta_pdf_invalida")
        with open(str(pdf_path), "wb") as f:
            f.write(pdf_bytes)
        doc.signed_pdf_path = str(pdf_path)
        return base64.b64encode(pdf_bytes).decode()
    except ValueError:
        raise
    except Exception as e:
        logger.error(f"Error generating PDF signature: {e}", exc_info=True)
        return None


def sign_document(doc_id: str, signer_name: str, signer_email: str, signer_job_title: Optional[str],
                  ip: str, signature_pdf_path_root: str, current_client, db: Session) -> dict:
    doc = _load_signable_document(doc_id, current_client, db)
    now = datetime.now(timezone.utc)
    project_name = _resolve_doc_project_name(doc, db)
    # La marca del tenant en el certificado de firma: es lo que recibe el
    # cliente al firmar. Auditoria 2026-08, hallazgo 32. Se resuelve aqui, donde
    # hay `db`, y se pasa hecha: el ayudante no necesita dependencia de base.
    # import tardío: app.services._pdf_marca carga reportlab.lib, que no se carga al arrancar
    from app.services._pdf_marca import PALETA_POR_DEFECTO, marca_de_organizacion
    marca = marca_de_organizacion(
        db, getattr(doc, "organization_id", None), base=PALETA_POR_DEFECTO,
    )
    # 18-11-2026: el certificado en el idioma del cliente que firma, con el
    # nombre de la empresa y la hora en su zona horaria.
    # import tardío: los tests sustituyen `idioma_de_salida`
    from app.services.formato_regional import idioma_de_salida, zona_horaria
    org_doc = getattr(doc, "organization_id", None)
    regional = {
        "idioma": idioma_de_salida(db, org_id=org_doc, preferido=getattr(current_client, "language", None)),
        "marca": marca.nombre or NOMBRE_DEL_PRODUCTO,
        "zona": zona_horaria(db, org_doc),
    }
    pdf_b64 = _generate_and_store_signature_pdf(
        doc, doc_id, signer_name, signer_email, signer_job_title,
        ip, signature_pdf_path_root, project_name, now,
        paleta=marca.paleta, **regional,
    )
    # Auditoría 22-11-2026 (A17): antes se marcaba «firmado» ANTES de generar el
    # certificado y, si el PDF fallaba (`return None`), se confirmaba igual: un
    # documento firmado sin certificado. Ahora sin PDF no hay firma.
    if not pdf_b64:
        db.rollback()
        raise ErrorConCodigo("firma_sin_certificado")
    _apply_signature_metadata(doc, signer_name, signer_job_title, ip, now)
    huella = hashlib.sha256(base64.b64decode(pdf_b64)).hexdigest()
    doc.signed_pdf_sha256 = huella   # migración 196 (A17): la huella en su columna
    try:
        from app.services.audit import audit_log
        audit_log(db, None, "SIGN", "client_documents", doc.id, doc.title,
                  new_values={"signer_name": signer_name, "signer_email": signer_email, "ip": ip,
                              "signed_at": str(now), "pdf_sha256": huella,
                              "client_user_id": getattr(current_client, "id", None)})
    except Exception:
        logger.warning("firma de documento %s: no se pudo auditar", doc.id, exc_info=True)
    db.commit()
    return {"ok": True, "signed_at": str(now)[:16], "signer_name": doc.signed_by_name, "pdf_b64": pdf_b64,
            "pdf_sha256": huella}


def download_signed_pdf(doc_id: str, current_client, db: Session) -> bytes:

    _acc = current_client.get_project_ids()
    if not _acc:
        raise ErrorConCodigo("sin_proyectos")
    doc = documento_del_portal(db, doc_id)
    if doc is not None and (doc.project_id not in _acc or doc.signed_by_client is not True):
        doc = None
    if not doc:
        raise ErrorConCodigo("documento_no_encontrado")
    if not doc.signed_pdf_path:
        raise ErrorConCodigo("pdf_firma_no_disponible")
    if not os.path.exists(doc.signed_pdf_path):
        raise ErrorConCodigo("archivo_firma_no_encontrado")
    with open(doc.signed_pdf_path, "rb") as f:
        contenido = f.read()
    # Migración 196 (A17): si el fichero no es el que se firmó, no se entrega.
    if doc.signed_pdf_sha256:
        if hashlib.sha256(contenido).hexdigest() != doc.signed_pdf_sha256:
            logger.error("PDF firmado %s alterado: su huella no coincide con la guardada", doc.id)
            raise ErrorConCodigo("pdf_firma_no_disponible")
    return contenido, doc.title
