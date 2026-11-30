"""report_pdf.py — reexportación fina de `report_pdf_service` (D-22, 30-11-2026).

El PDF tabular común vive ahora en `report_pdf_service.py`, junto a los informes de BI. Este módulo
solo conserva los nombres antiguos para quien aún los importe; el código nuevo importa de
`app.services.report_pdf_service`.
"""
from app.services.report_pdf_service import (  # noqa: F401
    _MAX_CARACTERES_POR_CELDA,
    _MAX_FILAS,
    _bloque_de_filtros,
    _bloque_de_kpis,
    _bloque_de_tabla,
    _estilos_de_informe,
    generate_report_pdf,
)
