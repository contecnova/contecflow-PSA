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
"""
from __future__ import annotations

import io
import logging
from datetime import datetime, timezone
from typing import Optional

from app.core.codigos_de_error import error

logger = logging.getLogger(__name__)

POR_DEFECTO = "confidencial"


def umbral(db, org: Optional[str]) -> str:
    from app.services.documentos.comun import CLASIFICACIONES, _ajuste_str
    try:
        valor = (_ajuste_str(db, "DOCUMENTOS_MARCA_DESDE", org) or POR_DEFECTO).strip()
    except Exception:  # noqa: BLE001
        valor = POR_DEFECTO
    return valor if valor in CLASIFICACIONES else POR_DEFECTO


def necesita(db, doc) -> bool:
    from app.services.documentos.comun import CLASIFICACIONES
    from app.services.documentos.servicio import clasificacion_efectiva
    efectiva = clasificacion_efectiva(db, doc)
    return CLASIFICACIONES.index(efectiva) >= CLASIFICACIONES.index(umbral(db, doc.organization_id))


def texto(usuario, clasificacion: str) -> str:
    quien = " ".join(x for x in (getattr(usuario, "full_name", None), getattr(usuario, "email", None)) if x)
    cuando = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    return f"{clasificacion.upper()} · {quien} · {cuando}"


def es_pdf(nombre: str, mime: Optional[str]) -> bool:
    return (mime or "").lower() == "application/pdf" or (nombre or "").lower().endswith(".pdf")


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
            pagina.merge_page(PdfReader(capa).pages[0])
            escritor.add_page(pagina)
        salida = io.BytesIO()
        escritor.write(salida)
        return salida.getvalue()
    except Exception as exc:  # noqa: BLE001  cifrado, roto o sin librería: no se entrega sin marca
        logger.warning("documentos: no se pudo marcar un PDF", exc_info=True)
        raise error(409, "documento_sin_marca") from exc


def preparar(db, usuario, doc, version, raw: bytes) -> tuple[bytes, str]:
    """`(contenido, estado)` con estado `marcada`, `no-aplicable` (no es PDF) o `no-necesaria`."""
    if not necesita(db, doc):
        return raw, "no-necesaria"
    from app.services.documentos.servicio import clasificacion_efectiva
    if not es_pdf(version.file_name, version.file_mime_type):
        return raw, "no-aplicable"
    return marcar_pdf(raw, texto(usuario, clasificacion_efectiva(db, doc))), "marcada"
