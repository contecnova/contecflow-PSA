"""F6 del motor analítico (30-11-2026): cierre y vigilantes (docs/MOTOR_ANALITICO.md §16).

- Las piezas duplicadas de BI retiradas en F4/F5/F5b no se reintroducen (ficheros, importaciones y rutas).
- Toda métrica, entidad y columna del catálogo lleva textos es/en/zh.
- Los procesos BPM del motor existen con sus textos en los tres idiomas.
- El informe de cumplimiento mide la analítica conversacional y sus controles tienen texto es/en/zh.

Escrito sin ejecutar: se ejecuta en la prueba general.
"""
from __future__ import annotations

import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
APP = RAIZ / "app"

FICHEROS_RETIRADOS = (
    "api/v1/endpoints/bi_conditional_delivery.py", "api/v1/endpoints/bi_dashboard_collab.py",
    "api/v1/endpoints/bi_query_builder.py", "api/v1/endpoints/bi_report_builder_v2.py",
    "api/v1/endpoints/conectores.py", "api/v1/endpoints/report_builder.py",
    "services/ask_banco.py", "services/ask_memoria.py", "services/ask_the_data.py",
    "services/ask_valores_reales.py", "services/ask_verificacion.py",
    "services/bi_conditional_delivery_service.py", "services/bi_dashboard_collab_service.py",
    "services/bi_export_service.py", "services/bi_query_builder_service.py",
    "services/bi_report_builder_v2_service.py", "services/exportador_tabular.py",
    "services/report_builder_service.py", "services/billing_reports/data_source_service.py",
    "services/billing_reports/report_catalog_service.py", "services/olap/etl.py", "services/olap/schema.py",
)
MODULOS_RETIRADOS = (
    "ask_banco", "ask_memoria", "ask_the_data", "ask_valores_reales", "ask_verificacion",
    "bi_conditional_delivery", "bi_conditional_delivery_service", "bi_dashboard_collab",
    "bi_dashboard_collab_service", "bi_export_service", "bi_query_builder", "bi_query_builder_service",
    "bi_report_builder_v2", "bi_report_builder_v2_service", "exportador_tabular", "report_builder_service",
    "report_catalog_service", "data_source_service",
)
RUTAS_RETIRADAS = ("/bi/delivery/rules", "/bi/collab/", "/bi/reports/v2", "/billing-reports/report-catalog",
                   "/bi/platform/versioning", "/bi/intelligence/reports", "/ask-the-data", "/bi/explore")


def _fuentes():
    for f in APP.rglob("*.py"):
        if "__pycache__" not in f.parts:
            yield f, f.read_text(encoding="utf8", errors="ignore")


def test_los_ficheros_retirados_no_vuelven():
    vueltos = [r for r in FICHEROS_RETIRADOS if (APP / r).exists()]
    assert not vueltos, f"piezas de BI retiradas reintroducidas: {vueltos}"


def test_nadie_importa_un_modulo_retirado():
    patron = re.compile(r"^\s*(?:from|import)\s+[\w.]*\b(" + "|".join(MODULOS_RETIRADOS) + r")\b", re.M)
    malos = [f"{f.relative_to(RAIZ)}: {m.group(1)}" for f, t in _fuentes() for m in patron.finditer(t)]
    assert not malos, malos


def test_las_rutas_retiradas_no_se_registran_de_nuevo():
    patron = re.compile(r"@router\.(?:get|post|put|patch|delete)\(\s*[\"']([^\"']*)[\"']")
    malas = []
    for f, t in _fuentes():
        for m in patron.finditer(t):
            ruta = m.group(1)
            if any(ruta.startswith(r) for r in RUTAS_RETIRADAS):
                malas.append(f"{f.relative_to(RAIZ)}: {ruta}")
    assert not malas, malas


def test_toda_metrica_entidad_y_columna_de_la_semilla_tiene_es_en_zh():
    from app.services.analitica.catalogo.fichas import metricas_de_semilla
    for m in metricas_de_semilla():
        for campo in ("etiqueta", "descripcion"):
            textos = m.get(campo) or {}
            assert all(str(textos.get(i) or "").strip() for i in ("es", "en", "zh")), (m["clave"], campo)
        # El inglés y el chino no son copia del castellano en la etiqueta.
        et = m.get("etiqueta") or {}
        assert et["en"] != et["zh"], m["clave"]


def test_los_procesos_bpm_del_motor_existen_en_los_tres_idiomas():
    from app.services.bpmn_process_service import PROCESS_CATALOGUE
    claves = {p["key"]: p for p in PROCESS_CATALOGUE}
    for clave, pasos in (("metric_certification", 7), ("analytics_question_review", 5)):
        assert clave in claves and len(claves[clave]["steps"]) == pasos
        assert claves[clave]["category"] == "admin"
        for idioma in ("es", "en", "zh"):
            texto = (RAIZ / "frontend/src/pages/bpm/catalogo/textosLineales" / f"{idioma}.ts").read_text(encoding="utf8")
            assert f'"{clave}"' in texto, (clave, idioma)
    # El de certificación recoge la separación de funciones (D9).
    assert "distinto del autor" in claves["metric_certification"]["description"]


def test_el_informe_de_cumplimiento_incluye_la_analitica_con_textos_en_los_tres_idiomas():
    texto = (APP / "services/informe_de_cumplimiento.py").read_text(encoding="utf8")
    assert "gobierno.cumplimiento import controles" in texto
    ids = re.findall(r'_control\(\s*"(analytics_[a-z_]+)"',
                     (APP / "services/analitica/gobierno/cumplimiento.py").read_text(encoding="utf8"))
    assert len(ids) == 3
    for idioma in ("es", "en", "zh"):
        langs = (RAIZ / "frontend/src/i18n/langs" / f"{idioma}.mjs").read_text(encoding="utf8")
        for i in ids:
            assert f"informe_control_{i}:" in langs, (idioma, i)
