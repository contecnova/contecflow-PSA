"""F5 del motor analítico (29-11-2026): una sola pieza por función en BI (docs/MOTOR_ANALITICO.md §14).

- Catálogo único: las 110 métricas del registro Python y las 133 de las alertas están en la semilla
  del motor (es/en/zh), con la ficha del explorador y `SUPPORTED_METRICS` leídos de ahí.
- 4 ids registrados dos veces → uno.
- Alertas sobre el catálogo (`serie_<clave>`, retiradas, capacidad).
- Exportador único (CSV, XLSX, PDF) y borrado de los propios.
- Un solo motor de envíos programados; la «entrega condicional» retirada.
- Sensibilidad de campo de BI en la capa semántica; migración 219.
- Data Explorer retirado (D7).

Escrito sin ejecutar: se ejecuta en la prueba general.
"""
from __future__ import annotations

import importlib.util
import re
from datetime import date
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
APP = RAIZ / "app"


# ── Catálogo único ────────────────────────────────────────────────────────────

def test_la_semilla_tiene_las_tres_familias_sin_claves_repetidas():
    from app.services.analitica.catalogo.fichas import FICHEROS_DE_METRICAS, fichero, metricas_de_semilla
    assert FICHEROS_DE_METRICAS == ("metricas", "metricas_registro", "metricas_series")
    claves = [m["clave"] for m in metricas_de_semilla()]
    assert len(claves) == len(set(claves))
    assert len(fichero("metricas_registro")["metricas"]) == 108
    assert len(fichero("metricas_series")["metricas"]) == 133


def test_cada_metrica_de_producto_tiene_textos_es_en_zh():
    from app.services.analitica.catalogo.fichas import metricas_de_semilla
    for m in metricas_de_semilla():
        for campo in ("etiqueta", "descripcion"):
            textos = m.get(campo) or {}
            assert all(textos.get(i) for i in ("es", "en", "zh")), (m["clave"], campo)


def test_cada_calculada_apunta_a_un_handler_registrado():
    from app.services.analitica.catalogo.fichas import metricas_de_semilla
    from app.services.metrics import METRICS_REGISTRY
    calculadas = [m for m in metricas_de_semilla() if m.get("tipo") == "calculada"]
    # F5b (30-11-2026): +11 calculadas de las teselas; Auditorías F6 (30-11-2026): +3 (`app/services/metrics/auditorias.py`).
    assert len(calculadas) == 2 + 11 + 3 + 108 + 133
    for m in calculadas:
        assert m["handler"] in METRICS_REGISTRY, m["clave"]


def test_la_ficha_del_explorador_sale_del_catalogo_con_las_110_de_siempre():
    from app.api.v1.endpoints.analytics import CATALOGUE
    from app.services.analitica.catalogo.fichas import catalogo_de_informes
    from app.services.metrics import METRICS_REGISTRY
    assert CATALOGUE == catalogo_de_informes()
    assert len(CATALOGUE) == 110
    assert set(CATALOGUE) <= set(METRICS_REGISTRY)
    for meta in CATALOGUE.values():
        assert set(meta) == {"label", "category", "description", "x_label", "y_label", "default_chart"}
    # Las dos que ya eran del motor con clave propia siguen con su id del registro.
    assert CATALOGUE["margin_by_project"]["category"] == "Rentabilidad"
    assert CATALOGUE["burnout_index"]["category"] == "Bienestar"


def test_analytics_ya_no_tiene_la_ficha_escrita_a_mano():
    texto = (APP / "api/v1/endpoints/analytics.py").read_text(encoding="utf-8")
    assert '"hours_by_person": {' not in texto
    assert "_catalogo_de_informes()" in texto


def test_los_datos_salariales_y_personales_exigen_su_capacidad():
    from app.services.analitica.catalogo.fichas import capacidad_de
    for clave in ("cost_per_hour_by_person", "annual_cost_by_person", "cost_by_person",
                  "serie_cost_profile_total_annual"):
        assert capacidad_de(clave) == "costes.ver", clave
    for clave in ("absences_by_person", "indice_de_sobrecarga"):
        assert capacidad_de(clave) == "analitica.datos_personales", clave
    assert capacidad_de("hours_by_project") is None


def test_ningun_id_de_metrica_se_registra_dos_veces():
    ids: list[str] = []
    for f in (APP / "services/metrics").glob("*.py"):
        ids += re.findall(r'@register_metric\("([a-z0-9_]+)"\)', f.read_text(encoding="utf-8"))
    repetidos = sorted({i for i in ids if ids.count(i) > 1})
    assert not repetidos, repetidos
    # 110 + 11 de las teselas de F5b (`paneles.py`) + 3 de Auditorías F6 (`auditorias.py`), contadas con esta misma
    # expresión leyendo los ficheros (sin ejecutar).
    assert len(ids) == 124


def test_los_cuatro_ids_que_estaban_duplicados_conservan_el_calculo_que_ganaba():
    from app.services import metrics
    assert metrics.METRICS_REGISTRY["tasks_by_status"].__module__ == "app.services.metrics.sprints_tasks"
    assert metrics.METRICS_REGISTRY["sprint_completion_rate"].__module__ == "app.services.metrics.sprints_tasks"
    for clave in ("absences_by_type", "absences_by_person"):
        assert metrics.METRICS_REGISTRY[clave].__module__ == "app.services.metrics.portfolio_performance"


def test_el_listado_del_motor_oculta_lo_que_exige_otra_capacidad():
    texto = (APP / "services/analitica/metricas/gobierno.py").read_text(encoding="utf-8")
    assert "m.capacidad_requerida in caps" in texto
    servicio = (APP / "services/analitica/servicio.py").read_text(encoding="utf-8")
    assert "analitica_metrica_sin_capacidad" in servicio


# ── Alertas sobre el catálogo ─────────────────────────────────────────────────

def test_supported_metrics_se_lee_del_catalogo():
    from app.services.analitica.catalogo.fichas import metricas_de_alerta
    from app.services.bi_smart_alerts.constants import SUPPORTED_METRICS
    from app.services.bi_smart_alerts.metrics import claves_atendidas
    assert SUPPORTED_METRICS == metricas_de_alerta()
    assert len(SUPPORTED_METRICS) == 133
    assert set(SUPPORTED_METRICS) == set(claves_atendidas())


def test_la_clave_de_alerta_acepta_el_prefijo_del_catalogo():
    from app.services.analitica.catalogo.fichas import clave_de_alerta
    assert clave_de_alerta("serie_revenue") == "revenue"
    assert clave_de_alerta("revenue") == "revenue"
    assert clave_de_alerta("serie_no_existe") == "serie_no_existe"
    assert clave_de_alerta("custom_ab12cd34") == "custom_ab12cd34"


def test_cada_serie_de_alerta_es_una_metrica_registrada():
    from app.services.bi_smart_alerts.constants import SUPPORTED_METRICS
    from app.services.metrics import METRICS_REGISTRY
    for clave in SUPPORTED_METRICS:
        assert f"serie_{clave}" in METRICS_REGISTRY


def test_la_serie_del_catalogo_es_la_misma_cifra_que_la_alerta(monkeypatch):
    import app.services.bi_smart_alerts.metrics as series
    from app.services.metrics import METRICS_REGISTRY
    monkeypatch.setattr(series, "serie_con_meses",
                        lambda db, clave, org: ([1.0, 2.0, 3.5], ["2026-08", "2026-09", "2026-10"]))
    filas, meta = METRICS_REGISTRY["serie_revenue"](None, date(2026, 9, 1), date(2026, 10, 31), 100,
                                                     organization_id="org-1")
    assert filas == [{"label": "2026-09", "value": 2.0}, {"label": "2026-10", "value": 3.5}]
    assert meta["serie"] == "revenue"


def test_la_serie_de_empresa_no_se_da_a_quien_solo_ve_sus_proyectos(monkeypatch):
    from app.services.metrics import METRICS_REGISTRY
    filas, meta = METRICS_REGISTRY["serie_revenue"](None, date(2026, 1, 1), date(2026, 12, 31), 100,
                                                     project_ids=["p1"], organization_id="org-1")
    assert filas == [] and "aviso" in meta


def test_una_regla_con_la_clave_del_catalogo_se_guarda_con_la_de_siempre(monkeypatch):
    from types import SimpleNamespace

    from app.services.bi_smart_alerts import catalogo, rules
    guardado = {}
    monkeypatch.setattr(rules, "list_alert_rules", lambda db, organization_id: [])
    monkeypatch.setattr(rules, "list_custom_metrics", lambda db, organization_id: [])
    monkeypatch.setattr(rules, "_set_json", lambda db, k, org, v, description: guardado.update(v=v))
    monkeypatch.setattr(catalogo, "retiradas", lambda db, org: set())
    fila = rules.create_alert_rule(None, organization_id="org-1", current_user=SimpleNamespace(id="u1"),
                                   payload={"metric_key": "serie_revenue", "condition": "threshold_above",
                                            "threshold": 10})
    assert fila["metric_key"] == "revenue"


def test_una_metrica_retirada_en_el_catalogo_no_admite_reglas(monkeypatch):
    from types import SimpleNamespace

    from app.services.bi_smart_alerts import catalogo, rules
    monkeypatch.setattr(rules, "list_alert_rules", lambda db, organization_id: [])
    monkeypatch.setattr(rules, "list_custom_metrics", lambda db, organization_id: [])
    monkeypatch.setattr(catalogo, "retiradas", lambda db, org: {"revenue"})
    with pytest.raises(ValueError, match="unsupported_metric"):
        rules.create_alert_rule(None, organization_id="org-1", current_user=SimpleNamespace(id="u1"),
                                payload={"metric_key": "revenue", "condition": "trend_up"})


def test_la_evaluacion_salta_las_reglas_de_metricas_retiradas(monkeypatch):
    import app.services.bi_smart_alerts_service as svc
    from app.services.bi_smart_alerts import catalogo
    regla = {"id": "r1", "metric_key": "revenue", "condition": "threshold_above", "threshold": 0, "enabled": True}
    monkeypatch.setattr(svc, "list_alert_rules", lambda db, organization_id: [regla])
    monkeypatch.setattr(svc, "_get_json", lambda *a, **k: [])
    monkeypatch.setattr(svc, "_set_json", lambda *a, **k: None)
    monkeypatch.setattr(catalogo, "retiradas", lambda db, org: {"revenue"})
    monkeypatch.setattr(svc, "_fetch_metric_series", lambda *a: pytest.fail("no debía calcularse"))
    assert svc.evaluate_alerts(None, organization_id="org-1")["triggered_count"] == 0


# ── Exportador único ──────────────────────────────────────────────────────────

def test_el_exportador_unico_sirve_csv_xlsx_y_pdf():
    from app.services.analitica.salida.exportar import FORMATOS, FORMATOS_TODOS, exportar
    assert FORMATOS == ("csv", "xlsx") and FORMATOS_TODOS == ("csv", "xlsx", "pdf")
    csv = exportar("csv", nombre="x", cabecera=["a"], filas=[["=1+1"]])
    assert csv.contenido.startswith("﻿".encode("utf-8")) and b"'=1+1" in csv.contenido
    assert csv.nombre_de_fichero == "x.csv"
    xlsx = exportar("xlsx", nombre="x", cabecera=["a"], filas=[[1]])
    assert xlsx.contenido[:2] == b"PK"
    pdf = exportar("pdf", nombre="x", cabecera=["a", "b"], filas=[["uno", 2]], titulo="Prueba")
    assert pdf.contenido.startswith(b"%PDF") and pdf.media_type == "application/pdf"


def test_un_formato_desconocido_es_400():
    from app.core.errores import ErrorDeDominio
    from app.services.analitica.salida.exportar import exportar, respuesta_tabular
    with pytest.raises(ErrorDeDominio):
        exportar("ods", nombre="x", cabecera=["a"], filas=[])
    with pytest.raises(ErrorDeDominio):
        respuesta_tabular("pdf", nombre="x", cabecera=["a"], filas=[])


def test_los_exportadores_propios_se_borraron_o_delegan():
    assert not (APP / "services/exportador_tabular.py").exists()
    for rel in ("services/bi_report_delivery_service.py",
                "api/v1/endpoints/analytics_extended.py"):
        texto = (APP / rel).read_text(encoding="utf-8")
        assert "salida.exportar import" in texto, rel
        assert "csv.writer(" not in texto and "csv.DictWriter(" not in texto and "Workbook(" not in texto, rel


def test_la_exportacion_del_motor_esta_gobernada_y_auditada():
    texto = (APP / "api/v1/endpoints/analitica.py").read_text(encoding="utf-8")
    bloque = texto[texto.index('"/metricas/{clave}/exportar"'):]
    assert "servicio.consultar_metrica(" in bloque
    assert "exportar.usar" in bloque and "auditar_exportacion(" in bloque


# ── Envíos programados ────────────────────────────────────────────────────────

def test_un_solo_beat_de_envios_programados():
    texto = (APP / "worker.py").read_text(encoding="utf-8")
    assert '"bi-scheduled-delivery": {' not in texto
    assert '"run-scheduled-reports": {' in texto
    assert "ejecutar_programados_vencidos" in texto


def test_el_motor_unico_despacha_informes_y_entregas(monkeypatch):
    """24-11-2026: una tabla para todos los programas; el despacho es `ejecutar_informes_vencidos`."""
    import app.services.scheduled_reports as programados
    monkeypatch.setattr(programados, "ejecutar_informes_vencidos", lambda db, now=None: {"enviados": 1})
    assert programados.ejecutar_programados_vencidos(None) == {"informes": {"enviados": 1}}
    import app.services.bi_report_delivery_service as entregas
    assert not hasattr(entregas, "run_due_deliveries")


def test_la_entrega_condicional_se_retiro():
    assert not (APP / "services/bi_conditional_delivery_service.py").exists()
    assert not (APP / "api/v1/endpoints/bi_conditional_delivery.py").exists()
    assert "bi_conditional_delivery" not in (APP / "api/v1/routers/delivery.py").read_text(encoding="utf-8") \
        .split("# F5 del motor analítico")[0]


# ── Gobierno en el catálogo y migración 219 ───────────────────────────────────

def _migracion_219():
    ruta = RAIZ / "alembic/versions/219_catalogo_unico_bi.py"
    spec = importlib.util.spec_from_file_location("migracion_219", ruta)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def test_la_migracion_219_va_detras_de_la_218():
    m = _migracion_219()
    assert (m.revision, m.down_revision) == ("219_catalogo_unico_bi", "218_retira_ask_data")


def test_la_migracion_y_el_servicio_traducen_los_niveles_igual():
    from app.services.bi_governance_service import CATALOGO_A_NIVEL, NIVEL_A_CATALOGO
    from app.services.analitica.catalogo.repositorio import SENSIBILIDADES
    assert _migracion_219().NIVEL_A_CATALOGO == NIVEL_A_CATALOGO
    assert set(NIVEL_A_CATALOGO.values()) <= set(SENSIBILIDADES)
    assert {v: k for k, v in CATALOGO_A_NIVEL.items()} == NIVEL_A_CATALOGO


def test_la_migracion_lee_las_capacidades_de_la_semilla():
    caps = _migracion_219()._capacidades_de_semilla()
    assert caps["cost_per_hour_by_person"] == "costes.ver"
    assert caps["indice_de_sobrecarga"] == "analitica.datos_personales"


# ── Data Explorer retirado (D7) ───────────────────────────────────────────────

def test_el_data_explorer_se_retiro_y_ya_no_redirige():
    """10-12-2026 (PENDIENTE 62): la redirección `/data-explorer` → `/preguntar` duró una versión y el PENDIENTE 33
    (08-12-2026, 2277b89e) la retiró junto con su marca `DATA_EXPLORER_RETIRADO`; ahora se comprueba que no vuelva."""
    front = RAIZ / "frontend/src"
    assert not (front / "pages/DataExplorerPage.tsx").exists()
    rutas = (front / "pages/analitica/rutas.ts").read_text(encoding="utf-8")
    assert "'/data-explorer':" not in rutas and "DATA_EXPLORER_RETIRADO" not in rutas
    assert "desde: '/data-explorer'" not in (front / "rutasAntiguas.ts").read_text(encoding="utf-8")
    assert "'/data-explorer'" not in (front / "components/layout/menuLateral.tsx").read_text(encoding="utf-8")
