"""Una sola salida de CSV, Excel y PDF (duplicado D-22, 30-11-2026).

* Todo CSV y todo Excel del servidor lo escribe `app/services/analitica/salida/exportar.py`
  (BOM, neutralización de fórmulas, anchos, cabecera): ni `csv.writer(` ni `Workbook(` fuera de él.
* Todo PDF que monta su propio documento de ReportLab lleva la marca común (`_pdf_marca`).
* `report_pdf.py` es solo una reexportación de `report_pdf_service.py`.
"""
from __future__ import annotations

import ast
import pathlib

EXPORTADOR = "app/services/analitica/salida/exportar.py"

#: Excepciones justificadas de CSV/Excel (ficheros, no líneas). Hoy ninguna.
EXCEPCIONES_CSV_XLSX: set[str] = set()

#: PDF de ReportLab que no llevan la marca de la empresa y por qué.
EXCEPCIONES_PDF = {
    # La marca de agua se estampa sobre un PDF que ya existe (no es un documento propio).
    "app/services/documentos/marca_de_agua.py",
    # 14-12-2026 (punto 62): los PDF de la demo imitan documentos que la empresa SUBE a su gestor documental (actas,
    # contratos, informes de terceros); no son documentos que emita contecflow, así que no llevan su marca.
    "app/db/seed_parts/historia/_util_c.py",
}


def _ficheros():
    for f in sorted(pathlib.Path("app").rglob("*.py")):
        if "__pycache__" not in f.parts:
            yield f


def _llamadas(fichero: pathlib.Path, nombres: set[str]) -> list[int]:
    arbol = ast.parse(fichero.read_text(encoding="utf-8", errors="replace"))
    lineas = []
    for n in ast.walk(arbol):
        if not isinstance(n, ast.Call):
            continue
        f = n.func
        if isinstance(f, ast.Attribute):
            nombre = f"{getattr(f.value, 'id', '')}.{f.attr}"
        elif isinstance(f, ast.Name):
            nombre = f.id
        else:
            continue
        if nombre in nombres:
            lineas.append(n.lineno)
    return lineas


def test_EL_ESTRUCTURAL_solo_el_exportador_escribe_csv_y_excel():
    infractores = []
    for f in _ficheros():
        ruta = f.as_posix()
        if ruta == EXPORTADOR or ruta in EXCEPCIONES_CSV_XLSX:
            continue
        for linea in _llamadas(f, {"csv.writer", "csv.DictWriter", "Workbook"}):
            infractores.append(f"{ruta}:{linea}")
    assert not infractores, (
        "El CSV y el Excel salen de analitica/salida/exportar.py (csv_texto, a_bytes, libro_xlsx): "
        + ", ".join(infractores))
    # y el exportador sigue siendo quien lo hace
    assert _llamadas(pathlib.Path(EXPORTADOR), {"csv.writer"})
    assert _llamadas(pathlib.Path(EXPORTADOR), {"Workbook"})


def test_EL_ESTRUCTURAL_los_pdf_de_reportlab_llevan_la_marca_comun():
    infractores = []
    for f in _ficheros():
        ruta = f.as_posix()
        if ruta in EXCEPCIONES_PDF or ruta.endswith("services/_pdf_marca.py"):
            continue
        if not _llamadas(f, {"SimpleDocTemplate", "canvas.Canvas"}):
            continue
        fuente = f.read_text(encoding="utf-8", errors="replace")
        if "_pdf_marca" not in fuente and "marca_de_organizacion" not in fuente:
            infractores.append(ruta)
    assert not infractores, "Estos PDF no usan la marca común (`_pdf_marca`): " + ", ".join(infractores)


def test_los_pdf_sueltos_pasan_por_el_marco_de_marca():
    for ruta in ("app/services/cuaderno/contenido.py", "app/services/demanda/resumen_ejecutivo.py"):
        assert "marco_de_marca" in pathlib.Path(ruta).read_text(encoding="utf-8"), ruta


def test_report_pdf_es_una_reexportacion_de_report_pdf_service():
    from app.services import report_pdf, report_pdf_service

    assert report_pdf.generate_report_pdf is report_pdf_service.generate_report_pdf
    fuente = pathlib.Path("app/services/report_pdf.py").read_text(encoding="utf-8")
    assert "SimpleDocTemplate" not in fuente, "report_pdf.py no debe volver a generar PDF por su cuenta"
