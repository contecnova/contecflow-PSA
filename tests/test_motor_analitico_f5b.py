"""F5b del motor analítico (30-11-2026, docs/MOTOR_ANALITICO.md §17). Escrito sin ejecutar (se ejecuta en la
prueba general).

- Banco de ejemplos validados: lista con filtros y paginación, retirada y reactivación auditadas, solo de la
  empresa y con `analitica.catalogo`.
- Restos de BI: métricas nuevas de las teselas (semilla, handlers, mismo cálculo que el panel, cifras de
  empresa), canal `panel`, conversación del motor al restaurar en NexusAssist, rótulos del Excel/PPTX en el
  idioma de quien descarga, narrativa con margen, oportunidades y riesgo, y RGPD/retención de paneles.
"""
from __future__ import annotations

import json
from datetime import date, datetime, timezone
from pathlib import Path

import pytest

from tests.conftest import auth

RAIZ = Path(__file__).resolve().parents[1]
APP = RAIZ / "app"
ORG_A = "org-a-test"
ORG_B = "org-b-test"
ADMIN = "admin-test-id"

NUEVAS = ("ingresos_cartera", "costes_cartera", "margen_bruto_cartera", "margen_medio_proyectos",
          "facturas_pendientes_importe", "clientes_activos", "pipeline_abierto", "oportunidades_abiertas",
          "proyectos_riesgo_alto", "tickets_en_curso", "tickets_resueltos", "mttr_minutos",
          "sla_cumplimiento_resueltos", "sla_brechas_resolucion", "personas_activas", "ausencias_hoy",
          "ausencias_pendientes", "objetivos_okr")


# ── A. Banco de ejemplos validados ────────────────────────────────────────────

def _ejemplos(db):
    from app.db.contexto_de_tenant import con_empresa
    from app.models.analitica import AnaliticaEjemplo
    from app.services.analitica.mejora.ejemplos import normalizar
    filas = [
        (ORG_A, "Horas imputadas por proyecto", True, "validada", "motor", json.dumps({"metric": "horas_imputadas"}), None),
        (ORG_A, "Tickets sin cerrar", True, "certificada", "motor", json.dumps({"metric": "tickets_abiertos"}), None),
        (ORG_A, "Facturación vieja", False, "validada", "ask_data", None, "SELECT 1"),
        (ORG_B, "Horas de otra empresa", True, "validada", "motor", json.dumps({"metric": "horas_imputadas"}), None),
    ]
    for org, pregunta, activa, tipo, origen, plan, sql in filas:
        with con_empresa(db, org):
            db.add(AnaliticaEjemplo(organization_id=org, pregunta=pregunta, pregunta_norm=normalizar(pregunta),
                                    plan=plan, sql=sql, tipo=tipo, activa=activa, origen=origen,
                                    validada_por=ADMIN if org == ORG_A else None))
            db.flush()
    db.commit()


def test_la_lista_de_ejemplos_filtra_pagina_y_es_de_la_empresa(db, seed_multitenant):
    from app.db.contexto_de_tenant import con_empresa
    from app.services.analitica.mejora import ejemplos
    _ejemplos(db)
    with con_empresa(db, ORG_A):
        todos = ejemplos.listar(db, ORG_A)
        assert todos["total"] == 3
        assert all("otra empresa" not in e["pregunta"] for e in todos["items"])
        assert {e["validada_por_nombre"] for e in todos["items"]} != {None}
        assert ejemplos.listar(db, ORG_A, activa=True)["total"] == 2
        assert ejemplos.listar(db, ORG_A, activa=False)["items"][0]["origen"] == "ask_data"
        assert ejemplos.listar(db, ORG_A, tipo="certificada")["total"] == 1
        assert ejemplos.listar(db, ORG_A, texto="HORAS imputadas")["total"] == 1
        pagina = ejemplos.listar(db, ORG_A, page=2, page_size=2)
        assert pagina["total"] == 3 and len(pagina["items"]) == 1 and pagina["page"] == 2
        with pytest.raises(Exception):
            ejemplos.listar(db, ORG_A, tipo="inventado")


def test_retirar_y_reactivar_un_ejemplo_queda_auditado(db, seed_multitenant):
    from app.core.errores import ErrorDeDominio
    from app.db.contexto_de_tenant import con_empresa
    from app.models.analitica import AnaliticaEjemplo
    from app.models.enterprise import AuditLog
    from app.models.user import User
    from app.services.analitica.mejora import ejemplos
    _ejemplos(db)
    admin = db.query(User).filter(User.id == ADMIN).first()
    with con_empresa(db, ORG_A):
        e = db.query(AnaliticaEjemplo).filter(AnaliticaEjemplo.pregunta == "Tickets sin cerrar").first()
        assert ejemplos.activar(db, admin, ORG_A, e.id, False)["activa"] is False
        # Un ejemplo retirado ya no se reutiliza ni guía.
        assert ejemplos.exacto(db, ORG_A, "Tickets sin cerrar") is None
        assert ejemplos.activar(db, admin, ORG_A, e.id, True)["activa"] is True
        assert db.query(AuditLog).filter(AuditLog.resource == "analitica_ejemplos",
                                         AuditLog.resource_id == e.id).count() == 2
        viejo = db.query(AnaliticaEjemplo).filter(AnaliticaEjemplo.origen == "ask_data").first()
        with pytest.raises(ErrorDeDominio) as fallo:
            ejemplos.activar(db, admin, ORG_A, viejo.id, True)
        assert fallo.value.code == "analitica_ejemplo_migrado_no_activable"
        with pytest.raises(ErrorDeDominio) as fallo:
            ejemplos.activar(db, admin, ORG_A, "no-existe", False)
        assert fallo.value.code == "analitica_ejemplo_no_encontrado"
    # De otra empresa: no se encuentra.
    otro = db.query(AnaliticaEjemplo).filter(AnaliticaEjemplo.organization_id == ORG_B).first()
    with con_empresa(db, ORG_A), pytest.raises(ErrorDeDominio):
        ejemplos.activar(db, admin, ORG_A, otro.id, False)


def test_las_rutas_de_ejemplos_exigen_catalogo(client, dev_token, admin_token):
    assert client.get("/api/v1/analitica/preguntas/ejemplos", headers=auth(dev_token)).status_code == 403
    assert client.put("/api/v1/analitica/preguntas/ejemplos/x", json={"activa": False},
                      headers=auth(dev_token)).status_code == 403
    r = client.get("/api/v1/analitica/preguntas/ejemplos?page_size=5", headers=auth(admin_token))
    assert r.status_code == 200, r.text
    assert {"items", "total", "page", "page_size"} <= set(r.json()["data"])


def test_los_codigos_nuevos_estan_en_el_catalogo():
    # Los códigos del motor solo los ve el operador: van en `MENSAJES_DEL_OPERADOR` (con su `err_srv.<código>`
    # en es/en/zh), no en `MENSAJES`, que es el bloque del portal de clientes (app/core/codigos_de_error.py).
    from app.core.codigos_de_error import MENSAJES_DEL_OPERADOR
    nuevos = {"analitica_ejemplo_no_encontrado", "analitica_ejemplo_migrado_no_activable"}
    assert nuevos <= set(MENSAJES_DEL_OPERADOR)
    for lang in ("es", "en", "zh"):
        dic = (RAIZ / "frontend" / "src" / "i18n" / "langs" / f"{lang}.mjs").read_text(encoding="utf-8")
        assert all(c in dic for c in nuevos), lang


# ── B1. Métricas nuevas de las teselas ────────────────────────────────────────

def test_las_metricas_nuevas_estan_en_la_semilla_con_textos_y_handler():
    from app.services.analitica.catalogo.fichas import fichero, metricas_de_semilla
    from app.services.metrics import METRICS_REGISTRY
    assert fichero("metricas")["version"] >= 3
    por_clave = {m["clave"]: m for m in metricas_de_semilla()}
    for clave in NUEVAS:
        m = por_clave[clave]
        for campo in ("etiqueta", "descripcion"):
            assert all((m.get(campo) or {}).get(i) for i in ("es", "en", "zh")), (clave, campo)
        if m["tipo"] == "calculada":
            assert m["handler"] in METRICS_REGISTRY, clave
    # Los importes de finanzas piden la capacidad de la pantalla; el margen medio (narrativa), no.
    assert por_clave["ingresos_cartera"]["capacidad_requerida"] == "finanzas.gestionar"
    assert por_clave["facturas_pendientes_importe"]["capacidad_requerida"] == "facturacion.gestionar"
    assert not por_clave["margen_medio_proyectos"].get("capacidad_requerida")


@pytest.mark.parametrize("handler", ["panel_ingresos", "panel_costes", "panel_margen_bruto",
                                     "panel_facturas_pendientes", "panel_mttr_minutos", "panel_sla_cumplimiento",
                                     "panel_sla_brechas", "equipo_ausencias_hoy", "equipo_ausencias_pendientes"])
def test_las_cifras_de_empresa_no_se_dan_a_quien_solo_ve_sus_proyectos(handler):
    from app.services.metrics import METRICS_REGISTRY
    filas, meta = METRICS_REGISTRY[handler](None, date(2026, 11, 1), date(2026, 11, 30), 10, project_ids=["p1"])
    assert filas == [] and "aviso" in meta


def test_mttr_y_sla_salen_del_payload_del_panel_con_la_ventana_exacta(monkeypatch):
    from app.services.metrics import METRICS_REGISTRY
    from app.services.service_desk import analytics_service
    vistos = []

    def payload(db, p, client_id):
        vistos.append((p.desde, p.hasta, client_id))
        return {"mttr_minutes": 95.5, "sla_compliance_pct": 87.5, "volume": {"breached_sla": 3}}

    monkeypatch.setattr(analytics_service, "get_itil_metrics_payload", payload)
    from app.services.metrics.paneles import periodo_de_dias
    p = periodo_de_dias(date(2026, 11, 1), date(2026, 11, 30))
    assert METRICS_REGISTRY["panel_mttr_minutos"](None, date(2026, 11, 1), date(2026, 11, 30), 1, periodo=p)[0] == \
        [{"label": "mttr_minutos", "value": 95.5}]
    assert METRICS_REGISTRY["panel_sla_cumplimiento"](None, date(2026, 11, 1), date(2026, 11, 30), 1)[0][0]["value"] == 87.5
    assert METRICS_REGISTRY["panel_sla_brechas"](None, date(2026, 11, 1), date(2026, 11, 30), 1)[0][0]["value"] == 3
    assert vistos[0][:2] == (datetime(2026, 11, 1, tzinfo=timezone.utc), datetime(2026, 12, 1, tzinfo=timezone.utc))
    assert all(v[2] is None for v in vistos)
    for h in ("panel_mttr_minutos", "panel_sla_cumplimiento", "panel_sla_brechas"):
        assert getattr(METRICS_REGISTRY[h], "ventana_exacta", False)


def test_el_periodo_exacto_respeta_la_hora_de_la_tesela():
    from app.services.analitica.metricas.calculadas import periodo_exacto
    from app.services.analitica.metricas.modelo import MetricQuery
    con_hora = MetricQuery.model_validate({"metric": "mttr_minutos", "time": {
        "start": "2026-10-31T23:00:00.000Z", "end": "2026-11-30T23:00:00.000Z"}})
    p = periodo_exacto(con_hora, date(2026, 10, 31), date(2026, 11, 30))
    assert p.desde == datetime(2026, 10, 31, 23, tzinfo=timezone.utc)
    assert p.hasta == datetime(2026, 11, 30, 23, tzinfo=timezone.utc)
    dias = MetricQuery.model_validate({"metric": "mttr_minutos", "time": {"start": "2026-11-01", "end": "2026-11-30"}})
    p = periodo_exacto(dias, date(2026, 11, 1), date(2026, 11, 30))
    assert (p.desde, p.hasta) == (datetime(2026, 11, 1, tzinfo=timezone.utc), datetime(2026, 12, 1, tzinfo=timezone.utc))


def test_las_teselas_leen_del_catalogo():
    front = RAIZ / "frontend/src"
    finanzas = (front / "pages/FinanceDashboardPage.tsx").read_text(encoding="utf-8")
    for clave in ("ingresos_cartera", "costes_cartera", "margen_bruto_cartera", "clientes_activos",
                  "pipeline_abierto", "facturas_pendientes_importe"):
        assert f"clave: '{clave}'" in finanzas
    sd = (front / "pages/service-desk/MetricsDashboardTab.tsx").read_text(encoding="utf-8")
    for clave in ("tickets_en_curso", "tickets_resueltos", "mttr_minutos", "sla_brechas_resolucion",
                  "sla_cumplimiento_resueltos"):
        assert f"clave: '{clave}'" in sd
    equipo = (front / "pages/TeamDashboardPage.tsx").read_text(encoding="utf-8")
    for clave in ("personas_activas", "objetivos_okr", "ausencias_hoy", "ausencias_pendientes"):
        assert f"clave: '{clave}'" in equipo


# ── B2. Canal `panel` ─────────────────────────────────────────────────────────

def test_las_teselas_se_auditan_con_canal_panel():
    from app.api.v1.endpoints.analitica import ConsultaIn
    assert ConsultaIn.model_validate({"consulta": {"metric": "x"}, "canal": "panel"}).canal == "panel"
    assert ConsultaIn.model_validate({"consulta": {"metric": "x"}}).canal == "api"
    with pytest.raises(Exception):
        ConsultaIn.model_validate({"consulta": {"metric": "x"}, "canal": "pantalla"})
    texto = (APP / "api/v1/endpoints/analitica.py").read_text(encoding="utf-8")
    assert "canal=datos.canal" in texto
    hook = (RAIZ / "frontend/src/hooks/useCifraDelCatalogo.ts").read_text(encoding="utf-8")
    assert "'panel')" in hook


# ── B3. NexusAssist recupera la conversación del motor ───────────────────────

def test_la_conversacion_guardada_devuelve_la_del_motor(db, seed_multitenant):
    from app.db.contexto_de_tenant import con_empresa
    from app.models.ai_chat import AIConversation
    from app.services.ai_chat.conversation_service import get_conversation
    with con_empresa(db, ORG_A):
        motor = AIConversation(organization_id=ORG_A, user_id=ADMIN, context_type="analitica", context_id="conv-motor")
        proyecto = AIConversation(organization_id=ORG_A, user_id=ADMIN, context_type="project", context_id="p1")
        db.add_all([motor, proyecto])
        db.commit()
        assert get_conversation(db, motor.id, ADMIN)["context_id"] == "conv-motor"
        assert get_conversation(db, proyecto.id, ADMIN)["context_id"] is None


# ── B4. Rótulos del Excel/PPTX en el idioma de quien descarga ────────────────

def test_el_panel_de_bi_sale_en_el_idioma_de_quien_descarga(monkeypatch):
    from openpyxl import load_workbook
    import io
    from app.api.v1.endpoints import bi_export
    from app.core.periodo import Periodo
    from app.services import formato_regional
    from app.services.analitica.salida.exportar import exportar_panel
    monkeypatch.setattr(bi_export, "cifras_del_periodo", lambda db, p: {
        "labels": ["10/2026", "11/2026"], "revenue": [100.0, 200.0], "tickets": [3, 4],
        "sla_compliance": [None, 0.5], "open_projects": 2, "total_revenue_period": 300.0, "avg_resolution_hours": 4.0})
    vistos = []

    def idioma(db=None, *, user_id=None, org_id=None, preferido=None):
        vistos.append(user_id)
        return "en"

    monkeypatch.setattr(formato_regional, "idioma_de_salida", idioma)
    monkeypatch.setattr(formato_regional, "simbolo_de_moneda", lambda db, org: "$")
    p = Periodo(desde=datetime(2026, 10, 1, tzinfo=timezone.utc), hasta=datetime(2026, 12, 1, tzinfo=timezone.utc))
    panel = bi_export._panel(None, ORG_A, p, "Report", "xlsx", user_id="u-1")
    assert vistos == ["u-1"]
    assert panel.categoria == "Month" and panel.hoja_de_datos == "Monthly data" and panel.rotulo_valor == "Value"
    assert panel.indicadores[0][0] == "Total revenue ($)" and panel.series[1].titulo == "Ticket volume"
    libro = load_workbook(io.BytesIO(exportar_panel("xlsx", nombre="bi", panel=panel).contenido))
    assert libro.sheetnames == ["Summary", "Monthly data"]
    assert libro["Summary"]["B4"].value == "Value"
    texto = (APP / "api/v1/endpoints/bi_export.py").read_text(encoding="utf-8")
    for fijo in ('"Ingresos totales"', '"Mes"', '"Datos Mensuales"', '"KPIs Clave"', '"Período:'):
        assert fijo not in texto


# ── B5. Narrativa con margen, oportunidades y riesgo ──────────────────────────

def test_la_narrativa_vuelve_a_hablar_de_margen_oportunidades_y_riesgo(monkeypatch):
    import yaml
    from app.services import bi_storytelling
    from app.services.analitica import informes
    datos = yaml.safe_load((APP / "data/analitica/informes.yaml").read_text(encoding="utf-8"))
    kpi = next(i for i in datos["informes"] if i["clave"] == "exec_kpi_summary")
    metricas = [b["metrica"] for b in kpi["bloques"]]
    assert {"margen_medio_proyectos", "oportunidades_abiertas", "proyectos_riesgo_alto"} <= set(metricas)
    assert len(metricas) <= 12

    def ejecutar(db, usuario, clave, **kw):
        return {"bloques": [
            {"metrica": "margen_medio_proyectos", "filas": [["margen_medio_pct", 23.4]], "version": "v", "error": None},
            {"metrica": "oportunidades_abiertas", "filas": [[7]], "version": "v", "error": None},
            {"metrica": "proyectos_riesgo_alto", "filas": [], "error": {"code": "analitica_metrica_no_certificada"}}]}

    monkeypatch.setattr(informes, "ejecutar", ejecutar)
    kpis = bi_storytelling.kpis_del_catalogo(None, ORG_A)
    assert kpis["avg_margin_pct"] == 23.4 and kpis["open_opps"] == 7.0 and kpis["high_risk_projects"] is None
    texto = bi_storytelling._fallback_narrative(kpis, "es", "€")
    assert "23.4%" in texto and "7 oportunidades abiertas" in texto and "riesgo alto" not in texto
    assert "bi_narrative:v5" in (APP / "services/bi_storytelling.py").read_text(encoding="utf-8")


def test_el_margen_medio_es_la_media_de_los_proyectos_con_ingresos(monkeypatch):
    from app.services import margen_de_proyectos
    from app.services.metrics import METRICS_REGISTRY

    class _Q:
        def filter(self, *a):
            return self

        def all(self):
            return ["p1", "p2", "p3"]

    class _Db:
        def query(self, *a):
            return _Q()

    monkeypatch.setattr(margen_de_proyectos, "margen_en_bloque", lambda db, proyectos, *a: {
        "p1": {"revenue": 100, "margin_pct": 20.0}, "p2": {"revenue": 50, "margin_pct": 30.0},
        "p3": {"revenue": 0, "margin_pct": None}})
    filas, meta = METRICS_REGISTRY["margen_medio_proyectos"](_Db(), date(2026, 1, 1), date(2026, 12, 31), 1)
    assert filas == [{"label": "margen_medio_pct", "value": 25.0}] and meta["proyectos"] == 2


# ── B6. RGPD y retención de paneles ───────────────────────────────────────────

def test_copia_y_borrado_rgpd_recorren_comentarios_y_reacciones(db, seed_multitenant):
    from app.db.contexto_de_tenant import con_empresa
    from app.models.bi_collaboration import DashboardComment
    from app.models.settings import AppSetting
    from app.models.user import User
    from app.services.bi_collaboration_service import rgpd
    with con_empresa(db, ORG_A):
        db.add(DashboardComment(organization_id=ORG_A, dashboard_key="finanzas", widget_id="ingresos",
                                message="Mi teléfono es 600 000 000", author_id=ADMIN, author_name="Admin"))
        db.add(AppSetting(organization_id=ORG_A, key="bi.collab.reactions", value=json.dumps({
            "widget:ingresos:👍": {"target_id": "ingresos", "target_type": "widget", "emoji": "👍",
                                   "users": [ADMIN, "otra"], "count": 2},
            "widget:costes:🎉": {"target_id": "costes", "target_type": "widget", "emoji": "🎉",
                                 "users": [ADMIN], "count": 1}})))
        db.commit()
    copia = rgpd.copia(db, ADMIN)
    assert copia["dashboard_comments"][0]["message"].startswith("Mi teléfono")
    assert {r["target_id"] for r in copia["dashboard_reactions"]} == {"ingresos", "costes"}
    admin = db.query(User).filter(User.id == ADMIN).first()
    informe = rgpd.suprimir(db, admin)
    db.commit()
    assert informe["comentarios"] == 1 and informe["reacciones"] == 2
    with con_empresa(db, ORG_A):
        c = db.query(DashboardComment).filter(DashboardComment.dashboard_key == "finanzas").first()
        assert c.author_id is None and c.message == rgpd.BORRADO and c.author_name == rgpd.BORRADO
        fila = db.query(AppSetting).filter(AppSetting.key == "bi.collab.reactions",
                                           AppSetting.organization_id == ORG_A).first()
        quedan = json.loads(fila.value)
    assert list(quedan) == ["widget:ingresos:👍"] and quedan["widget:ingresos:👍"]["users"] == ["otra"]
    assert rgpd.copia(db, ADMIN) == {"dashboard_comments": [], "dashboard_reactions": []}


def test_el_borrado_rgpd_no_tacha_al_homonimo_de_otra_empresa(db, seed_multitenant):
    """01-12-2026 (línea base multitenant): «resuelto por» guarda un nombre; el borrado lo tacha solo en las
    empresas de la persona. Antes, sin filtro, también el de un homónimo de otra empresa."""
    from app.db.contexto_de_tenant import con_empresa
    from app.db.session import sin_filtro_de_tenant
    from app.models.bi_collaboration import DashboardComment
    from app.models.user import User, UserOrganizationMembership
    from app.services.bi_collaboration_service import rgpd
    admin = db.query(User).filter(User.id == ADMIN).first()
    with sin_filtro_de_tenant(db):
        suyas = {admin.organization_id} | {o for (o,) in db.query(UserOrganizationMembership.organization_id)
                                            .filter(UserOrganizationMembership.user_id == ADMIN)}
    assert ORG_B not in suyas, "la prueba necesita una empresa ajena a la persona"
    nombre = admin.full_name
    from tests.conftest import usuario_de_prueba
    usuario_de_prueba(db, "otra", ORG_B)   # la autora de los comentarios existe (claves ajenas)
    db.commit()
    with con_empresa(db, ORG_A):
        db.add(DashboardComment(organization_id=ORG_A, dashboard_key="p", widget_id="w", message="x",
                                author_id="otra", author_name="Otra", resolved_by=nombre))
        db.commit()
    with con_empresa(db, ORG_B):
        db.add(DashboardComment(organization_id=ORG_B, dashboard_key="p", widget_id="w", message="y",
                                author_id="otra", author_name="Otra", resolved_by=nombre))
        db.commit()
    rgpd.suprimir(db, admin)
    db.commit()
    with sin_filtro_de_tenant(db):
        por_empresa = {c.organization_id: c.resolved_by for c in db.query(DashboardComment)
                       .filter(DashboardComment.dashboard_key == "p")}
    assert por_empresa == {ORG_A: rgpd.BORRADO, ORG_B: nombre}


def test_la_copia_y_el_borrado_de_la_persona_incluyen_los_paneles():
    gdpr = (APP / "services/cab_service/gdpr.py").read_text(encoding="utf-8")
    supresion = (APP / "services/supresion_service.py").read_text(encoding="utf-8")
    assert "rgpd_paneles.copia(db, user.id)" in gdpr and "**paneles" in gdpr
    assert "rgpd_paneles.suprimir(db, user)" in supresion


def test_las_instantaneas_de_datos_tienen_tipo_de_retencion():
    from app.db.bloqueo_legal import TIPOS
    from app.models.settings import AppSetting
    tipo = TIPOS["bi_instantaneas_de_datos"]
    assert tipo.modelo() is AppSetting and {"id", "key"} <= set(tipo.campos)
    sql = str(tipo.condicion(AppSetting))
    assert "app_settings.key LIKE" in sql
    for idioma in ("es", "en", "zh"):
        texto = (RAIZ / f"frontend/src/i18n/langs/{idioma}.mjs").read_text(encoding="utf-8")
        assert "retencion_tipo_bi_instantaneas_de_datos:" in texto


def test_una_version_purgada_por_retencion_se_marca(db, seed_multitenant):
    from app.db.contexto_de_tenant import con_empresa
    from app.models.settings import AppSetting
    from app.services import bi_data_versioning_service as v
    meta = {"versions": [{"version_id": "a1", "created_at": "2026-01-01"}, {"version_id": "b2", "created_at": "2026-11-01"}]}
    with con_empresa(db, ORG_A):
        db.add(AppSetting(organization_id=ORG_A, key=v._meta_key("ventas", ORG_A), value=json.dumps(meta)))
        db.add(AppSetting(organization_id=ORG_A, key=v._data_key("ventas", "b2", ORG_A), value=json.dumps({"records": []})))
        db.commit()
        versiones = v.list_versions(db, ORG_A, "ventas")
    assert [x["version_id"] for x in versiones] == ["b2", "a1"]
    assert versiones[1].get("purgada") is True and not versiones[0].get("purgada")
