"""report_pdf_service.py — Generación de PDFs BI con datos OLAP.

Tipos de informe:
  executive_summary  — KPIs top-level + narrativa IA
  utilization        — utilización por usuario
  pipeline           — funnel de pipeline comercial
  portfolio          — salud del portfolio de proyectos
  custom             — métrica de la pantalla de Informes (PDF tabular común, `generate_report_pdf`)

Punto de entrada:
  build_report_pdf(report, db) -> bytes

18-11-2026 (auditoria de textos fijos): el informe sale en el idioma de la
empresa (o el `idioma` que se pida), con textos de `textos_de_salida`, el
nombre de la empresa (`OrgBranding`) y la hora en su zona horaria con su
etiqueta (antes `datetime.now()` del servidor con «UTC» al lado). `styles`
lleva `_idioma` y `_cuando` a todos los ayudantes.
"""
from __future__ import annotations

import io
import logging
from typing import Any, Dict, List, Optional
from app.core.constantes import NOMBRE_DEL_PRODUCTO
from app.services.formato_regional import IDIOMA_DE_RESPALDO
from app.services.textos_de_salida import texto
from app.core.codigos_de_error import ErrorConCodigo

logger = logging.getLogger(__name__)

# ── ReportLab palette ─────────────────────────────────────────────────────────
try:
    from reportlab.lib import colors as _rl_colors
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER, TA_LEFT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import cm
    from reportlab.platypus import (
        SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
        HRFlowable,
    )
    _REPORTLAB = True
except ImportError:
    _REPORTLAB = False
    logger.warning("reportlab not installed — PDF generation will return placeholder bytes")

# Auditoria 2026-08 (hallazgo 32). Estos nueve colores eran una CUARTA paleta
# divergente del repo, ademas de las tres que la auditoria ya habia contado — y
# este generador produce los informes programados que se envian POR CORREO al
# cliente final, asi que salian con los colores de la plataforma aunque el
# cliente tuviera marca propia.
#
# Los tres que llevan marca —acento, fondo de cabecera y el texto sobre ese
# fondo— vienen ahora de la marca de la organizacion y viajan dentro del
# diccionario `styles`, que TODOS los ayudantes reciben ya: asi no hace falta
# pasar la paleta por catorce firmas.
#
# Los neutros y los de ESTADO se quedan aqui, y por dos razones distintas: los
# grises de este documento difieren en un pelo de los de la paleta compartida
# (`#1e293b` frente a `#1a1a2e`) y unificarlos cambiaria el aspecto de un
# documento que se manda al cliente; y `SUCCESS`, `WARNING` y `DANGER` son
# estado, no marca — un aviso pintado con el color de marca deja de leerse como
# aviso.
#
# Barrido 2026-11: los valores viven ahora en `_pdf_marca` (PALETA_DE_INFORME y
# los colores de estado), con los mismos hex; aqui solo quedan los nombres.
from app.services._pdf_marca import (
    COLOR_DE_AVISO, COLOR_DE_EXITO, COLOR_DE_PAPEL, COLOR_DE_PELIGRO, PALETA_DE_INFORME, PALETA_POR_DEFECTO,
    logotipo_de_cabecera,
)
import json
import re
from app.core.codigos_de_error import error
from app.core.idioma_de_la_peticion import en_idioma
from app.services._pdf_marca import marca_de_organizacion
from app.services.analitica.catalogo.fichas import etiquetas_i18n
from app.services.analytics_service import parse_date_range
from app.services.formato_regional import ahora_local, formatear_fecha
from app.services.textos_de_salida import nombre_de_marca
from app.services.traduccion.idiomas import normalizar

ACCENT    = PALETA_DE_INFORME.acento
SUCCESS   = COLOR_DE_EXITO
WARNING   = COLOR_DE_AVISO
DANGER    = COLOR_DE_PELIGRO
TEXT_MAIN = PALETA_DE_INFORME.texto_principal
TEXT_GREY = PALETA_DE_INFORME.texto_secundario
ROW_ALT   = PALETA_DE_INFORME.fila_alterna
ROW_EVEN  = COLOR_DE_PAPEL


def _rl(hex_color: str):
    return _rl_colors.HexColor(hex_color)


# ── PDF tabular común (D-22, 30-11-2026: antes `report_pdf.py`) ─────────────────────────────
#
# `generate_report_pdf` es el PDF de una tabla con la marca de la empresa: lo usan el exportador único
# (`analitica/salida/exportar.py`) y el tipo `custom` de `build_report_pdf`. `report_pdf.py` queda como
# reexportación fina de estos nombres. La paleta viene de `_pdf_marca` (ningún color en duro aquí).

# Cuantas filas de datos entran en el PDF. El resto se resume en una nota al
# pie: un informe de 50.000 filas no es un PDF, es un CSV.
_MAX_FILAS = 100

# Cuantos caracteres cabe un valor de celda antes de recortarlo. Sin el tope,
# un campo de texto largo descuadra el ancho de columna y parte la tabla.
_MAX_CARACTERES_POR_CELDA = 40

# Cuantos KPI caben por fila del bloque de resumen.
_KPI_POR_FILA = 3


def _estilos_de_informe(paleta):
    """Los estilos de parrafo del informe, todos en un sitio."""
    styles = getSampleStyleSheet()
    principal = paleta.color("texto_principal")
    secundario = paleta.color("texto_secundario")
    return {
        "marca": ParagraphStyle(
            "Brand", parent=styles["Normal"], fontSize=14,
            fontName="Helvetica-Bold", textColor=paleta.color("acento"), spaceAfter=2,
        ),
        "titulo": ParagraphStyle(
            "NexusTitle", parent=styles["Title"], fontSize=22,
            fontName="Helvetica-Bold", textColor=principal, spaceAfter=4, leading=28,
        ),
        "subtitulo": ParagraphStyle(
            "NexusSubtitle", parent=styles["Normal"], fontSize=11,
            fontName="Helvetica", textColor=secundario, spaceAfter=2,
        ),
        "seccion": ParagraphStyle(
            "NexusSection", parent=styles["Heading2"], fontSize=13,
            fontName="Helvetica-Bold", textColor=principal,
            spaceBefore=16, spaceAfter=8, borderPad=4,
        ),
        "cuerpo": ParagraphStyle(
            "NexusBody", parent=styles["Normal"], fontSize=10,
            fontName="Helvetica", textColor=principal, spaceAfter=4, leading=15,
        ),
        "pequeno": ParagraphStyle(
            "NexusSmall", parent=styles["Normal"], fontSize=8,
            fontName="Helvetica", textColor=secundario,
        ),
        "cabecera_de_tabla": ParagraphStyle(
            "TH", parent=styles["Normal"], fontSize=9,
            fontName="Helvetica-Bold",
            textColor=paleta.color("texto_sobre_cabecera"), alignment=TA_LEFT,
        ),
        "celda": ParagraphStyle(
            "TD", parent=styles["Normal"], fontSize=8,
            fontName="Helvetica", textColor=principal,
        ),
        "pie": ParagraphStyle(
            "Footer", parent=styles["Normal"], fontSize=7,
            textColor=secundario, alignment=TA_CENTER,
        ),
    }


def _cabecera(title: str, metric_label: str, generated_by: str, est: dict, paleta) -> list:
    # PENDIENTE 96: el logotipo subido de la empresa delante (`paleta.logotipo`), si lo hay.
    return logotipo_de_cabecera(paleta) + [
        Paragraph(est.get("_marca", NOMBRE_DEL_PRODUCTO), est["marca"]),
        Paragraph(title, est["titulo"]),
        Paragraph(metric_label, est["subtitulo"]),
        Paragraph(
            f"{texto('pdf.generado_el', est.get('_idioma'), cuando=est.get('_cuando', ''))} · {generated_by}",
            est["pequeno"],
        ),
        HRFlowable(width="100%", thickness=1, color=paleta.color("acento"), spaceAfter=16),
    ]


def _bloque_de_filtros(filters: Optional[Dict], est: dict) -> list:
    """La linea de filtros aplicados, si hay alguno reconocido.

    Solo se muestran los tres que el informe conoce: un filtro que no este aqui
    no aparece en el PDF aunque se haya aplicado, y eso es deliberado — el
    listado es para el lector, no un volcado del payload.
    """
    if not filters:
        return []
    partes = []
    idioma = est.get("_idioma")
    for clave, etiqueta in (("date_from", "pdf.desde"), ("date_to", "pdf.hasta"),
                            ("project", "pdf.proyecto")):
        if filters.get(clave):
            partes.append(f"{texto(etiqueta, idioma)}: {filters[clave]}")
    if not partes:
        return []
    return [
        Paragraph(texto("pdf.filtros", idioma) + ": " + " · ".join(partes), est["pequeno"]),
        Spacer(1, 8),
    ]


def _bloque_de_kpis(summary: Optional[Dict], est: dict, paleta) -> list:
    """El resumen en rejilla de tres columnas.

    La ultima fila se rellena con celdas vacias para que la rejilla no quede
    descuadrada cuando el numero de KPI no es multiplo de tres.
    """
    if not summary:
        return []

    filas = []
    fila = []
    for clave, valor in summary.items():
        etiqueta = clave.replace("_", " ").title()
        valor_txt = f"{valor:,.2f}" if isinstance(valor, float) else str(valor)
        fila.append(Paragraph(f"<b>{etiqueta}</b><br/>{valor_txt}", est["cuerpo"]))
        if len(fila) == _KPI_POR_FILA:
            filas.append(fila)
            fila = []
    if fila:
        while len(fila) < _KPI_POR_FILA:
            fila.append(Paragraph("", est["cuerpo"]))
        filas.append(fila)

    if not filas:
        return []

    separador = paleta.color("linea_separadora")
    tabla = Table(filas, colWidths=["33%", "33%", "34%"])
    tabla.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 0.5, separador),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, separador),
        ("BACKGROUND", (0, 0), (-1, -1), paleta.color("fila_alterna")),
        ("PADDING", (0, 0), (-1, -1), 10),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    return [Paragraph(texto("pdf.resumen", est.get("_idioma")), est["seccion"]), tabla, Spacer(1, 16)]


def _celda(valor, est: dict) -> Paragraph:
    """Una celda de datos, con el valor recortado si no cabe."""
    valor_txt = str(valor) if valor is not None else "—"
    if len(valor_txt) > _MAX_CARACTERES_POR_CELDA:
        valor_txt = valor_txt[:_MAX_CARACTERES_POR_CELDA - 3] + "..."
    return Paragraph(valor_txt, est["celda"])


def _bloque_de_tabla(data: List[Dict[str, Any]], est: dict, paleta) -> list:
    """La tabla de datos, con las columnas repartidas a lo ancho de la pagina."""
    if not data:
        return []

    headers = list(data[0].keys())
    etiquetas = [h.replace("_", " ").title() for h in headers]
    ancho_de_columna = (A4[0] - 4 * cm) / len(headers)

    filas = [[
        Paragraph(f"<b>{h}</b>", est["cabecera_de_tabla"]) for h in etiquetas
    ]]
    for fila in data[:_MAX_FILAS]:
        filas.append([_celda(fila.get(h, ""), est) for h in headers])

    tabla = Table(filas, colWidths=[ancho_de_columna] * len(headers), repeatRows=1)
    tabla.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), paleta.color("fondo_de_cabecera")),
        ("TEXTCOLOR", (0, 0), (-1, 0), paleta.color("texto_sobre_cabecera")),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 9),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1),
         [colors.white, paleta.color("fila_alterna")]),
        ("BOX", (0, 0), (-1, -1), 0.5, paleta.color("borde_de_tabla")),
        ("INNERGRID", (0, 0), (-1, -1), 0.25, paleta.color("linea_separadora")),
        ("PADDING", (0, 0), (-1, -1), 6),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, 0), 8),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 8),
    ]))

    salida = [Paragraph(texto("pdf.datos", est.get("_idioma")), est["seccion"]), tabla]
    if len(data) > _MAX_FILAS:
        # La nota no es cosmetica: sin ella el lector creeria que el informe
        # esta completo y tomaria decisiones sobre 100 de 50.000 registros.
        salida += [
            Spacer(1, 8),
            Paragraph(
                texto("pdf.primeras_filas", est.get("_idioma"), n=_MAX_FILAS, total=len(data)),
                est["pequeno"],
            ),
        ]
    return salida


def _pie(est: dict, paleta) -> list:
    return [
        Spacer(1, 20),
        HRFlowable(width="100%", thickness=0.5, color=paleta.color("linea_separadora")),
        Paragraph(
            texto("pdf.pie_informe", est.get("_idioma"), marca=est.get("_marca", NOMBRE_DEL_PRODUCTO), anio=_ahora_local().strftime('%Y')),
            est["pie"],
        ),
    ]


def generate_report_pdf(
    title: str,
    metric_label: str,
    data: List[Dict[str, Any]],
    summary: Optional[Dict] = None,
    filters: Optional[Dict] = None,
    generated_by: str = NOMBRE_DEL_PRODUCTO,
    paleta=None,
    idioma: Optional[str] = None,
    marca: Optional[str] = None,
    generado_el: Optional[str] = None,
) -> bytes:
    """
    Genera un PDF de informe y devuelve los bytes.

    `idioma`, `marca` y `generado_el` los resuelve quien llama (tiene el `db`).
    """
    # Igual que en la factura: la resuelve el llamador, que tiene el `db`.
    paleta = paleta or PALETA_POR_DEFECTO
    est = _estilos_de_informe(paleta)
    est["_idioma"] = idioma or IDIOMA_DE_RESPALDO
    est["_marca"] = marca or NOMBRE_DEL_PRODUCTO
    est["_cuando"] = generado_el or formatear_fecha(_ahora_local(), est["_idioma"], con_hora=True)

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=2 * cm, rightMargin=2 * cm,
        topMargin=2 * cm, bottomMargin=2 * cm,
    )

    elements = (
        _cabecera(title, metric_label, generated_by, est, paleta)
        + _bloque_de_filtros(filters, est)
        + _bloque_de_kpis(summary, est, paleta)
        + _bloque_de_tabla(data, est, paleta)
        + _pie(est, paleta)
    )

    doc.build(elements)
    buffer.seek(0)
    return buffer.read()


def _ahora_local():
    """La hora en la zona por defecto de la empresa (ronda 2 auditoria
    2026-11-22: antes `datetime.now()`, la hora del servidor y sin zona)."""
    return ahora_local()


# ── Data fetchers ─────────────────────────────────────────────────────────────

def _sin_datos_olap(que: str, exc: Exception):
    """Ronda 2 auditoria 2026-11-22: si OLAP falla, el PDF no sale vacio como si
    no hubiera datos: error 503 con codigo (el informe programado queda en
    error y se reintenta). «Sin datos» (lista vacia) sigue siendo un PDF valido."""
    logger.warning("%s data fetch failed: %s", que, exc)
    raise error(503, "informe_bi_sin_datos", que=que) from exc


def _fetch_executive_data(org_id: Optional[str]) -> dict:
    try:
        from app.services.olap.query_engine import get_kpi_summary
        return get_kpi_summary(org_id)
    except Exception as exc:
        logger.debug("_fetch_executive_data: excepcion ignorada", exc_info=True)
        _sin_datos_olap("executive", exc)


def _fetch_utilization_data(org_id: Optional[str]) -> list:
    try:
        from app.services.olap.query_engine import get_utilization_by_user
        return get_utilization_by_user(org_id)
    except Exception as exc:
        logger.debug("_fetch_utilization_data: excepcion ignorada", exc_info=True)
        _sin_datos_olap("utilization", exc)


def _fetch_pipeline_data(org_id: Optional[str]) -> list:
    try:
        from app.services.olap.query_engine import get_pipeline_funnel
        return get_pipeline_funnel(org_id)
    except Exception as exc:
        logger.debug("_fetch_pipeline_data: excepcion ignorada", exc_info=True)
        _sin_datos_olap("pipeline", exc)


def _fetch_portfolio_data(org_id: Optional[str]) -> list:
    try:
        from app.services.olap.query_engine import get_portfolio_health
        return get_portfolio_health(org_id)
    except Exception as exc:
        logger.debug("_fetch_portfolio_data: excepcion ignorada", exc_info=True)
        _sin_datos_olap("portfolio", exc)


def _fetch_narrative(org_id: Optional[str], lang: Optional[str] = None) -> str:
    try:
        from app.services.bi_storytelling import generate_narrative
        result = generate_narrative(org_id=org_id, lang=lang)
        return result.get("narrative", "")
    except Exception as exc:
        logger.warning("narrative fetch failed: %s", exc)
        return ""


# ── PDF builders ──────────────────────────────────────────────────────────────

def _make_doc(buffer) -> "SimpleDocTemplate":
    return SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=1.8 * cm, rightMargin=1.8 * cm,
        topMargin=2 * cm, bottomMargin=2 * cm,
    )


def _t(styles: dict, clave: str, **params) -> str:
    """`texto(clave)` en el idioma del informe (`styles["_idioma"]`)."""
    return texto(clave, styles.get("_idioma"), **params)


def _make_styles(paleta=None):
    """Los estilos del informe.

    Las tres claves con guion bajo son los colores de marca de la organizacion;
    van aqui porque `styles` ya llega a todos los ayudantes.
    """

    p = paleta or PALETA_POR_DEFECTO
    styles = getSampleStyleSheet()
    return {
        "_acento": _rl(p.acento),
        "_cabecera_fondo": _rl(p.fondo_de_cabecera),
        "_cabecera_texto": _rl(p.texto_sobre_cabecera),
        "title": ParagraphStyle(
            "RPTitle", parent=styles["Title"],
            fontSize=20, fontName="Helvetica-Bold",
            textColor=_rl(TEXT_MAIN), spaceAfter=4, leading=26,
        ),
        "subtitle": ParagraphStyle(
            "RPSub", parent=styles["Normal"],
            fontSize=10, textColor=_rl(TEXT_GREY), spaceAfter=2,
        ),
        "section": ParagraphStyle(
            "RPSection", parent=styles["Normal"],
            fontSize=12, fontName="Helvetica-Bold",
            textColor=_rl(p.acento), spaceBefore=16, spaceAfter=6,
        ),
        "body": ParagraphStyle(
            "RPBody", parent=styles["Normal"],
            fontSize=9, textColor=_rl(TEXT_MAIN), leading=14,
        ),
        "narrative": ParagraphStyle(
            "RPNarrative", parent=styles["Normal"],
            fontSize=9, textColor=_rl(TEXT_MAIN), leading=15,
            leftIndent=8, rightIndent=8,
        ),
        "caption": ParagraphStyle(
            "RPCaption", parent=styles["Normal"],
            fontSize=8, textColor=_rl(TEXT_GREY),
        ),
    }


def _header_block(title: str, subtitle: str, styles: dict) -> list:
    if styles.get("_cuando"):
        now_str = styles["_cuando"]
    else:
        now_str = formatear_fecha(ahora_local(), styles.get("_idioma"), con_hora=True)   # con zona (ronda 2)
    return [
        Paragraph(title, styles["title"]),
        Paragraph(f"{subtitle} · {_t(styles, 'pdf.generado', cuando=now_str)}", styles["subtitle"]),
        HRFlowable(width="100%", thickness=1.5, color=styles["_acento"],
                   spaceAfter=12),
    ]


def _kpi_table(kpis: dict, styles: dict, simbolo: Optional[str] = None) -> list:
    # import tardío: los tests sustituyen `simbolo_de_moneda`
    from app.services.formato_regional import formatear_importe, simbolo_de_moneda
    simbolo = simbolo or simbolo_de_moneda()

    def _fmt(v, suffix=""):
        if v is None:
            return "—"
        if isinstance(v, float):
            return f"{v:,.1f}{suffix}"
        return f"{v}{suffix}"

    def k(clave):
        return _t(styles, f"informe.kpi.{clave}")

    rows = [
        [_t(styles, "informe.kpi"), _t(styles, "informe.valor")],
        [k("active_projects"), _fmt(kpis.get("active_projects"))],
        [k("hours_mtd"), _fmt(kpis.get("hours_mtd"), "h")],
        [k("cost_mtd"), formatear_importe(kpis.get('cost_mtd') or 0, simbolo)],
        [k("billability_pct"), _fmt(kpis.get("billability_pct"), "%")],
        [k("pipeline_weighted"), formatear_importe(kpis.get('pipeline_weighted') or 0, simbolo)],
        [k("open_opps"), _fmt(kpis.get("open_opps"))],
        [k("won_revenue"), formatear_importe(kpis.get('won_revenue') or 0, simbolo)],
        [k("avg_margin_pct"), _fmt(kpis.get("avg_margin_pct"), "%")],
        [k("high_risk_projects"), _fmt(kpis.get("high_risk_projects"))],
    ]
    tbl = Table(rows, colWidths=[9 * cm, 6 * cm])
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), styles["_cabecera_fondo"]),
        ("TEXTCOLOR", (0, 0), (-1, 0), styles["_cabecera_texto"]),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 9),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [_rl(ROW_EVEN), _rl(ROW_ALT)]),
        ("FONTSIZE", (0, 1), (-1, -1), 9),
        ("TEXTCOLOR", (0, 1), (0, -1), _rl(TEXT_GREY)),
        ("TEXTCOLOR", (1, 1), (1, -1), _rl(TEXT_MAIN)),
        ("FONTNAME", (1, 1), (1, -1), "Helvetica-Bold"),
        ("GRID", (0, 0), (-1, -1), 0.4, _rl_colors.lightgrey),
        ("ROWPADDING", (0, 0), (-1, -1), 5),
    ]))
    return [Paragraph(_t(styles, "informe.kpis_del_periodo"), styles["section"]), tbl]


def _utilization_table(rows_data: list, styles: dict) -> list:
    if not rows_data:
        return [Paragraph(_t(styles, "informe.sin_utilizacion"), styles["body"])]

    header = [_t(styles, f"informe.col.{c}") for c in ("usuario", "departamento", "horas", "capacidad",
                                                        "utilizacion")]
    rows = [header]
    for r in rows_data[:30]:
        util = r.get("utilization_pct") or 0
        rows.append([
            r.get("full_name", "—"),
            r.get("department") or "—",
            f"{r.get('logged_hours', 0):.1f}h",
            f"{r.get('monthly_capacity', 0):.1f}h",
            f"{util:.1f}%",
        ])

    col_w = [5 * cm, 3.5 * cm, 2.5 * cm, 2.5 * cm, 2.5 * cm]
    tbl = Table(rows, colWidths=col_w)
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), styles["_cabecera_fondo"]),
        ("TEXTCOLOR", (0, 0), (-1, 0), styles["_cabecera_texto"]),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [_rl(ROW_EVEN), _rl(ROW_ALT)]),
        ("GRID", (0, 0), (-1, -1), 0.4, _rl_colors.lightgrey),
        ("ROWPADDING", (0, 0), (-1, -1), 4),
        ("ALIGN", (2, 0), (-1, -1), "CENTER"),
    ]))
    return [Paragraph(_t(styles, "informe.utilizacion"), styles["section"]), tbl]


def _pipeline_table(rows_data: list, styles: dict, simbolo: Optional[str] = None) -> list:
    # import tardío: los tests sustituyen `simbolo_de_moneda`
    from app.services.formato_regional import formatear_importe, simbolo_de_moneda
    simbolo = simbolo or simbolo_de_moneda()
    if not rows_data:
        return [Paragraph(_t(styles, "informe.sin_pipeline"), styles["body"])]

    header = [_t(styles, f"informe.col.{c}") for c in ("etapa", "oportunidades", "revenue_esperado",
                                                        "revenue_ponderado", "prob_media", "dias_medios")]
    rows = [header]
    for r in rows_data:
        rows.append([
            r.get("stage", "—").capitalize(),
            str(r.get("count", 0)),
            formatear_importe(r.get('total_revenue') or 0, simbolo),
            formatear_importe(r.get('weighted_revenue') or 0, simbolo),
            f"{r.get('avg_probability', 0):.1f}%",
            str(r.get("avg_days") or "—"),
        ])

    col_w = [2.8 * cm, 2.5 * cm, 3.2 * cm, 3.2 * cm, 2.2 * cm, 2.1 * cm]
    tbl = Table(rows, colWidths=col_w)
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), styles["_cabecera_fondo"]),
        ("TEXTCOLOR", (0, 0), (-1, 0), styles["_cabecera_texto"]),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [_rl(ROW_EVEN), _rl(ROW_ALT)]),
        ("GRID", (0, 0), (-1, -1), 0.4, _rl_colors.lightgrey),
        ("ROWPADDING", (0, 0), (-1, -1), 4),
        ("ALIGN", (1, 0), (-1, -1), "CENTER"),
    ]))
    return [Paragraph(_t(styles, "informe.pipeline"), styles["section"]), tbl]


def _portfolio_table(rows_data: list, styles: dict) -> list:
    if not rows_data:
        return [Paragraph(_t(styles, "informe.sin_portfolio"), styles["body"])]

    header = [_t(styles, f"informe.col.{c}") for c in ("proyecto", "estado", "margen", "completado", "riesgo")]
    rows = [header]
    for r in rows_data[:20]:
        rows.append([
            f"{r.get('code', '')} {r.get('name', '—')}"[:40],
            (r.get("status") or "—").capitalize(),
            f"{r.get('margin_pct', 0):.1f}%",
            f"{r.get('completion_pct', 0):.1f}%",
            (r.get("risk_level") or "—").capitalize(),
        ])

    col_w = [6.5 * cm, 2.5 * cm, 2.2 * cm, 2.8 * cm, 2 * cm]
    tbl = Table(rows, colWidths=col_w)

    style_cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), styles["_cabecera_fondo"]),
        ("TEXTCOLOR", (0, 0), (-1, 0), styles["_cabecera_texto"]),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [_rl(ROW_EVEN), _rl(ROW_ALT)]),
        ("GRID", (0, 0), (-1, -1), 0.4, _rl_colors.lightgrey),
        ("ROWPADDING", (0, 0), (-1, -1), 4),
        ("ALIGN", (1, 0), (-1, -1), "CENTER"),
    ]
    # Color margin_pct column
    for i, r in enumerate(rows_data[:20], start=1):
        pct = r.get("margin_pct", 0) or 0
        color = SUCCESS if pct >= 25 else (WARNING if pct >= 10 else DANGER)
        style_cmds.append(("TEXTCOLOR", (2, i), (2, i), _rl(color)))
        style_cmds.append(("FONTNAME", (2, i), (2, i), "Helvetica-Bold"))

    tbl.setStyle(TableStyle(style_cmds))
    return [Paragraph(_t(styles, "informe.portfolio"), styles["section"]), tbl]


def _narrative_block(narrative_text: str, styles: dict) -> list:
    if not narrative_text:
        return []
    # Strip markdown bold markers for plain PDF text
    clean = re.sub(r"\*\*(.+?)\*\*", r"\1", narrative_text)
    clean = re.sub(r"\*(.+?)\*", r"\1", clean)
    paragraphs = [p.strip() for p in clean.split("\n\n") if p.strip()]
    elements = [Paragraph(_t(styles, "informe.resumen_ia"), styles["section"])]
    for p in paragraphs:
        elements.append(Paragraph(p.replace("\n", "<br/>"), styles["narrative"]))
        elements.append(Spacer(1, 4))
    return elements


# ── Main entry point ──────────────────────────────────────────────────────────

def datos_de_la_metrica(report, db, org_id, idioma: Optional[str] = None) -> tuple:
    """(filas, resumen, filtros) de la métrica del informe, como en /analytics/query.

    El periodo sale de `filters_json` (`date_from`, `date_to`) o, sin él, el
    mismo por defecto que la pantalla; `top_n`, el mismo también (20).
    Las claves del resumen son sus etiquetas en `idioma` (castellano si no).
    """
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.metrics import METRICS_REGISTRY
    try:
        filtros = json.loads(getattr(report, "filters_json", "{}") or "{}")
    except ValueError:
        filtros = {}
    manejador = METRICS_REGISTRY.get(report.metric or "")
    if manejador is None:
        raise ErrorConCodigo("metrica_no_encontrada", detail=f"Métrica desconocida: {report.metric}", metrica=report.metric)
    d_from, d_to = parse_date_range(filtros.get("date_from"), filtros.get("date_to"))
    # PENDIENTE 35: los rótulos de las filas, en el idioma del PDF (antes, fuera de una petición, castellano).
    with en_idioma(idioma):
        resultado = manejador(db=db, d_from=d_from, d_to=d_to, top_n=int(filtros.get("top_n") or 20),
                              project_id=filtros.get("project_id"), department=filtros.get("department"),
                              project_ids=None, user_id=None, client_id=filtros.get("client_id"),
                              group_by=filtros.get("group_by"), organization_id=org_id)
    filas = resultado[0] if isinstance(resultado, tuple) else resultado
    # PENDIENTE 7b: sin las filas de personas fuera de la analítica (como la respuesta de /analytics/query).
    from app.services import rgpd_tratamiento as rt
    filas = rt.quitar_personas(db, org_id, rt.ANALITICA, filas or [], "informe-pdf/" + (report.metric or ""),
                               id_de=lambda f: f.get("user_id") or f.get("usuario_id") if isinstance(f, dict) else None,
                               unidad="filas")
    valores = [f.get("value") for f in filas if isinstance(f.get("value"), (int, float))]
    resumen = {texto("pdf.periodo", idioma): f"{d_from} — {d_to}", texto("pdf.filas", idioma): len(filas)}
    if valores:
        resumen[texto("pdf.total", idioma)] = round(sum(valores), 2)
    return filas, resumen, {**filtros, "date_from": str(d_from), "date_to": str(d_to)}


def nombre_de_la_metrica(metrica: Optional[str], idioma: Optional[str]) -> str:
    """El nombre de negocio de la métrica en `idioma` (PENDIENTE 35: antes, el id técnico con mayúsculas,
    «Hours By Project»). Sin ficha en el catálogo, el texto genérico del informe a medida."""
    etiquetas = etiquetas_i18n(metrica or "")
    return (etiquetas.get(normalizar(idioma) or "") or etiquetas.get(IDIOMA_DE_RESPALDO)
            or texto("informe.tipo.custom", idioma))


def build_report_pdf(report, db, org_id: Optional[str] = None, idioma: Optional[str] = None) -> bytes:
    """Generate a BI PDF for the given ScheduledReport row.

    The 'custom' type uses the common tabular PDF (generate_report_pdf). 18-11-2026: `idioma` (por defecto, el de la
    empresa), nombre de la empresa y hora en su zona.
    """
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.cmdb_software.riesgo.informes import historia_pdf
    if not _REPORTLAB:
        # Never hand back a corrupt 1-byte "PDF"; fail loudly so the caller
        # surfaces a real error instead of delivering an unreadable file.
        raise RuntimeError(
            "PDF generation requires the 'reportlab' package, which is not installed."
        )

    report_type = getattr(report, "report_type", None) or "custom"
    include_narrative = getattr(report, "include_narrative", False)

    # La marca del tenant. `org_id` ya estaba en la firma —se usaba solo para
    # traer los datos— asi que no hace falta cambiarla. Auditoria 2026-08, #32.
    marca = marca_de_organizacion(db, org_id, base=PALETA_POR_DEFECTO)

    buffer = io.BytesIO()
    doc = _make_doc(buffer)
    styles = _make_styles(marca.paleta)
    # import tardío: los tests sustituyen `idioma_de_salida`
    from app.services.formato_regional import idioma_de_salida, sello_de_hora, simbolo_de_moneda
    simbolo = simbolo_de_moneda(db, org_id)
    idioma = idioma_de_salida(db, org_id=org_id, preferido=idioma)
    cuando = sello_de_hora(db, org_id, idioma)
    nombre_marca = nombre_de_marca(db, org_id)
    styles["_idioma"], styles["_cuando"] = idioma, cuando
    story = []

    # ── Header ────────────────────────────────────────────────────────────────
    clave_tipo = (f"informe.tipo.{report_type}" if report_type in (
        "executive_summary", "utilization", "pipeline", "portfolio", "custom", "cyber_risk", "vuln_management")
        else "informe.tipo.otro")
    subtitle = texto(clave_tipo, idioma)
    story += logotipo_de_cabecera(marca.paleta) + _header_block(report.name, subtitle, styles)   # PENDIENTE 96

    # ── Narrative (optional, any report type) ─────────────────────────────────
    if include_narrative:
        narrative = _fetch_narrative(org_id, idioma)
        story += _narrative_block(narrative, styles)
        story.append(Spacer(1, 8))

    # ── Content by type ───────────────────────────────────────────────────────
    if report_type == "executive_summary":
        kpis = _fetch_executive_data(org_id)
        story += _kpi_table(kpis, styles, simbolo)
        story.append(Spacer(1, 12))
        pipeline_data = _fetch_pipeline_data(org_id)
        story += _pipeline_table(pipeline_data, styles, simbolo)

    elif report_type == "utilization":
        util_data = _fetch_utilization_data(org_id)
        story += _utilization_table(util_data, styles)

    elif report_type == "pipeline":
        pipeline_data = _fetch_pipeline_data(org_id)
        story += _pipeline_table(pipeline_data, styles, simbolo)

    elif report_type == "portfolio":
        portfolio_data = _fetch_portfolio_data(org_id)
        story += _portfolio_table(portfolio_data, styles)

    elif report_type in ("cyber_risk", "vuln_management"):
        # 22-11-2026: índice de riesgo y gestión de vulnerabilidades (CMDB de software, §11).
        story += historia_pdf(report, db, org_id, styles)

    else:
        # Una métrica de la pantalla de Informes. Revisión 2026-11: se llamaba
        # al generador con `data=[]` y el PDF salía siempre vacío; ahora la
        # métrica se calcula con el mismo registro que usa la pantalla.
        filas, resumen, filtros = datos_de_la_metrica(report, db, org_id, idioma)
        return generate_report_pdf(
            paleta=marca.paleta,
            idioma=idioma,
            marca=nombre_marca,
            generado_el=cuando,
            title=report.name,
            metric_label=nombre_de_la_metrica(report.metric, idioma),
            data=filas,
            summary=resumen,
            filters=filtros,
        )

    # ── Footer ────────────────────────────────────────────────────────────────
    story.append(Spacer(1, 20))
    story.append(HRFlowable(width="100%", thickness=0.5, color=_rl(_rl_colors.lightgrey.hexval())))
    story.append(Paragraph(
        texto("pdf.pie_automatico", idioma, marca=nombre_marca, cuando=cuando),
        styles["caption"],
    ))

    doc.build(story)
    return buffer.getvalue()
