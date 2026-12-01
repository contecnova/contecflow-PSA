"""Etiquetas comunes (01-12-2026, DUPLICADOS.md D-26, migración 244).

Un solo modelo para las etiquetas de toda la herramienta. Antes había tres tablas con tres
semánticas (`notebook_tags`, `wiki_tags` + `wiki_page_tags`, `document_tags`); ahora la semántica es
un atributo de la fila:

- `ambito`:
  - `privada`: de una persona (`owner_id`). Solo la ve y la usa su dueña. Son las propias del
    cuaderno (`contexto = "cuaderno"`); se aplican por su `clave` dentro del contenido de la página
    (el índice de la página, `notebook_items`, las recoge) y no llevan enlaces.
  - `espacio`: catálogo compartido de un espacio de la wiki (`space_id`), con color; se aplica a
    las páginas con un enlace.
  - `libre`: texto libre de la empresa (una fila por nombre y contexto); se aplica a los documentos
    del gestor con un enlace.
- `contexto`: el módulo que la usa (`cuaderno`, `wiki`, `documentos`).

`EtiquetaEnlace` aplica una etiqueta a un objeto. Cada tipo de objeto tiene su clave ajena con
`ON DELETE CASCADE` (`wiki_page_id`, `documento_id`): borrar el objeto borra sus enlaces en la base,
como antes `wiki_page_tags` y `document_tags`. `objeto_tipo` dice cuál está puesta.

Servicio único: `app/services/etiquetas.py`. Pieza única de interfaz: `Etiqueta` del kit
(`frontend/src/components/ui/Etiqueta.tsx`). RGPD: las privadas son datos de su dueña (copia y
supresión en `app/services/cuaderno/rgpd.py`; baja en `app/db/cuaderno_baja.py`).
"""
import uuid

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Index, String
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.db.base import Base

AMBITOS = ("privada", "espacio", "libre")
CONTEXTOS = ("cuaderno", "wiki", "documentos")
#: Tipo de objeto del enlace → columna de su clave ajena.
OBJETOS = {"wiki_page": "wiki_page_id", "documento": "documento_id"}


def _uuid() -> str:
    return str(uuid.uuid4())


class Etiqueta(Base):
    __tablename__ = "etiquetas"
    __table_args__ = (
        Index("ix_etiquetas_contexto", "organization_id", "contexto", "ambito"),
    )

    id = Column(String(36), primary_key=True, default=_uuid)
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    ambito = Column(String(20), nullable=False)                 # privada | espacio | libre
    contexto = Column(String(30), nullable=False)               # cuaderno | wiki | documentos
    owner_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    space_id = Column(String(36), ForeignKey("wiki_spaces.id", ondelete="CASCADE"), nullable=True, index=True)
    clave = Column(String(40), nullable=True)                   # la del cuaderno (`u_...`)
    nombre = Column(String(100), nullable=False, index=True)
    color = Column(String(20), nullable=True)
    icono = Column(String(30), nullable=True)
    is_active = Column(Boolean, nullable=False, default=True, server_default="1")
    created_by = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    enlaces = relationship("EtiquetaEnlace", back_populates="etiqueta", cascade="all, delete-orphan",
                           passive_deletes=True)

    def __repr__(self) -> str:
        return f"<Etiqueta id={self.id!r} ambito={self.ambito!r} nombre={self.nombre!r}>"


class EtiquetaEnlace(Base):
    __tablename__ = "etiquetas_enlaces"
    __table_args__ = (
        Index("ix_etiquetas_enlaces_objeto", "objeto_tipo", "wiki_page_id", "documento_id"),
    )

    id = Column(String(36), primary_key=True, default=_uuid)
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    etiqueta_id = Column(String(36), ForeignKey("etiquetas.id", ondelete="CASCADE"), nullable=False, index=True)
    objeto_tipo = Column(String(30), nullable=False)            # wiki_page | documento
    wiki_page_id = Column(String(36), ForeignKey("wiki_pages.id", ondelete="CASCADE"), nullable=True, index=True)
    documento_id = Column(String(36), ForeignKey("documents.id", ondelete="CASCADE"), nullable=True, index=True)
    created_by = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    etiqueta = relationship("Etiqueta", back_populates="enlaces", lazy="joined")

    def __repr__(self) -> str:
        return f"<EtiquetaEnlace id={self.id!r} objeto_tipo={self.objeto_tipo!r}>"
