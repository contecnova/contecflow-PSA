"""ML, IA y BI con 10 años de historia: que cada pantalla de predicción, previsión, anomalías, salud,
riesgo, estimación, enrutado, deriva de modelos y analítica tenga algo que enseñar.

ORDEN 69 (el fichero se llama p65 por el reparto de módulos del agente C): corre DESPUÉS del service desk
(63), el conocimiento (64), la CMDB (66) y la colaboración (67), para que los modelos y las series vean
todos los datos ya sembrados (tickets, NPS, documentos, CIs…).

- **Series largas calculadas con los datos reales** (no inventadas aparte): métricas ITSM diarias,
  utilización semanal por persona, riesgo de burnout semanal, salud mensual de clientes y proyectos,
  curva EVM, previsión de ingresos mensual, informes de cumplimiento ITIL y riesgo histórico por proyecto.
  Heredan la tendencia, la estacionalidad y las rupturas de los datos de origen (`anomalia:<clave>` en los
  tickets); la observabilidad de seguridad trae sus propias anomalías etiquetadas (`raw_event.etiqueta`).
- **Modelos reales**: se entrena el modelo de sobrecoste (`ml_trainer.train_model`) con los proyectos
  terminados, se predicen los activos y se calcula el riesgo vigente (`riesgo_de_proyecto.vigente`); las
  líneas base del ITSM (`recompute_predictive_baselines`) y la capa semántica de la analítica
  (`semilla.sincronizar_empresa`). Cada llamada a un servicio va en un SAVEPOINT: si falla se informa y sigue.
- **Etiquetas para aprender y evaluar**: predicciones de tickets con error moderado frente al real
  (la evaluación de reentrenamiento sale «healthy»), triajes y asignaciones aceptados o corregidos,
  estimaciones de tareas frente a las horas imputadas, predicciones de sobrecoste con su resultado real.
- **IA agnóstica**: los modelos usados salen del catálogo (`app/core/ai_models.json`), mezclando
  proveedores; no se crea ningún proveedor (`ai_usage_logs.provider_id` vacío).
- Nada en el futuro ni nada que dispare trabajos: predicciones viejas reconocidas y caducadas.
"""
from __future__ import annotations

import logging

import hashlib
import json
import math
import time
import uuid
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import text

from app.db.seed_parts.historia._util_b import M
from app.db.seed_parts.historia._util_c import RecuentoC, cargar_base
from app.models.project import Project

logger = logging.getLogger(__name__)

ORDEN = 69
UTC = timezone.utc


def _js(v) -> str:
    return json.dumps(v, ensure_ascii=False, default=str)


def _uid() -> str:
    return str(uuid.uuid4())


def _dt(d: date, h: int = 9, m: int = 0) -> datetime:
    return datetime(d.year, d.month, d.day, h % 24, m % 60, tzinfo=UTC)


def _lunes(d: date) -> date:
    return d - timedelta(days=d.weekday())


def _meses(desde: date, hasta: date):
    d = desde.replace(day=1)
    while d <= hasta:
        yield d
        d = (d.replace(day=28) + timedelta(days=4)).replace(day=1)


def _fin_mes(d: date) -> date:
    return (d.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)


def _modelos_ia() -> list[str]:
    """Modelos del catálogo (varios proveedores): la siembra no elige proveedor."""
    ruta = Path(__file__).resolve().parents[3] / "core" / "ai_models.json"
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ["modelo-local"]
    ids = []
    for prov, lista in datos.items():
        if prov.startswith("_") or not isinstance(lista, list):
            continue
        ids += [m["id"] for m in lista[:2] if isinstance(m, dict) and m.get("id")]
    return ids or ["modelo-local"]


class _Fases:
    """Mide cada fase y la aísla en un SAVEPOINT: una fase rota no tumba las demás."""

    def __init__(self, db):
        self.db = db
        self.fallos: list[str] = []

    def __call__(self, nombre: str, fn, *a, **k):
        t0 = time.monotonic()
        # Los servicios que se llaman confirman (`db.commit()`); aquí no: lo confirma `sembrar_historia` al
        # acabar el módulo (si no, un fallo posterior dejaría medio módulo sin su marca de idempotencia).
        self.db.commit = self.db.flush
        try:
            with self.db.begin_nested():
                res = fn(*a, **k)
        except Exception as exc:  # se informa y se sigue con la siguiente fase
            logger.debug("siembra p65_ml: excepción tolerada", exc_info=True)
            self.fallos.append(f"{nombre}: {type(exc).__name__}: {str(exc).splitlines()[0][:200]}")
            print(f"    p65.{nombre}: FALLÓ ({self.fallos[-1]})")
            return None
        finally:
            del self.db.commit
        print(f"    p65.{nombre}: {time.monotonic() - t0:.1f} s")
        return res


def sembrar(db, ctx) -> dict[str, int]:
    r = RecuentoC(db, ctx)
    base = cargar_base(db, ctx)
    fase = _Fases(db)
    q = lambda sql, **p: db.execute(text(sql), {"o": ctx.org_id, **p}).all()  # noqa: E731

    fase("analitica_catalogo", _catalogo_analitica, db, ctx)
    fase("tickets_predicciones", _predicciones_tickets, db, ctx, r, q)
    fase("triaje_y_asignacion", _triaje_y_asignacion, db, ctx, r, q, base)
    fase("estimaciones", _estimaciones, db, ctx, r, q)
    fase("metricas_itsm", _metricas_itsm, db, ctx, r, q)
    fase("utilizacion_y_burnout", _utilizacion_y_burnout, db, ctx, r, q, base)
    fase("salud_clientes", _salud_clientes, db, ctx, r, q, base)
    fase("proyectos_series", _series_proyectos, db, ctx, r, q, base)
    fase("modelo_sobrecoste", _modelo_sobrecoste, db, ctx, r, q, base)
    fase("riesgo_vigente", _riesgo_vigente, db, ctx, q)
    fase("cumplimiento", _cumplimiento, db, ctx, r, q)
    fase("seguridad", _seguridad, db, ctx, r, base)
    fase("modelos_ia", _modelos_y_deriva, db, ctx, r, base)
    fase("ia_uso", _ia_uso, db, ctx, r, q, base)
    fase("analitica_preguntas", _analitica, db, ctx, r, q, base)
    if fase.fallos:
        print(f"  p65: {len(fase.fallos)} fases fallidas: " + " | ".join(fase.fallos))
    return r.filas


# ── 1. Catálogo de la analítica (lo siembra el propio servicio) ───────────────
def _catalogo_analitica(db, ctx):
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.analitica.catalogo.semilla import sincronizar_empresa
    hay = db.execute(text("SELECT count(*) FROM analitica_entidades WHERE organization_id = :o"),
                     {"o": ctx.org_id}).scalar()
    if not hay:
        sincronizar_empresa(db, ctx.org_id)


# ── 2. Predicciones de tickets (con error moderado) y líneas base ─────────────
SEVERIDAD = {"p1_critical": "critical", "p2_high": "high", "p3_medium": "medium", "p4_low": "low"}
VECINA = {"critical": "high", "high": "medium", "medium": "low", "low": "medium"}


def _predicciones_tickets(db, ctx, r, q):
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.service_desk.predictive_analytics_service import recompute_predictive_baselines
    rng = ctx.rng
    desde = ctx.hoy - timedelta(days=730)
    filas = q("SELECT id, priority, ticket_type, support_level, resolution_minutes, created_at, status "
              "FROM sd_tickets WHERE organization_id = :o AND created_at >= :d", d=desde)
    medianas: dict[tuple, list[int]] = defaultdict(list)
    for f in filas:
        if f.resolution_minutes:
            medianas[(f.ticket_type, f.priority)].append(f.resolution_minutes)
    med = {k: sorted(v)[len(v) // 2] for k, v in medianas.items()}
    cambios = []
    for f in filas:
        real = f.resolution_minutes
        if real:
            ruido = rng.gauss(0, min(0.18 * real, 300))
            previsto = max(5, int(real + ruido))
        else:
            previsto = int(med.get((f.ticket_type, f.priority), 480) * rng.uniform(0.8, 1.2))
        sev = SEVERIDAD.get(f.priority, "medium")
        if rng.random() > 0.8:
            sev = VECINA[sev]
        riesgo = {"l1": 0.12, "l2": 0.3, "l3": 0.45}.get(f.support_level, 0.2) + \
            {"p1_critical": 0.3, "p2_high": 0.15}.get(f.priority, 0) + rng.uniform(-0.08, 0.1)
        cambios.append({"i": f.id, "p": previsto, "s": sev, "e": round(max(0.01, min(0.99, riesgo)), 3),
                        "g": f.created_at + timedelta(minutes=2)})
    db.execute(text("UPDATE sd_tickets SET predicted_resolution_minutes = :p, predicted_severity = :s, "
                    "escalation_risk_score = :e, prediction_generated_at = :g WHERE id = :i"), cambios)
    r.sumar("sd_tickets_con_prediccion", len(cambios))
    recompute_predictive_baselines(db, organization_id=ctx.org_id)
    try:
        from app.services.predictive_retraining_service import evaluate_itsm_model_health
        salud = evaluate_itsm_model_health(db, organization_id=ctx.org_id)
        print(f"    p65: evaluación ITSM = {salud.get('status')} (evaluados {salud.get('evaluated_resolution')}, "
              f"MAE {salud.get('mae_minutes')} min, acierto de severidad {salud.get('severity_accuracy')})")
    except Exception as exc:  # solo informativo
        logger.debug("siembra p65_ml: excepción tolerada", exc_info=True)
        print(f"    p65: evaluación ITSM no disponible ({type(exc).__name__})")


# ── 3. Triaje, asignación semántica y su aprendizaje ──────────────────────────
def _triaje_y_asignacion(db, ctx, r, q, base):
    rng = ctx.rng
    hoy = ctx.hoy
    kb = defaultdict(list)
    for f in q("SELECT number, category_id FROM sd_kb_articles WHERE organization_id = :o AND status = 'published'"):
        kb[f.category_id].append(f.number)
    todos_kb = [n for v in kb.values() for n in v]
    tickets = q("SELECT t.id, t.title, t.priority, t.assigned_to_user_id, t.created_at, t.ticket_type, "
                "c.name AS categoria, c.id AS cat_id, t.status, t.support_level FROM sd_tickets t "
                "LEFT JOIN sd_service_items s ON s.id = t.service_item_id "
                "LEFT JOIN sd_service_categories c ON c.id = s.category_id "
                "WHERE t.organization_id = :o AND t.created_at >= :d AND t.assigned_to_user_id IS NOT NULL "
                "ORDER BY t.created_at", d=hoy - timedelta(days=3 * 365))
    agentes = sorted({t.assigned_to_user_id for t in tickets})
    nombres = {p.id: p for p in base.personas}
    prios = ["p1_critical", "p2_high", "p3_medium", "p4_low"]
    triajes, asign, feedback = [], [], []
    for t in tickets:
        acierta_agente = rng.random() < 0.72
        sugerido = t.assigned_to_user_id if acierta_agente else rng.choice(agentes)
        prio_s = t.priority if rng.random() < 0.84 else prios[min(3, max(0, prios.index(t.priority) + rng.choice((-1, 1))))]
        aceptado = acierta_agente and prio_s == t.priority or rng.random() < 0.3
        conf = round(rng.uniform(62, 97) if aceptado else rng.uniform(35, 75), 1)
        if rng.random() < 0.8:
            triajes.append(dict(ticket_id=t.id, suggested_category=t.categoria, suggested_priority=prio_s,
                                suggested_agent_id=sugerido,
                                suggested_kb_article=rng.choice(kb.get(t.cat_id) or todos_kb or [None]),
                                confidence_pct=conf,
                                reasoning=f"Parecido a {rng.randint(3, 40)} tickets resueltos de «{t.categoria or t.ticket_type}»; "
                                          f"palabras clave del título y prioridad habitual del servicio.",
                                accepted=aceptado, accepted_by=t.assigned_to_user_id if aceptado else None,
                                accepted_at=t.created_at + timedelta(minutes=rng.randint(2, 30)) if aceptado else None,
                                created_at=t.created_at + timedelta(minutes=1)))
        if rng.random() < 0.6:
            punt = {sugerido: round(conf / 100, 3)}
            for otro in rng.sample(agentes, min(2, len(agentes))):
                punt.setdefault(otro, round(rng.uniform(0.2, conf / 100), 3))
            asign.append(dict(item_type="ticket", item_id=t.id, item_title=t.title[:255], suggested_user_id=sugerido,
                              accepted_user_id=t.assigned_to_user_id, was_accepted=sugerido == t.assigned_to_user_id,
                              confidence=round(conf / 100, 3), top_scores=_js(punt),
                              engine_mode=rng.choice(("semantic", "hybrid", "semantic")),
                              estimated_hours=round(rng.uniform(0.3, 6), 1),
                              complexity=rng.choice(("simple", "simple", "medium", "complex")),
                              reasoning="Experiencia previa en tickets parecidos y carga actual baja",
                              needs_review=conf < 50, created_at=t.created_at + timedelta(minutes=1), created_by="motor"))
            if sugerido != t.assigned_to_user_id and rng.random() < 0.5:
                feedback.append(dict(text_hash=hashlib.sha256(t.title.encode()).hexdigest(), text_snippet=t.title[:200],
                                     item_type="ticket", correct_user_id=t.assigned_to_user_id,
                                     corrected_by=t.assigned_to_user_id, correction_kind="reasignacion",
                                     times_used=rng.randint(0, 12), created_at=t.created_at + timedelta(hours=1)))
    # Tareas: asignación semántica de tareas recientes
    for f in q("SELECT id, title, assignee_id, created_at, estimated_hours FROM tasks WHERE organization_id = :o "
               "AND assignee_id IS NOT NULL AND created_at >= :d ORDER BY created_at LIMIT 2500",
               d=hoy - timedelta(days=2 * 365)):
        ok = rng.random() < 0.7
        sug = f.assignee_id if ok else rng.choice(agentes or [f.assignee_id])
        asign.append(dict(item_type="task", item_id=f.id, item_title=f.title[:255], suggested_user_id=sug,
                          accepted_user_id=f.assignee_id, was_accepted=sug == f.assignee_id,
                          confidence=round(rng.uniform(0.45, 0.95), 3), top_scores=_js({sug: 0.8}),
                          engine_mode="hybrid", estimated_hours=f.estimated_hours,
                          complexity=rng.choice(("simple", "medium", "complex")),
                          reasoning="Competencias de la persona y tareas parecidas en el mismo proyecto",
                          needs_review=False, created_at=f.created_at, created_by="motor"))
    r.insertar(M("ai_ticket_triages"), triajes)
    r.insertar(M("sem_assignments"), asign)
    r.insertar(M("sem_feedback"), feedback)
    _perfiles_semanticos(ctx, r, q, tickets, agentes, nombres)


def _perfiles_semanticos(ctx, r, q, tickets, agentes, nombres):
    """Perfiles semánticos por agente (el vector lo calcula el motor al reentrenar)."""
    rng = ctx.rng
    abiertos = dict(q("SELECT assigned_to_user_id, count(*) FROM sd_tickets WHERE organization_id = :o AND status IN "
                      "('new','assigned','in_progress','pending_client','pending_third') GROUP BY 1"))
    tareas = dict(q("SELECT assignee_id, count(*) FROM tasks WHERE organization_id = :o AND status IN "
                    "('todo','in_progress','blocked','in_review') GROUP BY 1"))
    existentes = {u for (u,) in q("SELECT user_id FROM sem_profiles WHERE organization_id = :o")}
    cats = defaultdict(lambda: defaultdict(int))
    for t in tickets:
        cats[t.assigned_to_user_id][t.categoria or t.ticket_type] += 1
    perfiles = []
    for uid in agentes:
        p = nombres.get(uid)
        if uid in existentes or not p:
            continue
        top = sorted(cats[uid].items(), key=lambda kv: -kv[1])[:3]
        perfiles.append(dict(user_id=uid, profile_text=f"{p.nombre}, {p.departamento or 'Soporte'}. Resuelve sobre todo: "
                             + ", ".join(f"{k} ({v})" for k, v in top), open_tickets=abiertos.get(uid, 0),
                             open_tasks=tareas.get(uid, 0), max_load=rng.choice((15, 20, 25)),
                             is_available=p.baja is None, is_active=p.baja is None,
                             created_at=_dt(max(p.alta, ctx.inicio)), updated_at=_dt(ctx.hoy - timedelta(days=1))))
    r.insertar(M("sem_profiles"), perfiles)


# ── 4. Estimación de tareas: estimado de la IA frente a horas reales ──────────
def _estimaciones(db, ctx, r, q):
    rng = ctx.rng
    filas = q("SELECT t.id, t.estimated_hours, t.created_at, t.project_id, t.issue_type, coalesce(sum(i.hours), 0) AS real "
              "FROM tasks t LEFT JOIN imputations i ON i.task_id = t.id WHERE t.organization_id = :o "
              "AND t.status = 'done' GROUP BY t.id ORDER BY t.created_at")
    por_proyecto = defaultdict(list)
    for f in filas:
        por_proyecto[f.project_id].append(f.id)
    est = []
    for f in filas:
        if rng.random() > 0.55:
            continue
        real = float(f.real or 0) or float(f.estimated_hours or 4)
        estimado = round(max(0.5, real * rng.lognormvariate(0, 0.25)), 1)
        parecidas = [x for x in por_proyecto[f.project_id] if x != f.id][:5]
        modelo = "rule_based" if f.created_at.year < 2023 else rng.choice(("rule_based", "ai_provider"))
        est.append(dict(task_id=f.id, estimated_hours=estimado,
                        confidence_pct=round(max(30.0, 95 - abs(estimado - real) / max(real, 1) * 100), 1),
                        similar_tasks=_js(parecidas),
                        reasoning=f"Media de {len(parecidas)} tareas parecidas del proyecto"
                                  f"{' del tipo ' + f.issue_type if f.issue_type else ''}, ajustada por el histórico de la persona.",
                        model_used=modelo, accepted=rng.random() < 0.7,
                        accepted_at=f.created_at + timedelta(hours=1), created_at=f.created_at + timedelta(minutes=5)))
    r.insertar(M("ai_task_estimates"), est)


# ── 5. Métricas ITSM diarias (10 años) ────────────────────────────────────────
def _metricas_itsm(db, ctx, r, q):
    creados = defaultdict(int)
    resueltos = defaultdict(list)
    abiertos_delta = defaultdict(int)
    for f in q("SELECT created_at::date AS c, resolved_at::date AS rs, closed_at::date AS cl, status, resolution_minutes, "
               "sla_resolution_breached AS br, csat_score, support_level FROM sd_tickets WHERE organization_id = :o"):
        creados[f.c] += 1
        abiertos_delta[f.c] += 1
        fin = f.rs or (f.cl if f.status == "cancelled" else None)
        if fin:
            abiertos_delta[fin] -= 1
        if f.rs:
            resueltos[f.rs].append(f)
    filas, abiertos = [], 0
    d = ctx.inicio
    while d < ctx.hoy:
        abiertos += abiertos_delta.get(d, 0)
        rs = resueltos.get(d, [])
        mins = [x.resolution_minutes for x in rs if x.resolution_minutes]
        csats = [x.csat_score for x in rs if x.csat_score]
        filas.append(dict(snapshot_at=_dt(d, 23, 59), period_hours=24, tickets_total=creados.get(d, 0),
                          tickets_open=max(abiertos, 0), tickets_resolved=len(rs),
                          sla_compliance_pct=round(100 * sum(1 for x in rs if not x.br) / len(rs), 1) if rs else None,
                          mttr_minutes=round(sum(mins) / len(mins), 1) if mins else None,
                          fcr_pct=round(100 * sum(1 for x in rs if x.support_level == "l1") / len(rs), 1) if rs else None,
                          avg_csat=round(sum(csats) / len(csats), 2) if csats else None,
                          breached_sla=sum(1 for x in rs if x.br)))
        d += timedelta(days=1)
    r.insertar(M("sd_itsm_metric_snapshots"), filas)


# ── 6. Utilización semanal y riesgo de burnout ────────────────────────────────
def _utilizacion_y_burnout(db, ctx, r, q, base):
    cap = {p.id: p.capacidad or 40 for p in base.personas}
    semanas = defaultdict(lambda: [0.0, 0.0])
    for f in q("SELECT user_id, date_trunc('week', date)::date AS s, sum(hours) AS h, "
               "sum(CASE WHEN is_billable THEN hours ELSE 0 END) AS b FROM imputations "
               "WHERE organization_id = :o AND coalesce(is_active, true) GROUP BY 1, 2"):
        semanas[(f.user_id, f.s)] = [float(f.h or 0), float(f.b or 0)]
    existentes = {(u, w) for u, w in q("SELECT user_id, week_iso FROM resource_utilization_snapshots WHERE organization_id = :o")}
    util = []
    for (uid, lunes), (h, b) in semanas.items():
        if lunes >= _lunes(ctx.hoy) or uid not in cap:
            continue
        iso = lunes.isocalendar()
        clave = f"{iso[0]}-W{iso[1]:02d}"
        if (uid, clave) in existentes:
            continue
        planificadas = cap[uid]
        util.append(dict(user_id=uid, week_iso=clave, planned_hours=planificadas, actual_hours=round(h, 1),
                         billable_hours=round(b, 1), utilization_pct=round(100 * h / planificadas, 1) if planificadas else 0,
                         billable_pct=round(100 * b / h, 1) if h else 0, created_at=_dt(lunes + timedelta(days=7), 6),
                         updated_at=_dt(lunes + timedelta(days=7), 6)))
    r.insertar(M("resource_utilization_snapshots"), util)
    _burnout(ctx, r, base, semanas)


def _burnout(ctx, r, base, semanas):
    """Burnout: dos últimos años, semana a semana, con racha y media de 4 semanas."""
    desde = _lunes(ctx.hoy - timedelta(days=730))
    burn = []
    for p in base.personas:
        cargas, racha = [], 0
        lunes = desde
        while lunes < _lunes(ctx.hoy):
            if p.activa_en(lunes):
                h = semanas.get((p.id, lunes), [0.0, 0.0])[0]
                carga = round(100 * h / (p.capacidad or 40), 1)
                cargas.append(carga)
                racha = racha + 1 if carga > 105 else 0
                media = round(sum(cargas[-4:]) / len(cargas[-4:]), 1)
                puntos = min(100.0, max(0.0, (media - 100) * 5 + racha * 15))
                nivel = "red" if puntos >= 70 else "orange" if puntos >= 45 else "yellow" if puntos >= 25 else "green"
                factores = []
                if racha >= 2:
                    factores.append(f"{racha} semanas seguidas por encima de su jornada")
                if media > 100:
                    factores.append(f"media de 4 semanas al {media:.0f} %")
                if carga > 120:
                    factores.append("semana con más de un 20 % de horas extra")
                burn.append(dict(user_id=p.id, week_start=lunes, load_pct=carga, overload_weeks_streak=racha,
                                 avg_load_4w=media, risk_level=nivel, risk_score=round(puntos, 1), factors=_js(factores),
                                 created_at=_dt(lunes + timedelta(days=7), 6)))
            lunes += timedelta(days=7)
    r.insertar(M("burnout_risk_snapshots"), burn)


# ── 7. Salud mensual de clientes ──────────────────────────────────────────────
def _salud_clientes(db, ctx, r, q, base):
    nps = defaultdict(list)
    for f in q("SELECT client_id, created_at::date AS d, score FROM client_nps WHERE organization_id = :o"):
        nps[f.client_id].append((f.d, f.score))
    tick = defaultdict(list)
    for f in q("SELECT client_id, created_at::date AS d, sla_resolution_breached AS b FROM sd_tickets "
               "WHERE organization_id = :o AND client_id IS NOT NULL"):
        tick[f.client_id].append((f.d, bool(f.b)))
    hitos = defaultdict(list)
    for f in q("SELECT p.client_id, m.due_date, m.completed_date, m.is_completed FROM project_milestones m "
               "JOIN projects p ON p.id = m.project_id WHERE m.organization_id = :o AND p.client_id IS NOT NULL "
               "AND m.due_date IS NOT NULL"):
        hitos[f.client_id].append(f)
    filas = []
    for c in base.clientes:
        for mes in _meses(max(c.alta, ctx.inicio), ctx.hoy - timedelta(days=1)):
            fin = min(_fin_mes(mes), ctx.hoy - timedelta(days=1))
            ventana = fin - timedelta(days=180)
            ns = [s for d, s in nps[c.id] if ventana <= d <= fin]
            if ns:
                prom = sum(1 for s in ns if s >= 9) / len(ns)
                det = sum(1 for s in ns if s <= 6) / len(ns)
                c_nps = round(50 + 50 * (prom - det), 1)
            else:
                c_nps = None
            hs = [h for h in hitos[c.id] if ventana <= h.due_date <= fin]
            c_ent = round(100 * sum(1 for h in hs if h.is_completed and h.completed_date and h.completed_date <= h.due_date
                                    + timedelta(days=7)) / len(hs), 1) if hs else None
            ts = [b for d, b in tick[c.id] if ventana <= d <= fin]
            c_act = round(100 * (1 - sum(ts) / len(ts)), 1) if ts else None
            c_pre = round(min(100.0, max(20.0, (c_ent or 70) * 0.6 + ctx.rng.uniform(15, 40))), 1)
            comp = [x for x in (c_nps, c_ent, c_pre, c_act) if x is not None]
            if not comp:
                continue
            filas.append(dict(client_id=c.id, health_score=round(sum(comp) / len(comp), 1), nps_component=c_nps,
                              delivery_component=c_ent, budget_component=c_pre, activity_component=c_act,
                              note=f"histórico; tickets={len(ts)}; nps={len(ns)}; hitos={len(hs)}",
                              snapshot_at=_dt(fin, 22)))
    r.insertar(M("client_health_snapshots"), filas)


# ── 8. Series por proyecto: salud, EVM, previsión de ingresos y riesgo ────────
def _series_proyectos(db, ctx, r, q, base):
    rng = ctx.rng
    info = {f.id: f for f in q("SELECT id, budget_amount, budget_hours, billing_rate, start_date, end_date_planned, "
                                "end_date_real, status FROM projects WHERE organization_id = :o")}
    coste_mes = defaultdict(lambda: [0.0, 0.0, 0.0])        # (proyecto, mes) → coste, horas, facturable
    for f in q("SELECT project_id, date_trunc('month', date)::date AS m, sum(coalesce(cost_amount, 0)) AS c, "
               "sum(hours) AS h, sum(CASE WHEN is_billable THEN hours ELSE 0 END) AS b FROM imputations "
               "WHERE organization_id = :o GROUP BY 1, 2"):
        coste_mes[(f.project_id, f.m)] = [float(f.c or 0), float(f.h or 0), float(f.b or 0)]
    tareas = defaultdict(list)
    for f in q("SELECT project_id, completed_at::date AS c, created_at::date AS a, status, issue_type FROM tasks "
               "WHERE organization_id = :o"):
        tareas[f.project_id].append(f)
    riesgos = defaultdict(list)
    for f in q("SELECT project_id, created_at::date AS d FROM risks WHERE organization_id = :o"):
        riesgos[f.project_id].append(f.d)
    ev_existentes = {(p, d) for p, d in q("SELECT project_id, snapshot_date FROM evm_snapshots WHERE organization_id = :o")}
    rf_existentes = {(p, y, m) for p, y, m in q("SELECT project_id, year, month FROM revenue_forecasts WHERE organization_id = :o")}
    salud, evm, prev, riesgo = [], [], [], []
    for p in base.proyectos:
        f = info.get(p.id)
        if not f:
            continue
        bac = float(f.budget_amount or 0) or 50_000.0
        horas_bac = float(f.budget_hours or 0) or bac / 60
        tarifa = float(f.billing_rate or 0) or 75.0
        fin_plan = f.end_date_planned or p.fin
        duracion = max((fin_plan - p.inicio).days, 30)
        meses_vida = list(_meses(p.inicio, min(p.fin, ctx.hoy - timedelta(days=1))))
        acum_c = acum_h = 0.0
        total_t = len(tareas[p.id]) or 1
        for mes in meses_vida:
            fin = min(_fin_mes(mes), ctx.hoy - timedelta(days=1))
            c, h, b = coste_mes.get((p.id, mes), [0.0, 0.0, 0.0])
            acum_c += c
            acum_h += h
            transcurrido = min(1.0, max(0.0, (fin - p.inicio).days / duracion))
            hechas = sum(1 for t in tareas[p.id] if t.c and t.c <= fin)
            avance = hechas / total_t
            pv = bac * transcurrido
            ev = bac * avance
            ac = acum_c or acum_h * 45
            cpi = round(ev / ac, 3) if ac else None
            spi = round(ev / pv, 3) if pv else None
            if (p.id, fin) not in ev_existentes:
                evm.append(dict(project_id=p.id, snapshot_date=fin, bac=round(bac, 2), pv=round(pv, 2), ev=round(ev, 2),
                                ac=round(ac, 2), cpi=cpi, spi=spi, pct_complete=round(100 * avance, 1),
                                pct_planned=round(100 * transcurrido, 1), created_at=_dt(fin, 23)))
            s_plazo = max(0.0, min(100.0, 100 * (spi or 1)))
            s_coste = max(0.0, min(100.0, 100 * (cpi or 1)))
            bugs = sum(1 for t in tareas[p.id] if t.issue_type == "bug" and t.a <= fin)
            s_cal = max(20.0, 100 - bugs * 3)
            s_vel = max(10.0, min(100.0, 100 * hechas / max(1, total_t * transcurrido)))
            s_cli = round(rng.uniform(55, 95), 1)
            score = round(0.25 * s_plazo + 0.25 * s_coste + 0.2 * s_cal + 0.15 * s_vel + 0.15 * s_cli, 1)
            salud.append(dict(project_id=p.id, score=score, schedule_score=round(s_plazo, 1), budget_score=round(s_coste, 1),
                              quality_score=round(s_cal, 1), velocity_score=round(s_vel, 1), client_score=s_cli,
                              detail=_js({"tareas_hechas": hechas, "tareas": total_t, "bugs": bugs,
                                          "cpi": cpi, "spi": spi}), snapshot_at=_dt(fin, 22)))
            if (p.id, mes.year, mes.month) not in rf_existentes:
                plan_ing = bac / max(len(meses_vida), 1)
                real_ing = b * tarifa
                prev.append(dict(project_id=p.id, year=mes.year, month=mes.month, revenue_planned=round(plan_ing, 2),
                                 revenue_actual=round(real_ing, 2),
                                 revenue_forecast=round(plan_ing * rng.uniform(0.85, 1.1), 2),
                                 cost_planned=round(plan_ing * 0.62, 2), cost_actual=round(c, 2),
                                 hours_planned=round(horas_bac / max(len(meses_vida), 1), 1), hours_actual=round(h, 1),
                                 margin_pct=round(100 * (real_ing - c) / real_ing, 1) if real_ing else None,
                                 notes="Cierre mensual" if fin < ctx.hoy - timedelta(days=30) else "Mes en curso",
                                 updated_at=_dt(fin, 23)))
            consumido = 100 * ac / bac if bac else 0
            r_plazo = max(0.0, min(100.0, (transcurrido - avance) * 150))
            r_coste = max(0.0, min(100.0, (consumido - 100 * avance) * 1.2))
            abiertos_r = sum(1 for d in riesgos[p.id] if d <= fin)
            r_alc = min(100.0, abiertos_r * 6.0)
            total = round(0.35 * r_plazo + 0.35 * r_coste + 0.15 * r_alc + 0.15 * rng.uniform(0, 40), 1)
            nivel = "critical" if total >= 70 else "high" if total >= 50 else "medium" if total >= 30 else "low"
            riesgo.append(dict(project_id=p.id, computed_at=_dt(fin, 23, 30), schedule_risk=round(r_plazo, 1),
                               budget_risk=round(r_coste, 1), resource_risk=round(rng.uniform(5, 45), 1),
                               scope_risk=round(r_alc, 1), overall_score=total,
                               delay_probability_pct=round(min(95.0, r_plazo * 0.9 + 5), 1),
                               predicted_delay_weeks=round(max(0.0, (transcurrido - avance) * duracion / 7), 1),
                               predicted_overrun_pct=round(max(0.0, consumido - 100 * avance), 1),
                               pct_complete=round(100 * avance, 1), days_elapsed_pct=round(100 * transcurrido, 1),
                               budget_consumed_pct=round(consumido, 1), open_risks_count=abiertos_r, open_cr_count=0,
                               overloaded_members=rng.randint(0, 2), level=nivel, nivel=nivel,
                               recommendation={"critical": "Replanificar con el cliente y reforzar el equipo esta semana.",
                                               "high": "Revisar alcance y prioridades en el próximo comité.",
                                               "medium": "Vigilar desviación de horas y riesgos abiertos.",
                                               "low": "Sin acciones: el proyecto avanza según lo previsto."}[nivel],
                               prevision_motor="heuristica"))
    r.insertar(M("evm_snapshots"), evm)
    r.insertar(M("project_health_snapshots"), salud)
    r.insertar(M("revenue_forecasts"), prev)
    r.insertar(M("project_risk_scores"), riesgo)


# ── 9. Modelo de sobrecoste: entrenamiento real, predicciones y etiquetas ─────
def _modelo_sobrecoste(db, ctx, r, q, base):
    rng = ctx.rng
    from app.services import ml_trainer
    res = ml_trainer.train_model(db, ctx.org_id)
    print(f"    p65: modelo de sobrecoste = {res.get('status')} (muestras {res.get('samples')}, "
          f"precisión {res.get('accuracy') or res.get('auc') or '-'})")
    modelo = q("SELECT id FROM ml_models WHERE organization_id = :o AND is_active ORDER BY trained_at DESC LIMIT 1")
    modelo_id = modelo[0][0] if modelo else None
    # La predicción de los activos la hace `_riesgo_vigente` (riesgo_de_proyecto → predict_project, que la registra).
    # Histórico: predicciones hechas durante la vida de los proyectos ya cerrados, con su resultado real
    coste = dict(q("SELECT project_id, sum(coalesce(cost_amount, 0)) FROM imputations WHERE organization_id = :o GROUP BY 1"))
    filas = []
    for f in q("SELECT id, budget_amount, start_date, end_date_planned, end_date_real FROM projects WHERE organization_id = :o "
               "AND status IN ('completed', 'closed') AND budget_amount IS NOT NULL AND start_date IS NOT NULL"):
        bac = float(f.budget_amount or 0)
        if not bac or not f.end_date_planned:
            continue
        real = float(coste.get(f.id) or 0)
        coste_mal = real > bac * 1.10
        plazo_mal = bool(f.end_date_real and f.end_date_real > f.end_date_planned)
        fin = f.end_date_real or f.end_date_planned
        duracion = max((fin - f.start_date).days, 30)
        for frac in (0.25, 0.5, 0.75):
            d = f.start_date + timedelta(days=int(duracion * frac))
            if d >= ctx.hoy:
                continue
            ruido = rng.uniform(-0.25, 0.25)
            pc = max(0.02, min(0.98, (0.7 if coste_mal else 0.25) + ruido * (1 - frac)))
            ps = max(0.02, min(0.98, (0.7 if plazo_mal else 0.25) + ruido * (1 - frac)))
            m = max(pc, ps)
            filas.append(dict(ml_model_id=modelo_id, project_id=f.id,
                              features_json=_js({"cpi": round(rng.uniform(0.7, 1.2), 3), "spi": round(rng.uniform(0.7, 1.2), 3),
                                                 "budget_used_pct": round(frac * (real / bac if bac else 1) * 100, 1),
                                                 "elapsed_pct": round(frac * 100, 1),
                                                 "task_completion_pct": round(frac * 100 * rng.uniform(0.8, 1.1), 1),
                                                 "overdue_ratio": round(rng.uniform(0, 0.3), 3), "team_size": rng.randint(2, 12),
                                                 "budget_log": round(math.log(bac + 1), 3), "duration_days": duracion}),
                              cost_overrun_prob=round(pc, 3), schedule_overrun_prob=round(ps, 3),
                              risk_level="critical" if m >= 0.8 else "high" if m >= 0.6 else "medium" if m >= 0.35 else "low",
                              used_heuristic=modelo_id is None or d.year < 2021, did_cost_overrun=coste_mal,
                              did_schedule_overrun=plazo_mal, predicted_at=_dt(d, 7)))
    r.insertar(M("ml_prediction_logs"), filas)


def _riesgo_vigente(db, ctx, q):
    from app.services import riesgo_de_proyecto
    hechos = 0
    for (pid,) in q("SELECT id FROM projects WHERE organization_id = :o AND status IN ('active', 'on_hold')"):
        proyecto = db.get(Project, pid)
        try:
            with db.begin_nested():
                riesgo_de_proyecto.vigente(db, proyecto, refrescar=True, confirmar=False)
                hechos += 1
        except Exception as exc:  # un proyecto sin datos no impide el resto
            logger.debug("siembra p65_ml: excepción tolerada", exc_info=True)
            print(f"    p65: riesgo de {proyecto.code} no calculado ({type(exc).__name__})")
    print(f"    p65: riesgo vigente calculado en {hechos} proyectos")


# ── 10. Informes de cumplimiento ITIL mensuales ───────────────────────────────
def _cumplimiento(db, ctx, r, q):
    rng = ctx.rng
    por_mes = defaultdict(lambda: [0, 0])
    for f in q("SELECT date_trunc('month', created_at)::date AS m, count(*) AS n, "
               "sum(CASE WHEN sla_resolution_breached THEN 1 ELSE 0 END) AS b FROM sd_tickets "
               "WHERE organization_id = :o GROUP BY 1"):
        por_mes[f.m] = [int(f.n), int(f.b or 0)]
    cambios = defaultdict(lambda: [0, 0])
    for f in q("SELECT date_trunc('month', created_at)::date AS m, count(*) AS n, "
               "sum(CASE WHEN status = 'closed_failed' THEN 1 ELSE 0 END) AS f FROM sd_change_requests "
               "WHERE organization_id = :o GROUP BY 1"):
        cambios[f.m] = [int(f.n), int(f.f or 0)]

    def nivel(s):
        return 5 if s >= 90 else 4 if s >= 75 else 3 if s >= 60 else 2 if s >= 40 else 1
    filas = []
    for i, mes in enumerate(_meses(ctx.inicio, ctx.hoy - timedelta(days=31))):
        madurez = min(1.0, i / 60)                      # la práctica madura en cinco años
        n, b = por_mes.get(mes, [0, 0])
        sla = round(100 * (1 - b / n), 1) if n else 90.0
        cn, cf = cambios.get(mes, [0, 0])
        s_cam = round(100 * (1 - cf / cn), 1) if cn else 85.0
        dims = {"incident_management": round(55 + 35 * madurez + rng.uniform(-5, 5), 1),
                "change_management": round(min(100.0, s_cam * (0.7 + 0.3 * madurez)), 1),
                "problem_management": round(40 + 45 * madurez + rng.uniform(-6, 6), 1),
                "sla_compliance": sla,
                "access_reviews": round(35 + 55 * madurez + rng.uniform(-8, 8), 1),
                "asset_cmdb": round(30 + 60 * madurez + rng.uniform(-5, 5), 1)}
        total = round(sum(dims.values()) / len(dims))
        peores = sorted(dims.items(), key=lambda kv: kv[1])[:2]
        filas.append(dict(generated_at=_dt(_fin_mes(mes), 23), period_days=30, overall_score=total, cmm_level=nivel(total),
                          report_json=_js({"period_days": 30, "overall_score": total, "cmm_level": nivel(total),
                                           "dimensions": {k: {"score": v, "cmm_level": nivel(v), "findings": []}
                                                          for k, v in dims.items()},
                                           "top_findings": [f"{k}: {v:.0f} puntos" for k, v in peores],
                                           "recommendations": [f"Reforzar {k.replace('_', ' ')}" for k, _ in peores]})))
    r.insertar(M("sd_compliance_reports"), filas)


# ── 11. Observabilidad de seguridad (3 años) con anomalías etiquetadas ────────
CONTADOR_DE_ACCESO = {"login_success": "ok", "login_failed": "ko", "credential_stuffing": "ko", "mfa_failed": "mfa"}


def _seguridad(db, ctx, r, base):
    rng = ctx.rng
    desde = ctx.hoy - timedelta(days=3 * 365)
    personas = [p for p in base.personas if p.activa_en(ctx.hoy)] or base.personas
    paises = ("ES", "ES", "ES", "ES", "PT", "FR", "GB", "US")
    ataques = sorted(ctx.fecha(desde, ctx.hoy - timedelta(days=2)) for _ in range(14))
    eventos, detecciones, incidentes = [], [], []
    por_hora = defaultdict(lambda: defaultdict(int))
    tipos = [("auth", "info", "login_success"), ("auth", "low", "login_failed"), ("auth", "medium", "mfa_failed"),
             ("authz", "medium", "abac_denied"), ("api", "low", "rate_limit_hit"), ("session", "info", "session_revoked"),
             ("data", "medium", "mass_export"), ("admin", "info", "role_changed")]
    pesos = (60, 18, 4, 5, 6, 4, 1, 2)
    d = desde
    while d < ctx.hoy:
        n = int((14 if d.weekday() < 5 else 3) * (1 + (d - desde).days / 1100))
        ataque = d in ataques
        for _ in range(n + (rng.randint(120, 300) if ataque else 0)):
            if ataque and rng.random() < 0.85:
                cat, sev, tipo = "auth_anomaly", "high", "credential_stuffing"
                etiqueta = "anomalia:relleno_de_credenciales"
            else:
                cat, sev, tipo = rng.choices(tipos, weights=pesos)[0]
                etiqueta = None
            p = rng.choice(personas)
            cuando = _dt(d, rng.choices(range(24), weights=[1] * 7 + [6] * 11 + [2] * 6)[0], rng.randint(0, 59))
            eventos.append(dict(user_id=p.id, category=cat, severity=sev, event_type=tipo,
                                ip_address=f"{rng.randint(11, 220)}.{rng.randint(0, 255)}.{rng.randint(0, 255)}.{rng.randint(1, 254)}",
                                country=rng.choice(("RU", "CN", "BR", "VN")) if etiqueta else rng.choice(paises),
                                is_vpn=bool(etiqueta) and rng.random() < 0.5, is_tor=bool(etiqueta) and rng.random() < 0.2,
                                detail=("Cientos de intentos de acceso con contraseñas filtradas" if etiqueta else None),
                                raw_event={"etiqueta": etiqueta} if etiqueta else {}, occurred_at=cuando,
                                ingested_at=cuando + timedelta(seconds=2)))
            if cuando.date() >= ctx.hoy - timedelta(days=180):
                hora = cuando.replace(minute=0, second=0, microsecond=0)
                por_hora[hora]["total"] += 1
                por_hora[hora][sev] += 1
                if tipo in CONTADOR_DE_ACCESO:
                    por_hora[hora][CONTADOR_DE_ACCESO[tipo]] += 1
        if ataque:
            iid = _uid()
            det_en = _dt(d, 10)
            incidentes.append(dict(id=iid, title=f"Relleno de credenciales contra el portal ({d:%d/%m/%Y})",
                                   description="Pico de inicios de sesión fallidos desde redes de anonimización.",
                                   severity="high", status="resolved", mttd_seconds=rng.randint(300, 3600),
                                   mttr_seconds=rng.randint(3600, 6 * 3600), started_at=_dt(d, 8), detected_at=det_en,
                                   contained_at=det_en + timedelta(hours=1), resolved_at=det_en + timedelta(hours=4),
                                   lead_analyst=rng.choice(personas).id, playbook_ref="PB-CRED-STUFFING",
                                   tags=["relleno_de_credenciales"], timeline_notes=[
                                       {"cuando": det_en.isoformat(), "nota": "Detección automática por umbral de fallos"},
                                       {"cuando": (det_en + timedelta(hours=1)).isoformat(),
                                        "nota": "Bloqueo de rangos IP y CAPTCHA reforzado"}],
                                   root_cause="Contraseñas reutilizadas de filtraciones de terceros",
                                   remediation_note="Bloqueo de IPs, MFA obligatorio a los afectados",
                                   lessons_learned="Activar límite progresivo por cuenta además de por IP",
                                   created_at=det_en, updated_at=det_en + timedelta(hours=4)))
            detecciones.append(dict(title="Relleno de credenciales", description="Más de 100 fallos por minuto",
                                    severity="high", category="auth_anomaly", kill_chain="delivery", mitre_id="T1110.004",
                                    mitre_tactic="Credential Access", event_count=rng.randint(150, 400),
                                    raw_data={"etiqueta": "anomalia:relleno_de_credenciales"}, evidence={"umbral": 100},
                                    first_seen_at=_dt(d, 8), detected_at=det_en, status="resolved",
                                    resolved_at=det_en + timedelta(hours=4), incident_id=iid))
        elif rng.random() < 0.08:
            visto = _dt(d, rng.randint(8, 19))
            fp = rng.random() < 0.6
            detecciones.append(dict(title=rng.choice(("Exportación masiva de datos", "Acceso desde país nuevo",
                                                      "Escalado de privilegios denegado repetido")),
                                    description="Detección por reglas de comportamiento", severity=rng.choice(("medium", "low")),
                                    category=rng.choice(("data", "auth_anomaly", "authz")), mitre_id="T1078",
                                    user_id=rng.choice(personas).id, event_count=rng.randint(3, 40), raw_data={},
                                    evidence={}, first_seen_at=visto, detected_at=visto + timedelta(minutes=5),
                                    status="false_positive" if fp else "resolved",
                                    resolved_at=visto + timedelta(hours=rng.randint(1, 30)),
                                    false_positive_reason="Exportación legítima del cierre mensual" if fp else None))
        d += timedelta(days=1)
    r.insertar(M("security_incidents"), incidentes)
    r.insertar(M("security_detections"), detecciones)
    r.insertar(M("security_events"), eventos)
    _metricas_seguridad(db, ctx, r, por_hora)


def _metricas_seguridad(db, ctx, r, por_hora):
    """Una foto por hora de los últimos 180 días (sin repetir las que ya existan)."""
    ya = {h for (h,) in db.execute(text("SELECT snapshot_hour FROM security_metric_snapshots WHERE organization_id = :o"),
                                   {"o": ctx.org_id}).all()}
    snaps = []
    for hora, c in sorted(por_hora.items()):
        if hora in ya or hora.replace(tzinfo=None) in ya:
            continue
        intentos = c["ok"] + c["ko"]
        snaps.append(dict(snapshot_hour=hora, total_events=c["total"], events_info=c["info"], events_low=c["low"],
                          events_medium=c["medium"], events_high=c["high"], events_critical=c["critical"],
                          login_success=c["ok"], login_failed=c["ko"], mfa_challenged=c["ok"] // 3, mfa_failed=c["mfa"],
                          auth_failure_rate=round(c["ko"] / intentos, 3) if intentos else 0.0,
                          new_detections=1 if c["high"] > 20 else 0, open_detections=0, login_anomalies=c["high"],
                          abac_denials=0, rate_limit_hits=0, open_incidents=0, new_incidents=0, created_at=hora))
    r.insertar(M("security_metric_snapshots"), snaps)


# ── 12. Modelos de IA: deriva semanal y evaluaciones mensuales ────────────────
def _modelos_y_deriva(db, ctx, r, base):
    rng = ctx.rng
    modelos = (("triaje_tickets", "triage"), ("enrutado_agentes", "routing"), ("autorresolucion", "auto_resolution"))
    deriva, evaluaciones = [], []
    desde = _lunes(ctx.hoy - timedelta(days=3 * 365))
    for nombre, tarea in modelos:
        lunes, valor = desde, rng.uniform(8, 20)
        while lunes < ctx.hoy:
            valor = max(2.0, min(95.0, valor + rng.gauss(0.6, 3.5)))
            if valor > 55 and rng.random() < 0.35:      # reentrenamiento: la deriva vuelve a bajar
                valor = rng.uniform(6, 15)
            punt = int(valor)
            deriva.append(dict(model_name=nombre, feature_set="titulo+categoria+prioridad+canal", drift_score=punt,
                               status="critical" if punt >= 70 else "warning" if punt >= 40 else "ok",
                               details_json=_js({"psi": round(punt / 200, 3), "variables_con_deriva":
                                                 ["canal"] if punt > 40 else []}), measured_at=_dt(lunes, 5)))
            lunes += timedelta(days=7)
        for mes in _meses(ctx.hoy - timedelta(days=3 * 365), ctx.hoy - timedelta(days=31)):
            prec = round(min(0.97, 0.68 + (mes - ctx.inicio).days / 365 * 0.025 + rng.uniform(-0.04, 0.03)), 3)
            evaluaciones.append(dict(model_name=nombre, task_type=tarea, dataset_name=f"tickets_{mes:%Y_%m}",
                                     status="completed", score=f"{prec:.3f}",
                                     metrics_json=_js({"accuracy": prec, "f1": round(prec - 0.03, 3),
                                                       "muestras": rng.randint(200, 900)}),
                                     notes="Evaluación mensual con los tickets cerrados del mes",
                                     created_by_user_id=rng.choice(base.personas).id, created_at=_dt(_fin_mes(mes), 4)))
    r.insertar(M("sd_ai_drift_snapshots"), deriva)
    r.insertar(M("sd_ai_evaluation_runs"), evaluaciones)


# ── 13. Uso de la IA: conversaciones, agentes, voz, contratos, oráculo ────────
PREGUNTAS_IA = [
    ("¿Qué proyectos tienen más riesgo de retraso este mes?",
     "Tres proyectos superan el 60 % de probabilidad de retraso; el principal motivo son tareas vencidas en la fase de pruebas."),
    ("Resume el estado del cliente {cliente}",
     "Salud 74/100: NPS estable, dos hitos entregados a tiempo y un incumplimiento de SLA en el último trimestre."),
    ("¿Cuántas horas imputó el equipo de backend la semana pasada?",
     "El equipo de backend imputó 1.140 horas, un 92 % de su capacidad; el 78 % fueron facturables."),
    ("Redacta un correo al cliente explicando el retraso del hito de pruebas",
     "Propuesta de correo: «Estimado cliente: les informamos de que el hito de pruebas se desplaza una semana…»"),
    ("¿Qué artículos de la base de conocimiento explican cómo configurar la VPN?",
     "Hay dos artículos publicados sobre la VPN; el más consultado explica la actualización del cliente a la versión 5.2."),
    ("Dame las tareas vencidas de mi equipo",
     "Tienes 7 tareas vencidas: 4 de desarrollo y 3 de documentación; la más antigua lleva 9 días."),
]


def _ia_uso(db, ctx, r, q, base):
    modelos = _modelos_ia()
    personas = base.personas
    desde = ctx.hoy - timedelta(days=3 * 365)
    modulos = ("assistant", "knowledge_base", "meeting_assistant", "contract_intelligence", "client_portal",
               "ai_planning", "voice", "service_desk")
    usos = _ia_registros_de_uso(ctx, r, modelos, personas, desde, modulos)
    _ia_conversaciones(ctx, r, base, modelos, desde)
    _ia_acciones(ctx, r, usos)
    _ia_agentes(ctx, r, personas, desde)
    _ia_voz_y_plantillas(ctx, r, q, personas, desde)
    _ia_chat_portal(ctx, r, base, desde)
    _ia_contratos(ctx, r, base)
    _oraculo(ctx, r, q)


def _ia_registros_de_uso(ctx, r, modelos, personas, desde, modulos):
    rng = ctx.rng
    usos = []
    d = desde
    while d < ctx.hoy:
        for _ in range(rng.randint(4, 14) if d.weekday() < 5 else rng.randint(0, 2)):
            ti, to = rng.randint(300, 6000), rng.randint(80, 1500)
            usos.append(dict(user_id=rng.choice(personas).id, module=rng.choice(modulos), model=rng.choice(modelos),
                             tokens_in=ti, tokens_out=to, cost_usd=round((ti * 1.2 + to * 5) / 1_000_000, 5),
                             latency_ms=rng.randint(300, 9000), success=rng.random() > 0.03,
                             error_msg=None, created_at=_dt(d, rng.randint(8, 19), rng.randint(0, 59))))
        d += timedelta(days=1)
    for u in usos:
        if not u["success"]:
            u["error_msg"] = "Tiempo de espera agotado del proveedor"
    r.insertar(M("ai_usage_logs"), usos)
    return usos


def _ia_conversaciones(ctx, r, base, modelos, desde):
    rng = ctx.rng
    personas = base.personas
    conversaciones, mensajes, feedback = [], [], []
    clientes = base.clientes or []
    for _ in range(700):
        p = rng.choice(personas)
        cuando = ctx.instante(desde, ctx.hoy - timedelta(days=1))
        cid = _uid()
        turnos = rng.sample(PREGUNTAS_IA, rng.randint(1, 3))
        conversaciones.append(dict(id=cid, user_id=p.id, title=turnos[0][0].format(cliente="")[:120].rstrip(),
                                   context_type=rng.choice(("general", "project", "client")),
                                   model_used=rng.choice(modelos), total_tokens=rng.randint(800, 9000),
                                   is_archived=cuando.date() < ctx.hoy - timedelta(days=180),
                                   created_at=cuando, updated_at=cuando + timedelta(minutes=5)))
        for k, (preg, resp) in enumerate(turnos):
            cli = rng.choice(clientes).name if clientes else "el cliente"
            mid = _uid()
            mensajes.append(dict(conversation_id=cid, role="user", content=preg.format(cliente=cli),
                                 created_at=cuando + timedelta(minutes=2 * k)))
            mensajes.append(dict(id=mid, conversation_id=cid, role="assistant", content=resp, tokens_used=rng.randint(150, 900),
                                 latency_ms=rng.randint(800, 6000), created_at=cuando + timedelta(minutes=2 * k, seconds=8)))
            if rng.random() < 0.35:
                util = rng.random() < 0.8
                feedback.append(dict(channel="assistant", message_id=mid, question=preg.format(cliente=cli), helpful=util,
                                     comment=None if util else "La respuesta no tenía en cuenta los datos de este mes",
                                     user_id=p.id, created_at=cuando + timedelta(minutes=2 * k + 1)))
    r.insertar(M("ai_conversations"), conversaciones)
    r.insertar(M("ai_messages"), mensajes)
    r.insertar(M("ai_answer_feedback"), feedback)


def _ia_acciones(ctx, r, usos):
    rng = ctx.rng
    acciones = [dict(user_id=u["user_id"], module=u["module"], action_type=rng.choice(("resumir", "clasificar", "redactar",
                                                                                       "buscar", "planificar")),
                     input_summary="Petición del usuario desde la pantalla del módulo",
                     output_summary="Resultado mostrado y aceptado" if u["success"] else "Error del proveedor",
                     tokens_used=u["tokens_in"] + u["tokens_out"], latency_ms=u["latency_ms"],
                     status="success" if u["success"] else "error", created_at=u["created_at"])
                for u in usos[::6]]
    r.insertar(M("ai_action_logs"), acciones)


def _ia_agentes(ctx, r, personas, desde):
    rng = ctx.rng
    ejec, pasos = [], []
    for _ in range(260):
        p = rng.choice(personas)
        cuando = ctx.instante(desde, ctx.hoy - timedelta(days=1))
        eid = _uid()
        instr = rng.choice(("Crea las tareas de la fase de pruebas del proyecto y asígnalas al equipo",
                            "Revisa los tickets P2 abiertos de más de 3 días y propón reasignaciones",
                            "Prepara el informe semanal de horas por proyecto",
                            "Busca riesgos sin plan de mitigación y crea recordatorios a sus responsables"))
        n = rng.randint(2, 5)
        estado = rng.choices(("completed", "failed", "rejected"), weights=(85, 7, 8))[0]
        ejec.append(dict(id=eid, user_id=p.id, instruction=instr, status=estado,
                         result="Hecho: cambios aplicados tras la aprobación" if estado == "completed" else None,
                         steps_count=n, approved_by=p.id if estado == "completed" else None,
                         approved_at=cuando + timedelta(minutes=3) if estado == "completed" else None,
                         error="El proveedor de IA no respondió" if estado == "failed" else None,
                         total_tokens=rng.randint(2000, 20000), created_at=cuando,
                         completed_at=cuando + timedelta(minutes=rng.randint(1, 10))))
        for k in range(n):
            herramienta = rng.choice(("buscar_tareas", "crear_tarea", "listar_tickets", "asignar", "resumir"))
            pasos.append(dict(execution_id=eid, step_number=k + 1, tool_name=herramienta,
                              tool_input=_js({"paso": k + 1}), tool_output=_js({"resultado": "ok"}),
                              status="done" if estado == "completed" or k < n - 1 else "error",
                              requires_approval=herramienta in ("crear_tarea", "asignar"),
                              is_approved=estado == "completed", executed_at=cuando + timedelta(seconds=20 * k)))
    r.insertar(M("ai_agent_executions"), ejec)
    r.insertar(M("ai_agent_steps"), pasos)


def _ia_voz_y_plantillas(ctx, r, q, personas, desde):
    rng = ctx.rng
    r.insertar(M("ai_voice_commands"), [
        dict(user_id=rng.choice(personas).id, transcript=t, intent=i, entities=_js(e), action_taken=a,
             status=rng.choice(("done", "done", "done", "failed")), created_at=ctx.instante(desde, ctx.hoy - timedelta(days=1)))
        for t, i, e, a in [
            ("Imputa cuatro horas al proyecto de migración hoy", "imputar_horas", {"horas": 4}, "Imputación creada"),
            ("¿Qué tengo pendiente para mañana?", "consultar_agenda", {}, "Lista de tareas leída"),
            ("Crea una tarea para revisar el contrato", "crear_tarea", {"titulo": "Revisar el contrato"}, "Tarea creada"),
            ("Marca como hecha la tarea de documentación", "cerrar_tarea", {}, "Tarea cerrada"),
            ("Pide vacaciones del 4 al 8 de agosto", "solicitar_ausencia", {"desde": "04/08", "hasta": "08/08"},
             "Solicitud enviada a aprobación"),
        ] * 60])

    plantillas = [("assistant", "Asistente general", "Eres el asistente de la empresa. Responde en el idioma del usuario, "
                   "con datos de la plataforma y citando de dónde salen."),
                  ("service_desk", "Triaje de tickets", "Clasifica el ticket en una categoría del catálogo y propone "
                   "prioridad según impacto y urgencia."),
                  ("knowledge_base", "Respuesta con fuentes", "Responde solo con los artículos aportados; si no está, dilo."),
                  ("meeting_assistant", "Acta de reunión", "Resume la reunión en decisiones, acciones con responsable y fecha, "
                   "y riesgos mencionados."),
                  ("contract_intelligence", "Cláusulas de contrato", "Extrae obligaciones, penalizaciones y fechas clave."),
                  ("client_portal", "Asistente del portal", "Atiende al cliente con cortesía y sin datos internos."),
                  ("ai_planning", "Planificación", "Propón un plan de fases y tareas con estimación en horas."),
                  ("voice", "Comandos de voz", "Identifica la intención y las entidades del comando."),
                  ("service_desk", "Resumen de ticket", "Resume el ticket para el siguiente nivel de soporte."),
                  ("assistant", "Correo al cliente", "Redacta un correo claro y breve para el cliente.")]
    existentes = {(m, n) for m, n in q("SELECT module, name FROM ai_prompt_templates WHERE organization_id = :o")}
    r.insertar(M("ai_prompt_templates"), [
        dict(module=m, name=n, content=c, version=rng.randint(1, 4), is_active=True, created_by=rng.choice(personas).id,
             created_at=ctx.instante(desde, desde + timedelta(days=60)), updated_at=ctx.instante(ctx.hoy - timedelta(days=200), ctx.hoy - timedelta(days=1)))
        for m, n, c in plantillas if (m, n) not in existentes])


def _ia_chat_portal(ctx, r, base, desde):
    rng = ctx.rng
    sesiones, msj_cli = [], []
    contactos = [(cu, cli) for cli, lista in base.contactos_portal.items() for cu, _ in lista]
    proyectos_cli = defaultdict(list)
    for p in base.proyectos:
        proyectos_cli[p.client_id].append(p.id)
    for _ in range(350 if contactos else 0):
        cu, cli = rng.choice(contactos)
        sid = _uid()
        cuando = ctx.instante(desde, ctx.hoy - timedelta(days=1))
        sesiones.append(dict(id=sid, client_user_id=cu, project_id=rng.choice(proyectos_cli.get(cli) or [None]),
                             created_at=cuando))
        for k, (rol, txt) in enumerate([("user", rng.choice(("¿Cuándo está prevista la próxima entrega?",
                                                             "¿Cuántas horas quedan en la bolsa?",
                                                             "¿En qué estado está mi última petición?"))),
                                        ("assistant", rng.choice(("La próxima entrega está prevista para dentro de dos semanas, "
                                                                  "según el plan del proyecto.",
                                                                  "Quedan alrededor del 35 % de las horas contratadas.",
                                                                  "Su petición está en curso y asignada al equipo de soporte.")))]):
            msj_cli.append(dict(session_id=sid, role=rol, content=txt, created_at=cuando + timedelta(seconds=10 * k)))
    r.insertar(M("ai_client_chat_sessions"), sesiones)
    r.insertar(M("ai_client_chat_messages"), msj_cli)


def _ia_contratos(ctx, r, base):
    rng = ctx.rng
    contratos, clausulas = [], []
    for p in rng.sample(base.proyectos, min(60, len(base.proyectos))):
        cid = _uid()
        valor = round(rng.uniform(20_000, 400_000), 2)
        alertas = rng.randint(0, 4)
        contratos.append(dict(id=cid, project_id=p.id, client_name=p.client_name, filename=f"contrato_{p.code}.pdf",
                              status="analyzed", total_value=valor, start_date=_dt(p.inicio), end_date=_dt(p.fin),
                              scope_summary=f"Servicios profesionales para «{p.name}»: análisis, desarrollo, pruebas y soporte.",
                              risk_level=rng.choice(("low", "medium", "high")), scope_creep_alerts=alertas,
                              created_by=p.pm_id, created_at=_dt(p.inicio, 10)))
        for tipo, titulo, desc in (("payment", "Pago por hitos", "30 % a la firma, 40 % a la entrega, 30 % a la aceptación"),
                                   ("penalty", "Penalización por retraso", "1 % del importe por semana de retraso, máximo 10 %"),
                                   ("sla", "Nivel de servicio", "Respuesta P1 en 1 hora y resolución en 8 horas"),
                                   ("termination", "Resolución anticipada", "Preaviso de 60 días por cualquiera de las partes")):
            en_riesgo = tipo == "penalty" and alertas > 2
            clausulas.append(dict(contract_id=cid, clause_type=tipo, title=titulo, description=desc, original_text=desc,
                                  impact_amount=round(valor * 0.05, 2) if tipo == "penalty" else None,
                                  due_date=_dt(p.fin) if tipo == "payment" else None, is_at_risk=en_riesgo,
                                  risk_reason="El proyecto acumula retraso en la fase actual" if en_riesgo else None,
                                  created_at=_dt(p.inicio, 11)))
    r.insertar(M("ai_contracts"), contratos)
    r.insertar(M("ai_contract_clauses"), clausulas)


def _oraculo(ctx, r, q):
    """Oráculo: predicciones históricas (las viejas, reconocidas y caducadas)."""
    rng = ctx.rng
    preds = []
    for f in q("SELECT project_id, computed_at, overall_score, delay_probability_pct, predicted_overrun_pct FROM "
               "project_risk_scores WHERE organization_id = :o AND overall_score >= 45 AND computed_at < :h",
               h=_dt(ctx.hoy)):
        tipo = "project_delay" if (f.delay_probability_pct or 0) >= (f.predicted_overrun_pct or 0) else "budget_overrun"
        prob = round(min(0.99, (f.overall_score or 50) / 100 + rng.uniform(-0.05, 0.1)), 2)
        viejo = f.computed_at.date() < ctx.hoy - timedelta(days=30)
        preds.append(dict(prediction_type=tipo, entity_type="project", entity_id=f.project_id, probability=prob,
                          severity="high" if prob >= 0.7 else "medium",
                          title="Riesgo de retraso del proyecto" if tipo == "project_delay" else "Riesgo de sobrecoste",
                          explanation=f"Probabilidad {prob:.0%}: avance por debajo de lo planificado y consumo de presupuesto alto.",
                          recommended_action="Revisar el plan con el jefe de proyecto y el cliente",
                          features_used=_js({"overdue_ratio": round(rng.uniform(0.1, 0.5), 2),
                                             "pct_done": round(rng.uniform(20, 80), 1),
                                             "budget_consumed": round(rng.uniform(50, 130), 1)}),
                          is_acknowledged=viejo, acknowledged_at=f.computed_at + timedelta(days=2) if viejo else None,
                          expires_at=f.computed_at + timedelta(days=30), created_at=f.computed_at))
    for f in q("SELECT user_id, week_start, risk_score FROM burnout_risk_snapshots WHERE organization_id = :o "
               "AND risk_level = 'red'"):
        cuando = _dt(f.week_start + timedelta(days=7), 6)
        viejo = f.week_start < ctx.hoy - timedelta(days=30)
        preds.append(dict(prediction_type="burnout", entity_type="user", entity_id=f.user_id,
                          probability=round(min(0.99, (f.risk_score or 50) / 100), 2), severity="high",
                          title="Riesgo de sobrecarga sostenida",
                          explanation="Varias semanas seguidas por encima de la jornada.",
                          recommended_action="Repartir carga o planificar descanso",
                          features_used=_js({"risk_score": f.risk_score}), is_acknowledged=viejo,
                          acknowledged_at=cuando + timedelta(days=1) if viejo else None,
                          expires_at=cuando + timedelta(days=14), created_at=cuando))
    for f in q("SELECT id, created_at, escalation_risk_score FROM sd_tickets WHERE organization_id = :o "
               "AND escalation_risk_score >= 0.6 AND created_at >= :d", d=ctx.hoy - timedelta(days=730)):
        viejo = f.created_at.date() < ctx.hoy - timedelta(days=30)
        preds.append(dict(prediction_type="sla_breach", entity_type="ticket", entity_id=f.id,
                          probability=round(f.escalation_risk_score, 2), severity="high",
                          title="Ticket en riesgo de incumplir el SLA",
                          explanation="Prioridad alta, nivel de soporte avanzado y cola del grupo por encima de lo normal.",
                          recommended_action="Reasignar o escalar antes del vencimiento",
                          features_used=_js({"escalation_risk": f.escalation_risk_score}), is_acknowledged=viejo,
                          expires_at=f.created_at + timedelta(days=3), created_at=f.created_at + timedelta(minutes=5)))
    r.insertar(M("ai_predictions"), preds)


# ── 14. Analítica en lenguaje natural ─────────────────────────────────────────
def _analitica(db, ctx, r, q, base):
    rng = ctx.rng
    metricas = q("SELECT clave, etiqueta_i18n FROM analitica_metricas WHERE organization_id = :o ORDER BY clave")
    if not metricas:
        print("    p65: sin catálogo de métricas; analítica sin preguntas")
        return
    etiqueta = _etiqueta_metrica
    formas = ("¿Cuál fue {m} el último trimestre?", "Evolución de {m} por mes en los dos últimos años",
              "{m} por cliente este año", "Compara {m} de este año con el anterior", "¿Qué proyecto tiene peor {m}?",
              "{m} por departamento en el último mes")
    desde = ctx.hoy - timedelta(days=3 * 365)
    convs, preguntas, valor = [], [], []
    for _ in range(320):
        p = rng.choice(base.personas)
        cid = _uid()
        cuando = ctx.instante(desde, ctx.hoy - timedelta(days=1))
        convs.append(dict(id=cid, user_id=p.id, titulo=None, canal="web", idioma="es", created_at=cuando,
                          updated_at=cuando + timedelta(minutes=6)))
        for k in range(rng.randint(1, 5)):
            m = rng.choice(metricas)
            texto_ = rng.choice(formas).format(m=etiqueta(m))
            texto_ = texto_[0].upper() + texto_[1:]
            if k == 0:
                convs[-1]["titulo"] = texto_[:120]
            ok = rng.random() < 0.9
            pid = _uid()
            filas_res = rng.randint(1, 48) if ok else 0
            preguntas.append(dict(id=pid, conversacion_id=cid, user_id=p.id, canal="web", pregunta=texto_,
                                  modo="metrica" if ok else "aclarar", metrica_clave=m.clave if ok else None,
                                  metrica_version="1" if ok else None, motor=rng.choice(("sql", "almacen")),
                                  frescura=cuando - timedelta(hours=rng.randint(1, 20)), filas=filas_res,
                                  estado="ok" if ok else "aclarar",
                                  respuesta=(f"{etiqueta(m).capitalize()}: {filas_res} resultados; la tendencia es "
                                             f"{rng.choice(('al alza', 'estable', 'a la baja'))}.") if ok else
                                  "¿Se refiere a todos los clientes o solo a los activos?",
                                  confianza=round(rng.uniform(0.7, 0.98), 2) if ok else None,
                                  tokens=rng.randint(400, 3000), ms=rng.randint(200, 4000), idioma="es",
                                  created_at=cuando + timedelta(minutes=k)))
            if ok and rng.random() < 0.3:
                valor.append(dict(pregunta_id=pid, user_id=p.id, valor=rng.choice((1, 1, 1, 1, -1)),
                                  comentario=None, created_at=cuando + timedelta(minutes=k, seconds=40)))
    r.insertar(M("analitica_conversaciones"), convs)
    r.insertar(M("analitica_preguntas"), preguntas)
    r.insertar(M("analitica_valoraciones"), valor)
    _ejemplos_analitica(ctx, r, base, preguntas)


def _etiqueta_metrica(m):
    try:
        return json.loads(m.etiqueta_i18n or "{}").get("es") or m.clave.replace("_", " ")
    except ValueError:
        return m.clave.replace("_", " ")


def _ejemplos_analitica(ctx, r, base, preguntas):
    """Preguntas resueltas que se guardan como ejemplos validados."""
    rng = ctx.rng
    validador = next((p for p in base.personas if p.rol == "admin"), base.personas[0])
    vistos, ejemplos = set(), []
    for pr in preguntas:
        if pr["estado"] != "ok" or pr["pregunta"] in vistos or len(ejemplos) >= 60:
            continue
        vistos.add(pr["pregunta"])
        ejemplos.append(dict(pregunta=pr["pregunta"], pregunta_norm=pr["pregunta"].lower().strip("¿?"),
                             plan=_js({"accion": "metrica", "metrica": pr["metrica_clave"]}), tipo="metrica",
                             validada_por=validador.id, activa=True, origen="validada", usos=rng.randint(1, 40),
                             ultimo_uso_en=pr["created_at"] + timedelta(days=rng.randint(1, 60)),
                             created_at=pr["created_at"]))
    for e in ejemplos:
        if e["ultimo_uso_en"].date() >= ctx.hoy:
            e["ultimo_uso_en"] = _dt(ctx.hoy - timedelta(days=1))
    r.insertar(M("analitica_ejemplos"), ejemplos)
