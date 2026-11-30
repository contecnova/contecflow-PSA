"""Fuente `wiki`: páginas de la wiki de proyectos y épicas (F4, 30-11-2026).

- Qué se indexa: cada página activa de un espacio activo (título y `content_text`, el texto plano
  que la wiki ya guarda para su búsqueda). Página o espacio borrados → fuera del índice.
- Permisos: los de la pantalla (`epics_service.acotar_espacios`): un espacio de proyecto, a quien
  ve el proyecto; uno de empresa, al personal interno, y al externo solo si es público.
- Sin persona: nada. **Portal de clientes (F5, D10)**: con `alcance["cliente_portal"]` (el usuario del
  portal), las páginas que ese cliente ya ve en el portal y nada más: visibilidad `portal`, publicadas,
  activas, de un espacio activo de SUS proyectos o de un espacio de empresa de SU empresa (el mismo
  `_portal_visible_wiki_filter` que la pantalla del portal).
- Clasificación (D6): visibilidad `portal` o `public` → `publico`; `team` → `interno`.
"""
from __future__ import annotations

from typing import Optional

from sqlalchemy import and_, false

from app.services.conocimiento.fuentes import _texto

FUENTE = "wiki"


def _pagina(db, org, page_id):
    from app.db.session import sin_filtro_de_tenant
    from app.models.epics import WikiPage
    with sin_filtro_de_tenant(db):
        return db.query(WikiPage).filter(WikiPage.id == page_id, WikiPage.organization_id == org).first()


def clasificacion_de(p) -> str:
    return "publico" if (p.visibility or "team") in ("portal", "public") else "interno"


def _espacio_activo(db, p) -> bool:
    from app.models.epics import WikiSpace
    return db.query(WikiSpace.id).filter(WikiSpace.id == p.space_id, WikiSpace.is_active.isnot(False)).first() is not None


def cargar(db, org, page_id):
    p = _pagina(db, org, page_id)
    if p is None or p.is_active is False or not _espacio_activo(db, p):
        return None
    return _texto.origen(FUENTE, p.id, p.title or "", p.content_text or "", clasificacion_de(p))


def filtro(db, user, F, mapa=None, alcance: Optional[dict] = None):
    from app.models.epics import WikiPage, WikiSpace
    from app.services.epics_service import acotar_espacios
    union = and_(F.fuente == FUENTE, F.fuente_id == WikiPage.id, WikiPage.organization_id == F.organization_id)
    if user is None:
        cliente = (alcance or {}).get("cliente_portal")
        if cliente is None:
            return WikiPage, union, false()
        from app.services.client_portal_service.wiki_y_encuestas import _portal_visible_wiki_filter
        return WikiPage, union, and_(
            WikiSpace.id == WikiPage.space_id, WikiSpace.is_active.isnot(False), WikiPage.is_active.isnot(False),
            WikiPage.visibility == "portal", WikiPage.is_published.is_(True), _portal_visible_wiki_filter(cliente))
    espacios = acotar_espacios(db.query(WikiSpace.id), db, user).filter(WikiSpace.is_active.isnot(False))
    return WikiPage, union, and_(WikiPage.is_active.isnot(False), WikiPage.space_id.in_(espacios))


def clasificaciones(db, user, ids, mapa=None) -> dict:
    from app.models.epics import WikiPage
    if not ids:
        return {}
    return {p.id: clasificacion_de(p) for p in db.query(WikiPage).filter(WikiPage.id.in_(list(ids)))}


def al_indexar(db, org, fuente_id, estado: str) -> None:
    """El estado vive en `conocimiento_indexados`."""


def _activas():
    from app.models.epics import WikiPage, WikiSpace
    from sqlalchemy import select
    return [WikiPage.is_active.isnot(False),
            WikiPage.space_id.in_(select(WikiSpace.id).where(WikiSpace.is_active.isnot(False)))]


def pendientes(db, org, limite: int) -> list[str]:
    from app.models.epics import WikiPage
    return _texto.pendientes_por_fecha(db, org, FUENTE, WikiPage, _activas(), limite)


def todos(db, org) -> list[str]:
    from app.models.epics import WikiPage
    return [i for (i,) in db.query(WikiPage.id).filter(WikiPage.organization_id == org, *_activas())]


def enlace(fuente_id: str, pagina: Optional[int] = None) -> str:
    return f"/wiki?page={fuente_id}"
