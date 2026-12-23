"""Riesgo de proyecto: UNA puntuación con dos componentes (01-12-2026, DUPLICADOS.md D-32; migración 254).

Antes había dos lecturas independientes del riesgo de un proyecto, cada una con su semáforo:
- reglas de plazo, presupuesto, alcance y recursos (`cab_service/riesgo.compute_risk_score`, 0-100,
  umbrales `RISK_LEVEL_*` de la empresa), guardadas en `project_risk_scores`;
- previsión de desvío de coste y plazo (`ml_trainer.predict_project`: modelo entrenado de la empresa o,
  sin él, la heurística `ai_modules.predict_overrun_ml`), con su escala (`app.core.escalas`).

Ahora un solo servicio las calcula juntas y las guarda juntas (una fila de `project_risk_scores`):
- `estado_actual`: las reglas (lo que pasa hoy) — `level`, `overall_score` y sus componentes;
- `prevision`: el desvío esperado (`prevision_nivel`, probabilidades de coste y plazo, motor);
- `nivel`: el semáforo ÚNICO del proyecto = el peor de los dos (critical > high > medium > low).

Una sola fuente: `vigente(db, proyecto)` (la fila reciente si no ha caducado, `RISK_CACHE_MINUTES`;
si no, recalcula y guarda). La leen la pantalla de riesgo (pestañas de señales y de previsión,
`/risk-scores` y `/predictions/portfolio-risk`), el panel de BI (`bi/ml/overrun`) y Nexus
(`get_project_status`) y la alerta de riesgo de proyecto (`alert_service._check_project_risk`, umbral por
empresa en Ajustes → Alertas, una sola alerta abierta por proyecto en la bandeja común).
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session

from app.models.cab import ProjectRiskScore
from sqlalchemy import func

logger = logging.getLogger(__name__)

#: Orden de gravedad de los niveles (el semáforo único es el mayor de los dos componentes).
ORDEN = ("low", "medium", "high", "critical")


def peor(*niveles: Optional[str]) -> Optional[str]:
    validos = [n for n in niveles if n in ORDEN]
    return max(validos, key=ORDEN.index) if validos else None


def _previsiones(db: Session, proyectos: list) -> dict:
    """``{project_id: componente de previsión o None}``, con una llamada al modelo por empresa."""
    from app.services import ml_trainer
    por_empresa: dict = {}
    for p in proyectos:
        por_empresa.setdefault(p.organization_id, []).append(p.id)
    salida: dict = {}
    for org, ids in por_empresa.items():
        try:
            crudas = ml_trainer.predict_projects(db, ids, org, is_superadmin=True)
        except Exception:  # sin previsión el riesgo sigue teniendo su estado actual
            logger.warning("riesgo de proyecto: sin previsión para %s proyectos", len(ids), exc_info=True)
            crudas = {}
        salida.update({pid: _prevision(crudas.get(pid) or {}) for pid in ids})
    return salida


def _prevision(r: dict) -> Optional[dict]:
    """El componente de previsión (None si el proyecto no tiene datos para preverlo)."""
    if r.get("error") or not r.get("risk_level"):
        return None
    return {
        "nivel": r["risk_level"],
        "coste_prob": r.get("cost_overrun_prob"),
        "plazo_prob": r.get("schedule_overrun_prob"),
        "motor": "heuristica" if r.get("used_heuristic", True) else "modelo",
        "cpi": r.get("cpi"),
        "spi": r.get("spi"),
        "recomendacion": r.get("recommendation"),
    }


def calcular(db: Session, proyecto) -> dict:
    """Calcula los dos componentes y el semáforo único (no guarda)."""
    return calcular_en_bloque(db, [proyecto])[proyecto.id]


def calcular_en_bloque(db: Session, proyectos: list) -> dict:
    """``{project_id: los dos componentes y el semáforo}`` con un número fijo de consultas (no guarda)."""
    # import tardío: ciclo con app.services.cab_service.riesgo
    from app.services.cab_service.riesgo import compute_risk_score, datos_de_riesgo
    if not proyectos:
        return {}
    datos, previsiones = datos_de_riesgo(db, proyectos), _previsiones(db, proyectos)
    return {p.id: _componer(compute_risk_score(db, p, datos), previsiones.get(p.id)) for p in proyectos}


def _componer(actual: dict, prevision: Optional[dict]) -> dict:
    return {
        **actual,
        "estado_actual": {k: actual.get(k) for k in ("overall_score", "level", "schedule_risk", "budget_risk",
                                                      "scope_risk", "resource_risk", "delay_probability_pct",
                                                      "predicted_delay_weeks", "recommendation")},
        "prevision": prevision,
        "nivel": peor(actual.get("level"), (prevision or {}).get("nivel")) or actual.get("level"),
    }


_CAMPOS_ACTUALES = ("schedule_risk", "budget_risk", "scope_risk", "resource_risk", "overall_score", "level",
                    "delay_probability_pct", "predicted_delay_weeks", "recommendation")


def guardar(db: Session, proyecto, datos: dict) -> ProjectRiskScore:
    """Guarda los dos componentes en una fila de `project_risk_scores` (no confirma)."""
    prevision = datos.get("prevision") or {}
    fila = ProjectRiskScore(
        project_id=proyecto.id, organization_id=proyecto.organization_id,
        **{k: datos.get(k) for k in _CAMPOS_ACTUALES},
        nivel=datos.get("nivel"),
        prevision_nivel=prevision.get("nivel"),
        prevision_coste_prob=prevision.get("coste_prob"),
        prevision_plazo_prob=prevision.get("plazo_prob"),
        prevision_motor=prevision.get("motor"),
    )
    db.add(fila)
    return fila


def fresca(fila, minutos: int) -> bool:
    if not (fila and fila.computed_at):
        return False
    instante = fila.computed_at if fila.computed_at.tzinfo else fila.computed_at.replace(tzinfo=timezone.utc)
    return (datetime.now(timezone.utc) - instante).total_seconds() / 60 < minutos


def ultima(db: Session, proyecto_id: str) -> Optional[ProjectRiskScore]:
    return (db.query(ProjectRiskScore).filter(ProjectRiskScore.project_id == proyecto_id)
            .order_by(ProjectRiskScore.computed_at.desc()).first())


def ultimas(db: Session, proyecto_ids: list) -> dict:
    """``{project_id: fila}`` con la última fila de cada proyecto, en una consulta (PENDIENTE 79)."""
    if not proyecto_ids:
        return {}
    orden = func.row_number().over(partition_by=ProjectRiskScore.project_id,
                                   order_by=ProjectRiskScore.computed_at.desc()).label("orden")
    sub = db.query(ProjectRiskScore.id.label("fila_id"), orden).filter(
        ProjectRiskScore.project_id.in_(proyecto_ids)).subquery()
    filas = db.query(ProjectRiskScore).join(sub, sub.c.fila_id == ProjectRiskScore.id).filter(sub.c.orden == 1).all()
    return {f.project_id: f for f in filas}


def de_fila(fila: ProjectRiskScore) -> dict:
    """La forma común a partir de una fila guardada."""
    prevision = None
    if fila.prevision_nivel:
        prevision = {"nivel": fila.prevision_nivel, "coste_prob": fila.prevision_coste_prob,
                     "plazo_prob": fila.prevision_plazo_prob, "motor": fila.prevision_motor}
    actual = {k: getattr(fila, k) for k in _CAMPOS_ACTUALES}
    return {**actual, "estado_actual": dict(actual), "prevision": prevision,
            "nivel": fila.nivel or fila.level, "computed_at": str(fila.computed_at)[:16], "cached": True}


def vigente(db: Session, proyecto, *, refrescar: bool = False, confirmar: bool = True) -> dict:
    """LA fuente del riesgo de un proyecto: la fila reciente o, si caducó, un cálculo nuevo guardado."""
    # import tardío: ciclo con app.services.cab_service.riesgo
    from app.services.cab_service.riesgo import _ajustes_de_riesgo
    minutos = _ajustes_de_riesgo(db, proyecto.organization_id).RISK_CACHE_MINUTES
    previa = ultima(db, proyecto.id)
    if not refrescar and fresca(previa, minutos) and previa.nivel:
        return de_fila(previa)
    datos = calcular(db, proyecto)
    guardar(db, proyecto, datos)
    if confirmar:
        db.commit()
    return {**datos, "computed_at": datetime.now(timezone.utc).isoformat()[:16], "cached": False}


def vigentes(db: Session, proyectos: list, *, refrescar: bool = False, confirmar: bool = True) -> dict:
    """``{project_id: riesgo}`` de varios proyectos, igual que `vigente` uno a uno pero leyendo las filas recientes
    en una consulta (PENDIENTE 79: la cartera hacía una por proyecto) y recalculando juntos los que no tienen fila
    fresca (15-12-2026; antes, uno a uno). Si el cálculo conjunto falla, uno a uno: el valor del que no se pueda
    calcular es su excepción y quien llama decide."""
    # import tardío: ciclo con app.services.cab_service.riesgo
    from app.services.cab_service.riesgo import _ajustes_de_riesgo
    previas = ultimas(db, [p.id for p in proyectos])
    minutos: dict = {}
    salida, caducados = {}, []
    for p in proyectos:
        if p.organization_id not in minutos:
            minutos[p.organization_id] = _ajustes_de_riesgo(db, p.organization_id).RISK_CACHE_MINUTES
        previa = previas.get(p.id)
        if not refrescar and fresca(previa, minutos[p.organization_id]) and previa.nivel:
            salida[p.id] = de_fila(previa)
        else:
            caducados.append(p)
    salida.update(_recalcular(db, caducados, confirmar))
    return salida


def _recalcular(db: Session, proyectos: list, confirmar: bool) -> dict:
    """``{project_id: riesgo nuevo}``, guardado."""
    try:
        nuevos = calcular_en_bloque(db, proyectos)
    except Exception:  # un proyecto con datos malos no deja a los demás sin riesgo
        logger.warning("riesgo de proyecto: el cálculo conjunto falló; se calcula uno a uno", exc_info=True)
        return _uno_a_uno(db, proyectos, confirmar)
    ahora = datetime.now(timezone.utc).isoformat()[:16]
    for p in proyectos:
        guardar(db, p, nuevos[p.id])
    if confirmar and proyectos:
        db.commit()
    return {pid: {**datos, "computed_at": ahora, "cached": False} for pid, datos in nuevos.items()}


def _uno_a_uno(db: Session, proyectos: list, confirmar: bool) -> dict:
    salida: dict = {}
    for p in proyectos:
        try:
            salida[p.id] = vigente(db, p, refrescar=True, confirmar=confirmar)
        except Exception as e:  # quien llama decide (la cartera cuenta el proyecto sin datos
            logger.debug("riesgo de proyecto: sin cálculo para %s", p.id, exc_info=True)
            salida[p.id] = e
    return salida
