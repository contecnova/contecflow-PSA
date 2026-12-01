"""Cifras de Auditorías que no caben en una expresión, como métricas CALCULADAS del catálogo (F6, 30-11-2026).

Docs: docs/AUDITORIAS.md §15.1 y docs/MOTOR_ANALITICO.md §19. Usan las MISMAS funciones que la pantalla y el panel
del módulo (sin BI duplicado):

- `auditorias_cumplimiento_plan`: `planificacion.cumplimiento_de` (hechas a tiempo / (a tiempo + tarde + vencidas)
  de las auditorías del módulo con fecha prevista en el periodo), una fila con el %;
- `auditorias_nc_repetidas`: `lpa.nc_repetidas_de` (pares ámbito-pregunta que fallan en dos o más auditorías del
  periodo), una fila;
- `auditorias_lpa_por_capa`: `lpa.cobertura_de`, una fila por nivel LPA con su cumplimiento del plan. La etiqueta es
  el NOMBRE del nivel («Nivel 2 · Supervisión»), nunca un id.

Son cifras de EMPRESA: con alcance por proyecto (`project_ids`) no hay filas y se dice por qué, como las demás
calculadas de los paneles. Firma del registro: `(db, d_from, d_to, top_n, **kwargs) -> (filas, meta)`.
"""
from __future__ import annotations

from datetime import date

from ._registro import register_metric

def _aviso_empresa() -> dict:
    """Aviso en el idioma de la petición (30-11-2026: antes castellano fijo)."""
    from app.services.textos_de_salida import texto
    return {"aviso": texto("metricas.cifra_de_empresa")}


def _org(db, kwargs) -> str | None:
    """La empresa la pasa siempre el puente del catálogo (`analitica/metricas/calculadas.ejecutar`); sin ella, nada."""
    return kwargs.get("organization_id") or None


def _fila(etiqueta: str, valor) -> list[dict]:
    return [{"label": etiqueta, "value": None if valor is None else round(float(valor), 4)}]


@register_metric("auditorias_cumplimiento_plan")
def metric_auditorias_cumplimiento_plan(db, d_from: date, d_to: date, top_n: int, project_ids=None, **kwargs):
    """% del plan de auditorías hecho a tiempo en el periodo (la cifra de la pestaña Planificación › Cumplimiento)."""
    if project_ids is not None:
        return [], _aviso_empresa()
    from app.services.auditorias.planificacion import cumplimiento_de
    r = cumplimiento_de(db, _org(db, kwargs), d_from, d_to, agrupar="tipo")
    total = r["total"]
    return _fila("cumplimiento_plan", total["cumplimiento"]), {
        "chart_type": "kpi", "unidad": "%", "previstas": total["total"], "a_tiempo": total["a_tiempo"],
        "tarde": total["tarde"], "vencidas": total["vencida"], "pendientes": total["pendiente"]}


@register_metric("auditorias_nc_repetidas")
def metric_auditorias_nc_repetidas(db, d_from: date, d_to: date, top_n: int, project_ids=None, **kwargs):
    """No conformidades repetidas: la misma pregunta fallada en dos o más auditorías del mismo ámbito."""
    if project_ids is not None:
        return [], _aviso_empresa()
    from app.services.auditorias.lpa import nc_repetidas_de
    return _fila("nc_repetidas", nc_repetidas_de(db, _org(db, kwargs), d_from, d_to)), {"chart_type": "kpi"}


@register_metric("auditorias_lpa_por_capa")
def metric_auditorias_lpa_por_capa(db, d_from: date, d_to: date, top_n: int, project_ids=None, **kwargs):
    """Cumplimiento del plan LPA por capa (nivel): una fila por nivel con su nombre."""
    if project_ids is not None:
        return [], _aviso_empresa()
    from app.services.auditorias.lpa import cobertura_de
    r = cobertura_de(db, _org(db, kwargs), d_from, d_to)
    filas = []
    for n in r["niveles"][: max(1, int(top_n or 50))]:
        nombres = n.get("nombres") or {}
        nombre = nombres.get("es") or nombres.get("en") or nombres.get("zh") or ""
        etiqueta = f"{n['nivel']} · {nombre}" if nombre else str(n["nivel"])
        filas.append({"label": etiqueta, "value": n.get("cumplimiento"), "nok_repetidos": n.get("nok_repetidos"),
                      "pct_nok": n.get("pct_nok")})
    return filas, {"chart_type": "bar", "unidad": "%"}
