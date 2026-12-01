"""D-15 resto (30-11-2026, migración 243): las bitácoras que quedaban aparte, en la auditoría común encadenada.

docs/propuestas/DUPLICADOS.md D-15. Sin ejecutar al escribirlos (regla de la ronda): van en la prueba general.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
MIG = REPO / "alembic" / "versions" / "243_bitacoras_restantes_en_cadena.py"
RETIRADAS = ("policy_audit_log", "ai_guardrail_audit_logs", "financial_approval_audit_logs", "document_access_logs",
             "collaboration_audit_events", "aud_accesos_registro")


def _m243():
    spec = importlib.util.spec_from_file_location("m243", MIG)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _meta(e) -> dict:
    return json.loads(e.metadata_) if e.metadata_ else {}


# ── Migración ────────────────────────────────────────────────────────────────

def test_migracion_autonoma_y_encadenada():
    m = _m243()
    assert m.revision == "243_bitacoras_restantes_en_cadena"
    assert m.down_revision == "242_formularios_comunes_datos"
    fuente = MIG.read_text(encoding="utf8")
    assert "app.services" not in fuente.replace("(no importa `app.services`)", "")
    assert {t for t, _c, _u, borrar in m.ORIGENES if borrar} == set(RETIRADAS)
    assert ("sd_ticket_events", m._de_evento_de_ticket, "actor_user_id", False) in m.ORIGENES


def test_modelos_sin_las_tablas_retiradas():
    from app.db.base import Base
    import app.models  # noqa: F401
    assert not set(RETIRADAS) & set(Base.metadata.tables)
    assert "sd_ticket_events" in Base.metadata.tables


def test_conversion_es_determinista_y_marca_el_bloque():
    m = _m243()
    f = {"id": "x1", "organization_id": "1", "user_id": "u-no", "action": "access_denied", "resource_type": "doc",
         "resource_id": "r" * 50, "result": "deny", "matched_policies": '["p1"]', "evaluation_context": None,
         "policy_id": None, "detail": None, "created_at": "2026-11-30T10:00:00"}
    a, b = m._de_abac(f, set()), m._de_abac(f, set())
    assert a["id"] == b["id"] and a["resource"] == "abac.decision" and a["user_id"] is None
    meta = json.loads(a["metadata"])
    assert meta["bloque"] == m.BLOQUE and meta["importado_de"] == "policy_audit_log" and meta["actor_id"] == "u-no"
    assert meta["matched_policies"] == ["p1"] and len(a["resource_id"]) == 36 and meta["resource_id"] == "r" * 50
    d = m._de_documento({"id": "d1", "organization_id": "1", "user_id": "u1", "action": "download",
                         "document_id": "doc", "ip_address": "1.2.3.4", "accessed_at": None}, {"u1"})
    assert d["action"] == "DOWNLOAD" and json.loads(d["metadata"])[m.MARCA_DE_ACCESO] is True
    x = m._de_acceso_externo({"id": "a1", "organization_id": "1", "origen": "certificacion", "acceso_id": "ac",
                              "recurso": "paquete", "detalle": None, "ip": "1.1.1.1", "en": None}, set())
    assert x["resource"] == "certificaciones" and x["action"] == "AUDITOR_READ"


# ── Escritura y lectura en la cadena común ───────────────────────────────────

def test_decision_abac_en_la_cadena(db):
    from app.models.enterprise import AuditLog
    from app.services.abac import ABACService, get_audit_stats
    from datetime import datetime, timedelta, timezone
    svc = ABACService(db, "1")
    d = svc.audit_access_decision(user_id="admin-test-id", decision=False, matched_policies=["p1"],
                                  resource_type="project", resource_id="proj1", details={"x": 1})
    e = db.get(AuditLog, d.id)
    assert e.resource == "abac.decision" and e.action == "access_denied" and e.seq and e.entry_hash
    assert d.result == "deny" and d.resource_type == "project" and d.matched_policies == ["p1"]
    s = get_audit_stats(db, "1", datetime.now(timezone.utc) - timedelta(days=1), 1)
    assert s["denials"] >= 1


def test_coleccion_del_chat_en_la_cadena(db):
    from app.models.enterprise import AuditLog
    from app.services.collaboration import _audit
    ev = _audit.write(db, organization_id="1", actor_user_id="admin-test-id", actor_client_id=None,
                      action="decision.recorded", entity_type="conversation", entity_id="c1", payload={"text": "t"})
    db.commit()
    e = db.get(AuditLog, ev.id)
    assert e.resource == "collaboration" and e.resource_name == "conversation" and _meta(e)["payload"] == {"text": "t"}
    assert ev.entity_type == "conversation" and ev.payload == {"text": "t"}
    assert _audit.verify_chain(db, "1")["is_valid"]


def test_vista_de_documento_una_sola_entrada_marcada(db):
    from app.models.enterprise import AuditLog
    from app.services import documents_service as doc_svc
    from app.services.audit import registros_de_acceso
    antes = db.query(AuditLog).filter(AuditLog.resource == "documents").count()
    doc_svc.log_document_view(db, "doc-1", "admin-test-id", "10.0.0.1")
    assert db.query(AuditLog).filter(AuditLog.resource == "documents").count() == antes + 1
    assert registros_de_acceso(db, resources=("documents",), resource_id="doc-1").count() == 1


def test_evento_de_ticket_auditado_y_bandeja_purgable():
    fuente = (REPO / "app" / "services" / "service_desk" / "ticket_events.py").read_text(encoding="utf8")
    assert "_auditar_evento(session, ev, ticket" in fuente
    from app.db.bloqueo_legal import RETENCIONES
    assert "app/services/service_desk/ticket_event_processor.py::purgar_procesados" in RETENCIONES


def test_tipos_de_retencion_retirados():
    from app.db.bloqueo_legal import TIPOS
    for clave in ("document_access_logs", "collaboration_audit_events", "auditoria_accesos_registro",
                  "cert_accesos_registro"):
        assert clave not in TIPOS
