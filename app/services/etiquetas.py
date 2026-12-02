"""Servicio común de etiquetas (01-12-2026, DUPLICADOS.md D-26, migración 244).

Un solo servicio para las etiquetas de toda la herramienta (modelo `app/models/etiquetas.py`):

- **privadas** (`ambito = "privada"`): las propias de una persona en su cuaderno. Solo las ve y las
  borra su dueña; se aplican por su clave dentro de la página (no llevan enlaces).
- **de espacio** (`ambito = "espacio"`): el catálogo de un espacio de la wiki, con color; baja lógica
  (`is_active`) y no se dan de baja mientras alguna página las use.
- **libres** (`ambito = "libre"`): texto libre de la empresa por contexto (hoy, los documentos del
  gestor). Una fila por nombre; poner la misma etiqueta en dos documentos reutiliza la fila. Al quitar
  la última aplicación, la etiqueta libre se borra (como antes desaparecía la fila de `document_tags`).

Las rutas de cada módulo (cuaderno, wiki, documentos) siguen con su forma de respuesta; todas llaman
aquí. Errores con `app/core/codigos_de_error.error` (forma común en JSON).
"""
from __future__ import annotations

from typing import Iterable, Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.codigos_de_error import ErrorConCodigo, error
from app.models.etiquetas import AMBITOS, CONTEXTOS, OBJETOS, Etiqueta, EtiquetaEnlace

#: Contexto de las etiquetas libres de cada tipo de objeto.
CONTEXTO_DE_OBJETO = {"wiki_page": "wiki", "documento": "documentos"}


def _columna(objeto_tipo: str):
    if objeto_tipo not in OBJETOS:
        raise ErrorConCodigo("valor_no_valido", detail=f"tipo de objeto de etiqueta desconocido: {objeto_tipo}",
                             valor=objeto_tipo)
    return getattr(EtiquetaEnlace, OBJETOS[objeto_tipo])


# ── Etiquetas ─────────────────────────────────────────────────────────────────

def crear(db: Session, *, ambito: str, contexto: str, nombre: str, organization_id: Optional[str] = None,
          owner_id: Optional[str] = None, space_id: Optional[str] = None, clave: Optional[str] = None,
          color: Optional[str] = None, icono: Optional[str] = None, created_by: Optional[str] = None) -> Etiqueta:
    """Alta de una etiqueta (no confirma). Valida que el ámbito lleve su dueño o su espacio."""
    if ambito not in AMBITOS or contexto not in CONTEXTOS:
        raise ErrorConCodigo("valor_no_valido", detail=f"etiqueta con ámbito o contexto desconocido: {ambito}/{contexto}",
                             valor=f"{ambito}/{contexto}")
    if ambito == "privada" and not owner_id:
        raise ErrorConCodigo("etiqueta_privada_sin_duena", detail="una etiqueta privada necesita su dueña")
    if ambito == "espacio" and not space_id:
        raise ErrorConCodigo("etiqueta_de_espacio_sin_espacio", detail="una etiqueta de espacio necesita su espacio")
    e = Etiqueta(ambito=ambito, contexto=contexto, nombre=nombre, owner_id=owner_id, space_id=space_id,
                 clave=clave, color=color, icono=icono, created_by=created_by)
    if organization_id:
        e.organization_id = organization_id
    db.add(e)
    db.flush()
    return e


def obtener(db: Session, etiqueta_id: str, *, ambito: Optional[str] = None, contexto: Optional[str] = None,
            activa: bool = True) -> Optional[Etiqueta]:
    q = db.query(Etiqueta).filter(Etiqueta.id == etiqueta_id)
    if ambito:
        q = q.filter(Etiqueta.ambito == ambito)
    if contexto:
        q = q.filter(Etiqueta.contexto == contexto)
    if activa:
        q = q.filter(Etiqueta.is_active.is_(True))
    return q.first()


def de_espacio(db: Session, space_id: str) -> list[Etiqueta]:
    """El catálogo activo de un espacio de la wiki."""
    return (db.query(Etiqueta)
            .filter(Etiqueta.ambito == "espacio", Etiqueta.space_id == space_id, Etiqueta.is_active.is_(True))
            .order_by(Etiqueta.created_at, Etiqueta.id).all())


def privadas(db: Session, owner_id: str, contexto: str = "cuaderno") -> list[Etiqueta]:
    """Las etiquetas privadas de una persona, por orden de alta."""
    return (db.query(Etiqueta)
            .filter(Etiqueta.ambito == "privada", Etiqueta.contexto == contexto, Etiqueta.owner_id == owner_id)
            .order_by(Etiqueta.created_at, Etiqueta.id).all())


def cuantas_privadas(db: Session, owner_id: str, contexto: str = "cuaderno") -> int:
    return int(db.query(func.count(Etiqueta.id)).filter(
        Etiqueta.ambito == "privada", Etiqueta.contexto == contexto, Etiqueta.owner_id == owner_id).scalar() or 0)


def borrar_privadas_de(db: Session, owner_id: str) -> int:
    """Supresión RGPD o baja de una persona: borra todas sus etiquetas privadas. Devuelve cuántas."""
    return db.query(Etiqueta).filter(Etiqueta.ambito == "privada", Etiqueta.owner_id == owner_id) \
        .delete(synchronize_session=False)


def cambiar(db: Session, etiqueta: Etiqueta, *, nombre: Optional[str] = None, color: Optional[str] = None,
            icono: Optional[str] = None) -> Etiqueta:
    if nombre is not None:
        etiqueta.nombre = nombre
    if color is not None:
        etiqueta.color = color
    if icono is not None:
        etiqueta.icono = icono
    db.flush()
    return etiqueta


def usos(db: Session, etiqueta_ids: Iterable[str]) -> dict[str, int]:
    """Cuántos objetos lleva cada etiqueta."""
    ids = [i for i in etiqueta_ids if i]
    if not ids:
        return {}
    return dict(db.query(EtiquetaEnlace.etiqueta_id, func.count(EtiquetaEnlace.id))
                .filter(EtiquetaEnlace.etiqueta_id.in_(ids)).group_by(EtiquetaEnlace.etiqueta_id).all())


def dar_de_baja(db: Session, etiqueta: Etiqueta) -> None:
    """Baja lógica de una etiqueta de catálogo. No se puede si algún objeto la lleva (400 `etiqueta_en_uso`)."""
    n = usos(db, [etiqueta.id]).get(etiqueta.id, 0)
    if n > 0:
        raise error(400, "etiqueta_en_uso", n=n)
    etiqueta.is_active = False
    db.flush()


def borrar(db: Session, etiqueta: Etiqueta) -> None:
    """Borrado físico (las privadas; sus enlaces, si los hubiera, en cascada)."""
    db.delete(etiqueta)
    db.flush()


# ── Enlaces ───────────────────────────────────────────────────────────────────

def enlazar(db: Session, etiqueta: Etiqueta, objeto_tipo: str, objeto_id: str, *,
            usuario_id: Optional[str] = None) -> EtiquetaEnlace:
    """Pone la etiqueta en el objeto (idempotente; no confirma)."""
    col = _columna(objeto_tipo)
    ya = db.query(EtiquetaEnlace).filter(EtiquetaEnlace.etiqueta_id == etiqueta.id,
                                         EtiquetaEnlace.objeto_tipo == objeto_tipo, col == objeto_id).first()
    if ya is not None:
        return ya
    enlace = EtiquetaEnlace(etiqueta_id=etiqueta.id, objeto_tipo=objeto_tipo, created_by=usuario_id,
                            **{OBJETOS[objeto_tipo]: objeto_id})
    enlace.organization_id = etiqueta.organization_id
    db.add(enlace)
    db.flush()
    return enlace


def desenlazar(db: Session, etiqueta_id: str, objeto_tipo: str, objeto_id: str) -> int:
    """Quita la etiqueta del objeto. Devuelve cuántos enlaces se quitaron (0 o 1)."""
    col = _columna(objeto_tipo)
    n = 0
    for enlace in db.query(EtiquetaEnlace).filter(EtiquetaEnlace.etiqueta_id == etiqueta_id,
                                                  EtiquetaEnlace.objeto_tipo == objeto_tipo, col == objeto_id).all():
        db.delete(enlace)
        n += 1
    db.flush()
    return n


def enlaces_de(db: Session, objeto_tipo: str, objeto_id: str) -> list[EtiquetaEnlace]:
    col = _columna(objeto_tipo)
    return (db.query(EtiquetaEnlace).filter(EtiquetaEnlace.objeto_tipo == objeto_tipo, col == objeto_id)
            .order_by(EtiquetaEnlace.created_at, EtiquetaEnlace.id).all())


def objetos_con(db: Session, etiqueta_id: str, objeto_tipo: str) -> list[str]:
    """Los ids de los objetos que llevan la etiqueta."""
    col = _columna(objeto_tipo)
    return [r[0] for r in db.query(col).filter(EtiquetaEnlace.etiqueta_id == etiqueta_id,
                                               EtiquetaEnlace.objeto_tipo == objeto_tipo).all()]


# ── Libres (texto) ────────────────────────────────────────────────────────────

def _libre(db: Session, contexto: str, nombre: str, organization_id: Optional[str]) -> Optional[Etiqueta]:
    q = db.query(Etiqueta).filter(Etiqueta.ambito == "libre", Etiqueta.contexto == contexto,
                                  Etiqueta.nombre == nombre)
    if organization_id:
        q = q.filter(Etiqueta.organization_id == organization_id)
    return q.order_by(Etiqueta.created_at, Etiqueta.id).first()


def poner_libre(db: Session, objeto_tipo: str, objeto_id: str, nombre: str, *,
                organization_id: Optional[str] = None, usuario_id: Optional[str] = None) -> EtiquetaEnlace:
    """Pone una etiqueta de texto libre en el objeto (la crea si la empresa no la tenía)."""
    contexto = CONTEXTO_DE_OBJETO[objeto_tipo]
    e = _libre(db, contexto, nombre, organization_id) or crear(
        db, ambito="libre", contexto=contexto, nombre=nombre, organization_id=organization_id, created_by=usuario_id)
    return enlazar(db, e, objeto_tipo, objeto_id, usuario_id=usuario_id)


def quitar_libre(db: Session, objeto_tipo: str, objeto_id: str, nombre: str, *,
                 organization_id: Optional[str] = None) -> bool:
    """Quita la etiqueta libre del objeto; si ya no la lleva nadie, la borra. ¿Estaba puesta?"""
    contexto = CONTEXTO_DE_OBJETO[objeto_tipo]
    e = _libre(db, contexto, nombre, organization_id)
    if e is None:
        return False
    quitadas = desenlazar(db, e.id, objeto_tipo, objeto_id)
    if not usos(db, [e.id]).get(e.id):
        db.delete(e)
        db.flush()
    return quitadas > 0


def nombres_libres_de(db: Session, objeto_tipo: str, objeto_id: str) -> list[str]:
    return [en.etiqueta.nombre for en in enlaces_de(db, objeto_tipo, objeto_id)
            if en.etiqueta is not None and en.etiqueta.ambito == "libre"]


def con_alguna_libre(objeto_tipo: str, nombres: Iterable[str]):
    """Subconsulta con los ids de los objetos que llevan alguna de esas etiquetas libres (para filtrar)."""
    col = _columna(objeto_tipo)
    from sqlalchemy import select
    return (select(col).join(Etiqueta, Etiqueta.id == EtiquetaEnlace.etiqueta_id)
            .where(EtiquetaEnlace.objeto_tipo == objeto_tipo, Etiqueta.ambito == "libre",
                   Etiqueta.nombre.in_(list(nombres))))


def limpiar_libres_sin_uso(db: Session, organization_id: Optional[str] = None) -> int:
    """Borra las etiquetas libres que ya no lleva ningún objeto (p. ej., tras purgar documentos)."""
    usadas = db.query(EtiquetaEnlace.etiqueta_id)
    q = db.query(Etiqueta).filter(Etiqueta.ambito == "libre", ~Etiqueta.id.in_(usadas))
    if organization_id:
        q = q.filter(Etiqueta.organization_id == organization_id)
    return q.delete(synchronize_session=False)
