"""Trabajos de fondo del gestor documental (por empresa, `en_cada_organizacion`).

Manual: docs/DOCUMENTOS.md §6 y §7. Tareas en `app/worker.py` (bloque «Gestor documental F1»):

- `documentos_disposicion` (diaria): documentos cuya retención (por tipo y carpeta) ha vencido.
  Según la disposición del tipo: `papelera` → a la papelera (la purga llega después, respetando
  el bloqueo legal); `aprobar` → queda pendiente de decisión y se avisa; `conservar` → nada.
  Lo bloqueado no se toca.
- `documentos_purgar_papelera` (diaria): purga lo que lleva más de `DOCUMENTOS_PAPELERA_DIAS`.
- `documentos_revision_periodica` (diaria): avisa al autor de los documentos vigentes cuya
  revisión periódica (meses del tipo) ha vencido, una vez por plazo.

Retención efectiva de un documento: la MAYOR de la de su tipo y la de su carpeta (la propia o la
heredada). Nunca se dispone antes de lo que pide cualquiera de las dos. Cuenta desde el último
cambio del documento (`updated_at`, si no `created_at`); `conservar_hasta` la aplaza.
"""
from __future__ import annotations

import logging
from datetime import timedelta
from typing import Optional

from app.services.documentos.comun import RECURSO, ahora, auditar, aware, hoy

logger = logging.getLogger(__name__)

_URL = "/documents"


def avisar(db, user_id: Optional[str], clave: str, titulo: str, doc_id: str, **params) -> None:
    if not user_id:
        return
    try:
        from app.services.notifications import notify_user
        notify_user(db, user_id, "system", titulo, None, RECURSO, doc_id, f"{_URL}?documento={doc_id}",
                    aviso={"titulo": f"documentos.aviso.{clave}", "cuerpo": f"documentos.aviso.{clave}_cuerpo",
                           "params": {"titulo": titulo, **params}})
    except Exception:
        logger.warning("Documentos: no se pudo avisar a %s (%s)", user_id, clave, exc_info=True)


def retencion_efectiva(doc, mapa_) -> Optional[int]:
    carpeta = mapa_.carpetas.get(doc.carpeta_id) if doc.carpeta_id else None
    candidatos = [carpeta.retencion_dias if carpeta else None,
                  doc.tipo.retencion_dias if getattr(doc, "tipo", None) is not None else None]
    validos = [int(c) for c in candidatos if c]
    return max(validos) if validos else None


def _mapa_de_sistema(db, org):
    """El mapa de carpetas sin persona: solo hace falta la retención heredada."""
    from types import SimpleNamespace
    from app.services.documentos.permisos import mapa
    sistema = SimpleNamespace(id="__sistema__", role="", department=None, team=None, is_superadmin=False,
                              organization_id=org)
    return mapa(db, sistema, org=org)


def disposicion(db, org) -> dict:
    from app.db.bloqueo_legal import bloqueos_activos
    from app.models.documents import Document
    from app.services.documentos.papelera import bloqueo_de, tirar
    m = _mapa_de_sistema(db, org)
    bloqueos = bloqueos_activos(db, org)
    momento, dia = ahora(), hoy()
    informe = {"a_papelera": 0, "pendientes": 0, "bloqueados": 0}
    # D-27: los documentos de un módulo siguen la retención de su tipo (`bloqueo_legal.TIPOS`), no esta.
    for doc in db.query(Document).filter(Document.eliminado_en.is_(None), Document.modulo.is_(None)).all():
        dias = retencion_efectiva(doc, m)
        if not dias:
            continue
        referencia = aware(doc.updated_at or doc.created_at)
        if referencia is None or referencia + timedelta(days=dias) > momento:
            continue
        if doc.conservar_hasta and doc.conservar_hasta >= dia:
            continue
        b = bloqueo_de(db, doc, bloqueos)
        if b is not None:
            informe["bloqueados"] += 1
            continue
        modo = getattr(getattr(doc, "tipo", None), "disposicion", None) or "papelera"
        if modo == "conservar":
            continue
        if modo == "aprobar":
            if doc.disposicion_pendiente_desde is None:
                doc.disposicion_pendiente_desde = momento
                auditar(db, None, "DISPOSITION_PENDING", RECURSO, doc.id, doc.title,
                        metadatos={"retencion_dias": dias}, org=org)
                avisar(db, doc.created_by, "disposicion_pendiente", doc.title, doc.id, dias=dias)
                informe["pendientes"] += 1
            continue
        tirar(db, None, doc, motivo="retencion")
        informe["a_papelera"] += 1
    db.commit()
    return informe


def decidir_disposicion(db, usuario, doc, decision: str, dias_extra: Optional[int] = None) -> dict:
    """`eliminar` (a la papelera) o `conservar` (aplaza `dias_extra`). Pide `documentos.administrar`."""
    from app.core.codigos_de_error import error
    from app.services.documentos.papelera import tirar
    if decision not in ("eliminar", "conservar"):
        raise error(422, "valor_no_valido", valor=str(decision))
    if decision == "eliminar":
        from app.services import reserva_de_documentos as reserva
        reserva.exigir_libre(doc, usuario)
        tirar(db, usuario, doc, motivo="disposicion")
        doc.disposicion_pendiente_desde = None
    else:
        if not dias_extra or int(dias_extra) < 1:
            raise error(422, "documentos_retencion_no_valida")
        doc.conservar_hasta = hoy() + timedelta(days=int(dias_extra))
        doc.disposicion_pendiente_desde = None
    auditar(db, usuario, "DISPOSITION", RECURSO, doc.id, doc.title,
            despues={"decision": decision, "conservar_hasta": doc.conservar_hasta})
    db.commit()
    return {"decision": decision, "conservar_hasta": doc.conservar_hasta.isoformat() if doc.conservar_hasta else None}


def purgar_papelera(db, org) -> dict:
    from app.services.documentos.papelera import purgar_vencidos
    return purgar_vencidos(db, org)


def revision_periodica(db, org) -> dict:
    from app.models.documents import Document
    dia, momento = hoy(), ahora()
    avisados = 0
    for doc in db.query(Document).filter(Document.eliminado_en.is_(None), Document.is_archived.isnot(True),
                                         Document.modulo.is_(None),
                                         Document.proxima_revision.isnot(None),
                                         Document.proxima_revision <= dia,
                                         Document.revision_avisada_en.is_(None)).all():
        doc.revision_avisada_en = momento
        auditar(db, None, "REVIEW_DUE", RECURSO, doc.id, doc.title,
                metadatos={"proxima_revision": doc.proxima_revision}, org=org)
        avisar(db, doc.created_by, "revision_vencida", doc.title, doc.id, fecha=doc.proxima_revision.isoformat())
        avisados += 1
    db.commit()
    return {"avisados": avisados}
