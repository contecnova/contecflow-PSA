"""PENDIENTE 79: peticiones que se pasaban del presupuesto sin más volumen (docs/RENDIMIENTO.md).

- `GET /timesheets/my` lee las semanas de una vez y no escribe si nada cambia; da lo mismo que semana a semana.
- `memo_de_lectura`: dentro de `leyendo` lee una vez; fuera, siempre. El ámbito de lectura solo ahorra consultas.
- `GET /absences/inbox` lee en lote: las mismas consultas con 2 que con 6 peticiones.
"""
from datetime import date, timedelta

import pytest
from sqlalchemy import event

from app.core import timeutil
from tests.conftest import auth

pytestmark = pytest.mark.usefixtures("reloj_fijo")


def _lunes() -> date:
    hoy = timeutil.today()
    return hoy - timedelta(days=hoy.weekday())


def _imputar(client, pm_token, dev_token, horas: float) -> None:
    r = client.post("/api/v1/projects", json={"name": "P79", "code": "P79A", "status": "active",
                                              "billing_type": "time_material"}, headers=auth(pm_token))
    pid = r.json()["data"]["id"]
    client.post(f"/api/v1/projects/{pid}/members", json={"user_id": "dev-test-id", "role": "developer"},
                headers=auth(pm_token))
    r = client.post("/api/v1/imputations", json={"project_id": pid, "date": str(timeutil.today()), "hours": horas,
                                                  "description": "Trabajo", "is_billable": True},
                    headers=auth(dev_token))
    assert r.status_code in (200, 201), r.text


def test_mis_partes_no_escribe_si_nada_cambia(client, dev_token, pm_token, db):
    _imputar(client, pm_token, dev_token, 6)
    primera = client.get("/api/v1/timesheets/my", headers=auth(dev_token))
    assert primera.status_code == 200
    sentencias = []

    def contar(conn, cursor, sentencia, *_a):
        sentencias.append(sentencia)
    motor = db.get_bind()
    event.listen(motor, "before_cursor_execute", contar)
    try:
        segunda = client.get("/api/v1/timesheets/my", headers=auth(dev_token))
    finally:
        event.remove(motor, "before_cursor_execute", contar)
    assert segunda.status_code == 200
    assert segunda.json()["items"] == primera.json()["items"]
    escrituras = [s for s in sentencias if s.lstrip().upper().startswith(("INSERT", "UPDATE", "DELETE"))]
    assert not [s for s in escrituras if "timesheets" in s.lower()], escrituras
    # Antes, ~7 por semana (8 semanas: 55 en total con la sesión); ahora dos lecturas para todas.
    assert sum("FROM timesheets" in s or "FROM imputations" in s for s in sentencias) == 2, sentencias
    esta_semana = segunda.json()["items"][0]
    assert esta_semana["week_start"] == str(_lunes()) and esta_semana["total_hours"] == 6


def test_en_lote_da_lo_mismo_que_semana_a_semana(client, dev_token, pm_token, db):
    from app.services.psa_flows import (
        sync_timesheet_from_imputations_flow,
        sync_timesheets_of_weeks,
    )
    _imputar(client, pm_token, dev_token, 4)
    semanas = [_lunes() - timedelta(weeks=w) for w in range(3)]
    en_lote = [(t.week_start, t.total_hours, t.billable_hours, t.total_cost, t.status)
               for t in sync_timesheets_of_weeks(db, "dev-test-id", semanas)]
    una_a_una = [(t.week_start, t.total_hours, t.billable_hours, t.total_cost, t.status)
                 for t in (sync_timesheet_from_imputations_flow(db, "dev-test-id", s) for s in semanas)]
    assert en_lote == una_a_una
    assert en_lote[0][1] == 4


def test_memo_de_lectura_solo_dentro_del_bloque(db):
    from app.core.memo_de_lectura import leyendo, memo
    llamadas = []

    def cargar():
        llamadas.append(1)
        return [len(llamadas)]
    memo(db, "x", cargar)
    memo(db, "x", cargar)
    assert len(llamadas) == 2  # fuera: siempre
    with leyendo(db):
        assert memo(db, "x", cargar) == memo(db, "x", cargar) == [3]
        with leyendo(db):  # anidado: la misma memoria
            assert memo(db, "x", cargar) == [3]
    assert len(llamadas) == 3
    assert "_memo_de_lectura" not in db.info


def test_ambito_de_lectura_solo_ahorra_consultas(db):
    """El ámbito (`declarar_ambito`) solo vale dentro de `leyendo`, solo para lo que cubre y se borra al salir; los
    festivos de un rango leídos del ámbito son los mismos que leídos sueltos."""
    from app.core.memo_de_lectura import ambito, declarar_ambito, leyendo
    from app.models.settings import Holiday
    from app.services.ausencias import turnos
    hoy = timeutil.today()
    for i in (1, 20, 40):
        db.add(Holiday(organization_id="1", name=f"F{i}", date=hoy + timedelta(days=i)))
    db.flush()
    sueltos = sorted(h.name for h in turnos.festivos(db, hoy, hoy + timedelta(days=30)))
    declarar_ambito(db, ["a"], hoy, hoy + timedelta(days=60))  # fuera de `leyendo`: nada
    assert ambito(db, ["a"]) is None
    with leyendo(db):
        declarar_ambito(db, ["a", "b"], hoy, hoy + timedelta(days=60))
        assert ambito(db, ["a"], hoy, hoy + timedelta(days=10)) is not None
        assert ambito(db, ["c"]) is None and ambito(db, None, hoy - timedelta(days=1), hoy) is None
        consultas = []
        escucha = lambda *a: consultas.append(1)  # noqa: E731
        event.listen(db.get_bind(), "before_cursor_execute", escucha)
        try:
            del_ambito = sorted(h.name for h in turnos.festivos(db, hoy, hoy + timedelta(days=30)))
            turnos.festivos(db, hoy + timedelta(days=10), hoy + timedelta(days=50))
        finally:
            event.remove(db.get_bind(), "before_cursor_execute", escucha)
        assert del_ambito == sueltos == ["F1", "F20"]
        assert len(consultas) == 1  # los del ámbito una vez; cada rango filtra
    assert ambito(db, ["a"]) is None


def test_la_bandeja_de_ausencias_no_crece_en_consultas_con_las_filas(client, admin_token, db):
    """PENDIENTE 79: la bandeja de ausencias lee en lote (ámbito de lectura): con 2 o con 6 peticiones de personas
    distintas, las mismas consultas."""
    import uuid

    from app.models.resources import Absence, AbsenceStatus
    from tests.conftest import usuario_de_prueba
    inicio = timeutil.today() + timedelta(days=30)

    def pedir(n: int) -> None:
        for i in range(n):
            u = usuario_de_prueba(db, f"bandeja79-{uuid.uuid4().hex[:8]}", "1")
            db.add(Absence(id=str(uuid.uuid4()), organization_id="1", user_id=u.id, type="vacation",
                           status=AbsenceStatus.pending, start_date=inicio + timedelta(days=i),
                           end_date=inicio + timedelta(days=i + 2), working_days=3, is_active=True))
        db.commit()

    def medir() -> tuple[int, int]:
        consultas = []
        escucha = lambda *a: consultas.append(1)  # noqa: E731
        event.listen(db.get_bind(), "before_cursor_execute", escucha)
        try:
            r = client.get("/api/v1/absences/inbox", headers=auth(admin_token))
        finally:
            event.remove(db.get_bind(), "before_cursor_execute", escucha)
        assert r.status_code == 200, r.text
        return len(r.json()["data"]), len(consultas)

    pedir(2)
    medir()  # calentar (catálogos y ajustes en memoria)
    filas_2, consultas_2 = medir()
    pedir(4)
    filas_6, consultas_6 = medir()
    assert (filas_2, filas_6) == (2, 6)
    assert consultas_6 == consultas_2
