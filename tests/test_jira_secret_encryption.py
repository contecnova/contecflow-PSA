from tests.conftest import auth


def test_jira_api_token_is_encrypted_at_rest(client, admin_token, db):
    payload = {
        "jira_url": "https://test.atlassian.net",
        "jira_email": "admin@test.com",
        "jira_api_token": "ATATT3xFfGF0TestToken123",
        "jira_project_key": "TST",
    }

    res = client.post("/api/v1/jira/config", json=payload, headers=auth(admin_token))
    assert res.status_code == 200, res.text

    # Auditoria 2026-11 (#34): la conexion de las tareas vive en `sd_jira_configs`.
    from app.models.jira_integration import JiraConfig

    row = db.query(JiraConfig).filter(
        JiraConfig.organization_id == "1", JiraConfig.usar_para_tareas.is_(True),
    ).first()

    assert row is not None
    # D-16 resto (migración 253): el token vive cifrado en el almacén común de credenciales.
    from app.models.settings import IntegrationCredential
    cred = db.query(IntegrationCredential).filter(IntegrationCredential.provider == "conexion.jira",
                                                  IntegrationCredential.conexion_id == row.id).one()
    assert cred.value_encrypted.startswith("v2:") or cred.value_encrypted.startswith("kmsv1:")
    assert cred.value is None
