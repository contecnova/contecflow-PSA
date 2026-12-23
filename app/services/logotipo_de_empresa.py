"""Logotipo de cada empresa (PENDIENTE 96, decisión del 21-12-2026, docs/DECISIONES.md §14).

Cada empresa sube su logotipo en Ajustes › Marca y sale en la cabecera de la aplicación, en los PDF que se generan
(`_pdf_marca.marca_de_organizacion` → `logotipo_de_cabecera`) y en el portal de clientes. Sin logotipo, todo queda
como antes.

- **Tipos**: PNG, JPEG o WebP, por sus bytes (no por el nombre ni el `Content-Type`, que elige quien sube) y abriendo
  la imagen con Pillow (una imagen rota o una bomba de descompresión se rechaza). **SVG no**: puede llevar script
  (XSS) y ReportLab no lo dibuja; quien lo tenga en SVG lo exporta a PNG.
- **Tamaño**: `MARCA_LOGOTIPO_MAX_MB` (por empresa en Configuración, grupo `ui_branding`), nunca por encima del tope
  global `MAX_FILE_SIZE_MB`. Se lee por trozos y se corta al pasarse (`read_upload_within_limit`).
- **Almacén**: el de la empresa (`s3_service.file_storage`, que escribe en su destino activo), con la empresa en la
  ruta (`documents/<empresa>/marca/v1/<uuid>.<ext>`, `clave_de_documento`). La clave se guarda en
  `org_brandings.logo_clave` (migración 380); el fichero anterior se borra al cambiarlo o quitarlo.
- **Quién lo ve**: solo la propia empresa: sus personas por `/orgs/{org}/branding/logotipo` (`assert_org_id_is_own`)
  y sus clientes por `/portal/servicio/marca/logotipo` (la empresa sale de la sesión del portal, nunca de la URL).
- **Rendimiento**: la URL que se pinta lleva la versión (`?v=`, cambia con cada subida) y el navegador la guarda
  `MARCA_LOGOTIPO_CACHE_S`; los bytes se guardan en la caché común (Redis o memoria) por clave del almacén, así que
  la cabecera y los PDF no leen el almacén en cada uso. La URL va en la respuesta de la marca, que la cabecera ya
  pedía: ninguna consulta nueva por pantalla.
- **Auditoría**: subir y quitar dejan rastro en la cadena (`audit_log`, recurso `org_branding`) con tipo, tamaño y
  huella SHA-256 del fichero. No es un dato personal (logotipo de empresa): no tiene plazo de retención propio.
"""
from __future__ import annotations

import base64
import hashlib
import io
import logging
from typing import Optional

from sqlalchemy.orm import Session

from app.core.codigos_de_error import error
from app.core.config import settings
from app.core.tenancy import assert_org_id_is_own
from app.core.uploads import UploadProfile, detect_mime_from_magic, validate_upload
from app.models.white_label import OrgBranding
from app.services.s3_service import clave_de_documento
from app.core.descargas import Descarga

_logger = logging.getLogger(__name__)

#: Los tipos que se aceptan (tipo real por bytes → extensión de la clave). SVG fuera a propósito: ver la cabecera.
TIPOS_DE_LOGOTIPO: dict[str, str] = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp"}
#: Lo que ofrece el diálogo de ficheros del navegador (el servidor valida igual).
ACEPTA = ",".join(sorted(TIPOS_DE_LOGOTIPO))

#: Nombre de la caché común (por empresa; la clave del almacén va en `partes`).
_CACHE = "marca.logotipo"
#: La «carpeta» de la clave del almacén (`clave_de_documento`: `documents/<empresa>/marca/v1/...`).
_CARPETA = "marca"
_MB = 1024 * 1024


def _almacen():
    # Se lee al llamar (no al importar) para que las pruebas puedan sustituirlo.
    from app.services import s3_service
    return s3_service.file_storage


def tope_en_bytes(db: Session, org_id: str) -> int:
    """El tamaño máximo del logotipo de esa empresa: su ajuste, nunca por encima del tope global."""
    # import tardío: los tests sustituyen `get_runtime_int`
    from app.services.settings_service import get_runtime_int
    mb = int(get_runtime_int(db, "MARCA_LOGOTIPO_MAX_MB", org_id) or settings.MARCA_LOGOTIPO_MAX_MB)
    return max(1, min(mb, int(settings.MAX_FILE_SIZE_MB))) * _MB


def tipo_de_imagen(contenido: bytes, nombre: str, tipo_declarado: Optional[str]) -> str:
    """El tipo real del logotipo (`image/png`, `image/jpeg` o `image/webp`), o 400/415 con su código.

    Orden: vacío → validación común de subidas (extensión, ejecutables, declarado contra real) → el tipo por bytes
    tiene que ser uno de los tres (sin firma conocida, p. ej. un SVG renombrado a .png, no pasa) → Pillow lo abre y
    lo verifica (una imagen rota o con más píxeles que su tope, fuera).
    """
    if not contenido:
        raise error(400, "fichero_vacio")
    validate_upload(nombre or "", tipo_declarado or "", contenido, UploadProfile.LOGO)
    real = detect_mime_from_magic(contenido)
    if real not in TIPOS_DE_LOGOTIPO:
        raise error(415, "subida_tipo_no_permitido", detail=f"Tipo de archivo no permitido: {real or tipo_declarado}",
                    tipo=real or tipo_declarado or "?")
    try:
        from PIL import Image
        with Image.open(io.BytesIO(contenido)) as imagen:
            imagen.verify()
    except Exception as exc:  # cualquier fallo al abrirla es «no es una imagen válida»
        raise error(415, "subida_tipo_no_permitido", detail=f"La imagen no se puede leer: {exc.__class__.__name__}",
                    tipo=real) from exc
    return real


def version(clave: Optional[str]) -> str:
    """La versión que va en la URL (`?v=`): el nombre del fichero en el almacén, que cambia con cada subida."""
    return (clave or "").rsplit("/", 1)[-1].split(".", 1)[0][:16]


def url_interna(org_id: str, clave: Optional[str]) -> Optional[str]:
    """La ruta de la API (con su prefijo) para las personas de la empresa, o None si no hay logotipo subido."""
    if not clave:
        return None
    return f"{settings.API_V1_STR}/orgs/{org_id}/branding/logotipo?v={version(clave)}"


def url_del_portal(clave: Optional[str]) -> Optional[str]:
    """La ruta de la API para los clientes del portal (la empresa sale de su sesión), o None."""
    if not clave:
        return None
    return f"{settings.API_V1_STR}/portal/servicio/marca/logotipo?v={version(clave)}"


def bytes_del_logotipo(org_id: str, clave: Optional[str]) -> Optional[tuple[bytes, str]]:
    """(bytes, tipo) del logotipo guardado en esa clave, o None si no hay o el almacén no lo tiene.

    Con la caché común (por empresa y clave): el contenido de una clave no cambia nunca (cada subida es una clave
    nueva), así que lo guardado no se queda viejo. Lo que falta en el almacén no se guarda.
    """
    if not clave or not org_id:
        return None
    from app.core import cache_compartida as cache
    partes = {"clave": clave}
    guardado = cache.obtener(_CACHE, org_id, partes)
    if guardado:
        return base64.b64decode(guardado["b64"]), guardado["tipo"]
    try:
        contenido = _almacen().get_file_bytes(clave, organization_id=org_id)
    except Exception:  # sin logotipo antes que un error en la cabecera o en una factura
        _logger.warning("no se pudo leer el logotipo de la empresa %s", org_id, exc_info=True)
        return None
    if not contenido:
        return None
    tipo = detect_mime_from_magic(contenido) or "application/octet-stream"
    cache.guardar(_CACHE, org_id, {"b64": base64.b64encode(contenido).decode("ascii"), "tipo": tipo}, partes=partes)
    return contenido, tipo


def _fila(db: Session, org_id: str, user=None, crear: bool = False):
    fila = db.query(OrgBranding).filter(OrgBranding.organization_id == org_id).first()
    if fila is None and crear:
        fila = OrgBranding(organization_id=org_id, created_by=getattr(user, "id", None))
        db.add(fila)
    return fila


def _borrar_del_almacen(org_id: str, clave: Optional[str]) -> None:
    """Borra un logotipo que ya no se usa (de todos los destinos de la empresa). Tras confirmar: si falla, queda un
    fichero huérfano en el almacén y un aviso en el registro, nunca una marca que apunta a nada."""
    if not clave:
        return
    from app.core import cache_compartida as cache
    cache.invalidar(_CACHE, org_id)
    try:
        _almacen().delete_file(clave, organization_id=org_id)
    except Exception:
        _logger.warning("no se pudo borrar el logotipo anterior de la empresa %s", org_id, exc_info=True)


def subir(db: Session, user, org_id: str, contenido: bytes, nombre: str, tipo_declarado: Optional[str]):
    """Guarda el logotipo de la empresa (sustituye al anterior) y devuelve la fila de la marca.

    La guarda de empresa va **antes** de nada, como en `branding_service.guardar_marca`: `org_id` llega por la ruta
    y la rama de creación no la filtra la sesión.
    """
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    # import tardío: ciclo con app.services.branding_service
    from app.services.branding_service import _organizacion

    assert_org_id_is_own(user, org_id, detail="Organization not found")
    _organizacion(db, org_id)
    tope = tope_en_bytes(db, org_id)
    if len(contenido or b"") > tope:
        raise error(413, "fichero_demasiado_grande", detail=f"El archivo supera el tamaño máximo permitido "
                    f"({tope // _MB} MB).", max=tope // _MB)
    tipo = tipo_de_imagen(contenido, nombre, tipo_declarado)
    clave = clave_de_documento(f"logotipo.{TIPOS_DE_LOGOTIPO[tipo]}", _CARPETA, 1, organization_id=org_id)
    _almacen().put_bytes(clave, contenido, tipo, organization_id=org_id)

    fila = _fila(db, org_id, user, crear=True)
    anterior = fila.logo_clave
    fila.logo_clave = clave
    audit_log(db, user, "UPDATE", "org_branding", org_id, "logotipo",
              old_values={"logotipo": bool(anterior)},
              new_values={"logotipo": True, "fichero": (nombre or "")[:255], "tipo": tipo, "tamano": len(contenido),
                          "huella": hashlib.sha256(contenido).hexdigest()},
              organization_id=org_id)
    db.commit()
    db.refresh(fila)
    _borrar_del_almacen(org_id, anterior)
    return fila


def quitar(db: Session, user, org_id: str) -> bool:
    """Quita el logotipo subido (la marca vuelve a como estaba sin él). Idempotente: sin logotipo, nada (False)."""
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log

    assert_org_id_is_own(user, org_id, detail="Organization not found")
    fila = _fila(db, org_id)
    if fila is None or not fila.logo_clave:
        return False
    anterior = fila.logo_clave
    fila.logo_clave = None
    audit_log(db, user, "DELETE", "org_branding", org_id, "logotipo",
              old_values={"logotipo": True}, new_values={"logotipo": False}, organization_id=org_id)
    db.commit()
    _borrar_del_almacen(org_id, anterior)
    return True


def al_restablecer_la_marca(org_id: str, clave: Optional[str]) -> None:
    """`DELETE /orgs/{org}/branding` borra la fila: su logotipo no puede quedarse huérfano en el almacén."""
    _borrar_del_almacen(org_id, clave)


def de_mi_empresa(db: Session, user, org_id: str) -> tuple[bytes, str]:
    """El logotipo de la empresa para una persona de ella, o 404 (ajena o sin logotipo: lo mismo)."""
    assert_org_id_is_own(user, org_id, detail="Organization not found")
    return _de(db, org_id)


def del_portal(db: Session, cliente) -> tuple[bytes, str]:
    """El logotipo de la empresa del cliente del portal (la de su sesión, nunca otra), o 404."""
    return _de(db, str(cliente.organization_id))


def _de(db: Session, org_id: str) -> tuple[bytes, str]:
    fila = _fila(db, org_id)
    datos = bytes_del_logotipo(org_id, fila.logo_clave if fila is not None else None)
    if datos is None:
        raise error(404, "no_encontrado", detail="Logo not found", que="fichero")
    return datos


def descarga(datos: tuple[bytes, str]) -> Descarga:
    """La imagen con caché privada del navegador (la URL lleva la versión) y sin que el navegador adivine el tipo.

    Sin objetos HTTP (auditoría 2026-11, ítem 36): la ruta la convierte con `app.api.descargas.respuesta_entera`.
    """
    contenido, tipo = datos
    return Descarga(contenido=contenido, media_type=tipo, cabeceras={
        "Cache-Control": f"private, max-age={int(settings.MARCA_LOGOTIPO_CACHE_S)}",
        "X-Content-Type-Options": "nosniff",
        "Content-Disposition": "inline",
    })
