"""Tests BI Intelligence — advanced analytics and orchestration endpoints."""
from tests.conftest import auth


def test_phase2_forecast_endpoint(client, admin_token):
    res = client.get(
        "/api/v1/bi/intelligence/ml/forecast/revenue",
        params={"months_ahead": 4},
        headers=auth(admin_token),
    )
    assert res.status_code == 200
    data = res.json()["data"]
    assert "history" in data
    assert "forecast" in data
    assert data["months_ahead"] == 4



def test_phase2_anomalies_endpoint(client, admin_token):
    res = client.get(
        "/api/v1/bi/intelligence/ml/anomalies/revenue",
        params={"z_threshold": 2.0},
        headers=auth(admin_token),
    )
    assert res.status_code == 200
    data = res.json()["data"]
    assert "threshold" in data
    assert "items" in data
    assert isinstance(data["items"], list)






def test_phase2_reports_and_delivery_endpoints(client, admin_token):
    """24-11-2026: los presets de «Report Builder avanzado» son informes del generador único."""
    for metodo, ruta in (("get", "/api/v1/bi/intelligence/reports/presets"),
                         ("post", "/api/v1/bi/intelligence/reports/preview")):
        assert getattr(client, metodo)(ruta, headers=auth(admin_token)).status_code in (404, 405), ruta

    delivery = client.get("/api/v1/bi/intelligence/delivery/overview", headers=auth(admin_token))
    assert delivery.status_code == 200
    assert "active" in delivery.json()["data"]


def test_el_constructor_visual_de_consultas_se_retiro_en_la_f4(client, admin_token):
    """F4 del motor analítico (29-11-2026): lo sustituye `/analitica/metricas/{clave}/consultar`."""
    for metodo, ruta in (("get", "/api/v1/bi/intelligence/query-builder/schema"),
                         ("post", "/api/v1/bi/intelligence/query-builder/preview"),
                         ("get", "/api/v1/bi/intelligence/query-builder/templates"),
                         ("get", "/api/v1/bi/query-builder/schema")):
        assert getattr(client, metodo)(ruta, headers=auth(admin_token)).status_code in (404, 405), ruta


def test_bi_delivery_send_only_on_change_and_diff(client, admin_token, monkeypatch):
    import app.services.bi_report_delivery_service as delivery_svc

    report_state = {
        "columns": ["code", "name"],
        "rows": [{"code": "P1", "name": "Alpha"}],
    }

    send_calls = {"email": 0}

    def _fake_generar_informe(db, organization_id, clave, errores):
        _ = (db, organization_id, clave, errores)
        return report_state["columns"], report_state["rows"]

    def _fake_send_email(recipients, subject, body_html, attachment_bytes=None, attachment_filename=None):
        _ = (recipients, subject, body_html, attachment_bytes, attachment_filename)
        send_calls["email"] += 1
        return True

    monkeypatch.setattr(delivery_svc, "_generar_informe", _fake_generar_informe)
    monkeypatch.setattr(delivery_svc, "_send_email", _fake_send_email)

    create = client.post(
        "/api/v1/bi/delivery/schedules",
        json={
            "name": "Condicional semanal",
            "report_preset_id": "finance_revenue_by_client",
            "channels": ["email"],
            "recipients": ["admin@contecflow.com"],  # 23-11: sólo personas activas de la empresa o dominios autorizados
            "frequency": "daily",
            "export_format": "json",
            "send_only_on_change": True,
        },
        headers=auth(admin_token),
    )
    assert create.status_code == 201, create.text
    schedule_id = create.json()["data"]["id"]

    first = client.post(
        f"/api/v1/bi/delivery/schedules/{schedule_id}/send-now",
        headers=auth(admin_token),
    )
    assert first.status_code == 200, first.text
    first_data = first.json()["data"]
    assert first_data["skipped_no_changes"] is False
    assert first_data["diff"]["has_changes"] is True
    assert send_calls["email"] == 1

    second = client.post(
        f"/api/v1/bi/delivery/schedules/{schedule_id}/send-now",
        headers=auth(admin_token),
    )
    assert second.status_code == 200, second.text
    second_data = second.json()["data"]
    assert second_data["skipped_no_changes"] is True
    assert second_data["results"]["email"] == "skipped_no_changes"
    assert send_calls["email"] == 1

    report_state["rows"] = [
        {"code": "P1", "name": "Alpha"},
        {"code": "P2", "name": "Beta"},
    ]

    third = client.post(
        f"/api/v1/bi/delivery/schedules/{schedule_id}/send-now",
        headers=auth(admin_token),
    )
    assert third.status_code == 200, third.text
    third_data = third.json()["data"]
    assert third_data["skipped_no_changes"] is False
    assert third_data["diff"]["has_changes"] is True
    assert third_data["diff"]["added_rows"] >= 1
    assert send_calls["email"] == 2

    diff_now = client.get(
        f"/api/v1/bi/delivery/schedules/{schedule_id}/diff",
        headers=auth(admin_token),
    )
    assert diff_now.status_code == 200, diff_now.text
    assert diff_now.json()["data"]["diff"]["has_changes"] is False


def test_bi_delivery_diff_unknown_schedule_returns_404(client, admin_token):
    res = client.get(
        "/api/v1/bi/delivery/schedules/not-found/diff",
        headers=auth(admin_token),
    )
    assert res.status_code == 404


def test_bi_delivery_delete_schedule(client, admin_token):
    created = client.post(
        "/api/v1/bi/delivery/schedules",
        json={
            "name": "Delete Schedule",
            "report_preset_id": "finance_revenue_by_client",
            "channels": ["email"],
            "recipients": ["admin@contecflow.com"],  # 23-11: sólo personas activas de la empresa o dominios autorizados
            "frequency": "weekly",
            "export_format": "json",
            "is_active": True,
        },
        headers=auth(admin_token),
    )
    assert created.status_code == 201, created.text
    schedule_id = created.json()["data"]["id"]

    deleted = client.delete(f"/api/v1/bi/delivery/schedules/{schedule_id}", headers=auth(admin_token))
    assert deleted.status_code == 200
    assert deleted.json()["data"].get("ok") is True

    diff = client.get(f"/api/v1/bi/delivery/schedules/{schedule_id}/diff", headers=auth(admin_token))
    assert diff.status_code == 404
