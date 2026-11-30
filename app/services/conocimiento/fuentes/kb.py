"""Fuente `kb`: artículos de la base de conocimiento del Service Desk (F4, 30-11-2026).

Es la ÚNICA base de conocimiento: la «KB de IA» (`ai_kb_articles`, deuda #62) se fusionó en
`sd_kb_articles` con la migración 226 (mismos ids, `is_ai_generated = True`). Sus vectores viven
aquí, en el índice común (se retiraron `sd_kb_articles.embedding` y `embedding_vec`).

- Qué se indexa: cada artículo no archivado (título con su número, resumen y cuerpo). Archivado o
  borrado → fuera del índice.
- Permisos (los de la pantalla, `endpoints/service_desk/kb.py`): personal interno, todo lo no
  archivado de su empresa; externo (subcontratado), solo lo publicado; sin persona (portal de
  clientes o trabajo de sistema), lo publicado y, con `alcance["solo_publico"]`, solo lo público.
  `alcance["solo_publicado"]` (sugerencias y contexto para la IA) acota a lo publicado a todos.
- Clasificación (D6): publicado y público → `publico`; el resto → `interno`.
"""
from __future__ import annotations

from typing import Optional

from sqlalchemy import and_

from app.services.conocimiento.fuentes import _texto

FUENTE = "kb"


def _articulo(db, org, articulo_id):
    from app.db.session import sin_filtro_de_tenant
    from app.models.service_desk import KBArticle
    with sin_filtro_de_tenant(db):
        return db.query(KBArticle).filter(KBArticle.id == articulo_id, KBArticle.organization_id == org).first()


def _estado(a) -> str:
    return getattr(a.status, "value", a.status) or "draft"


def clasificacion_de(a) -> str:
    return "publico" if _estado(a) == "published" and a.is_public else "interno"


def texto_de(a) -> str:
    return "\n\n".join(t for t in (a.summary, a.body) if t)


def cargar(db, org, articulo_id):
    a = _articulo(db, org, articulo_id)
    if a is None or _estado(a) == "archived":
        return None
    return _texto.origen(FUENTE, a.id, f"[{a.number}] {a.title or ''}", texto_de(a), clasificacion_de(a))


def filtro(db, user, F, mapa=None, alcance: Optional[dict] = None):
    from app.models.service_desk import KBArticle, KBStatus
    alcance = alcance or {}
    union = and_(F.fuente == FUENTE, F.fuente_id == KBArticle.id, KBArticle.organization_id == F.organization_id)
    conds = [KBArticle.status != KBStatus.archived]
    externo = False
    if user is not None:
        from app.services.politica_de_visibilidad import es_externo
        externo = es_externo(user)
    if user is None or externo or alcance.get("solo_publicado") or alcance.get("solo_publico"):
        conds.append(KBArticle.status == KBStatus.published)
    if alcance.get("solo_publico"):
        conds.append(KBArticle.is_public.is_(True))
    return KBArticle, union, and_(*conds)


def clasificaciones(db, user, ids, mapa=None) -> dict:
    from app.models.service_desk import KBArticle
    if not ids:
        return {}
    return {a.id: clasificacion_de(a) for a in db.query(KBArticle).filter(KBArticle.id.in_(list(ids)))}


def al_indexar(db, org, fuente_id, estado: str) -> None:
    """El estado vive en `conocimiento_indexados` (la KB no tiene columna propia)."""


def pendientes(db, org, limite: int) -> list[str]:
    from app.models.service_desk import KBArticle, KBStatus
    return _texto.pendientes_por_fecha(db, org, FUENTE, KBArticle, [KBArticle.status != KBStatus.archived], limite)


def todos(db, org) -> list[str]:
    from app.models.service_desk import KBArticle, KBStatus
    return [i for (i,) in db.query(KBArticle.id).filter(KBArticle.organization_id == org,
                                                        KBArticle.status != KBStatus.archived)]


def enlace(fuente_id: str, pagina: Optional[int] = None) -> str:
    return f"/service-desk?kb={fuente_id}"
