"""Gestor documental F1: árbol, permisos de carpeta, tipos, papelera, clasificación, estados de
versión, enlaces y disposición (30-11-2026; docs/DOCUMENTOS.md §10).

Mismo prefijo que Documentos (`/api/v1/documents`) y montado ANTES que `documents.router` en
`routers/delivery.py`: si no, `GET /documents/{doc_id}` se tragaría `/documents/carpetas`.

Capacidades (`app/core/capacidades.py`): `documentos.ver` (personal interno) abre el gestor; lo
que cada uno puede hacer en una carpeta o un documento lo decide su nivel heredado
(`app/services/documentos/permisos.py`). `documentos.gestionar` (dirección y PM) crea y cambia
tipos documentales y crea carpetas en cualquier sitio. `documentos.administrar` (dirección)
pone permisos en cualquier carpeta, ve y purga la papelera de la empresa y decide la disposición.
ABAC por el prefijo `/api/v1/documents` (`document`) y, en lo que toca un documento, por objeto.
"""
from fastapi import APIRouter, Depends, Query, Request
from typing import Optional

from sqlalchemy.orm import Session

from app.core.abac_enforce import enforce_abac
from app.core.deps import get_db, requiere_capacidad
from app.core.responses import APIResponse
from app.models.user import User
from app.schemas.documentos import (
    CarpetaCambiar, CarpetaCrear, Clasificar, Concesion, Decision, Destino, Disposicion, Enlace, Metadatos,
    RestaurarIn, TipoCambiar, TipoCrear,
)
from app.services.documentos import (
    carpetas as _carpetas, concesiones as _concesiones, enlaces as _enlaces, favoritos as _favoritos,
    fichas as _fichas, papelera as _papelera,
    servicio as _servicio, tipos as _tipos, trabajos as _trabajos, versiones as _versiones,
)

router = APIRouter(prefix="/documents", tags=["Documentos (gestor)"])

# ── Clasificación (D6) ───────────────────────────────────────────────────────

@router.get("/clasificaciones", summary="Niveles de clasificación, el de la empresa y el tope para la IA externa")
def clasificaciones(db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("documentos.ver"))):
    from app.services.documentos.comun import CLASIFICACIONES, clasificacion_por_defecto, empresa_de, tope_ia_externa
    org = empresa_de(db, current_user)
    return APIResponse.ok(data={"niveles": list(CLASIFICACIONES), "por_defecto": clasificacion_por_defecto(db, org),
                                "tope_ia_externa": tope_ia_externa(db, org)})


# ── Favoritos y fichas enlazables (PENDIENTE 40, 09-12-2026) ─────────────────

@router.get("/favoritos", summary="Mis documentos favoritos (los que aún puedo leer)")
def mis_favoritos(db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("documentos.ver"))):
    items = _favoritos.mios(db, current_user)
    return APIResponse.ok(data={"items": items, "total": len(items)})


@router.get("/fichas-enlazables", summary="Clases de ficha que puedo buscar para enlazar un documento")
def fichas_enlazables(db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("documentos.ver"))):
    items = _fichas.disponibles(db, current_user)
    return APIResponse.ok(data={"items": items, "total": len(items)})


@router.get("/fichas-enlazables/{entidad}", summary="Buscar fichas de una clase por código o nombre")
def buscar_fichas(entidad: str, q: str = Query("", max_length=100), limite: int = Query(20, ge=1, le=50),
                  db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("documentos.ver"))):
    items = _fichas.buscar(db, current_user, entidad, q, limite)
    return APIResponse.ok(data={"items": items, "total": len(items)})


# ── Carpetas ─────────────────────────────────────────────────────────────────

@router.get("/carpetas", summary="Árbol de carpetas visible para mí")
def arbol(db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("documentos.ver"))):
    items = _carpetas.arbol(db, current_user)
    return APIResponse.ok(data={"items": items, "total": len(items)})


@router.post("/carpetas", summary="Crear carpeta")
def crear_carpeta(payload: CarpetaCrear, db: Session = Depends(get_db),
                  current_user: User = Depends(requiere_capacidad("documentos.ver"))):
    c = _carpetas.crear(db, current_user, payload.model_dump())
    return APIResponse.ok(data=_carpetas.detalle(db, current_user, c))


@router.get("/carpetas/{carpeta_id}", summary="Detalle de una carpeta (políticas efectivas y mi nivel)")
def ver_carpeta(carpeta_id: str, db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("documentos.ver"))):
    return APIResponse.ok(data=_carpetas.detalle(db, current_user, _carpetas.obtener(db, carpeta_id)))


@router.patch("/carpetas/{carpeta_id}", summary="Cambiar nombre, tipo por defecto, clasificación, retención o herencia")
def cambiar_carpeta(carpeta_id: str, payload: CarpetaCambiar, db: Session = Depends(get_db),
                    current_user: User = Depends(requiere_capacidad("documentos.ver"))):
    c = _carpetas.actualizar(db, current_user, _carpetas.obtener(db, carpeta_id), payload.model_dump(exclude_unset=True))
    return APIResponse.ok(data=_carpetas.detalle(db, current_user, c))


@router.post("/carpetas/{carpeta_id}/mover", summary="Mover la carpeta (con su rama) a otra")
def mover_carpeta(carpeta_id: str, payload: Destino, db: Session = Depends(get_db),
                  current_user: User = Depends(requiere_capacidad("documentos.ver"))):
    c = _carpetas.mover(db, current_user, _carpetas.obtener(db, carpeta_id), payload.carpeta_id)
    return APIResponse.ok(data=_carpetas.detalle(db, current_user, c))


@router.post("/carpetas/{carpeta_id}/papelera", summary="Mandar la carpeta (y lo que contiene) a la papelera")
def tirar_carpeta(carpeta_id: str, db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("documentos.ver"))):
    return APIResponse.ok(data=_papelera.tirar_carpeta(db, current_user, _carpetas.obtener(db, carpeta_id)))


@router.post("/carpetas/{carpeta_id}/restaurar", summary="Restaurar una carpeta de la papelera (con lo que se tiró con ella)")
def restaurar_carpeta(carpeta_id: str, db: Session = Depends(get_db),
                      current_user: User = Depends(requiere_capacidad("documentos.ver"))):
    carpeta = _carpetas.obtener(db, carpeta_id, en_papelera=True)
    return APIResponse.ok(data=_papelera.restaurar_carpeta(db, current_user, carpeta))


@router.get("/carpetas/{carpeta_id}/permisos", summary="Concesiones de la carpeta")
def permisos_de_carpeta(carpeta_id: str, db: Session = Depends(get_db),
                        current_user: User = Depends(requiere_capacidad("documentos.ver"))):
    items = _concesiones.listar(db, current_user, _carpetas.obtener(db, carpeta_id))
    return APIResponse.ok(data={"items": items, "total": len(items)})


@router.post("/carpetas/{carpeta_id}/permisos", summary="Conceder (o denegar) acceso a la carpeta y lo que cuelga")
def conceder_en_carpeta(carpeta_id: str, payload: Concesion, db: Session = Depends(get_db),
                        current_user: User = Depends(requiere_capacidad("documentos.ver"))):
    return APIResponse.ok(data=_concesiones.conceder(db, current_user, _carpetas.obtener(db, carpeta_id),
                                                     payload.model_dump()))


@router.delete("/carpetas/{carpeta_id}/permisos/{permiso_id}", summary="Quitar una concesión de la carpeta")
def quitar_en_carpeta(carpeta_id: str, permiso_id: str, db: Session = Depends(get_db),
                      current_user: User = Depends(requiere_capacidad("documentos.ver"))):
    _concesiones.quitar(db, current_user, _carpetas.obtener(db, carpeta_id), permiso_id)
    return APIResponse.ok(data={"status": "revoked"})


# ── Tipos documentales ───────────────────────────────────────────────────────

@router.get("/tipos", summary="Tipos documentales de la empresa")
def tipos(incluir_inactivos: bool = Query(False), db: Session = Depends(get_db),
          current_user: User = Depends(requiere_capacidad("documentos.ver"))):
    items = _tipos.listar(db, incluir_inactivos=incluir_inactivos)
    return APIResponse.ok(data={"items": items, "total": len(items)})


@router.post("/tipos", summary="Crear tipo documental")
def crear_tipo(payload: TipoCrear, db: Session = Depends(get_db),
               current_user: User = Depends(requiere_capacidad("documentos.gestionar"))):
    return APIResponse.ok(data=_tipos.crear(db, current_user, payload.model_dump()))


@router.patch("/tipos/{tipo_id}", summary="Cambiar tipo documental (nombres, campos, políticas)")
def cambiar_tipo(tipo_id: str, payload: TipoCambiar, db: Session = Depends(get_db),
                 current_user: User = Depends(requiere_capacidad("documentos.gestionar"))):
    return APIResponse.ok(data=_tipos.actualizar(db, current_user, _tipos.obtener(db, tipo_id),
                                                 payload.model_dump(exclude_unset=True)))


@router.delete("/tipos/{tipo_id}", summary="Borrar tipo documental (con documentos, se desactiva)")
def borrar_tipo(tipo_id: str, db: Session = Depends(get_db),
                current_user: User = Depends(requiere_capacidad("documentos.gestionar"))):
    return APIResponse.ok(data=_tipos.borrar(db, current_user, _tipos.obtener(db, tipo_id)))


# ── Papelera ─────────────────────────────────────────────────────────────────

@router.get("/papelera", summary="Mi papelera (lo que administro)")
def papelera(db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("documentos.ver"))):
    items = _papelera.listar(db, current_user)
    return APIResponse.ok(data={"items": items, "total": len(items)})


@router.get("/papelera/empresa", summary="Papelera de toda la empresa")
def papelera_de_la_empresa(db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("documentos.administrar"))):
    items = _papelera.listar(db, current_user, de_la_empresa=True)
    return APIResponse.ok(data={"items": items, "total": len(items)})


@router.get("/papelera/carpetas", summary="Carpetas en la papelera (las mías; con empresa=true, todas)")
def papelera_de_carpetas(empresa: bool = False, db: Session = Depends(get_db),
                         current_user: User = Depends(requiere_capacidad("documentos.ver"))):
    """F4 (30-11-2026). `empresa=true` pide `documentos.administrar` (403 si no la tiene)."""
    from app.core.codigos_de_error import error
    from app.services.documentos.comun import tiene_capacidad
    if empresa and not tiene_capacidad(db, current_user, "documentos.administrar"):
        raise error(403, "documento_acceso_insuficiente")
    items = _papelera.listar_carpetas(db, current_user, de_la_empresa=empresa)
    return APIResponse.ok(data={"items": items, "total": len(items)})


@router.post("/papelera/{doc_id}/purgar", summary="Borrar del todo un documento de la papelera (no si hay bloqueo legal)")
def purgar(doc_id: str, db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("documentos.administrar"))):
    from app.services.documentos.comun import empresa_de
    enforce_abac(db, current_user, "document", doc_id, action="delete")
    doc = _servicio.obtener(db, doc_id, current_user, en_papelera=True)
    from app.core.codigos_de_error import error
    if doc.eliminado_en is None:
        raise error(409, "documento_no_en_papelera")
    informe = _papelera.purgar(db, current_user, [doc], org=doc.organization_id or empresa_de(db, current_user))
    if informe["retenidos_por_bloqueo"]:
        raise error(409, "documento_bajo_bloqueo_legal")
    return APIResponse.ok(data=informe)


@router.post("/papelera/vaciar", summary="Vaciar la papelera de la empresa (salvo lo bloqueado)")
def vaciar(db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("documentos.administrar"))):
    from app.services.documentos.comun import empresa_de
    return APIResponse.ok(data=_papelera.vaciar(db, current_user, org=empresa_de(db, current_user)))


# ── Sobre un documento ───────────────────────────────────────────────────────

@router.get("/{doc_id}/acceso", summary="Mi nivel sobre el documento (y por qué), clasificación y políticas efectivas")
def mi_acceso(doc_id: str, db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("documentos.ver"))):
    enforce_abac(db, current_user, "document", doc_id, action="read")
    doc = _servicio.obtener(db, doc_id, current_user)
    from app.services.documents_service import check_document_access
    check_document_access(doc, current_user)
    return APIResponse.ok(data=_servicio.mi_acceso(db, current_user, doc))


@router.get("/{doc_id}/descarga-marcada", summary="Descargar con marca de agua (confidencial o superior)")
def descarga_marcada(doc_id: str, request: Request, version_id: Optional[str] = Query(None, max_length=36),
                     db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("documentos.ver"))):
    """F4 (30-11-2026, §26): la versión pedida (o la vigente) con quién, cuándo y la clasificación en
    cada página si es PDF y su clasificación efectiva llega a `DOCUMENTOS_MARCA_DESDE`. Queda en la
    auditoría común (`DOWNLOAD`, con la versión y el estado de la marca; D-15: una sola entrada)."""
    from fastapi.responses import Response as _Respuesta
    from app.core.codigos_de_error import error
    from app.core.network import ip_del_cliente
    from app.services import documents_service as doc_svc
    from app.services.documentos import marca_de_agua
    from app.services.documents_service import check_document_access
    from app.services.s3_service import file_storage
    enforce_abac(db, current_user, "document", doc_id, action="read")
    doc = _servicio.obtener(db, doc_id, current_user)
    check_document_access(doc, current_user)
    versiones = list(doc.versions or [])
    version = next((v for v in versiones if v.id == version_id), None) if version_id else (
        next((v for v in versiones if (v.estado or "vigente") == "vigente"), None) or (versiones[0] if versiones else None))
    if version is None:
        raise error(404, "no_encontrado", que="version")
    # F5 (§27.3): también imágenes y ofimática (convertida a PDF: baja como `.pdf`).
    contenido, estado, nombre, mime = marca_de_agua.preparar_entrega(
        db, current_user, doc, version, file_storage.get_file_bytes(version.file_key))
    # D-15: una sola entrada en la auditoría común (antes, fila de acceso + DOWNLOAD).
    doc_svc.log_document_download(db, doc.id, current_user.id, ip_del_cliente(request), nombre=doc.title,
                                  metadatos={"version_id": version.id, "marca_de_agua": estado})
    nombre = (nombre or "documento").replace('"', "")
    return _Respuesta(content=contenido, media_type=mime or "application/octet-stream",
                      headers={"Content-Disposition": f'attachment; filename="{nombre}"', "X-Marca-De-Agua": estado})


@router.get("/{doc_id}/vista-tabla", summary="Vista previa en tabla de una hoja de cálculo (Excel o CSV)")
def vista_tabla(doc_id: str, request: Request, version_id: Optional[str] = Query(None, max_length=36),
                db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("documentos.ver"))):
    """15-12-2026 (§27.9): las primeras filas de cada hoja, con los mismos permisos que la descarga. Lo que lleva
    marca de agua por su clasificación no se enseña en tabla (`disponible: false`): se descarga marcado.
    Queda en la auditoría común como VIEW."""
    from app.core.config import settings
    from app.core.network import ip_del_cliente
    from app.services import documents_service as doc_svc
    from app.services.documentos import marca_de_agua, vista_tabla as _vt
    from app.services.documents_service import check_document_access
    from app.services.s3_service import file_storage
    enforce_abac(db, current_user, "document", doc_id, action="read")
    doc = _servicio.obtener(db, doc_id, current_user)
    check_document_access(doc, current_user)
    version = _version_vigente_o_ultima(doc, version_id)
    if version is None:
        from app.core.codigos_de_error import error
        raise error(404, "no_encontrado", que="version")
    if marca_de_agua.necesita(db, doc):
        return APIResponse.ok(data={"disponible": False, "hojas": []})
    hojas = _vt.leer(file_storage.get_file_bytes(version.file_key), version.file_name or "",
                     settings.DOCUMENTOS_VISTA_TABLA_FILAS, settings.DOCUMENTOS_VISTA_TABLA_COLUMNAS)
    if hojas is None:
        return APIResponse.ok(data={"disponible": False, "hojas": []})
    doc_svc.log_document_view(db, doc.id, current_user.id, ip_del_cliente(request), nombre=doc.title,
                              metadatos={"version_id": version.id, "vista": "tabla"})
    return APIResponse.ok(data={"disponible": True, "hojas": hojas})


# ── Transcripción de vídeo y audio (F5, D11; docs/DOCUMENTOS.md §27.2) ───────

def _version_vigente_o_ultima(doc, version_id: Optional[str] = None):
    versiones = list(doc.versions or [])
    if version_id:
        return next((v for v in versiones if v.id == version_id), None)
    return next((v for v in versiones if (v.estado or "vigente") == "vigente"), None) or (versiones[0] if versiones else None)


@router.get("/{doc_id}/transcripcion", summary="Transcripción del vídeo o audio (estado y segmentos con segundos)")
def ver_transcripcion(doc_id: str, version_id: Optional[str] = Query(None, max_length=36),
                      db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("documentos.ver"))):
    """Lector del documento. La transcripción contiene voz de personas (dato personal): su lectura se
    apunta en el registro de accesos del documento como una vista."""
    from app.services import documents_service as doc_svc
    from app.services.conocimiento import medios
    from app.services.documentos.comun import empresa_de
    from app.services.documents_service import check_document_access
    enforce_abac(db, current_user, "document", doc_id, action="read")
    doc = _servicio.obtener(db, doc_id, current_user)
    check_document_access(doc, current_user)
    datos = medios.estado(db, empresa_de(db, current_user), doc, _version_vigente_o_ultima(doc, version_id))
    if datos.get("segmentos"):
        doc_svc.log_document_view(db, doc.id, current_user.id, None)
    return APIResponse.ok(data=datos)


@router.post("/{doc_id}/transcripcion", summary="Transcribir (de nuevo) el vídeo o audio")
def pedir_transcripcion(doc_id: str, version_id: Optional[str] = Query(None, max_length=36),
                        db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("documentos.ver"))):
    """Editor del documento. En cola (`documentos`); sin Redis, la tarea periódica. Auditado."""
    from app.core.codigos_de_error import error
    from app.models.documents import DocumentAccessLevel
    from app.services.conocimiento import medios
    from app.services.documentos.comun import empresa_de
    from app.services.documents_service import check_document_access
    enforce_abac(db, current_user, "document", doc_id, action="update")
    doc = _servicio.obtener(db, doc_id, current_user)
    check_document_access(doc, current_user, DocumentAccessLevel.editor)
    version = _version_vigente_o_ultima(doc, version_id)
    if version is None:
        raise error(404, "no_encontrado", que="version")
    return APIResponse.ok(data=medios.pedir(db, current_user, empresa_de(db, current_user), doc, version))


@router.delete("/{doc_id}/transcripcion", summary="Borrar la transcripción (RGPD: voz de personas)")
def borrar_transcripcion(doc_id: str, db: Session = Depends(get_db),
                         current_user: User = Depends(requiere_capacidad("documentos.ver"))):
    """Administrador del documento. Quita segmentos y fragmentos salvo bloqueo legal (409). Auditado."""
    from app.models.documents import DocumentAccessLevel
    from app.services.conocimiento import medios
    from app.services.documentos.comun import empresa_de
    from app.services.documents_service import check_document_access
    enforce_abac(db, current_user, "document", doc_id, action="delete")
    doc = _servicio.obtener(db, doc_id, current_user)
    check_document_access(doc, current_user, DocumentAccessLevel.admin)
    return APIResponse.ok(data=medios.borrar(db, current_user, empresa_de(db, current_user), doc))


@router.post("/{doc_id}/papelera", summary="Mandar el documento a la papelera")
def tirar(doc_id: str, db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("documentos.ver"))):
    from app.models.documents import DocumentAccessLevel
    from app.services import reserva_de_documentos as reserva
    from app.services.documents_service import check_document_access
    enforce_abac(db, current_user, "document", doc_id, action="delete")
    doc = _servicio.obtener(db, doc_id, current_user)
    check_document_access(doc, current_user, DocumentAccessLevel.admin)
    reserva.exigir_libre(doc, current_user)
    _papelera.tirar_y_confirmar(db, current_user, doc)
    return APIResponse.ok(data={"status": "trashed"})


@router.post("/{doc_id}/restaurar", summary="Sacar el documento de la papelera (con su carpeta o a la raíz)")
def restaurar(doc_id: str, payload: Optional[RestaurarIn] = None, db: Session = Depends(get_db),
              current_user: User = Depends(requiere_capacidad("documentos.ver"))):
    from app.core.codigos_de_error import error
    from app.services.documentos.comun import tiene_capacidad
    from app.services.documentos.permisos import ADMIN, nivel_en_documento
    enforce_abac(db, current_user, "document", doc_id, action="update")
    doc = _servicio.obtener(db, doc_id, current_user, en_papelera=True)
    if not tiene_capacidad(db, current_user, "documentos.administrar") and nivel_en_documento(db, current_user, doc).nivel < ADMIN:
        raise error(403, "documento_acceso_insuficiente")
    _papelera.restaurar_y_confirmar(db, current_user, doc, destino=payload.destino if payload else None)
    return APIResponse.ok(data={"status": "restored", "carpeta_id": doc.carpeta_id})


@router.post("/{doc_id}/mover", summary="Mover el documento a otra carpeta")
def mover(doc_id: str, payload: Destino, db: Session = Depends(get_db),
          current_user: User = Depends(requiere_capacidad("documentos.ver"))):
    from app.services import reserva_de_documentos as reserva
    enforce_abac(db, current_user, "document", doc_id, action="update")
    doc = _servicio.obtener(db, doc_id, current_user)
    reserva.exigir_libre(doc, current_user)
    _servicio.mover(db, current_user, doc, payload.carpeta_id)
    return APIResponse.ok(data={"carpeta_id": doc.carpeta_id})


@router.put("/{doc_id}/clasificacion", summary="Clasificación propia del documento (D6)")
def clasificar(doc_id: str, payload: Clasificar, db: Session = Depends(get_db),
               current_user: User = Depends(requiere_capacidad("documentos.ver"))):
    enforce_abac(db, current_user, "document", doc_id, action="update")
    doc = _servicio.obtener(db, doc_id, current_user)
    return APIResponse.ok(data=_servicio.clasificar(db, current_user, doc, payload.clasificacion))


@router.put("/{doc_id}/metadatos", summary="Tipo documental y metadatos (validados contra el tipo)")
def metadatos(doc_id: str, payload: Metadatos, db: Session = Depends(get_db),
              current_user: User = Depends(requiere_capacidad("documentos.ver"))):
    enforce_abac(db, current_user, "document", doc_id, action="update")
    doc = _servicio.obtener(db, doc_id, current_user)
    return APIResponse.ok(data=_servicio.tipo_y_metadatos(db, current_user, doc, payload.model_dump(exclude_unset=True)))


@router.put("/{doc_id}/favorito", summary="Marcar el documento como favorito")
def marcar_favorito(doc_id: str, db: Session = Depends(get_db),
                    current_user: User = Depends(requiere_capacidad("documentos.ver"))):
    from app.services.documents_service import check_document_access
    doc = _servicio.obtener(db, doc_id, current_user)
    check_document_access(doc, current_user)
    return APIResponse.ok(data=_favoritos.marcar(db, current_user, doc))


@router.delete("/{doc_id}/favorito", summary="Quitar el documento de favoritos")
def quitar_favorito(doc_id: str, db: Session = Depends(get_db),
                    current_user: User = Depends(requiere_capacidad("documentos.ver"))):
    doc = _servicio.obtener(db, doc_id, current_user)
    return APIResponse.ok(data=_favoritos.quitar(db, current_user, doc))


@router.get("/{doc_id}/enlaces", summary="Fichas enlazadas con el documento")
def enlaces(doc_id: str, db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("documentos.ver"))):
    from app.services.documents_service import check_document_access
    doc = _servicio.obtener(db, doc_id, current_user)
    check_document_access(doc, current_user)
    items = _enlaces.listar(db, doc)
    return APIResponse.ok(data={"items": items, "total": len(items)})


@router.post("/{doc_id}/enlaces", summary="Enlazar el documento con una ficha")
def enlazar(doc_id: str, payload: Enlace, db: Session = Depends(get_db),
            current_user: User = Depends(requiere_capacidad("documentos.ver"))):
    from app.models.documents import DocumentAccessLevel
    from app.services.documents_service import check_document_access
    enforce_abac(db, current_user, "document", doc_id, action="update")
    doc = _servicio.obtener(db, doc_id, current_user)
    check_document_access(doc, current_user, DocumentAccessLevel.editor)
    return APIResponse.ok(data=_enlaces.enlazar(db, current_user, doc, payload.entidad, payload.entidad_id))


@router.delete("/{doc_id}/enlaces/{enlace_id}", summary="Quitar un enlace")
def desenlazar(doc_id: str, enlace_id: str, db: Session = Depends(get_db),
               current_user: User = Depends(requiere_capacidad("documentos.ver"))):
    from app.models.documents import DocumentAccessLevel
    from app.services.documents_service import check_document_access
    enforce_abac(db, current_user, "document", doc_id, action="update")
    doc = _servicio.obtener(db, doc_id, current_user)
    check_document_access(doc, current_user, DocumentAccessLevel.editor)
    _enlaces.desenlazar(db, current_user, doc, enlace_id)
    return APIResponse.ok(data={"status": "unlinked"})


def _version(doc, version_id: str):
    from app.core.codigos_de_error import error
    v = next((x for x in doc.versions if x.id == version_id), None)
    if v is None:
        raise error(404, "no_encontrado", que="version")
    return v


@router.post("/{doc_id}/versiones/{version_id}/enviar", summary="Enviar una versión en borrador a aprobación")
def enviar_version(doc_id: str, version_id: str, db: Session = Depends(get_db),
                   current_user: User = Depends(requiere_capacidad("documentos.ver"))):
    from app.models.documents import DocumentAccessLevel
    from app.services.documents_service import check_document_access
    enforce_abac(db, current_user, "document", doc_id, action="update")
    doc = _servicio.obtener(db, doc_id, current_user)
    check_document_access(doc, current_user, DocumentAccessLevel.editor)
    v = _version(doc, version_id)
    _versiones.enviar_y_confirmar(db, doc, v, current_user)
    return APIResponse.ok(data=_versiones.a_dict(v))


@router.post("/{doc_id}/versiones/{version_id}/decidir",
             summary="Aprobar o rechazar una versión sin flujo (nunca quien la subió o la envió)")
def decidir_version(doc_id: str, version_id: str, payload: Decision, db: Session = Depends(get_db),
                    current_user: User = Depends(requiere_capacidad("documentos.ver"))):
    from app.models.documents import DocumentAccessLevel
    from app.services.documents_service import check_document_access
    enforce_abac(db, current_user, "document", doc_id, action="approve")
    doc = _servicio.obtener(db, doc_id, current_user)
    check_document_access(doc, current_user, DocumentAccessLevel.admin)
    v = _version(doc, version_id)
    _versiones.decidir_y_confirmar(db, doc, v, current_user, payload.decision, payload.nota)
    return APIResponse.ok(data=_versiones.a_dict(v))


@router.post("/{doc_id}/versiones/{version_id}/retirar", summary="Retirar la versión vigente (pasa a obsoleta)")
def retirar_version(doc_id: str, version_id: str, db: Session = Depends(get_db),
                    current_user: User = Depends(requiere_capacidad("documentos.ver"))):
    from app.models.documents import DocumentAccessLevel
    from app.services.documents_service import check_document_access
    enforce_abac(db, current_user, "document", doc_id, action="update")
    doc = _servicio.obtener(db, doc_id, current_user)
    check_document_access(doc, current_user, DocumentAccessLevel.admin)
    v = _version(doc, version_id)
    _versiones.retirar_y_confirmar(db, doc, v, current_user)
    return APIResponse.ok(data=_versiones.a_dict(v))


@router.post("/{doc_id}/revisado", summary="Revisión periódica hecha (cuenta el siguiente plazo)")
def revisado(doc_id: str, db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("documentos.ver"))):
    from app.models.documents import DocumentAccessLevel
    from app.services.documents_service import check_document_access
    enforce_abac(db, current_user, "document", doc_id, action="update")
    doc = _servicio.obtener(db, doc_id, current_user)
    check_document_access(doc, current_user, DocumentAccessLevel.editor)
    _versiones.marcar_revisado_y_confirmar(db, doc, current_user)
    return APIResponse.ok(data={"proxima_revision": doc.proxima_revision.isoformat() if doc.proxima_revision else None})


@router.post("/{doc_id}/disposicion", summary="Decidir la disposición de un documento con la retención vencida")
def disposicion(doc_id: str, payload: Disposicion, db: Session = Depends(get_db),
                current_user: User = Depends(requiere_capacidad("documentos.administrar"))):
    enforce_abac(db, current_user, "document", doc_id, action="delete")
    doc = _servicio.obtener(db, doc_id, current_user)
    return APIResponse.ok(data=_trabajos.decidir_disposicion(db, current_user, doc, payload.decision,
                                                             payload.dias_extra))


__all__ = ["router"]
