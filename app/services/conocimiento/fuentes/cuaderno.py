"""Fuente `cuaderno`: páginas de «Mi cuaderno», SOLO si su dueño lo activa (D8, F4, 30-11-2026).

- **Privado por defecto**: un cuaderno entra en el índice solo si su DUEÑO marca «Incluir en el
  índice» (`notebooks.en_indice`, falso por defecto; lo cambia solo el dueño, con auditoría
  `INDEX_ON`/`INDEX_OFF`). Es un ajuste de cada persona sobre cada uno de sus cuadernos: nadie más
  (ni dirección ni superadministrador) lo puede activar. Al desactivarlo, sus páginas salen del
  índice (se retiran sus fragmentos).
- Qué se indexa: cada página viva (título y texto plano) de un cuaderno con el ajuste activo.
  Página en la papelera → no sale en la búsqueda; purgada o cuaderno desactivado → fuera.
- Permisos: `cuaderno.acceso.filtro_paginas_legibles`, el MISMO de la pantalla: el dueño y aquello
  que se le comparte expresamente (persona, equipo o departamento). Activar el índice NO amplía
  quién lo lee: solo hace que quien ya lo podía leer lo encuentre también en la búsqueda común.
- Sin persona (portal): nada.
- Clasificación (D6): `interno`.
- RGPD: es contenido personal; sus fragmentos se borran con la página y con la persona
  (`conocimiento/rgpd.FUENTES_PERSONALES`).
"""
from __future__ import annotations

from typing import Optional

from sqlalchemy import and_, false, select

from app.services.conocimiento.fuentes import _texto
from app.services.conocimiento.fuentes._base import EN_PAPELERA

FUENTE = "cuaderno"
CLASIFICACION = "interno"


def _pagina(db, org, page_id):
    from app.db.session import sin_filtro_de_tenant
    from app.models.cuaderno import NotebookPage
    with sin_filtro_de_tenant(db):
        return db.query(NotebookPage).filter(NotebookPage.id == page_id, NotebookPage.organization_id == org).first()


def _cuadernos_en_indice():
    from app.models.cuaderno import Notebook
    return select(Notebook.id).where(Notebook.en_indice.is_(True), Notebook.deleted_at.is_(None))


def cargar(db, org, page_id):
    from app.db.session import sin_filtro_de_tenant
    from app.models.cuaderno import Notebook
    p = _pagina(db, org, page_id)
    if p is None:
        return None
    with sin_filtro_de_tenant(db):
        nb = db.query(Notebook).filter(Notebook.id == p.notebook_id, Notebook.organization_id == org).first()
    if nb is None or not nb.en_indice:
        return None                    # el dueño no lo activó (o lo desactivó): fuera del índice
    if p.deleted_at is not None or nb.deleted_at is not None:
        return EN_PAPELERA
    return _texto.origen(FUENTE, p.id, p.title or "", p.content_text or "", CLASIFICACION)


def filtro(db, user, F, mapa=None, alcance: Optional[dict] = None):
    from app.models.cuaderno import NotebookPage as P
    from app.services.cuaderno.acceso import filtro_paginas_legibles
    union = and_(F.fuente == FUENTE, F.fuente_id == P.id, P.organization_id == F.organization_id)
    if user is None:
        return P, union, false()
    return P, union, and_(P.deleted_at.is_(None), P.notebook_id.in_(_cuadernos_en_indice()),
                          filtro_paginas_legibles(db, user))


def clasificaciones(db, user, ids, mapa=None) -> dict:
    return {i: CLASIFICACION for i in ids or ()}


def al_indexar(db, org, fuente_id, estado: str) -> None:
    """El estado vive en `conocimiento_indexados`."""


def pendientes(db, org, limite: int) -> list[str]:
    from app.models.cuaderno import NotebookPage as P
    return _texto.pendientes_por_fecha(db, org, FUENTE, P, [P.deleted_at.is_(None),
                                                            P.notebook_id.in_(_cuadernos_en_indice())], limite)


def todos(db, org) -> list[str]:
    from app.models.cuaderno import NotebookPage as P
    return [i for (i,) in db.query(P.id).filter(P.organization_id == org, P.deleted_at.is_(None),
                                                P.notebook_id.in_(_cuadernos_en_indice()))]


def del_cuaderno(db, org, notebook_id: str) -> list[str]:
    """Todas las páginas de un cuaderno (para indexarlas o retirarlas al cambiar el ajuste)."""
    from app.models.cuaderno import NotebookPage as P
    return [i for (i,) in db.query(P.id).filter(P.organization_id == org, P.notebook_id == notebook_id)]


def enlace(fuente_id: str, pagina: Optional[int] = None) -> str:
    return f"/notebook?page={fuente_id}"
