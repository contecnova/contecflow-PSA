"""Exportación de paneles de BI (Excel con gráficos y PowerPoint): fachada del exportador único.

F5 del motor analítico (D4, 30-11-2026; docs/MOTOR_ANALITICO.md §14.3). El fichero lo hace
`app.services.analitica.salida.exportar.exportar_panel` (XLSX con hoja de resumen, hoja de datos
con totales por fórmula y un gráfico por serie; PPTX con portada, indicadores y una diapositiva
por serie), con la neutralización de fórmulas del exportador único, y cada descarga deja
`exportar.bi_panel` con `auditar_exportacion`. Aquí solo se calculan las cifras del periodo y se
describe el panel. Antes lo hacía `bi_export_service.py`, un segundo exportador con su propio
openpyxl/python-pptx (borrado).

Permisos (30-11-2026): antes bastaba la sesión; el panel lleva ingresos, así que pide
`bi.gestionar` (dirección y PM) y `exportar.usar`.
"""
from __future__ import annotations

from datetime import timezone
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.api.descargas import respuesta_de_descarga
from app.core.constantes import NOMBRE_DEL_PRODUCTO
from app.core.deps import requiere_capacidad
from app.core.periodo import SOLO_MES, Periodo, periodo
from app.core.responses import APIResponse
from app.models.user import User
from app.services.analitica.salida.cifras import cifras_del_periodo  # 02-12-2026: antes aquí (capa API sin base)
from app.services.analitica.salida.exportar import Panel, SerieDePanel, auditar_exportacion, exportar_panel

router = APIRouter(prefix="/bi/export", tags=["BI Export"])

_PERIODO = periodo(dias_por_defecto=180, granularidades=SOLO_MES, serie=False,
                   alias_dias=("period_days",), dias_alias_max=1825)


def _pct(v):
    return round(v * 100, 1) if v is not None else None


def _panel(db: Session, org_id: str, p: Periodo, titulo: str, formato: str, user_id: Optional[str] = None) -> Panel:
    """El panel de BI del periodo, descrito para el exportador único.

    30-11-2026 (F5b): todos los rótulos (hojas, indicadores, series, subtítulo, «Valor», «TOTAL») salen en el
    idioma de quien descarga (`idioma_de_salida` con su `user_id`), no en castellano fijo.
    """
    from app.services.formato_regional import (formatear_fecha, formatear_importe, idioma_de_salida,
                                               simbolo_de_moneda)
    from app.services.textos_de_salida import texto
    from datetime import datetime

    idioma = idioma_de_salida(db, user_id=user_id, org_id=org_id)
    simbolo = simbolo_de_moneda(db, org_id)
    d = cifras_del_periodo(db, p)
    medidos = [v for v in d["sla_compliance"] if v is not None]
    # «N/D» y no 0: sin medidas de SLA no hay cumplimiento del 0 %, hay ausencia de dato.
    sla_medio = f"{sum(medidos) / len(medidos) * 100:.1f}%" if medidos else texto("panel_bi.sin_dato", idioma)
    texto_periodo = f"{formatear_fecha(p.fecha_desde, idioma)} – {formatear_fecha(p.fecha_hasta, idioma)}"
    hoy = formatear_fecha(datetime.now(tz=timezone.utc).date(), idioma)
    if formato == "pptx":
        indicadores = [
            (texto("panel_bi.ingresos_totales", idioma), formatear_importe(d["total_revenue_period"], simbolo, idioma=idioma)),
            (texto("panel_bi.proyectos_activos", idioma), str(d["open_projects"])),
            (texto("panel_bi.resolucion_media", idioma), f"{d['avg_resolution_hours']:.1f} h"),
            (texto("panel_bi.sla_promedio_corto", idioma), sla_medio),
        ]
    else:
        indicadores = [
            (texto("panel_bi.ingresos_totales_moneda", idioma, simbolo=simbolo), d["total_revenue_period"]),
            (texto("panel_bi.tickets_gestionados", idioma), sum(d["tickets"])),
            (texto("panel_bi.sla_promedio", idioma), sla_medio),
            (texto("panel_bi.proyectos_activos", idioma), d["open_projects"]),
            (texto("panel_bi.resolucion_media_h", idioma), d["avg_resolution_hours"]),
        ]
    return Panel(
        titulo=titulo,
        subtitulo=texto("panel_bi.subtitulo", idioma, periodo=texto_periodo, hoy=hoy),
        indicadores=indicadores,
        titulo_indicadores=texto("panel_bi.kpis_clave" if formato == "pptx" else "panel_bi.kpi", idioma),
        categoria=texto("panel_bi.mes", idioma),
        categorias=d["labels"],
        hoja_de_datos=texto("panel_bi.hoja_datos", idioma),
        hoja_de_resumen=texto("panel_bi.hoja_resumen", idioma),
        rotulo_valor=texto("panel_bi.valor", idioma),
        rotulo_total=texto("panel_bi.total", idioma),
        series=[
            SerieDePanel(texto("panel_bi.serie_ingresos", idioma, simbolo=simbolo), d["revenue"], "barras", "suma",
                         texto("panel_bi.serie_ingresos_titulo", idioma)),
            SerieDePanel(texto("panel_bi.serie_tickets", idioma), d["tickets"], "barras_h", "suma",
                         texto("panel_bi.serie_tickets_titulo", idioma)),
            SerieDePanel(texto("panel_bi.serie_sla", idioma), [_pct(v) for v in d["sla_compliance"]], "linea", "media",
                         texto("panel_bi.serie_sla_titulo", idioma)),
        ],
    )


def _descargar(formato: str, p: Periodo, title: str, db: Session, current_user: User):
    org_id = str(current_user.organization_id or "global")
    panel = _panel(db, org_id, p, title, formato, user_id=current_user.id)
    # Sin ids a la vista (30-11-2026): el fichero lleva el título del informe y el periodo, no «bi_report».
    from app.services.etiquetas_legibles import nombre_de_fichero
    descarga = exportar_panel(formato, nombre=nombre_de_fichero(title, p.fecha_desde, p.fecha_hasta), panel=panel)
    auditar_exportacion(db, current_user, "bi_panel", formato, len(panel.categorias), objeto="bi_report",
                        extra={"desde": str(p.fecha_desde), "hasta": str(p.fecha_hasta)}, confirmar=True)
    return respuesta_de_descarga(descarga)


@router.get("/excel", summary="Descargar el panel de BI como Excel con gráficos (.xlsx)")
def download_excel(
    # Periodo libre (16-11-2026): `period_days` (7..1825) sigue valiendo. Cifras por mes.
    p: Periodo = Depends(_PERIODO),
    title: str = Query(f"Informe BI {NOMBRE_DEL_PRODUCTO}", max_length=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("bi.gestionar")),
    _exportar: User = Depends(requiere_capacidad("exportar.usar")),
):
    """Hoja de KPIs, hoja de datos mensuales con totales por fórmula y gráficos por serie."""
    return _descargar("xlsx", p, title, db, current_user)


@router.get("/pptx", summary="Descargar el panel de BI como PowerPoint (.pptx)")
def download_pptx(
    p: Periodo = Depends(_PERIODO),
    title: str = Query(f"Informe BI {NOMBRE_DEL_PRODUCTO}", max_length=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(requiere_capacidad("bi.gestionar")),
    _exportar: User = Depends(requiere_capacidad("exportar.usar")),
):
    """Portada, KPIs y una diapositiva con gráfico por serie."""
    return _descargar("pptx", p, title, db, current_user)


@router.get("/formats", summary="Listar formatos de exportación de paneles")
def list_export_formats(current_user: User = Depends(requiere_capacidad("bi.gestionar"))):
    # 12d (01-12-2026): nombre y descripción en el idioma de la petición (antes, castellano fijo).
    from app.services.textos_de_salida import texto
    return APIResponse.ok(data={
        "formats": [
            {"id": "excel", "name": texto("bi_export.formato.excel"), "extension": "xlsx",
             "description": texto("bi_export.formato.excel_desc"),
             "endpoint": "/bi/export/excel"},
            {"id": "pptx", "name": texto("bi_export.formato.pptx"), "extension": "pptx",
             "description": texto("bi_export.formato.pptx_desc"),
             "endpoint": "/bi/export/pptx"},
        ]
    })
