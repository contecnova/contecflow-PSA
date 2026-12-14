"""El export de imputaciones no puede gastar consultas por fila (14-12-2026).

Medido con la demo: `GET /analytics/exports/imputations-csv` de un año hacía 4.245 consultas,
porque cada fila cargaba usuario, proyecto y tarea por separado. Con `selectinload` son
un número fijo, haya 10 filas o 10.000.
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


def _sembrar(db, proyectos: int, por_proyecto: int, desde: int = 0):
    from app.models.imputation import Imputation
    from app.models.project import Project, ProjectType
    from app.models.task import Task

    for i in range(desde, desde + proyectos):
        p = Project(name=f"Export {i}", code=f"EXP{i}", project_type=ProjectType.development)
        db.add(p)
        db.flush()
        t = Task(project_id=p.id, code=f"EXT{i}", title=f"Tarea {i}", estimated_hours=1.0)
        db.add(t)
        db.flush()
        for d in range(por_proyecto):
            usuario = "dev-test-id" if d % 2 else "pm-test-id"
            db.add(Imputation(user_id=usuario, project_id=p.id, task_id=t.id,
                              date=date(2026, 11, 1 + d), hours=1, description="x"))
    db.commit()
    db.expunge_all()


def _exportar(db):
    from app.api.v1.endpoints.analytics_extended import _filas_de_imputaciones
    from app.services.analytics_service import get_imputations_for_export

    return _filas_de_imputaciones(get_imputations_for_export(db, None, None, None), con_costes=True)


def test_las_consultas_no_crecen_con_las_filas(db):
    _sembrar(db, proyectos=2, por_proyecto=2)
    filas_pocas, pocas = _contar(db, lambda: _exportar(db))
    db.expunge_all()
    _sembrar(db, proyectos=6, por_proyecto=8, desde=10)
    filas_muchas, muchas = _contar(db, lambda: _exportar(db))

    assert len(filas_pocas) == 4 and len(filas_muchas) == 52
    assert muchas == pocas, f"{pocas} consultas con 4 filas y {muchas} con 52"
    assert muchas <= 6, f"{muchas} consultas"  # imputaciones + usuario, proyecto y tarea + la sesión
    # Y los nombres siguen saliendo (usuario, proyecto, tarea).
    assert all(f[1] and f[2] and f[3] for f in filas_muchas)
