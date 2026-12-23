"""Nivelación de recursos: propone y aplica mover tareas dentro de su holgura.

Proyectos — planificador (16-11-2026). `/capacity/leveling` solo listaba planes
de capacidad y sugería «redistribuir» sin decir qué mover. Esto calcula la carga
diaria real de cada persona y propone retrasos concretos de tareas del proyecto:

  · **Carga**: cada tarea pendiente con persona, fechas y horas estimadas reparte
    sus horas por igual entre sus días laborables (calendario de la persona:
    festivos y ausencias aprobadas). Cuentan las tareas de **todos** los
    proyectos de la persona, no solo las de este: una persona sobrecargada lo
    está por la suma.
  · **Capacidad**: la jornada de la persona × `LEVELING_OVERALLOCATION_PCT`.
  · **Qué se mueve**: solo tareas de este proyecto, no terminadas, no críticas,
    y solo hacia delante. Cada retraso se comprueba contra **todas** sus
    sucesoras (los cuatro tipos con desfase, `cpm.inicio_minimo`) con las
    fechas que tengan en ese momento, contra su restricción (no terminar
    después de / debe terminar el) y contra su fin tardío del CPM. Mover una
    tarea más tarde nunca rompe a sus predecesoras.
  · **Heurística**: serie, las de más holgura primero; para cada una, el menor
    retraso que deja sus días sin sobrecarga, o si no existe, el que más horas
    de sobrecarga quita. Es la nivelación «dentro de la holgura» de MS Project:
    nunca alarga el proyecto.
  · Tareas sin horas estimadas no cargan (no se sabe cuánto pesan) y lo dice.

`proponer` no escribe nada; `aplicar` vuelve a calcular la propuesta en el
servidor y aplica las que se pidan (no se fía de fechas que mande el cliente).
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from typing import Iterable, Optional

from sqlalchemy.orm import Session

from app.core import timeutil
from app.models.bookings import TaskDependency
from app.models.task import Task, TaskStatus
from app.services.planificador.calendario import Calendario, cargar_calendarios
from app.services.planificador.cpm import inicio_minimo
from app.services.planificador.servicio import (
    calcular_plan,
    proyecto_visible,
    recalcular_si_procede,
    tareas_planificables,
)

_ESTADOS_FUERA = (TaskStatus.done, TaskStatus.cancelled)


def _dias(cal: Calendario, inicio: date, fin: date) -> list[date]:
    out, d = [], inicio
    while d <= fin:
        if cal.es_laborable(d):
            out.append(d)
        d += timedelta(days=1)
    return out


def _horas_por_dia(t: Task, cal: Calendario, inicio: date, fin: date) -> dict[date, float]:
    """Las horas que quedan de la tarea repartidas entre sus días laborables en
    proporción a las horas que la persona trabaja cada día (rev. 180: un día de
    turno de 10 h recibe más que uno de jornada reducida de 5 h)."""
    dias = _dias(cal, inicio, fin)
    if not dias or not t.estimated_hours:
        return {}
    restante = max(t.estimated_hours * (1 - (t.progress_pct or 0) / 100), 0)
    pesos = {d: cal.horas(d) for d in dias}
    total = sum(pesos.values())
    if total <= 0:
        return {d: restante / len(dias) for d in dias}
    return {d: restante * h / total for d, h in pesos.items()}


def _sobrecarga(carga: dict, capacidad, dias: Iterable[date]) -> float:
    """Horas por encima de la capacidad de cada día (`capacidad(d)`)."""
    return sum(max(0.0, carga.get(d, 0.0) - capacidad(d)) for d in dias)


def _umbral(db: Session, org_id: Optional[str]) -> tuple[float, int]:
    # import tardío: los tests sustituyen `get_runtime_float`
    from app.services.settings_service import get_runtime_float, get_runtime_int
    pct = get_runtime_float(db, "LEVELING_OVERALLOCATION_PCT", org_id) or 100.0
    horizonte = get_runtime_int(db, "LEVELING_HORIZON_DAYS", org_id) or 0
    return pct / 100.0, max(1, horizonte)


_EPS = 1e-9


class _Nivelacion:
    """Carga diaria de las personas del proyecto (en todos sus proyectos) y los retrasos que la alivian."""

    def __init__(self, db: Session, org, personas: set, todas: list, propias: list, tardios: dict,
                 factor: float, hoy: date, hasta: date):
        self.hoy, self.hasta, self.tardios = hoy, hasta, tardios
        self.cal_empresa, self.por_persona = cargar_calendarios(db, org, personas, hoy)
        self.carga: dict[str, dict[date, float]] = defaultdict(lambda: defaultdict(float))
        self.reparto: dict[str, dict[date, float]] = {}
        self.sin_estimar = 0
        for t in todas:
            self._anotar_carga(t)
        self.capacidad = {uid: self._capacidad_de(uid, factor) for uid in personas}
        self.por_id = {t.id: t for t in propias}
        deps = db.query(TaskDependency).filter(
            TaskDependency.predecessor_id.in_(list(self.por_id)), TaskDependency.is_active.is_(True),
            TaskDependency.link_type == "schedule").all()
        self.sucesoras: dict[str, list] = defaultdict(list)
        for d in deps:
            if d.successor_id in self.por_id:
                self.sucesoras[d.predecessor_id].append(d)

    def cal(self, uid: Optional[str]) -> Calendario:
        return self.por_persona.get(uid, self.cal_empresa)

    def _capacidad_de(self, uid: str, factor: float):
        c = self.cal(uid)
        return lambda d: c.horas(d) * factor

    def _anotar_carga(self, t: Task) -> None:
        r = _horas_por_dia(t, self.cal(t.assignee_id), t.start_date, t.due_date)
        if not r:
            self.sin_estimar += 1
            return
        self.reparto[t.id] = r
        for d, h in r.items():
            self.carga[t.assignee_id][d] += h

    def sobrecargas(self) -> list[dict]:
        out = []
        for uid, dias in self.carga.items():
            for d, h in sorted(dias.items()):
                if self.hoy <= d <= self.hasta and h > self.capacidad[uid](d) + _EPS:
                    out.append({"user_id": uid, "date": d.isoformat(), "hours": round(h, 2),
                                "capacity": round(self.capacidad[uid](d), 2)})
        return out

    def _cumple(self, dep, ini: date, fin: date) -> bool:
        s = self.por_id[dep.successor_id]
        if not s.start_date or not s.due_date:
            return True
        cs = self.cal(s.assignee_id)
        dur_s = cs.duracion(s.start_date, s.due_date)
        minimo = inicio_minimo(str(getattr(dep.dependency_type, "value", dep.dependency_type) or "FS"),
                               int(dep.lag_days or 0), ini, fin, self.cal_empresa, cs, dur_s)
        return s.start_date >= minimo

    def retraso_maximo(self, t: Task, c: Calendario, duracion: int) -> int:
        """Días laborables que la tarea puede retrasarse sin mover a nadie."""
        limite = self.tardios.get(t.id, t.due_date)
        if t.constraint_date and t.constraint_type in ("fnlt", "mfo"):
            limite = min(limite, t.constraint_date)
        if t.constraint_type == "mso":
            return 0
        maximo = max(0, c.distancia(t.due_date, c.anterior(limite)))
        for k in range(maximo, 0, -1):
            nuevo_ini = c.adelante(t.start_date, k)
            nuevo_fin = c.fin_desde(nuevo_ini, duracion)
            if all(self._cumple(dep, nuevo_ini, nuevo_fin) for dep in self.sucesoras.get(t.id, [])):
                return k
        return 0

    def _mejor_retraso(self, t: Task, c: Calendario, duracion: int, maximo: int, actuales: list):
        """`(k, reparto)` con menos sobrecarga entre 0 y `maximo` días (con la tarea ya fuera de la carga)."""
        uid = t.assignee_id
        mejor_k, mejor_exceso = 0, _sobrecarga(
            {d: self.carga[uid].get(d, 0) + h for d, h in self.reparto[t.id].items()}, self.capacidad[uid], actuales)
        mejor_reparto = self.reparto[t.id]
        for k in range(1, maximo + 1):
            ini = c.adelante(t.start_date, k)
            r = _horas_por_dia(t, c, ini, c.fin_desde(ini, duracion))
            exceso = _sobrecarga({d: self.carga[uid].get(d, 0) + h for d, h in r.items()}, self.capacidad[uid], r)
            if exceso < mejor_exceso - _EPS:
                mejor_k, mejor_exceso, mejor_reparto = k, exceso, r
            if exceso <= _EPS:
                break
        return mejor_k, mejor_reparto

    def mover(self, t: Task) -> Optional[dict]:
        """Retrasa la tarea lo que menos sobrecarga deje (en memoria); devuelve el movimiento o None."""
        uid, c = t.assignee_id, self.cal(t.assignee_id)
        actuales = list(self.reparto[t.id])
        if _sobrecarga(self.carga[uid], self.capacidad[uid], actuales) <= _EPS:
            return None
        duracion = c.duracion(t.start_date, t.due_date)
        maximo = self.retraso_maximo(t, c, duracion)
        if maximo <= 0:
            return None
        for d, h in self.reparto[t.id].items():          # se quita para medir sin ella
            self.carga[uid][d] -= h
        mejor_k, mejor_reparto = self._mejor_retraso(t, c, duracion, maximo, actuales)
        for d, h in mejor_reparto.items():
            self.carga[uid][d] += h
        if not mejor_k:
            return None
        ini = c.adelante(t.start_date, mejor_k)
        fin = c.fin_desde(ini, duracion)
        movimiento = {
            "task_id": t.id, "code": t.code, "title": t.title, "assignee_id": uid,
            "old_start": t.start_date.isoformat(), "old_due": t.due_date.isoformat(),
            "new_start": ini.isoformat(), "new_due": fin.isoformat(),
            "delay_days": mejor_k, "max_delay_days": maximo,
        }
        self.reparto[t.id] = mejor_reparto
        t.start_date, t.due_date = ini, fin      # en memoria: las siguientes ven la nueva fecha
        return movimiento


def _calcular(db: Session, user, project_id: str) -> dict:

    proyecto = proyecto_visible(db, user, project_id)
    plan = calcular_plan(db, user, project_id)          # guarda fin tardío y holguras al día
    tardios = {n["id"]: date.fromisoformat(n["late_finish"]) for n in plan["nodes"]}
    criticas = {n["id"] for n in plan["nodes"] if n["is_critical"]}
    org = proyecto.organization_id
    factor, horizonte = _umbral(db, org)
    hoy = timeutil.today()
    hasta = hoy + timedelta(days=horizonte)

    propias = tareas_planificables(db, project_id)
    personas = {t.assignee_id for t in propias if t.assignee_id}
    if not personas:
        return {"project_id": project_id, "moves": [], "overallocations_before": [],
                "overallocations_after": [], "skipped_without_estimate": 0}

    # Todas las tareas vivas de esas personas, en cualquier proyecto de la empresa.
    todas = (db.query(Task)
             .filter(Task.assignee_id.in_(personas), Task.is_active.is_(True),
                     Task.status.notin_(_ESTADOS_FUERA),
                     Task.start_date.isnot(None), Task.due_date.isnot(None),
                     Task.due_date >= hoy, Task.start_date <= hasta)
             .all())
    niv = _Nivelacion(db, org, personas, todas, propias, tardios, factor, hoy, hasta)
    antes = niv.sobrecargas()

    candidatas = [t for t in propias
                  if t.assignee_id and t.id in niv.reparto and t.id not in criticas
                  and t.status not in _ESTADOS_FUERA and t.start_date and t.due_date]
    holgura = {n["id"]: n["total_float"] for n in plan["nodes"]}
    candidatas.sort(key=lambda t: (-(holgura.get(t.id) or 0), t.start_date))
    movimientos = [m for m in (niv.mover(t) for t in candidatas) if m is not None]

    despues = niv.sobrecargas()
    return {
        "project_id": project_id,
        "moves": movimientos,
        "overallocations_before": antes,
        "overallocations_after": despues,
        "overallocated_hours_before": round(sum(o["hours"] - o["capacity"] for o in antes), 2),
        "overallocated_hours_after": round(sum(o["hours"] - o["capacity"] for o in despues), 2),
        "skipped_without_estimate": niv.sin_estimar,
    }


def proponer(db: Session, user, project_id: str) -> dict:
    """La propuesta, sin escribir fechas (los cambios en memoria se descartan)."""
    try:
        return _calcular(db, user, project_id)
    finally:
        db.rollback()


def aplicar(db: Session, user, project_id: str, task_ids: Optional[list[str]] = None) -> dict:
    """Recalcula la propuesta y aplica los movimientos pedidos (todos si no se dice)."""
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log

    propuesta = proponer(db, user, project_id)
    elegidos = [m for m in propuesta["moves"] if not task_ids or m["task_id"] in set(task_ids)]
    for m in elegidos:
        t = db.query(Task).filter(Task.id == m["task_id"], Task.project_id == project_id).first()
        if t is None:
            continue
        t.start_date = date.fromisoformat(m["new_start"])
        t.due_date = date.fromisoformat(m["new_due"])
    if elegidos:
        audit_log(db, user, "UPDATE", "resource_leveling", project_id, None,
                  new_values={"moved_tasks": [m["task_id"] for m in elegidos]})
    db.commit()
    recalcular_si_procede(db, project_id)
    return {**propuesta, "applied": elegidos, "total_applied": len(elegidos)}
