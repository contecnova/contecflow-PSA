"""OKR and NPS metrics: okr_progress_by_objective, okr_kr_completion_rate,
nps_by_client, nps_trend, nps_distribution, client_health_score."""
import logging
from datetime import date
from typing import Optional
from sqlalchemy import case, func
from sqlalchemy.orm import Session

from ._registro import register_metric
from app.services.textos_de_salida_etiquetas import Rotulos, etiqueta_de_codigo, etiqueta_de_metrica  # noqa: F401 (12d)
from ._monthly import agrupar_por_mes


@register_metric("okr_progress_by_objective")
def metric_okr_progress_by_objective(
    db: Session,
    d_from: date,
    d_to: date,
    top_n: int,
    project_id: Optional[str] = None,
    user_id: Optional[str] = None,
    project_ids: Optional[list[str]] = None,
    **kwargs
) -> tuple[list[dict], dict]:
    """Progreso (%) por objetivo OKR activo."""
    try:
        from app.models.okrs import Objective, OKRStatus

        # `OKRStatus` no tiene `at_risk` —sus valores son draft, active,
        # completed y cancelled— y `Objective` no tiene ninguna columna de
        # riesgo, asi que «en riesgo» no es un estado que se pueda consultar.
        # Auditoria 2026-08: esto reventaba con `AttributeError`, lo atrapaba
        # el `except Exception` de abajo y la metrica devolvia una lista
        # VACIA en silencio. El objetivo declarado en el docstring es «por
        # objetivo OKR activo», que es lo que se consulta ahora.
        q = db.query(Objective).filter(
            Objective.status == OKRStatus.active
        ).order_by(Objective.progress.desc()).limit(top_n)

        rows = []
        for obj in q.all():
            rows.append({
                "label": obj.title,
                "value": round(float(obj.progress or 0), 1),
                "status": obj.status,
                "period": f"{obj.period} {obj.year}" if obj.year else obj.period,
            })
    except Exception:
        logging.getLogger(__name__).warning("metric_okr_progress_by_objective: excepcion ignorada", exc_info=True)
        rows = []

    return rows, {"y_label": "Progreso (%)"}


@register_metric("okr_kr_completion_rate")
def metric_okr_kr_completion_rate(
    db: Session,
    d_from: date,
    d_to: date,
    top_n: int,
    project_id: Optional[str] = None,
    user_id: Optional[str] = None,
    project_ids: Optional[list[str]] = None,
    **kwargs
) -> tuple[list[dict], dict]:
    """Tasa de consecución de Key Results agrupada por objetivo."""
    try:
        from app.models.okrs import Objective, KeyResult

        objectives = db.query(Objective).limit(top_n).all()
        obj_ids = [o.id for o in objectives]
        obj_map = {o.id: o.title for o in objectives}

        krs = db.query(
            KeyResult.objective_id,
            func.count(KeyResult.id).label("total"),
            func.sum(KeyResult.progress).label("sum_progress"),
        ).filter(KeyResult.objective_id.in_(obj_ids)).group_by(KeyResult.objective_id).all()

        rows = []
        for r in krs:
            avg = round(float(r.sum_progress or 0) / r.total, 1) if r.total else 0
            rows.append({
                "label": obj_map.get(r.objective_id, r.objective_id),
                "value": avg,
                "kr_count": r.total,
            })
        rows.sort(key=lambda x: x["value"], reverse=True)
    except Exception:
        logging.getLogger(__name__).warning("metric_okr_kr_completion_rate: excepcion ignorada", exc_info=True)
        rows = []

    return rows, {"y_label": "Tasa consecución KR (%)"}


def _aporte(nota) -> float:
    n = int(nota or 0)
    return 100.0 if n >= 9 else (-100.0 if n <= 6 else 0.0)


def _aporte_nps(col):
    """Expresión SQL: +100 promotor (9-10), −100 detractor (0-6), 0 pasivo."""
    return case((col >= 9, 100.0), (col <= 6, -100.0), else_=0.0)


@register_metric("nps_by_client")
def metric_nps_by_client(
    db: Session,
    d_from: date,
    d_to: date,
    top_n: int,
    project_id: Optional[str] = None,
    user_id: Optional[str] = None,
    project_ids: Optional[list[str]] = None,
    **kwargs
) -> tuple[list[dict], dict]:
    """NPS por cliente en el período (−100 a 100: % promotores − % detractores).

    24-11-2026: antes era la media de la nota 0-10 con la etiqueta «NPS medio»,
    que no es el NPS del mercado. La media de la nota sigue en `avg_score`.
    """
    try:
        from app.models.nps import ClientNPS
        from app.services.nps_service import solo_nps
        from app.models.clients import Client

        q = db.query(
            ClientNPS.client_id,
            func.avg(ClientNPS.score).label("avg_score"),
            func.avg(_aporte_nps(ClientNPS.score)).label("nps"),
            func.count(ClientNPS.id).label("responses"),
        ).filter(
            ClientNPS.created_at >= d_from,
            ClientNPS.created_at <= d_to,
            solo_nps(),  # 24-11-2026: sin las CSAT 1-5 del portal interno
        ).group_by(ClientNPS.client_id).order_by(func.avg(_aporte_nps(ClientNPS.score)).desc()).limit(top_n)

        filas = q.all()
        client_ids = [r.client_id for r in filas]
        clients_map = {c.id: c.name for c in db.query(Client).filter(Client.id.in_(client_ids)).all()} if client_ids else {}

        rows = []
        for r in filas:
            rows.append({
                "label": clients_map.get(r.client_id, etiqueta_de_metrica("desconocido")),
                "value": round(float(r.nps or 0), 1),
                "avg_score": round(float(r.avg_score or 0), 1),
                "responses": r.responses,
            })
    except Exception:
        logging.getLogger(__name__).warning("metric_nps_by_client: excepcion ignorada", exc_info=True)
        rows = []

    return rows, {"y_label": "NPS"}


@register_metric("nps_trend")
def metric_nps_trend(
    db: Session,
    d_from: date,
    d_to: date,
    top_n: int,
    project_id: Optional[str] = None,
    user_id: Optional[str] = None,
    project_ids: Optional[list[str]] = None,
    **kwargs
) -> tuple[list[dict], dict]:
    """Evolución mensual del NPS (−100 a 100). Antes, media de la nota 0-10 (24-11-2026)."""
    try:
        from app.models.nps import ClientNPS
        from app.services.nps_service import solo_nps

        # `created_at` es DateTime(timezone=True) y guarda UTC: el
        # `extract("month", ...)` anterior agrupaba por mes UTC, asi que una
        # respuesta de las primeras horas del dia 1 contaba en el mes anterior.
        # Se agrupa en la zona de quien mira el informe. Ver _monthly.py.
        filas = db.query(ClientNPS.created_at, ClientNPS.score).filter(
            ClientNPS.created_at >= d_from,
            ClientNPS.created_at <= d_to,
            solo_nps(),
        ).all()

        # La media se calcula aqui porque `agrupar_por_mes` devuelve suma y
        # numero de filas: no puede saber si la metrica es un total o un promedio.
        cubos = agrupar_por_mes(
            filas,
            lambda r: r[0],
            # Promotor +100, pasivo 0, detractor −100: la media de esto ES el NPS.
            valor=lambda r: _aporte(r[1]),
        )
        rows = []
        for etiqueta in sorted(cubos):
            suma, respuestas = cubos[etiqueta]
            rows.append({
                "label": etiqueta,
                "value": round(suma / respuestas, 1) if respuestas else 0.0,
                "responses": respuestas,
            })
    except Exception:
        logging.getLogger(__name__).warning("metric_nps_trend: excepcion ignorada", exc_info=True)
        rows = []

    return rows, {}


@register_metric("nps_distribution")
def metric_nps_distribution(
    db: Session,
    d_from: date,
    d_to: date,
    top_n: int,
    project_id: Optional[str] = None,
    user_id: Optional[str] = None,
    project_ids: Optional[list[str]] = None,
    **kwargs
) -> tuple[list[dict], dict]:
    """Distribución de respuestas NPS: Promotores / Pasivos / Detractores."""
    try:
        from app.models.nps import ClientNPS
        from app.services.nps_service import solo_nps

        all_scores = db.query(ClientNPS.score).filter(
            ClientNPS.created_at >= d_from,
            ClientNPS.created_at <= d_to,
            solo_nps(),
        ).all()

        promoters = sum(1 for (s,) in all_scores if s is not None and s >= 9)
        passives  = sum(1 for (s,) in all_scores if s is not None and 7 <= s <= 8)
        detractors = sum(1 for (s,) in all_scores if s is not None and s <= 6)
        total = promoters + passives + detractors

        rows = [
            {"label": etiqueta_de_metrica("promotores"), "value": promoters,
             "pct": round(promoters / total * 100, 1) if total else 0},
            {"label": etiqueta_de_metrica("pasivos"), "value": passives,
             "pct": round(passives / total * 100, 1) if total else 0},
            {"label": etiqueta_de_metrica("detractores"), "value": detractors,
             "pct": round(detractors / total * 100, 1) if total else 0},
        ]
    except Exception:
        logging.getLogger(__name__).warning("metric_nps_distribution: excepcion ignorada", exc_info=True)
        rows = []

    return rows, {}


@register_metric("client_health_score")
def metric_client_health_score(
    db: Session,
    d_from: date,
    d_to: date,
    top_n: int,
    project_id: Optional[str] = None,
    user_id: Optional[str] = None,
    project_ids: Optional[list[str]] = None,
    **kwargs
) -> tuple[list[dict], dict]:
    """Health score más reciente por cliente."""
    try:
        # 24-11-2026: la misma clasificación que la pantalla NPS (una foto por
        # cliente aunque dos compartan fecha, solo clientes activos). Antes su
        # propia consulta, con duplicados y ejecutada dos veces.
        from app.services.nps_service import get_health_leaderboard
        rows = [{"label": name, "value": round(float(snap.health_score or 0), 1)}
                for snap, name in get_health_leaderboard(db)[:top_n]]
    except Exception:
        logging.getLogger(__name__).warning("metric_client_health_score: excepcion ignorada", exc_info=True)
        rows = []

    return rows, {"y_label": "Health Score (0-100)"}
