"""Puente a las métricas CALCULADAS: el registro Python existente (`app.services.metrics`).

Docs: docs/MOTOR_ANALITICO.md §4. Para lo que no cabe en una expresión (margen, sobrecarga,
previsión…) la fila de `analitica_metricas` gobierna (estado, propietario, certificación,
versión) y el handler registrado calcula. El `handler` es un id del registro, nunca una
ruta importable: no se puede pedir ejecutar código arbitrario desde el catálogo.

Se ejecuta siempre en la base principal y con el ORM de la sesión (filtro de empresa de
`TenantSession`), con el alcance de quien pregunta (`project_ids`, como hoy los
handlers de BI). Devuelve columnas `etiqueta`/`valor` (forma del registro).
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Optional

from app.core import timeutil
from app.services.analitica.metricas.compilador import fecha_del_limite
from app.services.analitica.metricas.modelo import MetricQuery
from app.services.analitica.sql.politica import Alcance
from app.services.textos_de_salida import texto


def existe(handler: Optional[str]) -> bool:
    if not handler:
        return False
    from app.services.metrics import METRICS_REGISTRY
    return handler in METRICS_REGISTRY


def ejecutar(db, org: str, handler: str, consulta: MetricQuery, alcance: Alcance, filas_max: int,
             hoy: Optional[date] = None, idioma: Optional[str] = None) -> tuple[list[str], list[list], dict]:
    """Filas `etiqueta`/`valor` del handler. PENDIENTE 35 (09-12-2026): los rótulos salen en `idioma`
    (el de quien pregunta o, fuera de una petición, el del destinatario o la empresa); antes, en las
    entregas programadas y los bots, en el de respaldo (castellano)."""
    from app.core.codigos_de_error import error
    from app.services.metrics import METRICS_REGISTRY
    funcion = METRICS_REGISTRY.get(handler or "")
    if funcion is None:
        raise error(422, "analitica_metrica_no_valida", motivo=texto("metrica.calculo_no_registrado", calculo=handler))
    hoy = hoy or timeutil.today()
    inicio = date.fromisoformat(fecha_del_limite(consulta.time.start, "el inicio")[:10]) \
        if consulta.time and consulta.time.start else hoy - timedelta(days=365)
    fin = date.fromisoformat(fecha_del_limite(consulta.time.end, "el fin")[:10]) \
        if consulta.time and consulta.time.end else hoy
    limite = min(int(consulta.limit) if consulta.limit and consulta.limit > 0 else filas_max, filas_max)
    kwargs = {"organization_id": org}
    if not alcance.total:
        kwargs["project_ids"] = list(alcance.proyectos)
    if getattr(funcion, "ventana_exacta", False):
        # 30-11-2026 (F5b): las cifras de los paneles con hora (service desk) reciben el `[desde, hasta)`
        # exacto que pidió la tesela, no solo los días (docs/MOTOR_ANALITICO.md §17.2).
        kwargs["periodo"] = periodo_exacto(consulta, inicio, fin)
    from app.core.idioma_de_la_peticion import en_idioma
    with en_idioma(idioma):
        filas, meta = funcion(db, inicio, fin, limite, **kwargs)
    salida = [[f.get("label"), f.get("value")] for f in (filas or [])][:limite]
    return ["etiqueta", "valor"], salida, dict(meta or {}) | {"desde": inicio.isoformat(), "hasta": fin.isoformat()}


def _instante(valor: str, fin: bool):
    """Un límite de la consulta como instante UTC: con hora, tal cual; fecha sola, su medianoche (fin: la siguiente)."""
    from datetime import datetime, time, timezone
    crudo = fecha_del_limite(valor, "el fin" if fin else "el inicio")
    if len(crudo) <= 10:
        d = date.fromisoformat(crudo)
        return datetime.combine(d + timedelta(days=1) if fin else d, time.min, tzinfo=timezone.utc)
    t = datetime.fromisoformat(crudo.replace("Z", "+00:00"))
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def periodo_exacto(consulta: MetricQuery, inicio: date, fin: date):
    """El `Periodo` `[desde, hasta)` de la consulta (sin límites, los días `inicio`..`fin` incluidos)."""
    from datetime import datetime, time, timezone
    from app.core.periodo import Periodo
    ventana = consulta.time
    desde = _instante(ventana.start, False) if ventana and ventana.start else         datetime.combine(inicio, time.min, tzinfo=timezone.utc)
    hasta = _instante(ventana.end, True) if ventana and ventana.end else         datetime.combine(fin + timedelta(days=1), time.min, tzinfo=timezone.utc)
    return Periodo(desde=desde, hasta=hasta, origen="rango")
