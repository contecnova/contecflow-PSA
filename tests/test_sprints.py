"""Tests de Sprints — creación, estados, backlog, velocidad."""
from datetime import timedelta

import pytest

from app.core import timeutil
from tests.conftest import auth

pytestmark = pytest.mark.usefixtures("reloj_fijo")


def _create_project(client, token, code="SPR-01"):
    r = client.post("/api/v1/projects", json={
        "name": "Proyecto Sprints Test", "code": code,
        "start_date": str(timeutil.today()),
        "end_date": str(timeutil.today() + timedelta(days=365)),
    }, headers=auth(token))
    assert r.status_code in (200, 201), f"No se pudo crear proyecto: {r.text}"
    return r.json()["data"]["id"]


def test_list_sprints_empty(client, pm_token, db):
    pid = _create_project(client, pm_token)
    res = client.get(f"/api/v1/sprints/{pid}/sprints", headers=auth(pm_token))
    assert res.status_code == 200
    body = res.json()
    rows = body.get("items") if isinstance(body, dict) else body
    assert isinstance(rows, list)


def test_create_sprint(client, pm_token, db):
    pid = _create_project(client, pm_token)
    start = str(timeutil.today() + timedelta(days=1))
    end = str(timeutil.today() + timedelta(days=15))
    res = client.post(f"/api/v1/sprints/{pid}/sprints", json={
        "name": "Sprint 1",
        "goal": "Completar el módulo de autenticación",
        "start_date": start,
        "end_date": end,
    }, headers=auth(pm_token))
    assert res.status_code in (200, 201)
    data = res.json()["data"]
    assert "id" in data
    assert data["name"] == "Sprint 1"


def test_update_sprint(client, pm_token, db):
    pid = _create_project(client, pm_token, code="SPR-02")
    sprint = client.post(f"/api/v1/sprints/{pid}/sprints",
        json={"name": "Sprint Original"}, headers=auth(pm_token)).json()["data"]
    res = client.patch(f"/api/v1/sprints/{pid}/sprints/{sprint['id']}",
        json={"name": "Sprint Actualizado", "goal": "Nuevo objetivo"},
        headers=auth(pm_token))
    assert res.status_code == 200


def test_start_sprint(client, pm_token, db):
    pid = _create_project(client, pm_token, code="SPR-03")
    sprint = client.post(f"/api/v1/sprints/{pid}/sprints",
        json={"name": "Sprint para Iniciar",
              "start_date": str(timeutil.today()),
              "end_date": str(timeutil.today() + timedelta(days=14))},
        headers=auth(pm_token)).json()["data"]
    res = client.post(f"/api/v1/sprints/{pid}/sprints/{sprint['id']}/start",
        headers=auth(pm_token))
    assert res.status_code == 200, res.text  # PENDIENTE 94: proyecto nuevo, sin otro sprint activo


def test_backlog_empty(client, pm_token, db):
    pid = _create_project(client, pm_token, code="SPR-04")
    res = client.get(f"/api/v1/sprints/{pid}/backlog", headers=auth(pm_token))
    assert res.status_code == 200


def test_velocity_history_empty(client, pm_token, db):
    pid = _create_project(client, pm_token, code="SPR-05")
    res = client.get(f"/api/v1/sprints/{pid}/velocity", headers=auth(pm_token))
    assert res.status_code == 200
    data = res.json()["data"]
    assert "sprints" in data
    assert "avg_velocity" in data


def test_global_sprints_list(client, admin_token, db):
    res = client.get("/api/v1/sprints", headers=auth(admin_token))
    assert res.status_code == 200
    payload = res.json()
    assert isinstance(payload, dict)
    assert isinstance(payload.get("items"), list)
    assert "meta" in payload


def test_sprint_task_remove_is_soft_and_reactivable(client, pm_token, db):
    pid = _create_project(client, pm_token, code="SPR-06")
    sprint = client.post(
        f"/api/v1/sprints/{pid}/sprints",
        json={"name": "Sprint Soft Delete"},
        headers=auth(pm_token),
    ).json()["data"]
    task = client.post(
        "/api/v1/tasks",
        json={"title": "Task in sprint", "project_id": pid, "status": "todo", "priority": "medium"},
        headers=auth(pm_token),
    ).json()["data"]

    added = client.post(
        f"/api/v1/sprints/{pid}/sprints/{sprint['id']}/tasks",
        json={"task_ids": [task["id"]]},
        headers=auth(pm_token),
    )
    assert added.status_code == 200
    assert added.json()["data"].get("added") == 1

    removed = client.delete(
        f"/api/v1/sprints/{pid}/sprints/{sprint['id']}/tasks/{task['id']}",
        headers=auth(pm_token),
    )
    assert removed.status_code == 200
    assert removed.json()["data"].get("ok") is True

    readded = client.post(
        f"/api/v1/sprints/{pid}/sprints/{sprint['id']}/tasks",
        json={"task_ids": [task["id"]]},
        headers=auth(pm_token),
    )
    assert readded.status_code == 200
    assert readded.json()["data"].get("added") == 1


def test_sprint_requires_auth(client, db):
    res = client.get("/api/v1/sprints")
    assert res.status_code in (401, 403)


def test_reordenar_sprint_cambia_el_orden_y_exige_su_proyecto(client, pm_token, db):
    """PENDIENTE 90: la ficha del sprint reordena sus tareas; el sprint tiene que ser del proyecto de la ruta."""
    pid = _create_project(client, pm_token, code="SPR-07")
    otro = _create_project(client, pm_token, code="SPR-08")
    sprint = client.post(f"/api/v1/sprints/{pid}/sprints", json={"name": "Sprint Orden"}, headers=auth(pm_token)).json()["data"]
    ids = [client.post("/api/v1/tasks", json={"title": f"T{i}", "project_id": pid, "status": "todo", "priority": "medium"},
                       headers=auth(pm_token)).json()["data"]["id"] for i in range(3)]
    client.post(f"/api/v1/sprints/{pid}/sprints/{sprint['id']}/tasks", json={"task_ids": ids}, headers=auth(pm_token))

    nuevo = [ids[2], ids[0], ids[1]]
    res = client.put(f"/api/v1/sprints/{pid}/sprints/{sprint['id']}/reorder", json={"task_ids": nuevo}, headers=auth(pm_token))
    assert res.status_code == 200, res.text
    lista = client.get(f"/api/v1/sprints/{pid}/sprints", headers=auth(pm_token)).json()
    filas = lista.get("items", lista.get("data")) if isinstance(lista, dict) else lista
    tareas = next(s for s in filas if s["id"] == sprint["id"])["tasks"]
    assert [x["id"] for x in tareas] == nuevo

    ajeno = client.put(f"/api/v1/sprints/{otro}/sprints/{sprint['id']}/reorder", json={"task_ids": ids}, headers=auth(pm_token))
    assert ajeno.status_code == 404
