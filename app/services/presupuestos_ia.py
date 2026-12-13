"""La IA y las herramientas como coste del presupuesto (PENDIENTE 77, 13-12-2026).

Docs: docs/PRESUPUESTOS_Y_DIVISAS.md y docs/propuestas/PROYECTO_EJEMPLO_CONTECFLOW.md §A.

- **IA** (`BUDGET_AI_LINE_TYPE`, `ia`): el real es la suma de `ai_usage_logs.cost_usd` del ámbito, cada uso
  convertido a la moneda del presupuesto con el tipo **de su día**. En un proyecto, el uso cargado a ese
  proyecto; el uso sin proyecto se reparte según `BUDGET_AI_UNATTRIBUTED_RULE` (`horas`: a los proyectos de
  la persona según sus horas imputadas del mes; `ninguno`: no se reparte). En un departamento o área, el uso de
  sus personas.
- **Herramientas** (`BUDGET_ALM_LINE_TYPE`, `herramientas`): las licencias, contratos y renting de ALM del
  ámbito; en los meses pasados cuentan como real (los que quedan, como comprometido) y un mes ya pagado con un
  gasto no se cuenta dos veces. Una licencia con `partida_presupuesto` cuenta en la suya (p. ej. un asiento de
  IA por suscripción, en `ia`). Los gastos de software llegan por `BUDGET_EXPENSE_TYPE_MAP`.
- **Desglose** para la ficha: plan y real por mes de cada una, consumo de IA por agente y modelo, y por tarea.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, time, timezone
from typing import Callable, Optional

from sqlalchemy.orm import Session

from app.models.mfa import Budget

#: Las tareas que se enseñan en el desglose de IA (las de más coste).
MAX_TAREAS = 10


def _aj(db: Session, clave: str, org) -> str:
    from app.services.settings_service import get_runtime_str
    return str(get_runtime_str(db, clave, org) or "").strip()


def tipo_ia(db: Session, org) -> str:
    return _aj(db, "BUDGET_AI_LINE_TYPE", org)


def tipo_herramientas(db: Session, org) -> str:
    return _aj(db, "BUDGET_ALM_LINE_TYPE", org)


def _instante(d: date) -> datetime:
    return datetime.combine(d, time.min, tzinfo=timezone.utc)


def _usos(db: Session, desde: date, hasta: date, *, proyecto: Optional[str] = None,
          usuarios: Optional[list] = None, sin_proyecto_de: Optional[list] = None):
    """`(fecha, coste_usd, user_id, project_id, task_id, module, model)` del periodo [desde, hasta)."""
    from app.models.ai_providers import AIUsageLog
    q = db.query(AIUsageLog.created_at, AIUsageLog.cost_usd, AIUsageLog.user_id, AIUsageLog.project_id,
                 AIUsageLog.task_id, AIUsageLog.module, AIUsageLog.model).filter(
        AIUsageLog.created_at >= _instante(desde), AIUsageLog.created_at < _instante(hasta))
    if proyecto:
        q = q.filter(AIUsageLog.project_id == proyecto)
    elif sin_proyecto_de is not None:
        q = q.filter(AIUsageLog.project_id.is_(None), AIUsageLog.user_id.in_(sin_proyecto_de or [""]))
    else:
        q = q.filter(AIUsageLog.user_id.in_(usuarios or [""]))
    return [u for u in q.all() if u.created_at is not None and float(u.cost_usd or 0)]


def _mes(d) -> str:
    return f"{d.year}-{d.month:02d}"


def _parte_por_horas(db: Session, proyecto: str, desde: date, hasta: date) -> dict:
    """{(user_id, mes): fracción de sus horas del mes imputadas al proyecto}, de quien imputó al proyecto."""
    from app.models.imputation import Imputation
    personas = [u for (u,) in db.query(Imputation.user_id).filter(
        Imputation.project_id == proyecto, Imputation.date >= desde, Imputation.date < hasta,
        Imputation.is_active.is_(True)).distinct().all()]
    if not personas:
        return {}
    total: dict = defaultdict(float)
    del_proyecto: dict = defaultdict(float)
    for uid, pid, dia, horas in db.query(Imputation.user_id, Imputation.project_id, Imputation.date,
                                         Imputation.hours).filter(
            Imputation.user_id.in_(personas), Imputation.date >= desde, Imputation.date < hasta,
            Imputation.is_active.is_(True)).all():
        clave = (uid, _mes(dia))
        total[clave] += float(horas or 0)
        if pid == proyecto:
            del_proyecto[clave] += float(horas or 0)
    return {k: del_proyecto[k] / v for k, v in total.items() if v and del_proyecto.get(k)}


def sumar_real(db: Session, b: Budget, proyecto: Optional[str], usuarios: Optional[list], desde: date,
               hasta: date, sumar: Callable, convertir: Callable, tipos_validos: set) -> None:
    """Suma al real del presupuesto el uso de IA del ámbito (ver cabecera)."""
    tipo = tipo_ia(db, b.organization_id)
    if tipo not in tipos_validos:
        return
    for u in _usos(db, desde, hasta, proyecto=proyecto, usuarios=usuarios):
        dia = u.created_at.date()
        sumar(dia, tipo, convertir(u.cost_usd, "USD", dia))
    if not proyecto or _aj(db, "BUDGET_AI_UNATTRIBUTED_RULE", b.organization_id) != "horas":
        return
    partes = _parte_por_horas(db, proyecto, desde, hasta)
    personas = sorted({uid for uid, _ in partes})
    for u in _usos(db, desde, hasta, sin_proyecto_de=personas):
        dia = u.created_at.date()
        parte = partes.get((u.user_id, _mes(dia)), 0.0)
        if parte:
            sumar(dia, tipo, convertir(float(u.cost_usd) * parte, "USD", dia))


def sumar_alm_pasado(db: Session, b: Budget, proyecto: Optional[str], centros: list, meses: list[str],
                     sumar_mes: Callable, tipos_validos: set) -> None:
    """Lo que se pagó por licencias y contratos de ALM del ámbito en los meses ya pasados, como real."""
    from app.services.alm_costes import por_mes_y_partida
    from app.services.presupuestos_seguir import mes_actual
    pasados = [m for m in meses if m < mes_actual()]
    if not pasados or (not proyecto and not centros):
        return
    defecto = tipo_herramientas(db, b.organization_id)
    defecto = defecto if defecto in tipos_validos else "otros"
    for mes, por_tipo in por_mes_y_partida(db, pasados, project_id=proyecto, cost_center_ids=centros,
                                           moneda=b.currency or None, partida_por_defecto=defecto).items():
        for tipo, importe in por_tipo.items():
            sumar_mes(mes, tipo if tipo in tipos_validos else defecto, importe)


# ── Desglose para la ficha ────────────────────────────────────────────────────

def _serie(plan: dict, real: dict, meses: list[str], tipo: str) -> list[dict]:
    return [{"mes": m, "plan": round(plan.get(m, {}).get(tipo, 0.0), 2), "real": round(real.get(m, {}).get(tipo, 0.0), 2)}
            for m in meses]


def _nombres_de_tareas(db: Session, ids: list[str]) -> dict:
    from app.models.task import Task
    if not ids:
        return {}
    return {i: f"{c} · {t}" for i, c, t in db.query(Task.id, Task.code, Task.title).filter(Task.id.in_(ids)).all()}


def _desglose_de_usos(db: Session, b: Budget, convertir: Callable) -> dict:
    """Consumo de IA del proyecto por agente y modelo, y por tarea (las de más coste), en la moneda del presupuesto."""
    if not (b.project_id and b.periodo_desde and b.periodo_hasta):
        return {"por_agente": [], "por_tarea": [], "peticiones": 0}
    from app.services.budgets_service import _primer_dia_tras
    usos = _usos(db, b.periodo_desde, _primer_dia_tras(b.periodo_hasta), proyecto=b.project_id)
    por_agente: dict = defaultdict(lambda: {"coste": 0.0, "peticiones": 0})
    por_tarea: dict = defaultdict(float)
    for u in usos:
        coste = convertir(u.cost_usd, "USD", u.created_at.date())
        fila = por_agente[(u.module or "", u.model or "")]
        fila["coste"] += coste
        fila["peticiones"] += 1
        if u.task_id:
            por_tarea[u.task_id] += coste
    tareas = sorted(por_tarea.items(), key=lambda x: -x[1])[:MAX_TAREAS]
    nombres = _nombres_de_tareas(db, [t for t, _ in tareas])
    return {
        "peticiones": len(usos),
        "por_agente": sorted(({"agente": a, "modelo": m, "coste": round(v["coste"], 2), "peticiones": v["peticiones"]}
                              for (a, m), v in por_agente.items()), key=lambda x: -x["coste"]),
        "por_tarea": [{"tarea": nombres.get(t, ""), "coste": round(c, 2)} for t, c in tareas if nombres.get(t)],
    }


def _recursos_de_alm(db: Session, b: Budget) -> list[dict]:
    """Licencias de ALM del proyecto con su partida, coste anual y moneda (para la ficha)."""
    from app.models.alm import ALMLicense
    from app.services.alm_costes import _moneda
    if not b.project_id:
        return []
    defecto = tipo_herramientas(db, b.organization_id)
    return [{"nombre": lic.name, "partida": lic.partida_presupuesto or defecto, "moneda": _moneda(lic),
             "coste_anual": float(lic.annual_cost) if lic.annual_cost is not None else None}
            for lic in db.query(ALMLicense).filter(ALMLicense.project_id == b.project_id,
                                                   ALMLicense.is_active.is_(True)).order_by(ALMLicense.name).all()]


def desglose(db: Session, b: Budget, meses: list[str], plan: dict, real: dict) -> dict:
    """Lo que enseña la ficha en «IA y herramientas»: serie mensual plan/real de cada una y su detalle."""
    from app.services.profitability_service import get_fx_rate
    from app.services.settings_service.por_empresa import moneda_de_empresa
    moneda = (b.currency or moneda_de_empresa(db, registro=b)).upper()
    cache: dict = {}

    def convertir(importe, de, fecha) -> float:
        de = (de or moneda).upper()
        return float(importe or 0) * (get_fx_rate(db, de, moneda, fecha, _cache=cache) if de != moneda else 1.0)

    ia, herr = tipo_ia(db, b.organization_id), tipo_herramientas(db, b.organization_id)
    return {"tipo_ia": ia, "tipo_herramientas": herr,
            "ia": {"meses": _serie(plan, real, meses, ia), **_desglose_de_usos(db, b, convertir)},
            "herramientas": {"meses": _serie(plan, real, meses, herr), "recursos": _recursos_de_alm(db, b)}}

