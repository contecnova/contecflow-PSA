"""La rentabilidad de la cartera no puede gastar consultas por proyecto (14-12-2026).

Medido con la demo: `GET /profitability/summary` hacía 1.556 consultas (60-100 s), porque el valor ganado de cada
proyecto leía sus tareas, su línea base, las filas de la línea base y la tarifa media uno a uno. Ahora se precargan
en bloque (`evm_service.precargar`) y el número de consultas no depende de cuántos proyectos haya.
"""
from __future__ import annotations

from datetime import date

from sqlalchemy import event as sa_event


def _contar(db, funcion):
    enlace, cuenta = db.get_bind(), {"n": 0}

    def contar(*_):
        cuenta["n"] += 1

    sa_event.listen(enlace, "before_cursor_execute", contar)
    try:
        resultado = funcion()
    finally:
        sa_event.remove(enlace, "before_cursor_execute", contar)
    return resultado, cuenta["n"]


def _sembrar(db, proyectos: int, desde: int = 0):
    from app.models.marketplace import GanttBaseline, GanttBaselineTask
    from app.models.imputation import Imputation
    from app.models.project import Project, ProjectStatus, ProjectType
    from app.models.task import Task

    for i in range(desde, desde + proyectos):
        # Uno de cada dos sin presupuesto (BAC de respaldo con la tarifa media) y uno de cada tres con línea base.
        p = Project(name=f"Rent {i}", code=f"REN{i}", project_type=ProjectType.development,
                    status=ProjectStatus.active, budget_amount=None if i % 2 else 10000.0,
                    start_date=date(2026, 1, 1), end_date_planned=date(2026, 12, 31))
        db.add(p)
        db.flush()
        tareas = []
        for j in range(3):
            t = Task(project_id=p.id, code=f"RT{i}-{j}", title=f"Tarea {j}", estimated_hours=10.0)
            db.add(t)
            tareas.append(t)
        db.flush()
        db.add(Imputation(user_id="dev-test-id", project_id=p.id, task_id=tareas[0].id, date=date(2026, 3, 2),
                          hours=4, hourly_rate_snapshot=50, description="x"))
        if i % 3 == 0:
            b = GanttBaseline(project_id=p.id, name="Base", is_current=True, baseline_date=date(2026, 1, 15))
            db.add(b)
            db.flush()
            for t in tareas:
                db.add(GanttBaselineTask(baseline_id=b.id, task_id=t.id, planned_cost=100.0, estimated_hours=10.0,
                                         start_date=date(2026, 2, 1), end_date=date(2026, 6, 30)))
    db.commit()
    db.expunge_all()


def _cartera(db):
    from app.api.v1.endpoints.profitability import _rentabilidad_de_todos
    return _rentabilidad_de_todos(db, None, None, None, None)


def test_las_consultas_no_crecen_con_los_proyectos(db):
    _sembrar(db, 3)
    pocos, n_pocos = _contar(db, lambda: _cartera(db))
    db.expunge_all()
    _sembrar(db, 9, desde=10)
    muchos, n_muchos = _contar(db, lambda: _cartera(db))

    assert len(pocos) == 3 and len(muchos) == 12
    assert n_muchos == n_pocos, f"{n_pocos} consultas con 3 proyectos y {n_muchos} con 12"


def test_mismo_resultado_que_proyecto_a_proyecto(db):
    """La precarga no cambia ninguna cifra: se compara con el cálculo de un solo proyecto, sin precarga."""
    from app.models.project import Project
    from app.services import profitability_service as ps

    _sembrar(db, 6)
    en_bloque = {r["project_id"]: r for r in _cartera(db)}
    for p in db.query(Project).filter(Project.code.like("REN%")).all():
        suelto = ps.calc_project_profitability(p, db)
        for clave in ("bac", "pv", "ev", "ac", "cpi", "spi", "eac", "risk_flag", "forecast_cost"):
            if clave in suelto:
                assert en_bloque[p.id][clave] == suelto[clave], (p.code, clave)
