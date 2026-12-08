"""Historiales de producto en la auditoría común encadenada (01-12-2026, migración 256).

docs/propuestas/DUPLICADOS.md D-15, «historiales de producto». Sin ejecutar al escribirlos (regla de la ronda):
van en la prueba general.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
MIG = REPO / "alembic" / "versions" / "256_historiales_de_producto_en_cadena.py"
RETIRADAS = ("sd_ticket_history", "sd_sla_events", "cmdb_changelog", "alm_asset_history", "alm_eventos",
             "task_movement_logs", "skill_history")
# PENDIENTE 30 (07-12-2026, migración 270): `sd_escalation_logs` y `activity_events` también se retiraron.
SE_QUEDAN = ("sd_dynamic_form_rule_history", "project_changelog_entries",
             "sd_ticket_events")
ORG = "1"
ADMIN = "admin-test-id"


def _m256():
    spec = importlib.util.spec_from_file_location("m256", MIG)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _meta(e) -> dict:
    return json.loads(e.metadata_) if e.metadata_ else {}


# ── Migración ────────────────────────────────────────────────────────────────

def test_migracion_autonoma_destructiva_y_registrada():
    m = _m256()
    assert m.revision == "256_historiales_de_producto_en_cadena"
    assert m.down_revision == "255_terceros_maestro_unico"
    fuente = MIG.read_text(encoding="utf8")
    assert "app.services" not in fuente.replace("(no importa `app.services`)", "")
    assert {t for t, _c, _u in m.ORIGENES} == set(RETIRADAS)
    assert "256_historiales_de_producto_en_cadena" in (REPO / "alembic" / "NAMING_CONVENTION.md").read_text(encoding="utf8")
    assert "256 `historiales_de_producto_en_cadena`" in (REPO / "docs" / "DESPLIEGUE.md").read_text(encoding="utf8")


def test_modelos_sin_las_tablas_retiradas_y_con_las_que_se_quedan():
    from app.db.base import Base
    import app.models  # noqa: F401
    assert not set(RETIRADAS) & set(Base.metadata.tables)
    assert set(SE_QUEDAN) <= set(Base.metadata.tables)


def test_conversion_determinista_con_la_forma_del_servicio():
    m = _m256()
    f = {"id": "h1", "organization_id": ORG, "ticket_id": "t1", "field_name": "deduplication", "old_value": "",
         "new_value": "Posible duplicado de INC-1", "new_value_key": "historial.posible_duplicado",
         "new_value_params": '{"numero": "INC-1"}', "changed_by_user_id": "u-no", "changed_at": "2026-11-30T10:00:00"}
    a, b = m._de_ticket(f, set()), m._de_ticket(f, set())
    assert a["id"] == b["id"] and a["resource"] == "sd_ticket.history" and a["action"] == "deduplication"
    assert a["user_id"] is None
    meta = json.loads(a["metadata"])
    assert meta["bloque"] == m.BLOQUE and meta["importado_de"] == "sd_ticket_history" and meta["id_original"] == "h1"
    assert meta["actor_id"] == "u-no" and meta["campo"] == "deduplication"
    assert meta["new_value_key"] == "historial.posible_duplicado"
    assert json.loads(a["new_values"]) == {"deduplication": "Posible duplicado de INC-1"}

    ci = m._de_ci({"id": "c1", "organization_id": ORG, "item_id": "ci1", "user_id": None, "action": "deleted",
                   "field": None, "old_value": None, "new_value": None, "summary": "CI X borrado",
                   "created_at": None}, set())
    assert ci["resource"] == "cmdb.ci.history" and ci["old_values"] is None and ci["new_values"] is None

    ev = m._de_evento_alm({"id": "e1", "organization_id": ORG, "resource_type": "asset", "license_id": None,
                           "asset_id": "a1", "contract_id": None, "assignment_id": "as1", "event": "lent",
                           "holder_type": "user", "holder_id": "u1", "holder_name": "Ana", "actor_id": "u1",
                           "reason": "viaje", "data": '{"dias": 3}', "created_at": None}, {"u1"})
    assert ev["resource_id"] == "a1" and ev["resource_name"] == "asset" and ev["user_id"] == "u1"
    assert json.loads(ev["metadata"])["data"] == {"dias": 3}
    # RGPD: el nombre de una persona titular no entra en la cadena (sale de su ficha al leer).
    assert json.loads(ev["metadata"])["holder_name"] is None

    n = m._de_nivel({"id": "s1", "organization_id": ORG, "user_id": "u1", "skill_id": "sk", "old_level": None,
                     "new_level": "expert", "notes": None, "recorded_by": None, "recorded_at": None}, {"u1"})
    assert n["resource_id"] == "u1" and n["resource_name"] == "sk" and json.loads(n["new_values"]) == {"level": "expert"}


# ── Ticket: historial y línea del SLA ────────────────────────────────────────

def _ticket(db, **campos):
    from app.models.service_desk import Ticket, TicketPriority, TicketType
    base = dict(number="INC-25601", ticket_type=TicketType.incident, title="t", description="d",
                priority=TicketPriority.p3_medium, organization_id=ORG, requester_name="R",
                requester_email="r@example.com")
    base.update(campos)
    t = Ticket(**base)
    db.add(t)
    db.commit()
    return t


def test_estado_del_ticket_una_sola_entrada_en_la_cadena(db):
    from app.models.enterprise import AuditLog
    from app.models.service_desk import TicketStatus
    from app.services.service_desk.historial_del_ticket import entradas, serializar
    from app.services.sla_service import log_history
    t = _ticket(db, status=TicketStatus.new)
    log_history(db, t.id, "status", TicketStatus.new, TicketStatus.in_progress, ADMIN)
    t.status = TicketStatus.in_progress
    db.commit()
    # Ninguna línea `sd_ticket.history` de estado: la entrada es el evento marcado con su campo.
    assert db.query(AuditLog).filter(AuditLog.resource == "sd_ticket.history", AuditLog.resource_id == t.id,
                                     AuditLog.action == "status").count() == 0
    lineas = [h for h in entradas(db, t.id) if h.field_name == "status"]
    assert len(lineas) == 1 and (lineas[0].old_value, lineas[0].new_value) == ("new", "in_progress")
    forma = serializar(db, t)
    assert set(forma[0]) == {"field", "old_value", "new_value", "new_value_key", "new_value_params", "changed_by",
                             "changed_at"}


def test_nota_del_sistema_por_clave_en_la_cadena(db):
    from app.models.enterprise import AuditLog
    from app.services.service_desk.historial_del_ticket import anotar, entradas
    t = _ticket(db, number="INC-25602")
    e = anotar(db, t, "deduplication", "", "Posible duplicado de INC-1", None,
               clave="historial.posible_duplicado", params='{"numero": "INC-1"}')
    db.commit()
    fila = db.get(AuditLog, e.id)
    assert fila.resource == "sd_ticket.history" and fila.organization_id == ORG and fila.seq and fila.entry_hash
    h = [x for x in entradas(db, t.id) if x.field_name == "deduplication"][0]
    assert h.new_value_key == "historial.posible_duplicado" and h.new_value_params == '{"numero": "INC-1"}'


def test_validacion_de_autorresolucion_se_lee_de_la_cadena(db):
    from app.models.service_desk import Ticket
    from app.services.service_desk.ai_auto_resolution_service import CAMPO_DE_VALIDACION
    from app.services.service_desk.historial_del_ticket import anotado_sql, anotar
    t = _ticket(db, number="INC-25603")
    assert db.query(Ticket.id).filter(Ticket.id == t.id, anotado_sql(CAMPO_DE_VALIDACION, Ticket.id)).first() is None
    anotar(db, t, CAMPO_DE_VALIDACION, "resolved", "validated_ok", None)
    db.commit()
    assert db.query(Ticket.id).filter(Ticket.id == t.id, anotado_sql(CAMPO_DE_VALIDACION, Ticket.id)).first()


def test_pausa_del_sla_en_la_cadena_con_la_misma_forma(db):
    from app.services.service_desk.historial_del_ticket import linea_del_sla
    from app.services.service_desk.sla_event_service import pause_ticket_sla, resume_ticket_sla
    t = _ticket(db, number="INC-25604")
    pause_ticket_sla(db, t.id, ADMIN, "")
    db.commit()
    resume_ticket_sla(db, t.id, ADMIN)
    db.commit()
    lineas = linea_del_sla(db, t.id)
    assert [x["event_type"] for x in lineas] == ["paused", "resumed"]
    assert set(lineas[0]) == {"id", "event_type", "sla_type", "note", "created_at"} and lineas[0]["note"]


# ── CMDB ─────────────────────────────────────────────────────────────────────

def test_historial_del_ci_por_clave_y_misma_forma(db):
    from app.models.enterprise import AuditLog
    from app.models.service_desk import CIType, ConfigurationItem
    from app.services.service_desk.historial_del_ci import anotar, entradas, serializar
    ci = ConfigurationItem(code="CI-25601", name="web-01", ci_type=CIType.server, organization_id=ORG)
    db.add(ci)
    db.flush()
    e = anotar(db, ci, "updated", "hostname", "a", "b", actor_id=ADMIN, clave="historial.ci_campo",
               params={"campo": "hostname"})
    db.commit()
    assert db.get(AuditLog, e.id).resource == "cmdb.ci.history"
    fila = serializar(db, entradas(db, ci.id))[0]
    assert set(fila) == {"id", "action", "field", "old_value", "new_value", "summary", "created_at", "user_name"}
    assert (fila["field"], fila["old_value"], fila["new_value"]) == ("hostname", "a", "b")
    assert "hostname" in fila["summary"]


# ── ALM ──────────────────────────────────────────────────────────────────────

def test_historial_de_activo_y_pasos_de_alm_en_la_cadena(db):
    from app.services.alm_historial import anotar_campo, anotar_evento, eventos, historial_de_activo
    anotar_campo(db, organization_id=ORG, asset_id="as-256", campo="location", antes="A", despues="B",
                 actor_id=ADMIN, nota="edit")
    anotar_evento(db, organization_id=ORG, evento="lent", resource_type="asset", asset_id="as-256",
                  holder_type="user", holder_id=ADMIN, actor_id=ADMIN, motivo="viaje", datos={"dias": 3})
    db.commit()
    h = historial_de_activo(db, "as-256")
    assert h and set(h[0]) == {"id", "field", "old_value", "new_value", "note", "user_name", "changed_at"}
    assert (h[0]["field"], h[0]["old_value"], h[0]["new_value"], h[0]["note"]) == ("location", "A", "B", "edit")
    pasos = eventos(db, asset_id="as-256")
    assert [p.event for p in pasos] == ["lent"] and pasos[0].data == {"dias": 3}
    assert eventos(db, holder_type="user", holder_id=ADMIN)


# ── Tareas y competencias ────────────────────────────────────────────────────

def test_movimiento_de_tarea_en_la_cadena_con_la_forma_del_esquema(db):
    from types import SimpleNamespace
    from app.schemas.tasks import TaskMovementLogOut
    from app.services.tasks.movimientos import anotar_movimiento, movimientos
    tarea = SimpleNamespace(id="task-256", project_id="proj-256", organization_id=ORG)
    anotar_movimiento(db, tarea, ADMIN, "todo", "in_progress", "empiezo")
    db.commit()
    m = movimientos(db, "task-256")
    assert len(m) == 1
    out = TaskMovementLogOut.model_validate(m[0])
    assert (out.from_status, out.to_status, out.reason, out.project_id) == ("todo", "in_progress", "empiezo", "proj-256")


def test_nivel_de_competencia_en_la_cadena(db):
    from app.services.skill_service import CambioDeNivel, anotar_nivel, get_skill_history
    e = anotar_nivel(db, ADMIN, "skill-256", None, "expert", ADMIN, clave="historial.competencia_inicial")
    db.commit()
    c = CambioDeNivel(e)
    assert (c.old_level, c.new_level, c.notes_key) == (None, "expert", "historial.competencia_inicial")
    assert [x.skill_id for x in get_skill_history(db, ADMIN, "skill-256")] == ["skill-256"]


# ── Lo que se queda tiene lo auditable en la cadena ──────────────────────────

def test_reglas_de_formularios_dinamicos_auditadas(db):
    from app.models.enterprise import AuditLog
    from app.services.service_desk.dynamic_forms_service import RECURSO_DE_AUDITORIA, _save_rules_with_history
    _save_rules_with_history(db, ORG, {"fields": []}, ADMIN, "prueba")
    e = db.query(AuditLog).filter(AuditLog.resource == RECURSO_DE_AUDITORIA, AuditLog.resource_id == ORG).first()
    assert e is not None and _meta(e)["reason"] == "prueba"


def test_textos_nuevos_en_los_tres_idiomas():
    from app.services.textos_de_salida import TEXTOS
    for clave in ("historial.sistema", "historial.ci_creado", "historial.ci_borrado", "historial.ci_campo",
                  "historial.ci_descubierto_creado", "historial.ci_descubierto_campo",
                  "historial.ci_descubierto_retirado", "historial.sw_instalado", "historial.sw_retirado",
                  "historial.sw_version", "historial.sw_no_informado", "historial.competencia_inicial",
                  "historial.competencia_editada"):
        assert {"es", "en", "zh"} <= set(TEXTOS[clave]), clave
