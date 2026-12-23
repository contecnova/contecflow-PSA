"""PENDIENTE 138 y 154 (22-12-2026): listas de tareas, proyectos y saldos por páginas en el servidor, con su orden y
sus cifras de cabecera agregadas en SQL (antes el navegador pedía todas las páginas y contaba lo cargado).

Comprueba: el orden pedido es el que llega y las páginas no se pisan; `/projects/summary` y `/tasks/summary` cuentan
TODAS las filas con los filtros (no la página) y descartan los proyectos terminados en «en riesgo» y «sobre
presupuesto» (PENDIENTE 109); `cifra=` filtra igual que cuenta; `/projects/opciones` es la lista ligera de los
selectores; `/absences/balances?page_size=` devuelve la página con el total real.
"""
from __future__ import annotations

import uuid

import pytest

from app.core import timeutil
from tests.conftest import auth

pytestmark = pytest.mark.usefixtures("reloj_fijo")

ORG = "1"
P = "p138"


@pytest.fixture()
def proyectos(db):
    from app.models.project import Project, ProjectRisk, ProjectStatus
    filas = [
        # código, nombre, estado, riesgo, presupuesto
        ("P138-A", "Alfa 138", ProjectStatus.active, ProjectRisk.high, 1000),
        ("P138-B", "Beta 138", ProjectStatus.active, ProjectRisk.low, None),
        ("P138-C", "Gamma 138", ProjectStatus.completed, ProjectRisk.critical, 1000),   # terminado: no cuenta
        ("P138-D", "Delta 138", ProjectStatus.planning, ProjectRisk.critical, None),
    ]
    ids = []
    for codigo, nombre, estado, riesgo, presupuesto in filas:
        pid = f"{P}-{codigo[-1].lower()}"
        if db.get(Project, pid) is None:
            db.add(Project(id=pid, code=codigo, name=nombre, status=estado, risk_level=riesgo, project_type="consulting",
                           budget_amount=presupuesto, organization_id=ORG))
        ids.append(pid)
    db.commit()
    return ids


def _imputar(db, project_id: str, coste: float) -> None:
    from app.models.imputation import Imputation
    db.add(Imputation(id=str(uuid.uuid4()), organization_id=ORG, user_id="admin-test-id", project_id=project_id,
                      date=timeutil.today(), hours=1, cost_amount=coste, is_active=True))
    db.commit()


def test_resumen_de_proyectos_cuenta_todo_y_descarta_terminados(client, db, admin_token, proyectos):
    # Alfa (en marcha) y Gamma (terminado) pasan del 100 % del presupuesto: solo Alfa cuenta.
    _imputar(db, f"{P}-a", 5000)
    _imputar(db, f"{P}-c", 5000)
    r = client.get("/api/v1/projects/summary?search=138&archivo=todos", headers=auth(admin_token))
    assert r.status_code == 200, r.text[:300]
    d = r.json()["data"]
    assert d["total"] == 4
    assert d["activos"] == 2
    assert d["en_riesgo"] == 2              # Alfa (high) y Delta (critical); Gamma está terminado
    assert d["sobre_presupuesto"] == 1      # Alfa
    assert d["por_estado"] == {"active": 2, "completed": 1, "planning": 1}


def test_cifra_filtra_lo_mismo_que_cuenta(client, db, admin_token, proyectos):
    _imputar(db, f"{P}-a", 5000)
    riesgo = client.get("/api/v1/projects?search=138&archivo=todos&cifra=riesgo&page_size=50", headers=auth(admin_token))
    assert riesgo.status_code == 200, riesgo.text[:300]
    assert {p["code"] for p in riesgo.json()["items"]} == {"P138-A", "P138-D"}
    presupuesto = client.get("/api/v1/projects?search=138&archivo=todos&cifra=presupuesto&page_size=50",
                             headers=auth(admin_token))
    assert {p["code"] for p in presupuesto.json()["items"]} == {"P138-A"}


def test_orden_y_paginas_de_proyectos(client, admin_token, proyectos):
    base = "/api/v1/projects?search=138&archivo=todos&page_size=2"
    uno = client.get(base + "&sort=-name&page=1", headers=auth(admin_token)).json()
    dos = client.get(base + "&sort=-name&page=2", headers=auth(admin_token)).json()
    nombres = [p["name"] for p in uno["items"] + dos["items"]]
    assert nombres == ["Gamma 138", "Delta 138", "Beta 138", "Alfa 138"]
    assert uno["meta"]["total"] == 4
    # Clave fuera de la lista cerrada: 422, no un orden inventado.
    assert client.get(base + "&sort=budget_used_pct", headers=auth(admin_token)).status_code == 422


def test_opciones_de_proyectos_ligeras(client, admin_token, proyectos):
    r = client.get("/api/v1/projects/opciones?search=138&archivo=todos", headers=auth(admin_token))
    assert r.status_code == 200, r.text[:300]
    items = r.json()["items"]
    assert [p["code"] for p in items] == ["P138-A", "P138-B", "P138-C", "P138-D"]   # por código
    assert "budget_used_pct" not in items[0] and "team_size" not in items[0]       # sin enriquecer
    assert {"id", "code", "name", "status"} <= set(items[0])


@pytest.fixture()
def tareas(db, proyectos):
    from app.models.task import Task, TaskPriority, TaskStatus
    filas = [("T138-1", "Cuarta", TaskStatus.todo, TaskPriority.low), ("T138-2", "Primera", TaskStatus.done, TaskPriority.high),
             ("T138-3", "Segunda", TaskStatus.in_progress, TaskPriority.critical), ("T138-4", "Tercera", TaskStatus.todo, TaskPriority.medium)]
    for codigo, titulo, estado, prioridad in filas:
        tid = f"t138-{codigo[-1]}"
        if db.get(Task, tid) is None:
            db.add(Task(id=tid, code=codigo, title=titulo, status=estado, priority=prioridad, project_id=f"{P}-a",
                        organization_id=ORG))
    db.commit()


def test_tareas_ordenadas_en_servidor_sin_repetir_entre_paginas(client, admin_token, tareas):
    base = f"/api/v1/tasks?project_id={P}-a&page_size=2&sort=-priority"
    uno = client.get(base + "&page=1", headers=auth(admin_token)).json()["items"]
    dos = client.get(base + "&page=2", headers=auth(admin_token)).json()["items"]
    assert [t["code"] for t in uno + dos] == ["T138-3", "T138-2", "T138-4", "T138-1"]
    assert client.get(base + "&sort=real_hours", headers=auth(admin_token)).status_code == 422


def test_resumen_de_tareas_cuenta_todas_no_la_pagina(client, admin_token, tareas):
    r = client.get(f"/api/v1/tasks/summary?project_id={P}-a", headers=auth(admin_token))
    assert r.status_code == 200, r.text[:300]
    d = r.json()["data"]
    assert d["total"] == 4
    assert d["por_estado"] == {"todo": 2, "done": 1, "in_progress": 1}
    # Con filtro de estado, el mismo filtro que la lista.
    abiertas = client.get(f"/api/v1/tasks/summary?project_id={P}-a&status=todo,in_progress", headers=auth(admin_token))
    assert abiertas.json()["data"]["total"] == 3


def test_saldos_por_paginas_con_total_real(client, db, admin_token):
    from tests.test_rendimiento_consultas_2026_12_09 import _personas
    _personas(db, "saldo154", 3)
    r = client.get("/api/v1/absences/balances?q=Saldo154&page=1&page_size=2", headers=auth(admin_token))
    assert r.status_code == 200, r.text[:300]
    cuerpo = r.json()
    assert cuerpo["meta"]["total"] == 3
    assert len(cuerpo["items"]) == 2 and cuerpo["meta"]["has_more"] is True
    # Sin `page_size`, la forma de siempre (`data`, lista) para quien pide por `user_ids`.
    viejo = client.get("/api/v1/absences/balances?user_ids=saldo154-0", headers=auth(admin_token))
    assert [f["user_id"] for f in viejo.json()["data"]] == ["saldo154-0"]
