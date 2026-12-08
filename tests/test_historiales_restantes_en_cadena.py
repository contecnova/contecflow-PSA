"""PENDIENTE 30 (07-12-2026, migración 270): los últimos historiales fuera de la cadena común.

- `sd_escalation_logs` retirada: el disparo de una regla es SOLO el evento `escalated` de la cadena (con `rule_id`
  y `disparado_en`); la lista de Ajustes del SD lee de ahí con la misma forma.
- `activity_events` retirada (sin escritores ni pantalla), con sus rutas.
- `project_changelog_entries` se queda (contenido), pero cada alta, cambio y baja deja su entrada con valores.
"""
from __future__ import annotations

import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
ORG = "1"


def test_tablas_retiradas_y_migracion_registrada():
    from app.db.base import Base
    from app.db.bloqueo_legal import TIPOS
    import app.models  # noqa: F401
    assert not {"sd_escalation_logs", "activity_events"} & set(Base.metadata.tables)
    assert "project_changelog_entries" in Base.metadata.tables
    assert "activity_events" not in TIPOS
    assert "270 `escalados_y_feed_a_la_cadena`" in (REPO / "docs" / "DESPLIEGUE.md").read_text(encoding="utf8")
    fuente = (REPO / "alembic" / "versions" / "270_escalados_y_feed_a_la_cadena.py").read_text(encoding="utf8")
    assert "app.services" not in fuente


def test_el_disparo_de_una_regla_esta_una_sola_vez_y_se_lista_desde_la_cadena(db):
    from datetime import datetime, timedelta, timezone
    from app.models.service_desk import EscalationAction, EscalationRule, EscalationTrigger, Ticket, TicketType
    from app.services.service_desk.escalation_service import (
        _disparos, list_escalation_logs_payload, run_escalation_rules_engine,
    )
    ahora = datetime(2026, 12, 7, 9, 0, tzinfo=timezone.utc)
    regla = EscalationRule(name="Parado 1 h", trigger=EscalationTrigger.idle_hours, idle_hours_threshold=1,
                           action=EscalationAction.notify_manager, organization_id=ORG)
    t = Ticket(organization_id=ORG, number="INC-3001", title="Parado", description="x", status="new",
               ticket_type=TicketType.incident,
               created_at=ahora - timedelta(hours=3), updated_at=ahora - timedelta(hours=3))
    db.add_all([regla, t])
    db.commit()
    run_escalation_rules_engine(db, ahora=ahora)
    db.commit()
    run_escalation_rules_engine(db, ahora=ahora + timedelta(minutes=30))   # menos de 1 h desde el disparo
    db.commit()
    entradas = _disparos(db).filter_by(resource_id=t.id).all()
    assert len(entradas) == 1
    meta = json.loads(entradas[0].metadata_)
    assert meta["data"]["rule_id"] == regla.id and meta["disparado_en"] == ahora.isoformat()
    [fila] = [f for f in list_escalation_logs_payload(db, t.id, 10)]
    assert fila["rule_name"] == "Parado 1 h" and fila["ticket_number"] == "INC-3001"
    assert fila["action_taken"].startswith("Parado 1 h") and fila["triggered_at"] == ahora.isoformat()
    run_escalation_rules_engine(db, ahora=ahora + timedelta(hours=2))      # otra hora parado: vuelve a saltar
    db.commit()
    assert _disparos(db).filter_by(resource_id=t.id).count() == 2


def test_las_notas_de_version_dejan_su_auditoria_con_valores(db):
    from datetime import date
    from types import SimpleNamespace
    from app.models.enterprise import AuditLog
    from app.models.project import Project, ProjectType
    from app.services import raci_service as r
    p = Project(organization_id=ORG, name="Notas 30", code="N30", project_type=ProjectType.consulting)
    db.add(p)
    db.commit()
    nota = r.create_changelog_entry(p.id, SimpleNamespace(version_tag="v1", entry_date=date(2026, 12, 7), entry_type="feature",
                                                          title="Alta", description="d"), "admin-test-id", db)
    r.update_changelog_entry(p.id, nota["id"], SimpleNamespace(version_tag=None, entry_date=None, entry_type=None,
                                                               title="Cambiada", description=None), db, "admin-test-id")
    r.delete_changelog_entry(p.id, nota["id"], db, "admin-test-id")
    entradas = db.query(AuditLog).filter(AuditLog.resource == r.RECURSO_NOTA, AuditLog.resource_id == nota["id"]) \
        .order_by(AuditLog.seq).all()
    assert [e.action for e in entradas] == ["CREATE", "UPDATE", "DELETE"]
    assert all(e.user_id == "admin-test-id" and e.seq is not None for e in entradas)
    assert json.loads(entradas[1].old_values) == {"title": "Alta"}
    assert json.loads(entradas[1].new_values) == {"title": "Cambiada"}
    assert json.loads(entradas[2].old_values)["is_active"] is True
