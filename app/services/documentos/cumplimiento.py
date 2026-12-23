"""Controles del gestor documental para el informe de cumplimiento (`informe_de_cumplimiento.generar`).

Se llama dentro del bloque sin filtro de empresa del informe: cada consulta acota por
`organization_id == org` en la misma consulta.

- `document_control`: documentos vigentes con la revisión periódica vencida y disposiciones
  pendientes de decisión desde hace más de 30 días → `attention`.
- `information_classification`: reparto por clasificación propia, documentos sin tipo y carpetas
  restringidas → `info` (la clasificación efectiva se calcula por documento; aquí la propia).
- `document_retention_holds`: lo que está en la papelera retenido por un bloqueo legal y lo que el
  índice de conocimiento (F2) marcó como fallido → `info`.
"""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy import func

from app.services.documentos.comun import ahora, hoy
from app.core.config import settings


def controles(db, org: str, _control) -> list:
    from app.models.documents import Document, DocumentoCarpeta
    salida = []
    # D-27 (docs/DOCUMENTOS.md §28): los controles del gestor miran sus documentos; los de los módulos se
    # cuentan aparte (`module_documents`: cuántos guarda cada módulo en el gestor).
    de_la_empresa = (Document.organization_id == org) & Document.modulo.is_(None)
    vivos = (de_la_empresa, Document.eliminado_en.is_(None))

    revision_vencida = db.query(func.count(Document.id)).filter(
        *vivos, Document.proxima_revision.isnot(None), Document.proxima_revision < hoy()).scalar() or 0
    disposicion_antigua = db.query(func.count(Document.id)).filter(
        *vivos, Document.disposicion_pendiente_desde.isnot(None),
        Document.disposicion_pendiente_desde < ahora() - timedelta(days=settings.DOCUMENTOS_DISPOSICION_PENDIENTE_DIAS)).scalar() or 0
    salida.append(_control(
        "document_control", "attention" if (revision_vencida or disposicion_antigua) else "pass",
        {"review_overdue": revision_vencida, "disposition_pending_30d": disposicion_antigua},
        "gestor documental: revisión periódica por tipo y disposición al fin de la retención (docs/DOCUMENTOS.md §5-§6)",
        ("ISO27001 A.5.37", "ISO9001 7.5.3", "TISAX 1.2.4")))

    por_nivel = dict(db.query(func.coalesce(Document.clasificacion, "por_defecto"), func.count(Document.id))
                     .filter(*vivos).group_by(func.coalesce(Document.clasificacion, "por_defecto")).all())
    sin_tipo = db.query(func.count(Document.id)).filter(*vivos, Document.tipo_id.is_(None)).scalar() or 0
    restringidas = db.query(func.count(DocumentoCarpeta.id)).filter(
        DocumentoCarpeta.organization_id == org, DocumentoCarpeta.eliminado_en.is_(None),
        DocumentoCarpeta.clasificacion == "restringido").scalar() or 0
    salida.append(_control(
        "information_classification", "info",
        {"documents_by_own_classification": por_nivel, "documents_without_type": sin_tipo,
         "restricted_folders": restringidas,
         "module_documents": dict(db.query(Document.modulo, func.count(Document.id))
                                  .filter(Document.organization_id == org, Document.modulo.isnot(None))
                                  .group_by(Document.modulo).all())},
        "clasificación de la información en 4 niveles (D6) y tope de envío a IA externa (docs/DOCUMENTOS.md §7)",
        ("ISO27001 A.5.12", "ISO27001 A.5.13", "TISAX 1.3.2")))

    en_papelera = db.query(func.count(Document.id)).filter(de_la_empresa, Document.eliminado_en.isnot(None)).scalar() or 0
    fallidos = db.query(func.count(Document.id)).filter(*vivos, Document.estado_indice == "fallido").scalar() or 0
    salida.append(_control(
        "document_retention_holds", "info",
        {"in_recycle_bin": en_papelera, "index_failed": fallidos},
        "papelera con purga que respeta el bloqueo legal (también por carpeta y su rama; docs/DOCUMENTOS.md §6)",
        ("ISO27001 A.5.33", "GDPR art. 5.1.e")))
    return salida
