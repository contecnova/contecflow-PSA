"""Duplicados de los bloques 1 y 2 (docs/propuestas/DUPLICADOS.md, 30-11-2026).

Cada test lleva el id de su ficha. Los de «vigilante» fallan si vuelve a aparecer
la copia; los de comportamiento fijan lo que se arregló.
"""
from __future__ import annotations

import ast
import re
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.core import timeutil
from tests.conftest import auth

pytestmark = pytest.mark.usefixtures("reloj_fijo")

RAIZ = Path(__file__).resolve().parents[1]
APP = RAIZ / "app"


def _fuente(rel: str) -> str:
    return (RAIZ / rel).read_text(encoding="utf-8")


def _ficheros_py():
    return [p for p in APP.rglob("*.py") if "__pycache__" not in p.parts]


# ═══ D-06: una sola puerta de alta de imputaciones ═══════════════════════════

def test_d06_el_importador_no_construye_imputaciones_a_mano():
    # PENDIENTE 99: el importador es el de Excel (la importación CSV antigua se retiró).
    s = _fuente("app/services/importacion/imputaciones.py")
    assert "Imputation(" not in s
    assert "crear_imputacion_validada" in s
    assert not (APP / "services" / "billing_reports_service" / "importacion.py").exists()


def test_d06_el_cronometro_usa_el_tope_diario_comun():
    s = _fuente("app/services/imputation_service/cronometro.py")
    assert "func.sum(Imputation.hours)" not in s
    assert "comprobar_tope_diario" in s
    from app.services.imputation_service import alta
    assert alta.TOPE_DIARIO_HORAS == 24


def _proyecto_d06(db):
    """Un proyecto de la empresa de los tests (la base de los tests empieza sin proyectos)."""
    from app.models.project import Project, ProjectStatus, ProjectType
    from app.models.user import User
    proyecto = db.query(Project).first()
    if proyecto is None:
        proyecto = Project(organization_id=db.get(User, "admin-test-id").organization_id, code="PRJ-D06",
                           name="Proyecto D-06", project_type=ProjectType.consulting, status=ProjectStatus.active,
                           created_by="admin-test-id")
        db.add(proyecto)
        db.commit()
    return proyecto


def _xlsx_de_imputacion(proyecto: str, fecha: str, horas) -> bytes:
    """PENDIENTE 99: la importación es desde Excel; cabeceras por su clave (el motor también acepta los títulos)."""
    from io import BytesIO

    from openpyxl import Workbook
    libro = Workbook()
    libro.active.append(["fecha", "proyecto", "horas", "descripcion"])
    libro.active.append([fecha, proyecto, horas, "x"])
    salida = BytesIO()
    libro.save(salida)
    return salida.getvalue()


def _errores_de_la_fila(r) -> set[str]:
    return {e["code"] for e in r.json()["data"]["filas"][0]["errores"]}


def test_d06_el_importador_rechaza_la_fila_por_las_reglas_del_alta(client, admin_token, db):
    """Una fila con más de 24 h no entra: la vista previa aplica el tope del alta y confirmar no guarda nada."""
    proyecto = _proyecto_d06(db)
    contenido = _xlsx_de_imputacion(proyecto.code, timeutil.today().isoformat(), 30)
    xlsx = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    r = client.post("/api/v1/imputations/import/preview", files={"file": ("imp.xlsx", contenido, xlsx)},
                    headers=auth(admin_token))
    assert r.status_code == 200, r.text
    assert "imputar_mas_de_24h" in _errores_de_la_fila(r)
    r = client.post("/api/v1/imputations/import/confirm", files={"file": ("imp.xlsx", contenido, xlsx)},
                    headers=auth(admin_token))
    assert r.status_code == 422 and r.json().get("code") == "importar_hay_errores", r.text


def test_d06_el_importador_rechaza_fecha_futura_de_quien_no_es_admin(client, dev_token, db):
    from datetime import timedelta
    proyecto = _proyecto_d06(db)
    futura = (timeutil.today() + timedelta(days=30)).isoformat()
    r = client.post("/api/v1/imputations/import/preview",
                    files={"file": ("imp.xlsx", _xlsx_de_imputacion(proyecto.code, futura, 2),
                                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
                    headers=auth(dev_token))
    assert r.status_code == 200, r.text
    assert "imputar_fecha_futura" in _errores_de_la_fila(r)


# ═══ D-21: coste anual de ALM con conversión de moneda ═══════════════════════

def test_d21_el_importe_de_la_aprobacion_se_convierte_a_la_moneda_de_la_empresa(monkeypatch):
    import app.services.currency_rates_service as divisas
    from app.services import alm_costes
    monkeypatch.setattr(alm_costes._pe, "moneda_de_empresa", lambda *a, **k: "EUR")
    monkeypatch.setattr(divisas, "tipo_o_aviso", lambda db, de, a, fecha: 0.5 if (de, a) == ("USD", "EUR") else 1.0)
    lic = SimpleNamespace(annual_cost=1000.0, contract=SimpleNamespace(currency="USD"), contract_id="c1",
                          type="subscription", purchase_price=None, amortization_months=None,
                          metric="named_user", total_seats=10, organization_id="org")
    # 1000 USD/año entre 10 asientos × 2 = 200 USD = 100 EUR (antes 200, sin convertir).
    assert alm_costes.coste_anual_estimado(None, lic, None, 2) == pytest.approx(100.0)


def test_d21_asignaciones_no_tiene_calculo_propio():
    s = _fuente("app/services/alm_asignaciones.py")
    assert "total_seats" not in s[s.index("def _coste_anual_estimado"):s.index("def _activar")]


# ═══ D-13: una sola API de mensajería ═══════════════════════════════════════

def test_d13_no_hay_dos_send_slack_message():
    definiciones = [p for p in _ficheros_py() if re.search(r"^def send_slack_message\(", p.read_text(encoding="utf-8"), re.M)]
    assert [p.relative_to(RAIZ).as_posix() for p in definiciones] == ["app/services/integrations.py"]


@pytest.mark.parametrize("rel", [
    "app/services/scheduled_reports.py",
    "app/services/bi_report_delivery_service.py",
    "app/api/v1/endpoints/slack_block_kit.py",
    "app/api/v1/endpoints/m365.py",
    "app/services/slack_service.py",
])
def test_d13_los_emisores_pasan_por_integrations(rel):
    s = _fuente(rel)
    assert "enviar_a_webhook(" not in s, f"{rel} vuelve a enviar a Slack/Teams por su cuenta"


# ═══ D-05: numeración común ═════════════════════════════════════════════════

def _sin_secuencias(db, entidad: str):
    from app.db.session import sin_filtro_de_tenant
    from app.models.advanced_config import NumberingSequence
    with sin_filtro_de_tenant(db):
        db.query(NumberingSequence).filter(NumberingSequence.entity == entidad).delete(synchronize_session=False)
        db.flush()


def _proyecto(db, org: str, code: str):
    from app.models.project import Project, ProjectStatus, ProjectType
    db.add(Project(organization_id=org, code=code, name=f"P {code}", project_type=ProjectType.consulting,
                   status=ProjectStatus.active, created_by="admin-test-id"))
    db.flush()


def test_d05_secuencia_nueva_con_prj_0001_da_prj_0002(db, seed_multitenant):
    """Reproduce el 500 de «contecflow como proveedor»: la empresa ya tenía PRJ-0001 y no había secuencia."""
    from app.db.contexto_de_tenant import con_empresa
    from app.services.numbering import PREFIJO_PROYECTO, next_numbered_code
    _sin_secuencias(db, "project")
    with con_empresa(db, "org-a-test"):
        _proyecto(db, "org-a-test", "PRJ-0001")
        assert next_numbered_code(db, "project", prefix=PREFIJO_PROYECTO, padding=4) == "PRJ-0002"


def test_d05_un_codigo_ya_ocupado_se_salta(db, seed_multitenant):
    from app.db.contexto_de_tenant import con_empresa
    from app.services.numbering import PREFIJO_PROYECTO, next_numbered_code
    _sin_secuencias(db, "project")
    with con_empresa(db, "org-a-test"):
        assert next_numbered_code(db, "project", prefix=PREFIJO_PROYECTO, padding=4) == "PRJ-0001"
        _proyecto(db, "org-a-test", "PRJ-0002")          # alta a mano / semilla / importación
        assert next_numbered_code(db, "project", prefix=PREFIJO_PROYECTO, padding=4) == "PRJ-0003"


def test_d05_dos_empresas_numeran_por_separado(db, seed_multitenant):
    from app.db.contexto_de_tenant import con_empresa
    from app.services.numbering import PREFIJO_PROYECTO, next_numbered_code
    _sin_secuencias(db, "project")
    with con_empresa(db, "org-a-test"):
        _proyecto(db, "org-a-test", "PRJ-0007")
        assert next_numbered_code(db, "project", prefix=PREFIJO_PROYECTO, padding=4) == "PRJ-0008"
    with con_empresa(db, "org-b-test"):
        assert next_numbered_code(db, "project", prefix=PREFIJO_PROYECTO, padding=4) == "PRJ-0001"


def test_d05_siguiente_codigo_tambien_salta_ocupados(db, seed_multitenant):
    from app.db.contexto_de_tenant import con_empresa
    from app.services.numbering import siguiente_codigo
    _sin_secuencias(db, "prueba_d05")
    usados = {"T-002"}
    with con_empresa(db, "org-a-test"):
        assert siguiente_codigo(db, "prueba_d05", prefijo="T-", relleno=3, maximo_existente=lambda: 0,
                                existe=usados.__contains__) == "T-001"
        assert siguiente_codigo(db, "prueba_d05", prefijo="T-", relleno=3, maximo_existente=lambda: 0,
                                existe=usados.__contains__) == "T-003"


#: Ordinales dentro de su padre (no códigos de empresa): orden de páginas, versión de un
#: documento, paso de una aprobación... No se numeran con la secuencia de empresa.
_ORDINALES = ("sort_order", "orden", "version_num", "step_order", ".order", "x.numero", "espera",
              "reinicio", "open_tickets", "open_tasks")

#: Excepciones medidas, con su razón.
_EXCEPCIONES = {
    # Número de asiento dentro del fichero que se exporta al ERP (no es un código guardado de una
    # entidad: evita los ya usados en el propio fichero).
    "app/services/clientes_internos/cargos.py",
    # Referencia del informe de cumplimiento SLA de un periodo (AAAA-MM): una por periodo, no un código correlativo.
    "app/services/portal_servicio/cumplimiento.py",
}

#: Siembra de la demo de 10 años: genera en bloque, sobre una base recién creada, los códigos
#: de los años pasados con su propio contador (`ctx.siguiente`). No da de alta entidades vivas,
#: así que no compite con la secuencia de empresa.
_SIEMBRA_HISTORIA = "app/db/seed_parts/historia/"


def test_d05_vigilante_no_hay_numeraciones_fuera_de_la_comun():
    patrones = [
        re.compile(r"(max|count)\(.*\)\s*(or 0\s*)?\)?\s*\+\s*1\b"),
        re.compile(r"-\{[a-z_]+:0[3-6]d\}"),
        re.compile(r"f[\"'][A-Z]{2,6}-\{[a-z_]+(:0\d+d)?\}"),
    ]
    hallados = []
    for p in _ficheros_py():
        rel = p.relative_to(RAIZ).as_posix()
        if rel == "app/services/numbering.py" or rel in _EXCEPCIONES or rel.startswith(_SIEMBRA_HISTORIA):
            continue
        for n, linea in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            codigo = linea.split("#", 1)[0]
            if "`" in codigo or '"""' in codigo:
                continue
            if any(pat.search(codigo) for pat in patrones) and not any(o in codigo for o in _ORDINALES):
                hallados.append(f"{rel}:{n}: {linea.strip()}")
    assert not hallados, ("numeración propia fuera de `numbering` (usa next_numbered_code / "
                          "siguiente_codigo):\n" + "\n".join(hallados))


# ═══ D-07 y D-09: una sola definición ═══════════════════════════════════════

@pytest.mark.parametrize("endpoint,esquema,nombres", [
    ("app.api.v1.endpoints.sprints", "app.schemas.sprints", ("SprintCreate", "SprintUpdate", "ReorderBacklog", "AddTasksToSprint")),
    ("app.api.v1.endpoints.portfolio", "app.schemas.portfolio", ("PortfolioIn", "PortfolioProjectIn")),
    ("app.api.v1.endpoints.nps", "app.schemas.nps", ("NPSCreate", "HealthSnapshotCreate")),
])
def test_d09_los_endpoints_usan_los_esquemas_de_app_schemas(endpoint, esquema, nombres):
    import importlib
    ep, sc = importlib.import_module(endpoint), importlib.import_module(esquema)
    for n in nombres:
        assert getattr(ep, n) is getattr(sc, n), f"{endpoint}.{n} vuelve a ser una copia"


def test_d07_semantic_engine_no_tiene_su_copia_de_miembros():
    s = _fuente("app/services/semantic_engine_service.py")
    cuerpo = s[s.index("def get_project_member_ids"):s.index("def list_profiles_with_users")]
    # Desde la 156 el import está en la cabecera: la función delega en la consulta común de `tasks.queries`.
    from app.services import semantic_engine_service as sem
    from app.services.tasks import queries
    assert sem._comun is queries.get_project_member_ids and "_comun(" in cuerpo and "ProjectMember" not in cuerpo


# ═══ D-08 y D-11: un prefijo por router; obsoletas fuera de OpenAPI ═════════

def test_d08_openapi_sin_montajes_dobles_ni_rutas_obsoletas():
    from app.main import app
    rutas = set(app.openapi()["paths"])
    assert not any(r.startswith("/api/v1/ai-modules/") or r.startswith("/api/v1/ai-chat/") for r in rutas)
    assert not any(r.startswith("/api/v1/automation-workflows") for r in rutas)
    assert "/api/v1/automations" in rutas or "/api/v1/automations/" in rutas
    for obsoleta in ("/api/v1/advanced-config/rate-tables", "/api/v1/advanced-config/task-types",
                     "/api/v1/advanced-config/vacation-policies", "/api/v1/bookings/gantt-leveling"):
        assert obsoleta not in rutas


def test_d08_los_alias_obsoletos_ya_no_existen(client, admin_token):
    """Retirados el 08-12-2026 tras una versión avisando (PENDIENTE 33, docs/integraciones/RUTAS_OBSOLETAS.md)."""
    for ruta in ("/api/v1/automation-workflows", "/api/v1/ai-modules/kb", "/api/v1/ai-chat/ai/conversations",
                 "/api/v1/advanced-config/task-types", "/api/v1/advanced-config/vacation-policies",
                 "/api/v1/bookings/sla-schedules", "/api/v1/certificaciones/auditorias"):
        # 405: la ruta casa con otra del router por método distinto (p. ej. /bookings/{id}); sin GET igual.
        assert client.get(ruta, headers=auth(admin_token)).status_code in (404, 405), ruta
    assert client.get("/api/v1/automations", headers=auth(admin_token)).status_code == 200


def test_d08_el_frontend_no_llama_a_los_prefijos_obsoletos():
    core = _fuente("frontend/src/services/api/_core.ts")
    assert "'/ai-modules/" not in core and "`/ai-modules/" not in core
    assert "api.get('/automation-workflows')" not in core


# ═══ D-23, D-24 y D-25 ══════════════════════════════════════════════════════

def test_d23_bi_no_tiene_prophet_ni_z_propios():
    bi = _fuente("app/services/bi_intelligence_service.py")
    assert "from prophet import" not in bi and "Prophet(" not in bi
    est = _fuente("app/services/bi_smart_alerts/statistics.py")
    assert "z_frente_a" in est and "z_robusto_frente_a" in est


def test_d23_el_z_de_las_alertas_es_el_del_motor():
    from app.services.analitica.explicar.anomalias import z_frente_a
    from app.services.bi_smart_alerts.statistics import _z_score
    base = [10.0, 12.0, 11.0, 13.0]
    assert _z_score(base, 20.0) == pytest.approx(z_frente_a(base, 20.0))
    assert _z_score([5.0], 9.0) == 0.0


def test_d24_los_relojes_de_espera_estan_en_el_planificador_comun():
    from app.services.flujos_comunes.reloj import RELOJES
    from app.worker import TAREAS_POR_FILA, celery_app
    tareas = {e["task"] for e in celery_app.conf.beat_schedule.values()}
    # D-01 (FLUJOS_EN_BPM P1): los relojes de espera van en el reloj común de flujos (`flujos-reloj`).
    assert "app.worker.flujos_reloj" in tareas and "app.worker.colaboracion_purgar_suscripciones_push" in tareas
    anteriores = {r.tarea_anterior for r in RELOJES}
    for t in ("app.worker.sd_flujos_despertar_esperas", "app.worker.automatizaciones_procesar_cola_de_flujos"):
        assert t in anteriores
    assert "app.worker.sd_flujos_despertar_esperas" in TAREAS_POR_FILA
    s = _fuente("app/services/collaboration/_scheduler.py")
    assert "tick_waiting(" not in s and "purge_stale_subscriptions" not in s


def test_d25_una_sola_paginacion():
    assert not (APP / "services" / "pagination_service.py").exists()
    for p in _ficheros_py():
        assert "pagination_service" not in p.read_text(encoding="utf-8").replace("`pagination_service.paginate_query`", ""), p


def test_d25_paginar_y_exponer_pone_las_cabeceras(db):
    from app.core.paginacion import paginar_y_exponer
    from app.models.user import User
    respuesta = SimpleNamespace(headers={})
    pagina = paginar_y_exponer(db.query(User).order_by(User.id), 1, 2, respuesta)
    assert len(pagina.items) <= 2 and respuesta.headers["X-Total-Count"] == str(pagina.total)
    assert respuesta.headers["X-Page"] == "1" and respuesta.headers["X-Page-Size"] == "2"


def test_ast_valido():
    for rel in ("app/services/numbering.py", "app/services/integrations.py", "app/worker.py"):
        ast.parse(_fuente(rel))
