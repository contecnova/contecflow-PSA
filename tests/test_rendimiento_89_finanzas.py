"""PENDIENTE 88/89 (17-12-2026): rentabilidad, valor ganado, previsión, partes y presupuestos con la demo de 10 años.

Lo que se fija aquí: las consultas no crecen con las filas (ni con los ejercicios) y los atajos dan lo mismo que la
cuenta completa. Docs: docs/RENDIMIENTO.md.
"""
from __future__ import annotations

import time
from datetime import date, timedelta
from types import SimpleNamespace

import pytest
from sqlalchemy import event

from app.models.financial import Timesheet, TimesheetStatus
from app.models.imputation import Imputation
from app.models.mfa import Budget
from app.models.project import Project, ProjectStatus, ProjectType
from app.models.task import Task
from app.models.user import User

ORG = {"organization_id": "1"}


def _consultas(db, hacer) -> int:
    n: list = []
    contar = lambda *a: n.append(1)  # noqa: E731
    db.expire_all()
    event.listen(db.get_bind(), "before_cursor_execute", contar)
    try:
        hacer()
    finally:
        event.remove(db.get_bind(), "before_cursor_execute", contar)
    return len(n)


def _sembrar(db, cuantos: int, desde: int = 0) -> None:
    """Personas con su parte, y proyectos con tareas, horas (facturables y no) y un presupuesto de otro ejercicio."""
    lunes = date(2026, 1, 5)
    for i in range(desde, desde + cuantos):
        uid, pid, anio = f"u-fin{i}", f"p-fin{i}", 2018 + i
        db.add(User(id=uid, username=uid, email=f"{uid}@example.com", full_name=f"Persona {i:02d}", role="developer",
                    hashed_password="x", hourly_rate=20 + i, is_active=True, **ORG))
        db.add(Project(id=pid, code=pid.upper(), name=pid, status=ProjectStatus.active, contract_amount=1000,
                       project_type=ProjectType.development, start_date=lunes, end_date_planned=date(2026, 12, 31), **ORG))
        db.flush()
        db.add(Timesheet(user_id=uid, week_start=lunes + timedelta(weeks=i), week_end=lunes + timedelta(weeks=i, days=6),
                         status=TimesheetStatus.submitted, total_hours=8 + i, **ORG))
        db.add(Budget(name=f"Ejercicio {anio}", year=anio, ambito="proyecto", project_id=pid, currency="EUR", version=1,
                      estado="aprobado", periodo_desde=date(anio, 1, 15), periodo_hasta=date(anio, 12, 31), **ORG))
        for k in range(2):
            db.add(Task(code=f"TF{i}-{k}", title=f"T{i}-{k}", project_id=pid, assignee_id=uid, estimated_hours=10, start_date=lunes,
                        due_date=date(2026, 2, 1), **ORG))
            db.add(Imputation(user_id=uid, project_id=pid, date=lunes + timedelta(days=k), hours=2 + i, is_billable=bool(k),
                              cost_amount=10.005, **ORG))
            db.add(Imputation(user_id=uid, project_id=pid, date=date(anio, 1, 10 + 10 * k), hours=1, cost_amount=7, **ORG))
    db.commit()


def _rentabilidad(db, admin):
    from app.api.v1.endpoints.profitability import _rentabilidad_de_todos
    return _rentabilidad_de_todos(db, None, None, None, None)


def _evm(db, admin):
    from app.services.project_service import calculate_evm_portfolio
    return calculate_evm_portfolio(db)


def _semanas(db, admin):
    from app.api.v1.endpoints.resource_forecast import forecast_heatmap
    return forecast_heatmap(weeks=8, department=None, from_date=date(2026, 1, 5), p=SimpleNamespace(origen="defecto"),
                            db=db, current_user=admin)


def _partes(db, admin):
    from app.services.timesheet_service import list_team_timesheets
    return list_team_timesheets(db, None, None, None).items


def _presupuestos(db, admin):
    from app.services.budgets_service import listar
    return listar(db, admin)


@pytest.mark.parametrize("pantalla", [_rentabilidad, _evm, _semanas, _partes, _presupuestos],
                         ids=["rentabilidad", "valor_ganado", "prevision", "partes", "presupuestos_de_todos_los_anios"])
def test_las_consultas_no_crecen_con_las_filas(db, pantalla):
    admin = db.query(User).filter(User.username == "admin").one()
    _sembrar(db, 3)
    pantalla(db, admin)      # ajustes en su caché
    con_tres = _consultas(db, lambda: pantalla(db, admin))
    _sembrar(db, 3, desde=3)
    pantalla(db, admin)      # el alta de personas vacía los horarios y turnos recordados
    con_seis = _consultas(db, lambda: pantalla(db, admin))
    assert con_seis <= con_tres, (con_tres, con_seis)
    assert con_seis <= 40


def test_los_presupuestos_de_varios_anios_dan_lo_mismo_juntos_que_uno_a_uno(db):
    from app.services.presupuestos_real import RealEnLote, por_lotes
    _sembrar(db, 4)
    presupuestos = db.query(Budget).filter(Budget.name.like("Ejercicio%")).order_by(Budget.year).all()
    juntos = {b.year: lote.real(b) for b, lote in por_lotes(db, presupuestos)}
    assert juntos == {b.year: RealEnLote(db, [b]).real(b) for b in presupuestos}
    # Empieza el 15: de las dos horas sueltas de enero (días 10 y 20) solo cuenta la segunda.
    assert juntos[2018]["2018-01"]["personal"] == pytest.approx(7)


def test_los_partes_llevan_la_persona_y_la_nota_en_el_idioma_del_lector(db):
    from app.services.textos_guardados import pintar
    _sembrar(db, 2)
    parte = db.query(Timesheet).filter(Timesheet.user_id == "u-fin1").one()
    parte.review_notes = "respaldo"
    db.commit()
    filas = {f["user_id"]: f for f in _partes(db, None)}
    assert filas["u-fin1"]["user_name"] == "Persona 01"
    assert filas["u-fin1"]["review_notes"] == "respaldo"
    parte.review_notes_key, parte.review_notes_params = "clave.que.no.existe", None
    db.commit()
    filas = {f["user_id"]: f for f in _partes(db, None)}
    assert filas["u-fin1"]["review_notes"] == pintar("clave.que.no.existe", None, "respaldo", None)


def test_el_descarte_previo_de_duplicados_no_pierde_ninguna_pareja():
    from app.services.cmdb.models import _parejas_posibles, ci_similarity_score
    nombres = ["srv-web-01", "srv-web-02", "SRV-WEB-01 ", "db-prod", "prod-db", "", None, "router-madrid", "srv-web-1"]
    cis = [SimpleNamespace(name=n, hostname=h, ip_address=ip, ci_type=t, environment="prod", organization_id=o)
           for n in nombres for h, ip, t, o in (("a.local", "10.0.0.1", "server", "1"), (None, None, "server", "1"),
                                                ("b.local", "10.0.0.1", "network", "2"))]
    for minimo in (0.3, 0.6, 0.85):
        todas = [(a, b) for i, a in enumerate(cis) for b in cis[i + 1:]
                 if a.organization_id == b.organization_id and ci_similarity_score(a, b) >= minimo]
        rapidas = [(a, b) for a, b in _parejas_posibles(cis, minimo) if ci_similarity_score(a, b) >= minimo]
        assert [(id(a), id(b)) for a, b in rapidas] == [(id(a), id(b)) for a, b in todas]


def test_ver_el_almacen_no_espera_a_la_primera_medida(monkeypatch):
    import threading

    from app.services import almacen_local
    monkeypatch.setattr(almacen_local, "_cache", {"bytes": None, "caduca": 0.0, "durante": 0})
    monkeypatch.setattr(almacen_local, "_medida", threading.Event())
    monkeypatch.setattr(almacen_local, "_hilo", None)
    seguir = threading.Event()
    monkeypatch.setattr(almacen_local, "_medir", lambda: seguir.wait(5) and 1024)
    inicio = time.monotonic()
    usado = almacen_local.uso_bytes(esperar=False)
    tardo = time.monotonic() - inicio
    seguir.set()
    almacen_local._hilo.join(5)
    assert usado is None and tardo < 1
    assert almacen_local.uso_bytes() == 1024
