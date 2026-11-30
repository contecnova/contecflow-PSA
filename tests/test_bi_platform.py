"""Tests BI Platform — platform scale BI capabilities."""
from tests.conftest import auth




def test_phase3_lineage_and_access_audit(client, admin_token):
    edge = client.post(
        "/api/v1/bi/platform/governance/lineage/edges",
        json={
            "source_table": "stg_timesheet",
            "target_table": "fact_profitability",
            "transformation_sql": "select * from stg_timesheet",
        },
        headers=auth(admin_token),
    )
    assert edge.status_code == 200
    assert edge.json()["data"]["source_table"] == "stg_timesheet"

    audit = client.post(
        "/api/v1/bi/platform/governance/audit/access",
        json={
            "entity_type": "dashboard",
            "entity_id": "executive",
            "action": "view",
            "extra": {"channel": "ui"},
        },
        headers=auth(admin_token),
    )
    assert audit.status_code == 200
    assert audit.json()["data"]["entity_type"] == "dashboard"

    lineage = client.get("/api/v1/bi/platform/governance/lineage", headers=auth(admin_token))
    assert lineage.status_code == 200
    state = lineage.json()["data"]
    assert isinstance(state.get("edges", []), list)
    assert isinstance(state.get("audit", []), list)


def test_versionado_de_datasets_es_uno_solo(client, admin_token, db):
    """30-11-2026 (D4): el versionado de datasets es `/bi/versioning/*` (instantáneas de lo sincronizado).

    Las rutas `/bi/platform/versioning/*` (instantáneas de un JSON del cliente) se retiraron.
    """
    import json

    from app.models.settings import AppSetting

    clave = "bi.etl.sync_data.ventas_test.1"
    fila = AppSetting(key=clave, organization_id="1",
                      value=json.dumps({"records": [{"id": 1, "importe": 10}, {"id": 2, "importe": 20}]}))
    db.add(fila)
    db.commit()

    s1 = client.post("/api/v1/bi/versioning/snapshots", json={"dataset_key": "ventas_test"},
                     headers=auth(admin_token))
    assert s1.status_code == 201, s1.text
    v1 = s1.json()["data"]["version_id"]

    fila.value = json.dumps({"records": [{"id": 1, "importe": 10}, {"id": 3, "importe": 30}]})
    db.commit()
    s2 = client.post("/api/v1/bi/versioning/snapshots", json={"dataset_key": "ventas_test"},
                     headers=auth(admin_token))
    assert s2.status_code == 201, s2.text
    v2 = s2.json()["data"]["version_id"]

    listed = client.get("/api/v1/bi/versioning/snapshots", params={"dataset_key": "ventas_test"},
                        headers=auth(admin_token))
    assert listed.status_code == 200
    assert listed.json()["data"]["count"] >= 2

    diff = client.get("/api/v1/bi/versioning/diff", params={"dataset_key": "ventas_test", "v1": v1, "v2": v2},
                      headers=auth(admin_token))
    assert diff.status_code == 200
    assert diff.json()["data"]["added_count"] == 1 and diff.json()["data"]["removed_count"] == 1

    # Sin datos sincronizados no hay versión (no se inventa nada).
    vacio = client.post("/api/v1/bi/versioning/snapshots", json={"dataset_key": "sin_datos"},
                        headers=auth(admin_token))
    assert vacio.status_code == 422

    retirada = client.get("/api/v1/bi/platform/versioning/ventas_test/snapshots", headers=auth(admin_token))
    assert retirada.status_code == 404


def test_versionado_de_datasets_pide_bi_administrar(client, pm_token):
    r = client.get("/api/v1/bi/versioning/snapshots", params={"dataset_key": "x"}, headers=auth(pm_token))
    assert r.status_code == 403
