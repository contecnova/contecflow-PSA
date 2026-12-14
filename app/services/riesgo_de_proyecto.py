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

logger = logging.getLogger(__name__)

#: Orden de gravedad de los niveles (el semáforo único es el mayor de los dos componentes).
ORDEN = ("low", "medium", "high", "critical")


def peor(*niveles: Optional[str]) -> Optional[str]:
    validos = [n for n in niveles if n in ORDEN]
    return max(validos, key=ORDEN.index) if validos else None


def _prevision(db: Session, proyecto) -> Optional[dict]:
    """El componente de previsión (None si el proyecto no tiene datos para preverlo)."""
    from app.services import ml_trainer
    try:
        r = ml_trainer.predict_project(db, proyecto.id, proyecto.organization_id, is_superadmin=True)
    except Exception:  # noqa: BLE001 - sin previsión el riesgo sigue teniendo su estado actual
        logger.warning("riesgo de proyecto: sin previsión para %s", proyecto.id, exc_info=True)
        return None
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
    from app.services.cab_service.riesgo import compute_risk_score
    actual = compute_risk_score(db, proyecto)
    prevision = _prevision(db, proyecto)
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
    from sqlalchemy import func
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


def vigentes(db: Session, proyectos: list) -> dict:
    """``{project_id: riesgo}`` de varios proyectos, igual que `vigente` uno a uno pero leyendo las filas recientes
    en una consulta (PENDIENTE 79: la cartera hacía una por proyecto). Los que no tienen fila fresca se recalculan
    con `vigente` (lo mismo que antes)."""
    from app.services.cab_service.riesgo import _ajustes_de_riesgo
    previas = ultimas(db, [p.id for p in proyectos])
    minutos: dict = {}
    salida = {}
    for p in proyectos:
        if p.organization_id not in minutos:
            minutos[p.organization_id] = _ajustes_de_riesgo(db, p.organization_id).RISK_CACHE_MINUTES
        previa = previas.get(p.id)
        if fresca(previa, minutos[p.organization_id]) and previa.nivel:
            salida[p.id] = de_fila(previa)
            continue
        try:
            salida[p.id] = vigente(db, p)
        except Exception as e:  # noqa: BLE001 - quien llama decide (la cartera cuenta el proyecto sin datos)
            logger.debug("riesgo de proyecto: sin cálculo para %s", p.id, exc_info=True)
            salida[p.id] = e
    return salida
