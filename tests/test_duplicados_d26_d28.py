"""Etiquetas comunes (D-26) y bandeja común de avisos y alertas (D-28 resto). 01-12-2026.

Escritos SIN ejecutar (orden del usuario): se ejecutan en la prueba general final.

- D-26: un solo modelo (`etiquetas` + `etiquetas_enlaces`) y un solo servicio (`app/services/etiquetas.py`)
  para las privadas del cuaderno, el catálogo de cada espacio de la wiki y el texto libre de los documentos;
  las rutas de siempre con la misma respuesta. Migración 244: mismos ids, comprobación, deshacer real.
- D-28 resto: `notifications` es la bandeja común (herencia de una sola tabla por `canal`): la campana no ve
  las filas del chat ni las alertas, y cada tipo conserva sus nombres. Migración 252: mismos ids,
  comprobación fila a fila, deshacer real.
"""
from __future__ import annotations

import importlib.util
from datetime import date, datetime, timezone
from pathlib import Path

import pytest
import sqlalchemy as sa

REPO = Path(__file__).resolve().parents[1]
ORG = "1"
ADMIN = "admin-test-id"


def _migracion(nombre: str):
    ruta = REPO / "alembic" / "versions" / f"{nombre}.py"
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _correr(motor, nombre: str, funcion: str):
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    m = _migracion(nombre)
    with motor.begin() as c:
        ctx = MigrationContext.configure(c)
        with Operations.context(ctx):
            getattr(m, funcion)()


# ═══ D-26: estructura ═════════════════════════════════════════════════════════

def test_ESTRUCTURAL_tres_tablas_de_etiquetas_fuera_de_los_modelos():
    import app.models  # noqa: F401
    from app.db.base import Base
    tablas = set(Base.metadata.tables)
    assert {"etiquetas", "etiquetas_enlaces"} <= tablas
    assert not {"wiki_tags", "wiki_page_tags", "notebook_tags", "document_tags"} & tablas
    import app.models as m
    for nombre in ("WikiTag", "WikiPageTag", "NotebookTag", "DocumentTag"):
        assert not hasattr(m, nombre), nombre


def test_ESTRUCTURAL_nadie_importa_las_clases_retiradas():
    for ruta in list((REPO / "app").rglob("*.py")) + list((REPO / "scripts").rglob("*.py")):
        texto = ruta.read_text(encoding="utf-8", errors="ignore")
        for nombre in ("WikiTag", "WikiPageTag", "NotebookTag", "DocumentTag"):
            assert f"import {nombre}" not in texto and f" {nombre}(" not in texto and f"{nombre}." not in texto, \
                f"{ruta}: {nombre}"


def test_ESTRUCTURAL_la_pieza_del_kit_se_usa_en_los_tres_modulos():
    kit = (REPO / "frontend/src/components/ui/Etiqueta.tsx").read_text(encoding="utf-8")
    assert "export function Etiqueta" in kit and "colorDeEtiqueta" in kit
    assert "Etiqueta" in (REPO / "frontend/src/components/ui/index.tsx").read_text(encoding="utf-8")
    for ruta in ("frontend/src/pages/WikiPage.tsx", "frontend/src/components/documentos/PestanasDeFicha.tsx",
                 "frontend/src/components/cuaderno/TodasMisTareas.tsx",
                 "frontend/src/components/cuaderno/EtiquetaEnLinea.tsx",
                 "frontend/src/components/cuaderno/ConfigCuaderno.tsx"):
        texto = (REPO / ruta).read_text(encoding="utf-8")
        assert "<Etiqueta" in texto or "<EtiquetaUi" in texto, ruta
        assert "wk-tag-dot" not in texto and "className={`cdn-etiqueta" not in texto, ruta


# ═══ D-26: servicio común ═════════════════════════════════════════════════════

def test_privadas_solo_de_su_duena_y_con_la_respuesta_de_siempre(db):
    from types import SimpleNamespace
    from app.services.cuaderno import servicio
    yo = SimpleNamespace(id=ADMIN, organization_id=ORG)
    e = servicio.crear_etiqueta(db, yo, {"label": "Llamar mañana", "color": "red", "icon": "phone"})
    assert e["scope"] == "mine" and e["key"].startswith("u_") and e["label"] == "Llamar mañana"
    assert e["color"] == "red" and e["icon"] == "phone"
    from app.models.etiquetas import Etiqueta
    fila = db.get(Etiqueta, e["id"])
    assert (fila.ambito, fila.contexto, fila.owner_id, fila.clave) == ("privada", "cuaderno", ADMIN, e["key"])
    assert any(x.get("id") == e["id"] for x in servicio.etiquetas(db, yo))
    otro = SimpleNamespace(id="otro-usuario", organization_id=ORG)
    assert not any(x.get("id") == e["id"] for x in servicio.etiquetas(db, otro))
    with pytest.raises(Exception):
        servicio.borrar_etiqueta(db, otro, e["id"])
    servicio.borrar_etiqueta(db, yo, e["id"])
    db.flush()
    assert db.get(Etiqueta, e["id"]) is None


def test_rgpd_del_cuaderno_copia_y_borra_las_privadas(db):
    from types import SimpleNamespace
    from app.services.cuaderno import rgpd, servicio
    yo = SimpleNamespace(id=ADMIN, organization_id=ORG)
    servicio.crear_etiqueta(db, yo, {"label": "Mía"})
    copia = rgpd.copia(db, ORG, ADMIN)
    assert any(t["label"] == "Mía" for t in copia["notebook_tags"])
    informe = rgpd.suprimir(db, ORG, ADMIN)
    assert informe["tags"] >= 1
    from app.services import etiquetas
    assert etiquetas.privadas(db, ADMIN) == []


def _espacio_y_pagina(db):
    from app.models.epics import WikiPage, WikiSpace
    sp = WikiSpace(organization_id=ORG, name="Espacio D26", slug="espacio-d26", created_by=ADMIN)
    db.add(sp)
    db.flush()
    pg = WikiPage(organization_id=ORG, space_id=sp.id, title="Página", slug="pagina")
    db.add(pg)
    db.commit()
    return sp, pg


def test_catalogo_de_espacio_con_la_misma_respuesta(db):
    from app.services import cmdb_service as svc
    sp, pg = _espacio_y_pagina(db)
    t = svc.create_wiki_tag(sp.id, "Arquitectura", "#7a8aaa", ADMIN, db)
    assert set(t) == {"id", "name", "color"} and t["name"] == "Arquitectura"
    assert svc.add_page_tag(pg.id, t["id"], db) == {"linked": True}
    assert svc.add_page_tag(pg.id, t["id"], db) == {"linked": True}          # idempotente
    lista = svc.list_wiki_tags(sp.id, db)
    assert lista == [{"id": t["id"], "name": "Arquitectura", "color": "#7a8aaa", "page_count": 1}]
    assert svc.get_page_tags(pg.id, db) == [{"id": t["id"], "name": "Arquitectura", "color": "#7a8aaa"}]
    assert svc.get_pages_by_tag(sp.id, t["id"], db)[0]["id"] == pg.id
    with pytest.raises(Exception):
        svc.delete_wiki_tag(t["id"], db)                                       # en uso
    assert svc.remove_page_tag(pg.id, t["id"], db) == {"unlinked": True}
    assert svc.delete_wiki_tag(t["id"], db)["ok"] is True
    assert svc.list_wiki_tags(sp.id, db) == []


def test_enlazar_una_etiqueta_inexistente_es_404_y_no_500(db):
    from app.core.errores import ErrorDeDominio
    from app.services import cmdb_service as svc
    _sp, pg = _espacio_y_pagina(db)
    with pytest.raises(ErrorDeDominio) as e:
        svc.add_page_tag(pg.id, "no-existe", db)
    assert e.value.status_code == 404


def test_borrar_la_pagina_borra_sus_enlaces(db):
    from app.models.etiquetas import EtiquetaEnlace
    from app.services import cmdb_service as svc
    sp, pg = _espacio_y_pagina(db)
    t = svc.create_wiki_tag(sp.id, "X", "#000000", ADMIN, db)
    svc.add_page_tag(pg.id, t["id"], db)
    db.delete(pg)
    db.commit()
    assert db.query(EtiquetaEnlace).filter(EtiquetaEnlace.wiki_page_id == pg.id).count() == 0


def test_etiquetas_libres_de_documentos_por_la_api(client, admin_token, db):
    h = {"Authorization": f"Bearer {admin_token}"}
    r = client.post("/api/v1/documents", headers=h, json={"title": "Doc D26"})
    assert r.status_code == 200, r.text
    doc = r.json()["data"]
    assert doc["tags"] == []
    assert client.post(f"/api/v1/documents/{doc['id']}/tags", headers=h, json={"tag": "contrato"}).status_code == 200
    assert client.get(f"/api/v1/documents/{doc['id']}", headers=h).json()["data"]["tags"] == ["contrato"]
    assert client.post(f"/api/v1/documents/{doc['id']}/tags", headers=h, json={"tag": "Revisado"}).status_code == 200
    assert client.post(f"/api/v1/documents/{doc['id']}/tags", headers=h, json={"tag": "revisado"}).status_code == 409
    lista = client.get("/api/v1/documents", headers=h, params={"tags": "revisado"}).json()
    items = lista.get("items") or lista.get("data") or []
    assert any(d["id"] == doc["id"] for d in items)
    assert client.delete(f"/api/v1/documents/{doc['id']}/tags/revisado", headers=h).status_code == 200
    assert client.delete(f"/api/v1/documents/{doc['id']}/tags/revisado", headers=h).status_code == 404
    from app.models.etiquetas import Etiqueta
    # La libre que ya no lleva nadie se borra (como la fila de `document_tags`).
    assert db.query(Etiqueta).filter(Etiqueta.ambito == "libre", Etiqueta.nombre == "revisado").count() == 0


def test_una_libre_se_reutiliza_entre_documentos(db):
    from app.models.etiquetas import Etiqueta
    from app.services import etiquetas
    from app.models.documents import Document
    a = Document(organization_id=ORG, title="A", created_by=ADMIN)
    b = Document(organization_id=ORG, title="B", created_by=ADMIN)
    db.add_all([a, b])
    db.flush()
    etiquetas.poner_libre(db, "documento", a.id, "común", organization_id=ORG)
    etiquetas.poner_libre(db, "documento", b.id, "común", organization_id=ORG)
    assert db.query(Etiqueta).filter(Etiqueta.ambito == "libre", Etiqueta.nombre == "común").count() == 1
    assert etiquetas.nombres_libres_de(db, "documento", a.id) == ["común"]
    assert etiquetas.quitar_libre(db, "documento", a.id, "común", organization_id=ORG) is True
    assert db.query(Etiqueta).filter(Etiqueta.ambito == "libre", Etiqueta.nombre == "común").count() == 1
    assert etiquetas.quitar_libre(db, "documento", b.id, "común", organization_id=ORG) is True
    assert db.query(Etiqueta).filter(Etiqueta.ambito == "libre", Etiqueta.nombre == "común").count() == 0


# ═══ D-26: migración 244 ══════════════════════════════════════════════════════

def test_ESTRUCTURAL_244_es_autonoma_y_sigue_a_la_243():
    fuente = (REPO / "alembic/versions/244_etiquetas_comunes.py").read_text(encoding="utf-8")
    assert "app.services" not in fuente.replace("`app.services`", "")
    m = _migracion("244_etiquetas_comunes")
    assert (m.revision, m.down_revision) == ("244_etiquetas_comunes", "243_bitacoras_restantes_en_cadena")


def _base_244(tmp_path):
    motor = sa.create_engine(f"sqlite:///{tmp_path / 'm244.db'}")
    with motor.begin() as c:
        x = lambda s, **p: c.execute(sa.text(s), p)  # noqa: E731
        for t in ("organizations", "wiki_spaces", "wiki_pages", "documents"):
            x(f"CREATE TABLE {t} (id VARCHAR(36) PRIMARY KEY)")
        x("CREATE TABLE users (id VARCHAR(36) PRIMARY KEY)")
        x("CREATE TABLE notebook_tags (id VARCHAR(36) PRIMARY KEY, organization_id VARCHAR(36), owner_id VARCHAR(36), "
          "key VARCHAR(40), label VARCHAR(80), color VARCHAR(20), icon VARCHAR(30), created_at DATETIME)")
        x("CREATE TABLE wiki_tags (id VARCHAR(36) PRIMARY KEY, organization_id VARCHAR(36), space_id VARCHAR(36), "
          "name VARCHAR(80), color VARCHAR(20), is_active BOOLEAN, created_by VARCHAR(36), created_at DATETIME)")
        x("CREATE TABLE wiki_page_tags (id VARCHAR(36) PRIMARY KEY, organization_id VARCHAR(36), page_id VARCHAR(36), "
          "tag_id VARCHAR(36))")
        x("CREATE TABLE document_tags (id VARCHAR(36) PRIMARY KEY, organization_id VARCHAR(36), "
          "document_id VARCHAR(36), tag_name VARCHAR(100))")
        x("INSERT INTO organizations VALUES ('o1')")
        x("INSERT INTO users VALUES ('u1')")
        x("INSERT INTO wiki_spaces VALUES ('s1')")
        x("INSERT INTO wiki_pages VALUES ('p1')")
        x("INSERT INTO documents VALUES ('d1')")
        x("INSERT INTO documents VALUES ('d2')")
        x("INSERT INTO notebook_tags VALUES ('nt1', 'o1', 'u1', 'u_llamar', 'Llamar', 'red', 'phone', "
          "'2026-11-01 10:00:00')")
        x("INSERT INTO wiki_tags VALUES ('wt1', 'o1', 's1', 'Arquitectura', '#7a8aaa', 1, 'u1', '2026-11-02 10:00:00')")
        x("INSERT INTO wiki_tags VALUES ('wt2', 'o1', 's1', 'Vieja', '#000000', 0, NULL, '2026-11-02 11:00:00')")
        x("INSERT INTO wiki_page_tags VALUES ('wpt1', 'o1', 'p1', 'wt1')")
        x("INSERT INTO document_tags VALUES ('dt1', 'o1', 'd1', 'contrato')")
        x("INSERT INTO document_tags VALUES ('dt2', 'o1', 'd2', 'contrato')")
        x("INSERT INTO document_tags VALUES ('dt3', 'o1', 'd2', 'urgente')")
    return motor


def test_244_sube_y_baja_sin_perder_nada(tmp_path):
    motor = _base_244(tmp_path)
    _correr(motor, "244_etiquetas_comunes", "upgrade")
    with motor.connect() as c:
        q = lambda s: [dict(r) for r in c.execute(sa.text(s)).mappings()]  # noqa: E731
        tablas = set(sa.inspect(c).get_table_names())
        assert not {"notebook_tags", "wiki_tags", "wiki_page_tags", "document_tags"} & tablas
        e = {r["id"]: r for r in q("SELECT * FROM etiquetas")}
        assert (e["nt1"]["ambito"], e["nt1"]["owner_id"], e["nt1"]["clave"], e["nt1"]["nombre"]) == \
            ("privada", "u1", "u_llamar", "Llamar")
        assert (e["wt1"]["ambito"], e["wt1"]["space_id"], e["wt1"]["nombre"], bool(e["wt1"]["is_active"])) == \
            ("espacio", "s1", "Arquitectura", True)
        assert bool(e["wt2"]["is_active"]) is False
        libres = [r for r in e.values() if r["ambito"] == "libre"]
        assert sorted(r["nombre"] for r in libres) == ["contrato", "urgente"]       # una por nombre
        en = {r["id"]: r for r in q("SELECT * FROM etiquetas_enlaces")}
        assert (en["wpt1"]["objeto_tipo"], en["wpt1"]["wiki_page_id"], en["wpt1"]["etiqueta_id"]) == \
            ("wiki_page", "p1", "wt1")
        assert en["dt1"]["etiqueta_id"] == en["dt2"]["etiqueta_id"]                  # la misma «contrato»
        assert (en["dt3"]["objeto_tipo"], en["dt3"]["documento_id"]) == ("documento", "d2")
    _correr(motor, "244_etiquetas_comunes", "downgrade")
    with motor.connect() as c:
        q = lambda s: [dict(r) for r in c.execute(sa.text(s)).mappings()]  # noqa: E731
        assert not {"etiquetas", "etiquetas_enlaces"} & set(sa.inspect(c).get_table_names())
        assert q("SELECT id, owner_id, key, label FROM notebook_tags") == \
            [{"id": "nt1", "owner_id": "u1", "key": "u_llamar", "label": "Llamar"}]
        assert sorted(r["id"] for r in q("SELECT id FROM wiki_tags")) == ["wt1", "wt2"]
        assert q("SELECT id, page_id, tag_id FROM wiki_page_tags") == [{"id": "wpt1", "page_id": "p1", "tag_id": "wt1"}]
        assert sorted((r["id"], r["document_id"], r["tag_name"]) for r in q("SELECT * FROM document_tags")) == \
            [("dt1", "d1", "contrato"), ("dt2", "d2", "contrato"), ("dt3", "d2", "urgente")]


def test_244_si_no_cuadra_no_borra_nada(tmp_path, monkeypatch):
    m = _migracion("244_etiquetas_comunes")
    motor = _base_244(tmp_path)
    # Una copia que no cuadra: la comprobación debe parar antes de borrar.
    original = m._existentes

    def falsea(bind, tabla, ids):
        d = original(bind, tabla, ids)
        if tabla == "etiquetas" and "nt1" in d:
            d["nt1"] = {**d["nt1"], "nombre": "otra cosa"}
        return d
    monkeypatch.setattr(m, "_existentes", falsea)
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    with pytest.raises(m.MigracionNoCuadra):
        with motor.begin() as c:
            with Operations.context(MigrationContext.configure(c)):
                m.upgrade()
    with motor.connect() as c:
        assert "notebook_tags" in sa.inspect(c).get_table_names()


# ═══ D-28: la bandeja común ═══════════════════════════════════════════════════

def test_ESTRUCTURAL_una_sola_tabla_para_avisos_y_alertas():
    import app.models  # noqa: F401
    from app.db.base import Base
    tablas = set(Base.metadata.tables)
    assert "notifications" in tablas
    assert not {"collaboration_notifications", "alerts", "resource_alerts", "imputation_alerts",
                "sw_risk_alert_log", "alm_renewal_alerts", "sd_monitoring_alerts"} & tablas
    from app.models.alert import Alert
    from app.models.alm import ALMRenewalAlert
    from app.models.avisos import Aviso
    from app.models.cmdb_riesgo import RiskAlertLog
    from app.models.collaboration import CollaborationNotification
    from app.models.enterprise import Notification
    from app.models.imputation import ImputationAlert
    from app.models.resources import ResourceAlert
    from app.models.service_desk import MonitoringAlert
    canales = {Notification: "general", CollaborationNotification: "chat", Alert: "alerta",
               ResourceAlert: "alerta_recurso", ImputationAlert: "alerta_imputacion",
               RiskAlertLog: "aviso_riesgo_sw", ALMRenewalAlert: "aviso_renovacion_alm",
               MonitoringAlert: "alerta_monitorizacion"}
    for clase, canal in canales.items():
        assert issubclass(clase, Aviso) and clase.__table__.name == "notifications"
        assert clase.__mapper__.polymorphic_identity == canal


def test_la_campana_no_ve_el_chat_ni_las_alertas_y_al_reves(db):
    from app.models.alert import Alert
    from app.models.collaboration import CollaborationNotification
    from app.models.enterprise import Notification
    db.add(Notification(organization_id=ORG, user_id=ADMIN, type="system", title="Campana"))
    db.add(CollaborationNotification(organization_id=ORG, user_id=ADMIN, title="Chat"))
    db.add(Alert(organization_id=ORG, user_id=ADMIN, alert_type="overload", severity="warning", title="Alerta"))
    db.commit()
    assert [n.title for n in db.query(Notification).filter(Notification.user_id == ADMIN)] == ["Campana"]
    chat = db.query(CollaborationNotification).filter(CollaborationNotification.user_id == ADMIN).all()
    assert [n.title for n in chat] == ["Chat"]
    assert chat[0].kind == "message" and chat[0].payload == {}           # valores por defecto de siempre
    al = db.query(Alert).filter(Alert.user_id == ADMIN).all()
    assert [a.title for a in al] == ["Alerta"] and al[0].alert_type == "overload" and al[0].is_resolved is False


def test_el_portal_recibe_en_la_bandeja_comun(db):
    from app.models.collaboration import CollaborationNotification
    n = CollaborationNotification(organization_id=ORG, client_user_id=None, title="Para el cliente",
                                  payload={"seccion": "tickets"})
    db.add(n)
    db.commit()
    assert db.get(CollaborationNotification, n.id).canal == "chat"


def test_alertas_con_sus_nombres_de_siempre(db):
    from app.models.imputation import ImputationAlert
    from app.models.resources import ResourceAlert, ResourceAlertType
    ra = ResourceAlert(organization_id=ORG, user_id=ADMIN, alert_type=ResourceAlertType.skill_gap, context='{"w": 1}')
    ia = ImputationAlert(organization_id=ORG, user_id=ADMIN, alert_date=date(2026, 11, 30))
    db.add_all([ra, ia])
    db.commit()
    assert ra.alert_type == "skill_gap" and ra.severity == "warning" and ra.triggered_at is not None
    assert ia.alert_type == "missing_hours" and ia.dismissed_at is None
    ra.acknowledged_at = datetime.now(timezone.utc)
    db.commit()
    assert db.query(ResourceAlert).filter(ResourceAlert.acknowledged_at.isnot(None)).count() == 1


def test_registros_de_avisos_mandados_no_se_repiten(db):
    from sqlalchemy.exc import IntegrityError
    from app.models.alm import ALMRenewalAlert
    from app.models.cmdb_riesgo import RiskAlertLog
    db.add(RiskAlertLog(organization_id=ORG, kind="kev", alert_key="CVE-1", recipients=2))
    db.commit()
    db.add(RiskAlertLog(organization_id=ORG, kind="kev", alert_key="CVE-1"))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()
    a = ALMRenewalAlert(organization_id=ORG, entity_type="contract", entity_id="c1", kind="notice",
                        reference_date=date(2027, 1, 1), alert_date=date(2026, 12, 1), days_before=31, is_sent=True)
    db.add(a)
    db.commit()
    assert a.clave_unica == "contract:c1:notice:2027-01-01" and a.entity_id == "c1" and a.days_before == 31
    db.add(ALMRenewalAlert(organization_id=ORG, entity_type="contract", entity_id="c1", kind="notice",
                           reference_date=date(2027, 1, 1), alert_date=date(2026, 12, 2), days_before=30))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_monitorizacion_con_sus_nombres_de_siempre(db):
    from app.models.service_desk import MonitoringAlert
    m = MonitoringAlert(organization_id=ORG, source="alertmanager", dedupe_key="fp1", title="CPU alta")
    db.add(m)
    db.commit()
    assert (m.status, m.occurrences) == ("firing", 1) and m.last_seen_at is not None
    m.occurrences += 1
    db.commit()
    fila = db.query(MonitoringAlert).filter(MonitoringAlert.source == "alertmanager",
                                            MonitoringAlert.dedupe_key == "fp1",
                                            MonitoringAlert.status == "firing").one()
    assert fila.occurrences == 2


# ═══ D-28: migración 252 ══════════════════════════════════════════════════════

def test_ESTRUCTURAL_252_es_autonoma_y_sigue_a_la_251():
    fuente = (REPO / "alembic/versions/252_bandeja_comun_de_avisos.py").read_text(encoding="utf-8")
    assert "app.services" not in fuente.replace("`app.services`", "")
    m = _migracion("252_bandeja_comun_de_avisos")
    assert (m.revision, m.down_revision) == ("252_bandeja_comun_de_avisos", "251_webhooks_entrantes_comunes")


def _base_252(tmp_path):
    motor = sa.create_engine(f"sqlite:///{tmp_path / 'm252.db'}")
    with motor.begin() as c:
        x = lambda s, **p: c.execute(sa.text(s), p)  # noqa: E731
        for t in ("organizations", "users", "client_users", "collaboration_conversations", "collaboration_messages",
                  "projects", "tasks", "sd_tickets", "sd_configuration_items"):
            x(f"CREATE TABLE {t} (id VARCHAR(36) PRIMARY KEY)")
        x("CREATE TABLE notifications (id VARCHAR(36) PRIMARY KEY, organization_id VARCHAR(36) NOT NULL, "
          "user_id VARCHAR(36) NOT NULL, type VARCHAR(40) NOT NULL, title VARCHAR(255) NOT NULL, body VARCHAR(1000), "
          "icon VARCHAR(10), color VARCHAR(20), resource VARCHAR(100), resource_id VARCHAR(120), "
          "action_url VARCHAR(500), is_active BOOLEAN NOT NULL DEFAULT 1, is_read BOOLEAN, read_at DATETIME, "
          "created_at DATETIME)")
        x("CREATE TABLE collaboration_notifications (id VARCHAR(36) PRIMARY KEY, organization_id VARCHAR(36), "
          "user_id VARCHAR(36), client_user_id VARCHAR(36), kind VARCHAR(20), conversation_id VARCHAR(36), "
          "message_id VARCHAR(36), title VARCHAR(200), body TEXT, payload TEXT, is_read BOOLEAN, "
          "delivered_email BOOLEAN, delivered_push BOOLEAN, created_at DATETIME, read_at DATETIME)")
        x("CREATE TABLE alerts (id VARCHAR(36) PRIMARY KEY, organization_id VARCHAR(36), is_active BOOLEAN, "
          "alert_type VARCHAR(40), severity VARCHAR(20), user_id VARCHAR(36), project_id VARCHAR(36), "
          "task_id VARCHAR(36), title VARCHAR(255), description TEXT, title_key VARCHAR(120), title_params TEXT, "
          "description_key VARCHAR(120), description_params TEXT, value FLOAT, threshold FLOAT, "
          "dedup_key VARCHAR(200), is_read BOOLEAN, is_resolved BOOLEAN, resolved_at DATETIME, "
          "resolved_by VARCHAR(36), email_sent BOOLEAN, slack_sent BOOLEAN, created_at DATETIME)")
        x("CREATE TABLE resource_alerts (id VARCHAR(36) PRIMARY KEY, organization_id VARCHAR(36), user_id VARCHAR(36), "
          "alert_type VARCHAR(40), context TEXT, severity VARCHAR(20), triggered_at DATETIME, "
          "acknowledged_at DATETIME, acknowledged_by VARCHAR(36))")
        x("CREATE TABLE imputation_alerts (id VARCHAR(36) PRIMARY KEY, organization_id VARCHAR(36), "
          "user_id VARCHAR(36), alert_date DATE, alert_type VARCHAR(50), created_at DATETIME, dismissed_at DATETIME)")
        x("CREATE TABLE sw_risk_alert_log (id VARCHAR(36) PRIMARY KEY, organization_id VARCHAR(36), kind VARCHAR(20), "
          "alert_key VARCHAR(200), recipients INTEGER, summary TEXT, sent_at DATETIME)")
        x("CREATE TABLE alm_renewal_alerts (id VARCHAR(36) PRIMARY KEY, organization_id VARCHAR(36), "
          "entity_type VARCHAR(20), entity_id VARCHAR(36), kind VARCHAR(20), reference_date DATE, alert_date DATE, "
          "days_before INTEGER, is_sent BOOLEAN, sent_at DATETIME, recipient_id VARCHAR(36), created_at DATETIME)")
        x("CREATE TABLE sd_monitoring_alerts (id VARCHAR(36) PRIMARY KEY, organization_id VARCHAR(36), "
          "source VARCHAR(50), dedupe_key VARCHAR(255), status VARCHAR(20), severity VARCHAR(30), title VARCHAR(500), "
          "description TEXT, ci_id VARCHAR(36), ticket_id VARCHAR(36), occurrences INTEGER, first_seen_at DATETIME, "
          "last_seen_at DATETIME, resolved_at DATETIME)")
        x("INSERT INTO organizations VALUES ('o1')")
        x("INSERT INTO users VALUES ('u1')")
        x("INSERT INTO client_users VALUES ('c1')")
        x("INSERT INTO projects VALUES ('p1')")
        x("INSERT INTO notifications (id, organization_id, user_id, type, title, is_active, is_read, created_at) "
          "VALUES ('n1', 'o1', 'u1', 'system', 'Campana', 1, 0, '2026-11-30 10:00:00')")
        x("INSERT INTO collaboration_notifications VALUES ('cn1', 'o1', NULL, 'c1', 'message', NULL, NULL, 'Hola', "
          "'cuerpo', '{\"seccion\": \"tickets\"}', 0, 1, 0, '2026-11-30 10:01:00', NULL)")
        x("INSERT INTO alerts VALUES ('a1', 'o1', 1, 'overload', 'warning', 'u1', 'p1', NULL, 'Carga', 'desc', "
          "'alerta.carga', '{\"n\": 1}', NULL, NULL, 110.0, 100.0, 'k1', 0, 0, NULL, NULL, 0, NULL, "
          "'2026-11-30 10:02:00')")
        x("INSERT INTO resource_alerts VALUES ('r1', 'o1', 'u1', 'skill_gap', '{\"w\": 1}', 'warning', "
          "'2026-11-30 10:03:00', NULL, NULL)")
        x("INSERT INTO imputation_alerts VALUES ('i1', 'o1', 'u1', '2026-11-29', 'missing_hours', "
          "'2026-11-30 10:04:00', NULL)")
        x("INSERT INTO sw_risk_alert_log VALUES ('s1', 'o1', 'kev', 'CVE-1', 3, 'resumen', '2026-11-30 10:05:00')")
        x("INSERT INTO alm_renewal_alerts VALUES ('l1', 'o1', 'contract', 'ct1', 'notice', '2027-01-01', '2026-12-01', "
          "31, 1, '2026-12-01 08:00:00', 'u1', '2026-12-01 08:00:00')")
        x("INSERT INTO sd_monitoring_alerts VALUES ('m1', 'o1', 'alertmanager', 'fp1', 'firing', 'critical', 'CPU', "
          "NULL, NULL, NULL, 4, '2026-11-30 09:00:00', '2026-11-30 10:06:00', NULL)")
    return motor


def test_252_sube_y_baja_sin_perder_nada(tmp_path):
    motor = _base_252(tmp_path)
    _correr(motor, "252_bandeja_comun_de_avisos", "upgrade")
    origenes = ("collaboration_notifications", "alerts", "resource_alerts", "imputation_alerts", "sw_risk_alert_log",
                "alm_renewal_alerts", "sd_monitoring_alerts")
    with motor.connect() as c:
        q = lambda s: [dict(r) for r in c.execute(sa.text(s)).mappings()]  # noqa: E731
        assert not set(origenes) & set(sa.inspect(c).get_table_names())
        b = {r["id"]: r for r in q("SELECT * FROM notifications")}
        assert {k: b[k]["canal"] for k in b} == {
            "n1": "general", "cn1": "chat", "a1": "alerta", "r1": "alerta_recurso", "i1": "alerta_imputacion",
            "s1": "aviso_riesgo_sw", "l1": "aviso_renovacion_alm", "m1": "alerta_monitorizacion"}
        assert (b["cn1"]["client_user_id"], b["cn1"]["subtipo"], b["cn1"]["title"]) == ("c1", "message", "Hola")
        assert (b["a1"]["subtipo"], b["a1"]["severidad"], b["a1"]["valor"], b["a1"]["clave_dedup"]) == \
            ("overload", "warning", 110.0, "k1")
        assert (b["r1"]["detalle"], b["i1"]["fecha"]) == ('{"w": 1}', "2026-11-29")
        assert (b["s1"]["clave_unica"], b["s1"]["contador"]) == ("kev:CVE-1", 3)
        assert (b["l1"]["resource"], b["l1"]["resource_id"], b["l1"]["dias"], b["l1"]["clave_unica"]) == \
            ("contract", "ct1", 31, "contract:ct1:notice:2027-01-01")
        assert (b["m1"]["estado"], b["m1"]["contador"], b["m1"]["subtipo"]) == ("firing", 4, "alertmanager")
    _correr(motor, "252_bandeja_comun_de_avisos", "downgrade")
    with motor.connect() as c:
        q = lambda s: [dict(r) for r in c.execute(sa.text(s)).mappings()]  # noqa: E731
        assert set(origenes) <= set(sa.inspect(c).get_table_names())
        assert [r["id"] for r in q("SELECT id FROM notifications")] == ["n1"]
        assert "canal" not in {x["name"] for x in sa.inspect(c).get_columns("notifications")}
        assert q("SELECT id, client_user_id, kind, title FROM collaboration_notifications") == \
            [{"id": "cn1", "client_user_id": "c1", "kind": "message", "title": "Hola"}]
        assert q("SELECT id, alert_type, value, dedup_key FROM alerts") == \
            [{"id": "a1", "alert_type": "overload", "value": 110.0, "dedup_key": "k1"}]
        assert q("SELECT id, context FROM resource_alerts") == [{"id": "r1", "context": '{"w": 1}'}]
        assert q("SELECT id, kind, alert_key, recipients FROM sw_risk_alert_log") == \
            [{"id": "s1", "kind": "kev", "alert_key": "CVE-1", "recipients": 3}]
        assert q("SELECT id, entity_id, days_before FROM alm_renewal_alerts") == \
            [{"id": "l1", "entity_id": "ct1", "days_before": 31}]
        assert q("SELECT id, occurrences, status FROM sd_monitoring_alerts") == \
            [{"id": "m1", "occurrences": 4, "status": "firing"}]
        assert q("SELECT id, alert_date FROM imputation_alerts") == [{"id": "i1", "alert_date": "2026-11-29"}]


def test_252_filas_sin_empresa_se_quedan_y_su_tabla_no_se_borra(tmp_path):
    motor = _base_252(tmp_path)
    with motor.begin() as c:
        c.execute(sa.text("INSERT INTO sd_monitoring_alerts VALUES ('m2', NULL, 'x', 'fp2', 'firing', NULL, 'Sin "
                          "empresa', NULL, NULL, NULL, 1, NULL, NULL, NULL)"))
    _correr(motor, "252_bandeja_comun_de_avisos", "upgrade")
    with motor.connect() as c:
        assert "sd_monitoring_alerts" in sa.inspect(c).get_table_names()
        assert [r[0] for r in c.execute(sa.text("SELECT id FROM sd_monitoring_alerts"))] == ["m2"]
        assert c.execute(sa.text("SELECT canal FROM notifications WHERE id = 'm1'")).scalar() == "alerta_monitorizacion"
