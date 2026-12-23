"""Las 133 series de las alertas como métricas del registro (F5 del motor analítico, 29-11-2026).

Docs: docs/MOTOR_ANALITICO.md §14. Registra `serie_<clave>` para cada métrica de alerta del
catálogo único (`app/data/analitica/metricas_series.yaml`). El cálculo es el MISMO resolutor
que usan las alertas (`bi_smart_alerts.metrics.serie_con_meses`): misma cifra en alertas,
motor, BI y Nexus. Devuelve una fila por mes (`label` = `AAAA-MM`, `value`) dentro del periodo.

Son series de EMPRESA (no se pueden acotar por proyecto): si quien consulta solo ve sus
proyectos (`project_ids`), no se devuelven filas y se dice por qué, en vez de enseñar el total
de la empresa a quien no puede verlo.
"""
from __future__ import annotations

from datetime import date

from app.services.analitica.catalogo.fichas import PREFIJO_SERIE, metricas_de_alerta

from ._registro import register_metric
from app.services.textos_de_salida import texto


def _handler(clave_alerta: str):
    def metrica(db, d_from: date, d_to: date, top_n: int, project_ids=None, organization_id=None,
                **kwargs) -> tuple[list[dict], dict]:
        if project_ids is not None:
            return [], {"aviso": texto("metricas.serie_de_empresa")}
        # import tardío: los tests sustituyen `serie_con_meses`
        from app.services.bi_smart_alerts.metrics import serie_con_meses
        valores, meses = serie_con_meses(db, clave_alerta, organization_id)
        desde, hasta = d_from.strftime("%Y-%m"), d_to.strftime("%Y-%m")
        filas = [{"label": mes, "value": round(float(v or 0), 4)}
                 for mes, v in zip(meses, valores) if desde <= mes <= hasta]  # noqa: B905
        return filas, {"chart_type": "line", "serie": clave_alerta}
    metrica.__name__ = f"metric_{PREFIJO_SERIE}{clave_alerta}"
    metrica.__doc__ = f"Serie mensual de la alerta `{clave_alerta}`."
    return metrica


for _clave in metricas_de_alerta():
    register_metric(f"{PREFIJO_SERIE}{_clave}")(_handler(_clave))
