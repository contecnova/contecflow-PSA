"""Motor analítico, fase F4: Nexus y MCP sobre el motor, retirada de lo viejo y alias (29-11-2026).

Docs: docs/MOTOR_ANALITICO.md §13. Escritos sin ejecutar (se ejecutan en la prueba general). La
IA se sustituye por el guion de F2: ningún test llama a un proveedor. Cubren:

- Nexus responde con el motor (canal `nexus`) y da LA MISMA cifra que BI (`consultar_metrica`);
- las 4 herramientas agregadas reapuntadas al catálogo, con `origen` y su caída al cálculo operativo;
- pregunta, aclaración y «explicar cambio» desde Nexus; el chat con `context_type="analitica"`;
- MCP: herramientas equivalentes con su capacidad y canal `mcp`; las de Nexus no se ofrecen por MCP;
- aislamiento entre empresas y permisos (capacidad de la ruta equivalente);
- alias `/analytics/ask` y `/analytics/query/{clave}` (con `Deprecation`); rutas viejas fuera;
- lo retirado (Ask-the-Data, OLAP compartido y su ETL, constructores visuales) y la migración 218;
- proyección y anomalías unificadas (puras, y los servicios de antes delegan).
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

from tests.conftest import auth
from tests.test_motor_analitico_f1 import ORG_A, ORG_B, _clave, _usuario, motor  # noqa: F401  (fixture)
from tests.test_motor_analitico_f2 import PLAN_METRICA, _certificar, ajustes_f2, guion  # noqa: F401  (fixtures)

RAIZ = Path(__file__).resolve().parents[1]
pytest.importorskip("sqlglot")


def _nexus(db, usuario, herramienta, entrada, org=ORG_A):
    from app.db.contexto_de_tenant import con_empresa
    from app.services.ai_chat.tool_execution import execute_tool
    with con_empresa(db, org):
        return execute_tool(herramienta, entrada, db, usuario)


def _canal(db, pregunta_id, org=ORG_A):
    from app.db.contexto_de_tenant import con_empresa
    from app.models.analitica import AnaliticaPregunta
    with con_empresa(db, org):
        return db.query(AnaliticaPregunta).filter(AnaliticaPregunta.id == pregunta_id).one().canal


# ── 1. Nexus: misma cifra que BI, auditada con canal nexus ──────────────────

def test_nexus_consultar_metrica_da_la_misma_cifra_que_bi(motor, ajustes_f2, monkeypatch):
    from app.core.config import settings
    from app.db.contexto_de_tenant import con_empresa
    from app.services.analitica import servicio
    from app.services.analitica.metricas.modelo import MetricQuery
    monkeypatch.setattr(settings, "ANALITICA_CLAVE_FIRMA", _clave())
    _certificar(motor)
    admin = _usuario(motor, "admin-test-id")
    with con_empresa(motor, ORG_A):
        bi = servicio.consultar_metrica(motor, admin, "horas_imputadas", MetricQuery(metric="horas_imputadas"))
    r = _nexus(motor, admin, "consultar_metrica", {"clave": "horas_imputadas"})
    assert "error" not in r, r
    assert r["filas"] == bi["filas"] == [[8.0]]
    assert r["origen"] == "catalogo" and r["metrica"]["clave"] == "horas_imputadas" and r["metrica"]["version"]
    assert r["recibo"]["firmado"] and r["recibo"]["ruta"].endswith(r["recibo"]["id"])
    assert r["motor"]["motor"] and _canal(motor, r["pregunta_id"]) == "nexus"


def test_nexus_sin_clave_da_el_catalogo(motor, ajustes_f2):
    _certificar(motor)
    r = _nexus(motor, _usuario(motor, "admin-test-id"), "consultar_metrica", {})
    claves = {m["clave"] for m in r["metricas"]}
    assert "horas_imputadas" in claves and r["uso"]


def test_nexus_respeta_el_aislamiento_entre_empresas(motor, ajustes_f2):
    from app.db.contexto_de_tenant import con_empresa
    from app.models.project import Project
    _certificar(motor, ORG_A)
    _certificar(motor, ORG_B)
    # El de la otra empresa es empleado (sin `analitica.ver`): ve sus proyectos (docs/MOTOR_ANALITICO.md §5).
    # Se le hace jefe del proyecto de su empresa para que tenga cifra propia que comparar.
    with con_empresa(motor, ORG_B):
        motor.query(Project).filter(Project.id == "project-b-test").update({"pm_id": "outsider-test-id"})
        motor.commit()
    a = _nexus(motor, _usuario(motor, "admin-test-id"), "consultar_metrica", {"clave": "horas_imputadas"})
    b = _nexus(motor, _usuario(motor, "outsider-test-id"), "consultar_metrica", {"clave": "horas_imputadas"},
               org=ORG_B)
    assert a["filas"] == [[8.0]] and b["filas"] == [[100.0]]


def test_nexus_error_del_motor_vuelve_con_codigo(motor, ajustes_f2):
    r = _nexus(motor, _usuario(motor, "admin-test-id"), "consultar_metrica", {"clave": "no_existe"})
    assert r["code"] == "analitica_metrica_no_encontrada" and r["error"]


def test_nexus_preguntar_datos_con_canal_nexus(motor, guion, ajustes_f2):
    _certificar(motor)
    guion(PLAN_METRICA)
    r = _nexus(motor, _usuario(motor, "admin-test-id"), "preguntar_datos", {"pregunta": "¿Cuántas horas?"})
    assert r["tipo"] == "respuesta" and r["filas"] == [[8.0]] and r["conversacion_id"]
    assert r["origen"] == "catalogo" and r["confianza"]["valor"] > 0
    assert _canal(motor, r["pregunta_id"]) == "nexus"


def test_nexus_pregunta_ambigua_devuelve_las_dudas(motor, guion, ajustes_f2):
    guion({"accion": "aclarar", "claridad": 2, "aclaracion": {
        "motivo": "periodo", "preguntas": [{"texto": "¿Qué periodo?", "opciones": ["Este mes", "Este año"]}]}})
    r = _nexus(motor, _usuario(motor, "admin-test-id"), "preguntar_datos", {"pregunta": "¿Horas?"})
    assert r["tipo"] == "aclaracion" and r["aclaracion"]["preguntas"] and r["uso"]


def test_nexus_explicar_cambio(motor, ajustes_f2):
    _certificar(motor)
    r = _nexus(motor, _usuario(motor, "admin-test-id"), "explicar_cambio", {
        "clave": "horas_imputadas", "periodo_a": {"desde": "2026-11-02", "hasta": "2026-11-02"},
        "periodo_b": {"desde": "2026-11-03", "hasta": "2026-11-03"}})
    assert r["resumen"]["total_a"] == 3.0 and r["resumen"]["total_b"] == 5.0 and len(r["recibos"]) == 2


# ── 2. Las 4 herramientas agregadas, reapuntadas ─────────────────────────────

def test_presupuesto_toma_las_horas_del_catalogo(motor, ajustes_f2):
    _certificar(motor)
    r = _nexus(motor, _usuario(motor, "admin-test-id"), "get_budget_status", {})
    assert r["hours_origen"]["origen"] == "catalogo", r
    horas = {p["id"]: p["hours_logged"] for p in r["budget_status"]}
    assert horas.get("project-a-test") == 8.0
    assert "project-b-test" not in horas                       # aislamiento


def test_sin_catalogo_cae_al_calculo_operativo_y_lo_dice(motor, ajustes_f2):
    from app.db.contexto_de_tenant import con_empresa
    from app.models.analitica import AnaliticaMetrica
    with con_empresa(motor, ORG_A):
        m = motor.query(AnaliticaMetrica).filter(AnaliticaMetrica.organization_id == ORG_A,
                                                 AnaliticaMetrica.clave == "horas_imputadas").one()
        m.estado = "retirada"
        motor.commit()
    r = _nexus(motor, _usuario(motor, "admin-test-id"), "get_budget_status", {})
    assert r["hours_origen"] == {"origen": "operativo", "motivo": "analitica_metrica_retirada",
                                 "metrica": "horas_imputadas"}
    assert {p["id"]: p["hours_logged"] for p in r["budget_status"]}.get("project-a-test") == 8.0


def test_resumen_y_pipeline_y_rentabilidad_dicen_su_origen(motor, ajustes_f2):
    admin = _usuario(motor, "admin-test-id")
    resumen = _nexus(motor, admin, "get_dashboard_summary", {})
    assert {"active_projects", "open_tickets", "hours_this_week"} <= set(resumen["cifras"])
    assert all(c["origen"] in ("catalogo", "operativo") for c in resumen["cifras"].values())
    pipeline = _nexus(motor, admin, "get_pipeline", {})
    assert pipeline["weighted_pipeline_origen"]["origen"] in ("catalogo", "operativo")
    rentabilidad = _nexus(motor, admin, "get_profitability", {})
    assert rentabilidad["origen"]["origen"] in ("catalogo", "operativo")


def test_las_herramientas_del_motor_tienen_politica_y_ruta():
    from app.services.ai_chat.tool_execution.politica import POLITICAS
    from app.services.ai_chat.tool_execution.schema import AGENT_TOOLS, WRITE_ACTION_TOOLS
    nombres = {t["name"] for t in AGENT_TOOLS}
    for h, cap in (("consultar_metrica", "analitica.metricas"), ("preguntar_datos", "analitica.preguntar"),
                   ("explicar_cambio", "analitica.metricas")):
        assert h in nombres and h not in WRITE_ACTION_TOOLS
        assert POLITICAS[h].capacidad == cap and POLITICAS[h].ruta.startswith("/analitica/")


def test_sin_capacidad_nexus_no_consulta(motor, ajustes_f2, monkeypatch):
    from app.core import capacidades
    monkeypatch.setattr(capacidades, "tiene", lambda db, u, cap: cap != "analitica.metricas")
    r = _nexus(motor, _usuario(motor, "dev-test-id"), "consultar_metrica", {"clave": "horas_imputadas"})
    assert "error" in r


def test_el_prompt_pide_el_motor_para_las_cifras(db):
    from app.services.ai_chat.tool_execution.prompt import build_agent_system_prompt
    texto = build_agent_system_prompt(db, _usuario(db, "admin-test-id"))
    assert "consultar_metrica" in texto and "preguntar_datos" in texto and "recibo" in texto


# ── 3. Chat (NexusAssist) con context_type="analitica" ───────────────────────

def test_chat_analitica_responde_el_motor_con_fuente(client, admin_token, motor, guion, ajustes_f2):
    _certificar(motor)
    guion(PLAN_METRICA)
    r = client.post("/api/v1/ai/chat", headers=auth(admin_token),
                    json={"message": "¿Cuántas horas se han imputado?", "context_type": "analitica"})
    assert r.status_code == 200, r.text
    datos = r.json()["data"]
    assert datos["analitica"]["tipo"] == "respuesta" and datos["analitica"]["metrica"]["clave"] == "horas_imputadas"
    assert "horas_imputadas" in datos["message"]                 # la línea de fuente cita la métrica
    assert _canal(motor, datos["analitica"]["pregunta_id"]) == "nexus"


# ── 4. MCP ───────────────────────────────────────────────────────────────────

def test_mcp_tiene_las_herramientas_del_motor_con_su_capacidad():
    from app.services.mcp_herramientas import POR_NOMBRE
    esperadas = {"list_metrics": "analitica.metricas", "query_metric": "analitica.metricas",
                 "ask_data": "analitica.preguntar", "explain_metric_change": "analitica.metricas"}
    for nombre, cap in esperadas.items():
        h = POR_NOMBRE[nombre]
        assert h.politica.capacidad == cap and not h.escribe


def test_mcp_no_ofrece_las_de_nexus():
    from app.services import mcp_service
    nombres = {h["name"] for h in mcp_service._herramientas()}
    assert not nombres & {"consultar_metrica", "preguntar_datos", "explicar_cambio"}


def test_mcp_query_metric_audita_con_canal_mcp(motor, ajustes_f2):
    from app.db.contexto_de_tenant import con_empresa
    from app.services import mcp_service
    _certificar(motor)
    admin = _usuario(motor, "admin-test-id")
    with con_empresa(motor, ORG_A):
        salida, fallo = mcp_service.ejecutar(motor, admin, "query_metric", {"metric": "horas_imputadas"})
    assert fallo is None, fallo
    assert salida["filas"] == [[8.0]] and _canal(motor, salida["pregunta_id"]) == "mcp"


def test_mcp_argumentos_no_validos(motor):
    from app.db.contexto_de_tenant import con_empresa
    from app.services import mcp_service
    with con_empresa(motor, ORG_A):
        _, fallo = mcp_service.ejecutar(motor, _usuario(motor, "admin-test-id"), "query_metric", {"otro": 1})
    assert fallo[0] == "mcp_argumentos_no_validos"


# ── 5. Alias y rutas retiradas ───────────────────────────────────────────────

def test_alias_ask_adapta_al_motor_y_avisa(client, admin_token, motor, guion, ajustes_f2):
    _certificar(motor)
    guion(PLAN_METRICA)
    r = client.post("/api/v1/analytics/ask", headers=auth(admin_token), json={"question": "¿Cuántas horas?"})
    assert r.status_code == 200, r.text
    assert r.headers["Deprecation"] == "true" and "/api/v1/analitica/preguntar" in r.headers["Link"]
    d = r.json()["data"]
    assert d["row_count"] == 1 and d["rows"] and d["error"] is None and d["conversation_id"]
    assert d["deprecated"] is True and d["metric"]["clave"] == "horas_imputadas" and d["receipt"]


def test_alias_query_de_una_metrica_del_motor(client, admin_token, motor, ajustes_f2):
    _certificar(motor)
    r = client.get("/api/v1/analytics/query/horas_imputadas", headers=auth(admin_token))
    assert r.status_code == 200, r.text
    assert "consultar" in r.headers["Link"]
    d = r.json()["data"]
    assert d["metric_id"] == "horas_imputadas" and d["rows"][0]["value"] == 8.0 and d["meta"]["source"] == "analitica"


def test_query_de_una_clave_que_no_existe_sigue_siendo_404(client, admin_token):
    assert client.get("/api/v1/analytics/query/no_existe_ni_aqui", headers=auth(admin_token)).status_code == 404


@pytest.mark.parametrize("metodo,ruta", [
    ("get", "/api/v1/analytics/ask/conversations"),
    ("delete", "/api/v1/analytics/ask/conversations"),
    ("get", "/api/v1/analytics/ask/examples"),
    ("get", "/api/v1/analytics/olap/status"),
    ("post", "/api/v1/analytics/olap/refresh"),
    ("get", "/api/v1/bi/query-builder/queries"),
    ("get", "/api/v1/bi/intelligence/query-builder/templates"),
])
def test_rutas_retiradas(client, admin_token, metodo, ruta):
    assert getattr(client, metodo)(ruta, headers=auth(admin_token)).status_code in (404, 405)


def test_guardas_de_las_rutas_nuevas(client, sub_token):
    assert client.post("/api/v1/analytics/ask", json={"question": "x"}, headers=auth(sub_token)).status_code == 403
    for ruta in ("/api/v1/analitica/metricas/horas_imputadas/proyectar",
                 "/api/v1/analitica/metricas/horas_imputadas/anomalias"):
        assert client.post(ruta, json={}, headers=auth(sub_token)).status_code == 403


# ── 6. Lo retirado ───────────────────────────────────────────────────────────

@pytest.mark.parametrize("modulo", [
    "app.services.ask_the_data", "app.services.ask_memoria", "app.services.ask_banco",
    "app.services.ask_verificacion", "app.services.ask_valores_reales", "app.services.olap.etl",
    "app.services.olap.schema", "app.services.bi_query_builder_service", "app.api.v1.endpoints.bi_query_builder",
])
def test_modulos_retirados(modulo):
    assert importlib.util.find_spec(modulo) is None


def test_sin_modelos_ni_retencion_ni_tarea_de_lo_viejo():
    import app.db.bloqueo_legal as bl
    import app.models.ai_chat as modelos
    from app.services.ai_provider_service.rutas import MODULOS_DE_IA
    from app.worker import TAREAS_GLOBALES, celery_app
    assert not hasattr(modelos, "AskDataConversation") and not hasattr(modelos, "AskDataExample")
    assert "ask_data_conversations" not in bl.TIPOS and "analitica_conversaciones" in bl.TIPOS
    assert "ask_the_data" not in MODULOS_DE_IA and "analitica" in MODULOS_DE_IA
    assert "app.worker.olap_nightly_etl" not in TAREAS_GLOBALES
    assert all("olap" not in e["task"] for e in celery_app.conf.beat_schedule.values())
    assert "analitica-carga-almacen" in celery_app.conf.beat_schedule


def test_ajustes_ask_data_retirados():
    from app.core.config import settings
    assert not any(k.startswith("ASK_DATA_") for k in type(settings).model_fields)
    fuente = (RAIZ / "app" / "services" / "settings_service" / "_catalogo.py").read_text(encoding="utf-8")
    assert "ASK_DATA_" not in fuente


def test_kpis_operativos_sin_duckdb():
    fuente = (RAIZ / "app" / "services" / "olap" / "query_engine.py").read_text(encoding="utf-8")
    assert "duckdb" not in fuente.lower().replace("duckdb por empresa", "").replace("almacén duckdb", "") \
        or "_try_olap" not in fuente
    assert "_try_olap" not in fuente


def test_migracion_218_borra_ask_data_tras_confirmar_la_copia():
    ruta = RAIZ / "alembic" / "versions" / "218_retira_ask_data.py"
    texto = ruta.read_text(encoding="utf-8")
    assert 'down_revision = "217_cierres_multitenant"' in texto and 'revision = "218_retira_ask_data"' in texto
    assert "_confirmar_copia" in texto and "drop_table" in texto and "def downgrade" in texto
    hijas = [p.name for p in (RAIZ / "alembic" / "versions").glob("*.py")
             if 'down_revision = "217_cierres_multitenant"' in p.read_text(encoding="utf-8")]
    assert hijas == ["218_retira_ask_data.py"]                  # una sola cabeza


def test_migracion_218_en_sqlite_mueve_grc_y_borra_tablas(tmp_path):
    """La lógica de la 218 sobre una base suelta (sin Alembic): copia confirmada, GRC movido, tablas fuera."""
    import sqlalchemy as sa
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    motor_sql = sa.create_engine(f"sqlite:///{tmp_path / 'm.db'}")
    with motor_sql.begin() as c:
        for sql in (
            "CREATE TABLE ask_data_examples (id TEXT PRIMARY KEY, organization_id TEXT)",
            "CREATE TABLE ask_data_conversations (id TEXT PRIMARY KEY, organization_id TEXT, user_id TEXT)",
            "CREATE TABLE ask_data_turns (id TEXT PRIMARY KEY, organization_id TEXT, conversation_id TEXT)",
            "CREATE TABLE analitica_ejemplos (id TEXT PRIMARY KEY)",
            "CREATE TABLE analitica_conversaciones (id TEXT PRIMARY KEY)",
            "CREATE TABLE analitica_preguntas (id TEXT PRIMARY KEY)",   # gemela de ask_data_turns (la crea la 215)
            "CREATE TABLE legal_holds (id TEXT PRIMARY KEY, entity TEXT)",
            "CREATE TABLE retention_policies (id TEXT PRIMARY KEY, organization_id TEXT, entity TEXT)",
            "CREATE TABLE app_settings (id TEXT PRIMARY KEY, organization_id TEXT, key TEXT, value TEXT)",
            "INSERT INTO ask_data_conversations VALUES ('c1', 'o1', 'u1')",
            "INSERT INTO analitica_conversaciones VALUES ('c1')",
            "INSERT INTO legal_holds VALUES ('h1', 'ask_data_conversations')",
            "INSERT INTO retention_policies VALUES ('r1', 'o1', 'ask_data_conversations')",
            "INSERT INTO app_settings VALUES ('s1', 'o1', 'ai_routing', '{\"ask_the_data\": {\"model\": \"m\"}}')",
            "INSERT INTO app_settings VALUES ('s2', 'o1', 'ASK_DATA_CONTEXT_TURNS', '4')",
        ):
            c.execute(sa.text(sql))
    spec = importlib.util.spec_from_file_location("m218", RAIZ / "alembic" / "versions" / "218_retira_ask_data.py")
    m218 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m218)
    with motor_sql.begin() as c:
        ctx = MigrationContext.configure(c)
        with Operations.context(ctx):
            m218._copia_de_la_215 = lambda bind: None           # la copia de la 215 se prueba en F1
            m218.upgrade()
        tablas = set(sa.inspect(c).get_table_names())
        assert not tablas & {"ask_data_examples", "ask_data_conversations", "ask_data_turns"}
        assert c.execute(sa.text("SELECT entity FROM legal_holds")).scalar() == "analitica_conversaciones"
        assert c.execute(sa.text("SELECT entity FROM retention_policies")).scalar() == "analitica_conversaciones"
        rutas = json.loads(c.execute(sa.text("SELECT value FROM app_settings WHERE key = 'ai_routing'")).scalar())
        assert rutas == {"analitica": {"model": "m"}}
        assert c.execute(sa.text("SELECT COUNT(*) FROM app_settings WHERE key LIKE 'ASK_DATA%'")).scalar() == 0


def test_migracion_218_para_si_falta_copiar(tmp_path):
    import sqlalchemy as sa
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    motor_sql = sa.create_engine(f"sqlite:///{tmp_path / 'm.db'}")
    with motor_sql.begin() as c:
        c.execute(sa.text("CREATE TABLE ask_data_examples (id TEXT PRIMARY KEY, organization_id TEXT)"))
        c.execute(sa.text("CREATE TABLE analitica_ejemplos (id TEXT PRIMARY KEY)"))
        c.execute(sa.text("INSERT INTO ask_data_examples VALUES ('e1', 'o1')"))
    spec = importlib.util.spec_from_file_location("m218b", RAIZ / "alembic" / "versions" / "218_retira_ask_data.py")
    m218 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m218)
    with motor_sql.begin() as c:
        with Operations.context(MigrationContext.configure(c)):
            with pytest.raises(RuntimeError, match="sin copiar"):
                m218._confirmar_copia(c, {"ask_data_examples", "analitica_ejemplos"})
        assert "ask_data_examples" in sa.inspect(c).get_table_names()


# ── 7. Proyección y anomalías unificadas ─────────────────────────────────────

def test_proyeccion_pura():
    from app.services.analitica.explicar import proyeccion
    assert proyeccion.tendencia([1, 2, 3], 2) == pytest.approx([4.0, 5.0])
    assert proyeccion.tendencia([3, 2, 1], 5, minimo=0.0)[-1] == 0.0
    r = proyeccion.proyectar_serie([10, 12, 14, 16], 3, "linear_trend")
    assert r["pedido"] == "tendencia" and r["prevision"] == pytest.approx([18.0, 20.0, 22.0])
    assert len(r["inferior"]) == len(r["superior"]) == 3
    if not proyeccion.ARIMA_DISPONIBLE:
        assert proyeccion.proyectar_serie([1, 2, 3, 4, 5, 6], 2, "arima")["metodo"] == "holt"


def test_anomalias_puras():
    from app.services.analitica.explicar import anomalias
    r = anomalias.detectar([10, 10, 10, 10, 10, 10, 100], metodo="zscore", umbral=2.0)
    assert r["metodo"] == "zscore" and r["indices"] == [6] and r["detalle"][0]["direccion"] == "up"
    assert anomalias.zscore([5, 5, 5, 5]) == [False] * 4
    with pytest.raises(Exception):
        anomalias.detectar([1, 2])


def test_los_servicios_de_antes_delegan_en_el_motor():
    from app.services import bi_anomaly_service, bi_forecasting_service, bi_intelligence_service
    from app.services.analitica.explicar import anomalias, proyeccion
    viejo = bi_forecasting_service.forecast(metric="revenue", values=[10, 12, 14, 16], horizon=3,
                                            method="linear_trend")
    nuevo = proyeccion.proyectar_serie([10, 12, 14, 16], 3, "tendencia")
    assert viejo["forecast"] == nuevo["prevision"] and viejo["method"] == "linear_trend"
    assert bi_intelligence_service._linear_regression_forecast([1, 2, 3], 1) == pytest.approx([4.0])
    # Con un único atípico en n puntos, |z| máximo = √(n−1): con 6 puntos (2,24) nunca llega al umbral 2,5;
    # con 11 (3,16) sí. Misma cifra que el motor.
    serie = [1] * 10 + [50]
    viejo = bi_anomaly_service.detect_anomalies(values=serie, method="zscore")
    assert viejo["anomaly_count"] == 1 and viejo["anomaly_indices"] == [10]
    assert viejo["anomaly_indices"] == anomalias.detectar(serie, metodo="zscore", umbral=2.5)["indices"]


def test_proyectar_una_metrica_va_por_el_camino_gobernado(motor, ajustes_f2):
    from app.db.contexto_de_tenant import con_empresa
    from app.services.analitica import servicio
    from app.services.analitica.metricas.modelo import MetricQuery, TimeWindow
    _certificar(motor)
    admin = _usuario(motor, "admin-test-id")
    consulta = MetricQuery(metric="horas_imputadas", time=TimeWindow(start="2026-11-01", end="2026-11-30",
                                                                     granularity="day"))
    with con_empresa(motor, ORG_A):
        r = servicio.proyectar(motor, admin, "horas_imputadas", consulta, horizonte=2, metodo="tendencia")
    assert r["historia"] == [3.0, 5.0] and len(r["prevision"]) == 2 and r["pregunta_id"]


# ── 8. Nombre del producto de origen ─────────────────────────────────────────

def test_el_nombre_del_producto_de_origen_no_aparece_en_f4():
    from tests.test_sin_producto_de_origen import NOMBRE   # patrón compilado
    ficheros = ["app/services/ai_chat/tool_execution/analitica.py", "app/services/analitica/explicar/proyeccion.py",
                "app/services/analitica/explicar/anomalias.py", "alembic/versions/218_retira_ask_data.py",
                "tests/test_motor_analitico_f4.py"]
    for f in ficheros:
        assert not NOMBRE.search((RAIZ / f).read_text(encoding="utf-8")), f
