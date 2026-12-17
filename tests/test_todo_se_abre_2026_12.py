"""Todo se abre, se edita y se enlaza (PENDIENTE 88, 17-12-2026): Git, lecciones y vistas de trabajo.

Medido antes: la pantalla de Git no abría nada, sus tarjetas contaban solo la primera página y `page` se ignoraba;
«¿Ha servido?» enseñaba contadores que nadie podía votar desde la ficha; la planificación bajaba todas las tareas.
"""
from __future__ import annotations

from datetime import date

import pytest

from app.models.enterprise import AuditLog
from app.models.git_integration import DeployStatus, GitDeployment, GitProvider, GitPullRequest, PRStatus
from app.models.task import Task
from app.models.user import User
from tests.conftest import auth
from tests.test_lecciones_aprendidas_2026_11 import _crear, cerrado  # noqa: F401  (fixture)

GIT = "/api/v1/git"


@pytest.fixture
def repo(db, cerrado):  # noqa: F811
    for n in range(3):
        db.add(GitPullRequest(id=f"pr-{n}", provider=GitProvider.github, repo_full_name="acme/web", pr_number=n + 1,
                              pr_title=f"Cambio {n}", status=PRStatus.open if n else PRStatus.merged,
                              project_id=cerrado.id, organization_id="1"))
    db.flush()
    db.add(GitDeployment(id="dep-1", provider=GitProvider.github, repo_full_name="acme/web", environment="production",
                         status=DeployStatus.failure, pr_id="pr-0", project_id=cerrado.id, organization_id="1"))
    db.add(Task(id="t-git", code="TSK-00088", title="Abrir las fichas", project_id=cerrado.id, organization_id="1",
                start_date=date(2026, 12, 10), due_date=date(2026, 12, 20)))
    db.commit()


def test_git_cuenta_todo_y_pagina(client, repo, pm_token):
    r = client.get(f"{GIT}/summary", headers=auth(pm_token)).json()["data"]
    assert r == {"pull_requests": {"open": 2, "merged": 1}, "deployments": {"failure": 1}}
    paginas = [client.get(f"{GIT}/pull-requests?page={p}&page_size=2", headers=auth(pm_token)).json()["items"] for p in (1, 2)]
    assert [len(p) for p in paginas] == [2, 1]
    assert len({f["id"] for p in paginas for f in p}) == 3


def test_git_enlaza_y_desenlaza_con_su_tarea_y_queda_auditado(client, db, repo, pm_token):
    r = client.patch(f"{GIT}/deployments/dep-1", headers=auth(pm_token), json={"task_code": "tsk-00088"})
    assert r.status_code == 200, r.text
    d = r.json()["data"]
    assert (d["task_code"], d["task_title"], d["project_code"], d["pr_number"]) == ("TSK-00088", "Abrir las fichas", "PRJ-L1", 1)
    assert db.query(AuditLog).filter(AuditLog.resource == "git.deployment", AuditLog.resource_id == "dep-1").count() == 1
    assert client.patch(f"{GIT}/deployments/dep-1", headers=auth(pm_token), json={"task_code": "TSK-99999"}).status_code == 404
    r = client.patch(f"{GIT}/deployments/dep-1", headers=auth(pm_token), json={"task_code": None})
    assert r.json()["data"]["task_code"] is None


def test_un_empleado_no_enlaza_pr(client, repo, dev_token):
    assert client.patch(f"{GIT}/pull-requests/pr-1", headers=auth(dev_token), json={"task_code": "TSK-00088"}).status_code in (403, 404)


def test_la_leccion_se_vota_desde_su_ficha_una_vez_por_persona(client, db, cerrado, pm_token, admin_token):  # noqa: F811
    l = _crear(client, pm_token, origen_tipo="project", origen_id="p-l")
    url = f"/api/v1/lessons/{l['id']}"
    for valor in ("util", "aplicada"):   # el segundo cambia el primero
        assert client.post(f"{url}/valoracion", headers=auth(pm_token), json={"contexto_tipo": "leccion", "valor": valor}).status_code == 200
    d = client.get(url, headers=auth(pm_token)).json()["data"]
    assert (d["mi_valoracion"], d["usos"]) == ("aplicada", {"util": 0, "aplicada": 1, "no_aplica": 0})
    otra = client.get(url, headers=auth(admin_token)).json()["data"]
    assert otra["mi_valoracion"] is None and otra["usos"]["aplicada"] == 1


def test_no_se_vota_lo_que_no_se_puede_leer(client, db, cerrado, pm_token, dev_token):  # noqa: F811
    l = _crear(client, pm_token)   # borrador: un empleado solo ve lo validado o lo suyo
    r = client.post(f"/api/v1/lessons/{l['id']}/valoracion", headers=auth(dev_token), json={"contexto_tipo": "leccion", "valor": "util"})
    assert r.status_code == 404


def test_la_ficha_de_la_leccion_lleva_nombres(client, db, cerrado, pm_token):  # noqa: F811
    pm = db.query(User).filter(User.username == "pm_test").one()
    l = _crear(client, pm_token, origen_tipo="project", origen_id="p-l")
    client.post(f"/api/v1/lessons/{l['id']}/acciones", headers=auth(pm_token), json={"descripcion": "Plantilla de limpieza", "responsable_id": pm.id})
    d = client.get(f"/api/v1/lessons/{l['id']}", headers=auth(pm_token)).json()["data"]
    assert (d["proyecto_codigo"], d["proyecto_nombre"], d["cliente_nombre"]) == ("PRJ-L1", "Migración ERP Acme", "Acme Lecciones")
    assert d["autor_nombre"] == d["acciones"][0]["responsable_nombre"] == pm.full_name
    assert d["acciones"][0]["puedo_editar"] is True


def test_el_calendario_pide_solo_las_tareas_de_su_ventana(client, repo, pm_token):
    def codigos(desde, hasta):
        r = client.get(f"/api/v1/tasks?ventana_desde={desde}&ventana_hasta={hasta}", headers=auth(pm_token))
        assert r.status_code == 200, r.text
        return {t["code"] for t in r.json()["items"]}
    assert "TSK-00088" in codigos("2026-12-15", "2026-12-31")   # empezó antes y sigue dentro
    assert "TSK-00088" not in codigos("2027-01-01", "2027-01-31")


def test_la_linea_temporal_pide_solo_tareas_con_inicio_y_fin(client, repo, pm_token):
    """Va por páginas: una página entera sin fechas decía «ninguna tarea tiene fechas»."""
    r = client.get("/api/v1/tasks?con_fechas=true&page_size=200", headers=auth(pm_token)).json()["items"]
    assert "TSK-00088" in {t["code"] for t in r} and all(t["start_date"] and t["due_date"] for t in r)
    assert [t["start_date"] for t in r] == sorted((t["start_date"] for t in r), reverse=True)


# ── Remates del servidor ────────────────────────────────────────────────────────────────────────────────────────────
CMDB = "/api/v1/sd/cmdb"


def _ci(client, token, nombre, **extra):
    r = client.post(CMDB, headers=auth(token), json={"name": nombre, "ci_type": "server", **extra})
    assert r.status_code in (200, 201), r.text
    return r.json()["data"]["id"]


def test_fusionar_dos_ci_mueve_lo_que_colgaba_y_retira_el_duplicado(client, db, admin_token, pm_token):
    from app.models.service_desk import CIRelation, CIStatus, ConfigurationItem, ITSMChangeRequest, Ticket
    queda, sobra, otro = (_ci(client, admin_token, n) for n in ("web01", "WEB-01", "base01"))
    for origen, destino in ((queda, otro), (sobra, otro), (sobra, queda)):
        db.add(CIRelation(source_ci_id=origen, target_ci_id=destino, relation_type="depends_on", organization_id="1"))
    db.add(Ticket(id="t-ci", number="INC-88", title="Caído", description="x", ticket_type="incident", ci_id=sobra, organization_id="1"))
    db.add(ITSMChangeRequest(id="ch-ci", number="CHG-88", title="Parche", description="x", organization_id="1",
                             owner_id="pm-test-id", requester_id="pm-test-id", affected_cis=f'["{sobra}"]'))
    db.commit()
    assert client.post(f"{CMDB}/{queda}/merge", headers=auth(pm_token), json={"duplicado_id": sobra}).status_code == 403
    assert client.post(f"{CMDB}/{queda}/merge", headers=auth(admin_token), json={"duplicado_id": queda}).status_code == 422
    r = client.post(f"{CMDB}/{queda}/merge", headers=auth(admin_token), json={"duplicado_id": sobra})
    assert r.status_code == 200, r.text
    db.expire_all()
    assert db.get(Ticket, "t-ci").ci_id == queda
    assert queda in db.get(ITSMChangeRequest, "ch-ci").affected_cis
    assert [(x.source_ci_id, x.target_ci_id) for x in db.query(CIRelation)] == [(queda, otro)]
    assert db.get(ConfigurationItem, sobra).status == CIStatus.retired
    resumenes = [c["summary"] for c in client.get(f"{CMDB}/{sobra}/changelog", headers=auth(admin_token)).json()["items"]]
    assert any("web01" in (s or "") for s in resumenes) and not any(queda in (s or "") for s in resumenes)
    assert client.post(f"{CMDB}/{queda}/merge", headers=auth(admin_token), json={"duplicado_id": sobra}).status_code == 409


def test_no_se_fusiona_con_un_ci_de_otra_empresa(client, db, admin_token):
    from app.models.service_desk import ConfigurationItem
    from tests.conftest import organizaciones
    organizaciones(db, "2")
    queda = _ci(client, admin_token, "web01")
    db.add(ConfigurationItem(id="ci-ajeno", code="CI-9", name="web01", ci_type="server", organization_id="2"))
    db.commit()
    assert client.post(f"{CMDB}/{queda}/merge", headers=auth(admin_token), json={"duplicado_id": "ci-ajeno"}).status_code == 404


def test_un_error_conocido_nuevo_entra_en_la_base_de_errores_conocidos(client, db, admin_token):
    url, h = "/api/v1/sd/problems", auth(admin_token)
    alta = {"title": "El informe se cuelga", "description": "Con más de 1000 filas", "status": "known_error"}
    assert client.post(url, headers=h, json=alta).status_code == 400   # sin solución temporal
    r = client.post(url, headers=h, json={**alta, "root_cause": "Memoria", "workaround": "Filtrar por mes"})
    assert r.status_code == 201, r.text
    conocidos = client.get("/api/v1/sd/known-errors", headers=h).json()["items"]
    assert [(k["title"], k["workaround"], k["root_cause"]) for k in conocidos] == [(alta["title"], "Filtrar por mes", "Memoria")]
    assert client.patch(f"{url}/{r.json()['data']['id']}", headers=h, json={"workaround": "Filtrar por semana"}).status_code == 200
    assert client.get("/api/v1/sd/known-errors", headers=h).json()["items"][0]["workaround"] == "Filtrar por semana"
    # La solución temporal tampoco se puede vaciar después.
    assert client.patch(f"{url}/{r.json()['data']['id']}", headers=h, json={"workaround": " "}).status_code == 400


def test_la_lista_de_pir_se_acota_como_el_indicador_del_cab(client, db, admin_token):
    from datetime import datetime, timedelta, timezone

    from app.services.pir import servicio
    from tests.test_pir import _cambio, _usuario
    admin = _usuario(db, "admin-test-id")
    hace_un_ano = datetime.now(timezone.utc) - timedelta(days=365)
    reciente, viejo = _cambio(db, estado="closed_success"), _cambio(db, estado="closed_success", created_at=hace_un_ano)
    for ch in (reciente, viejo):
        servicio.crear(db, admin, "change", ch.id)
    db.commit()
    cab = client.get("/api/v1/pir/cab", headers=auth(admin_token)).json()["data"]
    lista = client.get(f"/api/v1/pir?origen_tipo=change&estado=pendiente&solo_obligatorias=true&cerrado_desde={cab['desde']}",
                       headers=auth(admin_token)).json()["data"]
    assert lista["total"] == cab["cerrados_con_pir_pendiente"] == 1
    assert client.get("/api/v1/pir?estado=pendiente", headers=auth(admin_token)).json()["data"]["total"] == 2


def test_se_borra_un_tipo_de_cambio_propio_pero_no_el_comun(client, db, admin_token, pm_token):
    from app.models.bookings import ExchangeRate
    from tests.conftest import fila_global
    url = "/api/v1/currency/rates"
    propio = client.post(url, headers=auth(admin_token), json={"from_currency": "EUR", "to_currency": "USD", "rate": 1.1}).json()["data"]["id"]
    with fila_global(db):
        db.add(ExchangeRate(id="fx-bce", from_currency="EUR", to_currency="GBP", rate=0.85, effective_date=date(2026, 12, 1), source="ecb"))
        db.commit()
    assert {r["id"]: r["own"] for r in client.get(url, headers=auth(admin_token)).json()["items"]} == {propio: True, "fx-bce": False}
    assert client.delete(f"{url}/{propio}", headers=auth(pm_token)).status_code == 403
    assert client.delete(f"{url}/fx-bce", headers=auth(admin_token)).status_code == 403
    assert client.delete(f"{url}/{propio}", headers=auth(admin_token)).status_code == 200
    assert db.query(AuditLog).filter(AuditLog.resource == "exchange_rates", AuditLog.resource_id == propio, AuditLog.action == "DELETE").count() == 1


def test_cambiar_el_plazo_de_una_asignacion_alcanza_a_quien_no_ha_terminado(client, db, admin_token, dev_token):
    from app.models.client_portal import ClientUser
    from app.models.portal_formacion import AsignacionDeFormacion
    from app.models.training import Course, CourseEnrollment, CourseStatus
    curso = Course(organization_id="1", title="Phishing", codigo="CUR-88", estado_publicacion="publicado")
    personas = [ClientUser(id=f"cu-{n}", email=f"cu{n}@cli.example", full_name=f"Persona {n}", hashed_password="x",
                           organization_id="1") for n in range(2)]
    db.add_all([curso, *personas])
    db.flush()
    a = AsignacionDeFormacion(organization_id="1", course_id=curso.id, nivel="todos", obligatoria=True, plazo_dias=10)
    db.add(a)
    db.flush()
    for u, estado in zip(personas, (CourseStatus.in_progress, CourseStatus.completed), strict=True):
        db.add(CourseEnrollment(organization_id="1", course_id=curso.id, client_user_id=u.id, asignacion_id=a.id, obligatoria=True,
                                status=estado, start_date=date(2026, 12, 1), plazo=date(2026, 12, 11)))
    db.commit()
    url = f"/api/v1/formacion-portal/asignaciones/{a.id}"
    assert client.patch(url, headers=auth(dev_token), json={"plazo_dias": 30}).status_code == 403
    assert client.patch(url, headers=auth(admin_token), json={"plazo_dias": 30, "plazo": "2027-01-31"}).status_code == 422
    r = client.patch(url, headers=auth(admin_token), json={"plazo_dias": 30})
    assert r.status_code == 200 and r.json()["data"]["inscripciones"] == 1, r.text
    db.expire_all()
    plazos = {e.client_user_id: e.plazo for e in db.query(CourseEnrollment)}
    assert plazos == {"cu-0": date(2026, 12, 31), "cu-1": date(2026, 12, 11)}
