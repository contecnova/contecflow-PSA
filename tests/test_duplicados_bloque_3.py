"""Duplicados con migración, bloque 3 (30-11-2026, docs/propuestas/DUPLICADOS.md D-02, D-03, D-04, D-20).

Escritos en la ronda, SIN ejecutar: se ejecutan en la prueba general final.

- D-02: un hilo por tarea (`threaded_comments`), los comentarios wiki también, y el de un ticket
  es solo `sd_ticket_comments`.
- D-03: un sistema de campos personalizados (`custom_fields` con `project_id`).
- D-04: un calendario SLA (`sla_calendars`); `/bookings/sla-schedules*` como alias.
- D-20: una tabla de vistas guardadas (`saved_filters` con ámbito).
- La migración 229: mismos ids, comprobación fila a fila, borra el origen y se deshace.
"""
from __future__ import annotations

import importlib.util
import json
from datetime import datetime, timezone
from pathlib import Path

import pytest
import sqlalchemy as sa

from tests.conftest import auth

REPO = Path(__file__).resolve().parents[1]
ORG = "1"
ADMIN = "admin-test-id"


def _m229():
    ruta = REPO / "alembic" / "versions" / "229_duplicados_con_migracion.py"
    spec = importlib.util.spec_from_file_location("m229", ruta)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _proyecto_y_tarea(db, sufijo="d3"):
    from app.models.project import Project, ProjectStatus, ProjectType
    from app.models.task import Task, TaskPriority, TaskStatus
    p = Project(id=f"prj-{sufijo}", organization_id=ORG, code=f"P{sufijo.upper()}", name=f"Proyecto {sufijo}",
                project_type=ProjectType.consulting, status=ProjectStatus.active, created_by=ADMIN)
    db.add(p)
    db.flush()
    t = Task(code=f"TSK-{sufijo}", organization_id=ORG, project_id=p.id, title=f"Tarea {sufijo}",
             status=TaskStatus.todo, priority=TaskPriority.medium, assignee_id=ADMIN, reporter_id=ADMIN)
    db.add(t)
    db.commit()
    db.refresh(t)
    return p, t


# ═══ Estructura: un modelo por dato ═════════════════════════════════════════

def test_ESTRUCTURAL_tablas_retiradas_fuera_de_los_modelos():
    import app.models  # noqa: F401
    from app.db.base import Base
    retiradas = set(_m229().LEGADAS)
    assert retiradas == {"task_comments", "wiki_comments", "project_custom_fields", "project_custom_field_values",
                         "sla_schedules", "sla_holidays", "sw_saved_views", "collaboration_saved_searches"}
    assert not retiradas & set(Base.metadata.tables)


def test_ESTRUCTURAL_columnas_nuevas_en_los_modelos():
    import app.models  # noqa: F401
    from app.db.base import Base
    t = Base.metadata.tables
    assert "origen" in t["threaded_comments"].c
    assert {"project_id", "show_in_list"} <= set(t["custom_fields"].c.keys())
    assert {"is_default", "origen"} <= set(t["sla_calendars"].c.keys())
    assert "country" in t["sla_calendar_holidays"].c


def test_ESTRUCTURAL_los_comentarios_de_la_tarea_son_su_hilo():
    from app.models.task import Task
    rel = Task.comments.property
    assert rel.mapper.class_.__tablename__ == "threaded_comments"
    assert rel.viewonly


def test_ESTRUCTURAL_migracion_autonoma_encadenada_y_destructiva_marcada():
    m = _m229()
    texto = (REPO / "alembic" / "versions" / "229_duplicados_con_migracion.py").read_text(encoding="utf-8")
    assert "app.services" not in texto and "from app" not in texto
    assert m.down_revision == "228_documentos_f5"
    assert "`229_duplicados_con_migracion`" in (REPO / "alembic" / "NAMING_CONVENTION.md").read_text(encoding="utf-8")
    assert "229 `duplicados_con_migracion`" in (REPO / "docs" / "DESPLIEGUE.md").read_text(encoding="utf-8")


def test_ESTRUCTURAL_las_rutas_antiguas_de_sla_schedules_son_alias_documentados():
    from app.api.v1.endpoints import bookings
    rutas = [r for r in bookings.router.routes if "/sla-schedules" in getattr(r, "path", "")]
    assert len(rutas) == 5 and all(r.deprecated for r in rutas)


# ═══ D-02 comentarios ════════════════════════════════════════════════════════

def test_comentario_de_tarea_va_al_hilo_y_se_ve_en_los_dos_sitios(client, db, admin_token):
    from app.models.epics import ThreadedComment
    _, t = _proyecto_y_tarea(db, "c1")
    r = client.post(f"/api/v1/tasks/{t.id}/comments", json={"content": "Un solo hilo"}, headers=auth(admin_token))
    assert r.status_code == 200, r.text
    cid = r.json()["data"]["id"]
    assert r.json()["data"]["task_id"] == t.id
    fila = db.query(ThreadedComment).filter(ThreadedComment.id == cid).one()
    assert (fila.entity_type, fila.entity_id, fila.created_by) == ("task", t.id, ADMIN)
    hilo = client.get("/api/v1/epics/comments", params={"entity_type": "task", "entity_id": t.id},
                      headers=auth(admin_token)).json()["items"]
    assert [c["id"] for c in hilo] == [cid]
    # Y al revés: lo escrito en el hilo sale en la ficha de la tarea.
    r = client.post("/api/v1/epics/comments", params={"entity_type": "task", "entity_id": t.id},
                    json={"content": "Desde el hilo"}, headers=auth(admin_token))
    assert r.status_code == 200, r.text
    ficha = client.get(f"/api/v1/tasks/{t.id}", headers=auth(admin_token)).json()["data"]
    assert {c["content"] for c in ficha["comments"]} == {"Un solo hilo", "Desde el hilo"}


def test_comentarios_wiki_son_hilo_de_la_pagina(db):
    from app.models.epics import ThreadedComment, WikiPage, WikiSpace
    from app.services.epics_service import add_wiki_page_comment, list_wiki_page_comments, resolve_wiki_page_comment
    esp = WikiSpace(organization_id=ORG, name="Espacio D02", slug="espacio-d02", created_by=ADMIN)
    db.add(esp)
    db.flush()
    pag = WikiPage(organization_id=ORG, space_id=esp.id, title="Página D02", slug="pagina-d02", created_by=ADMIN)
    db.add(pag)
    db.commit()
    raiz = add_wiki_page_comment(pag.id, "Raíz", None, ADMIN, db)
    add_wiki_page_comment(pag.id, "Respuesta", raiz["id"], ADMIN, db)
    lista = list_wiki_page_comments(pag.id, db)
    assert [c["content"] for c in lista] == ["Raíz"]
    assert [r["content"] for r in lista[0]["replies"]] == ["Respuesta"]
    assert db.query(ThreadedComment).filter(ThreadedComment.entity_type == "wiki_page",
                                            ThreadedComment.entity_id == pag.id).count() == 2
    assert resolve_wiki_page_comment(raiz["id"], db) == {"resolved": True}


def test_hilo_de_ticket_es_nota_interna_en_sd_ticket_comments(client, db, admin_token):
    from app.models.epics import ThreadedComment
    from app.models.service_desk import Ticket, TicketPriority, TicketType
    from app.models.service_desk.tickets import TicketComment
    tk = Ticket(number="INC-D02", ticket_type=TicketType.incident, title="t", description="d",
                priority=TicketPriority.p2_high, organization_id=ORG, requester_name="X",
                requester_email="x@example.com")
    db.add(tk)
    db.commit()
    r = client.post("/api/v1/epics/comments", params={"entity_type": "ticket", "entity_id": tk.id},
                    json={"content": "Nota del hilo"}, headers=auth(admin_token))
    assert r.status_code == 200, r.text
    c = db.query(TicketComment).filter(TicketComment.id == r.json()["data"]["id"]).one()
    assert c.is_public is False and c.body == "Nota del hilo"
    assert db.query(ThreadedComment).filter(ThreadedComment.entity_type == "ticket").count() == 0
    r = client.post("/api/v1/epics/comments", params={"entity_type": "ticket", "entity_id": tk.id},
                    json={"content": "resp", "parent_id": c.id}, headers=auth(admin_token))
    assert r.status_code == 422, r.text
    hilo = client.get("/api/v1/epics/comments", params={"entity_type": "ticket", "entity_id": tk.id},
                      headers=auth(admin_token)).json()["items"]
    assert [x["id"] for x in hilo] == [c.id]


def test_borrar_la_tarea_de_verdad_limpia_su_hilo(db):
    from app.models.epics import ThreadedComment
    _, t = _proyecto_y_tarea(db, "c2")
    db.add(ThreadedComment(organization_id=ORG, entity_type="task", entity_id=t.id, content="x",
                           created_by=ADMIN, is_active=True))
    db.commit()
    db.delete(t)
    db.commit()
    assert db.query(ThreadedComment).filter(ThreadedComment.entity_id == t.id).count() == 0


# ═══ D-03 campos personalizados ══════════════════════════════════════════════

def test_campos_de_tarea_de_proyecto_y_de_empresa_en_un_sistema(db):
    from types import SimpleNamespace
    from app.models.advanced_config import CustomField, CustomFieldValue
    from app.services import custom_fields_service as svc
    from app.services.advanced_config_service import numeracion_y_campos as ajustes
    p, t = _proyecto_y_tarea(db, "f1")
    db.add(CustomField(organization_id=ORG, entity="task", name="Coste", field_key="coste", field_type="number",
                       is_active=True))
    db.commit()
    nuevo = svc.create_project_custom_field(p.id, SimpleNamespace(
        name="Severidad", field_key="severidad", field_type="select", options=["alta", "baja"], is_required=False,
        show_in_list=True, sort_order=1), db)
    assert nuevo["project_id"] == p.id and nuevo["de_empresa"] is False
    fila = db.query(CustomField).filter(CustomField.id == nuevo["id"]).one()
    assert (fila.entity, fila.project_id) == ("task", p.id)
    lista = svc.list_project_custom_fields(p.id, db)
    assert {(f["field_key"], f["de_empresa"]) for f in lista} >= {("coste", True), ("severidad", False)}
    # La clave de un campo de la empresa no se puede repetir en el proyecto.
    with pytest.raises(Exception):
        svc.create_project_custom_field(p.id, SimpleNamespace(
            name="Coste 2", field_key="coste", field_type="number", options=[], is_required=False,
            show_in_list=True, sort_order=0), db)
    # Valores: en `custom_field_values`, por tarea; un campo ajeno no se acepta.
    coste = next(f for f in lista if f["field_key"] == "coste")
    svc.save_task_custom_values(p.id, t.id, [SimpleNamespace(field_id=coste["id"], value="10"),
                                             SimpleNamespace(field_id=nuevo["id"], value="alta")], db)
    assert db.query(CustomFieldValue).filter(CustomFieldValue.entity_id == t.id).count() == 2
    with pytest.raises(Exception):
        svc.save_task_custom_values(p.id, t.id, [SimpleNamespace(field_id="no-existe", value="1")], db)
    # Ajustes solo ve los de la empresa.
    assert "severidad" not in {f["field_key"] for f in ajustes.list_custom_fields("task", db)}
    # Baja lógica: el valor se conserva.
    svc.delete_project_custom_field(p.id, nuevo["id"], db)
    assert db.query(CustomFieldValue).filter(CustomFieldValue.field_id == nuevo["id"]).count() == 1


# ═══ D-04 calendarios SLA ════════════════════════════════════════════════════

def test_alias_sla_schedules_escribe_en_los_calendarios_del_motor(db):
    from types import SimpleNamespace
    from app.models.cmdb import SLACalendar, V21SLAHoliday
    from app.services.bookings_service import sla
    s = sla.create_sla_schedule_record(SimpleNamespace(
        name="Oficina", timezone="UTC", is_default=True, work_days=[1, 2, 3, 4, 5],
        work_start="09:00", work_end="17:00"), db)
    cal = db.query(SLACalendar).filter(SLACalendar.id == s["id"]).one()
    assert (cal.work_days, cal.work_start, cal.work_end, cal.is_default) == ("1,2,3,4,5", "09:00", "17:00", True)
    assert s["work_start"] == "09:00:00" and s["work_days"] == [1, 2, 3, 4, 5]
    # Lunes 30-11-2026 16:00 UTC + 2 h laborables = martes 10:00 (el martes 1 es festivo → miércoles).
    sla.add_holidays_record(cal.id, {"holidays": [{"date": "2026-12-01", "name": "Fiesta", "country": "ES"}]}, db)
    h = db.query(V21SLAHoliday).filter(V21SLAHoliday.calendar_id == cal.id).one()
    assert (h.holiday_date, h.country) == ("2026-12-01", "ES")
    r = sla.calculate_sla_deadline_record({"schedule_id": cal.id, "start": "2026-11-30T16:00:00+00:00",
                                           "hours": 2}, db)
    assert r["business_hours"] is True
    assert datetime.fromisoformat(r["deadline"]) == datetime(2026, 12, 2, 10, 0, tzinfo=timezone.utc)
    sla.delete_holiday_record(cal.id, h.id, db)
    db.refresh(h)
    assert h.is_active is False
    assert any(x["id"] == cal.id for x in sla.list_sla_schedules_records(db))


# ═══ D-20 vistas guardadas ═══════════════════════════════════════════════════

def test_vistas_de_vulnerabilidades_y_busquedas_del_chat_en_saved_filters(db):
    from types import SimpleNamespace
    from app.models.epics import SavedFilter
    from app.services.cmdb_software.riesgo import metricas
    from app.services.collaboration.workspaces import busquedas_y_menciones as busq
    from app.services.epics_service import list_saved_filters
    yo = SimpleNamespace(id=ADMIN, organization_id=ORG)
    v = metricas.crear_vista(db, ORG, {"name": "Críticas", "group_by": "cve", "filters": {"severity": "critical"},
                                       "shared": False}, yo)
    fila = db.query(SavedFilter).filter(SavedFilter.id == v["id"]).one()
    assert fila.entity_type == "cmdb_software" and json.loads(fila.config)["group_by"] == "cve"
    assert [x["id"] for x in metricas.vistas(db, ORG, yo)] == [v["id"]]
    metricas.cambiar_vista(db, ORG, v["id"], {"name": "Críticas 2", "columns": []}, yo)
    vista = metricas.vistas(db, ORG, yo)[0]
    assert vista["name"] == "Críticas 2" and vista["group_by"] == "cve" and vista["columns"] == []
    b = busq.save_search(db, yo, name="Bugs", query="bug", is_pinned=True)
    assert db.query(SavedFilter).filter(SavedFilter.id == b["id"]).one().entity_type == "colaboracion"
    assert busq.registrar_uso_de_busqueda(db, yo, b["id"]) == "bug"
    lista = busq.list_saved_searches(db, yo)
    assert lista[0]["id"] == b["id"] and lista[0]["use_count"] == 1 and lista[0]["is_pinned"] is True
    # `/epics/filters` no los ve.
    assert not {x["entity_type"] for x in list_saved_filters(None, ADMIN, db)} & {"cmdb_software", "colaboracion"}
    metricas.borrar_vista(db, ORG, v["id"], yo)
    busq.delete_saved_search(db, yo, b["id"])
    db.commit()
    assert db.query(SavedFilter).filter(SavedFilter.id.in_([v["id"], b["id"]])).count() == 0


# ═══ Migración 229: datos ════════════════════════════════════════════════════

def _con_migracion(conn, funcion):
    from alembic.operations import Operations
    from alembic.runtime.migration import MigrationContext
    ctx = MigrationContext.configure(conn)
    with Operations.context(ctx):
        funcion()


def _base_con_duplicados():
    """SQLite nueva con el esquema actual, las 8 tablas antiguas y datos en ellas."""
    import app.models  # noqa: F401
    from app.db.base import Base
    m = _m229()
    eng = sa.create_engine("sqlite://")
    Base.metadata.create_all(eng)
    ahora = "2026-11-30 10:00:00.000000"   # texto: el adaptador de sqlite3 para fechas está obsoleto
    with eng.begin() as conn:
        md = sa.MetaData()
        md.reflect(conn)
        for tabla, (columnas, _) in m._definiciones().items():
            sa.Table(tabla, md, *columnas).create(conn)
        x = lambda sql, **p: conn.execute(sa.text(sql), p)  # noqa: E731
        # SQLite sin claves ajenas activas: bastan las fichas que la migración mira (tareas,
        # páginas y tickets existentes); empresa y usuarios no hacen falta.
        x("INSERT INTO tasks (id, organization_id, project_id, code, title, status, priority, version) "
          "VALUES ('t1', 'o1', 'p1', 'T1', 'T', 'todo', 'medium', 1)")
        x("INSERT INTO wiki_pages (id, organization_id, space_id, title, slug) VALUES ('wp1', 'o1', 'ws1', 'Pg', 'pg')")
        x("INSERT INTO sd_tickets (id, organization_id, number, ticket_type, title, description, status, priority) "
          "VALUES ('tk1', 'o1', 'INC-1', 'incident', 'Tk', 'd', 'new', 'p2_high')")
        x("INSERT INTO task_comments (id, organization_id, is_active, task_id, author_id, content, created_at) "
          "VALUES ('tc1', 'o1', 1, 't1', 'u1', 'hola', :a)", a=ahora)
        x("INSERT INTO wiki_comments (id, organization_id, page_id, parent_id, content, is_resolved, created_by, "
          "created_at) VALUES ('wc1', 'o1', 'wp1', NULL, 'raíz', 0, 'u1', :a)", a=ahora)
        x("INSERT INTO wiki_comments (id, organization_id, page_id, parent_id, content, is_resolved, created_by, "
          "created_at) VALUES ('wc2', 'o1', 'wp1', 'wc1', 'resp', 1, 'u1', :a)", a=ahora)
        x("INSERT INTO threaded_comments (id, organization_id, entity_type, entity_id, parent_id, content, "
          "is_active, is_resolved, created_by, created_at) VALUES ('th1', 'o1', 'ticket', 'tk1', NULL, 'en ticket', "
          "1, 0, 'u1', :a)", a=ahora)
        x("INSERT INTO threaded_comments (id, organization_id, entity_type, entity_id, parent_id, content, "
          "is_active, is_resolved, created_by, created_at) VALUES ('th2', 'o1', 'ticket', 'tk1', 'th1', 'borrado', "
          "0, 0, 'u1', :a)", a=ahora)
        x("INSERT INTO threaded_comments (id, organization_id, entity_type, entity_id, parent_id, content, "
          "is_active, is_resolved, created_by, created_at) VALUES ('th3', 'o1', 'task', 't1', NULL, 'nativo', "
          "1, 0, 'u1', :a)", a=ahora)
        x("INSERT INTO project_custom_fields (id, organization_id, project_id, name, field_key, field_type, options, "
          "is_required, show_in_list, sort_order, created_at) VALUES ('pf1', 'o1', 'p1', 'Sev', 'sev', 'select', "
          "'[\"a\"]', 1, 0, 2, :a)", a=ahora)
        x("INSERT INTO project_custom_field_values (id, organization_id, field_id, task_id, value, updated_at) "
          "VALUES ('pv1', 'o1', 'pf1', 't1', 'a', :a)", a=ahora)
        x("INSERT INTO sla_schedules (id, organization_id, name, timezone, is_default, work_days, work_start, "
          "work_end, created_at) VALUES ('ss1', 'o1', '9-18', 'Europe/Madrid', 1, '[1,2,3,4,5]', :i, :f, :a)",
          i="09:00:00.000000", f="18:00:00.000000", a=ahora)
        x("INSERT INTO sla_schedules (id, organization_id, name, timezone, is_default, work_days, created_at) "
          "VALUES ('ss2', 'o1', '24/7', 'UTC', 0, '[1,2,3,4,5,6,7]', :a)", a=ahora)
        x("INSERT INTO sla_holidays (id, organization_id, schedule_id, date, name, country) "
          "VALUES ('sh1', 'o1', 'ss1', :d, 'Reyes', 'ES')", d="2026-01-06")
        x("INSERT INTO sw_saved_views (id, organization_id, owner_user_id, name, surface, group_by, filters, "
          "columns, shared, created_at, updated_at) VALUES ('sv1', 'o1', 'u1', 'Críticas', NULL, 'cve', "
          "'{\"severity\": \"critical\"}', '[\"cve\"]', 1, :a, :a)", a=ahora)
        x("INSERT INTO collaboration_saved_searches (id, organization_id, user_id, name, query, parsed, is_pinned, "
          "use_count, last_used_at, created_at) VALUES ('cs1', 'o1', 'u1', 'Bugs', 'bug', '{\"text\": \"bug\"}', "
          "1, 3, :a, :a)", a=ahora)
    return eng, m


def test_migracion_229_sube_con_los_mismos_ids_y_se_deshace():
    eng, m = _base_con_duplicados()
    with eng.begin() as conn:
        _con_migracion(conn, m.upgrade)
        q = lambda sql: conn.execute(sa.text(sql)).mappings().all()  # noqa: E731
        tablas = set(sa.inspect(conn).get_table_names())
        assert not tablas & set(m.LEGADAS)
        hilo = {r["id"]: r for r in q("SELECT * FROM threaded_comments")}
        assert (hilo["tc1"]["entity_type"], hilo["tc1"]["entity_id"], hilo["tc1"]["origen"]) == \
            ("task", "t1", "task_comments")
        assert (hilo["wc2"]["parent_id"], bool(hilo["wc2"]["is_resolved"]), hilo["wc2"]["entity_type"]) == \
            ("wc1", True, "wiki_page")
        assert "th1" not in hilo and "th2" not in hilo and hilo["th3"]["origen"] is None
        notas = {r["id"]: r for r in q("SELECT * FROM sd_ticket_comments")}
        assert notas["th1"]["is_public"] in (0, False) and notas["th1"]["retracted_at"] is None
        assert notas["th2"]["retracted_at"] is not None
        assert json.loads(notas["th2"]["system_params"])["parent_id"] == "th1"
        campo = q("SELECT * FROM custom_fields WHERE id = 'pf1'")[0]
        assert (campo["entity"], campo["project_id"], bool(campo["show_in_list"])) == ("task", "p1", False)
        assert q("SELECT entity_id, value FROM custom_field_values WHERE id = 'pv1'")[0] == {"entity_id": "t1",
                                                                                         "value": "a"}
        cal = q("SELECT * FROM sla_calendars WHERE id = 'ss1'")[0]
        assert (cal["work_days"], cal["work_start"], cal["work_end"], bool(cal["is_default"]), cal["origen"]) == \
            ("1,2,3,4,5", "09:00", "18:00", True, "sla_schedules")
        assert q("SELECT work_start, work_end FROM sla_calendars WHERE id = 'ss2'")[0] == \
            {"work_start": "09:00", "work_end": "17:00"}
        fest = q("SELECT * FROM sla_calendar_holidays WHERE id = 'sh1'")[0]
        assert (fest["calendar_id"], fest["holiday_date"], fest["country"]) == ("ss1", "2026-01-06", "ES")
        vistas = {r["id"]: r for r in q("SELECT * FROM saved_filters")}
        assert vistas["sv1"]["entity_type"] == "cmdb_software"
        assert json.loads(vistas["sv1"]["config"])["filters"] == {"severity": "critical"}
        assert vistas["cs1"]["entity_type"] == "colaboracion" and vistas["cs1"]["nql_query"] == "bug"
        assert json.loads(vistas["cs1"]["config"])["use_count"] == 3

        # Deshacer: vuelven las 8 tablas con los mismos ids y valores.
        _con_migracion(conn, m.downgrade)
        tablas = set(sa.inspect(conn).get_table_names())
        assert set(m.LEGADAS) <= tablas
        assert q("SELECT task_id, content FROM task_comments WHERE id = 'tc1'")[0] == {"task_id": "t1",
                                                                                      "content": "hola"}
        assert q("SELECT parent_id FROM wiki_comments WHERE id = 'wc2'")[0]["parent_id"] == "wc1"
        hilo = {r["id"]: r for r in q("SELECT * FROM threaded_comments")}
        assert set(hilo) == {"th1", "th2", "th3"} and hilo["th2"]["parent_id"] == "th1"
        assert bool(hilo["th2"]["is_active"]) is False
        assert q("SELECT COUNT(*) AS n FROM sd_ticket_comments")[0]["n"] == 0
        assert q("SELECT project_id FROM project_custom_fields WHERE id = 'pf1'")[0]["project_id"] == "p1"
        assert q("SELECT COUNT(*) AS n FROM custom_fields WHERE id = 'pf1'")[0]["n"] == 0
        assert json.loads(q("SELECT work_days FROM sla_schedules WHERE id = 'ss1'")[0]["work_days"]) == \
            [1, 2, 3, 4, 5]
        assert q("SELECT country FROM sla_holidays WHERE id = 'sh1'")[0]["country"] == "ES"
        assert q("SELECT group_by FROM sw_saved_views WHERE id = 'sv1'")[0]["group_by"] == "cve"
        assert q("SELECT use_count FROM collaboration_saved_searches WHERE id = 'cs1'")[0]["use_count"] == 3
        assert "origen" not in {c["name"] for c in sa.inspect(conn).get_columns("threaded_comments")}
        assert "project_id" not in {c["name"] for c in sa.inspect(conn).get_columns("custom_fields")}


def test_migracion_229_no_borra_nada_si_la_copia_no_cuadra(monkeypatch):
    eng, m = _base_con_duplicados()
    # Una copia que no deja el valor de origen: la comprobación fila a fila tiene que pararla.
    original = m._insertar

    def _insertar_mal(destino, valores):
        if destino == "threaded_comments" and valores.get("id") == "tc1":
            valores = dict(valores, content="otra cosa")
        original(destino, valores)

    monkeypatch.setattr(m, "_insertar", _insertar_mal)
    with pytest.raises(m.MigracionNoCuadra):
        with eng.begin() as conn:
            _con_migracion(conn, m.upgrade)
    with eng.connect() as conn:
        assert set(m.LEGADAS) <= set(sa.inspect(conn).get_table_names())
        assert conn.execute(sa.text("SELECT COUNT(*) FROM task_comments")).scalar() == 1


def test_migracion_229_sin_tablas_de_origen_no_hace_nada():
    import app.models  # noqa: F401
    from app.db.base import Base
    m = _m229()
    eng = sa.create_engine("sqlite://")
    Base.metadata.create_all(eng)
    with eng.begin() as conn:
        _con_migracion(conn, m.upgrade)
        _con_migracion(conn, m.upgrade)   # idempotente
        assert not set(m.LEGADAS) & set(sa.inspect(conn).get_table_names())
