"""Auditorías F2: evidencias, firmas e imagen del estándar sobre Documentos (docs/AUDITORIAS.md §11.3).

No hay un almacén propio: cada fichero es un **documento** del gestor documental (versiones, huella SHA-256,
clasificación con su marca de agua, retención y bloqueo legal), subido con el mismo almacenamiento y la misma
validación que `/documents/upload` (perfil `CHANNEL`: imágenes, PDF, ofimática y vídeo corto; sin SVG).

- **Evidencia** (foto, vídeo, adjunto) de una respuesta o de la auditoría: solo quien la ejecuta y en curso.
  Límites de la empresa (`aud_configuracion.fotos_max` por respuesta y `foto_max_kb`). La ubicación de la foto
  solo se guarda si el tipo la exige y la empresa la permite (D8).
- **Firma** manuscrita en pantalla (PNG): del auditor (antes de enviar) y del auditado (hasta el cierre).
- **Imagen del estándar** de una pregunta (cómo debe estar el puesto), desde el constructor (`auditorias.plantillas`).

Fotos, vídeos y firmas son DATO PERSONAL: se clasifican como mínimo `confidencial` (ajuste
`AUDITORIAS_CLASIFICACION_EVIDENCIAS`, por defecto `confidencial`), entran en la retención
`auditoria_evidencias` (F0) y en la copia RGPD (`auditorias/rgpd.py`). Se sirven por `/auditorias/...` (con la
visibilidad de la auditoría), no por el enlace del documento.
"""
from __future__ import annotations

import hashlib
from typing import Optional

from sqlalchemy.orm import Session

from app.core.codigos_de_error import error
from app.models.auditorias import AudAuditoria, AudEvidencia, AudRespuesta
from app.services.auditorias.comun import auditar, org_de
from app.services.auditorias.datos import config
from app.services.auditorias.ejecucion import _preguntas, _ubicacion, definicion, ubicacion_permitida
from app.services.auditorias.nucleo import ahora, cargar, fecha_hora, visible
from app.services.auditorias.sincronizacion import registrar_sincronizacion

#: Tipos de evidencia que se suben como fichero (la ubicación va en la respuesta; la firma, por su ruta).
TIPOS_FICHERO = ("foto", "video", "adjunto")
#: Las que son dato personal (clasificación mínima del ajuste).
PERSONALES = ("foto", "video", "firma")


def _clasificacion(db: Session, org: str, tipo: str) -> str:
    from app.services.documentos.comun import clasificacion_por_defecto, maxima
    from app.services.settings_service import get_runtime_str
    base = clasificacion_por_defecto(db, org)
    if tipo not in PERSONALES:
        return base
    minima = get_runtime_str(db, "AUDITORIAS_CLASIFICACION_EVIDENCIAS", org) or "confidencial"
    return maxima([base, minima]) or base


def _guardar_documento(db: Session, usuario, fichero, contenido: bytes, titulo: str, clasificacion: str,
                       etiqueta: str) -> str:
    """Sube el fichero al almacenamiento de Documentos y crea el documento (lo mismo que `/documents/upload`)."""
    from app.core.uploads import UploadProfile, safe_filename, validate_upload
    from app.services import documents_service as doc_svc
    from app.services.s3_service import file_storage
    validate_upload(fichero.filename or "", fichero.content_type or "", contenido, UploadProfile.CHANNEL)
    org = org_de(usuario)
    try:
        clave, tamano = file_storage.upload_file(
            file_content=contenido, file_name=safe_filename(fichero.filename, fallback="evidencia"),
            document_id="pending", version_num=1, content_type=fichero.content_type or "application/octet-stream",
            organization_id=org)
    except Exception as exc:
        raise error(503, "almacenamiento_no_disponible") from exc
    doc = doc_svc.create_and_upload_document(
        db, usuario, fichero, contenido, titulo[:255], None, "other", None, None, None, None, False, etiqueta,
        None, clave, tamano, clasificacion=clasificacion)
    # Devuelve el `DocumentOut` de la API de documentos (o un dict): solo interesa el id.
    return doc["id"] if isinstance(doc, dict) else doc.id


def _limite_kb(db: Session, org: str, tipo: str, contenido: bytes) -> None:
    """Topes de la empresa: la foto (`foto_max_kb`) y, desde la 274 (PENDIENTE 37), el vídeo (`video_max_kb`), que
    el dispositivo ya comprime antes de subirlo (`frontend/src/lib/auditorias/fotos.ts`). 0 = sin tope propio (manda
    el de subida de Documentos)."""
    if tipo not in ("foto", "video"):
        return
    c = config(db, org)
    maximo = int((c.foto_max_kb if tipo == "foto" else c.video_max_kb) or 0)
    if maximo and len(contenido) > maximo * 1024:
        raise error(413, "aud_foto_demasiado_grande" if tipo == "foto" else "aud_video_demasiado_grande", kb=maximo)


def subir(db: Session, usuario, auditoria_id: str, fichero, contenido: bytes, *, tipo: str,
          pregunta: Optional[str] = None, tomada_en: Optional[str] = None, anotada: bool = False,
          ubicacion: Optional[dict] = None, sin_conexion: Optional[dict] = None) -> dict:
    a = cargar(db, usuario, auditoria_id)
    if a.estado != "en_curso":
        raise error(409, "aud_estado_no_permite", estado=a.estado)
    if a.bloqueada_por != usuario.id:
        raise error(403, "aud_no_eres_el_auditor")
    salida, e = subir_en(db, a, usuario, fichero, contenido, tipo=tipo, pregunta=pregunta, tomada_en=tomada_en,
                         anotada=anotada, ubicacion=ubicacion, subida_por=usuario.id)
    if e is None:
        return salida
    auditar(db, usuario, "CREATE", "evidencia", e.id, a.codigo,
            despues={"tipo": tipo, "pregunta": pregunta, "huella": e.huella, "document_id": e.document_id})
    registrar_sincronizacion(db, usuario, a, "evidencia", sin_conexion, n=1)
    db.commit()
    return salida


def subir_en(db: Session, a: AudAuditoria, usuario_doc, fichero, contenido: bytes, *, tipo: str,
             pregunta: Optional[str] = None, tomada_en: Optional[str] = None, anotada: bool = False,
             ubicacion: Optional[dict] = None, subida_por: Optional[str] = None,
             externo: Optional[str] = None) -> tuple[dict, Optional[AudEvidencia]]:
    """El núcleo de `subir` (sin comprobar quién, sin auditar ni confirmar). `usuario_doc` es la persona a cuyo
    nombre queda el documento (la que sube o, para un externo sin usuario, el responsable de la auditoría: F5).
    Devuelve (salida, evidencia nueva) o (salida, None) si ya estaba (idempotente por huella)."""
    if tipo not in TIPOS_FICHERO:
        raise error(422, "aud_campo_no_valido", campo="tipo")
    if not contenido:
        raise error(422, "aud_campo_no_valido", campo="fichero")
    _limite_kb(db, a.organization_id, tipo, contenido)
    respuesta = None
    if pregunta:
        p = _preguntas(definicion(db, a)).get(pregunta)
        if p is None or p.get("tipo") == "instruccion":
            raise error(422, "aud_pregunta_desconocida", pregunta=pregunta)
        respuesta = db.query(AudRespuesta).filter(AudRespuesta.organization_id == a.organization_id,
                                                  AudRespuesta.auditoria_id == a.id,
                                                  AudRespuesta.pregunta_clave == pregunta,
                                                  AudRespuesta.muestra == 0).first()
        if respuesta is None:
            respuesta = AudRespuesta(organization_id=a.organization_id, auditoria_id=a.id, pregunta_clave=pregunta,
                                     muestra=0, respondida_por=subida_por, respondida_por_externo=externo,
                                     respondida_en=ahora())
            db.add(respuesta)
            db.flush()
    # F4: idempotente por huella (un reintento del dispositivo tras cortarse la red no duplica la evidencia).
    huella = hashlib.sha256(contenido).hexdigest()
    previa = db.query(AudEvidencia).filter(AudEvidencia.organization_id == a.organization_id,
                                           AudEvidencia.auditoria_id == a.id, AudEvidencia.huella == huella,
                                           AudEvidencia.respuesta_id == (respuesta.id if respuesta else None)).first()
    if previa is not None:
        return {"id": previa.id, "tipo": previa.tipo, "pregunta": pregunta, "document_id": previa.document_id,
                "huella": previa.huella}, None
    if respuesta is not None and tipo == "foto":
        ya = db.query(AudEvidencia).filter(AudEvidencia.organization_id == a.organization_id,
                                           AudEvidencia.respuesta_id == respuesta.id,
                                           AudEvidencia.tipo == "foto").count()
        maximo = int(config(db, a.organization_id).fotos_max or 0)
        if maximo and ya >= maximo:
            raise error(409, "aud_demasiadas_fotos", n=maximo)
    doc_id = _guardar_documento(db, usuario_doc, fichero, contenido, f"{a.codigo} · {pregunta or tipo}",
                                _clasificacion(db, a.organization_id, tipo), "auditoria,evidencia")
    e = AudEvidencia(organization_id=a.organization_id, auditoria_id=a.id,
                     respuesta_id=respuesta.id if respuesta else None, tipo=tipo, document_id=doc_id,
                     huella=huella, anotada=bool(anotada),
                     ubicacion=_ubicacion(ubicacion) if ubicacion and ubicacion_permitida(db, a) else None,
                     tomada_en=fecha_hora(tomada_en, "tomada_en"), subida_por=subida_por,
                     subida_por_externo=externo)
    db.add(e)
    db.flush()
    return {"id": e.id, "tipo": e.tipo, "pregunta": pregunta, "document_id": doc_id, "huella": e.huella}, e


def borrar(db: Session, usuario, evidencia_id: str) -> dict:
    """Mientras la auditoría está en curso, quien la ejecuta quita una evidencia: el documento se archiva
    (sigue su retención; minimización del dato personal)."""
    e = db.get(AudEvidencia, evidencia_id) if evidencia_id else None
    if e is None or e.organization_id != org_de(usuario):
        raise error(404, "no_encontrado", que="aud_evidencia")
    a = cargar(db, usuario, e.auditoria_id)
    if a.estado != "en_curso" or a.bloqueada_por != usuario.id:
        raise error(409, "aud_estado_no_permite", estado=a.estado)
    doc_id = borrar_en(db, e)
    auditar(db, usuario, "DELETE", "evidencia", evidencia_id, a.codigo, antes={"document_id": doc_id})
    db.commit()
    return {"borrada": True}


def borrar_en(db: Session, e: AudEvidencia) -> Optional[str]:
    """El núcleo de `borrar` (también F5): la firma no se borra; el documento se archiva. Sin confirmar."""
    if e.tipo == "firma":
        raise error(409, "aud_firma_no_se_borra")
    doc_id = e.document_id
    if doc_id:
        from app.models.documents import Document
        from app.services import documents_service as doc_svc
        d = db.get(Document, doc_id)
        if d is not None:
            doc_svc.archive_document(db, d)
    db.delete(e)
    return doc_id


def firmar(db: Session, usuario, auditoria_id: str, fichero, contenido: bytes, rol: str,
           sin_conexion: Optional[dict] = None) -> dict:
    """Firma manuscrita (PNG): `auditor` (quien la ejecuta, en curso) o `auditado` (hasta el cierre)."""
    from app.services.auditorias.ejecucion import ficha
    a = cargar(db, usuario, auditoria_id)
    if rol == "auditor":
        if a.estado != "en_curso" or a.bloqueada_por != usuario.id:
            raise error(403, "aud_no_eres_el_auditor")
    elif rol == "auditado":
        if a.auditado_id != usuario.id:
            raise error(403, "aud_no_eres_el_auditado")
        if a.estado not in ("en_curso", "enviada", "en_revision"):
            raise error(409, "aud_estado_no_permite", estado=a.estado)
    else:
        raise error(422, "aud_campo_no_valido", campo="rol")
    e = firmar_en(db, a, usuario, fichero, contenido, rol, subida_por=usuario.id)
    if e is None:
        return ficha(db, usuario, a.id)
    auditar(db, usuario, "SIGN", "auditoria", a.id, a.codigo, despues={"rol": rol, "huella": e.huella})
    registrar_sincronizacion(db, usuario, a, f"firma_{rol}", sin_conexion, n=1)
    db.commit()
    return ficha(db, usuario, a.id)


def firmar_en(db: Session, a: AudAuditoria, usuario_doc, fichero, contenido: bytes, rol: str, *,
              subida_por: Optional[str] = None, externo: Optional[str] = None) -> Optional[AudEvidencia]:
    """El núcleo de `firmar` (sin comprobar quién, sin auditar ni confirmar; también F5). None si es un reintento
    con la misma firma (huella)."""
    if (fichero.content_type or "") != "image/png" or not contenido.startswith(b"\x89PNG"):
        raise error(422, "aud_firma_no_valida")
    # F4: un reintento del dispositivo con la misma firma no crea otra.
    huella = hashlib.sha256(contenido).hexdigest()
    actual = a.firma_auditor_document_id if rol == "auditor" else a.firma_auditado_document_id
    if actual and db.query(AudEvidencia.id).filter(AudEvidencia.organization_id == a.organization_id,
                                                  AudEvidencia.document_id == actual,
                                                  AudEvidencia.huella == huella).first():
        return None
    doc_id = _guardar_documento(db, usuario_doc, fichero, contenido, f"{a.codigo} · firma {rol}",
                                _clasificacion(db, a.organization_id, "firma"), "auditoria,firma")
    e = AudEvidencia(organization_id=a.organization_id, auditoria_id=a.id, tipo="firma", document_id=doc_id,
                     huella=huella, tomada_en=ahora(), subida_por=subida_por, subida_por_externo=externo)
    db.add(e)
    if rol == "auditor":
        a.firma_auditor_document_id = doc_id
    else:
        a.firma_auditado_document_id = doc_id
    db.flush()
    return e


def _bytes_de_documento(db: Session, document_id: str, org: str) -> tuple[bytes, str, str]:
    """El fichero de la última versión del documento, de la empresa `org` (filtro explícito: la sesión ya filtra,
    pero esta función también la usa la ruta del externo, F5)."""
    from app.models.documents import DocumentVersion
    from app.services.s3_service import file_storage
    v = (db.query(DocumentVersion).filter(DocumentVersion.organization_id == org,
                                          DocumentVersion.document_id == document_id)
         .order_by(DocumentVersion.version_num.desc()).first())
    if v is None or not v.file_key:
        raise error(404, "no_encontrado", que="documento")
    return file_storage.get_file_bytes(v.file_key), v.file_mime_type or "application/octet-stream", \
        v.file_name or "evidencia"


def contenido_de_evidencia(db: Session, usuario, evidencia_id: str) -> tuple[bytes, str, str]:
    """El fichero de una evidencia o firma, con la visibilidad de su auditoría (404 si no se ve)."""
    e = db.get(AudEvidencia, evidencia_id) if evidencia_id else None
    if e is None or e.organization_id != org_de(usuario) or not e.document_id:
        raise error(404, "no_encontrado", que="aud_evidencia")
    a = visible(db, usuario, db.get(AudAuditoria, e.auditoria_id))
    auditar(db, usuario, "VIEW", "evidencia", e.id, a.codigo)
    db.commit()
    return _bytes_de_documento(db, e.document_id, a.organization_id)


# ── Imagen del estándar (constructor de formularios) ─────────────────────────

def subir_imagen(db: Session, usuario, fichero, contenido: bytes) -> dict:
    """Imagen del estándar de una pregunta: documento de la empresa que luego se pone en `imagen_document_id`."""
    if not (fichero.content_type or "").startswith("image/"):
        raise error(422, "aud_imagen_no_valida")
    org = org_de(usuario)
    doc_id = _guardar_documento(db, usuario, fichero, contenido, f"Estándar · {fichero.filename or 'imagen'}",
                                _clasificacion(db, org, "adjunto"), "auditoria,estandar")
    auditar(db, usuario, "CREATE", "imagen_estandar", doc_id, fichero.filename or doc_id)
    db.commit()
    return {"document_id": doc_id}


def contenido_de_imagen(db: Session, usuario, document_id: str) -> tuple[bytes, str, str]:
    """Una imagen del estándar: solo si es de la empresa y alguna pregunta de un formulario la usa."""
    from app.models.documents import Document
    from app.models.formularios import FrmPregunta
    org = org_de(usuario)
    d = db.get(Document, document_id) if document_id else None
    if d is None or d.organization_id != org:
        raise error(404, "no_encontrado", que="documento")
    usada = db.query(FrmPregunta.id).filter(FrmPregunta.organization_id == org,
                                            FrmPregunta.imagen_document_id == document_id).first()
    creada_por_mi = d.created_by == usuario.id
    if usada is None and not creada_por_mi:
        raise error(404, "no_encontrado", que="documento")
    return _bytes_de_documento(db, document_id, org)
