"""Enlaces documento ↔ ficha (D13): la ÚNICA forma de unir un documento con una ficha.

Manual: docs/DOCUMENTOS.md §9. F4 (30-11-2026, migración 226): se retiraron las 5 FK de
`documents` (`project_id`, `client_id`, `milestone_id`, `task_id`, `ticket_id`); lo que quedaba en
ellas pasó aquí. Las lecturas por ficha (`/by-project`, `/by-task`, `/by-ticket`, la carpeta del
cliente, el permiso implícito del proyecto) van por esta tabla (`de_la_ficha`).

F5 (30-11-2026, §27.6): se retiraron los atributos de compatibilidad del modelo
(`Document.project_id`, …). Crear: `asegurar`/`asegurar_fichas`; leer: `ficha_de`/`fichas_de`;
consultar: `de_la_ficha`. La API sigue aceptando y devolviendo los nombres antiguos
(`FK_A_ENTIDAD`), convertidos aquí.
"""
from __future__ import annotations

from typing import Optional

from app.core.codigos_de_error import error
from app.services.documentos.comun import RECURSO, auditar
from app.services.documentos import fichas
from app.services.documentos.fichas import entrada
from sqlalchemy import and_, select

#: PENDIENTE 40 (09-12-2026): ya no hay lista fija de entidades enlazables aquí. Cada modelo declara su ficha
#: (`__ficha__ = Ficha(...)`, `app/models/fichas.py`) y `documentos/fichas.registro()` las descubre.

#: Nombres antiguos (las FK retiradas en F4) -> entidad del enlace.
FK_A_ENTIDAD = {"project_id": "project", "client_id": "client", "milestone_id": "milestone",
                "task_id": "task", "ticket_id": "ticket"}


def de_la_ficha(entidad: str, entidad_id: str):
    """Predicado SQL sobre `Document`: está enlazado con esa ficha (lecturas por ficha, D13).

    D-27 (docs/DOCUMENTOS.md §28): solo documentos del gestor; los propiedad de un módulo (p. ej. los
    documentos del portal del cliente, enlazados al proyecto) los lee su módulo
    (`app/services/documentos/adjuntos.enlazado`)."""
    # import tardío: ciclo con app.models.documents
    from app.models.documents import Document, DocumentoEnlace
    return and_(Document.modulo.is_(None), Document.id.in_(select(DocumentoEnlace.documento_id).where(
        DocumentoEnlace.entidad == entidad, DocumentoEnlace.entidad_id == entidad_id,
        DocumentoEnlace.organization_id == Document.organization_id)))


def _modelo(entidad: str):
    return entrada(entidad).modelo


#: Nombre de la entidad en los errores (`no_encontrado`, `que=`), ya traducido en la interfaz.
QUE = {"project": "proyecto", "client": "cliente", "milestone": "hito", "task": "tarea", "ticket": "ticket",
       "contract": "contrato", "lesson": "leccion", "expense": "gasto", "budget": "presupuesto",
       "kb_article": "articulo"}


def validar_ficha(db, entidad: str, entidad_id: str, org: Optional[str] = None) -> None:
    M = _modelo(entidad)
    q = db.query(M.id).filter(M.id == entidad_id)
    if org:
        q = q.filter(M.organization_id == org)
    if q.first() is None:
        raise error(404, "no_encontrado", que=QUE.get(entidad, "ficha"))


def asegurar(db, doc, entidad: str, entidad_id: str, usuario=None):
    """El enlace (lo crea si falta). No audita: lo usa el alta del documento, ya auditada.

    El enlace es SIEMPRE de la empresa del documento (si aún no la tiene, se guarda antes para que
    la sesión la selle) y entra en `doc.enlaces`, así que se lee al momento (`ficha_de`)."""
    # import tardío: ciclo con app.models.documents
    from app.models.documents import DocumentoEnlace
    _modelo(entidad)   # 422 si no es una ficha declarada
    entidad_id = str(entidad_id)
    for e in list(doc.enlaces or []):
        if e.entidad == entidad and e.entidad_id == entidad_id:
            return e
    if doc.id is not None:
        fila = (db.query(DocumentoEnlace).filter(DocumentoEnlace.documento_id == doc.id,
                                                 DocumentoEnlace.entidad == entidad,
                                                 DocumentoEnlace.entidad_id == entidad_id).first())
        if fila is not None:
            return fila
    if not doc.organization_id:
        db.flush()
    fila = DocumentoEnlace(organization_id=doc.organization_id, entidad=entidad, entidad_id=entidad_id,
                           created_by=getattr(usuario, "id", None))
    doc.enlaces.append(fila)        # documento_id lo pone la relación al guardar
    return fila


def asegurar_fichas(db, doc, usuario=None, **ids) -> None:
    """Los enlaces de los nombres antiguos (`project_id=…`, `client_id=…`, …) que traigan valor."""
    for campo, valor in ids.items():
        if campo not in FK_A_ENTIDAD:
            raise error(422, "documentos_entidad_no_valida", entidad=campo, validas=sorted(FK_A_ENTIDAD))
        if valor:
            asegurar(db, doc, FK_A_ENTIDAD[campo], valor, usuario)


def ficha_de(doc, entidad: str) -> Optional[str]:
    """El id de la ficha de esa clase enlazada con el documento (la del enlace más antiguo)."""
    enlaces = [e for e in (getattr(doc, "enlaces", None) or []) if e.entidad == entidad]
    if not enlaces:
        return None
    return sorted(enlaces, key=lambda e: (e.created_at is None, str(e.created_at or "")))[0].entidad_id


def fichas_de(doc) -> dict:
    """{nombre antiguo: id} de las 5 fichas de siempre (lo que devuelve la API, D13)."""
    return {campo: ficha_de(doc, entidad) for campo, entidad in FK_A_ENTIDAD.items()}


def listar(db, doc) -> list[dict]:
    """Los enlaces con la etiqueta «código · nombre» de la ficha (nunca su id a la vista) y la ruta de su pantalla."""
    # import tardío: ciclo con app.models.documents
    from app.models.documents import DocumentoEnlace
    filas = db.query(DocumentoEnlace).filter(DocumentoEnlace.organization_id == doc.organization_id,
                                             DocumentoEnlace.documento_id == doc.id).all()
    por_clase: dict = {}
    for e in filas:
        por_clase.setdefault(e.entidad, []).append(e.entidad_id)
    nombres = {clase: fichas.etiquetas(db, doc.organization_id, clase, ids) for clase, ids in por_clase.items()}
    return [{"id": e.id, "entidad": e.entidad, "entidad_id": e.entidad_id, "rol": e.rol,
             "nombre": nombres.get(e.entidad, {}).get(e.entidad_id),
             "ruta": fichas.ruta(e.entidad, e.entidad_id) if nombres.get(e.entidad, {}).get(e.entidad_id) else None,
             "created_at": e.created_at.isoformat() if e.created_at else None}
            for e in filas]


def enlazar(db, usuario, doc, entidad: str, entidad_id: str) -> dict:
    # import tardío: ciclo con app.models.documents
    from app.models.documents import DocumentoEnlace
    validar_ficha(db, entidad, entidad_id, doc.organization_id)
    if db.query(DocumentoEnlace.id).filter(DocumentoEnlace.documento_id == doc.id, DocumentoEnlace.entidad == entidad,
                                           DocumentoEnlace.entidad_id == entidad_id).first() is not None:
        raise error(409, "documento_enlace_ya_existe")
    e = asegurar(db, doc, entidad, entidad_id, usuario)
    db.flush()
    auditar(db, usuario, "LINK", RECURSO, doc.id, doc.title, despues={"entidad": entidad, "entidad_id": entidad_id})
    db.commit()
    return {"id": e.id, "entidad": entidad, "entidad_id": entidad_id}


def desenlazar(db, usuario, doc, enlace_id: str) -> None:
    # import tardío: ciclo con app.models.documents
    from app.models.documents import DocumentoEnlace
    e = db.query(DocumentoEnlace).filter(DocumentoEnlace.id == enlace_id, DocumentoEnlace.documento_id == doc.id).first()
    if e is None:
        raise error(404, "no_encontrado", que="enlace")
    auditar(db, usuario, "UNLINK", RECURSO, doc.id, doc.title, antes={"entidad": e.entidad, "entidad_id": e.entidad_id})
    if e in (doc.enlaces or []):
        doc.enlaces.remove(e)
    db.delete(e)
    db.commit()
