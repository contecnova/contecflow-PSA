"""PENDIENTE 90 (punto 107 del repaso): el análisis de contrato de la IA se enlaza con su contrato (migración 378).

También la parte de la 378 que normaliza los entornos de los CI (PENDIENTE 84).
"""
from __future__ import annotations

import importlib.util
import pathlib

import pytest
import sqlalchemy as sa

from app.models.ai_chat import AIContract
from app.models.pipeline import Contract, ContractType
from app.models.project import Project, ProjectType
from tests.conftest import auth

URL = "/api/v1/contracts-ai"


@pytest.fixture
def datos(db):
    db.add(Project(id="p-ctr-ia", organization_id="1", name="Planta 4", code="PRJ-IA", project_type=ProjectType.development))
    db.add(Contract(id="k-ia", organization_id="1", code="CTR-IA-1", name="Mantenimiento 2027", project_id="p-ctr-ia",
                    client_name="Talleres Norte", contract_type=ContractType.fixed_price))
    db.add(AIContract(id="a-ia", organization_id="1", project_id="p-ctr-ia", filename="contrato.pdf", status="done"))
    db.commit()


def test_el_analisis_se_enlaza_con_su_contrato_y_se_ve_por_codigo(client, db, admin_token, datos):
    r = client.patch(f"{URL}/a-ia", headers=auth(admin_token), json={"contract": "k-ia"})
    assert r.status_code == 200, r.text
    d = r.json()["data"]
    assert (d["contract_code"], d["contract_name"]) == ("CTR-IA-1", "Mantenimiento 2027")
    assert client.get(URL, headers=auth(admin_token)).json()["items"][0]["contract_id"] == "k-ia"
    assert client.patch(f"{URL}/a-ia", headers=auth(admin_token), json={"contract": None}).json()["data"]["contract_code"] is None
    from app.models.enterprise import AuditLog
    assert db.query(AuditLog).filter(AuditLog.resource == "ai_contracts", AuditLog.resource_id == "a-ia").count() == 2


def test_no_se_enlaza_con_un_contrato_ajeno_ni_lo_hace_quien_no_gestiona_la_ia(client, db, admin_token, dev_token, datos):
    assert client.patch(f"{URL}/a-ia", headers=auth(admin_token), json={"contract": "no-existe"}).status_code == 422
    assert client.patch(f"{URL}/no-existe", headers=auth(admin_token), json={"contract": "k-ia"}).status_code == 404
    assert client.patch(f"{URL}/a-ia", headers=auth(dev_token), json={"contract": "k-ia"}).status_code == 403


def test_migracion_378_ida_y_vuelta():
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    ruta = pathlib.Path(__file__).resolve().parents[1] / "alembic/versions/378_analisis_de_contrato_enlazado_y_entornos_de_ci.py"
    spec = importlib.util.spec_from_file_location("m378", ruta)
    mig = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mig)
    motor = sa.create_engine("sqlite://")
    with motor.begin() as cx:
        cx.execute(sa.text("CREATE TABLE contracts (id VARCHAR(36) PRIMARY KEY)"))
        cx.execute(sa.text("CREATE TABLE ai_contracts (id VARCHAR(36) PRIMARY KEY)"))
        cx.execute(sa.text("CREATE TABLE sd_configuration_items (id VARCHAR(36) PRIMARY KEY, environment VARCHAR(50))"))
        cx.execute(sa.text("INSERT INTO sd_configuration_items VALUES ('1','PRO'),('2',' Production '),('3','UAT'),"
                           "('4','Laboratorio'),('5',NULL),('6','production')"))
        with Operations.context(MigrationContext.configure(cx)):
            mig.upgrade()
            mig.upgrade()   # idempotente
            assert "contract_id" in {c["name"] for c in sa.inspect(cx).get_columns("ai_contracts")}
            assert "ix_ai_contracts_contract_id" in {i["name"] for i in sa.inspect(cx).get_indexes("ai_contracts")}
            entornos = dict(cx.execute(sa.text("SELECT id, environment FROM sd_configuration_items")).all())
            assert entornos == {"1": "production", "2": "production", "3": "staging", "4": "Laboratorio", "5": None,
                                "6": "production"}
            mig.downgrade()
            assert "contract_id" not in {c["name"] for c in sa.inspect(cx).get_columns("ai_contracts")}


def test_las_incidencias_de_un_componente_dicen_su_ticket_por_numero(client, db, admin_token):
    """Arreglo del 18-12-2026 (salió en la batería del 84): la consulta pedía `Ticket.ticket_number`, que no existe, y la
    lista de incidencias de un componente daba 500 en cuanto había una."""
    from app.models.service_desk import Ticket
    from app.models.service_desk.ops import StatusPageComponent, StatusPageIncident
    db.add(Ticket(id="t-sp", number="INC-0042", ticket_type="incident", title="Caída del correo", description="No llega", organization_id="1",
                  requester_user_id="admin-test-id"))
    db.add(StatusPageComponent(id="c-sp", organization_id="1", name="Correo"))
    db.add(StatusPageIncident(id="i-sp", organization_id="1", component_id="c-sp", title="Sin correo", ticket_id="t-sp"))
    db.commit()
    r = client.get("/api/v1/sd/status-page/components/c-sp/incidents", headers=auth(admin_token))
    assert r.status_code == 200, r.text
    assert r.json()["items"][0]["ticket_number"] == "INC-0042"
