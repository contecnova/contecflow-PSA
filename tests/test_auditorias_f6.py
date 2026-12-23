"""Auditorías F6 (docs/AUDITORIAS.md §15): analítica sobre el motor analítico propio, retirada de los alias de rutas
de Certificaciones, auditorías como evidencia automática de controles y restos de F3/F5 (SoD del programa,
reprogramar arrastrando y vista semanal, imágenes del estándar fuera y enlace por plan).

Escritos sin ejecutar (orden del usuario): se ejecutan en la prueba general.
"""
from __future__ import annotations

import importlib.util
import re
from datetime import date, timedelta
from pathlib import Path

import pytest
import yaml

from app.core import timeutil
from tests.conftest import auth
from tests.test_auditorias_f2 import _auditoria, _plantilla_publicada, _preparar
from tests.test_certificaciones import _programa, contenido  # noqa: F401 (fixture)

pytestmark = pytest.mark.usefixtures("reloj_fijo")

REPO = Path(__file__).resolve().parents[1]
BASE = "/api/v1/auditorias"
ENTIDADES_AUD = ("tipos_auditoria", "ambitos_auditoria", "auditorias", "hallazgos_auditoria", "acciones_auditoria",
                 "escalados_auditoria")
METRICAS_AUD = ("auditorias_total", "auditorias_nota_media", "auditorias_semaforo_rojo_pct", "auditorias_vencidas",
                "auditorias_cumplimiento_plan", "auditorias_nc_repetidas", "auditorias_lpa_por_capa",
                "hallazgos_auditoria_total", "hallazgos_auditoria_abiertos", "acciones_auditoria_abiertas",
                "acciones_auditoria_vencidas", "acciones_auditoria_eficacia", "escalados_auditoria",
                "escalados_auditoria_abiertos")


def _semilla(nombre):
    return yaml.safe_load((REPO / "app" / "data" / "analitica" / f"{nombre}.yaml").read_text(encoding="utf-8"))


# ── 1. Analítica: capa semántica, métricas y migración 239 ───────────────────

def test_semilla_de_entidades_de_auditorias():
    datos = _semilla("entidades")
    assert datos["version"] == 4
    por_clave = {e["clave"]: e for e in datos["entidades"]}
    for clave in ENTIDADES_AUD:
        e = por_clave[clave]
        assert e["capacidad_requerida"] == "auditorias.gestionar", clave
        assert all(e["etiqueta"].get(i) for i in ("es", "en", "zh")), clave
        for c in e["columnas"]:
            assert all(c["etiqueta"].get(i) for i in ("es", "en", "zh")), (clave, c["columna"])
            for codigo, textos in (c.get("value_map") or {}).items():
                assert all(textos.get(i) for i in ("es", "en", "zh")), (clave, c["columna"], codigo)
            # Nada de correo, teléfono, ubicación, firmas ni fotos en la capa semántica.
            assert not re.search(r"email|phone|ubicacion|firma|document_id", c.get("expr", "") + c["columna"])
    # Legibles: código y nombre (nunca un id a la persona).
    assert por_clave["auditorias"]["legibles"] == ["codigo", "titulo"]
    assert por_clave["ambitos_auditoria"]["legibles"] == ["codigo", "nombre"]
    # La familia es fija (FAMILIAS): su value_map tiene las 17.
    from app.models.auditorias import FAMILIAS
    familia = next(c for c in por_clave["tipos_auditoria"]["columnas"] if c["columna"] == "familia")
    assert set(familia["value_map"]) == set(FAMILIAS)
    # El nombre del tipo se lee del JSON con su expresión por motor.
    nombre = next(c for c in por_clave["tipos_auditoria"]["columnas"] if c["columna"] == "nombre")
    assert "->>" in nombre["expr"] and "json_extract" in nombre["expr_sqlite"]
    rel = {(r["origen"], r["columna_origen"]): (r["destino"], r["columna_destino"]) for r in datos["relaciones"]}
    assert rel[("auditorias", "tipo")] == ("tipos_auditoria", "clave")
    assert rel[("hallazgos_auditoria", "auditoria_id")] == ("auditorias", "id")
    assert rel[("acciones_auditoria", "hallazgo_id")] == ("hallazgos_auditoria", "id")


def test_las_columnas_heredan_la_capacidad_de_la_entidad():
    from app.services.analitica.catalogo.esquema import desde_semilla
    esquema = desde_semilla(_semilla("entidades"))
    for clave in ENTIDADES_AUD:
        assert all(c.capacidad_requerida == "auditorias.gestionar" for c in esquema.entidad(clave).columnas), clave
    # Las de siempre no cambian.
    assert esquema.entidad("imputaciones").columna("horas").capacidad_requerida is None
    assert esquema.destino_de_id("auditorias", "tipo").clave == "tipos_auditoria"


def test_metricas_de_auditorias_en_la_semilla():
    datos = _semilla("metricas")
    assert datos["version"] == 6
    por_clave = {m["clave"]: m for m in datos["metricas"]}
    for clave in METRICAS_AUD:
        m = por_clave[clave]
        assert m["categoria"] == "auditorias" and m["capacidad_requerida"] == "auditorias.gestionar", clave
        assert all(m["etiqueta"].get(i) and m["descripcion"].get(i) for i in ("es", "en", "zh")), clave
    from app.services.metrics import METRICS_REGISTRY
    for clave in ("auditorias_cumplimiento_plan", "auditorias_nc_repetidas", "auditorias_lpa_por_capa"):
        assert por_clave[clave]["tipo"] == "calculada" and por_clave[clave]["handler"] in METRICS_REGISTRY


def test_las_declarativas_compilan_sin_ids():
    from app.services.analitica.catalogo.esquema import desde_semilla
    from app.services.analitica.metricas.compilador import compilar
    from app.services.analitica.metricas.modelo import (
        MetricQuery,
        definicion_de_semilla,
    )
    esquema = desde_semilla(_semilla("entidades"))
    visibles = {e.vista: [c.nombre for c in e.columnas] for e in esquema.entidades.values()}
    for m in _semilla("metricas")["metricas"]:
        if m["clave"] not in METRICAS_AUD or m["tipo"] != "declarativa":
            continue
        d = definicion_de_semilla(m)
        compilar(d, MetricQuery(metric=d.clave, dimensions=[]), esquema, solo_validar=True, visibles=visibles)
        for dim in d.dimensiones:
            plan = compilar(d, MetricQuery(metric=d.clave, dimensions=[dim]), esquema, solo_validar=True,
                            visibles=visibles)
            assert plan.sql
    # Por tipo: agrupa por la clave pero devuelve el NOMBRE del tipo (legible).
    d = definicion_de_semilla(next(m for m in _semilla("metricas")["metricas"] if m["clave"] == "auditorias_nota_media"))
    plan = compilar(d, MetricQuery(metric=d.clave, dimensions=["tipo"]), esquema, solo_validar=True, visibles=visibles)
    assert "tipos_auditoria_nombre" in plan.sql


def _m239():
    ruta = REPO / "alembic" / "versions" / "239_auditorias_f6.py"
    spec = importlib.util.spec_from_file_location("m239", ruta)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_migracion_239_encadenada_autonoma_y_igual_a_la_semilla():
    m = _m239()
    assert m.revision == "239_auditorias_f6" and m.down_revision == "238_flujos_motor_comun"
    fuente = (REPO / "alembic" / "versions" / "239_auditorias_f6.py").read_text(encoding="utf-8")
    assert "app.services" not in fuente and "app.models" not in fuente
    hijas = [p.name for p in (REPO / "alembic" / "versions").glob("*.py")
             if re.search(r'^down_revision\s*=\s*"238_flujos_motor_comun"', p.read_text(encoding="utf-8"), re.M)]
    assert hijas == ["239_auditorias_f6.py"]
    from app.services.analitica.catalogo import vistas
    datos = _semilla("entidades")
    solo = {**datos, "entidades": [e for e in datos["entidades"] if e["clave"] in ENTIDADES_AUD]}
    for dialecto in ("postgresql", "sqlite"):
        generado = [s for s in vistas.ddl_de_vistas(dialecto, solo) if s.startswith("CREATE VIEW")]
        assert generado == m.ddl(dialecto), dialecto


def test_la_215_no_crea_vistas_sobre_tablas_que_aun_no_existen():
    from app.services.analitica.catalogo import vistas
    datos = _semilla("entidades")
    sin_aud = vistas.solo_con_tablas(datos, {"imputations", "projects", "tasks", "sd_tickets", "opportunities",
                                             "clients", "users", "subcontractor_workers"})
    assert {e["clave"] for e in sin_aud["entidades"]}.isdisjoint(ENTIDADES_AUD)
    todas = vistas.solo_con_tablas(datos, {"imputations", "projects", "tasks", "sd_tickets", "opportunities",
                                           "clients", "users", "aud_tipos", "aud_ambitos", "aud_auditorias",
                                           "aud_hallazgos", "aud_acciones", "aud_escalados"})
    assert set(ENTIDADES_AUD) <= {e["clave"] for e in todas["entidades"]}


def test_migracion_239_sube_y_baja_en_sqlite(tmp_path):
    import sqlalchemy as sa
    from alembic.migration import MigrationContext
    from alembic.operations import Operations

    import app.models  # noqa: F401
    from app.db.base import Base
    m = _m239()
    motor = sa.create_engine(f"sqlite:///{tmp_path / 'f6.db'}")
    Base.metadata.create_all(motor)
    with motor.begin() as cx:
        m.op = Operations(MigrationContext.configure(cx))
        m.upgrade()
        m.upgrade()                                    # idempotente
        vistas_ = set(sa.inspect(cx).get_view_names())
        assert {"ana_v_auditorias", "ana_v_hallazgos_auditoria", "ana_v_tipos_auditoria"} <= vistas_
        assert cx.execute(sa.text("SELECT COUNT(*) FROM ana_v_auditorias")).scalar() == 0
        m.downgrade()
        assert "ana_v_auditorias" not in set(sa.inspect(cx).get_view_names())


def test_panel_y_metricas_calculadas_dan_la_misma_cifra(client, db, admin_token):
    from app.models.auditorias import AudAuditoria
    from app.services.metrics import METRICS_REGISTRY
    admin = _preparar(db)
    pid, _ = _plantilla_publicada(client, admin_token)
    hoy = timeutil.today()
    a = _auditoria(client, admin_token, pid, fecha_prevista=(hoy - timedelta(days=3)).isoformat())
    panel = client.get(f"{BASE}/panel", headers=auth(admin_token)).json()["data"]
    assert {"cumplimiento_plan", "nc_repetidas", "semaforo_rojo_pct", "escalados_abiertos"} <= set(panel)
    org = admin.organization_id
    anio = (date(hoy.year, 1, 1), date(hoy.year, 12, 31))
    filas, _ = METRICS_REGISTRY["auditorias_cumplimiento_plan"](db, *anio, 10, organization_id=org)
    assert filas[0]["value"] == panel["cumplimiento_plan"]
    filas, _ = METRICS_REGISTRY["auditorias_nc_repetidas"](db, *anio, 10, organization_id=org)
    assert filas[0]["value"] == panel["nc_repetidas"]
    # Con alcance por proyecto no hay cifra de empresa.
    filas, meta = METRICS_REGISTRY["auditorias_cumplimiento_plan"](db, *anio, 10, organization_id=org, project_ids=[])
    assert filas == [] and meta.get("aviso")
    # LPA por capa: la etiqueta es el nombre del nivel, nunca un id.
    filas, _ = METRICS_REGISTRY["auditorias_lpa_por_capa"](db, *anio, 10, organization_id=org)
    assert all(not re.fullmatch(r"[0-9a-f-]{36}", str(f["label"])) for f in filas)
    assert db.get(AudAuditoria, a["id"]) is not None


def test_nc_repetidas_misma_definicion_que_la_cobertura_lpa(db):
    from app.services.auditorias import lpa
    texto = (REPO / "app" / "services" / "auditorias" / "lpa.py").read_text(encoding="utf-8")
    assert "repetidos = nok_repetidos(db, org, lista)" in texto
    assert lpa.nc_repetidas_de(db, None, timeutil.today(), timeutil.today()) == 0


def test_panel_usa_teselas_del_catalogo():
    texto = (REPO / "frontend" / "src" / "components" / "auditorias" / "PanelDeAuditorias.tsx").read_text(encoding="utf-8")
    assert "KpiDelCatalogo" in texto and "KpiCard " not in texto
    for clave in ("auditorias_total", "auditorias_nota_media", "auditorias_cumplimiento_plan", "auditorias_nc_repetidas",
                  "hallazgos_auditoria_abiertos", "acciones_auditoria_vencidas", "acciones_auditoria_eficacia",
                  "escalados_auditoria_abiertos"):
        assert f"clave: '{clave}'" in texto, clave


# ── 2. Alias de Certificaciones retirados ────────────────────────────────────

def test_las_14_rutas_de_certificaciones_se_retiraron():
    """Avisadas una versión como obsoletas; retiradas el 08-12-2026 (PENDIENTE 33)."""
    from app.main import app
    obsoletas = [r for r in app.routes if getattr(r, "path", "").startswith("/api/v1/certificaciones/")
                 and re.match(r"^/api/v1/certificaciones/(auditorias|hallazgos|acciones)(/|$)", r.path)]
    assert obsoletas == []
    doc = (REPO / "docs" / "integraciones" / "RUTAS_OBSOLETAS.md").read_text(encoding="utf-8")
    assert "/api/v1/certificaciones/auditorias" in doc and "/api/v1/auditorias" in doc
    # La pantalla ya no las llama.
    cliente = (REPO / "frontend" / "src" / "services" / "api" / "certificaciones.ts").read_text(encoding="utf-8")
    assert "${B}/auditorias" not in cliente and "${B}/hallazgos" not in cliente and "${B}/acciones" not in cliente


def test_auditorias_de_certificaciones_por_las_rutas_de_auditorias(client, db, admin_token, contenido):  # noqa: F811
    from app.services.auditorias import catalogo
    admin = _preparar(db)
    p = _programa(db, admin)
    catalogo.sembrar_tipos(db, admin.organization_id)
    db.commit()
    r = client.post(BASE, headers=auth(admin_token), json={"programa_cert_id": p.id, "tipo": "interna",
                                                          "plan": "Alcance y agenda"})
    assert r.status_code == 201, r.text
    a = r.json()["data"]
    assert a["programa_id"] == p.id and a["tipo"] == "interna" and "hallazgos_abiertos" in a
    lista = client.get(BASE, headers=auth(admin_token), params={"ficha": "certificacion",
                                                                "programa_cert_id": p.id}).json()["data"]
    assert [x["id"] for x in lista] == [a["id"]]
    r = client.post(f"{BASE}/{a['id']}/hallazgos", headers=auth(admin_token),
                    json={"tipo": "nc_mayor", "titulo": "Sin copias"})
    assert r.status_code == 201, r.text
    h = r.json()["data"]
    hs = client.get(f"{BASE}/hallazgos", headers=auth(admin_token), params={"ficha": "certificacion",
                                                                          "programa_cert_id": p.id}).json()["data"]
    assert [x["id"] for x in hs] == [h["id"]]
    # Cerrar favorable con la NC mayor abierta: la regla de siempre (la fachada).
    r = client.patch(f"{BASE}/{a['id']}", headers=auth(admin_token), json={"estado": "cerrada", "conclusion": "favorable"})
    assert r.status_code == 409
    r = client.patch(f"{BASE}/{a['id']}", headers=auth(admin_token), json={"estado": "en_curso"})
    assert r.status_code == 200 and r.json()["data"]["estado"] == "en_curso"


# ── 3. Controles de cumplimiento ─────────────────────────────────────────────

def test_controles_de_cumplimiento_y_medidas_de_certificaciones(db):
    from app.services.auditorias.cumplimiento import controles, medir
    from app.services.certificaciones import catalogo
    from app.services.informe_de_cumplimiento import _control
    admin = _preparar(db)
    org = admin.organization_id
    m = medir(db, org)
    assert set(m) == {"programa", "capa", "lpa"}
    salida = {c["id"]: c for c in controles(db, org, _control)}
    assert set(salida) == {"audit_programme_executed", "audit_capa_on_time", "audit_lpa_up_to_date"}
    # Sin auditorías ni acciones: «info» (no se inventa un «cumple»).
    assert all(c["status"] == "info" for c in salida.values())
    assert {"programa_auditoria_interna", "acciones_correctivas_a_tiempo", "lpa_al_dia"} <= set(catalogo.MEDIDAS)
    controles_yaml = yaml.safe_load((REPO / "app" / "data" / "certificaciones" / "controles.yaml").read_text(encoding="utf-8"))
    medidas = {c["clave_comun"]: c["medible_por_plataforma"] for c in controles_yaml}
    assert medidas["auditoria-interna"] == "programa_auditoria_interna"
    assert medidas["no-conformidades-acciones-correctivas"] == "acciones_correctivas_a_tiempo"
    informe = (REPO / "app" / "services" / "informe_de_cumplimiento.py").read_text(encoding="utf-8")
    assert "controles_de_auditorias" in informe
    for lang in ("es", "en", "zh"):
        texto = (REPO / "frontend" / "src" / "i18n" / "langs" / f"{lang}.mjs").read_text(encoding="utf-8")
        for c in salida:
            assert f"informe_control_{c}:" in texto, (lang, c)


def test_la_medida_de_certificaciones_respeta_el_estado_del_control(db):
    from app.services.certificaciones.programas import _medida
    informe = {"controls": [{"id": "audit_programme_executed", "status": "info", "measured": {"audits_done_12m": 0}}]}
    assert _medida(db, "org", "programa_auditoria_interna", informe)[0] == "info"
    assert _medida(db, "org", "lpa_al_dia", informe)[0] == "not_measurable"


# ── 4. Restos de F3 y F5 ─────────────────────────────────────────────────────

def test_quien_propone_el_programa_no_lo_aprueba(client, db, admin_token, pm_token):
    from app.models.billing_reports import SodRule, SodViolation
    _preparar(db)
    r = client.post(f"{BASE}/programas", headers=auth(admin_token), json={"nombre": "Programa 2027", "anio": 2027})
    assert r.status_code == 201, r.text
    pid = r.json()["data"]["id"]
    r = client.post(f"{BASE}/programas/{pid}/estado", headers=auth(admin_token), json={"estado": "aprobado"})
    assert r.status_code == 403 and r.json().get("code") == "aud_sod_proponente_no_aprueba"
    assert db.query(SodViolation).count() >= 1
    # Otra persona lo aprueba.
    r = client.post(f"{BASE}/programas/{pid}/estado", headers=auth(pm_token), json={"estado": "aprobado"})
    assert r.status_code == 200, r.text
    # Si la empresa desactiva la regla, no se aplica.
    r2 = client.post(f"{BASE}/programas", headers=auth(admin_token), json={"nombre": "Otro", "anio": 2027})
    regla = db.query(SodRule).filter(SodRule.action_a == "proponer_programa").one()
    regla.is_active = False
    db.commit()
    r = client.post(f"{BASE}/programas/{r2.json()['data']['id']}/estado", headers=auth(admin_token),
                    json={"estado": "aprobado"})
    assert r.status_code == 200, r.text


def test_regla_sod_sembrada_con_texto_y_una_vez():
    from app.services.grc_sod import DEFAULT_SOD_RULES
    from app.services.textos_de_salida_auditorias import _SOD
    regla = next(r for r in DEFAULT_SOD_RULES if r["action_a"] == "proponer_programa")
    assert regla["action_b"] == "aprobar_programa" and regla["description"] in _SOD
    texto = (REPO / "app" / "services" / "grc_service.py").read_text(encoding="utf-8")
    assert "grc.sod.reglas_auditorias_f6_2026_11" in texto


def test_reprogramar_cambia_fecha_y_ventana(client, db, admin_token):
    _preparar(db)
    pid, _ = _plantilla_publicada(client, admin_token)
    a = _auditoria(client, admin_token, pid, fecha_prevista="2027-03-01", ventana_hasta="2027-03-05")
    r = client.patch(f"{BASE}/{a['id']}", headers=auth(admin_token),
                     json={"fecha_prevista": "2027-03-08", "ventana_hasta": "2027-03-12"})
    assert r.status_code == 200, r.text
    d = r.json()["data"]
    assert d["fecha_prevista"] == "2027-03-08" and d["ventana_hasta"] == "2027-03-12"


def test_calendario_semana_y_arrastre_en_pantalla():
    fe = REPO / "frontend" / "src"
    plan = (fe / "components" / "auditorias" / "Planificacion.tsx").read_text(encoding="utf-8")
    assert "NavegadorDeSemana" in plan and "onDrop" in plan and "draggable" in plan and "Reprogramar" in plan
    kit = (fe / "components" / "ui" / "RejillaPersonaDia.tsx").read_text(encoding="utf-8")
    assert "export function NavegadorDeSemana" in kit and "export function lunesDe" in kit
    for lang in ("es", "en", "zh"):
        texto = (fe / "i18n" / "langs" / f"{lang}.mjs").read_text(encoding="utf-8")
        for k in ("semana_anterior", "semana_siguiente", "pl_vista_semana", "pl_reprogramar", "pl_arrastrar_ayuda",
                  "ext_alcance_plan", "aud_sod_proponente_no_aprueba"):
            assert f"    {k}:" in texto, (lang, k)


def test_imagen_del_estandar_fuera_solo_si_la_usa_esa_auditoria(db):
    from app.core.errores import ErrorDeDominio
    from app.models.auditorias import AudAuditoria
    from app.services.auditorias import externos
    admin = _preparar(db)
    a = AudAuditoria(organization_id=admin.organization_id, codigo="AUD-0900", tipo="calidad", estado="asignada",
                     preguntas_banco={"preguntas": [{"clave": "p1", "imagen_document_id": "doc-del-banco"}]})
    actor = externos.Actor(org=admin.organization_id, tipo="cliente", objeto_id="c1", bloqueo="cliente:c1",
                           clave="cliente:c1:u1", nombre="X")
    try:
        externos.contenido_de_imagen(db, actor, a, "otro-documento")
        raise AssertionError("tenía que dar 404")
    except ErrorDeDominio as e:
        assert e.status_code == 404
    rutas = (REPO / "app" / "api" / "v1" / "endpoints" / "auditorias_externos.py").read_text(encoding="utf-8")
    assert "/externo/{token}/auditorias/{auditoria_id}/imagenes/{document_id}" in rutas
    portal = (REPO / "app" / "api" / "v1" / "endpoints" / "auditorias_portal.py").read_text(encoding="utf-8")
    assert portal.count("/imagenes/{document_id}") == 2
    ejecutor = (REPO / "frontend" / "src" / "components" / "auditorias" / "EjecutorExterno.tsx").read_text(encoding="utf-8")
    assert "verImagen" in ejecutor and "urlImagen" in ejecutor


def test_enlace_por_plan_desde_la_pantalla():
    texto = (REPO / "frontend" / "src" / "components" / "auditorias" / "Externos.tsx").read_text(encoding="utf-8")
    assert "plan_id: plan" in texto and "ext_alcance_plan" in texto


# ── GRC, BPM y documentación ─────────────────────────────────────────────────

def test_bpm_y_documentacion():
    from app.services.bpmn_process_service import PROCESS_CATALOGUE
    claves = {p["key"]: p for p in PROCESS_CATALOGUE}
    assert any("no lo aprueba" in s for s in claves["audit_program"]["steps"])
    assert len(claves["audit_program"]["steps"]) == 8 and len(claves["layered_process_audit"]["steps"]) == 7
    doc = (REPO / "docs" / "AUDITORIAS.md").read_text(encoding="utf-8")
    assert "## 15. F6" in doc
    motor = (REPO / "docs" / "MOTOR_ANALITICO.md").read_text(encoding="utf-8")
    assert "auditorias_cumplimiento_plan" in motor
