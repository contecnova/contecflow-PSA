"""PENDIENTE 55 [A2]: búsquedas «contiene» sin comodines del usuario y sprints por empresa en Google Calendar."""
from __future__ import annotations

import re
from datetime import date
from pathlib import Path

from app.db.buscar_texto import contiene, escapar_like
from tests.conftest import fila_global, organizaciones

RAIZ = Path(__file__).resolve().parent.parent


def test_vigilante_no_vuelve_ilike_sin_escapar():
    """Ningún `like`/`ilike` con un f-string sin `escape=` fuera del ayudante común (antes 49 sitios)."""
    patron = re.compile(r"""\.i?like\(f["'][^"']*\{(?!.*escape=)""")
    sitios = [f"{p.relative_to(RAIZ)}:{n}" for p in (RAIZ / "app").rglob("*.py")
              if p.name != "buscar_texto.py"
              for n, linea in enumerate(p.read_text(encoding="utf-8").splitlines(), 1) if patron.search(linea)]
    assert sitios == [], "usa app.db.buscar_texto.contiene: " + ", ".join(sitios)


def test_escapar_like():
    assert escapar_like("a_b%c\\d") == "a\\_b\\%c\\\\d"
    assert escapar_like(None) == ""


def test_un_guion_bajo_no_casa_con_todo(db):
    from app.models.issue_types import FTSEntry
    db.add_all([FTSEntry(entity_type="task", entity_id="t1", title="plan_mensual", organization_id="1"),
                FTSEntry(entity_type="task", entity_id="t2", title="otra cosa", organization_id="1")])
    db.commit()
    assert [f.entity_id for f in db.query(FTSEntry).filter(contiene(FTSEntry.title, "_"))] == ["t1"]
    assert db.query(FTSEntry).filter(contiene(FTSEntry.title, "%")).count() == 0
    assert db.query(FTSEntry).filter(contiene(FTSEntry.title, "PLAN_")).count() == 1


def test_calendario_solo_publica_los_sprints_de_su_empresa(db, monkeypatch):
    """Antes `sync_calendar` leía los sprints de toda la instalación (sin `organization_id`)."""
    import httpx
    from app.models.cab import IntegrationConfig, IntegrationType
    from app.models.project import Project, ProjectStatus, ProjectType
    from app.models.sprints import Sprint
    from app.services.cab_service import integraciones

    organizaciones(db, "org-a2-otra")
    with fila_global(db):
        for org, pid in (("1", "prj-a2-1"), ("org-a2-otra", "prj-a2-2")):
            db.add(Project(id=pid, organization_id=org, code=pid[-5:], name=pid, project_type=ProjectType.consulting,
                           status=ProjectStatus.active, created_by="admin-test-id"))
            db.add(Sprint(project_id=pid, organization_id=org, number=1, name=f"S-{org}",
                          start_date=date(2026, 12, 1), end_date=date(2026, 12, 14)))
        cfg = IntegrationConfig(organization_id="1", integration_type=IntegrationType.google_calendar, name="cal")
        db.add(cfg)
        db.commit()
        monkeypatch.setattr(integraciones, "_config_de",
                            lambda _db, _c: {"access_token": "t", "calendar_id": "a/b?c"})
        enviados = []

        def _post(url, json, **_):
            enviados.append((url, json["summary"]))
            return httpx.Response(200, json={"id": f"ev{len(enviados)}"}, request=httpx.Request("POST", url))
        monkeypatch.setattr(httpx, "post", _post)
        integraciones.sync_calendar(db, cfg, {})
    assert [s for _, s in enviados] == ["Sprint: S-1"]
    assert "/calendars/a%2Fb%3Fc/events" in enviados[0][0]
