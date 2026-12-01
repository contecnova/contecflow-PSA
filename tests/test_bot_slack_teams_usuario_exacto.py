"""Comandos de Slack y Teams: usuario exacto y en su organizacion.

Auditoria 2026-11: el usuario se buscaba por coincidencia parcial en cualquier
organizacion («ana» casaba con juana@…), sin usuario se creaban tareas y
tickets anonimos, y los codigos de proyecto se buscaban en todas las
organizaciones.
"""
import time

from app.core.config import settings
from app.models.task import Task
from app.services.integrations import find_user_by_slack_name
from tests.test_integrations_inbound_security import _slack_signature

RUTA = "/api/v1/integrations-hub/slack/commands"


def _slack(client, monkeypatch, texto, usuario):
    """`usuario` es el ID de Slack; 23-11-2026 (A-SD7) se resuelve por ID con
    `users.info`, que aqui se sustituye: el ID `admin` es el usuario admin."""
    monkeypatch.setattr(settings, "SLACK_SIGNING_SECRET", "sec-test", raising=False)
    from app.api.v1.endpoints import integrations_hub
    from app.models.user import User
    monkeypatch.setattr(integrations_hub, "_usuario_del_comando_de_slack",
                        lambda db, uid, team: db.query(User).filter(User.username == uid).first())
    from urllib.parse import urlencode
    cuerpo = urlencode({"text": texto, "user_id": usuario, "user_name": "suplantado"}).encode()
    ts = str(int(time.time()))
    return client.post(RUTA, data=cuerpo.decode(), headers={
        "Content-Type": "application/x-www-form-urlencoded", "X-Slack-Request-Timestamp": ts,
        "X-Slack-Signature": _slack_signature("sec-test", cuerpo, ts)})


def test_la_coincidencia_parcial_ya_no_vale(db, seed_multitenant):
    # outsider@example.com es de otra organizacion; «out» y «side» no son nadie.
    # 29-11-2026 (revisión multitenant): con varias organizaciones, el bot solo
    # identifica dentro de la vinculada a su workspace/tenant.
    from app.models.settings import AppSetting
    db.add_all([AppSetting(organization_id="org-b-test", key="SLACK_TEAM_ID", value="T-B"),
                AppSetting(organization_id="org-b-test", key="TEAMS_TENANT_ID", value="TEN-B")])
    db.commit()
    assert find_user_by_slack_name(db, "out", "T-B") is None
    assert find_user_by_slack_name(db, "outsider", "T-B").id == "outsider-test-id"
    # 29-11-2026 (multitenant §6.2): Teams ya no identifica por nombre (ni siquiera
    # exacto, dentro del tenant): solo por el vínculo aadObjectId. Ver
    # tests/test_multitenant_abiertos_2026_11_29.py.
    import app.services.integrations as _integraciones
    assert not hasattr(_integraciones, "find_user_by_teams_name")


def test_sin_usuario_no_se_crea_nada(client, monkeypatch, db):
    r = _slack(client, monkeypatch, "tarea Algo anonimo", "nadie-conocido")
    assert r.status_code == 200 and "No encuentro" in r.json()["text"]
    assert db.query(Task).filter(Task.title.like("%anonimo%")).count() == 0


def test_el_comando_corre_en_la_organizacion_del_usuario(client, monkeypatch, db, seed_multitenant):
    from app.models.project import Project
    codigo_a = db.query(Project).filter(Project.id == "project-a-test").one().code
    codigo_b = db.query(Project).filter(Project.id == "project-b-test").one().code
    # El admin es de la organizacion A: ve su proyecto y no el de la B.
    # 01-12-2026: la respuesta sale del catálogo (`int.externa.slack_sin_codigo`); antes «No encontré ningún elemento…».
    assert "No encuentro nada con el código" not in _slack(client, monkeypatch, f"estado {codigo_a}", "admin").json()["text"]
    assert "No encuentro nada con el código" in _slack(client, monkeypatch, f"estado {codigo_b}", "admin").json()["text"]
