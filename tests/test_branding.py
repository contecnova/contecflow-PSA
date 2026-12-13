def test_update_branding_all_fields(client, admin_token, db):
    payload = {
        "app_name": "MiEmpresa",
        "logo_url": "https://cdn.miempresa.com/logo.png",
        "primary_color": "#123456",
        "custom_domain": "miempresa.com",
        "hide_powered_by": True,
        "custom_css_vars": {"--main-bg": "#fff"}
    }
    res = client.put("/api/v1/orgs/1/branding", json=payload, headers={"Authorization": f"Bearer {admin_token}"})
    assert res.status_code == 200
    data = res.json()["data"]
    for k, v in payload.items():
        assert data[k] == v


def test_variables_css_que_no_son_json_no_dan_500():
    """13-12-2026: un `custom_css_vars` que no es un objeto JSON (texto de la demo) daba 500 en cada pantalla."""
    from app.api.v1.endpoints.branding import _variables_css
    assert _variables_css("Org brandings 1135") == {}
    assert _variables_css("[1, 2]") == {}
    assert _variables_css(None) == {}
    assert _variables_css('{"--main-bg": "#fff"}') == {"--main-bg": "#fff"}
