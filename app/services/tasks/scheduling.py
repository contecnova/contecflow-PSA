"""
tasks/scheduling.py — Replanificación en cascada al mover el fin de una tarea.

Exports:
    cascade_reschedule

Proyectos — planificador (16-11-2026). Antes solo seguía vínculos fin-inicio y
contaba días naturales. Ahora sigue los cuatro tipos (FS, SS, FF, SF) con su
desfase, en días laborables del calendario de cada tarea (el de la persona
asignada: festivos de la empresa y sus ausencias aprobadas), y usa las mismas
reglas que el camino crítico (`planificador/cpm.py`: `inicio_minimo`), así que
cascada y CPM no pueden discrepar.

Solo **empuja**: una sucesora se mueve si el vínculo ya no se cumple; si sigue
cumpliéndose, se queda donde la puso quien planifica. Al moverla se conserva su
duración en días laborables. Las terminadas no se mueven.
"""
from __future__ import annotations

from collections import deque
from datetime import date

from sqlalchemy.orm import Session

from app.models.bookings import TaskDependency
from app.models.project import Project
from app.models.task import Task, TaskStatus
from app.core.codigos_de_error import error
from app.services.textos_de_salida import texto
from app.services.planificador.calendario import cargar_calendarios
from app.services.planificador.cpm import inicio_minimo


def _fila(t: Task, inicio_ant, fin_ant) -> dict:
    return {
        "task_id": t.id,
        "title": t.title,
        "old_start_date": str(inicio_ant) if inicio_ant else None,
        "new_start_date": str(t.start_date) if t.start_date else None,
        "old_due_date": str(fin_ant) if fin_ant else None,
        "new_due_date": str(t.due_date) if t.due_date else None,
        "shift_days": (t.due_date - fin_ant).days if (t.due_date and fin_ant) else 0,
    }


class _Red:
    """Las tareas planificables del proyecto, sus vínculos de calendario y sus duraciones laborables."""

    def __init__(self, db: Session, raiz: Task, new_end_date: date):
        # import tardío: ciclo con app.services.planificador.servicio
        from app.services.planificador.servicio import duracion_de, tareas_planificables

        proyecto = db.query(Project).filter(Project.id == raiz.project_id).first()
        self.tareas = {t.id: t for t in tareas_planificables(db, raiz.project_id)}
        self.tareas.setdefault(raiz.id, raiz)
        self.cal_empresa, self.por_persona = cargar_calendarios(
            db, getattr(proyecto, "organization_id", None),
            {t.assignee_id for t in self.tareas.values() if t.assignee_id},
            min(raiz.due_date, new_end_date))
        self.duraciones = {tid: duracion_de(t, self.cal(t)) for tid, t in self.tareas.items()}
        deps = db.query(TaskDependency).filter(
            TaskDependency.predecessor_id.in_(list(self.tareas)), TaskDependency.successor_id.in_(list(self.tareas)),
            TaskDependency.is_active.is_(True), TaskDependency.link_type == "schedule",
        ).all()
        self.sucesoras: dict[str, list] = {}
        self.predecesoras: dict[str, list] = {}
        for d in deps:
            self.sucesoras.setdefault(d.predecessor_id, []).append(d)
            self.predecesoras.setdefault(d.successor_id, []).append(d)
        # Tope de visitas por tarea (aristas + 1): impide girar sin fin si los datos traen un ciclo.
        self.tope = len(deps) + 1

    def cal(self, t: Task):
        return self.por_persona.get(t.assignee_id, self.cal_empresa)

    def inicio_de(self, t: Task):
        """El inicio planificado, o el que sale de su fin y su duración (None sin fechas)."""
        if t.start_date:
            return t.start_date
        return self.cal(t).inicio_desde(t.due_date, self.duraciones[t.id]) if t.due_date else None

    def inicio_requerido(self, s: Task):
        """El inicio más temprano que exigen los vínculos de sus predecesoras con fin (None si ninguna)."""

        requerido = None
        for p_dep in self.predecesoras.get(s.id, []):
            p = self.tareas[p_dep.predecessor_id]
            if not p.due_date:
                continue
            minimo = inicio_minimo(
                str(getattr(p_dep.dependency_type, "value", p_dep.dependency_type) or "FS"),
                int(p_dep.lag_days or 0), self.inicio_de(p), p.due_date, self.cal_empresa, self.cal(s),
                self.duraciones[s.id])
            requerido = minimo if requerido is None else max(requerido, minimo)
        return requerido


def _terminada(t: Task) -> bool:
    return str(getattr(t.status, "value", t.status)) == TaskStatus.done.value


def _mover_raiz(red: _Red, raiz: Task, new_end_date: date) -> dict:
    """La raíz: nuevo fin, misma duración laborable."""
    inicio_ant, fin_ant = raiz.start_date, raiz.due_date
    raiz.due_date = new_end_date
    if raiz.start_date:
        raiz.start_date = red.cal(raiz).inicio_desde(raiz.due_date, red.duraciones[raiz.id])
    return _fila(raiz, inicio_ant, fin_ant)


def _empujar(red: _Red, s: Task, requerido: date, originales: dict) -> dict:
    """Mueve la sucesora a `requerido` conservando su duración; devuelve su fila (desde sus fechas originales)."""
    ini_ant, fin_ant = originales.setdefault(s.id, (s.start_date, s.due_date))
    nuevo_fin = red.cal(s).fin_desde(requerido, red.duraciones[s.id])
    if s.start_date or not s.due_date:
        s.start_date = requerido
    s.due_date = nuevo_fin
    return _fila(s, ini_ant, fin_ant)


def _sucesoras_a_revisar(red: _Red, actual: str, raiz_id: str, visitas: dict):
    """Las sucesoras de `actual` que pueden moverse (ni la raíz, ni terminadas, ni pasadas de su tope)."""
    for d in red.sucesoras.get(actual, []):
        s = red.tareas.get(d.successor_id)
        if s is None or s.id == raiz_id or _terminada(s):
            continue
        visitas[s.id] = visitas.get(s.id, 0) + 1
        if visitas[s.id] <= red.tope:
            yield s


def cascade_reschedule(task_id: str, new_end_date: date, db: Session) -> dict:
    """Mueve el fin de una tarea y propaga a sus sucesoras con los cuatro tipos de vínculo."""
    # import tardío: ciclo con app.services.planificador.servicio
    from app.services.planificador.servicio import recalcular_si_procede

    raiz = db.query(Task).filter(Task.id == task_id).first()
    if not raiz:
        raise error(404, "no_encontrado", detail="Tarea no encontrada", que="tarea")
    if not raiz.due_date:
        raise error(400, "tarea_raiz_sin_fin")
    if new_end_date == raiz.due_date:
        return {"rescheduled": [], "total_shifted": 0,
                "message": texto("tarea.replanificar.sin_cambio")}

    red = _Red(db, raiz, new_end_date)
    movidas = {raiz.id: _mover_raiz(red, raiz, new_end_date)}

    # En anchura por las sucesoras. Una tarea puede revisitarse si otra de sus
    # predecesoras la vuelve a empujar (hasta el tope de visitas de la red).
    originales: dict[str, tuple] = {}
    cola: deque = deque([raiz.id])
    visitas: dict[str, int] = {}
    while cola:
        for s in _sucesoras_a_revisar(red, cola.popleft(), raiz.id, visitas):
            requerido = red.inicio_requerido(s)
            inicio_actual = red.inicio_de(s)
            if requerido is None or (inicio_actual is not None and inicio_actual >= requerido):
                continue
            # La última posición manda, y la fila pasa al final (orden de la última vez que se movió).
            movidas.pop(s.id, None)
            movidas[s.id] = _empujar(red, s, requerido, originales)
            cola.append(s.id)

    db.commit()
    recalcular_si_procede(db, raiz.project_id)
    filas = list(movidas.values())
    return {"rescheduled": filas, "total_shifted": len(filas)}
