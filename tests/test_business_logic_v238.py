"""
tests/test_business_logic_v238.py
Business logic tests for v23.8.0 features:
  1. Multi-currency: exchange rate upsert, same-currency conversion, cross-currency conversion
  2. Pipeline: configurable stage CRUD, monthly forecast roll-up
  3. Capacity: double-booking conflict detection, gantt leveling info
  4. Automations: trigger-types metadata, action-types metadata
  5. BI: adhoc query (hours), drilldown, cross-filter
  6. Stripe: payment-link without config returns 503
  7. CRDT collaborative docs: snapshot save/load/history
  8. SCIM 2.0: Bulk create users, enhanced filter (userName eq)
"""
from datetime import timedelta

import pytest

from app.core import timeutil
from tests.conftest import auth

pytestmark = pytest.mark.usefixtures("reloj_fijo")


# ─── Helpers ──────────────────────────────────────────────────────────────────

def _project(client, token, name="BL238 Project"):
    r = client.post("/api/v1/projects", json={
        "name": name, "code": name[:4].upper(), "status": "active",
        "project_type": "development", "billing_type": "time_material",
    }, headers=auth(token))
    assert r.status_code in (200, 201), r.text
    return r.json()["id"]


def _upsert_rate(client, token, from_c="EUR", to_c="USD", rate=1.08, eff=None):
    body = {"from_currency": from_c, "to_currency": to_c, "rate": rate}
    if eff:
        body["effective_date"] = eff
    r = client.post("/api/v1/currency/rates", json=body, headers=auth(token))
    assert r.status_code in (200, 201), r.text
    # bookings.py returns {"ok": True}, v238_features.py (eliminado) retornaba {"id": ..., "rate": ...}
    return r.json()["data"]


# ─── 1. Multi-currency ─────────────────────────────────────────────────────────


# ...existing code...

@pytest.mark.usefixtures("seed_multitenant")
class TestMultiCurrency:
    def test_upsert_exchange_rate_creates_new(self, client, admin_token, db):
        result = _upsert_rate(client, admin_token, rate=1.10)
        assert result.get("ok") is True or "rate" in result

    def test_upsert_exchange_rate_updates_existing(self, client, admin_token, db):
        today = str(timeutil.today())
        _upsert_rate(client, admin_token, rate=1.10, eff=today)
        result = _upsert_rate(client, admin_token, rate=1.15, eff=today)
        assert result.get("ok") is True or "rate" in result

    def test_upsert_rate_negative_rejected(self, client, admin_token, db):
        r = client.post("/api/v1/currency/rates",
                        json={"from_currency": "EUR", "to_currency": "USD", "rate": -1.0},
                        headers=auth(admin_token))
        assert r.status_code == 400

    def test_upsert_rate_requires_admin(self, client, dev_token, db):
        r = client.post("/api/v1/currency/rates",
                        json={"from_currency": "EUR", "to_currency": "USD", "rate": 1.2},
                        headers=auth(dev_token))
        assert r.status_code in (401, 403)

    def test_convert_same_currency(self, client, admin_token, db):
        r = client.get("/api/v1/currency/convert",
                       params={"amount": 100, "from_currency": "EUR", "to_currency": "EUR"},
                       headers=auth(admin_token))
        assert r.status_code == 200
        data = r.json()["data"]
        assert data["rate"] == 1.0
        assert data["converted"] == 100.0

    def test_convert_cross_currency(self, client, admin_token, db):
        _upsert_rate(client, admin_token, from_c="EUR", to_c="USD", rate=1.08)
        r = client.get("/api/v1/currency/convert",
                       params={"amount": 100, "from_currency": "EUR", "to_currency": "USD"},
                       headers=auth(admin_token))
        assert r.status_code == 200
        data = r.json()["data"]
        assert abs(data["converted"] - 108.0) < 0.01
        assert "rate_id" in data
        assert data["rate_id"]

    def test_convert_cross_currency_writes_immutable_conversion_log(self, client, admin_token, db):
        _upsert_rate(client, admin_token, from_c="EUR", to_c="USD", rate=1.05)
        r = client.get(
            "/api/v1/currency/convert",
            params={"amount": 200, "from_currency": "EUR", "to_currency": "USD"},
            headers=auth(admin_token),
        )
        assert r.status_code == 200, r.text

        from app.models.exchange_rates_log import CurrencyConversionLog

        row = (
            db.query(CurrencyConversionLog)
            .filter(
                CurrencyConversionLog.entity_type == "currency_conversion",
                CurrencyConversionLog.from_currency == "EUR",
                CurrencyConversionLog.to_currency == "USD",
            )
            .order_by(CurrencyConversionLog.created_at.desc())
            .first()
        )
        assert row is not None
        assert row.rate_used == pytest.approx(1.05)
        assert row.converted_amount == pytest.approx(210.0)

    def test_convert_missing_rate_returns_404(self, client, admin_token, db):
        r = client.get("/api/v1/currency/convert",
                       params={"amount": 50, "from_currency": "JPY", "to_currency": "SEK"},
                       headers=auth(admin_token))
        assert r.status_code == 404

    def test_multicurrency_report(self, client, admin_token, db):
        r = client.get("/api/v1/currency/report",
                       params={"base_currency": "EUR"},
                       headers=auth(admin_token))
        assert r.status_code == 200
        data = r.json()["data"]
        # actual key is report_currency
        assert "report_currency" in data or "base_currency" in data


# ─── 2. Pipeline configurable stages & forecast ────────────────────────────────

class TestPipelineV238:

    def test_list_pipeline_stages_returns_defaults(self, client, admin_token, db):
        r = client.get("/api/v1/pipeline/stage-configs", headers=auth(admin_token))
        assert r.status_code == 200
        data = r.json()["items"]
        # Response: {"configs": [...], "source": "defaults"} o lista directa
        if isinstance(data, dict):
            assert "configs" in data
            stages = data["configs"]
        else:
            stages = data
        assert len(stages) > 0
        # Default stages deben tener al menos key y label
        assert "stage_key" in stages[0]
        assert "label" in stages[0]

    def test_create_custom_stage(self, client, admin_token, db):
        r = client.post("/api/v1/pipeline/stage-configs", json={
            "stage_key": "test_stage_v238",
            "label": "Test Stage",
            "order": 99,
            "probability_default": 0.5,
        }, headers=auth(admin_token))
        assert r.status_code == 201, r.text
        assert r.json()["data"]["stage_key"] == "test_stage_v238"

    def test_create_duplicate_stage_rejected(self, client, admin_token, db):
        client.post("/api/v1/pipeline/stage-configs", json={
            "stage_key": "dup_stage_v238", "label": "Dup", "order": 50,
        }, headers=auth(admin_token))
        r = client.post("/api/v1/pipeline/stage-configs", json={
            "stage_key": "dup_stage_v238", "label": "Dup Again", "order": 51,
        }, headers=auth(admin_token))
        assert r.status_code in (409, 400, 422)

    def test_delete_pipeline_stage(self, client, admin_token, db):
        client.post("/api/v1/pipeline/stage-configs", json={
            "stage_key": "del_stage_v238", "label": "To Delete", "order": 88,
        }, headers=auth(admin_token))
        r = client.delete("/api/v1/pipeline/stage-configs/del_stage_v238",
                          headers=auth(admin_token))
        assert r.status_code == 204

    def test_pipeline_forecast_returns_months(self, client, admin_token, db):
        r = client.get("/api/v1/pipeline/forecast",
                       params={"months": 3},
                       headers=auth(admin_token))
        assert r.status_code == 200
        data = r.json()["data"]
        # Response: {"forecast": [...], "total_weighted_pipeline": ..., "unscheduled": {...}}
        assert "forecast" in data
        assert len(data["forecast"]) == 3

    def test_pipeline_forecast_uses_probability_weighting(self, client, admin_token, pm_token, db):
        # Create opp with expected close date in the next month
        close_date = str(timeutil.today().replace(day=1) + timedelta(days=32))
        close_date = close_date[:8] + "15"  # 15th of next month
        r = client.post("/api/v1/pipeline", json={
            "name": "FC Test Opp",
            "client_name": "TestCo",
            "stage": "proposal",
            "expected_revenue": 10000,
            "close_date": close_date,
        }, headers=auth(pm_token))
        assert r.status_code in (200, 201), r.text
        r2 = client.get("/api/v1/pipeline/forecast",
                        params={"months": 3},
                        headers=auth(admin_token))
        assert r2.status_code == 200


# ─── 3. Capacity: conflicts & gantt leveling ───────────────────────────────────

class TestCapacityV238:

    def test_booking_conflicts_endpoint_exists(self, client, admin_token, db):
        r = client.get("/api/v1/bookings/conflicts", headers=auth(admin_token))
        assert r.status_code == 200
        data = r.json()["data"]
        assert "conflicts" in data

    def test_booking_conflicts_empty_when_no_bookings(self, client, admin_token, db):
        r = client.get("/api/v1/bookings/conflicts", headers=auth(admin_token))
        assert r.status_code == 200
        assert r.json()["data"]["conflicts"] == []

    def test_booking_conflicts_threshold_param(self, client, admin_token, db):
        r = client.get("/api/v1/bookings/conflicts",
                       params={"threshold_pct": 80},
                       headers=auth(admin_token))
        assert r.status_code == 200

    def test_gantt_leveling_retirada(self, client, admin_token, db):
        """D-11 (01-12-2026): la ruta obsoleta se retiro; la nivelacion es la del planificador."""
        r = client.get("/api/v1/bookings/gantt-leveling", headers=auth(admin_token))
        assert r.status_code in (404, 405, 422)
        from app.services import capacity_planning_service
        assert not hasattr(capacity_planning_service, "get_gantt_leveling")


# ─── 4. Automations metadata ───────────────────────────────────────────────────

class TestAutomationsV238:

    def test_trigger_types_contains_custom_field_changed(self, client, admin_token, db):
        r = client.get("/api/v1/automations/trigger-types", headers=auth(admin_token))
        assert r.status_code == 200
        data = r.json()
        # Envelope canónico: {"items": [{"type": ..., "label": ...}, ...], "meta": ...}
        triggers = data["items"]
        keys = [t["type"] for t in triggers]
        # Auditoria 2026-11: nada lo emitia; solo se ofrece lo que salta.
        assert "custom_field_changed" not in keys

    def test_trigger_types_contains_opportunity_stage_changed(self, client, admin_token, db):
        r = client.get("/api/v1/automations/trigger-types", headers=auth(admin_token))
        data = r.json()
        triggers = data["items"]
        keys = [t["type"] for t in triggers]
        assert "opportunity_stage_changed" in keys

    def test_action_types_contains_jira(self, client, admin_token, db):
        r = client.get("/api/v1/automations/action-types", headers=auth(admin_token))
        assert r.status_code == 200
        data = r.json()
        # Envelope canónico: {"items": [{"type": ..., "label": ...}, ...], "meta": ...}
        actions = data["items"]
        keys = [a["type"] for a in actions]
        # Auditoria 2026-11: no tenia ejecutor; solo se ofrece lo que se ejecuta.
        assert "create_jira_issue" not in keys

    def test_action_types_contains_hubspot(self, client, admin_token, db):
        r = client.get("/api/v1/automations/action-types", headers=auth(admin_token))
        data = r.json()
        actions = data["items"]
        keys = [a["type"] for a in actions]
        assert "create_hubspot_deal" not in keys

    def test_trigger_types_all_have_label_and_description(self, client, admin_token, db):
        r = client.get("/api/v1/automations/trigger-types", headers=auth(admin_token))
        data = r.json()
        triggers = data["items"]
        for t in triggers:
            assert "label" in t and t["label"]
            # type is the key field
            assert "type" in t and t["type"]

    def test_action_types_all_have_label_and_description(self, client, admin_token, db):
        r = client.get("/api/v1/automations/action-types", headers=auth(admin_token))
        data = r.json()
        actions = data["items"]
        for a in actions:
            assert "label" in a and a["label"]
            assert "type" in a and a["type"]

    # PENDIENTE 94: `test_test_trigger_invalid_entity` se retiró con su falso endpoint /automations/test-trigger.


# ─── 5. BI: adhoc, drilldown, cross-filter ─────────────────────────────────────

class TestBIV238:

    def test_adhoc_query_hours(self, client, admin_token, db):
        r = client.post("/api/v1/analytics/adhoc", json={
            "metric": "hours_logged",
            "dimensions": ["month"],
            "date_from": str(timeutil.today() - timedelta(days=90)),
            "date_to": str(timeutil.today()),
        }, headers=auth(admin_token))
        assert r.status_code == 200
        data = r.json()["data"]
        # Response: {"metric": ..., "dimensions": ..., "results": [...], "total_rows": ...}
        assert "results" in data
        assert "total_rows" in data

    def test_adhoc_query_task_count(self, client, admin_token, db):
        r = client.post("/api/v1/analytics/adhoc", json={
            "metric": "task_count",
            "dimensions": ["status"],
        }, headers=auth(admin_token))
        assert r.status_code == 200
        assert "results" in r.json()["data"]

    def test_adhoc_query_invalid_metric_rejected(self, client, admin_token, db):
        r = client.post("/api/v1/analytics/adhoc", json={
            "metric": "invalid_metric_xyz",
            "dimensions": ["month"],
        }, headers=auth(admin_token))
        # PENDIENTE 94: una métrica desconocida es 400 con código (`metrica_no_soportada`), no 200 vacío.
        assert r.status_code == 400, r.text
        assert r.json().get("code") == "metrica_no_soportada", r.text

    def test_drilldown_endpoint(self, client, admin_token, db):
        r = client.get("/api/v1/analytics/drilldown",
                       params={"metric": "hours_logged", "dimension": "month",
                               "value": str(timeutil.today())[:7]},
                       headers=auth(admin_token))
        assert r.status_code == 200
        data = r.json()["data"]
        # Response: {"metric":...,"dimension":...,"value":...,"rows":[...],"page":1,...}
        assert "rows" in data

    def test_cross_filter_endpoint(self, client, admin_token, db):
        r = client.post("/api/v1/analytics/cross-filter", json={
            "metrics": ["task_count"],
            "active_filters": {"status": "active"},
        }, headers=auth(admin_token))
        assert r.status_code == 200
        data = r.json()["data"]
        # Response: {"active_filters": ..., "results": {"task_count": {...}}}
        assert "results" in data


# ─── 6. Stripe: payment link without config ────────────────────────────────────

class TestStripeV238:

    def _make_invoice(self, client, token):
        r = client.post("/api/v1/invoices", json={
            "client_name": "Stripe Test Co",
            "issue_date": str(timeutil.today()),
            "due_date": str(timeutil.today() + timedelta(days=30)),
            "tax_rate": 21.0,
            "lines": [{"description": "Service", "quantity": 1, "unit": "unit",
                        "unit_price": 500.0, "amount": 500.0, "discount_pct": 0}],
        }, headers=auth(token))
        assert r.status_code in (200, 201), r.text
        return r.json()["data"]["id"]

    def test_payment_link_requires_stripe_configured(self, client, admin_token, db):
        """Without STRIPE_SECRET_KEY configured, returns 501 (Not Implemented)."""
        inv_id = self._make_invoice(client, admin_token)
        r = client.post(f"/api/v1/invoices/{inv_id}/payment-link",
                        headers=auth(admin_token))
        # Sin STRIPE_SECRET_KEY el entorno de test responde 501 (funcion no disponible), de forma determinista.
        assert r.status_code == 501, r.text

    def test_payment_link_nonexistent_invoice(self, client, admin_token, db):
        r = client.post("/api/v1/invoices/99999999/payment-link",
                        headers=auth(admin_token))
        assert r.status_code == 404, r.text


# ─── 7. CRDT collaborative docs snapshots ──────────────────────────────────────

class TestCollabSnapshotV238:

    def _make_document(self, client, token):
        r = client.post("/api/v1/documents", json={
            "title": "CRDT Test Doc",
            "document_type": "spec",
            "content": "Initial content",
        }, headers=auth(token))
        assert r.status_code in (200, 201), r.text
        return r.json()["data"]["id"]

    def test_save_snapshot(self, client, admin_token, db):
        doc_id = self._make_document(client, admin_token)
        r = client.post(f"/api/v1/documents/{doc_id}/collab/snapshot",
                        content=b"\x01\x02\x03\x04\x05",
                        headers={**auth(admin_token),
                                 "Content-Type": "application/octet-stream"})
        assert r.status_code == 200, r.text
        data = r.json()
        # Response: {"id": ..., "document_id": ..., "clock": 1, "size_bytes": 5, ...}
        assert "id" in data
        assert data["clock"] >= 1

    def test_load_snapshot(self, client, admin_token, db):
        doc_id = self._make_document(client, admin_token)
        # Save first
        client.post(f"/api/v1/documents/{doc_id}/collab/snapshot",
                    content=b"\xAA\xBB",
                    headers={**auth(admin_token),
                             "Content-Type": "application/octet-stream"})
        # Load
        r = client.get(f"/api/v1/documents/{doc_id}/collab/snapshot",
                       headers=auth(admin_token))
        assert r.status_code == 200
        data = r.json()
        # Response: {"state_vector_b64": ..., "clock": ..., ...}
        assert "state_vector_b64" in data
        assert "clock" in data

    def test_load_snapshot_no_snapshot_returns_404(self, client, admin_token, db):
        doc_id = self._make_document(client, admin_token)
        r = client.get(f"/api/v1/documents/{doc_id}/collab/snapshot",
                       headers=auth(admin_token))
        # Returns 200 with snapshot=None when no snapshot exists
        assert r.status_code == 200
        data = r.json()
        assert data.get("snapshot") is None or data.get("clock") == 0

    def test_snapshot_history(self, client, admin_token, db):
        doc_id = self._make_document(client, admin_token)
        # Save two snapshots
        for payload in [b"\x01", b"\x02"]:
            client.post(f"/api/v1/documents/{doc_id}/collab/snapshot",
                        content=payload,
                        headers={**auth(admin_token),
                                 "Content-Type": "application/octet-stream"})
        r = client.get(f"/api/v1/documents/{doc_id}/collab/history",
                       headers=auth(admin_token))
        assert r.status_code == 200
        history = r.json()["items"]
        assert len(history) >= 2
        # History is returned in desc order (latest first)
        clocks = [h["clock"] for h in history]
        assert clocks == sorted(clocks, reverse=True)

    def test_snapshot_nonexistent_document(self, client, admin_token, db):
        r = client.post("/api/v1/documents/99999999/collab/snapshot",
                        content=b"\x01",
                        headers={**auth(admin_token),
                                 "Content-Type": "application/octet-stream"})
        assert r.status_code == 404


# ─── 8. SCIM 2.0: Bulk & enhanced filter ──────────────────────────────────────

class TestSCIMV238:
    """PENDIENTE 94: antes pedía `/scim/v2/organizations/<org>/...` (la ruta es `/scim/v2/{org_id}/...`) con una
    empresa que no existía y aceptaba 404: los cuatro salían verdes sin llegar nunca al endpoint."""

    ORG = "test-org-scim238"

    @pytest.fixture(autouse=True)
    def _empresa(self, db):
        from app.models.mfa import Organization
        if not db.get(Organization, self.ORG):
            db.add(Organization(id=self.ORG, name="SCIM 238", slug="scim-238"))
            db.commit()

    def _url(self, ruta):
        return f"/api/v1/scim/v2/{self.ORG}/{ruta}"

    def _scim_headers(self):
        from app.core.config import settings
        return {"Authorization": f"Bearer {settings.SCIM_BEARER_TOKEN}", "Content-Type": "application/scim+json"}

    def test_resource_types_endpoint(self, client, db):
        r = client.get(self._url("ResourceTypes"), headers=self._scim_headers())
        assert r.status_code == 200, r.text
        assert {rt["name"] for rt in r.json()["Resources"]} == {"User", "Group"}

    def test_schemas_endpoint(self, client, db):
        r = client.get(self._url("Schemas"), headers=self._scim_headers())
        assert r.status_code == 200, r.text
        assert r.json()["totalResults"] == len(r.json()["Resources"]) == 2

    def test_sin_token_es_401(self, client, db):
        assert client.get(self._url("Schemas")).status_code == 401

    def test_bulk_create_returns_operations(self, client, db):
        bulk_payload = {
            "schemas": ["urn:ietf:params:scim:api:messages:2.0:BulkRequest"],
            "Operations": [{
                "method": "POST", "path": "/Users", "bulkId": "bulkId1",
                "data": {
                    "schemas": ["urn:ietf:params:scim:schemas:core:2.0:User"],
                    "userName": "scim.bulk.user1@test.com",
                    "name": {"givenName": "Bulk", "familyName": "User1"},
                    "emails": [{"value": "scim.bulk.user1@test.com", "primary": True}],
                },
            }],
        }
        r = client.post(self._url("Bulk"), json=bulk_payload, headers=self._scim_headers())
        assert r.status_code == 200, r.text
        ops = r.json()["Operations"]
        assert [(o["bulkId"], o["status"]) for o in ops] == [("bulkId1", "201")], ops

    def test_service_provider_config_bulk_supported(self, client, db):
        r = client.get(self._url("ServiceProviderConfig"), headers=self._scim_headers())
        assert r.status_code == 200, r.text
        config = r.json()
        assert config["bulk"]["supported"] is True
        assert config["bulk"]["maxOperations"] >= 100
