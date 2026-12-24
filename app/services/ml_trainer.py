"""
ml_trainer.py — Train, persist, and serve the project overrun prediction model.

Architecture:
  - GradientBoostingClassifier per organization (scikit-learn)
  - Model bytes serialized with joblib and stored in MLModel.model_bytes
  - When scikit-learn is unavailable or there aren't enough samples,
    falls back to the rule-based heuristic from ai_modules.predict_overrun_ml
  - Minimum MIN_TRAINING_SAMPLES = 5 completed projects required to train
  - Retraining triggered: (1) manually via /predictions/train endpoint,
    (2) monthly via Celery beat on the 1st
"""
from __future__ import annotations

import io
import hashlib
import hmac as _hmac
import json
import logging
import math
import uuid
from typing import Optional

from sqlalchemy.orm import Session
from app.core.codigos_de_error import ErrorConCodigo

logger = logging.getLogger(__name__)

from app.models.ml_model import MLModel, MLModelType, MLPredictionLog
from app.services.ml_features import (
    FEATURE_COLUMNS, MIN_TRAINING_SAMPLES,
    extract_training_dataset, feature_vector,
)
from app.services.textos_de_salida import texto

from app.core.perezoso import instalado
import logging as _logging
import threading
from app.core.encryption import claves_secretas
from app.core.escalas import nivel_por_probabilidad
from app.models.project import Project, ProjectStatus
from app.services.ai_modules import predict_overrun_ml
from app.services.ml_features import carga_del_equipo_en_bloque, features_en_bloque
from sqlalchemy import func
from sqlalchemy.orm import lazyload

# PENDIENTE 72: sklearn, numpy y joblib se importan al entrenar o predecir, no en cada worker al arrancar
# (`app/core/perezoso.py`; sklearn con scipy eran ≈4 s de importación y su memoria residente).
_SKLEARN_AVAILABLE = instalado("sklearn", "numpy", "joblib")


# ── Model persistence ──────────────────────────────────────────────────────────

def _serialize_model(model) -> bytes:
    # import tardío: joblib no se carga al arrancar
    import joblib
    buf = io.BytesIO()
    joblib.dump(model, buf)
    raw = buf.getvalue()
    from app.core.config import settings as _settings
    sig = _hmac.new(
        _settings.SECRET_KEY.encode(),
        raw,
        hashlib.sha256,
    ).digest()
    return sig + raw  # 32-byte HMAC prefix


def _deserialize_model(data: bytes):
    # import tardío: joblib no se carga al arrancar
    import joblib
    if len(data) < 33:
        # Legacy unsigned model bytes — reject in production, warn in development
        _logging.getLogger(__name__).warning(
            "ML model bytes have no HMAC signature (legacy). "
            "Retrain to apply integrity protection."
        )
        from app.core.config import settings as _settings
        if _settings.ENVIRONMENT != "development":
            raise ErrorConCodigo("error_interno", detail="ML model integrity check failed — unsigned legacy models are not allowed in non-development environments. Retrain the model to apply HMAC protection.")
        return joblib.load(io.BytesIO(data))

    sig, raw = data[:32], data[32:]
    # Firmado con la clave actual o con una anterior (rotacion de SECRET_KEY).
    if not any(_hmac.compare_digest(sig, _hmac.new(c.encode(), raw, hashlib.sha256).digest())
               for c in claves_secretas()):
        raise ErrorConCodigo("error_interno", detail="ML model integrity check failed — model bytes may have been tampered with")
    return joblib.load(io.BytesIO(raw))


def _get_active_model(db: Session, organization_id: str) -> Optional[MLModel]:
    return (
        db.query(MLModel)
        .filter(
            MLModel.organization_id == organization_id,
            MLModel.model_type == MLModelType.overrun,
            MLModel.is_active == True,
        )
        .order_by(MLModel.trained_at.desc())
        .first()
    )


def precargar_en_segundo_plano() -> None:
    """Importa scikit-learn en un hilo tras el arranque si alguna empresa tiene un modelo activo.

    16-12-2026: lo pagaba la primera persona que abría Proyectos en cada proceso (≈9 s esperando la insignia de
    riesgo). Sin modelos no se carga: la memoria se sigue ahorrando (PENDIENTE 72)."""

    def _precargar():
        try:
            from app.db.session import SessionLocal, declarar_sistema
            db = declarar_sistema(SessionLocal(), "arranque: precarga de la predicción de riesgo")
            try:
                hay_modelo = db.query(MLModel.id).filter(MLModel.is_active.is_(True)).first() is not None
            finally:
                db.close()
            if hay_modelo:
                import sklearn.ensemble
                import sklearn.pipeline  # noqa: F401
        except Exception:  # es una precarga: sin ella, la primera predicción tarda
            logger.debug("precarga de sklearn: excepcion ignorada", exc_info=True)

    if _SKLEARN_AVAILABLE:
        threading.Thread(target=_precargar, name="precarga-sklearn", daemon=True).start()


# ── Training ───────────────────────────────────────────────────────────────────

def _precision_valida(valor) -> Optional[float]:
    """La precisión, o None si no se pudo medir (también los NaN guardados antes del PENDIENTE 165)."""
    return float(valor) if valor is not None and math.isfinite(valor) else None


def train_model(db: Session, organization_id: str) -> dict:
    """
    Train a new overrun prediction model for the given organization.
    Returns a dict with training results.
    """
    X, y, project_ids = extract_training_dataset(db, organization_id)
    n = len(X)

    if n < MIN_TRAINING_SAMPLES:
        return {
            "status": "skipped",
            "reason": texto("ml.pocos_proyectos", minimo=MIN_TRAINING_SAMPLES, n=n),
            "samples": n,
        }

    if not _SKLEARN_AVAILABLE:
        return {
            "status": "skipped",
            "reason": texto("ml.sin_sklearn"),
            "samples": n,
        }

    # Auditoria 2026-11-22 (03, bajos m-p): con una sola clase (todos con
    # sobrecoste, o ninguno) `GradientBoostingClassifier.fit` lanza ValueError y
    # el trabajo del worker fallaba. Se omite con su motivo, como con pocos datos.
    if len(set(y)) < 2:
        return {
            "status": "skipped",
            "reason": "single_class",
            "samples": n,
        }

    # import tardío: numpy no se carga al arrancar
    import numpy as np
    from sklearn.ensemble import GradientBoostingClassifier
    from sklearn.model_selection import cross_val_score
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import StandardScaler

    X_arr = np.array(X, dtype=np.float32)
    y_arr = np.array(y, dtype=np.int32)

    # Build pipeline: scale → GBM
    clf = Pipeline([
        ("scaler", StandardScaler()),
        ("clf", GradientBoostingClassifier(
            n_estimators=100, max_depth=3, learning_rate=0.1,
            subsample=0.8, random_state=42,
        )),
    ])

    # ROC-AUC con validación cruzada estratificada: cada partición necesita casos de las dos clases. PENDIENTE 165: con
    # un solo caso de una de ellas no se puede medir (salía NaN y se guardaba como precisión): queda sin precisión.
    cv = min(3, min(y.count(clase) for clase in set(y)))
    accuracy = None
    if cv >= 2:
        try:
            accuracy = _precision_valida(cross_val_score(clf, X_arr, y_arr, cv=cv, scoring="roc_auc").mean())
        except Exception:
            logger.warning("Fallo calculando ROC-AUC en cross-validation ML; accuracy=None", exc_info=True)

    clf.fit(X_arr, y_arr)
    model_bytes = _serialize_model(clf)

    # Deactivate previous active model
    db.query(MLModel).filter(
        MLModel.organization_id == organization_id,
        MLModel.model_type == MLModelType.overrun,
        MLModel.is_active == True,
    ).update({"is_active": False})

    # Persist new version
    prev = db.query(MLModel).filter(
        MLModel.organization_id == organization_id,
        MLModel.model_type == MLModelType.overrun,
    ).order_by(MLModel.version.desc()).first()

    new_version = (prev.version + 1) if prev else 1
    ml_model = MLModel(
        id=str(uuid.uuid4()),
        organization_id=organization_id,
        model_type=MLModelType.overrun,
        version=new_version,
        samples_used=n,
        accuracy=accuracy,
        feature_names=json.dumps(FEATURE_COLUMNS),
        model_bytes=model_bytes,
        is_active=True,
    )
    db.add(ml_model)
    db.commit()

    return {
        "status": "trained",
        "model_id": ml_model.id,
        "version": new_version,
        "samples": n,
        "accuracy_roc_auc": round(accuracy, 4) if accuracy is not None else None,
    }


# ── Prediction ─────────────────────────────────────────────────────────────────

def _risk_level(cost_prob: float, sched_prob: float, db=None, org_id=None) -> str:
    """La mayor de las dos probabilidades, por la escala común (`app.core.escalas`).

    Segunda auditoría 2026-11 (hallazgo 17): los cortes propios eran
    0,70/0,50/0,30; ahora RISK_PROBABILITY_* (0,75/0,50/0,25 por defecto).
    """
    return nivel_por_probabilidad(max(cost_prob, sched_prob), db=db, org_id=org_id)


def predict_project(db: Session, project_id: str, organization_id: str,
                    *, is_superadmin: bool = False) -> dict:
    """
    Return overrun prediction for a project.
    Uses trained ML model when available; falls back to heuristic otherwise.

    Multi-tenant: valida que el proyecto pertenezca a ``organization_id`` (a
    menos que el caller sea superadmin). Sin esta validación un caller con
    el modelo de su org podía aplicarlo a un proyecto de otra org silently.

    PENDIENTE 78 (13-12-2026): es `predict_projects` con un proyecto.
    """
    return predict_projects(db, [project_id], organization_id, is_superadmin=is_superadmin)[project_id]


def predict_projects(db: Session, project_ids: list, organization_id: str,
                     *, is_superadmin: bool = False) -> dict:
    """``{project_id: predicción}`` de varios proyectos con un número FIJO de consultas.

    PENDIENTE 78 (13-12-2026, demo de 10 años): la lista de proyectos pedía la insignia de riesgo de cada tarjeta y
    el servidor la calculaba proyecto a proyecto (~27 consultas y ~210 ms cada uno; 100 proyectos, 21 s y 3 353
    consultas). Ahora las features, la carga del equipo, el modelo y la última predicción registrada se leen de una
    vez para todos (`ml_features.features_en_bloque`, `carga_del_equipo_en_bloque`). Mismo resultado por proyecto.
    """

    ids = list(dict.fromkeys(str(i) for i in project_ids if i))
    # Sin las fases (`selectin` en el modelo): la predicción no las usa.
    proyectos = {p.id: p for p in db.query(Project).options(lazyload(Project.phases)).filter(
        Project.id.in_(ids)).all()} if ids else {}
    features = features_en_bloque(db, list(proyectos.values()))
    salida: dict = {}
    validos = []
    for pid in ids:
        proyecto = proyectos.get(pid)
        if proyecto is None or features.get(pid) is None:
            salida[pid] = {"error": texto("ml.sin_datos")}
            continue
        # Ownership check: el proyecto debe pertenecer a la org del caller
        proj_org = getattr(proyecto, "organization_id", None)
        if not is_superadmin and organization_id and proj_org and proj_org != organization_id:
            salida[pid] = {"error": texto("ml.fuera_de_ambito")}
            continue
        validos.append(proyecto)
    if not validos:
        return salida

    # Carga real del equipo (antes 85 fijo): sin nadie imputando, 0 = sin regla.
    cargas = carga_del_equipo_en_bloque(db, validos)
    modelo = _modelo_para_predecir(db, organization_id)
    probabilidades = _probabilidades_ml(modelo, [features[p.id] for p in validos])
    resultados = {}
    for proyecto, prob in zip(validos, probabilidades, strict=True):
        resultados[proyecto.id] = _prediccion_de_proyecto(
            db, proyecto, features[proyecto.id], cargas[proyecto.id]["load_pct"] or 0.0,
            modelo if prob is not None else None, prob, organization_id)
    _registrar_predicciones(db, organization_id, resultados, features)
    for pid, (resultado, _ml_id) in resultados.items():
        salida[pid] = resultado
    return salida


def _modelo_para_predecir(db: Session, organization_id: str):
    """``(registro, clasificador)`` del modelo activo de la empresa, o None (sin sklearn, sin modelo o no carga)."""
    if not _SKLEARN_AVAILABLE:
        return None
    ml_record = _get_active_model(db, organization_id)
    if not (ml_record and ml_record.model_bytes):
        return None
    try:
        return ml_record, _deserialize_model(ml_record.model_bytes)
    except Exception:
        logger.warning("Fallo en predicción ML; usando fallback heurístico", exc_info=True)
        return None


def _probabilidades_ml(modelo, lista_de_features: list) -> list:
    """La probabilidad de desvío de cada proyecto según el modelo (None si no hay modelo o falla), en una llamada."""
    if modelo is None:
        return [None] * len(lista_de_features)
    try:
        import numpy as np
        X = np.array([feature_vector(f) for f in lista_de_features], dtype=np.float32)
        # proba[:, 1] = probability of overrun
        return [float(p[1]) for p in modelo[1].predict_proba(X)]
    except Exception:
        logger.warning("Fallo en predicción ML; usando fallback heurístico", exc_info=True)
        return [None] * len(lista_de_features)


def _prediccion_de_proyecto(db: Session, project, data: dict, carga: float, modelo, overrun_prob,
                            organization_id: str) -> tuple:
    """``(predicción, id del modelo usado o None)`` de un proyecto con sus features ya calculadas."""

    heuristic = predict_overrun_ml(
        cpi=data["cpi"], spi=data["spi"],
        budget_used_pct=data["budget_used_pct"],
        elapsed_pct=data["elapsed_pct"],
        task_completion_pct=data["task_completion_pct"],
        overdue_task_ratio=data["overdue_ratio"],
        team_load_pct=carga,
    )
    used_heuristic = True
    ml_model_id = None
    if modelo is not None and overrun_prob is not None:
        ml_record = modelo[0]
        # Blend: ML gives overall probability; heuristic weights split cost vs schedule
        total = (heuristic["cost_overrun_prob"] + heuristic["schedule_overrun_prob"]) or 1
        w_cost  = heuristic["cost_overrun_prob"]  / total if total > 0 else 0.5
        w_sched = heuristic["schedule_overrun_prob"] / total if total > 0 else 0.5
        # Item #57: honestidad en la presentación. ``cost_overrun_prob``
        # y ``schedule_overrun_prob`` NO son probabilidades
        # independientes — son la única ``ml_overrun_prob`` repartida
        # según los pesos heurísticos. Exponemos ``prob_decomposition``
        # para que UI/consumers puedan elegir mostrar el total agregado
        # o el split, sin engaño.
        ml_result = {
            **heuristic,
            "cost_overrun_prob":     round(overrun_prob * w_cost,  3),
            "schedule_overrun_prob": round(overrun_prob * w_sched, 3),
            "ml_overrun_prob": round(overrun_prob, 3),
            "prob_decomposition": "ml_overrun_prob_weighted_by_heuristic_signals",
            "prob_decomposition_note": (
                "cost_overrun_prob + schedule_overrun_prob ≈ ml_overrun_prob "
                "(no son medidas independientes; son el split del único "
                "score ML según señales heurísticas de coste vs. plazo)."
            ),
            "model_version": ml_record.version,
            "model_accuracy": _precision_valida(ml_record.accuracy),
        }
        used_heuristic = False
        ml_model_id = ml_record.id
    else:
        # ── Heuristic fallback ────────────────────────────────────────────────
        ml_result = heuristic
        ml_result["ml_overrun_prob"] = None
        ml_result["model_version"] = None
        ml_result["model_accuracy"] = None

    risk = _risk_level(ml_result["cost_overrun_prob"], ml_result["schedule_overrun_prob"], db, organization_id)
    return {
        "project_id":    project.id,
        "project_name":  project.name,
        "cpi":           round(data["cpi"], 3),
        "spi":           round(data["spi"], 3),
        "budget_used_pct":      round(data["budget_used_pct"], 1),
        "elapsed_pct":          round(data["elapsed_pct"], 1),
        "task_completion_pct":  round(data["task_completion_pct"], 1),
        "overdue_ratio":        round(data["overdue_ratio"], 3),
        "risk_level":           risk,
        "used_heuristic":       used_heuristic,
        **ml_result,
    }, ml_model_id


def _ultimas_predicciones(db: Session, ids: list) -> dict:
    """``{project_id: (nivel, prob. coste, prob. plazo)}`` de la última predicción registrada, en una consulta."""
    orden = func.row_number().over(partition_by=MLPredictionLog.project_id,
                                   order_by=MLPredictionLog.predicted_at.desc()).label("orden")
    sub = db.query(MLPredictionLog.project_id, MLPredictionLog.risk_level, MLPredictionLog.cost_overrun_prob,
                   MLPredictionLog.schedule_overrun_prob, orden).filter(
        MLPredictionLog.project_id.in_(ids)).subquery()
    return {f.project_id: (f.risk_level, f.cost_overrun_prob, f.schedule_overrun_prob)
            for f in db.query(sub).filter(sub.c.orden == 1).all()}


def _confirmar_sin_releer(db: Session) -> None:
    """Confirma sin caducar lo ya leído: si no, quien pidió las predicciones de cien proyectos los relee uno a uno."""
    previo, db.expire_on_commit = db.expire_on_commit, False
    try:
        db.commit()
    finally:
        db.expire_on_commit = previo


def _registrar_predicciones(db: Session, organization_id: str, resultados: dict, features: dict) -> None:
    """Persist prediction log (best-effort), solo de las que cambian respecto a la última, con un solo commit.

    Revision 2026-11: antes cada vista de la cartera escribia una fila por proyecto y el historial eran copias.
    """
    try:
        ultimas = _ultimas_predicciones(db, list(resultados))
        nuevas = 0
        for pid, (r, ml_model_id) in resultados.items():
            if ultimas.get(pid) == (r["risk_level"], r["cost_overrun_prob"], r["schedule_overrun_prob"]):
                continue
            feature_dict = features.get(pid)
            db.add(MLPredictionLog(
                id=str(uuid.uuid4()),
                organization_id=organization_id,
                ml_model_id=ml_model_id,
                project_id=pid,
                features_json=json.dumps(feature_dict) if feature_dict else None,
                cost_overrun_prob=r["cost_overrun_prob"],
                schedule_overrun_prob=r["schedule_overrun_prob"],
                risk_level=r["risk_level"],
                used_heuristic=r["used_heuristic"],
            ))
            nuevas += 1
        if nuevas:
            _confirmar_sin_releer(db)
    except Exception:
        logger.warning("Fallo persistiendo MLPredictionLog de %d proyectos", len(resultados), exc_info=True)
        db.rollback()


def portfolio_risk_summary(db: Session, organization_id: str,
                            *, is_superadmin: bool = False) -> dict:
    """
    Compute risk levels for all active projects in the org.
    Returns aggregated counts + list of at-risk projects.

    Superadmin bypass: si ``is_superadmin`` es True, agrega proyectos de
    todas las organizaciones. Antes el filtro por organization_id colapsaba
    a 0 proyectos cuando el admin pertenecía a una org distinta a donde
    estaban los datos (verificado: org "default" vs "Consultora").
    """

    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.riesgo_de_proyecto import vigentes
    q = db.query(Project).filter(
        Project.status.in_([ProjectStatus.active, ProjectStatus.on_hold]),
    )
    if not is_superadmin and organization_id:
        q = q.filter(Project.organization_id == organization_id)
    active_projects = q.all()

    counts = {"critical": 0, "high": 0, "medium": 0, "low": 0}
    previstos = []
    sin_datos = 0

    # D-32 (01-12-2026): la previsión sale de la fuente única del riesgo de proyecto
    # (`riesgo_de_proyecto.vigente`, la misma fila que la pestaña de señales), no de un cálculo aparte.
    riesgos = vigentes(db, active_projects)  # PENDIENTE 79: las filas recientes en una consulta, no una por proyecto
    for proj in active_projects:
        try:
            riesgo = riesgos[proj.id]
            if isinstance(riesgo, Exception):
                raise riesgo
            prevision = riesgo.get("prevision") or {}
            if not prevision.get("nivel"):
                # Sin tareas o fuera de ambito: antes contaba como «riesgo bajo».
                sin_datos += 1
                continue
            level = prevision["nivel"]
            counts[level] = counts.get(level, 0) + 1
            previstos.append({
                "project_id":    proj.id,
                "project_name":  proj.name,
                "project_code":  proj.code,
                "risk_level":    level,
                "nivel":         riesgo.get("nivel"),
                "cpi":           prevision.get("cpi"),
                "spi":           prevision.get("spi"),
                "cost_overrun_prob":     prevision.get("coste_prob"),
                "schedule_overrun_prob": prevision.get("plazo_prob"),
                "recommendation": prevision.get("recomendacion"),
            })
        except Exception:
            logger.warning("Fallo prediciendo riesgo para project=%s", proj.id, exc_info=True)
            sin_datos += 1

    total = sum(counts.values())
    previstos.sort(key=lambda x: x["cost_overrun_prob"] or 0, reverse=True)
    return {
        "total_projects": total,
        "projects": previstos,
        "risk_counts":    counts,
        "without_data":   sin_datos,
        "at_risk_projects": [p for p in previstos if p["risk_level"] in ("critical", "high")],
    }


# ── Model listing ──────────────────────────────────────────────────────────────

def list_models(db: Session, organization_id: str) -> list:
    models = (
        db.query(MLModel)
        .filter(
            MLModel.organization_id == organization_id,
            MLModel.model_type == MLModelType.overrun,
        )
        .order_by(MLModel.version.desc())
        .all()
    )
    return [
        {
            "id":           m.id,
            "version":      m.version,
            "samples_used": m.samples_used,
            "accuracy":     _precision_valida(m.accuracy),
            "is_active":    m.is_active,
            "trained_at":   str(m.trained_at)[:19] if m.trained_at else None,
            "features":     json.loads(m.feature_names) if m.feature_names else FEATURE_COLUMNS,
        }
        for m in models
    ]


def get_prediction_logs(
    db: Session,
    organization_id: str,
    project_id: Optional[str] = None,
    limit: int = 50,
) -> list:
    """Return recent ML prediction logs for an organization, optionally filtered by project."""
    q = db.query(MLPredictionLog).filter(
        MLPredictionLog.organization_id == organization_id
    )
    if project_id:
        q = q.filter(MLPredictionLog.project_id == project_id)
    logs = q.order_by(MLPredictionLog.predicted_at.desc()).limit(limit).all()
    # La pantalla ensenaba el id del proyecto: el nombre, en una sola consulta.
    ids = {l.project_id for l in logs if l.project_id}
    nombres = dict(db.query(Project.id, Project.name).filter(Project.id.in_(ids)).all()) if ids else {}
    return [
        {
            "id":                    l.id,
            "project_id":            l.project_id,
            "project_name":          nombres.get(l.project_id),
            "cost_overrun_prob":     l.cost_overrun_prob,
            "schedule_overrun_prob": l.schedule_overrun_prob,
            "risk_level":            l.risk_level,
            "used_heuristic":        l.used_heuristic,
            "predicted_at":          str(l.predicted_at)[:19] if l.predicted_at else None,
        }
        for l in logs
    ]
