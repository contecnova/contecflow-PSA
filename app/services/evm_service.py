"""Valor ganado (EVM): un solo cálculo, sobre la línea base y el avance real.

Proyectos — planificador (16-11-2026). Había tres implementaciones
(`project_service.evm`, `portfolio_service.get_evm_quick` y
`profitability_service._indicadores_evm`) con dos defectos comunes:

  · el **PV** era lineal entre el inicio y el fin del proyecto: un proyecto que
    concentra el trabajo al final salía «retrasado» desde el primer día;
  · el **EV** solo contaba tareas terminadas: una tarea al 90 % valía cero.

Ahora:

  · **BAC**: el coste planificado de la línea base vigente (horas × coste/hora
    de la persona al congelar); si la línea base no tiene costes, el
    presupuesto del proyecto; si tampoco, horas estimadas × tarifa media
    imputada (el respaldo de antes).
  · **Presupuesto de cada tarea**: su parte del BAC, por su coste planificado
    o, sin él, por sus horas estimadas.
  · **PV a una fecha**: cada tarea reparte su presupuesto por igual entre los
    días laborables de su ventana **en la línea base** (calendario de la
    empresa). Sin línea base, con las fechas del plan de hoy (y se dice en
    `pv_source`).
  · **EV**: presupuesto de cada tarea × su avance real (`progress_pct`;
    terminada = 100 %).
  · **AC**: coste real del cálculo único (`margen_de_proyectos`, el de
    rentabilidad): imputaciones activas convertidas + gastos + subcontrata + ALM.

`indicadores()` son las fórmulas (CPI, SPI, CV, SV, EAC, ETC, VAC, TCPI) y es lo
único que usan las otras dos pantallas. La curva S histórica sale de
`evm_snapshots`, que el worker rellena cada día.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Optional

from sqlalchemy import Float, and_, case, cast, func, literal
from sqlalchemy.orm import Session

from app.core import timeutil
from app.models.marketplace import GanttBaseline, GanttBaselineTask
from app.models.project import Project, ProjectStatus
from app.models.task import Task, TaskStatus
from app.models.imputation import Imputation
from app.models.planificacion import EvmSnapshot
from app.services.planificador.calendario import calendario_de_empresa
from app.services.planificador.servicio import proyecto_visible


@dataclass(slots=True)
class Indicadores:
    bac: float
    pv: Optional[float]
    ev: float
    ac: float
    cpi: Optional[float]
    spi: Optional[float]
    cv: float
    sv: Optional[float]
    eac: float
    etc: float
    vac: float
    tcpi: Optional[float]


def indicadores(bac: float, pv: Optional[float], ev: float, ac: float,
                pct_complete: Optional[float] = None) -> Indicadores:
    """Las fórmulas estándar del PMBOK. Sin CPI (AC = 0) la EAC es el BAC, salvo
    que haya avance: entonces se extrapola el coste por el avance."""
    cpi = round(ev / ac, 4) if ac > 0 else None
    spi = round(ev / pv, 4) if (pv is not None and pv > 0) else None
    if cpi and cpi > 0:
        eac = round(ac + (bac - ev) / cpi, 2)
    elif pct_complete and pct_complete >= 1 and ac > 0:
        eac = round(ac / (pct_complete / 100), 2)
    else:
        eac = round(bac, 2)
    resto = bac - ac
    tcpi = round((bac - ev) / resto, 4) if resto != 0 else None
    return Indicadores(
        bac=round(bac, 2), pv=round(pv, 2) if pv is not None else None, ev=round(ev, 2), ac=round(ac, 2),
        cpi=cpi, spi=spi, cv=round(ev - ac, 2), sv=round(ev - pv, 2) if pv is not None else None,
        eac=eac, etc=round(max(eac - ac, 0), 2), vac=round(bac - eac, 2), tcpi=tcpi,
    )


# ── Datos de un proyecto ─────────────────────────────────────────────────────

@dataclass
class _Partida:
    task_id: str
    presupuesto: float
    inicio: Optional[date]
    fin: Optional[date]


def coste_real(db: Session, project_id: str, proyecto: Optional[Project] = None) -> float:
    """AC: personal + gastos + subcontrata + licencias y equipos (ALM), en la moneda de la empresa.

    Auditoría 22-11-2026 (M6, §7.2): el cálculo único (`margen_de_proyectos`):
    solo imputaciones activas, cada una convertida a la moneda de la empresa
    con el tipo de su fecha (y horas × tarifa congelada si no tiene coste).
    Antes sumaba borradas y monedas mezcladas, y no coincidía con rentabilidad.
    """
    # import tardío: los tests sustituyen `margen_en_bloque`
    from app.services.margen_de_proyectos import margen_en_bloque
    proyecto = proyecto or db.get(Project, project_id)
    if proyecto is None:
        return 0.0
    return float(margen_en_bloque(db, [proyecto])[proyecto.id]["total_cost"])


#: Avance que se supone a una tarea **sin** `progress_pct` declarado, por su
#: estado. Una tarea en revisión está más cerca de acabada que una en curso.
#: Es la única tabla de pesos (antes vivía en rentabilidad, que ahora la importa).
PESO_DE_PROGRESO_POR_ESTADO = {
    TaskStatus.done: 1.0,
    TaskStatus.in_review: 0.8,
    TaskStatus.in_progress: 0.5,
    TaskStatus.todo: 0.0,
    TaskStatus.backlog: 0.0,
    TaskStatus.blocked: 0.0,
    TaskStatus.cancelled: 0.0,
}


def _avance_sql():
    """Avance real de 0 a 1: terminada = 1; si no, el % declarado; si no hay, el peso de su estado."""
    pct = Task.progress_pct
    return case(
        (Task.status == TaskStatus.done, 1.0),
        (pct.isnot(None), case((pct < 0, 0.0), (pct > 100, 100.0), else_=pct) / 100.0),
        *((Task.status == estado, peso) for estado, peso in PESO_DE_PROGRESO_POR_ESTADO.items() if peso),
        else_=0.0)


def progresos_por_tareas(db: Session, ids: list[str]) -> dict[str, float]:
    """``{proyecto: progreso en %}``, ponderando cada tarea por su estado (`PESO_DE_PROGRESO_POR_ESTADO`), en una
    consulta para todos. Un proyecto sin tareas no está: no hay de dónde deducir avance."""
    tareas: dict = {}
    for trozo in _en_trozos(ids):
        for pid, estado, n in db.query(Task.project_id, Task.status, func.count(Task.id)).filter(
                Task.project_id.in_(trozo)).group_by(Task.project_id, Task.status):
            hechas, total = tareas.get(pid, (0.0, 0))
            tareas[pid] = (hechas + n * PESO_DE_PROGRESO_POR_ESTADO.get(estado, 0.0), total + n)
    return {pid: hechas / total * 100 for pid, (hechas, total) in tareas.items()}


def _partidas(db: Session, proyecto: Project) -> list[_Partida]:
    """Presupuesto por tarea, para la curva S (a una fecha, `evm_de_proyecto` lo suma en la base)."""
    tareas = {t.id: t for t in db.query(Task).filter(
        Task.project_id == proyecto.id, Task.is_active.is_(True), Task.status != TaskStatus.cancelled).all()}
    base = (db.query(GanttBaseline)
            .filter(GanttBaseline.project_id == proyecto.id, GanttBaseline.is_current.is_(True)).first())
    filas = (db.query(GanttBaselineTask).filter(GanttBaselineTask.baseline_id == base.id).all()
             if base else [])

    if filas:
        coste_base = sum(f.planned_cost or 0 for f in filas)
        horas_base = sum(f.estimated_hours or 0 for f in filas)
        bac = coste_base or proyecto.budget_amount or _bac_de_respaldo(db, proyecto, horas_base)
        partidas = []
        for f in filas:
            peso = ((f.planned_cost or 0) / coste_base) if coste_base else (
                ((f.estimated_hours or 0) / horas_base) if horas_base else 1 / len(filas))
            partidas.append(_Partida(f.task_id, bac * peso, f.start_date, f.end_date))
        return _con_ventana_del_proyecto(partidas, proyecto)

    horas = sum(t.estimated_hours or 0 for t in tareas.values())
    bac = proyecto.budget_amount or _bac_de_respaldo(db, proyecto, horas)
    n = len(tareas) or 1
    return _con_ventana_del_proyecto([
        _Partida(t.id, bac * (((t.estimated_hours or 0) / horas) if horas else 1 / n), t.start_date, t.due_date)
        for t in tareas.values()], proyecto)


def _con_ventana_del_proyecto(partidas: list[_Partida], proyecto: Project) -> list[_Partida]:
    """Una tarea sin fechas se planifica repartida por toda la ventana del
    proyecto (inicio → fin previsto): es lo que el PV lineal de antes suponía
    para todo el proyecto, y ahora solo para lo que no tiene fechas."""
    if proyecto.start_date and proyecto.end_date_planned and proyecto.end_date_planned >= proyecto.start_date:
        for p in partidas:
            if not (p.inicio and p.fin):
                p.inicio, p.fin = proyecto.start_date, proyecto.end_date_planned
    return partidas


def _bac_de_respaldo(db: Session, proyecto: Project, horas: float) -> float:
    """Sin presupuesto: horas estimadas × tarifa media imputada (lo de siempre)."""
    return float(horas or 0) * float(_tarifas_medias(db, [proyecto.id]).get(proyecto.id) or 0.0)


def _tarifas_medias(db: Session, ids: list[str]) -> dict[str, float]:
    """``{proyecto: tarifa media imputada}``."""
    tarifas: dict = {}
    for trozo in _en_trozos(ids):
        tarifas.update(dict(db.query(Imputation.project_id, func.avg(Imputation.hourly_rate_snapshot)).filter(
            Imputation.project_id.in_(trozo), Imputation.hourly_rate_snapshot.isnot(None)).group_by(
            Imputation.project_id).all()))
    return tarifas


def _pv_a(partidas: list[_Partida], dia: date, cal) -> Optional[float]:
    """Valor planificado a fecha `dia`. None si ninguna partida tiene fechas."""
    con_fechas = [p for p in partidas if p.inicio and p.fin]
    if not con_fechas:
        return None
    pv = 0.0
    for p in con_fechas:
        if dia >= p.fin:
            pv += p.presupuesto
        elif dia >= p.inicio:
            total = cal.laborables_en(p.inicio, p.fin) or 1
            pv += p.presupuesto * cal.laborables_en(p.inicio, dia) / total
    return pv


@dataclass(slots=True)
class _Tareas:
    """Las tareas de un proyecto sumadas con tres pesos: su coste planificado, sus horas estimadas y una por tarea.

    `total`, `ganado` (× avance) y `planificado` (× parte de su ventana ya pasada); manda el primer peso que no suma 0."""
    n: int = 0
    con_fechas: int = 0
    total: tuple = (0.0, 0.0, 0)
    ganado: tuple = (0.0, 0.0, 0.0)
    planificado: tuple = (0.0, 0.0, 0.0)

    def parte(self, de: tuple, desde: int) -> float:
        """Qué parte del presupuesto es `de` (0 a 1). `desde`: 0 con línea base (por coste), 1 sin ella (por horas)."""
        i = next((i for i in range(desde, 3) if self.total[i]), None)
        return de[i] / self.total[i] if i is not None else 0.0


@dataclass
class PrecargaEVM:
    """Lo que el valor ganado lee de cada proyecto, cargado de una vez para una lista (14-12-2026).

    Rentabilidad de la cartera hacía unas 6 consultas por proyecto (tareas, línea base vigente, sus filas, tarifa
    media y calendario): 1.556 consultas y 60-100 s con la demo. Con la precarga son un número fijo. PENDIENTE 89: y
    las tareas llegan ya sumadas (con 10 años eran 66.000 filas para quedarse con unas sumas por proyecto).
    """
    dia: date
    bases: dict               # {proyecto: línea base vigente con tareas}
    tareas: dict              # {proyecto: _Tareas}
    tarifas: dict
    progresos: dict
    calendarios: dict

    def calendario(self, db: Session, org_id: Optional[str]):
        if org_id not in self.calendarios:
            self.calendarios[org_id] = calendario_de_empresa(db, org_id)
        return self.calendarios[org_id]


def _en_trozos(ids: list, tam: int = 500):
    for i in range(0, len(ids), tam):
        yield ids[i:i + tam]


def precargar(db: Session, proyectos: list, dia: Optional[date] = None) -> PrecargaEVM:
    """Línea base vigente, sumas de las tareas a `dia` (hoy) y tarifa media imputada de todos los `proyectos`."""
    dia = dia or timeutil.today()
    ids = [p.id for p in proyectos]
    pre = PrecargaEVM(dia=dia, bases={}, tareas={}, tarifas={}, progresos=progresos_por_tareas(db, ids), calendarios={})
    org_de = {p.id: p.organization_id for p in proyectos}

    def calendario(pid: str):
        return pre.calendario(db, org_de[pid])

    vigentes: dict = {}
    for trozo in _en_trozos(ids):
        for pid, base in db.query(GanttBaseline.project_id, GanttBaseline.id).filter(
                GanttBaseline.project_id.in_(trozo), GanttBaseline.is_current.is_(True)):
            vigentes.setdefault(pid, base)  # una vigente por proyecto; si hubiera dos, la primera, como antes
    for trozo in _en_trozos(list(vigentes.values())):
        pre.tareas.update(_tareas_de_lineas_base(db, trozo, dia, calendario))
    pre.bases = {pid: base for pid, base in vigentes.items() if pid in pre.tareas}
    for trozo in _en_trozos([i for i in ids if i not in pre.bases]):
        pre.tareas.update(_tareas_del_plan(db, trozo, dia, calendario))
    # La tarifa media solo valora las horas de los proyectos sin coste en la línea base ni presupuesto.
    pre.tarifas = _tarifas_medias(db, [p.id for p in proyectos if not p.budget_amount and p.id in pre.tareas
                                       and pre.tareas[p.id].total[1] and not (
                                           p.id in pre.bases and pre.tareas[p.id].total[0])])
    return pre


def _tareas_de_lineas_base(db: Session, bases: list[str], dia: date, calendario) -> dict[str, _Tareas]:
    """``{proyecto: _Tareas}`` de las líneas base, con el avance de hoy de cada tarea (0 si ya no está en el plan)."""
    F = GanttBaselineTask
    q = (db.query(F).join(GanttBaseline, GanttBaseline.id == F.baseline_id)
         .join(Project, Project.id == GanttBaseline.project_id)
         .outerjoin(Task, and_(Task.id == F.task_id, Task.project_id == GanttBaseline.project_id,
                               Task.is_active.is_(True), Task.status != TaskStatus.cancelled))
         .filter(F.baseline_id.in_(bases)))
    avance = case((Task.id.is_(None), 0.0), else_=_avance_sql())
    return _sumar_tareas(q, GanttBaseline.project_id, cast(F.planned_cost, Float), F.estimated_hours,
                         F.start_date, F.end_date, avance, dia, calendario)


def _tareas_del_plan(db: Session, ids: list[str], dia: date, calendario) -> dict[str, _Tareas]:
    """``{proyecto: _Tareas}`` de las tareas vivas de los proyectos sin línea base."""
    q = db.query(Task).join(Project, Project.id == Task.project_id).filter(
        Task.project_id.in_(ids), Task.is_active.is_(True), Task.status != TaskStatus.cancelled)
    return _sumar_tareas(q, Task.project_id, literal(0.0), Task.estimated_hours, Task.start_date, Task.due_date,
                         _avance_sql(), dia, calendario)


def _sumar_tareas(q, proyecto, coste, horas, inicio, fin, avance, dia: date, calendario) -> dict[str, _Tareas]:
    """Suma las tareas de `q` por proyecto. Lo que ya acabó cuenta entero; lo que está a mitad viene por ventana, y
    qué parte ha pasado lo dice el calendario laboral. Sin fechas, la ventana del proyecto (`_con_ventana_del_proyecto`)."""
    propias = and_(inicio.isnot(None), fin.isnot(None))
    del_proyecto = Project.end_date_planned >= Project.start_date
    ini = case((propias, inicio), (del_proyecto, Project.start_date), else_=None)
    hasta = case((propias, fin), (del_proyecto, Project.end_date_planned), else_=None)
    a_medias = and_(ini <= dia, hasta > dia)
    acabada = case((hasta <= dia, 1.0), else_=0.0)
    ventana = (case((a_medias, ini), else_=None), case((a_medias, hasta), else_=None))
    pesos = (func.coalesce(coste, 0.0), func.coalesce(horas, 0.0), literal(1.0))
    filas = q.with_entities(
        proyecto, *ventana, func.count(), func.count(hasta), *(func.sum(p) for p in pesos),
        *(func.sum(p * avance) for p in pesos), *(func.sum(p * acabada) for p in pesos)).group_by(proyecto, *ventana)
    salida: dict[str, _Tareas] = {}
    for pid, a, b, n, con_fechas, *sumas in filas:
        t = salida.setdefault(pid, _Tareas())
        total, ganado, planificado = (tuple(map(float, sumas[i:i + 3])) for i in (0, 3, 6))
        if a is not None:
            cal, a, b = calendario(pid), _dia(a), _dia(b)
            pasado = cal.laborables_en(a, dia) / (cal.laborables_en(a, b) or 1)
            planificado = tuple(x * pasado for x in total)
        t.n += n
        t.con_fechas += con_fechas
        t.total, t.ganado, t.planificado = (tuple(x + y for x, y in zip(antes, mas, strict=True)) for antes, mas in (
            (t.total, total), (t.ganado, ganado), (t.planificado, planificado)))
    return salida


def _dia(valor) -> date:
    """Una fecha calculada en la base: `date` en PostgreSQL, texto en SQLite."""
    return date.fromisoformat(valor) if isinstance(valor, str) else valor


def evm_de_proyecto(db: Session, proyecto: Project, *, dia: Optional[date] = None,
                    ac: Optional[float] = None, precarga: Optional[PrecargaEVM] = None) -> dict:
    """El valor ganado de un proyecto a una fecha (hoy por defecto).

    `ac` permite a rentabilidad pasar el coste de su rango de fechas; `precarga` (de `precargar`, que ya lleva su
    fecha), calcular una lista sin consultas por proyecto. Uno suelto es una lista de uno.
    """
    pre = precarga or precargar(db, [proyecto], dia)
    t = pre.tareas.get(proyecto.id) or _Tareas()
    base_id = pre.bases.get(proyecto.id)
    desde = 0 if base_id else 1
    bac = (t.total[0] if base_id else 0) or proyecto.budget_amount or (
        t.total[1] * float(pre.tarifas.get(proyecto.id) or 0.0))
    pv = bac * t.parte(t.planificado, desde) if t.con_fechas else None
    ev = bac * t.parte(t.ganado, desde)
    ac = coste_real(db, proyecto.id, proyecto) if ac is None else ac
    pct_complete = (ev / bac * 100) if bac else (t.ganado[2] / t.n * 100 if t.n else 0.0)
    pct_planned = (pv / bac * 100) if (bac and pv is not None) else None
    ind = indicadores(bac, pv, ev, ac, pct_complete)
    return {
        "bac": ind.bac, "pv": ind.pv, "ev": ind.ev, "ac": ind.ac,
        "cpi": ind.cpi, "spi": ind.spi, "cv": ind.cv, "sv": ind.sv,
        "eac": ind.eac, "etc": ind.etc, "vac": ind.vac, "tcpi": ind.tcpi,
        "pct_complete": round(pct_complete, 1),
        "pct_planned": round(pct_planned, 1) if pct_planned is not None else None,
        "pv_source": "baseline" if base_id else "current_plan",
        "baseline_id": base_id,
        "has_schedule": pv is not None,
    }


# ── Curva S ──────────────────────────────────────────────────────────────────

def guardar_punto(db: Session, proyecto: Project, dia: Optional[date] = None) -> None:
    """Un punto de la curva S (uno por proyecto y día: si ya existe, se pisa)."""

    dia = dia or timeutil.today()
    d = evm_de_proyecto(db, proyecto, dia=dia)
    fila = (db.query(EvmSnapshot)
            .filter(EvmSnapshot.project_id == proyecto.id, EvmSnapshot.snapshot_date == dia).first())
    if fila is None:
        fila = EvmSnapshot(organization_id=proyecto.organization_id, project_id=proyecto.id, snapshot_date=dia)
        db.add(fila)
        # La sesion no hace autoflush: sin esto, un segundo punto del mismo dia en la
        # misma transaccion no ve el primero y choca con la unica (proyecto, dia).
        db.flush()
    fila.baseline_id = d["baseline_id"]
    fila.bac, fila.pv, fila.ev, fila.ac = d["bac"], d["pv"], d["ev"], d["ac"]
    fila.cpi, fila.spi = d["cpi"], d["spi"]
    fila.pct_complete, fila.pct_planned = d["pct_complete"], d["pct_planned"]


def guardar_puntos_de_la_organizacion(db: Session, org_id: Optional[str]) -> dict:
    """Trabajo diario del worker: un punto por proyecto activo o en pausa."""
    # import tardío: los tests sustituyen `get_runtime_bool`
    from app.services.settings_service import get_runtime_bool
    if not get_runtime_bool(db, "EVM_SNAPSHOTS_ENABLED", org_id):
        return {"skipped": "EVM_SNAPSHOTS_ENABLED desactivado"}
    proyectos = db.query(Project).filter(
        Project.organization_id == org_id,
        Project.status.in_([ProjectStatus.active, ProjectStatus.on_hold]),
        Project.is_active.is_(True)).all()
    for p in proyectos:
        guardar_punto(db, p)
    db.commit()
    return {"projects": len(proyectos)}


def curva_s(db: Session, user, project_id: str) -> dict:
    """Histórico (PV, EV, AC reales de cada día guardado) y el PV previsto de la
    línea base hasta su fin, semana a semana, para dibujar la curva completa."""
    # import tardío: los tests sustituyen `get_runtime_int`
    from app.services.settings_service import get_runtime_int

    proyecto = proyecto_visible(db, user, project_id)
    tope = get_runtime_int(db, "EVM_CURVE_MAX_POINTS", proyecto.organization_id) or 0
    filas = (db.query(EvmSnapshot).filter(EvmSnapshot.project_id == project_id)
             .order_by(EvmSnapshot.snapshot_date.desc()).limit(max(1, tope)).all())
    historico = [{
        "date": f.snapshot_date.isoformat(), "pv": f.pv, "ev": f.ev, "ac": f.ac,
        "cpi": f.cpi, "spi": f.spi, "pct_complete": f.pct_complete, "pct_planned": f.pct_planned,
    } for f in reversed(filas)]

    hoy_d = evm_de_proyecto(db, proyecto)
    partidas = _partidas(db, proyecto)
    cal = calendario_de_empresa(db, proyecto.organization_id)
    fechas = [p.inicio for p in partidas if p.inicio] + [p.fin for p in partidas if p.fin]
    plan = []
    if fechas:
        d, fin = min(fechas), max(fechas)
        while d <= fin + timedelta(days=6):
            plan.append({"date": d.isoformat(), "pv": round(_pv_a(partidas, d, cal) or 0, 2)})
            d += timedelta(days=7)
    return {"project_id": project_id, "today": hoy_d,
            "history": historico, "planned": plan}


def guardar_punto_de_hoy(db: Session, proyecto: Project) -> None:
    """«Guardar hoy un punto de la curva S» desde la pantalla: guarda y confirma."""
    guardar_punto(db, proyecto)
    db.commit()
