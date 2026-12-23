"""Attachment endpoints — upload, AV/DLP, signed download, preview.

Auditoria 2026-08 (hallazgo 22). Los 11 puntos de acceso a base de este fichero
estan en `app/services/collaboration/files.py`, y con ellos se corrigio un valor
configurado que no llegaba: el plazo de las URL firmadas estaba en duro a 3600 s
en cuatro sitios, ignorando `S3_URL_EXPIRATION_HOURS`, que es configurable en
caliente por organizacion.

Auditoria 2026-08 (P1-8): aqui habia ademas un `MAX_FILE_BYTES` propio de 500 MB
muy por encima de `settings.MAX_FILE_SIZE_MB` (100), que este modulo ignoraba, y
se comprobaba DESPUES de `await file.read()` — para rechazar 499 MB habia que
metérselos antes en memoria. El tope y la validacion de contenido salen ahora de
`app/core/uploads.py`, que lee por trozos y aborta al pasarse.
"""
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, requiere_capacidad
from app.core.responses import APIResponse
from app.core.uploads import UploadProfile, read_and_validate_upload_sync
from app.db.session import get_db, sesion_de_sistema
from app.models.user import User
from app.schemas.collaboration import AttachmentOut
from app.services.collaboration import files as svc
from app.services.collaboration._storage import FileStorage
from app.core.codigos_de_error import error_http
from app.services.collaboration._queue import task_queue
from app.services.collaboration._thumbnails import generate_for_attachment

router = APIRouter()

# Auditoria 2026-11: las subidas son `def` (threadpool). Eran `async def` y
# guardaban en BD, en el almacen de objetos y pasaban el antivirus dentro del
# bucle de eventos: una subida grande paraba al resto de peticiones.

@router.post("/attachments", response_model=AttachmentOut, summary="Subir adjunto (multipart)")
def upload_attachment(
    conversation_id: str = Form(...),
    message_id: Optional[str] = Form(None),
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    _rol: User = Depends(requiere_capacidad("colaboracion.usar")),  # auditoria 2026-09: trabajo diario: la forma de la ruta manda sobre el fichero
):
    # Lectura acotada + validación de tipo (extensión, MIME declarado, bytes
    # mágicos y coherencia entre ellos). Antes esto no validaba NADA del
    # contenido: bastaba renombrar un ejecutable para subirlo.
    # 121: el antivirus lo pasa el servicio (`escanear`: cuarentena del chat).
    datos = read_and_validate_upload_sync(file, UploadProfile.ATTACHMENT, antivirus=False)
    nombre = svc.nombre_para_clave_de_objeto(file.filename)

    att, en_cuarentena = svc.crear_adjunto(
        db, current_user,
        conversation_id=conversation_id, message_id=message_id,
        nombre_seguro=nombre, mime_type=file.content_type, datos=datos,
    )

    # Si el adjunto no viene asociado a un mensaje existente se crea uno para
    # que aparezca en el chat.
    if not message_id:
        svc.publicar_mensaje_del_adjunto(
            db, current_user, att, conversation_id=conversation_id,
            nombre_de_fichero=file.filename, en_cuarentena=en_cuarentena,
        )

    if not en_cuarentena:

        task_queue.enqueue(generate_for_attachment, att.id)
        svc.indexar_texto(db, att, datos, nombre, file.content_type)

    return AttachmentOut(**svc.salida_de_adjunto(db, att))


@router.post("/attachments/{attachment_id}/versions", response_model=AttachmentOut, summary="Subir nueva versión")
def upload_new_version(
    attachment_id: str,
    notes: Optional[str] = Form(None),
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    _rol: User = Depends(requiere_capacidad("colaboracion.usar")),  # auditoria 2026-09: trabajo diario: la forma de la ruta manda sobre el fichero
):
    # Esta vía no tenía ni el tope de 500 MB que sí tenía la de creación: era un
    # `await file.read()` sin límite.
    # 121: el antivirus lo pasa el servicio (`escanear`: cuarentena del chat).
    datos = read_and_validate_upload_sync(file, UploadProfile.ATTACHMENT, antivirus=False)
    att, _ = svc.subir_version(
        db, current_user, attachment_id, datos=datos, notas=notes)
    return AttachmentOut(**svc.salida_de_adjunto(db, att))


@router.get("/attachments/{attachment_id}", response_model=APIResponse[AttachmentOut], summary="Datos del adjunto")
def get_attachment(attachment_id: str, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return APIResponse.ok(
        data=AttachmentOut(**svc.datos_de_adjunto(db, current_user, attachment_id)))


@router.get("/files/by-token/{token}", summary="Descargar archivo por token firmado")
def download_by_token(token: str, db: Session = Depends(sesion_de_sistema("colaboración: descarga por token firmado"))):
    rec = FileStorage.resolve_token(token)
    if not rec:
        raise error_http(404, "token_no_valido", detail="Token inválido o caducado")
    datos, mime = svc.registrar_descarga_por_token(db, rec["key"])
    # Auditoría 22-11-2026 (01 B10): un SVG servido en línea puede ejecutar script
    # (XSS almacenado); se descarga como adjunto, como en /documents.
    cabeceras = {"Content-Disposition": "attachment"} if (mime or "").startswith("image/svg") else {}
    return Response(content=datos, media_type=mime or "application/octet-stream", headers=cabeceras)
