"""Extracción de texto con su ubicación (página, párrafo, hoja) para citar (D4: lo que ya hay + python-docx).

Sin dependencias pesadas nuevas (D4): `pypdf` (capa de texto por página), `pypdfium2` +
`pytesseract` (OCR de páginas escaneadas, si el binario `tesseract` está instalado), `python-docx`
(Word, nuevo y ligero), `openpyxl` (Excel), `python-pptx` (PowerPoint), `html.parser` de la
biblioteca estándar (HTML) y el lector de XML de ofimática de `documents_service` para
OpenDocument (y Word si faltara `python-docx`). Imágenes sueltas: el OCR de `documents_service`.

Cada `Bloque` es un párrafo (o una fila de hoja) con su ubicación; `trocear.py` los junta en
fragmentos sin cruzar páginas ni hojas, para que la cita diga exactamente de dónde sale.
Nunca lanza: un fichero ilegible devuelve una extracción vacía con su `aviso`.

F5 (30-11-2026, docs/DOCUMENTOS.md §27):
- **docling** como extra OPCIONAL para PDF (tablas complejas): solo si está instalado y la empresa lo
  activa (`CONOCIMIENTO_DOCLING`); si falla o no está, `pypdf` de siempre. Por página cuando la versión
  de docling lo permite (la cita sigue diciendo la página).
- **Vídeo y audio** (`es_medio`): no se extraen aquí; los transcribe `conocimiento/medios.py` (STT propio,
  D11) y sus segmentos llegan como bloques con `segundo_ini`/`segundo_fin` (cita por segundo).

PENDIENTE 50 (09-12-2026, docs/DOCUMENTOS.md §29):
- **Tablas de PDF**: con `tablas` y `pdfplumber` (extra opcional), cada fila de tabla es un bloque de su página con
  los nombres de columna («Columna: valor | …»); sin él, aviso `tablas_pdf_sin_pdfplumber` y el texto de siempre.
- **Imágenes**: además del OCR, la imagen sale en `Extraccion.imagenes` para la visión y los vectores de imagen
  (`vision.py`); los fotogramas de vídeo los añade `fuentes/documento`.
"""
from __future__ import annotations

import io
import logging
import re
from dataclasses import dataclass, field
from html.parser import HTMLParser
from typing import Optional
import shutil
from app.services.documents_service import _ocr_image_bytes, _texto_de_ofimatica

logger = logging.getLogger(__name__)

_TEXTO = (".txt", ".md", ".csv", ".tsv", ".log", ".json", ".xml", ".yaml", ".yml")
_HTML = (".html", ".htm", ".xhtml")
_WORD = (".docx", ".docm")
_EXCEL = (".xlsx", ".xlsm")
_POWERPOINT = (".pptx", ".pptm")
_OPENDOCUMENT = (".odt", ".ods", ".odp")
_IMAGEN = (".png", ".jpg", ".jpeg", ".tif", ".tiff", ".webp", ".bmp")
#: Vídeo y audio (F5): se transcriben con el STT propio (`medios.py`), no se leen aquí.
MEDIOS = (".mp3", ".wav", ".m4a", ".aac", ".ogg", ".oga", ".opus", ".flac", ".wma", ".mp4", ".m4v", ".mov",
          ".mkv", ".webm", ".avi", ".mpeg", ".mpg", ".3gp")
#: PENDIENTE 50: los medios con imagen (fotogramas para la visión y los vectores de imagen).
VIDEOS = (".mp4", ".m4v", ".mov", ".mkv", ".webm", ".avi", ".mpeg", ".mpg", ".3gp")
#: Menos de esto en una página de PDF: casi seguro que es un escaneo y se pasa por OCR.
_MIN_CARACTERES_PAGINA = 30


@dataclass
class Bloque:
    texto: str
    pagina: Optional[int] = None
    parrafo: Optional[int] = None
    hoja: Optional[str] = None
    segundo_ini: Optional[float] = None     # F5: medios transcritos
    segundo_fin: Optional[float] = None


@dataclass
class Imagen:
    """Una imagen para la visión y los vectores de imagen (PENDIENTE 50): la del propio fichero o un fotograma."""
    datos: bytes
    mime: str
    pagina: Optional[int] = None
    segundo: Optional[float] = None


#: Aviso de la extracción de un medio aún sin transcribir (lo ponen `medios` y `fuentes/documento`, lo lee `indice`).
#: Vive aquí y no en `indice` (10-12-2026, PENDIENTE 62): `fuentes/documento` lo leía de `indice`, que importa
#: `fuentes` al cargarse: un ciclo escondido en un import diferido.
TRANSCRIPCION_PENDIENTE = "transcripcion_pendiente"


@dataclass
class Extraccion:
    bloques: list[Bloque] = field(default_factory=list)
    extractor: str = "ninguno"
    paginas: int = 0
    aviso: Optional[str] = None
    ocr_paginas: int = 0
    imagenes: list[Imagen] = field(default_factory=list)   # PENDIENTE 50: visión y vectores de imagen
    tablas: int = 0                                         # PENDIENTE 50: filas de tablas de PDF leídas

    @property
    def texto(self) -> str:
        return "\n".join(b.texto for b in self.bloques)


def _limpio(texto: str) -> str:
    return re.sub(r"[ \t ]+", " ", (texto or "").replace("\x00", "")).strip()


def _parrafos(texto: str) -> list[str]:
    """Párrafos de un texto plano: separados por línea en blanco (o por línea si no hay ninguna)."""
    texto = (texto or "").replace("\r\n", "\n").replace("\r", "\n")
    partes = re.split(r"\n\s*\n", texto)
    if len(partes) == 1:
        partes = texto.split("\n")
    return [p for p in (_limpio(" ".join(x.split("\n"))) for x in partes) if p]


def _como_parrafos(texto: str, pagina: Optional[int] = None) -> list[Bloque]:
    return [Bloque(p, pagina=pagina, parrafo=i) for i, p in enumerate(_parrafos(texto), start=1)]


def _extension(nombre: str) -> str:
    nombre = (nombre or "").lower()
    return nombre[nombre.rfind("."):] if "." in nombre else ""


def es_medio(nombre: str, mime: Optional[str] = None) -> bool:
    """Vídeo o audio (F5): va por la transcripción, no por la extracción de texto."""
    mime = (mime or "").lower()
    return _extension(nombre) in MEDIOS or mime.startswith("audio/") or mime.startswith("video/")


def es_video(nombre: str, mime: Optional[str] = None) -> bool:
    """Vídeo (PENDIENTE 50): se le sacan fotogramas además de transcribirlo."""
    return _extension(nombre) in VIDEOS or (mime or "").lower().startswith("video/")


# ── Formatos ─────────────────────────────────────────────────────────────────

_IDIOMAS_OCR: Optional[str] = None


def _idiomas_ocr() -> str:
    """Los de `CONOCIMIENTO_OCR_IDIOMAS` que tiene instalados tesseract (03-12-2026).

    Antes era «spa+eng» fijo: sin chino, que es idioma obligatorio. Se queda con los instalados para no fallar en un
    equipo al que le falte alguno (pide uno que no está y tesseract no lee nada).
    """
    global _IDIOMAS_OCR
    if _IDIOMAS_OCR is None:
        # import tardío: pytesseract no se carga al arrancar
        import pytesseract
        from app.core.config import settings
        pedidos = [i for i in str(getattr(settings, "CONOCIMIENTO_OCR_IDIOMAS", "spa+eng") or "spa+eng").split("+") if i]
        try:
            instalados = set(pytesseract.get_languages(config=""))
        except Exception:  # sin la lista, lo pedido
            logging.getLogger(__name__).info("OCR: tesseract no da su lista de idiomas; se usan los pedidos", exc_info=True)
            instalados = set(pedidos)
        _IDIOMAS_OCR = "+".join([i for i in pedidos if i in instalados] or ["eng"])
    return _IDIOMAS_OCR


def _ocr_pagina(pdf, indice: int) -> str:
    # import tardío: pytesseract no se carga al arrancar
    import pytesseract
    pagina = pdf[indice]
    mapa = pagina.render(scale=2.0)
    imagen = mapa.to_pil()
    try:
        return (pytesseract.image_to_string(imagen, lang=_idiomas_ocr()) or "").strip()
    finally:
        imagen.close()
        mapa.close()
        pagina.close()


def _celda(v) -> str:
    return _limpio(str(v).replace("\n", " ")) if v is not None else ""


def _tablas_pdf(raw: bytes, paginas: int) -> tuple[dict[int, list[str]], Optional[str]]:
    """Filas de las tablas de cada página (PENDIENTE 50) con `pdfplumber` (extra opcional de requirements-documentos):
    `{página: ["Columna: valor | …", …]}`. Con cabecera, cada valor lleva el nombre de su columna (la fila se entiende
    sola en un fragmento); sin `pdfplumber`, `({}, "tablas_pdf_sin_pdfplumber")`: el texto de la página sigue igual."""
    try:
        import pdfplumber
    except ImportError:
        return {}, "tablas_pdf_sin_pdfplumber"
    salida: dict[int, list[str]] = {}
    try:
        with pdfplumber.open(io.BytesIO(raw)) as pdf:
            for n, pagina in enumerate(pdf.pages[:paginas], start=1):
                for tabla in pagina.extract_tables() or []:
                    filas = [[_celda(c) for c in fila] for fila in tabla if fila and any(c for c in fila)]
                    if len(filas) < 2:
                        continue
                    cabecera, cuerpo = filas[0], filas[1:]
                    con_nombres = all(cabecera) and len(set(cabecera)) == len(cabecera)
                    for fila in cuerpo:
                        if con_nombres:
                            partes = [f"{c}: {v}" for c, v in zip(cabecera, fila) if v]  # noqa: B905  filas cortas
                        else:
                            partes = [v for v in fila if v]
                        if partes:
                            salida.setdefault(n, []).append(" | ".join(partes))
    except Exception:  # PDF raro para pdfplumber: sin tablas, con aviso
        logger.info("conocimiento: no se pudieron leer las tablas del PDF", exc_info=True)
        return {}, "tablas_pdf_fallidas"
    return salida, None


def _pdf(raw: bytes, paginas_max: int, ocr_max: int, tablas: bool = False) -> Extraccion:
    # import tardío: pypdf no se carga al arrancar
    from pypdf import PdfReader
    lector = PdfReader(io.BytesIO(raw))
    total = len(lector.pages)
    textos: list[str] = []
    for pagina in lector.pages[:paginas_max]:
        try:
            textos.append(pagina.extract_text() or "")
        except Exception:  # una página rota no tumba el resto
            logger.debug("_pdf: excepcion ignorada", exc_info=True)
            textos.append("")
    sin_texto = [i for i, t in enumerate(textos) if len(_limpio(t)) < _MIN_CARACTERES_PAGINA]
    hechas = 0
    if sin_texto and ocr_max > 0:
        if shutil.which("tesseract"):
            try:
                import pypdfium2 as pdfium
                documento = pdfium.PdfDocument(raw)
                try:
                    for i in sin_texto[:ocr_max]:
                        leido = _ocr_pagina(documento, i)
                        if leido:
                            textos[i] = leido
                            hechas += 1
                finally:
                    documento.close()
            except Exception:  # sin dependencias de OCR: se queda sin el texto de esas páginas
                logger.info("conocimiento: OCR de PDF no disponible", exc_info=True)
    filas_de_tabla, aviso_tablas = _tablas_pdf(raw, paginas_max) if tablas else ({}, None)
    bloques: list[Bloque] = []
    for i, t in enumerate(textos, start=1):
        parrafos = _como_parrafos(t, pagina=i)
        bloques.extend(parrafos)
        # Las filas van detrás del texto de su página, con su propio número de párrafo (la cita dice página y fila).
        bloques.extend(Bloque(f, pagina=i, parrafo=len(parrafos) + k)
                       for k, f in enumerate(filas_de_tabla.get(i, []), start=1))
    aviso = "paginas_truncadas" if total > paginas_max else aviso_tablas
    extractor = ("pdf+ocr" if hechas else "pdf") + ("+tablas" if filas_de_tabla else "")
    return Extraccion(bloques, extractor, min(total, paginas_max), aviso, hechas,
                      tablas=sum(len(v) for v in filas_de_tabla.values()))


def _pdf_docling(raw: bytes, paginas_max: int) -> Optional[Extraccion]:
    """PDF con docling (F5, opcional). `None` si no está o falla: se usa `pypdf`."""
    try:
        from docling.datamodel.base_models import DocumentStream
        from docling.document_converter import DocumentConverter
    except Exception:  # extra opcional no instalado
        logger.debug("_pdf_docling: excepcion ignorada", exc_info=True)
        return None
    try:
        resultado = DocumentConverter().convert(DocumentStream(name="documento.pdf", stream=io.BytesIO(raw)))
        documento = resultado.document
        paginas = len(getattr(documento, "pages", None) or {}) or 0
        bloques: list[Bloque] = []
        if paginas:
            for n in range(1, min(paginas, paginas_max) + 1):
                try:
                    texto = documento.export_to_markdown(page_no=n)
                except TypeError:          # versión sin `page_no`: el documento entero, sin página
                    bloques = _como_parrafos(documento.export_to_markdown())
                    break
                bloques.extend(_como_parrafos(texto, pagina=n))
        else:
            bloques = _como_parrafos(documento.export_to_markdown())
        if not bloques:
            return None
        aviso = "paginas_truncadas" if paginas > paginas_max else None
        return Extraccion(bloques, "docling", min(paginas, paginas_max), aviso)
    except Exception:  # docling roto con este fichero: pypdf
        logger.info("conocimiento: docling no pudo con el PDF; se usa pypdf", exc_info=True)
        return None


def _docx(raw: bytes) -> Extraccion:
    try:
        from docx import Document
    except ImportError:
        from app.services.documents_service import _texto_de_ofimatica
        return Extraccion(_como_parrafos(_texto_de_ofimatica(raw) or ""), "ofimatica-xml")
    documento = Document(io.BytesIO(raw))
    bloques: list[Bloque] = []
    n = 0
    for p in documento.paragraphs:
        t = _limpio(p.text)
        if t:
            n += 1
            bloques.append(Bloque(t, parrafo=n))
    for tabla in documento.tables:
        for fila in tabla.rows:
            celdas = []
            for c in fila.cells:
                t = _limpio(c.text)
                if t and (not celdas or celdas[-1] != t):   # celdas combinadas se repiten
                    celdas.append(t)
            if celdas:
                n += 1
                bloques.append(Bloque(" | ".join(celdas), parrafo=n))
    return Extraccion(bloques, "python-docx")


def _xlsx(raw: bytes) -> Extraccion:
    # import tardío: openpyxl no se carga al arrancar
    from openpyxl import load_workbook
    libro = load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
    bloques: list[Bloque] = []
    hojas = len(libro.worksheets)
    try:
        for hoja in libro.worksheets:
            for numero, fila in enumerate(hoja.iter_rows(values_only=True), start=1):
                valores = [_limpio(str(v)) for v in fila if v is not None and str(v).strip()]
                if valores:
                    bloques.append(Bloque(" | ".join(valores), parrafo=numero, hoja=str(hoja.title)[:120]))
    finally:
        libro.close()
    return Extraccion(bloques, "openpyxl", hojas)


def _pptx(raw: bytes) -> Extraccion:
    # import tardío: pptx no se carga al arrancar
    from pptx import Presentation
    presentacion = Presentation(io.BytesIO(raw))
    bloques: list[Bloque] = []
    for numero, diapositiva in enumerate(presentacion.slides, start=1):
        n = 0
        for forma in diapositiva.shapes:
            if getattr(forma, "has_text_frame", False) and forma.has_text_frame:
                for p in forma.text_frame.paragraphs:
                    t = _limpio("".join(r.text for r in p.runs))
                    if t:
                        n += 1
                        bloques.append(Bloque(t, pagina=numero, parrafo=n))
        if diapositiva.has_notes_slide:
            t = _limpio(diapositiva.notes_slide.notes_text_frame.text if diapositiva.notes_slide.notes_text_frame else "")
            if t:
                n += 1
                bloques.append(Bloque(t, pagina=numero, parrafo=n))
    return Extraccion(bloques, "python-pptx", len(presentacion.slides))


class _LectorHTML(HTMLParser):
    _BLOQUE = {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "section", "article",
               "header", "footer", "pre", "blockquote", "table", "ul", "ol", "dd", "dt"}
    _FUERA = {"script", "style", "noscript", "template", "svg", "head"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.partes: list[str] = []
        self._fuera = 0

    def handle_starttag(self, tag, attrs):
        if tag in self._FUERA:
            self._fuera += 1
        elif tag in self._BLOQUE:
            self.partes.append("\n\n")

    def handle_endtag(self, tag):
        if tag in self._FUERA and self._fuera:
            self._fuera -= 1
        elif tag in self._BLOQUE:
            self.partes.append("\n\n")

    def handle_data(self, data):
        if not self._fuera:
            self.partes.append(data)


def _html(raw: bytes) -> Extraccion:
    lector = _LectorHTML()
    lector.feed(raw.decode("utf-8", errors="ignore"))
    lector.close()
    return Extraccion(_como_parrafos("".join(lector.partes)), "html")


def _mime_de_imagen(ext: str, mime: str) -> str:
    if mime.startswith("image/"):
        return mime
    return {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".tif": "image/tiff", ".tiff": "image/tiff",
            ".webp": "image/webp", ".bmp": "image/bmp"}.get(ext, "image/png")


def _imagen(raw: bytes, mime: str = "image/png") -> Extraccion:
    texto = _ocr_image_bytes(raw)
    # PENDIENTE 50: la imagen va también a la visión y a los vectores de imagen (`vision.py`), además del OCR.
    return Extraccion(_como_parrafos(texto, pagina=1), "ocr" if texto else "ninguno", 1 if texto else 0,
                      imagenes=[Imagen(raw, mime, pagina=1)])


# ── Entrada ──────────────────────────────────────────────────────────────────

def _extraer_pdf(raw: bytes, paginas_max: int, ocr_paginas_max: int, docling: bool, tablas: bool) -> Extraccion:
    """PDF: docling primero si se pide (F5); si no da nada, `pypdf`."""
    if docling:
        hecho = _pdf_docling(raw, paginas_max)
        if hecho is not None:
            return hecho
    return _pdf(raw, paginas_max, ocr_paginas_max, tablas)


def _extraer_ofimatica(raw: bytes, ext: str, mime: str) -> Optional[Extraccion]:
    """Word, Excel, PowerPoint y OpenDocument; `None` si no es ofimática."""
    if ext in _WORD or "wordprocessingml" in mime:
        return _docx(raw)
    if ext in _EXCEL or "spreadsheetml" in mime:
        return _xlsx(raw)
    if ext in _POWERPOINT or "presentationml" in mime:
        return _pptx(raw)
    if ext in _OPENDOCUMENT or "opendocument" in mime:
        return Extraccion(_como_parrafos(_texto_de_ofimatica(raw) or ""), "ofimatica-xml")
    return None


def extraer(raw: bytes, nombre: str, mime: Optional[str] = None, *, paginas_max: int, ocr_paginas_max: int,
            docling: bool = False, tablas: bool = False) -> Extraccion:
    """Texto con ubicación de `raw` según su extensión (y su MIME de respaldo). Nunca lanza.

    `docling` (F5): probar docling antes que `pypdf` con los PDF. Vídeo y audio no se extraen aquí
    (aviso `medio_sin_transcripcion`): los lleva `medios.py`. `tablas` (PENDIENTE 50): filas de las tablas de
    los PDF con `pdfplumber`, si está."""
    ext, mime = _extension(nombre), (mime or "").lower()
    try:
        if ext == ".pdf" or "pdf" in mime:
            return _extraer_pdf(raw, paginas_max, ocr_paginas_max, docling, tablas)
        if es_medio(nombre, mime):
            return Extraccion(aviso="medio_sin_transcripcion")
        hecho = _extraer_ofimatica(raw, ext, mime)
        if hecho is not None:
            return hecho
        if ext in _HTML or "html" in mime:
            return _html(raw)
        if ext in _TEXTO or mime.startswith("text/"):
            return Extraccion(_como_parrafos(raw.decode("utf-8", errors="ignore")), "texto")
        if ext in _IMAGEN or mime.startswith("image/"):
            return _imagen(raw, _mime_de_imagen(ext, mime))
    except Exception:  # fichero dañado o formato inesperado: sin texto, con aviso
        logger.warning("conocimiento: no se pudo extraer texto de %s", nombre, exc_info=True)
        return Extraccion(aviso="extraccion_fallida")
    return Extraccion(aviso="formato_no_soportado")
