"""Marca de agua de lo confidencial o superior (F4 del gestor documental, 30-11-2026; DOCUMENTOS.md §26).

Un documento cuya clasificación EFECTIVA (§7) es `confidencial` o `restringido` sale marcado:

- **Descarga** (`GET /documents/{id}/descarga-marcada`, y la entrega local `/documents/file/...`):
  los PDF llevan en cada página, en diagonal y semitransparente, quién lo descargó (nombre y
  correo), cuándo y la clasificación. Se hace con `pypdf` + `reportlab` (ya en requirements.txt).
  Otros formatos salen tal cual, con la cabecera `X-Marca-De-Agua: no-aplicable` (la pantalla lo
  dice y marca la vista previa).
- **Vista previa** (pantalla, `FichaDeDocumento`): capa con el mismo texto encima de la vista.

El umbral es `DOCUMENTOS_MARCA_DESDE` (Config. dinámica, grupo `storage`, defecto `confidencial`).
Si el PDF no se puede marcar (cifrado, roto), NO se entrega sin marca: 409 `documento_sin_marca`.

F5 (30-11-2026, docs/DOCUMENTOS.md §27.3):

- **Imágenes** (PNG, JPEG, WebP, TIFF, BMP, GIF): el mismo texto en diagonal con Pillow, en su formato
  (`marcada`). SVG no (es código): cuenta como «sin conversor».
- **Ofimática** (Word, Excel, PowerPoint, OpenDocument, RTF): se convierte a PDF con LibreOffice
  (`DOCUMENTOS_CONVERSOR_OFIMATICA`, `soffice` por defecto; sin red, en un directorio temporal) y se
  marca el PDF (`marcada-pdf`; el fichero baja como `.pdf`).
- Si no se puede (sin LibreOffice, conversión fallida, formato sin marca posible), decide la empresa
  con `DOCUMENTOS_MARCA_SIN_CONVERSOR`: `entregar` (defecto: sale tal cual, con
  `X-Marca-De-Agua: no-aplicable`, auditado) o `bloquear` (409 `documento_sin_marca`).
- **Sin enlace directo**: lo que llega al umbral no lleva URL presignada de S3 ni enlace con token en
  las respuestas (`url_de_descarga` devuelve `None` y `requiere_marca = true`): solo se baja por
  `GET /documents/{id}/descarga-marcada`, con sesión, marca y auditoría. La entrega local
  (`/documents/file/...`) con solo el token de enlace (sin sesión) lo rechaza (403
  `documento_descarga_directa_no_permitida`).
"""
from __future__ import annotations

import io
import logging
from datetime import datetime, timezone
from typing import Optional

from app.core.codigos_de_error import error
import os
import shutil
import subprocess
import tempfile
from app.services.documentos.comun import CLASIFICACIONES, _ajuste_str

logger = logging.getLogger(__name__)

POR_DEFECTO = "confidencial"


def umbral(db, org: Optional[str]) -> str:
    try:
        valor = (_ajuste_str(db, "DOCUMENTOS_MARCA_DESDE", org) or POR_DEFECTO).strip()
    except Exception:
        logger.debug("umbral: excepcion ignorada", exc_info=True)
        valor = POR_DEFECTO
    return valor if valor in CLASIFICACIONES else POR_DEFECTO


def necesita(db, doc, m=None) -> bool:
    """`m`: el mapa de carpetas ya cargado (`permisos.mapa`) de la empresa del documento. La clasificación
    no depende de quién pregunta, así que el de quien lista sirve; sin él se cargan 4 consultas por documento
    (PENDIENTE 60: un listado de 50 documentos hacía 443 consultas)."""
    # import tardío: los tests sustituyen `clasificacion_efectiva`
    from app.services.documentos.servicio import clasificacion_efectiva
    efectiva = clasificacion_efectiva(db, doc, m)
    return CLASIFICACIONES.index(efectiva) >= CLASIFICACIONES.index(umbral(db, doc.organization_id))


def texto(usuario, clasificacion: str) -> str:
    quien = " ".join(x for x in (getattr(usuario, "full_name", None), getattr(usuario, "email", None)) if x)
    cuando = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    return f"{clasificacion.upper()} · {quien} · {cuando}"


def es_pdf(nombre: str, mime: Optional[str]) -> bool:
    return (mime or "").lower() == "application/pdf" or (nombre or "").lower().endswith(".pdf")


_IMAGENES = {".png": "PNG", ".jpg": "JPEG", ".jpeg": "JPEG", ".webp": "WEBP", ".tif": "TIFF", ".tiff": "TIFF",
             ".bmp": "BMP", ".gif": "GIF"}
_OFIMATICA = (".doc", ".docx", ".docm", ".xls", ".xlsx", ".xlsm", ".ppt", ".pptx", ".pptm", ".odt", ".ods",
              ".odp", ".rtf")


def _extension(nombre: str) -> str:
    nombre = (nombre or "").lower()
    return nombre[nombre.rfind("."):] if "." in nombre else ""


def formato_de_imagen(nombre: str, mime: Optional[str]) -> Optional[str]:
    ext = _extension(nombre)
    if ext in _IMAGENES:
        return _IMAGENES[ext]
    mime = (mime or "").lower()
    if mime.startswith("image/") and "svg" not in mime:
        return {"image/png": "PNG", "image/jpeg": "JPEG", "image/webp": "WEBP", "image/tiff": "TIFF",
                "image/bmp": "BMP", "image/gif": "GIF"}.get(mime)
    return None


def es_ofimatica(nombre: str, mime: Optional[str]) -> bool:
    mime = (mime or "").lower()
    return _extension(nombre) in _OFIMATICA or any(x in mime for x in (
        "officedocument", "msword", "ms-excel", "ms-powerpoint", "opendocument", "rtf"))


def marcar_imagen(raw: bytes, marca: str, formato: str) -> bytes:
    """La imagen con `marca` en diagonal, en su formato. Lanza si Pillow no puede abrirla."""
    # import tardío: PIL no se carga al arrancar
    from PIL import Image, ImageDraw, ImageFont
    with Image.open(io.BytesIO(raw)) as original:
        base = original.convert("RGBA")
    ancho, alto = base.size
    capa = Image.new("RGBA", base.size, (0, 0, 0, 0))
    dibujo = ImageDraw.Draw(capa)
    tam = max(12, min(ancho, alto) // 22)
    try:
        fuente = ImageFont.truetype("DejaVuSans-Bold.ttf", tam)
    except Exception:  # sin la fuente del sistema: la de Pillow
        logger.debug("marcar_imagen: excepcion ignorada", exc_info=True)
        fuente = ImageFont.load_default()
    for i in (-1, 0, 1):
        dibujo.text((ancho / 2, alto / 2 + i * alto / 4), marca, fill=(150, 25, 25, 70), font=fuente, anchor="mm")
    capa = capa.rotate(35, center=(ancho / 2, alto / 2))
    salida = io.BytesIO()
    final = Image.alpha_composite(base, capa)
    if formato in ("JPEG", "BMP"):
        final = final.convert("RGB")
    final.save(salida, format=formato)
    return salida.getvalue()


def a_pdf(db, org: Optional[str], raw: bytes, nombre: str) -> Optional[bytes]:
    """Ofimática → PDF con LibreOffice (sin red, en temporal). `None` si no hay conversor o falla."""
    binario = (_ajuste_str(db, "DOCUMENTOS_CONVERSOR_OFIMATICA", org) or "soffice").strip()
    ruta = shutil.which(binario)
    if not ruta:
        return None
    ext = _extension(nombre) or ".bin"
    with tempfile.TemporaryDirectory() as td:
        entrada = os.path.join(td, f"documento{ext}")
        with open(entrada, "wb") as f:
            f.write(raw)
        try:
            subprocess.run([ruta, "--headless", "--norestore", f"-env:UserInstallation=file:///{td}/perfil",
                            "--convert-to", "pdf", "--outdir", td, entrada],
                           check=True, capture_output=True, timeout=180)
        except Exception:  # conversión fallida: decide la empresa (entregar o bloquear
            logger.warning("documentos: LibreOffice no pudo convertir a PDF", exc_info=True)
            return None
        salida = os.path.join(td, "documento.pdf")
        if not os.path.exists(salida):
            return None
        with open(salida, "rb") as f:
            return f.read()


def sin_marca_posible(db, org: Optional[str]) -> str:
    """`entregar` o `bloquear` (`DOCUMENTOS_MARCA_SIN_CONVERSOR`)."""
    valor = ((_ajuste_str(db, "DOCUMENTOS_MARCA_SIN_CONVERSOR", org) or "entregar").strip().lower())
    return valor if valor in ("entregar", "bloquear") else "entregar"


def url_de_descarga(db, doc, file_key: Optional[str]) -> Optional[str]:
    """La URL directa (presignada de S3 o con token local) SOLO si el documento no llega al umbral."""
    if not file_key:
        return None
    try:
        if doc is not None and necesita(db, doc):
            return None
    except Exception:  # ante la duda, sin enlace directo
        logger.debug("url_de_descarga: excepcion ignorada", exc_info=True)
        return None
    # import tardío: ciclo con app.services.s3_service
    from app.services.s3_service import file_storage
    return file_storage.generate_presigned_url(file_key)


def marcar_pdf(raw: bytes, marca: str) -> bytes:
    """El PDF con `marca` en cada página. Lanza 409 si no se puede (no se entrega sin marca)."""
    try:
        from pypdf import PdfReader, PdfWriter
        from reportlab.lib.colors import Color
        from reportlab.pdfgen import canvas
        lector = PdfReader(io.BytesIO(raw))
        escritor = PdfWriter()
        for pagina in lector.pages:
            ancho, alto = float(pagina.mediabox.width), float(pagina.mediabox.height)
            capa = io.BytesIO()
            c = canvas.Canvas(capa, pagesize=(ancho, alto))
            c.setFillColor(Color(0.6, 0.1, 0.1, alpha=0.18))
            c.setFont("Helvetica-Bold", max(10, min(ancho, alto) / 28))
            c.saveState()
            c.translate(ancho / 2, alto / 2)
            c.rotate(35)
            for i in (-1, 0, 1):
                c.drawCentredString(0, i * alto / 4, marca)
            c.restoreState()
            c.save()
            capa.seek(0)
            # pypdf ≥ 7: la página se fusiona ya dentro del escritor (antes, suelta)
            escritor.add_page(pagina).merge_page(PdfReader(capa).pages[0])
        salida = io.BytesIO()
        escritor.write(salida)
        return salida.getvalue()
    except Exception as exc:  # cifrado, roto o sin librería: no se entrega sin marca
        logger.warning("documentos: no se pudo marcar un PDF", exc_info=True)
        raise error(409, "documento_sin_marca") from exc


def preparar_entrega(db, usuario, doc, version, raw: bytes) -> tuple[bytes, str, str, str]:
    """`(contenido, estado, nombre, mime)`. Estado: `marcada`, `marcada-pdf` (ofimática convertida),
    `no-aplicable` (no se puede marcar y la empresa entrega) o `no-necesaria`."""
    nombre = version.file_name or "documento"
    mime = version.file_mime_type or "application/octet-stream"
    if not necesita(db, doc):
        return raw, "no-necesaria", nombre, mime
    # import tardío: los tests sustituyen `clasificacion_efectiva`
    from app.services.documentos.servicio import clasificacion_efectiva
    marca = texto(usuario, clasificacion_efectiva(db, doc))
    if es_pdf(nombre, mime):
        return marcar_pdf(raw, marca), "marcada", nombre, mime
    formato = formato_de_imagen(nombre, mime)
    if formato:
        try:
            return marcar_imagen(raw, marca, formato), "marcada", nombre, mime
        except Exception:  # imagen dañada o formato raro: como sin conversor
            logger.warning("documentos: no se pudo marcar una imagen", exc_info=True)
    elif es_ofimatica(nombre, mime):
        pdf = a_pdf(db, doc.organization_id, raw, nombre)
        if pdf is not None:
            base = nombre.rsplit(".", 1)[0] if "." in nombre else nombre
            return marcar_pdf(pdf, marca), "marcada-pdf", f"{base}.pdf", "application/pdf"
    if sin_marca_posible(db, doc.organization_id) == "bloquear":
        raise error(409, "documento_sin_marca")
    return raw, "no-aplicable", nombre, mime


def preparar(db, usuario, doc, version, raw: bytes) -> tuple[bytes, str]:
    """`(contenido, estado)` (compatibilidad de F4): ver `preparar_entrega`."""
    contenido, estado, _, _ = preparar_entrega(db, usuario, doc, version, raw)
    return contenido, estado
