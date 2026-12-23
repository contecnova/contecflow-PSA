"""Horas facturables por defecto (decisión del usuario, 16-12-2026; PENDIENTE 82).

Un proyecto con cliente externo nace facturable por cualquier vía, y sus horas también si la persona no dice nada.
"""

import pytest

from app.core import timeutil
from app.models.clients import Client
from app.models.project import Project
from app.models.user import User
from app.services.imputation_service.alta import crear_imputacion_validada

pytestmark = pytest.mark.usefixtures("reloj_fijo")


@pytest.fixture
def admin(db):
    persona = db.get(User, "admin-test-id")
    persona.hourly_rate = 40   # sin tarifa no se puede imputar
    return persona


def _cliente(db, org_id, kind):
    c = Client(name=f"Cliente {kind}", organization_id=org_id, kind=kind, created_by="admin-test-id")
    db.add(c)
    db.flush()
    return c.id


def _proyecto(db, org_id, codigo, **datos):
    p = Project(code=codigo, name=codigo, project_type="consulting", status="active", organization_id=org_id, **datos)
    db.add(p)
    db.flush()
    return p


@pytest.mark.parametrize("kind, dicho, esperado", [
    ("externo", None, True), ("interno", None, False), (None, None, False), ("externo", False, False),
])
def test_un_proyecto_nace_facturable_si_tiene_cliente_externo(db, admin, kind, dicho, esperado):
    org = admin.organization_id
    datos = {} if dicho is None else {"is_billable": dicho}
    p = _proyecto(db, org, "FACT-1", client_id=_cliente(db, org, kind) if kind else None, **datos)
    assert p.is_billable is esperado


@pytest.mark.parametrize("del_proyecto, dicho, esperado", [
    (True, None, True), (False, None, False), (True, False, False), (False, True, True),
])
def test_las_horas_siguen_al_proyecto_salvo_que_se_diga_otra_cosa(db, admin, del_proyecto, dicho, esperado):
    p = _proyecto(db, admin.organization_id, "FACT-2", is_billable=del_proyecto)
    i = crear_imputacion_validada(admin, db, project_id=p.id, fecha=timeutil.today(), horas=1, is_billable=dicho)
    assert i.is_billable is esperado


def test_la_lista_de_clientes_dice_cual_es_interno(client, admin_token, db, admin):
    """El formulario de proyecto lo necesita: con un cliente interno no marca «Proyecto facturable»."""
    _cliente(db, admin.organization_id, "interno")
    db.commit()
    r = client.get("/api/v1/clients", headers={"Authorization": f"Bearer {admin_token}"}).json()
    assert [f["kind"] for f in r["items"]] == ["interno"], r
