"""RGPD del índice de conocimiento: copia (art. 15/20) y supresión (art. 17) de una persona.

- **Copia** (`copia`, la llama `cab_service/gdpr._gdpr_portability_export`): sus preguntas (texto
  ya redactado por la gobernanza de IA, respuesta, citas, canal, fecha) y la lista de fragmentos
  que salen de documentos que ella creó (fuente, versión, página: la ubicación, no el contenido,
  que es de la empresa, como en `documentos/rgpd.py`).
- **Supresión** (`suprimir`, la llama `supresion_service.suprimir_persona`, sin confirmar): borra
  sus preguntas; las que están bajo bloqueo legal (`conocimiento_preguntas` por id, persona o
  canal) se quedan **anonimizadas** (sin persona, sin texto de pregunta). Los fragmentos de
  documentos se conservan con el documento (registros de la empresa, art. 17.3.b/e). Los de
  fuentes personales (`cuaderno`, F4) se borran con su página: aquí, los de sus páginas y los que
  se quedaron sin página (el RGPD del cuaderno corre antes y borra sus cuadernos). Lo que esté bajo
  bloqueo legal se retira sin borrar (`indice.retirar`). La KB, la wiki y las lecciones son de la
  empresa: sus fragmentos siguen la vida de su artículo, página o lección.
- F4: la valoración y su comentario van en la copia; en la supresión se borran con la pregunta
  (o se vacían si la pregunta queda anonimizada por un bloqueo).
"""
from __future__ import annotations
import logging

from typing import Optional

#: Fuentes cuyo contenido es de la persona (no de la empresa): se borran con ella. F4 las activa.
FUENTES_PERSONALES = ("cuaderno",)


def copia(db, user_id: str, org: Optional[str] = None) -> dict:
    from app.db.session import sin_filtro_de_tenant
    from app.models.conocimiento import ConocimientoFragmento as F, ConocimientoPregunta as P
    from app.models.documents import Document
    with sin_filtro_de_tenant(db):
        q = db.query(P).filter(P.user_id == user_id)
        if org:
            q = q.filter(P.organization_id == org)
        preguntas = q.order_by(P.created_at).all()
        mios = db.query(Document.id).filter(Document.created_by == user_id)
        if org:
            mios = mios.filter(Document.organization_id == org)
        ids = [i for (i,) in mios]
        fragmentos = (db.query(F.fuente, F.fuente_id, F.version_num, F.pagina, F.parrafo)
                      .filter(F.fuente == "documento", F.fuente_id.in_(ids), F.retirado_en.is_(None))
                      .order_by(F.fuente_id, F.orden).all()) if ids else []
    return {
        "knowledge_questions": [{"id": p.id, "channel": p.canal, "question": p.pregunta, "answer": p.respuesta,
                                 "citations": p.citas or [], "mode": p.modo, "language": p.idioma,
                                 "rating": p.valoracion, "rating_comment": p.valoracion_comentario,
                                 "created_at": str(p.created_at)[:19] if p.created_at else None}
                                for p in preguntas],
        "knowledge_index_of_my_documents": [{"source": f, "document_id": i, "version": v, "page": pg,
                                             "paragraph": pr} for f, i, v, pg, pr in fragmentos],
        # F5: dónde hay transcripciones de vídeo o audio que subió o pidió (ubicación, no el texto).
        "media_transcriptions": _transcripciones(db, user_id),
    }


def _transcripciones(db, user_id: str) -> list:
    try:
        from app.db.session import sin_filtro_de_tenant
        from app.services.conocimiento.medios import copia_rgpd
        with sin_filtro_de_tenant(db):
            return copia_rgpd(db, user_id)
    except Exception:  # noqa: BLE001  base sin la migración 228
        logging.getLogger(__name__).debug("_transcripciones: excepcion ignorada", exc_info=True)
        return []


def suprimir(db, user) -> dict:
    from app.db.bloqueo_legal import _bloqueo_de, bloqueos_activos
    from app.db.session import sin_filtro_de_tenant
    from app.models.conocimiento import ConocimientoPregunta as P
    informe = {"preguntas": 0, "held": 0, "fragmentos_personales": 0}
    bloqueos: dict = {}
    with sin_filtro_de_tenant(db):
        for p in db.query(P).filter(P.user_id == user.id).all():
            if p.organization_id not in bloqueos:
                bloqueos[p.organization_id] = bloqueos_activos(db, p.organization_id)
            if _bloqueo_de("conocimiento_preguntas", p, bloqueos[p.organization_id]) is not None:
                p.user_id, p.pregunta, p.valoracion_comentario = None, None, None
                informe["held"] += 1
            else:
                db.delete(p)
                informe["preguntas"] += 1
        informe["fragmentos_personales"] = _suprimir_fuentes_personales(db, user)
        # F5: quién pidió una transcripción queda anonimizado (la transcripción sigue a su documento).
        from app.services.conocimiento.medios import suprimir_rgpd
        informe["transcripciones_anonimizadas"] = suprimir_rgpd(db, user.id)
    return informe


def _suprimir_fuentes_personales(db, user) -> int:
    """Fragmentos del cuaderno de la persona (o huérfanos de páginas ya borradas). Sin confirmar."""
    from app.models.conocimiento import ConocimientoFragmento as F
    from app.models.cuaderno import NotebookPage
    from app.services.conocimiento import indice
    n = 0
    for org, fuente, fuente_id in (db.query(F.organization_id, F.fuente, F.fuente_id)
                                   .filter(F.fuente.in_(FUENTES_PERSONALES)).distinct().all()):
        pagina = db.query(NotebookPage.owner_id).filter(NotebookPage.id == fuente_id).first()
        if pagina is None or pagina[0] == user.id:
            r = indice.retirar(db, org, fuente, fuente_id)
            n += int(r.get("borrados", 0))
    return n
