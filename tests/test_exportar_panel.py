"""Paneles con gráficos en el exportador único (D4, 30-11-2026).

`bi_export_service.py` (Excel/PPTX de paneles con su propio openpyxl/python-pptx) se borró: el
formato lo da `salida/exportar.exportar_panel` y `/bi/export/*` es una fachada fina.
"""
import io
from pathlib import Path

import pytest

from app.core.errores import ErrorDeDominio
from app.services.analitica.salida.exportar import FORMATOS_PANEL, Panel, SerieDePanel, exportar_panel

RAIZ = Path(__file__).resolve().parents[1]


def _panel(titulo="Panel"):
    return Panel(
        titulo=titulo, subtitulo="enero – febrero",
        indicadores=[("Ingresos", 1500.0), ("Nota", "=HYPERLINK(1)")],
        categorias=["01/2026", "02/2026"],
        series=[SerieDePanel("Ingresos", [1000.0, 500.0]),
                SerieDePanel("SLA (%)", [None, 50.0], "linea", "media")],
        hoja_de_datos="Datos Mensuales",
    )


def test_xlsx_con_resumen_datos_totales_y_graficos():
    import openpyxl

    d = exportar_panel("xlsx", nombre="bi_report", panel=_panel("=cmd|' /C calc'!A0"))
    assert d.nombre_de_fichero == "bi_report.xlsx"
    libro = openpyxl.load_workbook(io.BytesIO(d.contenido))
    assert libro.sheetnames == ["Resumen", "Datos Mensuales"]
    resumen = libro["Resumen"]
    assert resumen["A1"].value.startswith("'=")            # título neutralizado
    assert resumen["B6"].value == "'=HYPERLINK(1)"          # texto de indicador neutralizado
    assert resumen["B5"].value == 1500.0                    # número como número
    datos = libro["Datos Mensuales"]
    assert datos["B4"].value == "=SUM(B2:B3)" and datos["C4"].value == "=AVERAGE(C2:C3)"
    assert len(datos._charts) == 2                          # un gráfico por serie


def test_pptx_portada_indicadores_y_una_diapositiva_por_serie():
    pytest.importorskip("pptx", reason="falta el paquete opcional python-pptx")
    from pptx import Presentation

    d = exportar_panel("pptx", nombre="bi_report", panel=_panel())
    assert d.media_type.endswith("presentationml.presentation")
    prs = Presentation(io.BytesIO(d.contenido))
    assert len(prs.slides) == 4                             # portada + KPI + 2 series


def test_formato_no_admitido_es_400():
    assert FORMATOS_PANEL == ("xlsx", "pptx")
    with pytest.raises(ErrorDeDominio) as e:
        exportar_panel("csv", nombre="x", panel=_panel())
    assert e.value.status_code == 400


def test_no_queda_un_segundo_exportador_de_paneles():
    assert not (RAIZ / "app/services/bi_export_service.py").exists()
    fachada = (RAIZ / "app/api/v1/endpoints/bi_export.py").read_text(encoding="utf-8")
    assert "exportar_panel" in fachada and "auditar_exportacion" in fachada
    assert "from openpyxl" not in fachada and "import openpyxl" not in fachada and "from pptx" not in fachada


def test_exportar_panel_de_bi_exige_capacidad(client, dev_token):
    from tests.conftest import auth
    assert client.get("/api/v1/bi/export/excel", headers=auth(dev_token)).status_code == 403
