"""Papelera: tirar, restaurar y purgar documentos y carpetas, con el bloqueo legal por delante.

Manual: docs/DOCUMENTOS.md §6.

- **Tirar** no borra nada: marca `eliminado_en` (y el lote, para restaurar junto lo que se tiró
  junto). Una carpeta se tira con todo lo que cuelga de ella. Las carpetas sembradas (raíz,
  contenedores y carpetas de ficha) no se tiran.
- **Restaurar** devuelve lo del mismo lote. Un documento suelto vuelve a su carpeta si sigue
  viva; si no, a la raíz.
- **Purgar** (a mano por `documentos.administrar`, o la tarea diaria pasados
  `DOCUMENTOS_PAPELERA_DIAS`) borra de verdad (filas y ficheros), **salvo** lo que coincide con un
  bloqueo legal activo: eso se queda en la papelera y se cuenta. El `before_flush` de
  `app/db/bloqueo_legal.py` lo impide además venga de donde venga.
- Todo queda en la auditoría encadenada (`TRASH`, `RESTORE`, `PURGE`, `PURGE_HELD`).
"""
from __future__ import annotations

from app.db.buscar_texto import empieza_por
import logging
import uuid
from datetime import timedelta

from app.core.codigos_de_error import error
from app.services.documentos import eventos
from app.services.documentos.comun import RECURSO, RECURSO_CARPETA, ahora, auditar, tiene_capacidad

logger = logging.getLogger(__name__)


# ── Documentos ───────────────────────────────────────────────────────────────

def tirar(db, usuario, doc, *, lote=None, motivo: str = "manual") -> None:
    if doc.eliminado_en is not None:
        raise error(409, "documento_ya_en_papelera")
    doc.eliminado_en, doc.eliminado_por = ahora(), getattr(usuario, "id", None)
    doc.eliminado_lote = lote or str(uuid.uuid4())
    auditar(db, usuario, "TRASH", RECURSO, doc.id, doc.title, metadatos={"motivo": motivo, "lote": doc.eliminado_lote},
            org=doc.organization_id)
    eventos.emitir(db, "documento_papelera", doc.organization_id, documento_id=doc.id)


#: Dónde vuelve un documento cuya carpeta sigue en la papelera (F4): con su carpeta o a la raíz.
DESTINOS = ("carpeta", "raiz")


def restaurar(db, usuario, doc, destino=None) -> None:
    """Saca el documento de la papelera.

    F4 (30-11-2026): si su carpeta sigue en la papelera, quien restaura lo dice expresamente:
    `destino="carpeta"` restaura también la carpeta (desde la más alta del camino que esté en la
    papelera, con lo que se tiró con ella; hay que poder restaurarla) y `destino="raiz"` lo deja en
    la raíz. Sin decirlo → 409 `documento_carpeta_en_papelera` (la pantalla ofrece las dos). Si la
    carpeta ya no existe, a la raíz.
    """
    from app.models.documents import DocumentoCarpeta
    from app.services.documentos.carpetas import raiz
    if doc.eliminado_en is None:
        raise error(409, "documento_no_en_papelera")
    if destino is not None and destino not in DESTINOS:
        raise error(422, "documento_destino_no_valido", validos=", ".join(DESTINOS))
    carpeta = db.get(DocumentoCarpeta, doc.carpeta_id) if doc.carpeta_id else None
    if carpeta is not None and carpeta.eliminado_en is not None:
        if destino is None:
            raise error(409, "documento_carpeta_en_papelera", carpeta_id=carpeta.id, carpeta=carpeta.nombre)
        if destino == "carpeta":
            restaurar_carpeta(db, usuario, carpeta_a_restaurar(db, carpeta), confirmar=False)
            if doc.eliminado_en is None:      # volvió con su carpeta (mismo lote)
                return
            if db.get(DocumentoCarpeta, doc.carpeta_id).eliminado_en is not None:
                doc.carpeta_id = raiz(db, doc.organization_id).id
        else:
            doc.carpeta_id = raiz(db, doc.organization_id).id
    elif carpeta is None:
        doc.carpeta_id = raiz(db, doc.organization_id).id
    doc.eliminado_en = doc.eliminado_por = doc.eliminado_lote = None
    doc.disposicion_pendiente_desde = None
    auditar(db, usuario, "RESTORE", RECURSO, doc.id, doc.title, despues={"carpeta_id": doc.carpeta_id})
    eventos.emitir(db, "documento_restaurado", doc.organization_id, documento_id=doc.id)


def _bloqueo(db, doc, bloqueos):
    return bloqueo_de(db, doc, bloqueos)


def bloqueo_de(db, doc, bloqueos):
    """El bloqueo legal que retiene `doc`, o None.

    Además de los campos del documento (`app/db/bloqueo_legal.py`), un bloqueo por `carpeta_id`
    retiene **toda la rama**: los documentos de sus subcarpetas también (la ruta materializada
    lo dice sin más consultas que la de la carpeta del documento).
    """
    from app.db.bloqueo_legal import _bloqueo_de
    from app.models.documents import DocumentoCarpeta
    directo = _bloqueo_de("documents", doc, bloqueos)
    if directo is not None or not doc.carpeta_id:
        return directo
    por_carpeta = [b for b in bloqueos if b.entity in ("*", "documents") and b.field == "carpeta_id"]
    if not por_carpeta:
        return None
    carpeta = db.get(DocumentoCarpeta, doc.carpeta_id)
    ruta = carpeta.ruta if carpeta is not None else ""
    return next((b for b in por_carpeta if f"/{b.value}/" in ruta), None)


def purgar(db, usuario, docs, *, org) -> dict:
    """Borra de verdad lo que no está bloqueado. Los ficheros, tras confirmar."""
    from app.db.bloqueo_legal import bloqueos_activos
    bloqueos = bloqueos_activos(db, org)
    claves, borrados, retenidos = [], 0, 0
    for doc in docs:
        if doc.eliminado_en is None:
            continue
        b = _bloqueo(db, doc, bloqueos)
        if b is not None:
            retenidos += 1
            auditar(db, usuario, "PURGE_HELD", RECURSO, doc.id, doc.title,
                    metadatos={"caso": b.case_reference}, org=org)
            continue
        claves.extend(v.file_key for v in doc.versions if v.file_key)
        for v in doc.versions:
            eventos.emitir(db, "version_baja", org, documento_id=doc.id, version_id=v.id)
        auditar(db, usuario, "PURGE", RECURSO, doc.id, doc.title,
                metadatos={"versiones": len(doc.versions), "eliminado_en": doc.eliminado_en}, org=org)
        eventos.emitir(db, "documento_purgado", org, documento_id=doc.id)
        db.delete(doc)
        borrados += 1
    if borrados:
        # D-26: los enlaces de etiqueta se van con el documento (clave ajena en cascada); las etiquetas
        # libres que ya no lleve nadie se borran, como antes desaparecían las filas de `document_tags`.
        from app.services import etiquetas
        db.flush()
        etiquetas.limpiar_libres_sin_uso(db, org)
    db.commit()
    _borrar_ficheros(claves)
    return {"purgados": borrados, "retenidos_por_bloqueo": retenidos}


def vaciar(db, usuario, *, org) -> dict:
    """Purga toda la papelera visible para la sesión (la empresa la pone su filtro), salvo lo bloqueado.

    02-12-2026: la consulta vivía en el endpoint (capa API sin acceso a base).
    """
    from app.models.documents import Document
    # 08-12-2026: además del filtro de la sesión, la empresa explícita (es un borrado definitivo).
    docs = db.query(Document).filter(Document.organization_id == org, Document.eliminado_en.isnot(None)).all()
    return purgar(db, usuario, docs, org=org)


def _borrar_ficheros(claves) -> None:
    from app.services.s3_service import file_storage
    for clave in claves:
        try:
            file_storage.delete_file(clave)
        except Exception:
            logger.warning("documentos: no se pudo borrar el fichero %s de la papelera", clave, exc_info=True)


def listar(db, usuario, *, de_la_empresa: bool = False) -> list[dict]:
    """Lo que hay en la papelera: lo que puedo administrar o, con `documentos.administrar`, todo."""
    from app.models.documents import Document
    from app.services.documentos.permisos import ADMIN, mapa, nivel_en_documento
    # D-27: lo de un módulo (p. ej. un adjunto retirado de un chat) no está en la papelera del gestor.
    q = (db.query(Document).filter(Document.eliminado_en.isnot(None), Document.modulo.is_(None))
         .order_by(Document.eliminado_en.desc()))
    filas = q.all()
    if not de_la_empresa:
        m = mapa(db, usuario)
        filas = [d for d in filas if nivel_en_documento(db, usuario, d, m).nivel >= ADMIN]
    return [{"id": d.id, "title": d.title, "carpeta_id": d.carpeta_id, "eliminado_en": d.eliminado_en.isoformat(),
             "eliminado_por": d.eliminado_por, "lote": d.eliminado_lote} for d in filas]


# ── Carpetas ─────────────────────────────────────────────────────────────────

def tirar_carpeta(db, usuario, carpeta) -> dict:
    from app.models.documents import Document
    from app.services.documentos.carpetas import ENTIDADES_PROTEGIDAS, descendientes
    from app.services.documentos.permisos import exigir_carpeta
    if carpeta.entidad in ENTIDADES_PROTEGIDAS or carpeta.padre_id is None:
        raise error(409, "carpeta_protegida")
    if not tiene_capacidad(db, usuario, "documentos.administrar"):
        exigir_carpeta(db, usuario, carpeta.id, "admin")
    rama = descendientes(db, carpeta)
    if any(c.entidad in ENTIDADES_PROTEGIDAS for c in rama):
        raise error(409, "carpeta_protegida")
    lote, momento = str(uuid.uuid4()), ahora()
    ids = [c.id for c in rama]
    for c in rama:
        if c.eliminado_en is None:
            c.eliminado_en, c.eliminado_por, c.eliminado_lote = momento, usuario.id, lote
    docs = db.query(Document).filter(Document.carpeta_id.in_(ids), Document.eliminado_en.is_(None)).all()
    from app.services import reserva_de_documentos as reserva
    for d in docs:
        reserva.exigir_libre(d, usuario)
        tirar(db, usuario, d, lote=lote, motivo="carpeta")
    auditar(db, usuario, "TRASH", RECURSO_CARPETA, carpeta.id, carpeta.nombre,
            metadatos={"carpetas": len(rama), "documentos": len(docs), "lote": lote})
    db.commit()
    return {"carpetas": len(rama), "documentos": len(docs), "lote": lote}


def carpeta_a_restaurar(db, carpeta):
    """La carpeta más alta de la papelera en el camino de `carpeta` (una carpeta cuyo padre sigue
    en la papelera no se restaura sola: se restaura desde arriba)."""
    from app.models.documents import DocumentoCarpeta
    actual = carpeta
    while actual.padre_id:
        padre = db.get(DocumentoCarpeta, actual.padre_id)
        if padre is None or padre.eliminado_en is None:
            break
        actual = padre
    return actual


def listar_carpetas(db, usuario, *, de_la_empresa: bool = False) -> list[dict]:
    """Carpetas en la papelera (F4): las que tiré yo o, con `documentos.administrar`, todas.

    Cada una dice si es la raíz de lo que se tiró junto (`es_raiz_del_lote`), lo que volvería al
    restaurarla (`carpetas`, `documentos` del lote) y si su padre sigue en la papelera.
    """
    from sqlalchemy import func
    from app.models.documents import Document, DocumentoCarpeta
    q = db.query(DocumentoCarpeta).filter(DocumentoCarpeta.eliminado_en.isnot(None))
    if not de_la_empresa:
        q = q.filter(DocumentoCarpeta.eliminado_por == usuario.id)
    filas = q.order_by(DocumentoCarpeta.eliminado_en.desc()).all()
    lotes = list({c.eliminado_lote for c in filas if c.eliminado_lote})
    carpetas_por_lote = dict(db.query(DocumentoCarpeta.eliminado_lote, func.count(DocumentoCarpeta.id))
                             .filter(DocumentoCarpeta.eliminado_lote.in_(lotes))
                             .group_by(DocumentoCarpeta.eliminado_lote).all()) if lotes else {}
    docs_por_lote = dict(db.query(Document.eliminado_lote, func.count(Document.id))
                         .filter(Document.eliminado_lote.in_(lotes))
                         .group_by(Document.eliminado_lote).all()) if lotes else {}
    salida = []
    for c in filas:
        padre = db.get(DocumentoCarpeta, c.padre_id) if c.padre_id else None
        salida.append({
            "id": c.id, "nombre": c.nombre, "padre_id": c.padre_id,
            "eliminado_en": c.eliminado_en.isoformat() if c.eliminado_en else None,
            "eliminado_por": c.eliminado_por, "lote": c.eliminado_lote,
            "es_raiz_del_lote": padre is None or padre.eliminado_lote != c.eliminado_lote,
            "padre_en_papelera": bool(padre is not None and padre.eliminado_en is not None),
            "carpetas": int(carpetas_por_lote.get(c.eliminado_lote, 1)),
            "documentos": int(docs_por_lote.get(c.eliminado_lote, 0)),
        })
    return salida


def restaurar_carpeta(db, usuario, carpeta, *, confirmar: bool = True) -> dict:
    from app.models.documents import Document, DocumentoCarpeta
    if carpeta.eliminado_en is None:
        raise error(409, "documento_no_en_papelera")
    padre = db.get(DocumentoCarpeta, carpeta.padre_id) if carpeta.padre_id else None
    if padre is not None and padre.eliminado_en is not None and padre.eliminado_lote != carpeta.eliminado_lote:
        raise error(409, "carpeta_padre_en_papelera")
    if not tiene_capacidad(db, usuario, "documentos.administrar"):
        if carpeta.eliminado_por != usuario.id:
            raise error(403, "carpeta_acceso_insuficiente", motivo="papelera")
    lote = carpeta.eliminado_lote
    carpetas = db.query(DocumentoCarpeta).filter(DocumentoCarpeta.eliminado_lote == lote).all()
    for c in carpetas:
        c.eliminado_en = c.eliminado_por = c.eliminado_lote = None
    docs = db.query(Document).filter(Document.eliminado_lote == lote).all()
    for d in docs:
        restaurar(db, usuario, d)
    auditar(db, usuario, "RESTORE", RECURSO_CARPETA, carpeta.id, carpeta.nombre,
            metadatos={"carpetas": len(carpetas), "documentos": len(docs), "lote": lote})
    if confirmar:
        db.commit()
    return {"carpetas": len(carpetas), "documentos": len(docs)}


# ── Purga diaria ─────────────────────────────────────────────────────────────

def purgar_vencidos(db, org) -> dict:
    """La tarea diaria: lo que lleva más de `DOCUMENTOS_PAPELERA_DIAS` en la papelera."""
    from app.models.documents import Document, DocumentoCarpeta
    from app.services.documentos.comun import dias_de_papelera
    corte = ahora() - timedelta(days=dias_de_papelera(db, org))
    # D-27: los documentos de un módulo siguen la retención de su tipo, no la papelera del gestor.
    vencidos = db.query(Document).filter(Document.eliminado_en.isnot(None), Document.eliminado_en < corte,
                                         Document.modulo.is_(None)).all()
    informe = purgar(db, None, vencidos, org=org)
    # Carpetas vencidas y vacías (sin documentos, ni en la papelera, en toda su rama).
    carpetas = 0
    for c in (db.query(DocumentoCarpeta).filter(DocumentoCarpeta.eliminado_en.isnot(None),
                                                DocumentoCarpeta.eliminado_en < corte)
              .order_by(DocumentoCarpeta.profundidad.desc()).all()):
        rama = db.query(DocumentoCarpeta.id).filter(empieza_por(DocumentoCarpeta.ruta, c.ruta))
        if db.query(Document.id).filter(Document.carpeta_id.in_(rama)).first() is not None:
            continue
        if db.query(DocumentoCarpeta.id).filter(DocumentoCarpeta.padre_id == c.id).first() is not None:
            continue
        auditar(db, None, "PURGE", RECURSO_CARPETA, c.id, c.nombre, org=org)
        db.delete(c)
        db.flush()
        carpetas += 1
    db.commit()
    informe["carpetas_purgadas"] = carpetas
    return informe


# ── Desde la API (01-12-2026): la transacción la cierra el servicio, no el endpoint ──
# (`tests/test_sin_commits_en_la_api.py`). Los trabajos por lotes siguen usando `tirar`/`restaurar`.

def tirar_y_confirmar(db, usuario, doc) -> None:
    tirar(db, usuario, doc)
    db.commit()


def restaurar_y_confirmar(db, usuario, doc, destino=None) -> None:
    restaurar(db, usuario, doc, destino=destino)
    db.commit()
