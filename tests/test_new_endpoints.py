"""Tests for new stub endpoints: ai_suggestions, resource_demand, health_composite, ui, templates, ai."""
import pytest


def _proyecto(client, headers) -> str:
    r = client.post("/api/v1/projects", headers=headers, json={
        "name": "Sugerencias", "code": "SUG-1", "status": "active", "billing_type": "time_material"})
    assert r.status_code in (200, 201), r.text  # alta: la API devuelve 200 (201 en versiones antiguas)
    return r.json()["data"]["id"]


def _cliente(client, headers) -> str:
    r = client.post("/api/v1/clients", headers=headers, json={"name": "Cliente de salud"})
    assert r.status_code == 200, r.text
    return r.json()["data"]["id"]


def test_ai_suggestions_gantt(client, admin_token, db):
    """PENDIENTE 94: antes pedía «proj-1» (no existe) y aceptaba 404: nunca probaba la respuesta."""
    headers = {"Authorization": f"Bearer {admin_token}"}
    pid = _proyecto(client, headers)
    res = client.get(f"/api/v1/ai/suggestions/gantt/{pid}", headers=headers)
    assert res.status_code == 200, res.text
    data = res.json()["data"]
    assert data["project_id"] == pid and isinstance(data["suggestions"], list)
    assert client.get("/api/v1/ai/suggestions/gantt/no-existe", headers=headers).status_code == 404


def test_ai_suggestions_timesheets(client, admin_token, db):
    headers = {"Authorization": f"Bearer {admin_token}"}
    # Query own anomalies (admin id) — querying a non-existent user_id 404s by design (tenant guard)
    res = client.get("/api/v1/ai/suggestions/timesheets/admin-test-id", headers=headers)
    assert res.status_code == 200
    data = res.json()["data"]
    assert "anomalies" in data


def test_resource_demand_pipeline(client, admin_token, db):
    headers = {"Authorization": f"Bearer {admin_token}"}
    res = client.get("/api/v1/resource-demand/pipeline", headers=headers)
    assert res.status_code == 200
    data = res.json()["data"]
    assert "demand" in data
    assert "projects" in data


def test_health_composite_client(client, admin_token, db):
    """PENDIENTE 94: antes con «client-1» (no existe) y 404 aceptado; además esperaba `score`, que no existe."""
    headers = {"Authorization": f"Bearer {admin_token}"}
    cid = _cliente(client, headers)
    res = client.get(f"/api/v1/clients/{cid}/health-composite", headers=headers)
    assert res.status_code == 200, res.text
    data = res.json()["data"]
    assert data["client_id"] == cid and "composite_score" in data and "category" in data
    assert client.get("/api/v1/clients/no-existe/health-composite", headers=headers).status_code == 404


def test_health_composite_customers(client, admin_token, db):
    headers = {"Authorization": f"Bearer {admin_token}"}
    cid = _cliente(client, headers)
    res = client.get(f"/api/v1/customers/{cid}/health-composite", headers=headers)
    assert res.status_code == 200, res.text
    assert 0 <= res.json()["data"]["composite_score"] <= 100


def test_health_composite_exige_capacidad(client, admin_token, dev_token, db):
    """PENDIENTE 94 D: antes bastaba la sesión; un empleado veía la salud de cualquier cliente."""
    cid = _cliente(client, {"Authorization": f"Bearer {admin_token}"})
    for ruta in ("clients", "customers"):
        r = client.get(f"/api/v1/{ruta}/{cid}/health-composite", headers={"Authorization": f"Bearer {dev_token}"})
        assert r.status_code == 403, r.text


def test_health_composite_no_ve_clientes_de_otra_empresa(db):
    """PENDIENTE 94 D: con la empresa de quien pregunta, un cliente ajeno es 404 aunque la sesión no filtre."""
    import uuid
    from app.core.errores import ErrorDeDominio
    from app.models.clients import Client
    from app.services.customer_health_service import compute_composite_health
    from tests.conftest import organizaciones
    organizaciones(db, "org-salud-ajena")
    c = Client(id=str(uuid.uuid4()), name="Ajeno", organization_id="org-salud-ajena")
    db.add(c)
    db.commit()
    with pytest.raises(ErrorDeDominio):
        compute_composite_health(c.id, db, organization_id="org-otra")


def test_ui_de_relleno_retirado(client, admin_token, db):
    """18-11-2026: `/ui/*` era un relleno con textos fijos que no usaba nadie."""
    headers = {"Authorization": f"Bearer {admin_token}"}
    for ruta in ("/api/v1/ui/accessibility", "/api/v1/ui/keyboard-nav", "/api/v1/ui/labels"):
        assert client.get(ruta, headers=headers).status_code == 404


def _create_template(client, headers) -> str:
    """Create a project template via the canonical config endpoint and return its id."""
    res = client.post(
        "/api/v1/advanced-config/templates",
        json={"name": "New Endpoints Template", "project_type": "fixed_price", "estimated_weeks": 8},
        headers=headers,
    )
    assert res.status_code in (200, 201), res.text
    return res.json()["data"]["id"]


def test_templates_full(client, admin_token, db):
    headers = {"Authorization": f"Bearer {admin_token}"}
    tmpl_id = _create_template(client, headers)
    res = client.get(f"/api/v1/templates/{tmpl_id}/full", headers=headers)
    assert res.status_code == 200
    data = res.json()["data"]
    assert data["id"] == tmpl_id
    assert "phases" in data


def test_templates_add_document(client, admin_token, db):
    headers = {"Authorization": f"Bearer {admin_token}"}
    tmpl_id = _create_template(client, headers)
    res = client.post(
        f"/api/v1/templates/{tmpl_id}/documents",
        json={"name": "SOW", "is_required": True},
        headers=headers,
    )
    assert res.status_code in (201, 200)
    data = res.json()["data"]
    assert data["created"] is True


def test_templates_add_role(client, admin_token, db):
    headers = {"Authorization": f"Bearer {admin_token}"}
    tmpl_id = _create_template(client, headers)
    res = client.post(
        f"/api/v1/templates/{tmpl_id}/roles",
        json={"role_name": "Developer", "is_mandatory": True},
        headers=headers,
    )
    assert res.status_code in (201, 200)
    data = res.json()["data"]
    assert data["created"] is True


def test_templates_export_project(client, admin_token, db):
    headers = {"Authorization": f"Bearer {admin_token}"}
    # export requires a real project to derive the template from
    from app.models.project import Project, ProjectStatus, ProjectType

    proj = Project(
        id="export-tpl-project",
        organization_id=1,
        code="PRJ-EXP",
        name="Export Source Project",
        project_type=ProjectType.consulting,
        status=ProjectStatus.active,
        created_by="admin-test-id",
    )
    db.add(proj)
    db.commit()
    res = client.post(
        "/api/v1/templates/export",
        json={"project_id": "export-tpl-project", "name": "My Template"},
        headers=headers,
    )
    assert res.status_code in (201, 200), res.text
    assert "template_id" in res.json()["data"]


def test_endpoints_require_auth(client, db):
    """All new endpoints should reject unauthenticated requests."""
    endpoints = [
        ("GET", "/api/v1/ai/suggestions/gantt/proj-1"),
        ("GET", "/api/v1/ai/suggestions/timesheets/usr-1"),
        ("GET", "/api/v1/resource-demand/pipeline"),
        ("GET", "/api/v1/customers/c-1/health-composite"),
    ]
    for method, url in endpoints:
        res = getattr(client, method.lower())(url)
        assert res.status_code == 401, f"{method} {url} should require auth, got {res.status_code}"
