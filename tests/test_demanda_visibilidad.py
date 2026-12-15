"""Quién ve cada solicitud de demanda (15-12-2026, `app/services/demanda/visibilidad.py`).

Antes cualquier interno veía todas las de la empresa en la lista, las métricas y el detalle.
"""
import pytest
from sqlalchemy import event

from app.services.demanda.acceso import DINAMICOS, de_usuario, usuarios_dinamicos
from app.services.demanda.visibilidad import _Responsabilidades, ids_visibles
from tests.conftest import auth
from tests.test_flujo_de_demanda import ORG, _crear, _miembros, _usuario, piloto  # noqa: F401 — `piloto` es fixture

API = "/api/v1/demand"
GRUPOS_DE_HR = ("CAB", "Compliance")


def _sin_hr(db):
    for grupo in GRUPOS_DE_HR:
        _miembros(db, grupo, ["admin-test-id"])


def _ve(client, token, req_id):
    lista = client.get(f"{API}/requests", headers=auth(token))
    metricas = client.get(f"{API}/metrics", headers=auth(token))
    assert lista.status_code == metricas.status_code == 200, lista.text
    en_lista = req_id in {r["id"] for r in lista.json()["data"]}
    assert metricas.json()["data"]["total"] == len(lista.json()["data"])   # las métricas cuentan lo mismo que la lista
    detalle = client.get(f"{API}/requests/{req_id}", headers=auth(token)).status_code
    assert detalle == (200 if en_lista else 404), detalle
    return en_lista


def test_la_ve_quien_pide_quien_responde_de_un_paso_y_quien_gestiona(
        piloto, client, dev_token, hr_token, pm_token):  # noqa: F811
    req = _crear(piloto, de_usuario(_usuario(piloto, "dev-test-id")))
    assert _ve(client, dev_token, req.id)      # la pidió
    assert _ve(client, pm_token, req.id)       # gestiona la demanda
    assert _ve(client, hr_token, req.id)       # vota en el CAB, aunque la fase aún no haya llegado
    _sin_hr(piloto)
    assert not _ve(client, hr_token, req.id)   # ya no interviene


def test_un_borrador_solo_lo_ve_su_autor_y_quien_gestiona(piloto, client, dev_token, hr_token, pm_token):  # noqa: F811
    req = _crear(piloto, de_usuario(_usuario(piloto, "dev-test-id")), submit=False)
    assert _ve(client, dev_token, req.id) and _ve(client, pm_token, req.id)
    assert not _ve(client, hr_token, req.id)


def test_quien_ya_decidio_la_sigue_viendo_aunque_salga_del_grupo(piloto):  # noqa: F811
    from app.models.demanda import DemandStepState
    db = piloto
    req = _crear(db, de_usuario(_usuario(db, "dev-test-id")))
    _sin_hr(db)
    hr = de_usuario(_usuario(db, "hr-test-id"))
    assert req.id not in ids_visibles(db, hr, ORG)
    paso = db.query(DemandStepState).filter(DemandStepState.request_id == req.id).first()
    paso.votes = '[{"user_id": "hr-test-id", "decision": "approve"}]'
    db.commit()
    assert req.id in ids_visibles(db, hr, ORG)


@pytest.mark.parametrize("tipo", DINAMICOS)
def test_los_responsables_dinamicos_coinciden_con_los_del_motor(piloto, tipo):  # noqa: F811
    """`_a_mi_cargo` es el inverso de `usuarios_dinamicos`: si uno cambia, el otro también."""
    from app.models.clients import Client
    from app.models.enterprise import Subcontractor, SubcontractorWorker
    from app.models.project import Project
    from app.models.settings import Department
    db = piloto
    dev, hr = _usuario(db, "dev-test-id"), _usuario(db, "hr-test-id")
    dev.manager_id, dev.department = hr.id, "Ventas"
    db.add_all([Client(id="c-vis", organization_id=ORG, name="Cliente", account_manager_id=hr.id),
                Project(id="p-vis", organization_id=ORG, name="Proyecto", code="P-VIS", project_type="internal", pm_id=hr.id),
                Department(id="d-vis", organization_id=ORG, name="Ventas", manager_id=hr.id),
                Subcontractor(id="s-vis", organization_id=ORG, code="S-VIS", name="Proveedor")])
    db.flush()
    db.add(SubcontractorWorker(id="w-vis", organization_id=ORG, subcontractor_id="s-vis", user_id=hr.id,
                               name="Persona"))
    req = _crear(db, de_usuario(dev))
    req.project_id, req.client_id = "p-vis", "c-vis"
    db.commit()
    asignado = {"type": tipo, "value": "s-vis"}
    assert usuarios_dinamicos(db, req, asignado) == [hr.id]
    assert _Responsabilidades(db, de_usuario(hr)).de_un_paso(req, asignado)
    admin = de_usuario(_usuario(db, "admin-test-id"))
    assert not _Responsabilidades(db, admin).de_un_paso(req, asignado)


def test_las_consultas_no_dependen_del_numero_de_expedientes(piloto):  # noqa: F811
    db = piloto
    dev, hr = (de_usuario(_usuario(db, u)) for u in ("dev-test-id", "hr-test-id"))

    def consultas() -> int:
        cuenta = {"n": 0}

        def contar(*_):
            cuenta["n"] += 1

        db.expire_all()
        _ = hr.user.id, hr.user.role   # recargado fuera de la cuenta
        event.listen(db.get_bind(), "before_cursor_execute", contar)
        try:
            ids_visibles(db, hr, ORG)
        finally:
            event.remove(db.get_bind(), "before_cursor_execute", contar)
        return cuenta["n"]

    _crear(db, dev)
    con_uno = consultas()
    for i in range(5):
        _crear(db, dev, title=f"Otra {i}")
    assert consultas() <= con_uno
