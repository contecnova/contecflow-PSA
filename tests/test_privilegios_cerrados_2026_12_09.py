"""PENDIENTE 59, segunda parte (09-12-2026, decisión del usuario): los huecos de lecturas y de SoD, cerrados.

Comprueba con la API real que quien ya no debe ver recibe 403 (`capacidad_requerida`), que el rol que sí debe ver
sigue viendo, y que «quien prepara no aprueba» se aplica (403 `sod_no_puedes_aprobar_lo_tuyo`) dejando rastro en la
cadena de auditoría común. La lista completa la vigila `tests/test_revision_de_privilegios_2026_12_09.py`.
"""
from __future__ import annotations

import importlib.util
import json
import uuid
from datetime import timedelta
from pathlib import Path

import pytest

from app.core import timeutil
from tests.conftest import auth

pytestmark = pytest.mark.usefixtures("reloj_fijo")

RAIZ = Path(__file__).resolve().parents[1]
API = "/api/v1"


def _eventos_sod(db, contexto: str, entidad: str) -> int:
    from app.models.enterprise import AuditLog
    db.expire_all()
    def _detalle(a):
        v = a.new_values or {}
        return json.loads(v) if isinstance(v, str) else v
    return sum(1 for a in db.query(AuditLog).filter(AuditLog.action == "sod_violation_detected").all()
               if _detalle(a).get("context") == contexto and a.resource_id == entidad)


# ── Lecturas: quién deja de ver y quién sigue viendo ─────────────────────────

LECTURAS = [
    # (ruta, roles que deben ver)
    ("/security-observability/soc/overview", {"admin"}),
    ("/security-observability/soc/events", {"admin"}),
    ("/security-observability/soc/metrics/top-ips", {"admin"}),
    ("/abac/policies", {"admin"}),
    ("/abac/attribute-definitions", {"admin"}),
    ("/rate-cards", {"admin", "pm", "hr"}),
    ("/sd/voice/sessions", {"admin"}),
    ("/sd/metrics/agent-performance", {"admin", "pm", "hr"}),
    ("/profitability/no-existe/milestones", {"admin", "pm"}),
]


@pytest.mark.parametrize("ruta,ven", LECTURAS, ids=[r for r, _ in LECTURAS])
def test_lecturas_cerradas_por_capacidad(client, db, admin_token, pm_token, hr_token, dev_token, sub_token, ruta, ven):
    tokens = {"admin": admin_token, "pm": pm_token, "hr": hr_token, "employee": dev_token, "subcontractor": sub_token}
    for rol, token in tokens.items():
        r = client.get(API + ruta, headers=auth(token))
        if rol in ven:
            assert r.status_code == 200, (ruta, rol, r.status_code, r.text[:200])
        else:
            assert r.status_code == 403, (ruta, rol, r.status_code)
            assert r.json().get("code") == "capacidad_requerida" or "capacidad" in r.text, (ruta, rol, r.text[:200])


def test_historico_360_solo_para_quien_puede_ver_a_la_persona(client, db, admin_token, pm_token, hr_token, dev_token):
    from app.models.user import User
    dev = db.query(User).filter(User.username == "dev_test").first()
    pm = db.query(User).filter(User.username == "pm_test").first()
    dev.manager_id = None
    db.commit()
    ruta = f"{API}/performance/users/{dev.id}/360-history"
    assert client.get(ruta, headers=auth(dev_token)).status_code == 200          # la persona
    assert client.get(ruta, headers=auth(hr_token)).status_code == 200           # RRHH
    assert client.get(ruta, headers=auth(admin_token)).status_code == 200        # admin
    assert client.get(ruta, headers=auth(pm_token)).status_code == 403           # un PM cualquiera: ya no
    dev.manager_id = pm.id
    db.commit()
    assert client.get(ruta, headers=auth(pm_token)).status_code == 200           # su responsable directo sí


# ── SoD: entregables (delivered_by, migración 285) ───────────────────────────

def _proyecto_y_entregable(client, token):
    r = client.post(f"{API}/projects", json={
        "name": "Proyecto SoD", "code": "SOD-" + uuid.uuid4().hex[:4].upper(),
        "start_date": str(timeutil.today()), "end_date": str(timeutil.today() + timedelta(days=60)),
    }, headers=auth(token))
    assert r.status_code in (200, 201), r.text
    pid = r.json()["data"]["id"]
    d = client.post(f"{API}/deliverables/{pid}", json={"name": "Entregable SoD"}, headers=auth(token))
    assert d.status_code in (200, 201), d.text
    return pid, d.json()["data"]["id"]


@pytest.mark.parametrize("accion", ["accept", "reject"])
def test_quien_entrega_no_acepta_ni_rechaza(client, db, pm_token, admin_token, accion):
    pid, did = _proyecto_y_entregable(client, pm_token)
    r = client.post(f"{API}/deliverables/{pid}/{did}/deliver", headers=auth(pm_token))
    assert r.status_code == 200, r.text
    assert r.json()["data"]["delivered_by"] == "pm-test-id"
    params = {"reason": "No cumple"} if accion == "reject" else None
    r = client.post(f"{API}/deliverables/{pid}/{did}/{accion}", params=params, headers=auth(pm_token))
    assert r.status_code == 403, r.text
    assert r.json().get("code") == "sod_no_puedes_aprobar_lo_tuyo"
    assert _eventos_sod(db, "deliverable", did) == 1                              # rastro en la cadena
    # Por la edición del estado tampoco se salta
    r = client.patch(f"{API}/deliverables/{pid}/{did}", json={"status": "accepted"}, headers=auth(pm_token))
    assert r.status_code == 403, r.text
    # Otra persona sí
    r = client.post(f"{API}/deliverables/{pid}/{did}/{accion}", params=params, headers=auth(admin_token))
    assert r.status_code == 200, r.text
    from app.models.enterprise import AuditLog
    db.expire_all()
    acciones = {a.action for a in db.query(AuditLog).filter(AuditLog.resource == "deliverable",
                                                             AuditLog.resource_id == did).all()}
    assert {"UPDATE", "APPROVE" if accion == "accept" else "REJECT"} <= acciones


# ── SoD: servicios (factura de ALM, líneas base, análisis de causa, RGPD) ────

def _usuario(db, username):
    from app.models.user import User
    return db.query(User).filter(User.username == username).first()


def test_factura_de_alm_quien_la_registra_no_acepta_la_discrepancia(db):
    from app.core.errores import ErrorDeDominio
    from app.models.alm import ALMFacturaProveedor
    from app.services import alm_conciliacion
    pm, admin = _usuario(db, "pm_test"), _usuario(db, "admin")
    f = ALMFacturaProveedor(organization_id=pm.organization_id, number="F-1", issue_date=timeutil.today(), amount=10,
                            status="discrepancy", created_by=pm.id)
    db.add(f)
    db.commit()
    with pytest.raises(ErrorDeDominio) as e:
        alm_conciliacion.aceptar(db, pm, f.id, "revisada")
    assert e.value.status_code == 403 and e.value.code == "sod_no_puedes_aprobar_lo_tuyo"
    assert _eventos_sod(db, "supplier_invoice", f.id) == 1
    assert alm_conciliacion.aceptar(db, admin, f.id, "revisada")["status"] == "accepted"


def test_linea_base_ni_quien_la_crea_ni_quien_la_cambia_la_aprueba(db):
    from app.core.errores import ErrorDeDominio
    from app.models.cmdb_software import SoftwareBaseline, SoftwareProduct
    from app.services.cmdb_software import catalogo as cat
    pm, hr, admin = _usuario(db, "pm_test"), _usuario(db, "hr_test"), _usuario(db, "admin")
    p = SoftwareProduct(organization_id=pm.organization_id, name="nginx", category="web_server", match_key="nginx")
    db.add(p)
    db.flush()
    b = cat.guardar_linea_base(db, pm.organization_id, p, {"name": "TLS", "rules": [{"key": "ssl_protocols", "op": "contains", "value": "TLSv1.2"}]}, pm)
    cat.guardar_linea_base(db, pm.organization_id, p, {"name": "TLS 1.2", "rules": [{"key": "ssl_protocols", "op": "not_contains", "value": "TLSv1"}]}, hr, b)
    db.commit()
    assert (b.created_by, b.updated_by) == (pm.id, hr.id)
    for quien in (pm, hr):
        with pytest.raises(ErrorDeDominio) as e:
            cat.aprobar_linea_base(db, db.get(SoftwareBaseline, b.id), quien)
        assert e.value.status_code == 403
    cat.aprobar_linea_base(db, b, admin)
    assert b.approved_by == admin.id


def test_analisis_de_causa_el_responsable_no_lo_aprueba(db):
    from app.core.errores import ErrorDeDominio
    from app.models.service_desk.problems import Problem
    from app.services.service_desk.known_error_service import approve_rca
    pm, admin = _usuario(db, "pm_test"), _usuario(db, "admin")
    pr = Problem(organization_id=pm.organization_id, number="PRB-T1", title="Caída", description="Caída del servicio",
                 owner_user_id=pm.id)
    db.add(pr)
    db.commit()
    with pytest.raises(ErrorDeDominio) as e:
        approve_rca(db, pr, approver_user_id=pm.id)
    assert e.value.status_code == 403
    assert _eventos_sod(db, "problem_rca", pr.id) == 1
    assert approve_rca(db, pr, approver_user_id=admin.id)["rca_approved_by"] == admin.id


def test_rgpd_nadie_rechaza_su_propia_solicitud(client, db, admin_token):
    from app.models.cab import GDPRRequest, GDPRRequestType
    admin = _usuario(db, "admin")
    req = GDPRRequest(organization_id=admin.organization_id, request_type=GDPRRequestType.access,
                      subject_user_id=admin.id, requestor_id=admin.id)
    db.add(req)
    db.commit()
    r = client.post(f"{API}/gdpr/requests/{req.id}/reject", json={"reason": "Motivo suficiente"},
                    headers=auth(admin_token))
    assert r.status_code == 403, r.text
    assert r.json().get("code") == "sod_no_puedes_aprobar_lo_tuyo"
    assert _eventos_sod(db, "gdpr_request", req.id) == 1


# ── Migración 285: ida y vuelta ──────────────────────────────────────────────

def test_migracion_285_sube_y_baja_en_sqlite_y_es_igual_que_los_modelos():
    import sqlalchemy as sa
    from alembic.migration import MigrationContext
    from alembic.operations import Operations

    import app.models  # noqa: F401
    from app.db.base import Base
    ruta = RAIZ / "alembic/versions/285_quien_entrega_y_quien_cambia_la_linea_base.py"
    assert "app.services" not in ruta.read_text(encoding="utf-8")
    spec = importlib.util.spec_from_file_location("m285", ruta)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    assert m.down_revision == "286_grabacion_de_llamadas_en_el_servidor"
    assert "delivered_by" in Base.metadata.tables["deliverables"].c
    assert "updated_by" in Base.metadata.tables["sw_baselines"].c
    motor = sa.create_engine("sqlite://")
    with motor.begin() as conn:
        md = sa.MetaData()
        sa.Table("users", md, sa.Column("id", sa.String(36), primary_key=True))
        sa.Table("deliverables", md, sa.Column("id", sa.String(36), primary_key=True))
        sa.Table("sw_baselines", md, sa.Column("id", sa.String(36), primary_key=True))
        md.create_all(conn)
        conn.execute(sa.text("INSERT INTO deliverables (id) VALUES ('d')"))
        m.op = Operations(MigrationContext.configure(conn))
        m.upgrade()
        m.upgrade()                                                               # idempotente
        insp = sa.inspect(conn)
        assert "delivered_by" in {c["name"] for c in insp.get_columns("deliverables")}
        assert "updated_by" in {c["name"] for c in insp.get_columns("sw_baselines")}
        assert "ix_deliverables_delivered_by" in {i["name"] for i in insp.get_indexes("deliverables")}
        m.downgrade()
        m.downgrade()                                                             # idempotente
        insp = sa.inspect(conn)
        assert "delivered_by" not in {c["name"] for c in insp.get_columns("deliverables")}
        assert "updated_by" not in {c["name"] for c in insp.get_columns("sw_baselines")}
        assert conn.execute(sa.text("SELECT id FROM deliverables")).scalar() == "d"
