"""D-16 resto completo (01-12-2026): ningún secreto de integración fuera del almacén común.

docs/propuestas/DUPLICADOS.md (D-16). Migración `258_secretos_restantes_en_almacen_comun`.
Sin ejecutar al escribirlos (orden de la ronda): van en la prueba general.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import sqlalchemy as sa

from tests.conftest import auth

REPO = Path(__file__).resolve().parents[1]
VERSIONES = REPO / "alembic" / "versions"
NOMBRE = "258_secretos_restantes_en_almacen_comun"


def _modulo():
    spec = importlib.util.spec_from_file_location(NOMBRE, VERSIONES / f"{NOMBRE}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _aplicar(con, fn):
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    with Operations.context(MigrationContext.configure(con)):
        fn()


# ── La migración ─────────────────────────────────────────────────────────────

def test_migracion_encadenada_autonoma_y_declarada():
    m = _modulo()
    assert m.revision == NOMBRE and m.down_revision == "257_adjuntos_en_el_gestor"
    fuente = (VERSIONES / f"{NOMBRE}.py").read_text(encoding="utf8")
    assert "from app.services" not in fuente and "import app.services" not in fuente
    assert NOMBRE in (REPO / "docs" / "DESPLIEGUE.md").read_text(encoding="utf8")
    assert NOMBRE in (REPO / "alembic" / "NAMING_CONVENTION.md").read_text(encoding="utf8")


def _base_con_secretos_fuera():
    from app.core.encryption import encrypt_value
    eng = sa.create_engine("sqlite://")
    with eng.begin() as con:
        con.execute(sa.text(
            "CREATE TABLE integration_credentials (id VARCHAR(36) PRIMARY KEY, organization_id VARCHAR(36), "
            "provider VARCHAR(40) NOT NULL, key VARCHAR(80) NOT NULL, value TEXT, value_encrypted TEXT, "
            "is_secret BOOLEAN NOT NULL DEFAULT 0, updated_at DATETIME, updated_by VARCHAR(36), "
            "conexion_id VARCHAR(36))"))
        con.execute(sa.text("CREATE TABLE ai_providers (id VARCHAR(36) PRIMARY KEY, organization_id VARCHAR(36), "
                            "name VARCHAR(100), api_key VARCHAR(500))"))
        con.execute(sa.text("CREATE TABLE sso_configs (id VARCHAR(36) PRIMARY KEY, organization_id VARCHAR(36), "
                            "oidc_client_secret VARCHAR(500))"))
        con.execute(sa.text("CREATE TABLE webhooks (id VARCHAR(36) PRIMARY KEY, organization_id VARCHAR(36), "
                            "name VARCHAR(255), secret VARCHAR(255))"))
        con.execute(sa.text("CREATE TABLE cmdb_discovery_providers (id VARCHAR(36) PRIMARY KEY, "
                            "organization_id VARCHAR(36), name VARCHAR(100), config_json TEXT)"))
        con.execute(sa.text("CREATE TABLE app_settings (id VARCHAR(36) PRIMARY KEY, organization_id VARCHAR(36), "
                            "key VARCHAR(100) NOT NULL, value TEXT, description VARCHAR(255))"))
        filas = [
            ("INSERT INTO ai_providers VALUES ('ia1', 'o1', 'IA', :v)", encrypt_value("sk-ia")),
            ("INSERT INTO sso_configs VALUES ('sso1', 'o1', :v)", encrypt_value("oidc-secreto")),
            ("INSERT INTO webhooks VALUES ('wh1', 'o1', 'W', :v)", "en-claro-de-la-semilla"),
            ("INSERT INTO cmdb_discovery_providers VALUES ('cd1', 'o1', 'AWS', :v)",
             encrypt_value(json.dumps({"aws_secret_access_key": "aws-s"}))),
            ("INSERT INTO app_settings VALUES ('s1', 'o1', 'bi.phase2.connector_configs', :v, NULL)",
             json.dumps({"hubspot": {"access_token": encrypt_value("pat-1"), "entity": "contacts"},
                         "rest.mi-fuente": {"nombre": "Mi fuente", "header_value": encrypt_value("hv"),
                                            "endpoint_url": "https://x"}})),
            ("INSERT INTO app_settings VALUES ('s2', 'o1', 'bi.o365.config', :v, NULL)",
             json.dumps({"tenant_id": "t", "client_secret": encrypt_value("o365-s")})),
            ("INSERT INTO app_settings VALUES ('s3', 'o1', 'reuniones.config', :v, NULL)",
             json.dumps({"bots": {"api_key": encrypt_value("recall-k"), "region": "eu-central-1"},
                         "teams": {"client_state": encrypt_value("estado")}})),
            ("INSERT INTO app_settings VALUES ('s4', 'o1', 'esign.docusign_secret_key', :v, NULL)",
             encrypt_value("ds-secreto")),
            ("INSERT INTO app_settings VALUES ('s5', NULL, 'esign.docusign_access_token', :v, NULL)",
             encrypt_value("tok-global")),
            ("INSERT INTO app_settings VALUES ('s6', 'o1', 'jira_webhook_secret', :v, NULL)", encrypt_value("jw")),
            ("INSERT INTO app_settings VALUES ('s7', 'o1', 'SLACK_BOT_TOKEN', :v, NULL)", "xoxb-del-ajuste"),
            ("INSERT INTO app_settings VALUES ('s8', NULL, 'TWILIO_AUTH_TOKEN', :v, NULL)", "tw-global-sin-lector"),
            ("INSERT INTO app_settings VALUES ('s9', 'o1', 'esign.docusign_account_id', :v, NULL)", "cuenta-1"),
            # La credencial de Slack ya existía con OTRO valor: manda (se leía primero).
            ("INSERT INTO integration_credentials (id, organization_id, provider, key, value_encrypted, is_secret) "
             "VALUES ('c1', 'o1', 'slack', 'bot_token', :v, 1)", encrypt_value("xoxb-de-la-credencial")),
        ]
        for sql, valor in filas:
            con.execute(sa.text(sql), {"v": valor})
    return eng


def _claro(valor):
    from app.core.encryption import decrypt_value
    return decrypt_value(valor) if valor else None


def test_la_migracion_mueve_comprueba_borra_y_deshace(monkeypatch):
    m = _modulo()
    eng = _base_con_secretos_fuera()
    for _ in range(2):   # idempotente
        with eng.begin() as con:
            _aplicar(con, m.upgrade)
    with eng.connect() as con:
        cred = {(r.provider, r.key, r.organization_id, r.conexion_id): (r.value, r.value_encrypted)
                for r in con.execute(sa.text("SELECT * FROM integration_credentials"))}
        ajustes = {r.key: r.value for r in con.execute(sa.text("SELECT key, value FROM app_settings"))}
        for tabla, col in (("ai_providers", "api_key"), ("sso_configs", "oidc_client_secret"),
                           ("webhooks", "secret"), ("cmdb_discovery_providers", "config_json")):
            assert col not in {c["name"] for c in sa.inspect(con).get_columns(tabla)}, tabla

    def secreto(prov, clave, org=None, conexion=None):
        return _claro(cred[(prov, clave, org, conexion)][1])

    assert secreto("conexion.ia", "api_key", "o1", "ia1") == "sk-ia"
    assert secreto("conexion.sso", "oidc_client_secret", "o1", "sso1") == "oidc-secreto"
    assert secreto("conexion.webhook", "secret", "o1", "wh1") == "en-claro-de-la-semilla"
    assert json.loads(secreto("conexion.cmdb_discovery", "config", "o1", "cd1")) == {"aws_secret_access_key": "aws-s"}
    assert secreto("ajuste.bi_etl", "hubspot.access_token", "o1", "s1") == "pat-1"
    assert secreto("ajuste.bi_etl", "rest.mi-fuente.header_value", "o1", "s1") == "hv"
    assert secreto("ajuste.bi_o365", "client_secret", "o1", "s2") == "o365-s"
    assert secreto("ajuste.reuniones", "bots.api_key", "o1", "s3") == "recall-k"
    assert secreto("ajuste.reuniones", "teams.client_state", "o1", "s3") == "estado"
    assert secreto("docusign", "secret_key", "o1") == "ds-secreto"
    assert secreto("interno.docusign", "access_token") == "tok-global"
    assert secreto("interno.jira", "webhook_secret", "o1") == "jw"
    # Conflicto: la credencial se queda; el ajuste, conservado aparte (nada se pierde).
    assert secreto("slack", "bot_token", "o1") == "xoxb-de-la-credencial"
    assert secreto("interno.heredado", "app_settings:SLACK_BOT_TOKEN", "o1") == "xoxb-del-ajuste"
    # El global sin lector no se activa: se conserva inerte.
    assert ("twilio", "auth_token", None, None) not in cred
    assert secreto("interno.heredado", "app_settings:TWILIO_AUTH_TOKEN") == "tw-global-sin-lector"
    # Los JSON se quedan sin secretos; lo no secreto sigue; los ajustes sueltos ya no están.
    etl = json.loads(ajustes["bi.phase2.connector_configs"])
    assert etl["hubspot"] == {"entity": "contacts"} and "header_value" not in etl["rest.mi-fuente"]
    assert "client_secret" not in json.loads(ajustes["bi.o365.config"])
    assert "api_key" not in json.loads(ajustes["reuniones.config"])["bots"]
    for k in ("esign.docusign_secret_key", "esign.docusign_access_token", "jira_webhook_secret",
              "SLACK_BOT_TOKEN", "TWILIO_AUTH_TOKEN"):
        assert k not in ajustes, k
    assert ajustes["esign.docusign_account_id"] == "cuenta-1"   # no es secreto: se queda

    # Deshacer real.
    with eng.begin() as con:
        _aplicar(con, m.downgrade)
    with eng.connect() as con:
        ia = con.execute(sa.text("SELECT api_key FROM ai_providers WHERE id = 'ia1'")).scalar()
        wh = con.execute(sa.text("SELECT secret FROM webhooks WHERE id = 'wh1'")).scalar()
        cd = con.execute(sa.text("SELECT config_json FROM cmdb_discovery_providers WHERE id = 'cd1'")).scalar()
        ajustes = {(r.organization_id, r.key): r.value for r in con.execute(sa.text("SELECT * FROM app_settings"))}
        cred = {(r.provider, r.key) for r in con.execute(sa.text("SELECT provider, key FROM integration_credentials"))}
    assert _claro(ia) == "sk-ia" and _claro(wh) == "en-claro-de-la-semilla"
    assert json.loads(_claro(cd)) == {"aws_secret_access_key": "aws-s"}
    assert _claro(json.loads(ajustes[("o1", "bi.phase2.connector_configs")])["hubspot"]["access_token"]) == "pat-1"
    assert _claro(ajustes[("o1", "esign.docusign_secret_key")]) == "ds-secreto"
    assert _claro(ajustes[(None, "esign.docusign_access_token")]) == "tok-global"
    assert ajustes[("o1", "SLACK_BOT_TOKEN")] == "xoxb-del-ajuste"          # como estaba: en claro
    assert ajustes[(None, "TWILIO_AUTH_TOKEN")] == "tw-global-sin-lector"
    assert cred == {("slack", "bot_token")}                                  # la que ya había, intacta


def test_si_no_cuadra_no_borra_nada(monkeypatch):
    m = _modulo()
    eng = _base_con_secretos_fuera()
    monkeypatch.setattr(m, "_valor_de", lambda fila: "otra-cosa")
    import pytest
    with pytest.raises(m.MigracionNoCuadra):
        with eng.begin() as con:
            _aplicar(con, m.upgrade)
    with eng.connect() as con:
        assert "api_key" in {c["name"] for c in sa.inspect(con).get_columns("ai_providers")}
        assert con.execute(sa.text("SELECT COUNT(*) FROM app_settings")).scalar() == 9


# ── Lectura y escritura por el almacén común ─────────────────────────────────

def _secreto_guardado(db, proveedor, conexion_id, clave):
    from app.services import integration_credentials_service as cred
    return cred.secreto_de_conexion(db, proveedor, conexion_id, clave)


def test_ia_la_clave_va_al_almacen_y_el_modelo_la_lee_cifrada(db):
    from app.core.encryption import decrypt_value
    from app.services.ai_provider_service.gestion import create_provider, update_provider
    p = create_provider(db, organization_id="1", created_by="admin-test-id", is_superadmin=False,
                        data={"name": "IA", "provider": "anthropic", "api_key": "sk-uno"})
    assert _secreto_guardado(db, "conexion.ia", p.id, "api_key") == "sk-uno"
    assert decrypt_value(p.api_key) == "sk-uno"
    update_provider(db, p, {"api_key": "sk-dos"}, is_superadmin=False, organization_id="1")
    assert decrypt_value(p.api_key) == "sk-dos"
    update_provider(db, p, {"api_key": ""}, is_superadmin=False, organization_id="1")   # vacío: se queda
    assert decrypt_value(p.api_key) == "sk-dos"


def test_sso_el_secreto_va_al_almacen_y_se_borra_con_el_sso(db):
    from types import SimpleNamespace
    from app.models.user import User
    from app.services.enterprise_service.sso import create_sso_config, delete_sso_config
    usuario = db.get(User, "admin-test-id")
    payload = SimpleNamespace(provider="oidc", model_dump=lambda **k: {
        "provider": "oidc", "oidc_client_id": "cid", "oidc_client_secret": "oidc-s",
        "oidc_discovery_url": "https://login.example.com/.well-known/openid-configuration"})
    hecho = create_sso_config(payload, usuario, db)
    assert hecho["has_oidc_secret"] is True
    assert _secreto_guardado(db, "conexion.sso", hecho["id"], "oidc_client_secret") == "oidc-s"
    delete_sso_config(hecho["id"], db, usuario)
    assert _secreto_guardado(db, "conexion.sso", hecho["id"], "oidc_client_secret") is None


def test_webhook_saliente_el_secreto_va_al_almacen_y_se_borra_con_el(db):
    from types import SimpleNamespace
    from app.models.user import User
    from app.services.enterprise_service.webhooks import create_webhook, delete_webhook
    usuario = db.get(User, "admin-test-id")
    payload = SimpleNamespace(name="W", url="https://example.com/h", secret="firma-1", events=["task.created"],
                              project_id=None)
    hecho = create_webhook(payload, usuario, db)
    assert hecho["has_secret"] is True
    assert _secreto_guardado(db, "conexion.webhook", hecho["id"], "secret") == "firma-1"
    delete_webhook(hecho["id"], usuario, db)
    assert _secreto_guardado(db, "conexion.webhook", hecho["id"], "secret") is None


def test_borrar_la_fila_borra_sus_secretos_aunque_nadie_lo_pida(db):
    """La red de `app/db/secretos_de_conexiones.py`: borrado físico (también en cascada) por el ORM."""
    from app.models.ai_providers import AIProvider, AIProviderType
    from app.services import integration_credentials_service as cred
    p = AIProvider(name="IA", provider=AIProviderType.anthropic, organization_id="1")
    db.add(p)
    db.flush()
    cred.guardar_secreto_de_conexion(db, proveedor=cred.CONEXION_IA, conexion_id=p.id, clave="api_key",
                                     valor="sk", organization_id="1")
    db.commit()
    ident = p.id
    db.delete(p)
    db.commit()
    assert _secreto_guardado(db, "conexion.ia", ident, "api_key") is None


def test_discovery_la_configuracion_va_al_almacen(db):
    from types import SimpleNamespace
    from app.services.cmdb.discovery import crear_proveedor
    from app.services.cmdb.parser import load_config
    usuario = SimpleNamespace(id="admin-test-id", organization_id="1")
    p = crear_proveedor(db, usuario, {"name": "AWS", "provider_type": "aws",
                                      "config": {"aws_secret_access_key": "aws-s", "region": "eu-west-1"}})
    db.commit()
    assert load_config(p) == {"aws_secret_access_key": "aws-s", "region": "eu-west-1"}
    assert p.config_json.startswith(("v2:", "kmsv1:"))


def test_reuniones_los_secretos_no_van_en_el_json(db):
    from app.models.settings import AppSetting
    from app.models.user import User
    from app.services.reuniones import config
    admin = db.get(User, "admin-test-id")
    r = config.guardar(db, "1", {"bots": {"enabled": True, "api_key": "recall-secreto"},
                                 "teams": {"enabled": True}}, admin)
    db.commit()
    crudo = db.query(AppSetting).filter_by(key=config.CLAVE, organization_id="1").one().value
    assert "recall-secreto" not in crudo and "api_key" not in json.loads(crudo).get("bots", {})
    assert r["bots"]["api_key_set"] is True and r["teams"]["client_state_set"] is True
    assert config.secreto(db, "1", "bots", "api_key") == "recall-secreto"


def test_jira_el_secreto_del_webhook_va_al_almacen(db):
    from app.models.settings import AppSetting, IntegrationCredential
    from app.services import jira_service
    secreto = jira_service.generar_secreto_de_webhook(db, "1")
    assert db.query(AppSetting).filter_by(key=jira_service.JIRA_WEBHOOK_SECRET_KEY).count() == 0
    fila = db.query(IntegrationCredential).filter_by(provider="interno.jira", key="webhook_secret",
                                                     organization_id="1").one()
    assert secreto not in fila.value_encrypted
    assert jira_service.organizacion_del_webhook(db, b"{}", secreto, None) == "1"


def test_un_secreto_no_se_guarda_como_ajuste_general(client, admin_token):
    r = client.patch("/api/v1/settings/general/SLACK_WEBHOOK_URL", headers=auth(admin_token),
                     json={"value": "https://hooks.slack.com/services/x"})
    assert r.status_code == 422 and r.json()["code"] == "ajuste_secreto_en_credenciales"


def test_la_rotacion_solo_recorre_el_almacen_para_las_integraciones():
    from app.services.key_management import _secretos_a_recifrar
    modelos = {s.modelo.__name__ for s in _secretos_a_recifrar()}
    assert not modelos & {"AIProvider", "SSOConfig", "Webhook", "CMDBDiscoveryProvider", "AppSetting"}
    assert "IntegrationCredential" in modelos


def test_los_atributos_de_secreto_ya_no_son_columnas():
    from sqlalchemy import inspect
    from app.models.ai_providers import AIProvider
    from app.models.cmdb import CMDBDiscoveryProvider
    from app.models.enterprise import SSOConfig, Webhook
    for modelo, campo in ((AIProvider, "api_key"), (SSOConfig, "oidc_client_secret"), (Webhook, "secret"),
                          (CMDBDiscoveryProvider, "config_json")):
        assert campo not in {c.key for c in inspect(modelo).column_attrs}, (modelo.__name__, campo)
