"""Duplicados del bloque 4 (docs/propuestas/DUPLICADOS.md D-14, D-15, D-36, D-37; 30-11-2026).

Cada test lleva el id de su ficha. Los de «vigilante» fallan si vuelve a aparecer
la copia; los de comportamiento fijan lo que se arregló. Escritos sin ejecutar
(regla del encargo: prueba general al final).
"""
from __future__ import annotations

import importlib.util
import json
import re
from pathlib import Path
from types import SimpleNamespace

import pytest

RAIZ = Path(__file__).resolve().parents[1]
FRONT = RAIZ / "frontend" / "src"
ORG = "1"


def _fuente(rel: str) -> str:
    return (RAIZ / rel).read_text(encoding="utf-8")


def _ticket(db, **kw):
    from app.models.service_desk import Ticket
    datos = dict(number="INC-8401", ticket_type="incident", title="t", description="d",
                 organization_id=ORG, priority="p3_medium")
    datos.update(kw)
    t = Ticket(**datos)
    db.add(t)
    db.commit()
    return t


# ═══ D-14: Service Desk, una función por capacidad ═══════════════════════════

def test_d14_asignacion_un_solo_orquestador():
    """Alta, botón de auto-asignar, recomendación y explicación pasan por `asignacion`."""
    assert "asignacion import" in _fuente("app/services/service_desk/ticket_creation_service.py")
    assert "elegir(db, ticket, members)" in _fuente("app/services/service_desk/workload_service.py")
    assert "elegir(db, ticket, members)" in _fuente("app/services/service_desk/incident_assignment_service.py")
    # El cuarto puntuador (40/30/30) ya no existe.
    assert "def score_agent_for_ticket(" not in _fuente("app/services/service_desk/workload_service.py")
    assert "score_agent_for_ticket" not in _fuente("app/services/service_desk/ticket_read_service.py")
    # La recomendación no vuelve a leer los agentes de todas las empresas.
    assert "db.query(AgentGroupMember).all()" not in _fuente(
        "app/services/service_desk/incident_assignment_service.py")


def test_d14_el_mejor_del_ranking_prefiere_al_disponible():
    from app.services.service_desk.asignacion import mejor_del_ranking
    assert mejor_del_ranking([]) is None
    ranking = [{"user_id": "a", "available": False}, {"user_id": "b", "available": True}]
    assert mejor_del_ranking(ranking) == "b"
    assert mejor_del_ranking([{"user_id": "a", "available": False}]) == "a"


def test_d14_el_semantico_manda_si_esta_activo(db, monkeypatch):
    from app.services.service_desk import asignacion
    t = _ticket(db, number="INC-8402")
    monkeypatch.setattr(asignacion, "sugerencia_semantica", lambda db, ticket, ids: "u2")
    monkeypatch.setattr("app.services.service_desk.ml_routing_service.get_routing_candidates",
                        lambda db, ticket, miembros: [{"user_id": "u1", "available": True, "composite_score": 0.9}])
    miembros = [SimpleNamespace(user_id="u1"), SimpleNamespace(user_id="u2")]
    d = asignacion.elegir(db, t, miembros)
    assert (d["user_id"], d["metodo"]) == ("u2", asignacion.METODO_SEMANTICO)
    monkeypatch.setattr(asignacion, "sugerencia_semantica", lambda db, ticket, ids: None)
    d = asignacion.elegir(db, t, miembros)
    assert (d["user_id"], d["metodo"]) == ("u1", asignacion.METODO_ENRUTADO)


def test_d14_sin_empresa_no_hay_candidatos(db):
    from app.services.service_desk.asignacion import candidatos
    t = SimpleNamespace(organization_id=None, assigned_group_id=None)
    db.info.pop("organization_id", None)
    assert candidatos(db, t) == []


def test_d14_una_sola_confianza_de_auto_resolucion(db, monkeypatch):
    """El agente autónomo y la explicación leen la misma confianza que la auto-resolución con IA."""
    from app.services.service_desk import ai_auto_resolution_service as air
    from app.services.service_desk import incident_intelligence_service as ii
    monkeypatch.setattr(ii, "_get_top_kb_similarity", lambda db, q, **kw: (0.5, "kb-1"))
    monkeypatch.setattr(air, "_get_historical_success_rate", lambda db, t: 50.0)
    t = _ticket(db, number="INC-8403", title="La impresora no imprime")
    conf = air.confianza_de_auto_resolucion(db, t)["confianza"]
    assert conf == pytest.approx(0.5)            # 50*0,6 + 50*0,4
    assert air._composite_confidence(0.99, db, t) == pytest.approx(conf)
    assert ii.score_auto_resolution(db, t)["score"] == pytest.approx(conf * 100)
    assert "urgency_factor" not in ii.score_auto_resolution(db, t)


@pytest.mark.parametrize("prioridad,texto,bloqueo", [
    ("p1_critical", "La impresora no imprime", "p1"),
    ("p3_medium", "Creo que es phishing", "seguridad"),
    ("p3_medium", "La impresora no imprime", None),
])
def test_d14_la_ia_tampoco_resuelve_sola_un_p1_ni_seguridad(db, prioridad, texto, bloqueo):
    from app.services.service_desk.ai_auto_resolution_service import bloqueo_de_auto_resolucion
    t = _ticket(db, number=f"INC-84{len(texto)}{prioridad[1]}", priority=prioridad, title=texto, description=texto)
    assert bloqueo_de_auto_resolucion(t) == bloqueo


def test_d14_el_riesgo_del_cambio_es_uno_y_la_ia_no_lo_pisa():
    s = _fuente("app/api/v1/endpoints/service_desk/misc.py")
    assert "cr.auto_risk_score = float(assessment" not in s
    assert "score_and_persist(db, cr.id)" in s
    assert 'informe["ai_assessment"] = assessment' in s


def test_d14_la_evaluacion_ia_devuelve_la_puntuacion_de_reglas(db, monkeypatch):
    from app.services.service_desk import change_management_service as cms
    monkeypatch.setattr(cms, "call_ai", lambda *a, **k: json.dumps(
        {"risk_level": "low", "risk_score": 5, "factors": ["x"], "mitigation_suggestions": [],
         "recommended_approval_level": "standard", "estimated_duration_minutes": 30}))
    r = cms.assess_change_risk_ai(db, "t", "d", [], [], "", riesgo={"score": 72, "risk_label": "high",
                                                                    "components": {"ci_count_score": 10}})
    assert (r["risk_score"], r["risk_level"], r["ai_risk_score"], r["risk_source"]) == (72, "high", 5, "rules")


def test_d14_blast_radius_un_solo_recorrido():
    s = _fuente("app/services/service_desk/cmdb_3d_service.py")
    assert "get_ci_impact_payload" in s
    assert "get_3d_graph(db, org_id=org_id)" not in s.split("def calculate_blast_radius", 1)[1].split("def ", 1)[0]


def test_d14_blast_radius_3d_y_resumen_dicen_lo_mismo(db):
    from app.models.service_desk import CIRelation, CIRelationType, CIType, ConfigurationItem
    from app.models.user import User
    from app.services.service_desk.cmdb_3d_service import calculate_blast_radius
    from app.services.service_desk.cmdb_relation_service import get_blast_radius_summary
    cis = {}
    for c in ("A", "B", "C"):
        cis[c] = ConfigurationItem(organization_id=ORG, code=f"CI-84{c}", name=f"D14-{c}", ci_type=CIType.server)
        db.add(cis[c])
    db.flush()
    for s, t in (("B", "A"), ("C", "B")):
        db.add(CIRelation(organization_id=ORG, source_ci_id=cis[s].id, target_ci_id=cis[t].id,
                          relation_type=CIRelationType.depends_on))
    db.commit()
    admin = db.get(User, "admin-test-id")
    r3d = calculate_blast_radius(db, current_user=admin, ci_id=cis["A"].id)
    resumen = get_blast_radius_summary(db, admin, cis["A"].id)
    assert r3d["impacted_count"] == resumen["impacted_count"] == 2
    assert sorted((i["name"], i["impact_depth"]) for i in r3d["impacted_cis"]) == [("D14-B", 1), ("D14-C", 2)]


def test_d14_rca_ya_era_una():
    """`problem_management_service.suggest_root_cause` delega en `problem_service.suggest_rca_from_ai`."""
    s = _fuente("app/services/service_desk/problem_management_service.py")
    assert "return problem_service.suggest_rca_from_ai(" in s
    assert "call_ai" not in s


# ═══ D-15: bitácoras de auditoría en la auditoría común ══════════════════════

@pytest.mark.parametrize("clase", ["SettingsAuditLog", "GrcAuditLog", "PortalConversationAudit"])
def test_d15_no_quedan_las_bitacoras_absorbidas(clase):
    import app.models as modelos
    assert not hasattr(modelos, clase)
    for p in (RAIZ / "app").rglob("*.py"):
        if "__pycache__" in p.parts:
            continue
        s = p.read_text(encoding="utf-8")
        assert re.search(rf"\b{clase}\(", s) is None, f"{p} vuelve a escribir en {clase}"


def test_d15_cambio_de_ajuste_va_a_la_cadena(db):
    from app.models.enterprise import AuditLog
    from app.services.settings_audit_service import query_audit_log, record_change, serialize
    record_change(db, scope="integration", key="api_token", is_secret=True, old_value=None, new_value="s3cr3t",
                  actor_id="admin-test-id", organization_id=ORG, provider="jira", en_la_transaccion=True)
    record_change(db, scope="runtime", key="D15_FLAG", is_secret=False, old_value="a", new_value="b",
                  actor_id="admin-test-id", organization_id=ORG, en_la_transaccion=True)
    db.commit()
    filas = db.query(AuditLog).filter(AuditLog.resource.like("settings.%")).all()
    assert len(filas) == 2 and all(f.seq and f.entry_hash for f in filas)
    rows, total = query_audit_log(db, organization_id=ORG, provider="jira")
    assert total == 1
    s = serialize(rows[0])
    assert (s["scope"], s["key"], s["action"], s["is_secret"], s["new_value"]) == (
        "integration", "api_token", "set", True, None)
    assert s["new_value_hash"] and "s3cr3t" not in json.dumps(s)
    rows, _ = query_audit_log(db, organization_id=ORG, scope="runtime", key="D15_FLAG")
    assert (serialize(rows[0])["old_value"], serialize(rows[0])["new_value"]) == ("a", "b")


def test_d15_evento_grc_en_la_cadena_y_con_su_forma(db):
    from app.services import grc_service as g
    g.log_grc_entry(db, "admin-test-id", "permission_changed", "role_permission", "rp-84", {"rol": "pm"},
                    severity="critical", organization_id=ORG)
    db.commit()
    filas = g.list_audit_log_db(db, "critical", "permission_changed", 10, ORG)
    assert len(filas) == 1 and filas[0].seq and filas[0].entry_hash
    d = g.evento_grc_como_dict(filas[0])
    assert (d["action_type"], d["resource_type"], d["resource_id"], d["severity"], d["detail"]) == (
        "permission_changed", "role_permission", "rp-84", "critical", {"rol": "pm"})
    assert g.list_audit_log_db(db, "info", None, 10, ORG) == []


def test_d15_filtro_de_metadato_escapa_comodines():
    from app.services.audit import filtro_de_metadato
    sql = str(filtro_de_metadato("action_type", "a_b%c").compile(compile_kwargs={"literal_binds": True}))
    assert "a!_b!%c" in sql


def test_d15_migracion_230_autonoma_y_destructiva_declarada():
    s = _fuente("alembic/versions/230_bitacoras_en_auditoria_comun.py")
    assert "app.services" not in s
    assert 'down_revision = "229_duplicados_con_migracion"' in s
    assert "MigracionNoCuadra" in s and "encadenar_existentes" in s
    assert "`230_bitacoras_en_auditoria_comun`" in _fuente("alembic/NAMING_CONVENTION.md")
    assert "230 `bitacoras_en_auditoria_comun`" in _fuente("docs/DESPLIEGUE.md")


def _migracion_230():
    spec = importlib.util.spec_from_file_location("_m230", RAIZ / "alembic/versions/230_bitacoras_en_auditoria_comun.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_d15_migracion_230_marca_el_bloque_e_id_determinista():
    m = _migracion_230()
    f = {"id": "g1", "organization_id": ORG, "user_id": "u-x", "action_type": "sod_violation_detected",
         "resource_type": "sod_violation", "resource_id": "c1", "detail": '{"rule_id": "r"}',
         "ip_address": None, "severity": "critical", "timestamp": "2026-11-01 10:00:00"}
    a = m._de_grc(f, {"u-x"})
    assert a["id"] == m._de_grc(f, set())["id"] == m._id_nuevo("grc_audit_log", "g1")
    meta = json.loads(a["metadata"])
    assert (meta["importado_de"], meta["id_original"], meta["bloque"]) == (
        "grc_audit_log", "g1", "230_bitacoras_en_auditoria_comun")
    assert json.loads(a["new_values"]) == {"rule_id": "r"} and a["user_name"] is None
    assert m._de_grc(f, set())["user_id"] is None, "usuario que ya no existe: sin clave ajena rota"


def test_d15_migracion_230_secretos_solo_huella():
    m = _migracion_230()
    f = {"id": "s1", "organization_id": None, "actor_id": "nadie", "actor_ip": "203.0.113.9", "actor_ua": "x",
         "scope": "integration", "provider": "jira", "key": "token", "action": "set", "is_secret": True,
         "old_value": None, "new_value": None, "old_value_hash": None, "new_value_hash": "h" * 64,
         "created_at": "2026-11-01T10:00:00"}
    a = m._de_ajustes(f, set())
    assert json.loads(a["new_values"]) == {"value_hash": "h" * 64}
    assert json.loads(a["metadata"])["actor_id"] == "nadie" and a["user_id"] is None
    assert a["resource"] == "settings.integration" and a["action"] == "SETTING_SET"


# ═══ D-36: diálogos con el Modal/Drawer del kit ══════════════════════════════

@pytest.mark.parametrize("rel", [
    "components/SmartScheduleModal.tsx", "components/layout/Layout.tsx", "components/layout/VoiceCommandModal.tsx",
    "components/portal/GovernedConversationsPiezas.tsx", "pages/EVMPage.tsx", "pages/PortfolioPage.tsx",
    "pages/chat/BusquedaYEnlaces.tsx", "pages/chat/ModalesDeConversacion.tsx",
    "pages/service-desk/ChangeManagementTab.tsx",
])
def test_d36_sin_role_dialog_propio(rel):
    s = (FRONT / rel).read_text(encoding="utf-8")
    assert re.search(r'(^|\s)role="dialog"', s, re.M) is None
    assert "<Modal" in s or "<Drawer" in s


def test_d36_el_vigilante_conoce_los_dialogos_propios():
    s = (RAIZ / "frontend/scripts/kit/comprobarModales.mjs").read_text(encoding="utf-8")
    assert "'dialogoPropio'" in s and "DIALOGOS_PROPIOS_PERMITIDOS" in s
    cupos = json.loads((RAIZ / "frontend/kit-pendientes.json").read_text(encoding="utf-8"))
    assert cupos["modales"]["dialogoPropio"] == {}


# ═══ D-37: tipos TS con una definición ═══════════════════════════════════════

@pytest.mark.parametrize("rel,tipo", [
    ("pages/ClientsPage.tsx", "Client"), ("pages/ProjectDetailPage.tsx", "Risk"),
    ("pages/ResourcesPage.tsx", "Resource"),
])
def test_d37_la_pantalla_no_redeclara_el_tipo(rel, tipo):
    s = (FRONT / rel).read_text(encoding="utf-8")
    assert re.search(rf"^(type|interface) {tipo}\s*(=\s*\{{|\{{)", s, re.M) is None


def test_d37_tareas_parte_de_la_definicion_unica():
    s = (FRONT / "pages/tareas/compartido.tsx").read_text(encoding="utf-8")
    assert "TaskListItem" in s and "Pick<SprintDeLaApi" in s
    assert "export type Sprint = { id: string" not in s


# ═══ Resumen ejecutivo de demanda en el idioma del usuario ═══════════════════

@pytest.mark.parametrize("idioma,titulo,dictamenes,si", [
    ("es", "Resumen ejecutivo", "Dictámenes", "Sí"),
    ("en", "Executive summary", "Opinions", "Yes"),
    ("zh", "执行摘要", "审议意见", "是"),
])
def test_resumen_ejecutivo_textos_por_idioma(idioma, titulo, dictamenes, si):
    from app.services.demanda import resumen_ejecutivo as r
    assert r._t("demanda.resumen.titulo", idioma) == titulo
    assert r._t("demanda.resumen.dictamenes", idioma) == dictamenes
    assert r._formato(True, idioma) == si
    assert r._t_o_codigo("demanda.resumen.decision", "decision_propia_del_flujo", idioma) == "decision_propia_del_flujo"


def test_resumen_ejecutivo_numero_con_formato_del_idioma():
    from app.services.demanda.resumen_ejecutivo import _formato
    assert _formato(1234.5, "es") == "1.234,50"
    assert _formato(1234.5, "en") == "1,234.50"


def test_resumen_ejecutivo_sin_castellano_fijo():
    s = _fuente("app/services/demanda/resumen_ejecutivo.py")
    for fijo in ('"Dictámenes"', '"Trazabilidad"', '"Business case"', '"Executive Summary"',
                 '"Iniciativa independiente"', "Comité: {", '"Sí" if'):
        assert fijo not in s, fijo


def test_resumen_ejecutivo_pdf_y_pptx_en_ingles():
    pytest.importorskip("reportlab")
    pytest.importorskip("pptx")
    from app.services.demanda import resumen_ejecutivo as r
    c = {"titulo": "Executive summary", "idioma": "en", "codigo": "DEM-1", "asunto": "x", "tipo": "t",
         "ambito": "Project", "filas": [("Cost", "1,000.00")], "dictamenes": [], "historia": [("d", "created", "f", "a", "")],
         "motivos_comite": ["m"], "fecha_comite": "11/30/2026 10:00"}
    assert r.pdf(c)[:4] == b"%PDF"
    assert r.pptx(c)[:2] == b"PK"
