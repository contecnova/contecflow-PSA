"""Cierre de F5 del motor analítico (24-11-2026): lo que F5 dejó abierto (docs/MOTOR_ANALITICO.md §15).

- Un generador único de informes sobre el catálogo (4 constructores → 1) y sus informes de sistema.
- Un solo almacenamiento de programas (`scheduled_reports`, `report_type = "informe"`).
- Identidad de sistema del motor (alertas, envíos, narrativa): sin persona, alcance de empresa,
  capacidades mínimas y auditada.
- Alertas sobre métricas declarativas por el camino gobernado.
- Narrativa sobre el catálogo (no `query_engine.get_kpi_summary`).
- Migración 221 encadenada tras la 220.

Escrito sin ejecutar: se ejecuta en la prueba general.
"""
from __future__ import annotations

import importlib.util
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pytest

RAIZ = Path(__file__).resolve().parents[1]
APP = RAIZ / "app"
ORG = "11111111-1111-1111-1111-111111111111"


# ── Generador único ──────────────────────────────────────────────────────────

def test_los_informes_de_sistema_usan_metricas_del_catalogo_y_no_se_repiten():
    from app.services.analitica import informes
    from app.services.analitica.catalogo.fichas import ficha
    claves, alias = [], []
    for i in informes.informes_de_sistema():
        claves.append(i["clave"])
        alias += i.get("alias") or []
        assert set(i["nombre"]) == {"es", "en", "zh"}, i["clave"]
        assert i["categoria"] in informes.CATEGORIAS
        assert 1 <= len(i["bloques"]) <= informes.MAX_BLOQUES
        for b in i["bloques"]:
            assert ficha(b["metrica"]) is not None, (i["clave"], b["metrica"])
            assert (b.get("periodo") or "sin_periodo") in informes.PERIODOS
    todas = claves + alias
    assert len(todas) == len(set(todas))


def test_los_ids_de_los_presets_antiguos_siguen_resolviendo():
    """Los 15 de v2, los 3 de bi_intelligence y los 12 de facturación: clave propia o alias."""
    from app.services.analitica import informes
    antiguos = [
        "finance_revenue_by_client", "finance_margin_evolution", "finance_budget_vs_actual",
        "delivery_schedule_health", "delivery_milestone_tracker", "resources_utilization_team",
        "resources_capacity_forecast", "ops_delivery_mix", "ops_task_completion_rate",
        "sd_ticket_volume_by_type", "sd_sla_compliance", "hr_team_performance", "exec_kpi_summary",
        "exec_top_clients", "exec_risk_radar", "finance_margin_watch", "service_capacity_view",
        "utilization_by_person", "margin_by_project", "wip_report", "capacity_forecast_12w",
        "sla_compliance", "timesheet_hours_trend", "pipeline_health", "expense_by_project",
        "ticket_volume_trend", "project_health_dashboard", "aged_wip", "resource_skills_matrix",
    ]
    sistema = {i["clave"] for i in informes.informes_de_sistema()}
    for clave in antiguos:
        assert informes.clave_canonica(clave) in sistema, clave
    assert informes.clave_canonica("exec_top_clients") == "finance_revenue_by_client"


def test_la_ventana_de_cada_periodo():
    from app.services.analitica.informes import ventana
    hoy = date(2026, 11, 24)
    assert ventana("sin_periodo", hoy) == (None, None)
    assert ventana("mes_en_curso", hoy) == ("2026-11-01", "2026-11-24")
    assert ventana("ultimos_12_meses", hoy)[0] == "2025-11-24"
    assert ventana("proximas_12_semanas", hoy) == ("2026-11-24", "2027-02-16")


def test_el_bloque_es_una_consulta_de_metrica():
    from app.services.analitica.informes import consulta_del_bloque
    q = consulta_del_bloque({"metrica": "horas_imputadas", "dimensiones": ["proyecto_id"],
                             "periodo": "mes_en_curso", "grano": "week", "limite": 5}, date(2026, 11, 24))
    assert (q.metric, q.dimensions, q.limit) == ("horas_imputadas", ["proyecto_id"], 5)
    assert (q.time.start, q.time.end, q.time.granularity) == ("2026-11-01", "2026-11-24", "week")


def test_ejecutar_pasa_cada_bloque_por_el_motor_y_un_fallo_no_tumba_el_informe(monkeypatch):
    from app.core.codigos_de_error import error
    from app.services.analitica import informes, servicio
    llamadas = []

    def consultar(db, usuario, clave, consulta, **kw):
        llamadas.append((clave, kw["canal"]))
        if clave == "tickets_abiertos":
            raise error(403, "analitica_metrica_no_certificada", clave=clave)
        return {"columnas": ["valor"], "filas": [[7]], "truncado": False, "motor": {"motor": "postgres"},
                "metrica": {"clave": clave, "version": "v1"}, "recibo": {"id": "r", "firmado": True},
                "pregunta_id": "p", "avisos": []}

    class _Db:
        def rollback(self):
            pass

    monkeypatch.setattr(servicio, "consultar_metrica", consultar)
    monkeypatch.setattr(informes, "obtener", lambda db, u, c, **kw: {
        "clave": "exec_kpi_summary", "nombre": "x",
        "bloques": [{"metrica": "proyectos_activos"}, {"metrica": "tickets_abiertos"}]})
    r = informes.ejecutar(_Db(), SimpleNamespace(id="u"), "exec_kpi_summary")
    assert llamadas == [("proyectos_activos", "informe"), ("tickets_abiertos", "informe")]
    assert r["bloques"][0]["filas"] == [[7]] and r["bloques"][0]["error"] is None
    assert r["bloques"][1]["error"]["code"] == "analitica_metrica_no_certificada"


def test_la_tabla_de_varios_bloques_pone_la_metrica_delante():
    # 01-12-2026: desde §18.7 (docs/MOTOR_ANALITICO.md) la cabecera es la de negocio en el idioma de
    # quien exporta, no los nombres técnicos `metrica`/`etiqueta`/`valor`.
    from app.services.analitica.informes import tabla
    from app.services.analitica.salida.legible import t
    datos = {"bloques": [
        {"etiqueta": "A", "columnas": ["etiqueta", "valor"], "filas": [["x", 1]], "error": None},
        {"etiqueta": "B", "columnas": ["valor"], "filas": [[2]], "error": None},
        {"etiqueta": "C", "columnas": [], "filas": [], "error": {"code": "e"}}]}
    for idioma in ("es", "en", "zh"):
        cab, filas = tabla(datos, idioma)
        assert cab == [t(idioma, "col_metrica"), t(idioma, "col_etiqueta"), t(idioma, "col_valor")]
        assert filas == [["A", "x", 1], ["B", 2, None]]
    assert tabla(datos, "en")[0] == ["Metric", "Item", "Value"]


def test_los_constructores_antiguos_se_borraron():
    for rel in ("services/report_builder_service.py", "api/v1/endpoints/report_builder.py",
                "services/bi_report_builder_v2_service.py", "api/v1/endpoints/bi_report_builder_v2.py",
                "services/billing_reports/report_catalog_service.py",
                "services/billing_reports/data_source_service.py"):
        assert not (APP / rel).exists(), rel
    rutas = (APP / "api/v1/endpoints/billing_reports.py").read_text(encoding="utf-8")
    assert '"/report-catalog/' not in rutas
    assert '"/bi/intelligence/reports/' not in (APP / "api/v1/endpoints/bi_intelligence.py").read_text(encoding="utf-8")


def test_las_rutas_antiguas_ya_no_existen_y_la_nueva_si(client, admin_token):
    from tests.conftest import auth
    for metodo, ruta in (("get", "/api/v1/reports/schema"), ("get", "/api/v1/bi/reports/v2/presets"),
                         ("get", "/api/v1/billing-reports/report-catalog/catalog")):
        assert getattr(client, metodo)(ruta, headers=auth(admin_token)).status_code in (404, 405), ruta
    r = client.get("/api/v1/analitica/informes", headers=auth(admin_token))
    assert r.status_code == 200, r.text
    assert any(i["clave"] == "exec_kpi_summary" for i in r.json()["items"])


def test_guardar_exige_metricas_del_catalogo(client, admin_token):
    from tests.conftest import auth
    r = client.post("/api/v1/analitica/informes", headers=auth(admin_token),
                    json={"nombre": "x", "bloques": [{"metrica": "no_existe"}]})
    assert r.status_code == 404
    assert r.json().get("code") == "analitica_metrica_no_encontrada"


def test_un_empleado_no_guarda_informes(client, dev_token):
    from tests.conftest import auth
    r = client.post("/api/v1/analitica/informes", headers=auth(dev_token),
                    json={"nombre": "x", "bloques": [{"metrica": "horas_imputadas"}]})
    assert r.status_code == 403


# ── Identidad de sistema ─────────────────────────────────────────────────────

def test_la_identidad_de_sistema_no_es_una_persona_y_tiene_lo_minimo(db):
    # 10-12-2026 (PENDIENTE 62): desde PENDIENTE 7b `alcance_de` consulta en la base las personas excluidas del
    # tratamiento RGPD (`rgpd_tratamiento.ids_excluidos`), así que necesita sesión; las capacidades siguen sin ella.
    from app.services.analitica.gobierno.alcance import alcance_de, capacidades
    from app.services.analitica.gobierno.sistema import CAPACIDADES_DE_SISTEMA, identidad_de_sistema
    ident = identidad_de_sistema(ORG, "alertas")
    assert ident.id is None and not ident.is_superadmin and ident.es_sistema
    assert ident.organization_id == ORG and ident.full_name == "Sistema · alertas"
    assert capacidades(None, ident) == set(CAPACIDADES_DE_SISTEMA) == {"analitica.metricas", "analitica.ver"}
    assert alcance_de(db, ident, capacidades(None, ident)).total
    for prohibida in ("analitica.catalogo", "costes.ver", "analitica.datos_personales", "analitica.auditar"):
        assert prohibida not in CAPACIDADES_DE_SISTEMA


def test_la_identidad_de_sistema_exige_empresa_y_proceso_conocido():
    from app.core.errores import ErrorDeDominio
    from app.services.analitica.gobierno.sistema import identidad_de_sistema
    with pytest.raises(ErrorDeDominio):
        identidad_de_sistema(None, "alertas")
    with pytest.raises(ValueError):
        identidad_de_sistema(ORG, "cualquiera")


def test_la_auditoria_dice_que_fue_el_sistema(monkeypatch):
    from app.services.analitica.gobierno import auditoria
    from app.services.analitica.gobierno.sistema import identidad_de_sistema
    visto = {}

    def audit_log(db, usuario, accion, recurso, rid, nombre, metadata=None, **kw):
        visto.update(metadata or {}, usuario=usuario)
        return SimpleNamespace(seq=1, entry_hash="h")

    class _Db:
        def add(self, x):
            x.id = "p1"

        def flush(self):
            pass

    monkeypatch.setattr("app.services.audit.audit_log", audit_log)
    fila, recibo = auditoria.registrar(_Db(), identidad_de_sistema(ORG, "alertas"), ORG, canal="alertas",
                                       pregunta="alerta: x", modo="metric", estado="rechazada", con_recibo=False)
    assert fila.user_id is None and fila.canal == "alertas" and recibo is None
    assert visto["identidad"] == "sistema" and visto["proceso"] == "alertas"


# ── Alertas sobre declarativas ───────────────────────────────────────────────

def test_la_serie_declarativa_va_por_el_motor_con_la_identidad_de_sistema(monkeypatch):
    from app.services.analitica import servicio
    from app.services.bi_smart_alerts import catalogo
    visto = {}

    def consultar(db, usuario, clave, consulta, **kw):
        visto.update(usuario=usuario, canal=kw["canal"], grano=consulta.time.granularity)
        return {"filas": [["2026-10-01", 5], ["2026-11-01", 8]]}

    monkeypatch.setattr(servicio, "consultar_metrica", consultar)
    serie = catalogo.serie_declarativa(None, ORG, "horas_imputadas", hoy=date(2026, 11, 24))
    assert len(serie) == catalogo.MESES_DE_SERIE and serie[-2:] == [5.0, 8.0] and serie[0] == 0.0
    assert visto["usuario"].es_sistema and visto["usuario"].proceso == "alertas"
    assert (visto["canal"], visto["grano"]) == ("alertas", "month")


def test_una_declarativa_que_el_motor_no_sirve_no_dispara(monkeypatch):
    from app.core.codigos_de_error import error
    from app.services.analitica import servicio
    from app.services.bi_smart_alerts import catalogo

    class _Db:
        def rollback(self):
            pass

    def consultar(*a, **k):
        raise error(403, "analitica_metrica_no_certificada", clave="x")

    monkeypatch.setattr(servicio, "consultar_metrica", consultar)
    assert catalogo.serie_declarativa(_Db(), ORG, "horas_imputadas") == []


def test_la_evaluacion_usa_la_serie_declarativa(monkeypatch):
    import app.services.bi_smart_alerts_service as svc
    from app.services.bi_smart_alerts import catalogo
    regla = {"id": "r1", "metric_key": "horas_imputadas", "condition": "threshold_above", "threshold": 1,
             "enabled": True}
    monkeypatch.setattr(svc, "list_alert_rules", lambda db, organization_id: [regla])
    monkeypatch.setattr(svc, "_get_json", lambda *a, **k: [])
    monkeypatch.setattr(svc, "_set_json", lambda *a, **k: None)
    monkeypatch.setattr(catalogo, "retiradas", lambda db, org: set())
    monkeypatch.setattr(catalogo, "es_declarativa", lambda db, org, clave: clave == "horas_imputadas")
    monkeypatch.setattr(catalogo, "serie_declarativa", lambda db, org, clave: [0.0] * 23 + [9.0])
    monkeypatch.setattr(svc, "_fetch_metric_series", lambda *a: pytest.fail("no es una serie de alerta"))
    assert svc.evaluate_alerts(None, organization_id=ORG)["triggered_count"] == 1


# ── Programas en una sola tabla ──────────────────────────────────────────────

def test_los_programas_son_filas_de_scheduled_reports():
    from app.models.billing_reports import ScheduledReport
    for col in ("informe_clave", "export_format", "channels", "teams_webhook", "cron_expression",
                "send_only_on_change", "ultima_foto", "last_diff", "last_change_detected_at", "error_count"):
        assert hasattr(ScheduledReport, col), col
    texto = (APP / "services/bi_report_delivery_service.py").read_text(encoding="utf-8")
    assert "_set_json(db, SCHEDULES_KEY_TPL" not in texto and "run_due_deliveries" not in texto


def test_un_programa_vencido_por_frecuencia_y_por_cron():
    from datetime import datetime, timedelta, timezone

    from app.services.envios_programados import vencido as programa_vencido  # PENDIENTE 31: un solo «¿toca?»
    ahora = datetime(2026, 11, 24, 10, 30, tzinfo=timezone.utc)
    fila = SimpleNamespace(id="s", last_run_at=ahora - timedelta(hours=2), created_at=ahora - timedelta(days=3),
                           frequency="hourly", cron_expression=None)
    assert programa_vencido(fila, ahora)
    fila.frequency = "daily"
    assert not programa_vencido(fila, ahora)
    fila.cron_expression = "0 10 * * *"
    assert programa_vencido(fila, ahora)


def test_crear_un_programa_y_enviarlo_queda_en_la_tabla(client, admin_token, db, monkeypatch):
    import app.services.bi_report_delivery_service as entregas
    from app.models.billing_reports import ScheduledReport
    from tests.conftest import auth
    monkeypatch.setattr(entregas, "_generar_informe", lambda db, org, clave, errores: (["a"], [{"a": 1}]))
    monkeypatch.setattr(entregas.envios, "por_correo", lambda *a, **k: None)
    r = client.post("/api/v1/bi/delivery/schedules", headers=auth(admin_token), json={
        "name": "Semanal", "report_preset_id": "exec_top_clients", "channels": ["email"],
        "recipients": ["admin@contecflow.com"], "frequency": "weekly", "export_format": "xlsx"})
    assert r.status_code == 201, r.text
    datos = r.json()["data"]
    assert datos["informe_clave"] == "finance_revenue_by_client"   # el alias del preset antiguo
    fila = db.query(ScheduledReport).filter(ScheduledReport.id == datos["id"]).one()
    assert fila.report_type == "informe"
    assert client.post(f"/api/v1/bi/delivery/schedules/{datos['id']}/send-now",
                       headers=auth(admin_token)).status_code == 200
    db.refresh(fila)
    assert fila.ultima_foto and fila.last_status == "ok"


# ── Narrativa ────────────────────────────────────────────────────────────────

def test_la_narrativa_lee_del_catalogo(monkeypatch):
    from app.services import bi_storytelling
    from app.services.analitica import informes
    texto = (APP / "services/bi_storytelling.py").read_text(encoding="utf-8")
    assert "get_kpi_summary" not in texto

    def ejecutar(db, usuario, clave, **kw):
        assert usuario.es_sistema and usuario.proceso == "narrativa" and clave == "exec_kpi_summary"
        return {"bloques": [
            {"metrica": "proyectos_activos", "filas": [[12]], "version": "v1", "recibo": {"id": "r1"}, "error": None},
            {"metrica": "tickets_abiertos", "filas": [], "error": {"code": "analitica_metrica_no_certificada"}}]}

    monkeypatch.setattr(informes, "ejecutar", ejecutar)
    kpis = bi_storytelling.kpis_del_catalogo(None, ORG)
    assert kpis["source"] == "catalogo" and kpis["active_projects"] == 12.0 and kpis["open_tickets"] is None
    assert kpis["origenes"]["active_projects"]["recibo"] == "r1"
    assert kpis["origenes"]["open_tickets"]["motivo"] == "analitica_metrica_no_certificada"


# ── Migración 221 ────────────────────────────────────────────────────────────

def _migracion_221():
    ruta = RAIZ / "alembic/versions/221_informes_y_programas_unicos.py"
    spec = importlib.util.spec_from_file_location("migracion_221", ruta)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def test_la_migracion_221_va_detras_de_la_220_y_es_la_unica_cabeza():
    m = _migracion_221()
    assert (m.revision, m.down_revision) == ("221_informes_y_programas_unicos", "220_acceso_de_superadmin")
    padres = []
    for ruta in (RAIZ / "alembic/versions").glob("*.py"):
        if "down_revision" in (texto := ruta.read_text(encoding="utf-8")) and \
                '"220_acceso_de_superadmin"' in texto and ruta.name != "220_acceso_de_superadmin.py":
            padres.append(ruta.name)
    assert padres == ["221_informes_y_programas_unicos.py"]


def test_la_migracion_lee_los_alias_de_la_semilla():
    from app.services.analitica import informes
    bloques, alias = _migracion_221()._informes_de_sistema()
    for a in ("exec_top_clients", "sla_compliance", "margin_by_project"):
        assert alias[a] == informes.clave_canonica(a)
    assert set(bloques) == {i["clave"] for i in informes.informes_de_sistema()}


def test_las_metricas_base_de_la_migracion_existen():
    from app.services.analitica.catalogo.fichas import ficha
    m = _migracion_221()
    for metrica in {*m.METRICA_DE_ENTIDAD.values(), *m.METRICA_DE_FUENTE.values()}:
        assert ficha(metrica) is not None, metrica
