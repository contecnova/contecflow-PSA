"""Duplicados, lote B (01-12-2026): D-11, D-29 resto, D-17, D-16 resto y D-32.

docs/propuestas/DUPLICADOS.md. Migraciones 250 (D-29), 251 (D-17), 253 (D-16) y 254 (D-32).
Sin ejecutar al escribirlos (orden de la ronda): van en la prueba general.
"""
from __future__ import annotations

import hashlib
import hmac
import importlib.util
import json
from pathlib import Path

from tests.conftest import auth

REPO = Path(__file__).resolve().parents[1]
VERSIONES = REPO / "alembic" / "versions"
MIGRACIONES = {
    "250_estados_de_tarea_un_modelo": "244_etiquetas_comunes",
    "251_webhooks_entrantes_comunes": "250_estados_de_tarea_un_modelo",
    "253_secretos_de_conexiones_en_almacen_comun": "252_bandeja_comun_de_avisos",
    "254_riesgo_de_proyecto_unico": "253_secretos_de_conexiones_en_almacen_comun",
}


def _modulo(nombre: str):
    spec = importlib.util.spec_from_file_location(nombre, VERSIONES / f"{nombre}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


# ── Migraciones ──────────────────────────────────────────────────────────────

def test_migraciones_encadenadas_y_autonomas():
    for nombre, anterior in MIGRACIONES.items():
        m = _modulo(nombre)
        assert m.revision == nombre and m.down_revision == anterior, nombre
        fuente = (VERSIONES / f"{nombre}.py").read_text(encoding="utf8")
        assert "from app.services" not in fuente and "import app.services" not in fuente, nombre
        assert hasattr(m, "upgrade") and hasattr(m, "downgrade"), nombre


def test_una_sola_cabeza():
    import re
    # Con o sin anotación de tipo (`down_revision: Union[str, None] = ...`, como 086, 097, 162 o 171).
    es_revision = re.compile(r"^revision(\s*:[^=]*)?\s*=")
    es_anterior = re.compile(r"^down_revision(\s*:[^=]*)?\s*=")
    revisiones, anteriores = set(), set()
    for f in VERSIONES.glob("*.py"):
        texto = f.read_text(encoding="utf8")
        for linea in texto.splitlines():
            if es_revision.match(linea):
                revisiones.add(linea.split("=", 1)[1].strip().strip("\"'"))
            elif es_anterior.match(linea):
                valor = linea.split("=", 1)[1].strip()
                for parte in valor.strip("()").split(","):
                    parte = parte.strip().strip("\"'")
                    if parte and parte != "None":
                        anteriores.add(parte)
    assert len(revisiones - anteriores) == 1, revisiones - anteriores


def test_las_destructivas_estan_declaradas():
    despliegue = (REPO / "docs" / "DESPLIEGUE.md").read_text(encoding="utf8")
    convencion = (REPO / "alembic" / "NAMING_CONVENTION.md").read_text(encoding="utf8")
    for nombre in ("250_estados_de_tarea_un_modelo", "251_webhooks_entrantes_comunes",
                   "253_secretos_de_conexiones_en_almacen_comun"):
        assert nombre in despliegue and nombre in convencion, nombre


# ── D-11 ─────────────────────────────────────────────────────────────────────

def test_d11_ruta_y_calculo_retirados(client, admin_token):
    from app.services import capacity_planning_service as cps
    assert not hasattr(cps, "get_gantt_leveling") and not hasattr(cps, "_propuestas_para")
    assert client.get("/api/v1/bookings/gantt-leveling", headers=auth(admin_token)).status_code in (404, 405, 422)
    assert "gantt-leveling" in (REPO / "docs" / "integraciones" / "RUTAS_OBSOLETAS.md").read_text(encoding="utf8")


# ── D-29 ─────────────────────────────────────────────────────────────────────

def test_d29_el_catalogo_son_estados_sin_proyecto(db):
    from app.models.custom_fields import WorkflowState
    from app.services.settings_service.catalogos import create_task_status, get_task_statuses
    estados = get_task_statuses(db)
    assert estados and all(e.project_id is None for e in estados)
    nuevo = create_task_status({"value": "qa_lote_b", "label": "QA", "color": "#123456", "is_default": False,
                                "sort_order": 9}, db)
    fila = db.get(WorkflowState, nuevo.id)
    assert fila.project_id is None and fila.name == "QA" and fila.label == "QA"


def test_d29_custom_task_statuses_ya_no_existe():
    import app.models as modelos
    from app.db.base import Base
    assert "custom_task_statuses" not in Base.metadata.tables
    assert not hasattr(modelos, "CustomTaskStatus")


def test_d29_el_flujo_enlaza_cada_estado_con_su_catalogo(client, admin_token, db):
    from app.models.custom_fields import WorkflowState
    from app.models.project import Project
    p = db.query(Project).first()
    if p is None:
        return
    db.query(WorkflowState).filter(WorkflowState.project_id == p.id).delete()
    db.commit()
    from app.services.custom_fields_service import init_default_workflow
    init_default_workflow(p.id, db)
    estados = db.query(WorkflowState).filter(WorkflowState.project_id == p.id).all()
    assert estados and all(e.catalogo_id for e in estados)
    catalogo = {c.id for c in db.query(WorkflowState).filter(WorkflowState.project_id.is_(None))}
    assert {e.catalogo_id for e in estados} <= catalogo


# ── D-17 ─────────────────────────────────────────────────────────────────────

def test_d17_firma_comun():
    from app.services.webhooks_entrantes import firma
    cuerpo = b'{"a": 1}'
    buena = "sha256=" + hmac.new(b"clave", cuerpo, hashlib.sha256).hexdigest()
    assert firma.verificar_hmac("clave", cuerpo, buena, prefijo="sha256=")
    assert not firma.verificar_hmac("otra", cuerpo, buena, prefijo="sha256=")
    assert not firma.verificar_hmac(None, cuerpo, buena, prefijo="sha256=")
    assert firma.verificar_token("t", " t ") and not firma.verificar_token("", "")
    assert firma.alguna_igual("x", ["y", "x"]) and not firma.alguna_igual("x", [])


def test_d17_un_solo_registro_de_webhooks_entrantes():
    from app.db.base import Base
    import app.models  # noqa: F401
    tablas = set(Base.metadata.tables)
    assert {"webhooks_entrantes", "webhooks_entrantes_recepciones"} <= tablas
    assert not {"webhook_triggers", "webhook_trigger_logs", "collaboration_webhooks"} & tablas


def test_d17_el_disparador_anota_la_llamada_y_la_audita(client, db):
    from app.models.enterprise import AuditLog
    from app.models.webhooks_entrantes import WebhookEntrante, WebhookEntranteRecepcion
    db.add(WebhookEntrante(id="wt-lote-b", destino="flujo", name="E", slug="lote-b", secret="s3", organization_id="1"))
    db.commit()
    cuerpo = b'{"x": 1}'
    cab = {"X-Contecflow-Signature": "sha256=" + hmac.new(b"s3", cuerpo, hashlib.sha256).hexdigest(),
           "X-Contecflow-Delivery": "entrega-1", "Content-Type": "application/json"}
    assert client.post("/api/v1/webhooks/fire/lote-b", content=cuerpo, headers=cab).status_code == 200
    # Reenvío con el mismo id de entrega: no se anota dos veces.
    client.post("/api/v1/webhooks/fire/lote-b", content=cuerpo, headers=cab)
    filas = db.query(WebhookEntranteRecepcion).filter(WebhookEntranteRecepcion.webhook_id == "wt-lote-b").all()
    assert len(filas) == 1 and filas[0].proveedor == "disparador"
    assert db.query(AuditLog).filter(AuditLog.resource == "webhook.entrante",
                                     AuditLog.resource_id == "wt-lote-b").count() >= 1
    # Firma mala: 401 y queda anotada como rechazada.
    malo = {**cab, "X-Contecflow-Signature": "sha256=00", "X-Contecflow-Delivery": "entrega-2"}
    assert client.post("/api/v1/webhooks/fire/lote-b", content=cuerpo, headers=malo).status_code == 401
    assert db.query(WebhookEntranteRecepcion).filter(WebhookEntranteRecepcion.webhook_id == "wt-lote-b",
                                                     WebhookEntranteRecepcion.status == "rechazada").count() == 1


def test_d17_un_fallo_queda_para_reintentar_y_el_reintento_lo_procesa(db, monkeypatch):
    from app.models.webhooks_entrantes import WebhookEntrante
    from app.services.webhooks_entrantes import recepciones
    db.add(WebhookEntrante(id="wt-reintento", destino="flujo", name="R", slug="reintento", secret="s",
                           workflow_id=None, organization_id="1"))
    db.commit()
    w = db.get(WebhookEntrante, "wt-reintento")
    rec, dup = recepciones.anotar(db, proveedor="prueba_reintento", organization_id="1", webhook=w, cuerpo="{}",
                                  status=recepciones.PENDIENTE)
    assert rec is not None and not dup
    llamadas = []

    def falla(_db, _rec):
        llamadas.append(1)
        raise RuntimeError("caído")
    recepciones._PROCESADORES["prueba_reintento"] = falla
    try:
        assert recepciones.procesar(db, rec) is False
        db.refresh(rec)
        assert rec.status == recepciones.ERROR and rec.siguiente_intento_at is not None
        recepciones._PROCESADORES["prueba_reintento"] = lambda _db, _rec: llamadas.append(2)
        rec.siguiente_intento_at = rec.received_at
        db.commit()
        recepciones.reintentar_pendientes(db)
        db.refresh(rec)
        assert rec.status == recepciones.OK and rec.intentos == 2 and llamadas == [1, 2]
    finally:
        recepciones._PROCESADORES.pop("prueba_reintento", None)


def test_d17_proveedor_reenvia_y_no_se_duplica(db):
    from app.services.webhooks_entrantes import procesar_de_proveedor
    hechas = []
    for _ in range(2):
        procesar_de_proveedor(db, proveedor="github", organization_id="1", id_externo="entrega-x",
                              cuerpo="{}", funcion=lambda: hechas.append(1))
    assert hechas == [1]


def test_d17_retencion_de_las_recepciones():
    from app.db.bloqueo_legal import TIPOS
    assert "webhooks_entrantes_recepciones" in TIPOS
    for idioma in ("es", "en", "zh"):
        texto = (REPO / "frontend" / "src" / "i18n" / "langs" / f"{idioma}.mjs").read_text(encoding="utf8")
        assert "retencion_tipo_webhooks_entrantes_recepciones" in texto, idioma


# ── D-16 ─────────────────────────────────────────────────────────────────────

def test_d16_secretos_de_una_conexion_en_el_almacen_comun(db):
    from app.models.cab import IntegrationConfig
    from app.models.settings import IntegrationCredential
    from app.services import integration_credentials_service as cred
    fila = IntegrationConfig(integration_type="slack", name="s", organization_id="1")
    db.add(fila)
    db.flush()
    cred.guardar_config_de_conexion(db, fila, {"webhook_url": "https://hooks.example/x", "canal": "#a",
                                               "anidado": {"api_key": "k1"}})
    db.commit()
    assert "hooks.example" not in (fila.config or "") and "k1" not in (fila.config or "")
    assert json.loads(fila.config) == {"canal": "#a", "anidado": {}}
    assert cred.config_de_conexion(db, fila) == {"webhook_url": "https://hooks.example/x", "canal": "#a",
                                                 "anidado": {"api_key": "k1"}}
    filas = db.query(IntegrationCredential).filter(IntegrationCredential.conexion_id == fila.id).all()
    assert filas and all(f.value is None and f.value_encrypted for f in filas)
    # Las de conexión no salen en el formulario de credenciales de la empresa.
    assert all(i["provider"] not in cred.PROVEEDORES_DE_CONEXION for i in cred.list_providers())


def test_d16_columnas_de_secretos_retiradas():
    from app.db.base import Base
    import app.models  # noqa: F401
    t = Base.metadata.tables
    assert "access_token" not in t["integration_configs"].c and "refresh_token" not in t["integration_configs"].c
    assert "jira_api_token_enc" not in t["sd_jira_configs"].c
    assert "access_token_enc" not in t["collaboration_integrations"].c
    assert "encrypted_config" not in t["integration_instances"].c
    assert "nvd_api_key" not in t["sw_config"].c and "ghsa_token" not in t["sw_config"].c
    assert "conexion_id" in t["integration_credentials"].c


# ── D-32 ─────────────────────────────────────────────────────────────────────

def test_d32_semaforo_unico_es_el_peor_de_los_dos():
    from app.services.riesgo_de_proyecto import peor
    assert peor("low", "high") == "high" and peor("critical", "medium") == "critical"
    assert peor("medium", None) == "medium" and peor(None, None) is None


def test_d32_una_fuente_para_las_dos_pestanas(db, monkeypatch):
    from app.models.project import Project
    from app.services import ml_trainer
    from app.services import riesgo_de_proyecto as r
    p = db.query(Project).first()
    if p is None:
        return
    monkeypatch.setattr(ml_trainer, "predict_project", lambda *a, **k: {
        "risk_level": "critical", "cost_overrun_prob": 0.9, "schedule_overrun_prob": 0.4, "used_heuristic": True})
    datos = r.vigente(db, p, refrescar=True)
    assert datos["prevision"]["nivel"] == "critical" and datos["nivel"] == "critical"
    fila = r.ultima(db, p.id)
    assert fila.nivel == "critical" and fila.prevision_nivel == "critical"
    # La pestaña de previsión lee la misma fila (no recalcula por su lado).
    monkeypatch.setattr(ml_trainer, "predict_project", lambda *a, **k: (_ for _ in ()).throw(AssertionError))
    resumen = ml_trainer.portfolio_risk_summary(db, p.organization_id, is_superadmin=True)
    assert set(resumen["risk_counts"]) >= {"critical", "high", "medium", "low"}
