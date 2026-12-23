"""Listas que hacían una consulta por fila (15-12-2026, medido en la demo): riesgo de proyectos (709 consultas), EVM de
la cartera (2.523). El número de lecturas no depende de cuántas filas hay."""
from __future__ import annotations

import uuid
from contextlib import contextmanager
from datetime import timedelta

import pytest
from sqlalchemy import event

from app.core import timeutil
from app.models.project import Project, ProjectStatus, ProjectType
from app.models.task import Task, TaskStatus

pytestmark = pytest.mark.usefixtures("reloj_fijo")


@contextmanager
def _contar(db):
    total = [0]

    def _una(_c, _cur, sql, *_a):
        total[0] += sql.lstrip().upper().startswith(("SELECT", "WITH"))
    event.listen(db.bind, "before_cursor_execute", _una)
    try:
        yield total
    finally:
        event.remove(db.bind, "before_cursor_execute", _una)


def _proyecto(db, i: int) -> Project:
    hoy = timeutil.today()
    p = Project(code=f"LSC-{i}-{uuid.uuid4().hex[:4]}", name=f"Proyecto {i}", status=ProjectStatus.active,
                project_type=ProjectType.development, budget_amount=1000.0 * (i + 1), organization_id="1",
                start_date=hoy - timedelta(days=50), end_date_planned=hoy + timedelta(days=50))
    db.add(p)
    db.flush()
    for estado in (TaskStatus.done, TaskStatus.todo):
        db.add(Task(title="t", code=f"LSC-{uuid.uuid4().hex[:8]}", project_id=p.id, status=estado, organization_id="1", estimated_hours=5))
    db.commit()
    return p


def _riesgo(db):
    from app.services.cab_service import get_risk_scores
    return {r["project_id"]: r for r in get_risk_scores(True, db)["projects"]}


def _evm(db):
    from app.services.project_service import calculate_evm_portfolio
    return {r["project_id"]: r for r in calculate_evm_portfolio(db)}


@pytest.mark.parametrize("lista", [_riesgo, _evm])
def test_la_lista_no_crece_con_los_proyectos(db, lista):
    _proyecto(db, 0)
    lista(db)                       # ajustes en caché
    with _contar(db) as con_uno:
        lista(db)
    proyectos = [_proyecto(db, i) for i in range(1, 6)]
    with _contar(db) as con_seis:
        filas = lista(db)
    assert {p.id for p in proyectos} <= filas.keys()
    assert con_seis[0] <= con_uno[0]


def test_el_evm_de_la_lista_es_el_de_la_ficha(db):
    from app.services.project_service import calculate_evm
    p = _proyecto(db, 3)
    ficha, fila = calculate_evm(p.id, db), _evm(db)[p.id]
    assert fila == {k: ficha[k] for k in fila}


def test_un_calculo_conjunto_que_falla_no_deja_a_todos_sin_riesgo(db, monkeypatch):
    from app.services import riesgo_de_proyecto as riesgo
    bueno, malo = _proyecto(db, 1), _proyecto(db, 2)
    real = riesgo.calcular_en_bloque

    def _falla(sesion, proyectos):
        if malo.id in {p.id for p in proyectos}:
            raise ValueError("datos malos")
        return real(sesion, proyectos)
    monkeypatch.setattr(riesgo, "calcular_en_bloque", _falla)
    r = riesgo.vigentes(db, [bueno, malo], refrescar=True)
    assert r[bueno.id]["nivel"] and isinstance(r[malo.id], ValueError)
