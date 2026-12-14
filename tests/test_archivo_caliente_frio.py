"""Caliente y frío (PENDIENTE 79, pieza 4; `app/core/archivo.py`).

Lo terminado hace más de `ARCHIVADO_TRAS_ANIOS` años sale de las listas por defecto y se ve con
`archivo=archivados|todos`; si la petición ya está acotada (proyecto, búsqueda), sin `archivo` se incluye; con el
ajuste a 0 nada se archiva (como antes).
"""
from datetime import date, datetime, timedelta, timezone

import pytest

from app.core.archivo import Archivo, corte, resolver
from app.core.config import settings
from app.models.enterprise import Notification
from app.models.project import Project, ProjectStatus
from app.models.service_desk import Ticket
from app.models.task import Task, TaskStatus
from tests.conftest import auth

ANTIGUO = datetime.now(timezone.utc) - timedelta(days=365 * 6)
RECIENTE = datetime.now(timezone.utc) - timedelta(days=30)
ADMIN = "admin-test-id"


@pytest.fixture
def datos(db):
    db.add_all([
        Project(id="p-viejo", organization_id="1", code="ARC-OLD", name="Cerrado hace años",
                project_type="consulting", status=ProjectStatus.closed, end_date_real=ANTIGUO.date(), pm_id=ADMIN),
        Project(id="p-cerrado", organization_id="1", code="ARC-NEW", name="Cerrado hace poco",
                project_type="consulting", status=ProjectStatus.closed, end_date_real=RECIENTE.date(), pm_id=ADMIN),
        Project(id="p-activo", organization_id="1", code="ARC-ACT", name="Activo",
                project_type="consulting", status=ProjectStatus.active, start_date=date(2015, 1, 1), pm_id=ADMIN),
    ])
    db.flush()
    db.add_all([
        Task(id="t-vieja", organization_id="1", code="ARC-T1", project_id="p-activo", title="Hecha hace años",
             status=TaskStatus.done, completed_at=ANTIGUO),
        Task(id="t-hecha", organization_id="1", code="ARC-T2", project_id="p-activo", title="Hecha hace poco",
             status=TaskStatus.done, completed_at=RECIENTE),
        Task(id="t-abierta", organization_id="1", code="ARC-T3", project_id="p-activo", title="Abierta antigua",
             status=TaskStatus.todo, created_at=ANTIGUO),
        Ticket(id="k-viejo", number="ARC-0001", ticket_type="incident", title="Cerrado hace años", description="x", organization_id="1",
               requester_user_id=ADMIN, status="closed", closed_at=ANTIGUO, created_at=ANTIGUO),
        Ticket(id="k-abierto", number="ARC-0002", ticket_type="incident", title="Abierto antiguo", description="x", organization_id="1",
               requester_user_id=ADMIN, status="new", created_at=ANTIGUO),
        Notification(id="n-vieja", organization_id="1", user_id=ADMIN, title="Leído hace años", is_read=True,
                     read_at=ANTIGUO, created_at=ANTIGUO),
        Notification(id="n-sin-leer", organization_id="1", user_id=ADMIN, title="Sin leer antiguo", is_read=False,
                     created_at=ANTIGUO),
    ])
    db.commit()


def _ids(r, clave=None):
    assert r.status_code == 200, r.text
    cuerpo = r.json()
    items = cuerpo["data"][clave] if clave else cuerpo.get("items", cuerpo.get("data"))
    return {x["id"] for x in items}


@pytest.mark.parametrize("ruta, ocultos, visibles, clave", [
    ("/api/v1/projects?page_size=200", {"p-viejo"}, {"p-cerrado", "p-activo"}, None),
    ("/api/v1/tasks?page_size=200", {"t-vieja"}, {"t-hecha", "t-abierta"}, None),
    ("/api/v1/sd/tickets?page_size=200", {"k-viejo"}, {"k-abierto"}, None),
    ("/api/v1/enterprise/notifications?page_size=100", {"n-vieja"}, {"n-sin-leer"}, "notifications"),
])
def test_lo_archivado_sale_por_defecto_y_se_pide_con_el_filtro(client, admin_token, datos, ruta, ocultos, visibles,
                                                                 clave):
    h = auth(admin_token)
    por_defecto = _ids(client.get(ruta, headers=h), clave)
    assert visibles <= por_defecto and not (ocultos & por_defecto)
    assert _ids(client.get(ruta + "&archivo=activos", headers=h), clave) == por_defecto
    archivados = _ids(client.get(ruta + "&archivo=archivados", headers=h), clave)
    assert ocultos <= archivados and not (visibles & archivados)
    assert (visibles | ocultos) <= _ids(client.get(ruta + "&archivo=todos", headers=h), clave)
    assert client.get(ruta + "&archivo=otro", headers=h).status_code == 422


def test_el_total_cuenta_lo_que_se_ve(client, admin_token, datos):
    h = auth(admin_token)
    activos = client.get("/api/v1/sd/tickets?page_size=200", headers=h).json()
    todos = client.get("/api/v1/sd/tickets?page_size=200&archivo=todos", headers=h).json()
    assert activos["meta"]["total"] == len(activos["items"]) == todos["meta"]["total"] - 1


@pytest.mark.parametrize("ruta, oculto", [
    ("/api/v1/projects?page_size=200&search=ARC-OLD", "p-viejo"),
    ("/api/v1/tasks?page_size=200&project_id=p-activo", "t-vieja"),
    ("/api/v1/sd/tickets?page_size=200&search=ARC-0001", "k-viejo"),
])
def test_acotada_sin_archivo_lo_incluye(client, admin_token, datos, ruta, oculto):
    h = auth(admin_token)
    assert oculto in _ids(client.get(ruta, headers=h))
    assert oculto not in _ids(client.get(ruta + "&archivo=activos", headers=h))


def test_con_el_ajuste_a_cero_no_se_archiva_nada(client, admin_token, datos, monkeypatch):
    monkeypatch.setattr(settings, "ARCHIVADO_TRAS_ANIOS", 0)
    h = auth(admin_token)
    assert "p-viejo" in _ids(client.get("/api/v1/projects?page_size=200", headers=h))
    assert _ids(client.get("/api/v1/projects?page_size=200&archivo=archivados", headers=h)) == set()


def test_el_corte_sale_del_ajuste(monkeypatch):
    ahora = datetime(2028, 2, 29, 12, tzinfo=timezone.utc)
    monkeypatch.setattr(settings, "ARCHIVADO_TRAS_ANIOS", 3)
    assert corte(ahora) == datetime(2025, 2, 28, 12, tzinfo=timezone.utc)
    monkeypatch.setattr(settings, "ARCHIVADO_TRAS_ANIOS", 0)
    assert corte(ahora) is None
    assert resolver(None) is Archivo.activos and resolver(None, acotada=True) is Archivo.todos
    assert resolver(Archivo.archivados, acotada=True) is Archivo.archivados


def test_otra_empresa_no_ve_lo_archivado_ajeno(client, admin_token, datos, db):
    """El filtro no abre nada: con `archivo=todos` cada empresa sigue viendo solo lo suyo."""
    from tests.conftest import organizaciones
    organizaciones(db, "otra-org")
    db.add(Project(id="p-ajeno", organization_id="otra-org", code="ARC-AJ", name="Ajeno", project_type="consulting",
                   status=ProjectStatus.closed, end_date_real=ANTIGUO.date()))
    db.commit()
    ids = _ids(client.get("/api/v1/projects?page_size=200&archivo=todos", headers=auth(admin_token)))
    assert "p-ajeno" not in ids and "p-viejo" in ids
