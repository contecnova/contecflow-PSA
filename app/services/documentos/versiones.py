"""Estados de versión: borrador → en aprobación → vigente → obsoleto (control documental).

Manual: docs/DOCUMENTOS.md §5. Idea del control documental del origen, sobre las versiones que
ya tenía contecflow y con su motor de aprobaciones (no se trae otro):

- Subir una versión de un documento que **no** requiere aprobación (ni él ni su tipo) la deja
  vigente al momento; la anterior pasa a obsoleta.
- Si **requiere** aprobación, nace en borrador y se envía sola si hay flujo (el del tipo o el de
  su clave, que es la categoría de siempre): queda en aprobación con una solicitud en la bandeja
  cuyo solicitante es **quien subió la versión** (el motor impide que la apruebe: SoD).
- Sin flujo, se envía a mano y la decide quien administra el documento (`decidir`), nunca quien
  la subió ni quien la envió (`exigir_que_no_sea_suyo`, con la infracción registrada).
- Aprobar publica (vigente; la anterior obsoleta; próxima revisión según el tipo). Rechazar
  vuelve a borrador. Una sola versión en aprobación por documento.
- Retirar deja la vigente obsoleta sin sustituta (documento sin versión vigente).
"""
from __future__ import annotations

import logging
import uuid
from datetime import date, timedelta
from typing import Optional

from app.core.codigos_de_error import error
from app.services.documentos import eventos
from app.services.documentos.comun import RECURSO, ahora, auditar, hoy

logger = logging.getLogger(__name__)


def vigente(doc):
    return next((v for v in doc.versions if v.estado == "vigente"), None)


def en_aprobacion(doc):
    return next((v for v in doc.versions if v.estado == "en_aprobacion"), None)


def pendiente_de_decision(doc):
    """La versión que decide una aprobación: la que está en aprobación o, por la API de siempre
    (aprobar el documento sin haberlo enviado), el último borrador."""
    v = en_aprobacion(doc)
    if v is not None:
        return v
    borradores = [x for x in doc.versions if x.estado == "borrador"]
    return max(borradores, key=lambda x: x.version_num) if borradores else None


def requiere_aprobacion(doc) -> bool:
    tipo = getattr(doc, "tipo", None)
    return bool(doc.requires_approval) or bool(tipo is not None and tipo.requiere_aprobacion)


def flujo_para(db, doc):
    """El flujo de aprobación del documento: el del tipo; si no, el de su clave (la categoría)."""
    from app.models.billing_reports import ApprovalWorkflow
    from app.services.approval_engine import find_document_workflow
    tipo = getattr(doc, "tipo", None)
    if tipo is not None and tipo.flujo_aprobacion_id:
        wf = db.query(ApprovalWorkflow).filter(ApprovalWorkflow.id == tipo.flujo_aprobacion_id,
                                               ApprovalWorkflow.is_active.isnot(False)).first()
        if wf is not None:
            return wf
    clave = tipo.clave if tipo is not None else "other"     # F5 (§27.6): sin tipo, la categoría «other»
    return find_document_workflow(db, clave)


def _sumar_meses(dia: date, meses: int) -> date:
    anio, mes = divmod(dia.month - 1 + int(meses), 12)
    anio, mes = dia.year + anio, mes + 1
    for d in (dia.day, 30, 29, 28):
        try:
            return dia.replace(year=anio, month=mes, day=d)
        except ValueError:
            continue
    return dia + timedelta(days=30 * int(meses))


def _cambiar(db, doc, version, estado: str, usuario, **datos) -> None:
    antes = version.estado
    version.estado = estado
    auditar(db, usuario, "VERSION_STATE", RECURSO, doc.id, doc.title,
            antes={"version": version.version_num, "estado": antes},
            despues={"version": version.version_num, "estado": estado, **datos}, org=doc.organization_id)
    eventos.emitir(db, "version_estado", doc.organization_id, documento_id=doc.id, version_id=version.id,
                   estado=estado, anterior=antes)


def publicar(db, doc, version, usuario=None) -> None:
    """La versión pasa a vigente; la que lo era, a obsoleta."""
    momento = ahora()
    for otra in doc.versions:
        if otra.id != version.id and otra.estado == "vigente":
            otra.obsoleto_desde = momento
            _cambiar(db, doc, otra, "obsoleto", usuario)
    version.vigente_desde = momento
    if usuario is not None and requiere_aprobacion(doc):
        version.aprobada_por, version.aprobada_en = usuario.id, momento
    _cambiar(db, doc, version, "vigente", usuario)
    tipo = getattr(doc, "tipo", None)
    doc.proxima_revision = _sumar_meses(hoy(), tipo.revision_meses) if tipo is not None and tipo.revision_meses else None
    doc.revision_avisada_en = None
    eventos.marcar_para_indexar(doc)


def al_subir(db, doc, version, usuario) -> None:
    """Estado inicial de una versión recién subida (la llamada es de `documents_service`)."""
    eventos.emitir(db, "version_alta", doc.organization_id, documento_id=doc.id, version_id=version.id)
    eventos.marcar_para_indexar(doc)
    if not requiere_aprobacion(doc):
        publicar(db, doc, version, None)
        return
    version.estado = "borrador"
    if en_aprobacion(doc) is None:
        enviar(db, doc, version, usuario, automatico=True)


def abrir_solicitud(db, doc, version, wf) -> Optional[str]:
    """Abre la solicitud del motor de aprobaciones (solicitante: quien subió la versión)."""
    from app.models.billing_reports import ApprovalRequest
    pasos = sorted(wf.steps or [], key=lambda s: s.step_order)
    if not pasos:
        return None
    ar = ApprovalRequest(id=str(uuid.uuid4()), workflow_id=wf.id, entity_type="document", entity_id=doc.id,
                         entity_summary=f"{doc.title} (v{version.version_num})",
                         requested_by=version.created_by, status="pending", current_step=pasos[0].step_order,
                         step_started_at=ahora())
    db.add(ar)
    db.flush()
    doc.approval_request_id = ar.id
    try:
        from app.services.approval_engine import notify_approver
        notify_approver(ar, pasos[0], db)
    except Exception:
        logger.warning("documentos: no se pudo avisar al primer aprobador de %s", doc.id, exc_info=True)
    return ar.id


def enviar(db, doc, version, usuario, *, automatico: bool = False) -> None:
    """Borrador → en aprobación. Con flujo, abre la solicitud; sin él, queda para `decidir`."""
    from app.models.documents import ApprovalStatus
    if version.estado != "borrador":
        raise error(409, "version_estado_no_valido", estado=version.estado)
    otra = en_aprobacion(doc)
    if otra is not None and otra.id != version.id:
        raise error(409, "documento_aprobacion_en_curso")
    wf = flujo_para(db, doc)
    solicitud = abrir_solicitud(db, doc, version, wf) if wf is not None else None
    if solicitud is None and automatico:
        return            # sin flujo: se queda en borrador hasta que alguien la envíe
    version.enviada_por = usuario.id
    doc.requires_approval = True
    doc.approval_status = ApprovalStatus.pending
    doc.approved_by = doc.approved_at = None
    if solicitud is None:
        doc.approval_request_id = None
    _cambiar(db, doc, version, "en_aprobacion", usuario, solicitud=solicitud)


def marcar_enviada(db, doc, usuario) -> None:
    """La API de siempre (`/submit-approval`) ya abrió la solicitud: la última versión en
    borrador pasa a «en aprobación» (si la hay)."""
    borradores = sorted((v for v in doc.versions if v.estado == "borrador"), key=lambda v: v.version_num)
    if borradores and en_aprobacion(doc) is None:
        version = borradores[-1]
        version.enviada_por = usuario.id
        _cambiar(db, doc, version, "en_aprobacion", usuario, solicitud=doc.approval_request_id)


def decidir(db, doc, version, usuario, decision: str, nota: Optional[str] = None) -> None:
    """Decisión sin flujo (la del flujo va por la bandeja de aprobaciones)."""
    from app.models.billing_reports import ApprovalRequest
    from app.services.approval_engine._base import exigir_que_no_sea_suyo
    if decision not in ("approved", "rejected"):
        raise error(422, "valor_no_valido", valor=str(decision))
    if version.estado != "en_aprobacion":
        raise error(409, "version_estado_no_valido", estado=version.estado)
    if doc.approval_request_id:
        ar = db.get(ApprovalRequest, doc.approval_request_id)
        if ar is not None and (ar.status or "").lower() == "pending":
            raise error(409, "documento_aprobacion_por_flujo")
    # SoD: ni quien subió la versión ni quien la envió la aprueban.
    for solicitante in {version.created_by, version.enviada_por} - {None}:
        exigir_que_no_sea_suyo(db, solicitante, usuario, "document", doc.id)
    aplicar_decision(db, doc, decision, usuario, nota=nota)


def aplicar_decision(db, doc, decision: str, actor, *, nota: Optional[str] = None) -> None:
    """Lleva la decisión final a la versión en aprobación (también la llama el motor de aprobaciones)."""
    from app.models.documents import ApprovalStatus
    version = pendiente_de_decision(doc)
    if decision == "approved":
        doc.approval_status = ApprovalStatus.approved
        doc.approved_by, doc.approved_at = getattr(actor, "id", None), ahora()
        if version is not None:
            publicar(db, doc, version, actor)
    elif decision == "rejected":
        doc.approval_status = ApprovalStatus.rejected
        if version is not None and version.estado != "borrador":
            _cambiar(db, doc, version, "borrador", actor, nota=nota)
    auditar(db, actor, "APPROVE" if decision == "approved" else "REJECT", RECURSO, doc.id, doc.title,
            metadatos={"version": getattr(version, "version_num", None), "nota": nota}, org=doc.organization_id)


def retirar(db, doc, version, usuario) -> None:
    """La versión vigente pasa a obsoleta sin sustituta (el documento queda sin vigente)."""
    if version.estado != "vigente":
        raise error(409, "version_estado_no_valido", estado=version.estado)
    version.obsoleto_desde = ahora()
    _cambiar(db, doc, version, "obsoleto", usuario, retirada=True)
    doc.proxima_revision = None
    eventos.marcar_para_indexar(doc)


def marcar_revisado(db, doc, usuario) -> None:
    """Revisión periódica hecha: se audita y se cuenta el siguiente plazo desde hoy."""
    tipo = getattr(doc, "tipo", None)
    meses = tipo.revision_meses if tipo is not None else None
    if not meses or vigente(doc) is None:
        raise error(409, "documento_sin_revision_periodica")
    antes = doc.proxima_revision
    doc.proxima_revision = _sumar_meses(hoy(), meses)
    doc.revision_avisada_en = None
    auditar(db, usuario, "REVIEWED", RECURSO, doc.id, doc.title,
            antes={"proxima_revision": antes}, despues={"proxima_revision": doc.proxima_revision})


def a_dict(v) -> dict:
    return {"id": v.id, "version_num": v.version_num, "estado": v.estado,
            "vigente_desde": v.vigente_desde.isoformat() if v.vigente_desde else None,
            "obsoleto_desde": v.obsoleto_desde.isoformat() if v.obsoleto_desde else None,
            "huella": v.huella, "enviada_por": v.enviada_por, "aprobada_por": v.aprobada_por,
            "aprobada_en": v.aprobada_en.isoformat() if v.aprobada_en else None}


# ── Desde la API (01-12-2026): la transacción la cierra el servicio, no el endpoint ──
# (`tests/test_sin_commits_en_la_api.py`).

def enviar_y_confirmar(db, doc, version, usuario) -> None:
    enviar(db, doc, version, usuario)
    db.commit()


def decidir_y_confirmar(db, doc, version, usuario, decision: str, nota: Optional[str] = None) -> None:
    decidir(db, doc, version, usuario, decision, nota)
    db.commit()


def retirar_y_confirmar(db, doc, version, usuario) -> None:
    retirar(db, doc, version, usuario)
    db.commit()


def marcar_revisado_y_confirmar(db, doc, usuario) -> None:
    marcar_revisado(db, doc, usuario)
    db.commit()
