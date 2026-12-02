"""Duplicados dudosos y restos (30-11-2026, docs/propuestas/DUPLICADOS.md D-04, D-16, D-28, D-30, D-31).

Escritos en la ronda, SIN ejecutar: se ejecutan en la prueba general final.

- D-04 residual (decidido): los festivos de la empresa (`holidays` de toda ella) cuentan como no
  laborables en el SLA por defecto; un calendario SLA puede no contarlos.
- D-16 residual: el token y el webhook de Slack/Teams son SOLO la credencial de la empresa.
- D-28: los avisos de un panel de BI van a la bandeja común (`notifications`).
- D-30: un solo destino y unas solas cabeceras por proveedor de IA (`clientes`).
- D-31: una sola similitud coseno y un solo respaldo de trigramas (`conocimiento.vectores`).
- La migración 232: mismos ids, comprobación fila a fila, borra el origen solo si cuadra, se deshace.
"""
from __future__ import annotations

import importlib.util
import re
from datetime import date, datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest
import sqlalchemy as sa

REPO = Path(__file__).resolve().parents[1]
ORG = "1"
ADMIN = "admin-test-id"


def _m232():
    ruta = REPO / "alembic" / "versions" / "232_duplicados_dudosos.py"
    spec = importlib.util.spec_from_file_location("m232", ruta)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ═══ D-04 residual: festivos de la empresa en el SLA ═════════════════════════

def _calendario(db, cuenta: bool, nombre: str):
    from app.models.cmdb import SLACalendar
    cal = SLACalendar(organization_id=ORG, name=nombre, timezone="Europe/Madrid", work_start="09:00",
                      work_end="18:00", work_days="1,2,3,4,5", cuenta_festivos_empresa=cuenta)
    db.add(cal)
    db.commit()
    return cal


def _politica(cal_id):
    return SimpleNamespace(id="pol-d04", organization_id=ORG, business_hours_only=True, timezone="Europe/Madrid",
                           calendar_id=cal_id, business_start=9, business_end=18, business_days="1,2,3,4,5")


def _festivos_de_ajustes(db):
    from app.models.settings import Holiday
    from tests.conftest import organizaciones
    organizaciones(db, "otra-empresa")
    # Lunes 7-12-2026: festivo de toda la empresa. Martes 8: solo de una sede. Miércoles 9: con destino.
    db.add_all([
        Holiday(organization_id=ORG, name="Festivo empresa", date=date(2026, 12, 7)),
        Holiday(organization_id=ORG, name="Festivo de sede", date=date(2026, 12, 8), office_id=None,
                applies_to="Madrid"),
        Holiday(organization_id="otra-empresa", name="De otra empresa", date=date(2026, 12, 10)),
    ])
    db.commit()


def test_festivos_de_empresa_solo_los_de_toda_la_empresa_y_de_la_suya(db):
    from app.services.sla_service import festivos_de_empresa
    _festivos_de_ajustes(db)
    fest = festivos_de_empresa(db, ORG)
    assert date(2026, 12, 7) in fest
    assert date(2026, 12, 8) not in fest      # con destino (`applies_to`): no es de toda la empresa
    assert date(2026, 12, 10) not in fest     # de otra empresa: nunca
    assert festivos_de_empresa(db, None) == frozenset()


def test_por_defecto_el_sla_salta_el_festivo_de_la_empresa(db):
    from app.services.sla_service import calendario_sla, sumar_horas_sla
    _festivos_de_ajustes(db)
    cal = _calendario(db, True, "Con festivos de empresa")
    c = calendario_sla(db, _politica(cal.id), ORG)
    assert date(2026, 12, 7) in c.festivos
    # Viernes 4-12 a las 17:00 (Madrid, UTC+1) + 2 h: 1 h el viernes, el lunes 7 es festivo → martes 10:00.
    fin = sumar_horas_sla(datetime(2026, 12, 4, 16, 0, tzinfo=timezone.utc), 2, c)
    assert fin == datetime(2026, 12, 8, 9, 0, tzinfo=timezone.utc)


def test_un_calendario_puede_no_contar_los_festivos_de_la_empresa(db):
    from app.services.sla_service import calendario_sla, sumar_horas_sla
    _festivos_de_ajustes(db)
    cal = _calendario(db, False, "Sin festivos de empresa")
    c = calendario_sla(db, _politica(cal.id), ORG)
    assert date(2026, 12, 7) not in c.festivos
    fin = sumar_horas_sla(datetime(2026, 12, 4, 16, 0, tzinfo=timezone.utc), 2, c)
    assert fin == datetime(2026, 12, 7, 9, 0, tzinfo=timezone.utc)   # el lunes 10:00 Madrid


def test_sin_calendario_de_servicio_los_festivos_de_empresa_cuentan(db):
    from app.services.sla_service import calendario_sla
    _festivos_de_ajustes(db)
    c = calendario_sla(db, _politica(None), ORG)
    assert date(2026, 12, 7) in c.festivos


def test_la_comprobacion_de_dia_de_la_pantalla_usa_el_mismo_criterio(db):
    from app.services.cmdb_service import check_is_business_day
    _festivos_de_ajustes(db)
    con = _calendario(db, True, "Comprobar con")
    sin = _calendario(db, False, "Comprobar sin")
    r = check_is_business_day(con.id, "2026-12-07", db)
    assert (r["is_business_day"], r["is_holiday"], r["company_holiday"]) == (False, True, True)
    assert check_is_business_day(sin.id, "2026-12-07", db)["is_business_day"] is True


def test_ESTRUCTURAL_la_opcion_viaja_en_la_api_y_la_pantalla():
    from app.api.v1.endpoints.cmdb import SLACalendarIn
    assert SLACalendarIn.model_fields["cuenta_festivos_empresa"].default is True
    pagina = (REPO / "frontend" / "src" / "pages" / "SLACalendarsPage.tsx").read_text(encoding="utf-8")
    assert "cuenta_festivos_empresa" in pagina
    for idioma in ("es", "en", "zh"):
        textos = (REPO / "frontend" / "src" / "i18n" / "langs" / f"{idioma}.mjs").read_text(encoding="utf-8")
        assert "cuenta_festivos_empresa_hint:" in textos, idioma


# ═══ D-16 residual: Slack, una sola fuente de secretos ═══════════════════════

def test_ESTRUCTURAL_slack_configs_sin_columnas_de_secretos():
    from app.models.mfa import SlackConfig
    assert not {"bot_token", "webhook_url"} & set(SlackConfig.__table__.c.keys())


def test_el_formulario_de_slack_guarda_en_la_credencial_y_el_envio_la_lee(db, monkeypatch):
    from app.models.mfa import SlackConfig
    from app.models.settings import IntegrationCredential
    from app.services import entrega_saliente
    from app.services.integrations import send_slack_with_config
    from app.services.slack_service import create_or_update_slack_config, secreto_de

    r = create_or_update_slack_config({"platform": "slack", "webhook_url": "https://hooks.slack.com/services/X",
                                       "bot_token": ""}, db, organization_id=ORG, actor_id=ADMIN)
    cfg = db.query(SlackConfig).filter(SlackConfig.id == r["id"]).one()
    fila = db.query(IntegrationCredential).filter_by(provider="slack", key="webhook_url", organization_id=ORG).one()
    assert fila.is_secret and fila.value_encrypted and not fila.value
    assert secreto_de(db, cfg, "webhook_url") == "https://hooks.slack.com/services/X"

    enviados = []
    monkeypatch.setattr(entrega_saliente, "enviar_a_webhook",
                        lambda url, body, **k: enviados.append(url) or SimpleNamespace(ok=True, error=None, datos={}))
    assert send_slack_with_config(cfg, "hola") == (True, None)
    assert enviados == ["https://hooks.slack.com/services/X"]


def test_teams_lee_el_webhook_de_microsoft(db):
    from app.models.mfa import SlackConfig
    from app.services.slack_service import create_or_update_slack_config, secreto_de
    r = create_or_update_slack_config({"platform": "teams", "webhook_url": "https://example.webhook.office.com/x"},
                                      db, organization_id=ORG)
    cfg = db.query(SlackConfig).filter(SlackConfig.id == r["id"]).one()
    assert secreto_de(db, cfg, "webhook_url") == "https://example.webhook.office.com/x"
    assert secreto_de(db, cfg, "bot_token") is None


# ═══ D-28: avisos de paneles en la bandeja común ═════════════════════════════

def test_compartir_un_panel_avisa_en_la_bandeja_comun_y_en_el_panel(db):
    from app.models.enterprise import Notification
    from app.services.bi_collaboration_service import _emit_dashboard_notification, list_notifications
    from app.services.bi_collaboration_service import mark_notification_read
    _emit_dashboard_notification(db, organization_id=ORG, dashboard_key="ventas-2026", event_type="share_updated",
                                 payload={"permission": "view"}, recipient_user_id=ADMIN)
    # Sin destinatario no se escribe nada (antes se guardaba y nadie lo veía).
    _emit_dashboard_notification(db, organization_id=ORG, dashboard_key="ventas-2026", event_type="version_created",
                                 payload={})
    db.commit()
    filas = db.query(Notification).filter(Notification.resource.like("bi_dashboard.%")).all()
    assert len(filas) == 1 and filas[0].user_id == ADMIN and filas[0].resource_id == "ventas-2026"
    items = list_notifications(db, organization_id=ORG, recipient_user_id=ADMIN, dashboard_key="ventas-2026")
    assert [(i["event_type"], i["dashboard_key"], i["is_read"]) for i in items] == [("share_updated", "ventas-2026", False)]
    hecho = mark_notification_read(db, organization_id=ORG, notification_id=items[0]["id"], recipient_user_id=ADMIN)
    assert hecho["is_read"] is True and hecho["read_at"]
    # Nadie más lo ve ni lo marca.
    assert list_notifications(db, organization_id=ORG, recipient_user_id="otro", only_unread=False) == []


def test_ESTRUCTURAL_dashboard_notifications_fuera_de_los_modelos():
    import app.models  # noqa: F401
    from app.db.base import Base
    assert "dashboard_notifications" not in Base.metadata.tables
    assert Base.metadata.tables["notifications"].c["resource_id"].type.length == 120


# ═══ D-30: transporte de IA único ════════════════════════════════════════════

def test_ESTRUCTURAL_ai_tools_sin_urls_ni_cabeceras_propias():
    fuente = (REPO / "app" / "services" / "ai_tools.py").read_text(encoding="utf-8")
    for prohibido in ("anthropic-version", "ANTHROPIC_API_URL", "GEMINI_API_URL", "x-goog-api-key",
                      "Authorization", "import httpx", "chat/completions"):
        assert prohibido not in fuente, prohibido
    assert "cabeceras_de" in fuente and "destino_de" in fuente and "post_json" in fuente


def test_destino_y_cabeceras_por_familia():
    from app.services.ai_provider_service.clientes import VERSION_API_ANTHROPIC, cabeceras_de, destino_de
    assert cabeceras_de("anthropic", "k")["anthropic-version"] == VERSION_API_ANTHROPIC
    assert cabeceras_de("gemini", "k") == {"x-goog-api-key": "k", "Content-Type": "application/json"}
    assert cabeceras_de("openai", "k")["Authorization"] == "Bearer k"
    assert destino_de("openai", base_url="https://x.test/v1/") == "https://x.test/v1/chat/completions"
    assert destino_de("openai", base_url="https://x.test/v1/chat/completions") == "https://x.test/v1/chat/completions"
    assert destino_de("gemini", modelo="m").endswith("/models/m:generateContent")


def test_ESTRUCTURAL_nadie_mas_escribe_la_version_de_anthropic():
    raiz = REPO / "app"
    fuera = [f.relative_to(raiz).as_posix() for f in raiz.rglob("*.py")
             if "anthropic-version" in f.read_text(encoding="utf-8")
             and f.relative_to(raiz).as_posix() != "services/ai_provider_service/clientes.py"]
    assert fuera == []


# ═══ D-31: una similitud coseno ══════════════════════════════════════════════

def test_ESTRUCTURAL_un_solo_coseno_en_la_app():
    raiz = REPO / "app"
    patron = re.compile(r"\bdot\s*/\s*\(")
    propios = [f.relative_to(raiz).as_posix() for f in raiz.rglob("*.py")
               if patron.search(f.read_text(encoding="utf-8"))]
    assert propios == ["services/conocimiento/vectores.py"], propios


def test_los_cosenos_antiguos_delegan_y_dan_lo_mismo():
    from app.services.conocimiento.vectores import coseno, trigramas
    from app.services.semantic_classifier import _cosine
    from app.services.service_desk.incident_intelligence_service import _cosine_similarity
    a, b = [1.0, 2.0, 3.0], [2.0, 1.0, 0.5]
    assert _cosine(a, b) == coseno(a, b) == _cosine_similarity(a, b)
    assert _cosine([], b) == 0.0 and _cosine_similarity([1.0], b) == 0.0
    v = trigramas("impresora atascada")
    assert len(v) == 256 and abs(sum(v) - 1.0) < 1e-9
    assert trigramas("impresora atascada") == v          # determinista entre procesos (hash fijo)


# ═══ Migración 232 ═══════════════════════════════════════════════════════════

def test_ESTRUCTURAL_232_es_autonoma_y_sigue_a_la_cabeza():
    fuente = (REPO / "alembic" / "versions" / "232_duplicados_dudosos.py").read_text(encoding="utf-8")
    assert "app.services" not in fuente.replace("`app.services`", "")
    m = _m232()
    assert m.revision == "232_duplicados_dudosos"


def _base_232(tmp_path):
    """Una base SQLite mínima con las tablas de origen, como antes de la 232."""
    motor = sa.create_engine(f"sqlite:///{tmp_path / 'm232.db'}")
    with motor.begin() as c:
        x = lambda s, **p: c.execute(sa.text(s), p)  # noqa: E731
        x("CREATE TABLE organizations (id VARCHAR(36) PRIMARY KEY)")
        x("CREATE TABLE users (id VARCHAR(36) PRIMARY KEY, organization_id VARCHAR(36))")
        x("CREATE TABLE sla_calendars (id VARCHAR(36) PRIMARY KEY, organization_id VARCHAR(36), name VARCHAR(100))")
        x("CREATE TABLE notifications (id VARCHAR(36) PRIMARY KEY, organization_id VARCHAR(36), user_id VARCHAR(36), "
          "type VARCHAR(40), title VARCHAR(255), body VARCHAR(1000), icon VARCHAR(10), color VARCHAR(20), "
          "resource VARCHAR(100), resource_id VARCHAR(36), action_url VARCHAR(500), is_active BOOLEAN, "
          "is_read BOOLEAN, read_at DATETIME, created_at DATETIME)")
        x("CREATE TABLE dashboard_notifications (id VARCHAR(36) PRIMARY KEY, organization_id VARCHAR(36), "
          "dashboard_key VARCHAR(120), event_type VARCHAR(50), recipient_user_id VARCHAR(36), payload_json TEXT, "
          "is_read BOOLEAN, read_at DATETIME, created_at DATETIME)")
        x("CREATE TABLE integration_credentials (id VARCHAR(36) PRIMARY KEY, organization_id VARCHAR(36), "
          "provider VARCHAR(40), key VARCHAR(80), value TEXT, value_encrypted TEXT, is_secret BOOLEAN, "
          "updated_at DATETIME, updated_by VARCHAR(36))")
        x("CREATE TABLE slack_configs (id VARCHAR(36) PRIMARY KEY, organization_id VARCHAR(36), platform VARCHAR(10), "
          "bot_token TEXT, webhook_url TEXT, default_channel VARCHAR(100))")
        x("INSERT INTO organizations VALUES ('o1')")
        x("INSERT INTO users VALUES ('u1', 'o1')")
        x("INSERT INTO sla_calendars VALUES ('c1', 'o1', 'Cal')")
        x("INSERT INTO dashboard_notifications VALUES ('dn1', 'o1', 'ventas', 'share_updated', 'u1', '{}', 1, NULL, "
          "'2026-11-30 10:00:00')")
        x("INSERT INTO slack_configs VALUES ('s1', 'o1', 'slack', NULL, 'https://hooks.slack.com/services/A', '#a')")
    return motor


def _correr(motor, funcion):
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    m = _m232()
    with motor.begin() as c:
        ctx = MigrationContext.configure(c)
        with Operations.context(ctx):
            getattr(m, funcion)()


def test_232_sube_y_baja_sin_perder_nada(tmp_path):
    from app.core.encryption import decrypt_value
    motor = _base_232(tmp_path)
    _correr(motor, "upgrade")
    with motor.connect() as c:
        q = lambda s: list(c.execute(sa.text(s)).mappings())  # noqa: E731
        insp = sa.inspect(c)
        assert "cuenta_festivos_empresa" in {x["name"] for x in insp.get_columns("sla_calendars")}
        assert "dashboard_notifications" not in insp.get_table_names()      # quedó vacía: se borra
        n = q("SELECT * FROM notifications WHERE id = 'dn1'")[0]
        assert (n["user_id"], n["resource"], n["resource_id"], bool(n["is_read"])) == \
            ("u1", "bi_dashboard.share_updated", "ventas", True)
        assert not {"bot_token", "webhook_url"} & {x["name"] for x in insp.get_columns("slack_configs")}
        cred = q("SELECT * FROM integration_credentials WHERE provider = 'slack' AND key = 'webhook_url'")[0]
        assert decrypt_value(cred["value_encrypted"]) == "https://hooks.slack.com/services/A"
        assert cred["updated_by"] == "migracion_232"
    _correr(motor, "downgrade")
    with motor.connect() as c:
        q = lambda s: list(c.execute(sa.text(s)).mappings())  # noqa: E731
        assert q("SELECT recipient_user_id, dashboard_key, event_type FROM dashboard_notifications")[0] == \
            {"recipient_user_id": "u1", "dashboard_key": "ventas", "event_type": "share_updated"}
        assert q("SELECT COUNT(*) AS n FROM notifications")[0]["n"] == 0
        assert q("SELECT webhook_url FROM slack_configs WHERE id = 's1'")[0]["webhook_url"] == \
            "https://hooks.slack.com/services/A"
        assert q("SELECT COUNT(*) AS n FROM integration_credentials")[0]["n"] == 0
        assert "cuenta_festivos_empresa" not in {x["name"] for x in sa.inspect(c).get_columns("sla_calendars")}


def test_232_con_conflicto_de_secretos_no_borra_las_columnas(tmp_path):
    from app.core.encryption import encrypt_value
    motor = _base_232(tmp_path)
    with motor.begin() as c:
        c.execute(sa.text("INSERT INTO integration_credentials (id, organization_id, provider, key, value_encrypted, "
                          "is_secret) VALUES ('ic1', 'o1', 'slack', 'webhook_url', :v, 1)"),
                  {"v": encrypt_value("https://hooks.slack.com/services/OTRA")})
        c.execute(sa.text("INSERT INTO dashboard_notifications VALUES ('dn2', 'o1', 'ventas', 'version_created', "
                          "NULL, '{}', 0, NULL, '2026-11-30 10:00:00')"))
    _correr(motor, "upgrade")
    with motor.connect() as c:
        insp = sa.inspect(c)
        assert "webhook_url" in {x["name"] for x in insp.get_columns("slack_configs")}   # conflicto: se conserva
        # El aviso sin destinatario no cabe en la bandeja: la tabla se queda con él.
        assert "dashboard_notifications" in insp.get_table_names()
        assert [r[0] for r in c.execute(sa.text("SELECT id FROM dashboard_notifications"))] == ["dn2"]
