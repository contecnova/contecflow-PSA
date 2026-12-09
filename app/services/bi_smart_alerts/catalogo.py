"""Las alertas sobre el catálogo único de métricas (F5 del motor analítico, 29-11-2026).

Docs: docs/MOTOR_ANALITICO.md §14. Cada métrica de alerta es la métrica de serie
`serie_<clave>` del catálogo de la empresa (`analitica_metricas`). Por eso:

- una métrica que la empresa RETIRA en el catálogo deja de poder usarse en reglas nuevas y
  sus reglas dejan de evaluarse (antes las alertas no sabían nada del gobierno);
- una métrica con capacidad extra (datos salariales) solo la elige quien la tiene;
- las reglas aceptan la clave con o sin prefijo y guardan la clave sin prefijo (la de siempre).
"""
from __future__ import annotations
from app.db.buscar_texto import empieza_por
import logging

from typing import Optional

from sqlalchemy.orm import Session

from app.services.analitica.catalogo.fichas import PREFIJO_SERIE, capacidad_de, clave_de_alerta


def normalizar(clave: str) -> str:
    return clave_de_alerta(str(clave or "").strip())


def retiradas(db: Session, organization_id: Optional[str]) -> set[str]:
    """Claves de alerta (sin prefijo) cuya métrica de serie está retirada en el catálogo de la empresa."""
    if not organization_id:
        return set()
    from app.models.analitica import AnaliticaMetrica
    filas = db.query(AnaliticaMetrica.clave).filter(
        AnaliticaMetrica.organization_id == organization_id, AnaliticaMetrica.estado == "retirada",
        empieza_por(AnaliticaMetrica.clave, PREFIJO_SERIE)).all()
    return {normalizar(c) for (c,) in filas}


def visible_para(clave: str, caps: Optional[set]) -> bool:
    """¿Puede elegir esta métrica quien tiene `caps`? (None = sin comprobar: el motor de evaluación)."""
    necesaria = capacidad_de(f"{PREFIJO_SERIE}{normalizar(clave)}")
    return caps is None or not necesaria or necesaria in caps


# ── Alertas sobre métricas DECLARATIVAS del catálogo (24-11-2026, cierre de F5; docs §15.3) ──
#
# El motor de alertas corre sin persona. Para evaluar una métrica declarativa (p. ej.
# `horas_imputadas`) por el camino gobernado usa la identidad de sistema de la empresa
# (`analitica/gobierno/sistema.py`, proceso `alertas`): alcance de la empresa, solo métricas
# CERTIFICADAS y sin datos salariales ni personales; cada evaluación queda en
# `analitica_preguntas` (canal `alertas`, `user_id` NULL) con su evento encadenado y su recibo.

#: Meses de la serie de una declarativa (los mismos 24 que las series de alerta).
MESES_DE_SERIE = 24


def declarativas_de_alerta(db: Session, organization_id: Optional[str]) -> dict[str, dict]:
    """Métricas declarativas CERTIFICADAS de la empresa que la identidad de sistema puede ejecutar
    (sin capacidad extra): clave → {etiqueta_i18n}. Son las que se pueden elegir en una regla."""
    if db is None or not organization_id:
        return {}
    from app.models.analitica import AnaliticaMetrica
    from app.services.analitica.ajustes import cargar
    from app.services.analitica.gobierno.sistema import CAPACIDADES_DE_SISTEMA
    filas = db.query(AnaliticaMetrica).filter(
        AnaliticaMetrica.organization_id == organization_id, AnaliticaMetrica.tipo == "declarativa",
        AnaliticaMetrica.estado == "certificada").all()
    salida = {}
    for m in filas:
        capacidad = getattr(m, "capacidad_requerida", None)
        if capacidad and capacidad not in CAPACIDADES_DE_SISTEMA:
            continue
        salida[m.clave] = {"etiqueta_i18n": cargar(getattr(m, "etiqueta_i18n", None), {}) or {}}
    return salida


def es_declarativa(db: Session, organization_id: Optional[str], clave: str) -> bool:
    if db is None or not organization_id or not clave:
        return False
    from app.models.analitica import AnaliticaMetrica
    return db.query(AnaliticaMetrica.id).filter(
        AnaliticaMetrica.organization_id == organization_id, AnaliticaMetrica.clave == clave,
        AnaliticaMetrica.tipo == "declarativa").first() is not None


def _meses(hoy, n: int) -> list[str]:
    anio, mes = hoy.year, hoy.month
    salida = []
    for _ in range(n):
        salida.append(f"{anio:04d}-{mes:02d}")
        anio, mes = (anio - 1, 12) if mes == 1 else (anio, mes - 1)
    return list(reversed(salida))


def serie_declarativa(db: Session, organization_id: Optional[str], clave: str, hoy=None) -> list[float]:
    """Serie mensual (24 meses, ceros donde no hay dato) de una métrica declarativa, por el camino
    gobernado con la identidad de sistema. Si el motor no la sirve (borrador, retirada, capacidad),
    serie vacía: la regla no dispara y el motivo queda en `analitica_preguntas` como rechazo/log."""
    from app.core import timeutil
    from app.services.analitica import servicio
    from app.services.analitica.gobierno.sistema import identidad_de_sistema
    from app.services.analitica.metricas.modelo import MetricQuery, TimeWindow
    hoy = hoy or timeutil.today()  # zona de la peticion, no la del servidor
    meses = _meses(hoy, MESES_DE_SERIE)
    consulta = MetricQuery(metric=clave, dimensions=[], limit=0,
                           time=TimeWindow(start=f"{meses[0]}-01", end=hoy.isoformat(), granularity="month"))
    try:
        r = servicio.consultar_metrica(db, identidad_de_sistema(organization_id, "alertas"), clave, consulta,
                                       canal="alertas", pregunta=f"alerta: {clave}", presentar=False)
    except Exception:  # noqa: BLE001  una métrica no servida no tumba la evaluación del resto
        import logging
        logging.getLogger(__name__).info("alertas: %s no servida por el catálogo", clave, exc_info=True)
        try:
            db.rollback()
        except Exception:  # noqa: BLE001
            logging.getLogger(__name__).debug("serie_declarativa: excepcion ignorada", exc_info=True)
        return []
    por_mes: dict[str, float] = {}
    for fila in r.get("filas") or []:
        if not fila:
            continue
        try:
            por_mes[str(fila[0])[:7]] = float(fila[-1] or 0)
        except (TypeError, ValueError):
            continue
    return [por_mes.get(m, 0.0) for m in meses]
