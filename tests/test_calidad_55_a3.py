"""PENDIENTE 55 [A3] (09-12-2026): calidad, funcionalidad y código muerto.

- Correo sin SMTP: el registro dice «simulado», no «enviado».
- Métricas y KPI: un fallo de la consulta ya no se disfraza de «sin datos» (503 con código / `meta.error`).
- `rules_json` del diseñador de flujos retirado (migración 306, ida y vuelta).
"""
import os
from datetime import date
from types import SimpleNamespace

import pytest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


# ── Correo simulado ───────────────────────────────────────────────────────────

def test_sin_smtp_el_correo_queda_como_simulado_y_no_como_enviado(db, monkeypatch):
    from app.core.config import settings
    from app.models.cab import EmailLog
    from app.services.cab_service import correo

    monkeypatch.setattr(settings, "SMTP_HOST", "", raising=False)
    monkeypatch.setattr(settings, "SMTP_USER", "", raising=False)
    payload = SimpleNamespace(to=["a@example.com", "b@example.com"], cc=None, subject="Hola", body_html="<p>x</p>",
                              template_id=None, variables={}, source="prueba", source_id="s-1")
    r = correo.send_email_action(payload, db)
    assert r["sent"] is False and r["simulated"] is True and r["status"] == "simulated"
    filas = db.query(EmailLog).filter(EmailLog.source_id == "s-1").all()
    assert len(filas) == 2
    assert {f.status for f in filas} == {"simulated"}
    assert all(f.sent_at is None for f in filas)


def test_con_smtp_el_estado_es_el_del_envio(monkeypatch):
    from app.core.config import settings
    from app.services import notification_service
    from app.services.cab_service import correo

    monkeypatch.setattr(settings, "SMTP_HOST", "smtp.example.com", raising=False)
    monkeypatch.setattr(settings, "SMTP_USER", "u", raising=False)
    monkeypatch.setattr(notification_service, "enviar_correo",
                        lambda *a, **k: notification_service.ResultadoEnvio(False, error="caído"))
    assert correo.send_email_smtp(["a@example.com"], "s", "<p/>") == "failed"
    monkeypatch.setattr(notification_service, "enviar_correo",
                        lambda *a, **k: notification_service.ResultadoEnvio(True, message_id="<m>"))
    assert correo.send_email_smtp(["a@example.com"], "s", "<p/>") == "sent"


# ── Métricas y KPI: error ≠ vacío ─────────────────────────────────────────────

def test_una_metrica_que_falla_lanza_503_y_no_devuelve_lista_vacia(db, monkeypatch):
    from app.core.errores import ErrorDeDominio
    from app.services.metrics import METRICS_REGISTRY
    import app.models.sprints as sprints

    class Rota:
        def __getattr__(self, _):
            raise RuntimeError("tabla rota")
    monkeypatch.setattr(sprints, "Sprint", Rota())
    with pytest.raises(ErrorDeDominio) as e:
        METRICS_REGISTRY["sprint_velocity_trend"](db, date(2026, 1, 1), date(2026, 12, 31), 10)
    assert e.value.status_code == 503 and e.value.code == "informe_bi_sin_datos"


def test_una_metrica_sin_datos_sigue_devolviendo_lista_vacia(db):
    from app.services.metrics import METRICS_REGISTRY
    filas, meta = METRICS_REGISTRY["sprint_velocity_trend"](db, date(2026, 1, 1), date(2026, 12, 31), 10)
    assert filas == [] and "y_label" not in meta   # el rótulo del eje sale del catálogo, no fijo en castellano


def test_ninguna_metrica_traga_errores_ni_fija_rotulos():
    """Vigilante: ni `except …: rows = []` ni `"y_label": "..."` en `app/services/metrics`."""
    import re
    carpeta = os.path.join(RAIZ, "app", "services", "metrics")
    malos = []
    for n in sorted(os.listdir(carpeta)):
        if not n.endswith(".py"):
            continue
        texto = open(os.path.join(carpeta, n), encoding="utf-8").read()
        if re.search(r"except[^\n]*:\n(?:[^\n]*warning[^\n]*\n)?\s+(rows = \[\]|return \[\], \{\})", texto):
            malos.append(f"{n}: except que devuelve vacío")
        if '"y_label": "' in texto:
            malos.append(f"{n}: y_label fijo")
    assert malos == []


def test_kpi_que_falla_lanza_503(monkeypatch):
    from app.core.errores import ErrorDeDominio
    from app.services.olap import query_engine
    import app.db.session as sesion

    def rota():
        raise RuntimeError("sin base")
    monkeypatch.setattr(sesion, "SessionLocal", rota)
    for f in (query_engine.get_kpi_summary, query_engine.get_pipeline_funnel,
              query_engine.get_portfolio_health, query_engine.get_utilization_by_user):
        with pytest.raises(ErrorDeDominio) as e:
            f("org-x")
        assert e.value.status_code == 503, f.__name__


# ── Diseñador de flujos: sin `rules_json` ─────────────────────────────────────

def test_la_version_del_disenador_ya_no_lleva_rules():
    from app.models.workflow_designer import WorkflowBlueprintVersion
    from app.services.service_desk import workflow_designer_service as wds
    assert not hasattr(WorkflowBlueprintVersion, "rules_json")
    assert not hasattr(wds, "compile_rules_from_graph")


def test_migracion_306_sube_y_baja_en_sqlite():
    """Ida y vuelta, idempotente y sin tocar `graph_json` (patrón de las migraciones 284 y siguientes)."""
    import importlib.util

    import sqlalchemy as sa
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    ruta = os.path.join(RAIZ, "alembic", "versions", "306_retirar_rules_json_del_disenador.py")
    spec = importlib.util.spec_from_file_location("m306", ruta)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    assert m.down_revision and m.revision == "306_retirar_rules_json_del_disenador"
    motor = sa.create_engine("sqlite://")
    with motor.begin() as conn:
        md = sa.MetaData()
        sa.Table("sd_workflow_blueprint_versions", md, sa.Column("id", sa.String(36), primary_key=True),
                 sa.Column("graph_json", sa.Text), sa.Column("rules_json", sa.Text))
        md.create_all(conn)
        conn.execute(sa.text("INSERT INTO sd_workflow_blueprint_versions VALUES ('v', '{\"nodes\": []}', '{}')"))
        m.op = Operations(MigrationContext.configure(conn))

        def columnas():
            return {c["name"] for c in sa.inspect(conn).get_columns("sd_workflow_blueprint_versions")}
        m.upgrade()
        m.upgrade()                                                       # idempotente
        assert columnas() == {"id", "graph_json"}
        assert conn.execute(sa.text("SELECT graph_json FROM sd_workflow_blueprint_versions")).scalar() == '{"nodes": []}'
        m.downgrade()
        m.downgrade()                                                     # idempotente
        assert columnas() == {"id", "graph_json", "rules_json"}


# ── CSV regional ──────────────────────────────────────────────────────────────

@pytest.mark.parametrize("idioma,separador,esperado", [
    ("es", ";", "nombre;importe\r\nA;1234,5\r\n"),
    ("de", ";", "nombre;importe\r\nA;1234,5\r\n"),
    ("en", ",", "nombre,importe\r\nA,1234.5\r\n"),
    ("zh", ",", "nombre,importe\r\nA,1234.5\r\n"),
])
def test_csv_con_separador_y_coma_decimal_del_idioma(monkeypatch, idioma, separador, esperado):
    from app.core.config import settings
    from app.services.analitica.salida.exportar import csv_texto, formato_csv
    monkeypatch.setattr(settings, "CSV_SEPARADOR", "auto", raising=False)
    assert formato_csv(idioma)[0] == separador
    assert csv_texto(["nombre", "importe"], [["A", 1234.5]], idioma=idioma) == esperado


def test_csv_con_separador_fijo_por_ajuste_y_explicito(monkeypatch):
    from app.core.config import settings
    from app.services.analitica.salida.exportar import csv_texto
    monkeypatch.setattr(settings, "CSV_SEPARADOR", ",", raising=False)
    # Con coma de separador, los decimales con punto (si no, el importe se partiría).
    assert csv_texto(["a", "b"], [["x;y", 1.5]], idioma="es") == "a,b\r\nx;y,1.5\r\n"
    monkeypatch.setattr(settings, "CSV_SEPARADOR", "tab", raising=False)
    assert csv_texto(["a"], [[2.5]], idioma="es") == "a\r\n2,5\r\n"
    # Un separador explícito (CSV de interfaz) no se toca, ni los números.
    assert csv_texto(["a", "b"], [["1", 2.5]], delimitador=";", idioma="es") == "a;b\r\n1;2.5\r\n"


def test_csv_escapa_el_separador_y_neutraliza_formulas(monkeypatch):
    from app.core.config import settings
    from app.services.analitica.salida.exportar import csv_texto
    monkeypatch.setattr(settings, "CSV_SEPARADOR", "auto", raising=False)
    salida = csv_texto(["t", "n"], [["uno; dos", -3.25], ["=HYPERLINK()", 0]], idioma="es")
    assert salida == 't;n\r\n"uno; dos";-3,25\r\n\'=HYPERLINK();0\r\n'
