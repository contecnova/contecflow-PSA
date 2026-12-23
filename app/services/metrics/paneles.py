"""Cifras de las teselas de los paneles como métricas del catálogo único (30-11-2026, F5b).

Docs: docs/MOTOR_ANALITICO.md §17.2. Las teselas de DashKit que aún no tenían equivalente en el
catálogo (finanzas, MTTR, SLA con la base del panel, equipo) y los KPI que la narrativa había perdido
(margen medio) se calculan aquí con el MISMO código que el panel o la ficha de siempre:

- finanzas: `profitability_service` + `margen_en_bloque` (lo que suma `GET /profitability/summary`)
  y `billing_reports_service.query_invoices` (facturas enviadas o vencidas, como el panel);
- service desk: `get_itil_metrics_payload` (el payload de «Métricas» del service desk) sobre el mismo
  `[desde, hasta)` que pide la tesela (`ventana_exacta`, ver `analitica/metricas/calculadas.py`);
- equipo: ausencias de hoy y pendientes y objetivos OKR activos.

Así la tesela, BI, «Preguntar a los datos» y Nexus dan la misma cifra. Todas son de EMPRESA: si
quien consulta solo ve sus proyectos (`project_ids`), no se devuelven filas y se dice por qué (igual
que las series de las alertas), en vez de enseñar el total de la empresa a quien no puede verlo.

Firma del registro: `(db, d_from, d_to, top_n, **kwargs) -> (filas, meta)`; cada una devuelve UNA fila
(`label`, `value`), salvo que se diga otra cosa. Las fechas `d_from`/`d_to` son días incluidos.
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from typing import Optional

from app.core.dinero import a_float
from app.core import timeutil

from ._registro import register_metric
from app.core.periodo import Periodo
from app.models.billing_reports import Invoice
from app.models.okrs import Objective
from app.models.project import Project, ProjectStatus
from app.models.resources import Absence, AbsenceStatus
from app.services.billing_reports_service.facturas import query_invoices
from app.services.dashboard_service import con_cache_del_panel
from app.services.evm_service import precargar
from app.services.textos_de_salida import texto
from sqlalchemy import func

def _aviso_empresa() -> dict:
    """Aviso en el idioma de la petición (30-11-2026: antes castellano fijo)."""
    return {"aviso": texto("metricas.cifra_de_empresa")}


def _fila(etiqueta: str, valor) -> list[dict]:
    return [{"label": etiqueta, "value": round(float(valor or 0), 4)}]


def ventana_exacta(funcion):
    """Marca un handler que recibe `periodo` (`app.core.periodo.Periodo`) con el `[desde, hasta)` pedido."""
    funcion.ventana_exacta = True
    return funcion


def periodo_de_dias(d_from: date, d_to: date):
    """`Periodo` UTC de días incluidos (cuando la consulta no trae hora)."""
    desde = datetime.combine(d_from, time.min, tzinfo=timezone.utc)
    hasta = datetime.combine(d_to + timedelta(days=1), time.min, tzinfo=timezone.utc)
    return Periodo(desde=desde, hasta=hasta, origen="rango")


# ── Finanzas (lo que suma el panel de finanzas) ───────────────────────────────

def _rentabilidad(db, d_from: date, d_to: date) -> tuple[float, float]:
    """Ingresos y costes de la cartera en el periodo: el cálculo de `GET /profitability/summary`.

    PENDIENTE 125 (22-12-2026): ~48 consultas y 0,6-0,9 s en la demo de 10 años, y las tres teselas (ingresos,
    costes, margen) lo repetían. Va por la caché del panel (`con_cache_del_panel`): sin escribir en la base, se
    reutiliza hasta que cambie una tabla que el cálculo leyó, y las tres teselas comparten la entrada.
    """
    org = (getattr(db, "info", None) or {}).get("organization_id")
    ingresos, costes = con_cache_del_panel("panel.rentabilidad_cartera", db, org,
                                           lambda: list(_rentabilidad_en_vivo(db, d_from, d_to)),
                                           desde=d_from.isoformat(), hasta=d_to.isoformat())
    return a_float(ingresos), a_float(costes)


def _rentabilidad_en_vivo(db, d_from: date, d_to: date) -> tuple[float, float]:
    from app.services import profitability_service
    # import tardío: los tests sustituyen `margen_en_bloque`
    from app.services.margen_de_proyectos import margen_en_bloque
    proyectos = profitability_service.get_summary_projects(db, None)
    cifras = margen_en_bloque(db, proyectos, d_from, d_to)
    pre = precargar(db, proyectos)  # 14-12-2026: sin consultas por proyecto, como `/profitability/summary`
    filas = [profitability_service.calc_project_profitability(p, db, desde=d_from, hasta=d_to, cifras=cifras[p.id],
                                                             precarga=pre)
             for p in proyectos]
    return (sum(float(r["billing_revenue"] or 0) for r in filas), sum(float(r["total_cost"] or 0) for r in filas))


@register_metric("panel_ingresos")
def metric_panel_ingresos(db, d_from: date, d_to: date, top_n: int, project_ids=None, **kwargs):
    """Ingresos de la cartera en el periodo (tesela «Ingresos» del panel de finanzas)."""
    if project_ids is not None:
        return [], _aviso_empresa()
    ingresos, _ = _rentabilidad(db, d_from, d_to)
    return _fila("ingresos", ingresos), {"chart_type": "kpi"}


@register_metric("panel_costes")
def metric_panel_costes(db, d_from: date, d_to: date, top_n: int, project_ids=None, **kwargs):
    """Costes de la cartera en el periodo (tesela «Costes»)."""
    if project_ids is not None:
        return [], _aviso_empresa()
    _, costes = _rentabilidad(db, d_from, d_to)
    return _fila("costes", costes), {"chart_type": "kpi"}


@register_metric("panel_margen_bruto")
def metric_panel_margen_bruto(db, d_from: date, d_to: date, top_n: int, project_ids=None, **kwargs):
    """Ingresos menos costes de la cartera en el periodo (tesela «Margen bruto»)."""
    if project_ids is not None:
        return [], _aviso_empresa()
    ingresos, costes = _rentabilidad(db, d_from, d_to)
    return _fila("margen_bruto", ingresos - costes), {"chart_type": "kpi"}


@register_metric("margen_medio_proyectos")
def metric_margen_medio_proyectos(db, d_from: date, d_to: date, top_n: int, project_ids=None, **kwargs):
    """Media del % de margen de los proyectos activos con ingresos (el «margen medio» de la narrativa).

    El cálculo único de margen (`margen_en_bloque`), sin periodo, como el antiguo resumen de KPI.
    Con alcance por proyecto, solo los proyectos que se ven.
    """
    # import tardío: los tests sustituyen `margen_en_bloque`
    from app.services.margen_de_proyectos import margen_en_bloque
    q = db.query(Project).filter(Project.status == ProjectStatus.active)
    if project_ids is not None:
        if not project_ids:
            return _fila("margen_medio_pct", 0), {"chart_type": "kpi"}
        q = q.filter(Project.id.in_(list(project_ids)))
    margenes = [float(c["margin_pct"]) for c in margen_en_bloque(db, q.all()).values()
                if c["revenue"] > 0 and c["margin_pct"] is not None]
    media = round(sum(margenes) / len(margenes), 1) if margenes else 0.0
    return _fila("margen_medio_pct", media), {"chart_type": "kpi", "proyectos": len(margenes)}


@register_metric("panel_facturas_pendientes")
def metric_panel_facturas_pendientes(db, d_from: date, d_to: date, top_n: int, project_ids=None, **kwargs):
    """Importe de las facturas enviadas o vencidas (por cobrar), foto de hoy: no depende del periodo."""
    if project_ids is not None:
        return [], _aviso_empresa()
    q, _ = query_invoices(db)
    pendientes = q.filter(Invoice.status.in_(("sent", "overdue"))).all()
    importe = sum(float(f.total or 0) - float(f.importe_cobrado or 0) for f in pendientes)
    return _fila("facturas_pendientes", importe), {"chart_type": "kpi", "facturas": len(pendientes)}


# ── Service desk (el payload de «Métricas» del service desk) ──────────────────

def _itil(db, d_from: date, d_to: date, periodo) -> dict:
    # import tardío: los tests sustituyen `get_itil_metrics_payload`
    from app.services.service_desk.analytics_service import get_itil_metrics_payload
    return get_itil_metrics_payload(db, periodo or periodo_de_dias(d_from, d_to), None)


@register_metric("panel_mttr_minutos")
@ventana_exacta
def metric_panel_mttr_minutos(db, d_from: date, d_to: date, top_n: int, project_ids=None, periodo=None, **kwargs):
    """Tiempo medio de resolución en minutos de los tickets creados en el periodo (tesela «MTTR»)."""
    if project_ids is not None:
        return [], _aviso_empresa()
    return _fila("mttr_minutos", _itil(db, d_from, d_to, periodo).get("mttr_minutes")), {"chart_type": "kpi"}


@register_metric("panel_sla_cumplimiento")
@ventana_exacta
def metric_panel_sla_cumplimiento(db, d_from: date, d_to: date, top_n: int, project_ids=None, periodo=None,
                                  **kwargs):
    """% de tickets RESUELTOS del periodo con el SLA de resolución cumplido (la base del panel).

    Distinta de `porcentaje_sla_incumplido`, cuya base son todos los tickets y que cuenta también el SLA de
    respuesta. Sin tickets resueltos, el panel dice 100 %: aquí también.
    """
    if project_ids is not None:
        return [], _aviso_empresa()
    return _fila("sla_cumplimiento_pct", _itil(db, d_from, d_to, periodo).get("sla_compliance_pct")), {"chart_type": "kpi"}


@register_metric("panel_sla_brechas")
@ventana_exacta
def metric_panel_sla_brechas(db, d_from: date, d_to: date, top_n: int, project_ids=None, periodo=None, **kwargs):
    """Tickets creados en el periodo con el SLA de resolución incumplido (tesela «Brechas de SLA»)."""
    if project_ids is not None:
        return [], _aviso_empresa()
    volumen = _itil(db, d_from, d_to, periodo).get("volume") or {}
    return _fila("sla_brechas", volumen.get("breached_sla")), {"chart_type": "kpi"}


# ── Equipo ─────────────────────────────────────────────────────────────────────

@register_metric("equipo_ausencias_hoy")
def metric_equipo_ausencias_hoy(db, d_from: date, d_to: date, top_n: int, project_ids=None,
                                hoy: Optional[date] = None, **kwargs):
    """Personas con una ausencia aprobada que incluye hoy (foto de hoy). Solo el número: nunca quién."""
    if project_ids is not None:
        return [], _aviso_empresa()
    dia = hoy or timeutil.today()
    n = (db.query(func.count(Absence.id))
         .filter(Absence.status == AbsenceStatus.approved, Absence.is_active.isnot(False),
                 Absence.start_date <= dia, Absence.end_date >= dia).scalar()) or 0
    return _fila("ausencias_hoy", n), {"chart_type": "kpi"}


@register_metric("equipo_ausencias_pendientes")
def metric_equipo_ausencias_pendientes(db, d_from: date, d_to: date, top_n: int, project_ids=None, **kwargs):
    """Solicitudes de ausencia pendientes de aprobar (foto de hoy)."""
    if project_ids is not None:
        return [], _aviso_empresa()
    n = (db.query(func.count(Absence.id))
         .filter(Absence.status == AbsenceStatus.pending, Absence.is_active.isnot(False)).scalar()) or 0
    return _fila("ausencias_pendientes", n), {"chart_type": "kpi"}


@register_metric("equipo_objetivos_okr")
def metric_equipo_objetivos_okr(db, d_from: date, d_to: date, top_n: int, project_ids=None, **kwargs):
    """Objetivos OKR sin borrar, foto de hoy (tesela «OKR» del panel de equipo, que cuenta todos los vigentes)."""
    q = db.query(func.count(Objective.id)).filter(Objective.is_active.is_(True))
    if project_ids is not None:
        q = q.filter(Objective.project_id.in_(list(project_ids) or ["-"]))
    return _fila("objetivos_okr", q.scalar() or 0), {"chart_type": "kpi"}
