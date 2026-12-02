"""Piezas comunes de las fuentes de TEXTO del índice (F4): KB, wiki, lecciones y cuaderno.

A diferencia de un documento (fichero con versiones), estas fuentes son filas con texto:

- `origen(...)`: el `Origen` con el texto ya en memoria; la huella es la del título, el texto y la
  clasificación (si no cambia nada, el indexado dice `sin_cambios`).
- `pendientes_por_fecha(...)`: lo que falta en el índice (nunca indexado) o cambió después de
  indexarse (`updated_at`/`created_at` posterior a `conocimiento_indexados.indexado_en`). Es lo que
  hace el **reindexado inicial** tras la migración 226 y lo que recoge `conocimiento-reintentar`
  si un evento se perdió (sin cola, worker caído): el índice no depende de estar suscrito.
"""
from __future__ import annotations

from typing import Optional

from sqlalchemy import and_, func, or_

from app.services.conocimiento.extraer import Bloque, Extraccion
from app.services.conocimiento.fuentes._base import Origen
from app.services.conocimiento.trocear import huella


def extraccion(texto: str) -> Extraccion:
    """Párrafos numerados (cita por párrafo), sin páginas."""
    bloques, n = [], 0
    for trozo in (texto or "").replace("\r\n", "\n").split("\n\n"):
        limpio = " ".join(trozo.split())
        if limpio:
            n += 1
            bloques.append(Bloque(texto=limpio, parrafo=n))
    return Extraccion(bloques=bloques, extractor="texto")


def origen(fuente: str, fuente_id: str, titulo: str, texto: str, clasificacion: str,
           idioma: Optional[str] = None) -> Origen:
    completo = f"{titulo or ''}\n\n{texto or ''}".strip()
    return Origen(fuente=fuente, fuente_id=fuente_id, titulo=(titulo or "")[:255], clasificacion=clasificacion,
                  extraer=lambda: extraccion(completo), huella=huella(f"{clasificacion}\n{completo}"),
                  idioma=idioma)


def pendientes_por_fecha(db, org: str, fuente: str, Modelo, condiciones: list, limite: int) -> list[str]:
    from app.models.conocimiento import ConocimientoIndexado as E
    cambio = func.coalesce(Modelo.updated_at, Modelo.created_at)
    q = (db.query(Modelo.id)
         .outerjoin(E, and_(E.organization_id == Modelo.organization_id, E.fuente == fuente, E.fuente_id == Modelo.id))
         .filter(Modelo.organization_id == org, *condiciones,
                 or_(E.id.is_(None),
                     and_(E.estado.in_(("indexado", "sin_texto")),
                          or_(E.indexado_en.is_(None), E.indexado_en < cambio))))
         .limit(limite))
    return [i for (i,) in q]
