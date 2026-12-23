"""El exportador ÚNICO del producto: una tabla → CSV, XLSX o PDF (F5 del motor analítico, 29-11-2026).

Docs: docs/MOTOR_ANALITICO.md §14.3. Antes había seis caminos (el exportador tabular común, el
CSV propio del constructor de informes, el CSV de recursos de `analytics_extended`, el Excel y
el PDF propios de las entregas programadas de BI y el exportador de BI). Ahora todos llaman aquí,
y un fallo de codificación, de fórmulas o de tipos se arregla una vez.

Lo que fija este módulo (viene del antiguo `exportador_tabular.py`, auditoría 2026-09):

* **CSV con BOM** (`utf-8-sig`): Excel abre los acentos bien.
* **Fórmulas neutralizadas** en CSV y XLSX (`app.core.celdas_seguras`, auditoría 02 A39):
  `=HYPERLINK(...)` o DDE en un texto del usuario no se ejecuta al abrir el fichero.
* **XLSX**: cabecera en negrita y congelada, anchos por contenido con tope, números como
  números y fechas como fecha.
* **PDF**: el PDF tabular común con la marca de la empresa (`report_pdf_service.generate_report_pdf`).
* **El nombre y el contenido no pueden discrepar**: la extensión la pone este módulo.
* Un formato desconocido es **400**, nunca un CSV por defecto.
* **Paneles con gráficos** (`exportar_panel`, 30-11-2026, D4): un `Panel` (indicadores + series
  por categoría) → XLSX con hoja de resumen, hoja de datos con totales por fórmula y un gráfico
  por serie, o PPTX con portada, indicadores y una diapositiva con gráfico por serie. Sustituye
  al antiguo `bi_export_service.py` (un segundo exportador con su propio openpyxl/python-pptx).

Permisos, auditoría y aislamiento: este módulo solo da formato a filas que ya vienen acotadas
por quien llama (la consulta gobernada del motor, con el filtro de empresa y el alcance de la
persona). `auditar_exportacion` deja el evento `exportar.<origen>` en el registro encadenado
(quién, qué, formato y número de filas; nunca las filas).
"""
from __future__ import annotations

import csv
import io
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Iterable, Optional, Sequence

from app.core.celdas_seguras import fila_segura, neutralizar_formula
from app.core.codigos_de_error import error
from app.core.descargas import Descarga
from app.core.idioma_de_la_peticion import actual
from app.services.formato_regional import separador_decimal

#: Formatos de tabla (`respuesta_tabular`, las pantallas de exportación: CSV o XLSX).
FORMATOS = ("csv", "xlsx")
#: Todos los formatos del exportador (`exportar`): también PDF.
FORMATOS_TODOS = ("csv", "xlsx", "pdf")
#: Formatos de panel con gráficos (`exportar_panel`).
FORMATOS_PANEL = ("xlsx", "pptx")

_TIPO_MIME = {
    "csv": "text/csv",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "pdf": "application/pdf",
    "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
}

#: Tope de ancho de columna en la hoja, en caracteres.
_ANCHO_MAXIMO = 60


#: Valores admitidos de `CSV_SEPARADOR` (además de `auto`).
_SEPARADORES_CSV = {",": ",", ";": ";", "tab": "\t"}


def formato_csv(idioma: Optional[str] = None) -> tuple[str, str]:
    """`(separador, coma decimal)` del CSV para `idioma` (o el de la petición, o `DEFAULT_LANGUAGE`).

    PENDIENTE 55 [A3]: antes, siempre `,` y punto decimal: en un Excel en castellano, alemán o francés
    todo caía en la primera columna y los importes se leían como texto. Con `CSV_SEPARADOR=auto` (defecto)
    el separador es `;` donde la coma es decimal y `,` donde no; `,`, `;` o `tab` lo fijan. Con separador
    `,` los decimales van siempre con punto (si no, cada importe quedaría partido o entre comillas).
    """
    from app.core.config import settings
    coma = separador_decimal(idioma or actual())
    ajuste = (getattr(settings, "CSV_SEPARADOR", "auto") or "auto").strip().lower()
    separador = _SEPARADORES_CSV.get(ajuste) or (";" if coma == "," else ",")
    return separador, ("." if separador == "," else coma)


def _numero_regional(valor: Any, coma: str) -> Any:
    if coma == "." or isinstance(valor, bool) or not isinstance(valor, (float, Decimal)):
        return valor
    return str(valor).replace(".", coma)


def csv_texto(cabecera: Sequence[str], filas: Iterable[Sequence[Any]], *, delimitador: Optional[str] = None,
              entrecomillar: bool = False, neutralizar: bool = True, idioma: Optional[str] = None) -> str:
    """El CSV como TEXTO (sin BOM): para quien lo devuelve dentro de un JSON o de una respuesta propia.

    Es el ÚNICO `csv.writer` del servidor (D-22). Sin `delimitador`, separador y coma decimal regionales
    (`formato_csv`); con él (CSV de interfaz con otros programas: asientos al ERP, informes de
    presupuestos) se respeta tal cual y los números no se tocan. `entrecomillar`: todo entre comillas
    (el resto, solo lo que lo necesita: separador, comillas o saltos de línea). `neutralizar=False` SOLO
    para quien ya neutralizó sus columnas de texto y pasa números ya formateados como texto (`"-12.50"`
    no debe llevar comilla delante).
    """
    coma = "."
    if delimitador is None:
        delimitador, coma = formato_csv(idioma)
    salida = io.StringIO()
    escritor = csv.writer(salida, delimiter=delimitador,
                          quoting=csv.QUOTE_ALL if entrecomillar else csv.QUOTE_MINIMAL)
    proteger = fila_segura if neutralizar else list
    escritor.writerow(proteger(cabecera))
    for fila in filas:
        escritor.writerow([_numero_regional(v, coma) for v in proteger(fila)])
    return salida.getvalue()


def _csv(cabecera: Sequence[str], filas: Iterable[Sequence[Any]]) -> bytes:
    return csv_texto(cabecera, filas).encode("utf-8-sig")


def _valor_para_hoja(valor: Any) -> Any:
    """Deja pasar lo que Excel entiende y convierte el resto a texto (Decimal → float, Enum → texto)."""
    if valor is None or isinstance(valor, (str, int, float, bool, datetime, date)):
        return valor
    if isinstance(valor, Decimal):
        return float(valor)
    return str(getattr(valor, "value", valor))


@dataclass(frozen=True)
class HojaDeLibro:
    """Una hoja de un libro de varias: tabla con cabecera en negrita (y, opcional, un preámbulo encima).

    `preambulo`: filas sueltas ANTES de la cabecera (título, quién y cuándo lo generó).
    `si_vacia`: la fila que se pone cuando no hay ninguna (una hoja vacía parece un fallo).
    """
    titulo: str
    cabecera: Sequence[str]
    filas: Iterable[Sequence[Any]]
    preambulo: Sequence[Sequence[Any]] = ()
    si_vacia: Optional[Sequence[Any]] = None


def _escribir_hoja(hoja, cabecera: Sequence[str], filas: Iterable[Sequence[Any]], *,
                   preambulo: Sequence[Sequence[Any]] = (), si_vacia: Optional[Sequence[Any]] = None) -> None:
    # import tardío: openpyxl.styles no se carga al arrancar
    from openpyxl.styles import Alignment, Font
    # import tardío: openpyxl.utils no se carga al arrancar
    from openpyxl.utils import get_column_letter

    for fila in preambulo:
        hoja.append(fila_segura(_valor_para_hoja(v) for v in fila))
    hoja.append(fila_segura(cabecera))
    fila_cabecera = hoja.max_row
    for celda in hoja[fila_cabecera]:
        celda.font = Font(bold=True)
        celda.alignment = Alignment(vertical="center")
    hoja.freeze_panes = f"A{fila_cabecera + 1}"

    anchos = [len(str(c)) for c in cabecera]
    escritas = 0
    for fila in list(filas) or ([si_vacia] if si_vacia is not None else []):
        valores = [neutralizar_formula(_valor_para_hoja(v)) for v in fila]
        hoja.append(valores)
        escritas += 1
        for i, v in enumerate(valores):
            if i < len(anchos):
                anchos[i] = max(anchos[i], len(str(v if v is not None else "")))

    for i, ancho in enumerate(anchos, start=1):
        hoja.column_dimensions[get_column_letter(i)].width = min(ancho + 2, _ANCHO_MAXIMO)


def _nombre_de_hoja(texto: str) -> str:
    # El nombre de una hoja no admite más de 31 caracteres ni ciertos signos.
    return "".join(c for c in texto if c not in "[]:*?/\\")[:31] or "Datos"


def libro_xlsx(hojas: Sequence[HojaDeLibro]) -> bytes:
    """Un libro XLSX de una o varias hojas (los informes de BI con resumen, previsión, anomalías…)."""
    # import tardío: openpyxl no se carga al arrancar
    from openpyxl import Workbook

    libro = Workbook()
    libro.remove(libro.active)
    for h in hojas:
        hoja = libro.create_sheet(_nombre_de_hoja(h.titulo))
        _escribir_hoja(hoja, h.cabecera, h.filas, preambulo=h.preambulo, si_vacia=h.si_vacia)
    buffer = io.BytesIO()
    libro.save(buffer)
    return buffer.getvalue()


def _xlsx(cabecera: Sequence[str], filas: Iterable[Sequence[Any]], titulo: str) -> bytes:
    return libro_xlsx([HojaDeLibro(titulo, cabecera, filas)])


def _pdf(cabecera: Sequence[str], filas: Iterable[Sequence[Any]], titulo: str, *, subtitulo: str = "",
         resumen: Optional[dict] = None, filtros: Optional[dict] = None, **regional) -> bytes:
    """El PDF tabular común (primeras filas y nota con el resto; para todo, XLSX o CSV)."""
    # import tardío: app.services.report_pdf_service carga reportlab.lib, que no se carga al arrancar
    from app.services.report_pdf_service import generate_report_pdf
    datos = [dict(zip(cabecera, f)) for f in filas]  # noqa: B905
    return generate_report_pdf(title=titulo, metric_label=subtitulo or titulo, data=datos, summary=resumen,
                               filters=filtros, **regional)


def a_bytes(formato: str, cabecera: Sequence[str], filas: Iterable[Sequence[Any]], *, titulo: str = "Datos",
            **pdf) -> bytes:
    """El contenido del fichero, sin cabeceras HTTP (lo usan las entregas programadas y los adjuntos)."""
    formato = _formato(formato, FORMATOS_TODOS)
    filas = list(filas)
    if formato == "csv":
        return _csv(cabecera, filas)
    if formato == "xlsx":
        return _xlsx(cabecera, filas, titulo)
    return _pdf(cabecera, filas, titulo, **pdf)


def filas_de_dicts(columnas: Sequence[str], filas: Iterable[dict]) -> list[list]:
    """Filas en forma de diccionario → listas en el orden de `columnas`."""
    return [[f.get(c) for c in columnas] for f in filas]


def _formato(formato: Optional[str], admitidos: tuple[str, ...]) -> str:
    formato = (formato or "csv").lower()
    if formato not in admitidos:
        raise error(400, "formato_no_soportado",
                    detail=f"Formato no soportado: {formato!r}. Admitidos: {', '.join(admitidos)}",
                    formato=formato, opciones=", ".join(admitidos))
    return formato


def exportar(formato: str, *, nombre: str, cabecera: Sequence[str], filas: Iterable[Sequence[Any]],
             titulo: Optional[str] = None, cabeceras: Optional[dict] = None, **pdf) -> Descarga:
    """La descarga en CSV, XLSX o PDF. `nombre` va sin extensión: la pone esta función."""
    formato = _formato(formato, FORMATOS_TODOS)
    contenido = a_bytes(formato, cabecera, filas, titulo=titulo or nombre, **pdf)
    return Descarga(contenido=contenido, media_type=_TIPO_MIME[formato],
                    cabeceras={"Content-Disposition": f"attachment; filename={nombre}.{formato}",
                               **(cabeceras or {})})


def respuesta_tabular(formato: str, *, nombre: str, cabecera: Sequence[str],
                      filas: Iterable[Sequence[Any]]) -> Descarga:
    """Pantallas de exportación de tablas: solo CSV o XLSX (un PDF aquí es 400, como siempre)."""
    _formato(formato, FORMATOS)
    return exportar(formato, nombre=nombre, cabecera=cabecera, filas=filas)


# ── Paneles con gráficos (XLSX con gráficos y PPTX) ──────────────────────────────────────────

@dataclass(frozen=True)
class SerieDePanel:
    """Una serie del panel: un valor por categoría.

    `grafico`: `barras` (columnas), `barras_h` (barras horizontales) o `linea`. `agregado`: cómo
    se cierra la fila TOTAL del libro (`suma` o `media`; los porcentajes se promedian).
    """
    nombre: str
    valores: Sequence[Any]
    grafico: str = "barras"
    agregado: str = "suma"
    titulo: str = ""


@dataclass(frozen=True)
class Panel:
    """Lo que se exporta de un panel: indicadores sueltos y series por categoría (p. ej. meses)."""
    titulo: str
    subtitulo: str = ""
    indicadores: Sequence[tuple[str, Any]] = ()
    titulo_indicadores: str = "KPI"
    categoria: str = "Mes"
    categorias: Sequence[str] = ()
    series: Sequence[SerieDePanel] = ()
    hoja_de_datos: str = "Datos"
    #: 30-11-2026 (F5b): rótulos fijos del libro, en el idioma de quien descarga (los pone quien describe el panel).
    hoja_de_resumen: str = "Resumen"
    rotulo_valor: str = "Valor"
    rotulo_total: str = "TOTAL"


def _valor_de_serie(serie: SerieDePanel, i: int) -> Any:
    return _valor_para_hoja(serie.valores[i]) if i < len(serie.valores) else None


def _cabecera_xlsx(hoja, fila: int) -> None:
    # import tardío: openpyxl.styles no se carga al arrancar
    from openpyxl.styles import Font, PatternFill
    for celda in hoja[fila]:
        celda.fill = PatternFill(start_color="1565C0", end_color="1565C0", fill_type="solid")
        celda.font = Font(color="FFFFFF", bold=True)


def _hoja_de_resumen_xlsx(libro, panel: Panel) -> None:
    """Título, subtítulo y la tabla de indicadores."""
    # import tardío: openpyxl.styles no se carga al arrancar
    from openpyxl.styles import Font
    # import tardío: openpyxl.worksheet.table no se carga al arrancar
    from openpyxl.worksheet.table import Table, TableStyleInfo
    resumen = libro.active
    resumen.title = _nombre_de_hoja(panel.hoja_de_resumen)
    resumen["A1"] = neutralizar_formula(panel.titulo)
    resumen["A1"].font = Font(bold=True, size=14)
    resumen["A2"] = neutralizar_formula(panel.subtitulo)
    resumen["A2"].font = Font(italic=True, size=10)
    resumen.append([])
    resumen.append(fila_segura([panel.titulo_indicadores, panel.rotulo_valor]))
    _cabecera_xlsx(resumen, 4)
    for etiqueta, valor in panel.indicadores:
        resumen.append(fila_segura([etiqueta, _valor_para_hoja(valor)]))
    if panel.indicadores:
        tabla = Table(displayName="TablaKPIs", ref=f"A4:B{4 + len(panel.indicadores)}")
        tabla.tableStyleInfo = TableStyleInfo(name="TableStyleMedium9", showRowStripes=True)
        resumen.add_table(tabla)
    resumen.column_dimensions["A"].width = 35
    resumen.column_dimensions["B"].width = 20


def _totales_xlsx(datos, panel: Panel, n: int) -> None:
    """Totales como FÓRMULAS (propias, no texto del usuario): quien edite una fila ve el total actualizarse.
    Los porcentajes se promedian: sumarlos no significa nada."""
    # import tardío: openpyxl.styles no se carga al arrancar
    from openpyxl.styles import Font
    # import tardío: openpyxl.utils no se carga al arrancar
    from openpyxl.utils import get_column_letter
    total = n + 2
    datos.cell(row=total, column=1, value=neutralizar_formula(panel.rotulo_total)).font = Font(bold=True)
    for j, serie in enumerate(panel.series, start=2):
        col = get_column_letter(j)
        funcion = "AVERAGE" if serie.agregado == "media" else "SUM"
        datos[f"{col}{total}"] = f"={funcion}({col}2:{col}{n + 1})"


def _grafico_xlsx(serie: SerieDePanel):
    # import tardío: openpyxl.chart no se carga al arrancar
    from openpyxl.chart import BarChart, LineChart
    if serie.grafico == "linea":
        return LineChart()
    grafico = BarChart()
    grafico.type = "bar" if serie.grafico == "barras_h" else "col"
    return grafico


def _graficos_xlsx(datos, panel: Panel, n: int) -> None:
    """Un gráfico por serie, a la derecha de la tabla."""
    # import tardío: openpyxl.chart no se carga al arrancar
    from openpyxl.chart import Reference
    # import tardío: openpyxl.utils no se carga al arrancar
    from openpyxl.utils import get_column_letter
    categorias = Reference(datos, min_col=1, min_row=2, max_row=n + 1)
    columna_de_graficos = get_column_letter(len(panel.series) + 3)
    for k, serie in enumerate(panel.series):
        grafico = _grafico_xlsx(serie)
        grafico.title = serie.titulo or serie.nombre
        grafico.x_axis.title = panel.categoria
        grafico.add_data(Reference(datos, min_col=k + 2, min_row=1, max_row=n + 1), titles_from_data=True)
        grafico.set_categories(categorias)
        datos.add_chart(grafico, f"{columna_de_graficos}{2 + 18 * k}")


def _hoja_de_datos_xlsx(libro, panel: Panel) -> None:
    """Las series por categoría, con fila de totales, tabla y gráficos."""
    # import tardío: openpyxl.utils no se carga al arrancar
    from openpyxl.utils import get_column_letter
    # import tardío: openpyxl.worksheet.table no se carga al arrancar
    from openpyxl.worksheet.table import Table, TableStyleInfo
    datos = libro.create_sheet(_nombre_de_hoja(panel.hoja_de_datos))
    datos.append(fila_segura([panel.categoria, *[s.nombre for s in panel.series]]))
    _cabecera_xlsx(datos, 1)
    n = len(panel.categorias)
    for i, categoria in enumerate(panel.categorias):
        datos.append(fila_segura([categoria, *[_valor_de_serie(s, i) for s in panel.series]]))
    ultima = get_column_letter(len(panel.series) + 1)
    if n and panel.series:
        _totales_xlsx(datos, panel, n)
        tabla = Table(displayName="TablaDatos", ref=f"A1:{ultima}{n + 1}")
        tabla.tableStyleInfo = TableStyleInfo(name="TableStyleMedium2", showRowStripes=True)
        datos.add_table(tabla)
        _graficos_xlsx(datos, panel, n)
    for j in range(1, len(panel.series) + 2):
        datos.column_dimensions[get_column_letter(j)].width = 18


def _xlsx_panel(panel: Panel) -> bytes:
    try:
        from openpyxl import Workbook
    except ImportError as exc:
        raise error(500, "dependencia_no_instalada", detail=f"openpyxl no instalado: {exc}",
                    paquete="openpyxl") from exc
    libro = Workbook()
    _hoja_de_resumen_xlsx(libro, panel)
    _hoja_de_datos_xlsx(libro, panel)
    buffer = io.BytesIO()
    libro.save(buffer)
    return buffer.getvalue()


def _pptx_panel(panel: Panel) -> bytes:
    try:
        from pptx import Presentation
        from pptx.chart.data import ChartData
        from pptx.dml.color import RGBColor
        from pptx.enum.chart import XL_CHART_TYPE
        from pptx.util import Inches, Pt
    except ImportError as exc:
        raise error(500, "dependencia_no_instalada", detail=f"python-pptx no instalado: {exc}",
                    paquete="python-pptx") from exc

    prs = Presentation()
    prs.slide_width = Inches(13.33)
    prs.slide_height = Inches(7.5)
    en_blanco = prs.slide_layouts[6]

    portada = prs.slides.add_slide(prs.slide_layouts[0])
    portada.shapes.title.text = panel.titulo
    portada.placeholders[1].text = panel.subtitulo

    def _titulo(diapositiva, texto: str, tamano: int) -> None:
        caja = diapositiva.shapes.add_textbox(Inches(0.5), Inches(0.2), Inches(12), Inches(0.8))
        caja.text_frame.text = texto
        caja.text_frame.paragraphs[0].runs[0].font.size = Pt(tamano)
        caja.text_frame.paragraphs[0].runs[0].font.bold = True

    if panel.indicadores:
        diapositiva = prs.slides.add_slide(en_blanco)
        _titulo(diapositiva, panel.titulo_indicadores, 28)
        for i, (etiqueta, valor) in enumerate(panel.indicadores):
            fila, columna = divmod(i, 4)
            caja = diapositiva.shapes.add_textbox(Inches(0.5 + 3.1 * columna), Inches(1.8 + 2.2 * fila),
                                                  Inches(2.8), Inches(1.8))
            marco = caja.text_frame
            marco.word_wrap = True
            marco.paragraphs[0].text = "" if valor is None else str(valor)
            if marco.paragraphs[0].runs:
                fuente = marco.paragraphs[0].runs[0].font
                fuente.size, fuente.bold = Pt(24), True
                fuente.color.rgb = RGBColor(0x15, 0x65, 0xC0)
            marco.add_paragraph().text = str(etiqueta)

    tipos = {"barras": XL_CHART_TYPE.COLUMN_CLUSTERED, "barras_h": XL_CHART_TYPE.BAR_CLUSTERED,
             "linea": XL_CHART_TYPE.LINE}
    categorias = list(panel.categorias)
    for serie in panel.series:
        valores = [_valor_para_hoja(v) for v in list(serie.valores)[:len(categorias)]]
        if not valores or all(v is None for v in valores):
            continue
        diapositiva = prs.slides.add_slide(en_blanco)
        _titulo(diapositiva, serie.titulo or serie.nombre, 22)
        datos = ChartData()
        datos.categories = categorias[:len(valores)]
        datos.add_series(serie.nombre, valores)
        grafico = diapositiva.shapes.add_chart(tipos.get(serie.grafico, XL_CHART_TYPE.COLUMN_CLUSTERED),
                                               Inches(0.5), Inches(1.0), Inches(12.0), Inches(5.8), datos).chart
        grafico.has_title = True
        grafico.chart_title.text_frame.text = serie.nombre

    buffer = io.BytesIO()
    prs.save(buffer)
    return buffer.getvalue()


def exportar_panel(formato: str, *, nombre: str, panel: Panel, cabeceras: Optional[dict] = None) -> Descarga:
    """Un panel con gráficos en XLSX o PPTX. `nombre` va sin extensión: la pone esta función."""
    formato = _formato(formato, FORMATOS_PANEL)
    contenido = _xlsx_panel(panel) if formato == "xlsx" else _pptx_panel(panel)
    return Descarga(contenido=contenido, media_type=_TIPO_MIME[formato],
                    cabeceras={"Content-Disposition": f"attachment; filename={nombre}.{formato}",
                               **(cabeceras or {})})


def auditar_exportacion(db, usuario, origen: str, formato: str, filas: int, *, objeto: Optional[str] = None,
                        extra: Optional[dict] = None, confirmar: bool = False) -> None:
    """Evento `exportar.<origen>` en el registro de auditoría encadenado (sin filas ni datos personales).

    `confirmar=True` (01-12-2026): la llamada desde un endpoint cierra aquí la transacción (la capa API no
    hace `commit`; `tests/test_sin_commits_en_la_api.py`)."""
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    audit_log(db, usuario, "EXPORT", "exportaciones", objeto, origen,
              metadata={"evento": f"exportar.{origen}", "formato": formato, "filas": int(filas), **(extra or {})})
    if confirmar:
        db.commit()
