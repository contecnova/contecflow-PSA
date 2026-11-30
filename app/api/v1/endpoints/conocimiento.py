"""Índice de conocimiento: búsqueda híbrida y preguntas con cita (F2 del gestor documental, 30-11-2026).

Manual: docs/DOCUMENTOS.md §19. Prefijo `/api/v1/conocimiento` (el nombre es de código; en
pantalla es «Documentos», D15).

| Ruta | Capacidad | Qué |
|---|---|---|
| `GET /conocimiento/buscar?q=` | `documentos.ver` | Fragmentos que puedo leer, con su cita (híbrida o texto) |
| `POST /conocimiento/preguntar` | `conocimiento.preguntar` | Respuesta con cita, abstención o extractos (D6) |
| `GET /conocimiento/preguntas` | `conocimiento.preguntar` | Mis preguntas (historial) |
| `POST /conocimiento/preguntas/{id}/valorar` | `conocimiento.preguntar` + ser quien preguntó | +1/−1 con comentario (F4); un −1 apunta un hueco de conocimiento |
| `GET /conocimiento/documentos/{id}/estado` | `documentos.ver` + lector del documento | Estado del índice del documento |
| `POST /conocimiento/documentos/{id}/reindexar` | `documentos.ver` + editor del documento | Reindexar ese documento |
| `GET /conocimiento/estado` | `documentos.administrar` | Salud del índice de la empresa |
| `POST /conocimiento/reindexar` | `documentos.administrar` | Reindexar la empresa (en cola, por lotes) |

Permisos de los datos: los de F1 (`documentos.permisos.legibles`) aplicados en SQL ANTES de ordenar.
ABAC por el prefijo (`document`, lectura). Cada búsqueda y pregunta deja su entrada encadenada.
"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.abac_enforce import enforce_abac
from app.core.deps import get_db, requiere_capacidad
from app.core.responses import APIResponse
from app.models.user import User
from app.schemas.conocimiento import PreguntaIn, ReindexarIn, ValoracionIn
from app.services.conocimiento import buscar as _buscar, eventos as _eventos, indice as _indice
from app.services.conocimiento import preguntar as _preguntar, salud as _salud

router = APIRouter(prefix="/conocimiento", tags=["Documentos (índice y preguntas)"])

VER = "documentos.ver"
PREGUNTAR = "conocimiento.preguntar"
ADMINISTRAR = "documentos.administrar"

# El índice se entera de los cambios de documentos (contrato de F1) en el proceso de la API.
_eventos.registrar()


def _org(db, user):
    from app.core.codigos_de_error import error
    from app.services.documentos.comun import empresa_de
    org = empresa_de(db, user)
    if not org:
        raise error(409, "empresa_requerida", tabla="conocimiento_fragmentos")
    return org


@router.get("/buscar", summary="Buscar en los documentos que puedo leer (híbrida, con cita)")
def buscar(q: str = Query(..., min_length=1, max_length=1000), limite: int = Query(None, ge=1, le=50),
           carpeta_id: str = Query(None, max_length=36), documento_id: list[str] = Query(None),
           db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad(VER))):
    enforce_abac(db, current_user, "document", action="read")
    return APIResponse.ok(data=_buscar.buscar_auditado(
        db, current_user, q, canal="pantalla", limite=limite, documento_ids=documento_id or None,
        carpeta_id=carpeta_id))


@router.post("/preguntar", summary="Preguntar a los documentos: respuesta con cita exacta (o abstención)")
def preguntar(payload: PreguntaIn, db: Session = Depends(get_db),
              current_user: User = Depends(requiere_capacidad(PREGUNTAR))):
    enforce_abac(db, current_user, "document", action="read")
    return APIResponse.ok(data=_preguntar.preguntar(
        db, current_user, payload.pregunta, canal="pantalla", documento_ids=payload.documento_ids,
        carpeta_id=payload.carpeta_id))


@router.get("/preguntas", summary="Mis preguntas a los documentos")
def mis_preguntas(page: int = Query(1, ge=1), page_size: int = Query(25, ge=1, le=100),
                  db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad(PREGUNTAR))):
    return APIResponse.ok(data=_preguntar.mis_preguntas(db, current_user, pagina=page, tam=page_size))


@router.post("/preguntas/{pregunta_id}/valorar", summary="Valorar una respuesta (útil o no, con comentario)")
def valorar(pregunta_id: str, payload: ValoracionIn, db: Session = Depends(get_db),
            current_user: User = Depends(requiere_capacidad(PREGUNTAR))):
    return APIResponse.ok(data=_preguntar.valorar(db, current_user, pregunta_id, payload.valor, payload.comentario))


def _documento_con_nivel(db, user, doc_id: str, nivel: str):
    from app.services.documents_service import get_document_or_404
    from app.services.documentos.permisos import exigir_documento
    doc = get_document_or_404(db, doc_id, user)
    exigir_documento(db, user, doc, nivel)
    return doc


@router.get("/documentos/{doc_id}/estado", summary="Estado del índice de un documento")
def estado_de_documento(doc_id: str, db: Session = Depends(get_db),
                        current_user: User = Depends(requiere_capacidad(VER))):
    enforce_abac(db, current_user, "document", doc_id, action="read")
    doc = _documento_con_nivel(db, current_user, doc_id, "viewer")
    from app.services.conocimiento.fuentes import documento
    return APIResponse.ok(data={"documento_id": doc.id, "estado_indice": doc.estado_indice,
                                "detalle": _indice.estado_de(db, doc.organization_id, documento.FUENTE, doc.id)})


@router.post("/documentos/{doc_id}/reindexar", summary="Reindexar un documento (editor)")
def reindexar_documento(doc_id: str, db: Session = Depends(get_db),
                        current_user: User = Depends(requiere_capacidad(VER))):
    enforce_abac(db, current_user, "document", doc_id, action="update")
    doc = _documento_con_nivel(db, current_user, doc_id, "editor")
    from app.core.segundo_plano import EN_COLA, encolar
    from app.services.conocimiento.fuentes import documento
    from app.services.documentos.comun import auditar
    _indice.marcar_pendiente(db, doc.organization_id, documento.FUENTE, doc.id)
    auditar(db, current_user, "CONOCIMIENTO_REINDEXAR", "documents", doc.id, doc.title)
    db.commit()
    r = encolar(_indice.indexar_en_fondo, documento.FUENTE, doc.id, forzar=True, _sesion=db)
    return APIResponse.ok(data={"documento_id": doc.id, "estado": "en_cola" if r is EN_COLA else r})


@router.get("/estado", summary="Salud del índice de la empresa")
def estado(db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad(ADMINISTRAR))):
    return APIResponse.ok(data=_salud.estado(db, _org(db, current_user)))


@router.post("/reindexar", summary="Reindexar toda la empresa (en cola, por lotes)")
def reindexar(payload: ReindexarIn = None, db: Session = Depends(get_db),
              current_user: User = Depends(requiere_capacidad(ADMINISTRAR))):
    from app.core.segundo_plano import EN_COLA, encolar
    from app.services.documentos.comun import auditar
    if payload is not None and payload.documento_id:
        return reindexar_documento(payload.documento_id, db, current_user)
    org = _org(db, current_user)
    auditar(db, current_user, "CONOCIMIENTO_REINDEXAR", "conocimiento", org, None,
            metadatos={"forzar": bool(payload.forzar) if payload is not None else True})
    db.commit()
    r = encolar(_indice.reindexar_empresa, forzar=bool(payload.forzar) if payload is not None else True, _sesion=db)
    return APIResponse.ok(data={"estado": "en_cola" if r is EN_COLA else r})
