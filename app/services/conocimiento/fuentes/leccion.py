"""Fuente `leccion`: lecciones aprendidas (F4, 30-11-2026).

- Qué se indexa: cada lección (código y título; qué pasó, causa, impacto y recomendación, un
  párrafo cada uno). Borrada → fuera del índice.
- Permisos: `lecciones.predicado_visibles`, la MISMA regla que su pantalla (admin y validadores
  todas; las de un incidente de seguridad solo admin; empleados y externos, lo validado o lo suyo).
- Sin persona (portal): nada.
- Clasificación (D6): las de un incidente de seguridad → `confidencial` (no salen a una IA
  externa con el tope por defecto); el resto → `interno`.

La recomendación de lecciones (`lecciones.recomendar`) sigue con su vector propio y sus reglas de
contexto: no es una búsqueda de texto libre.
"""
from __future__ import annotations

from typing import Optional

from sqlalchemy import and_, false, true

from app.services.conocimiento.fuentes import _texto

FUENTE = "leccion"


def _leccion(db, org, leccion_id):
    from app.db.session import sin_filtro_de_tenant
    from app.models.lecciones import Leccion
    with sin_filtro_de_tenant(db):
        return db.query(Leccion).filter(Leccion.id == leccion_id, Leccion.organization_id == org).first()


def clasificacion_de(l) -> str:
    return "confidencial" if l.origen_tipo == "security_incident" else "interno"


def cargar(db, org, leccion_id):
    l = _leccion(db, org, leccion_id)
    if l is None:
        return None
    texto = "\n\n".join(x for x in (l.que_paso, l.causa, l.impacto, l.recomendacion) if x)
    return _texto.origen(FUENTE, l.id, f"{l.codigo} {l.titulo or ''}".strip(), texto, clasificacion_de(l))


def filtro(db, user, F, mapa=None, alcance: Optional[dict] = None):
    from app.models.lecciones import Leccion
    from app.services.lecciones import predicado_visibles
    union = and_(F.fuente == FUENTE, F.fuente_id == Leccion.id, Leccion.organization_id == F.organization_id)
    if user is None:
        return Leccion, union, false()
    predicado = predicado_visibles(db, user)
    return Leccion, union, true() if predicado is None else predicado


def clasificaciones(db, user, ids, mapa=None) -> dict:
    from app.models.lecciones import Leccion
    if not ids:
        return {}
    return {l.id: clasificacion_de(l) for l in db.query(Leccion).filter(Leccion.id.in_(list(ids)))}


def al_indexar(db, org, fuente_id, estado: str) -> None:
    """El estado vive en `conocimiento_indexados`."""


def pendientes(db, org, limite: int) -> list[str]:
    from app.models.lecciones import Leccion
    return _texto.pendientes_por_fecha(db, org, FUENTE, Leccion, [], limite)


def todos(db, org) -> list[str]:
    from app.models.lecciones import Leccion
    return [i for (i,) in db.query(Leccion.id).filter(Leccion.organization_id == org)]


def enlace(fuente_id: str, pagina: Optional[int] = None) -> str:
    return f"/lessons?leccion={fuente_id}"
