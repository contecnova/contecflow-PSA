"""Superadmin con «empresa elegida» y registro agregado de sus lecturas (30-11-2026).

Docs: docs/seguridad/multitenant.md §5.1 (decisiones B2 y A3) y §7. Escritos en la
ronda; se ejecutan en la prueba general.
"""
import json
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from tests.conftest import auth

ORG_B = "org-b-superadmin"


@pytest.fixture(autouse=True)
def _sesion_aparte_en_la_base_de_los_tests(monkeypatch):
    """El cierre del acceso caducado y el registro de acciones del superadmin se confirman en una sesión
    aparte (`SessionLocal()`, para que queden aunque la petición falle); en los tests, sobre la base de
    los tests (como tests/test_pipeline_canceladas_2026_11_23.py)."""
    from tests.conftest import TestSession
    monkeypatch.setattr("app.db.session.SessionLocal", TestSession)


def _codigo(res):
    try:
        return res.json().get("code")
    except Exception:
        return None


@pytest.fixture
def dos_empresas(db):
    """La empresa de test «1» y otra, cada una con un proyecto."""
    from app.models.mfa import Organization
    from app.models.project import Project, ProjectStatus, ProjectType
    db.add(Organization(id=ORG_B, name="Empresa B", slug="empresa-b", is_active=True))
    db.flush()
    db.add_all([
        Project(id="prj-sa-1", organization_id="1", code="PRJ-SA1", name="Proyecto de la 1",
                project_type=ProjectType.consulting, status=ProjectStatus.active, created_by="admin-test-id"),
        Project(id="prj-sa-b", organization_id=ORG_B, code="PRJ-SAB", name="Proyecto de la B",
                project_type=ProjectType.consulting, status=ProjectStatus.active, created_by="admin-test-id"),
    ])
    db.commit()
    return ORG_B


def _accesos(db):
    from app.models.acceso_de_superadmin import AccesoDeSuperadmin
    db.expire_all()
    return db.query(AccesoDeSuperadmin).order_by(AccesoDeSuperadmin.created_at).all()


def _auditoria(db, accion, org="__cualquiera__"):
    from app.models.enterprise import AuditLog
    db.expire_all()
    q = db.query(AuditLog).filter(AuditLog.action == accion)
    if org != "__cualquiera__":
        q = q.filter(AuditLog.organization_id.is_(None) if org is None else AuditLog.organization_id == org)
    return q.all()


# ── B2: empresa elegida ─────────────────────────────────────────────────────

def test_sin_empresa_el_superadmin_no_ve_ni_toca_datos_de_empresa(client, dos_empresas, superadmin_sin_empresa_token):
    h = auth(superadmin_sin_empresa_token)
    leer = client.get("/api/v1/projects/prj-sa-1", headers=h)
    assert leer.status_code == 409 and _codigo(leer) == "empresa_requerida"
    escribir = client.post("/api/v1/projects", headers=h, json={"name": "x", "code": "X-1"})
    assert escribir.status_code == 409 and _codigo(escribir) == "empresa_requerida"


def test_las_rutas_de_plataforma_siguen_globales_sin_empresa(client, dos_empresas, superadmin_sin_empresa_token):
    h = auth(superadmin_sin_empresa_token)
    assert client.get("/api/v1/auth/me", headers=h).status_code == 200
    empresas = client.get("/api/v1/organizations", headers=h)
    assert empresas.status_code == 200, empresas.text
    assert {"1", ORG_B} <= {o["id"] for o in empresas.json()["items"]}
    estado = client.get("/api/v1/plataforma/acceso-empresa", headers=h).json()["data"]
    assert estado["acceso"] is None and estado["con_sesion"] is True
    elegibles = client.get("/api/v1/plataforma/acceso-empresa/empresas", headers=h).json()["data"]
    assert {"1", ORG_B} <= {e["id"] for e in elegibles}
    assert client.get("/api/v1/ws/notifications/stats", headers=h).status_code == 200


def test_la_lista_de_rutas_de_plataforma_es_cerrada():
    from app.services.acceso_de_superadmin import RUTAS_DE_PLATAFORMA, es_ruta_de_plataforma
    assert [p for p, _ in RUTAS_DE_PLATAFORMA] == ["/auth", "/plataforma", "/organizations", "/ws/notifications/stats"]
    assert all(len(motivo) > 40 for _, motivo in RUTAS_DE_PLATAFORMA)
    assert es_ruta_de_plataforma("/api/v1/organizations/1/impersonate")
    assert es_ruta_de_plataforma("/api/v1/auth/me")
    assert not es_ruta_de_plataforma("/api/v1/organizationsx")
    assert not es_ruta_de_plataforma("/api/v1/projects")
    assert not es_ruta_de_plataforma("/api/v1/ws/token")
    assert not es_ruta_de_plataforma("/otra/api/v1/auth/me")


def test_con_empresa_elegida_ve_solo_esa(client, dos_empresas, superadmin_token):
    h = auth(superadmin_token)   # la fixture entra en la empresa «1»
    assert client.get("/api/v1/projects/prj-sa-1", headers=h).status_code == 200
    assert client.get("/api/v1/projects/prj-sa-b", headers=h).status_code == 404


def test_elegir_pide_motivo(client, db, dos_empresas, superadmin_sin_empresa_token):
    h = auth(superadmin_sin_empresa_token)
    sin = client.post("/api/v1/plataforma/acceso-empresa", headers=h, json={"organization_id": ORG_B, "motivo": ""})
    assert sin.status_code == 422
    from app.core.errores import ErrorDeDominio
    from app.models.user import User
    from app.services.acceso_de_superadmin import elegir
    sa = db.get(User, "superadmin-test-id")
    with pytest.raises(ErrorDeDominio) as e:
        elegir(db, sa, "sid-x", ORG_B, "   ")
    assert e.value.code == "motivo_obligatorio"
    with pytest.raises(ErrorDeDominio) as e:
        elegir(db, sa, None, ORG_B, "soporte ticket 42")
    assert e.value.code == "acceso_superadmin_sin_sesion"


def test_solo_el_superadmin_elige(client, admin_token):
    res = client.post("/api/v1/plataforma/acceso-empresa", headers=auth(admin_token),
                      json={"organization_id": "1", "motivo": "no soy superadmin"})
    assert res.status_code == 403


def test_la_eleccion_queda_auditada_en_la_empresa_y_en_la_plataforma(db, dos_empresas, superadmin_token):
    from app.services.acceso_de_superadmin import AUDIT_ELEGIDA
    en_empresa = _auditoria(db, AUDIT_ELEGIDA, "1")
    en_plataforma = _auditoria(db, AUDIT_ELEGIDA, None)
    assert len(en_empresa) == 1 and len(en_plataforma) == 1
    meta = json.loads(en_empresa[0].metadata_)
    assert meta["motivo"] == "pruebas: empresa de test" and meta["minutos"] >= 5
    assert en_empresa[0].user_id == "superadmin-test-id"


def test_la_duracion_respeta_el_tope(db, dos_empresas, superadmin_token):
    from app.services.acceso_de_superadmin import minutos_permitidos
    from app.services.settings_service import set_runtime_value
    set_runtime_value(db, "tenants", "SUPERADMIN_ACCESS_MAX_MINUTES", 30, None)
    assert minutos_permitidos(db, 600) == 30
    assert minutos_permitidos(db, 1) == 5


def test_al_caducar_vuelve_a_pedir_empresa_y_queda_auditado(client, db, dos_empresas, superadmin_token):
    h = auth(superadmin_token)
    acceso = _accesos(db)[-1]
    acceso.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
    db.commit()
    res = client.get("/api/v1/projects/prj-sa-1", headers=h)
    assert res.status_code == 409 and _codigo(res) == "empresa_requerida"
    cerrado = _accesos(db)[-1]
    assert cerrado.closed_at is not None and cerrado.cierre == "caducado"
    from app.services.acceso_de_superadmin import AUDIT_CADUCADA
    assert _auditoria(db, AUDIT_CADUCADA, "1") and _auditoria(db, AUDIT_CADUCADA, None)


def test_cambiar_de_empresa_aisla_la_anterior(client, db, dos_empresas, superadmin_token):
    h = auth(superadmin_token)
    res = client.post("/api/v1/plataforma/acceso-empresa", headers=h,
                      json={"organization_id": ORG_B, "motivo": "incidencia 77 de la empresa B"})
    assert res.status_code == 200, res.text
    assert res.json()["data"]["acceso"]["organization_id"] == ORG_B
    assert client.get("/api/v1/projects/prj-sa-b", headers=h).status_code == 200
    assert client.get("/api/v1/projects/prj-sa-1", headers=h).status_code == 404
    anteriores = [a for a in _accesos(db) if a.organization_id == "1"]
    assert anteriores and all(a.closed_at is not None and a.cierre == "cambio" for a in anteriores)


def test_salir_cierra_la_empresa(client, db, dos_empresas, superadmin_token):
    h = auth(superadmin_token)
    assert client.delete("/api/v1/plataforma/acceso-empresa", headers=h).json()["data"]["acceso"] is None
    assert client.get("/api/v1/projects/prj-sa-1", headers=h).status_code == 409
    assert _accesos(db)[-1].cierre == "salida"


def test_lo_que_crea_con_empresa_queda_en_esa_empresa(db, dos_empresas, superadmin_token):
    """Sellado y guarda de escrituras: la sesión es la de la empresa elegida."""
    from app.db.contexto_de_tenant import EMPRESA, estado
    from app.models.user import User
    from app.services.acceso_de_superadmin import aplicar_a_la_peticion
    sa = db.get(User, "superadmin-test-id")
    acceso = _accesos(db)[-1]
    sesion = SimpleNamespace(info={})

    class _Db:   # lo justo para aplicar_a_la_peticion sin pasar por HTTP
        info = sesion.info

        def __getattr__(self, nombre):
            return getattr(db, nombre)
    peticion = SimpleNamespace(method="POST", url=SimpleNamespace(path="/api/v1/projects"), state=SimpleNamespace())
    org = aplicar_a_la_peticion(_Db(), sa, peticion, acceso.session_key)
    assert org == "1" and estado(sesion.info) == EMPRESA and sesion.info["organization_id"] == "1"
    assert sa.organization_id == "1" and peticion.state.superadmin_empresa == "1"


# ── A3: registro agregado de lecturas ───────────────────────────────────────

def _contadores(db):
    from app.models.acceso_de_superadmin import LecturaDeSuperadmin
    db.expire_all()
    return db.query(LecturaDeSuperadmin).all()


def test_las_lecturas_se_agregan_en_un_contador_por_franja(client, db, dos_empresas, superadmin_token):
    h = auth(superadmin_token)
    for _ in range(3):
        client.get("/api/v1/projects/prj-sa-1", headers=h)
    filas = [f for f in _contadores(db) if f.grupo == "projects"]
    assert len(filas) == 1 and filas[0].recuento == 3 and filas[0].organization_id == "1"
    assert filas[0].user_id == "superadmin-test-id"
    # Nada en la cadena todavía: la franja sigue abierta.
    assert not _auditoria(db, "SUPERADMIN_READ", "1")


def test_al_cerrar_la_franja_se_vuelca_una_entrada_con_el_recuento(client, db, dos_empresas, superadmin_token):
    from app.db.contexto_de_tenant import con_empresa
    from app.services.lecturas_de_superadmin import volcar
    h = auth(superadmin_token)
    for _ in range(4):
        client.get("/api/v1/projects/prj-sa-1", headers=h)
    despues = datetime.now(timezone.utc) + timedelta(days=1)
    with con_empresa(db, "1"):
        assert volcar(db, "1", ahora=despues) >= 1
        db.commit()
        assert volcar(db, "1", ahora=despues) == 0   # dos volcados no duplican
        db.commit()
    entradas = [e for e in _auditoria(db, "SUPERADMIN_READ", "1") if e.resource_name == "projects"]
    assert len(entradas) == 1
    meta = json.loads(entradas[0].metadata_)
    assert meta["recuento"] == 4 and meta["grupo"] == "projects" and meta["franja_minutos"] == 60
    assert entradas[0].user_id == "superadmin-test-id"
    assert not [f for f in _contadores(db) if f.grupo == "projects"]


def test_las_escrituras_y_las_rutas_excluidas_o_de_plataforma_no_cuentan(db, dos_empresas, superadmin_token):
    from app.models.user import User
    from app.services.lecturas_de_superadmin import anotar
    sa = db.get(User, "superadmin-test-id")

    def pet(metodo, ruta):
        return SimpleNamespace(method=metodo, url=SimpleNamespace(path=ruta))
    assert anotar(db, sa, pet("POST", "/api/v1/projects"), "1") is False
    assert anotar(db, sa, pet("GET", "/api/v1/notifications/unread"), "1") is False
    assert anotar(db, sa, pet("GET", "/api/v1/ws/token"), "1") is False
    assert anotar(db, sa, pet("GET", "/api/v1/organizations"), "1") is False
    assert anotar(db, sa, pet("GET", "/api/v1/tasks"), "1") is True


def test_las_exclusiones_y_la_franja_se_configuran(db, dos_empresas, superadmin_token):
    from app.models.user import User
    from app.services.lecturas_de_superadmin import anotar, franja_minutos
    from app.services.settings_service import set_runtime_value
    sa = db.get(User, "superadmin-test-id")
    set_runtime_value(db, "tenants", "SUPERADMIN_READS_EXCLUDED_PREFIXES", "/tasks, /risks", None)
    set_runtime_value(db, "tenants", "SUPERADMIN_READS_WINDOW_MINUTES", 15, None)
    peticion = SimpleNamespace(method="GET", url=SimpleNamespace(path="/api/v1/tasks/abc"))
    assert anotar(db, sa, peticion, "1") is False
    assert franja_minutos(db) == 15
    # Con la exclusión cambiada, /notifications vuelve a contar (ya no está en la lista).
    assert anotar(db, sa, SimpleNamespace(method="GET", url=SimpleNamespace(path="/api/v1/notifications")), "1")


def test_validacion_de_los_ajustes():
    from app.core.codigos_de_error import ErrorConCodigo
    from app.services.lecturas_de_superadmin import validar_ajuste
    assert validar_ajuste("SUPERADMIN_READS_WINDOW_MINUTES", "30") == "30"
    assert validar_ajuste("SUPERADMIN_READS_EXCLUDED_PREFIXES", " /ws , /x ") == "/ws,/x"
    for clave, valor in (("SUPERADMIN_READS_WINDOW_MINUTES", "7"), ("SUPERADMIN_READS_EXCLUDED_PREFIXES", "ws"),
                         ("SUPERADMIN_READS_GROUP_DEPTH", "9"), ("SUPERADMIN_ACCESS_MAX_MINUTES", "2")):
        with pytest.raises(ErrorConCodigo):
            validar_ajuste(clave, valor)


def test_grupo_y_franja():
    from app.services.lecturas_de_superadmin import grupo_de, inicio_de_franja
    assert grupo_de("/api/v1/projects/0b6a1c9e-1111-4222-8333-944445555666/tasks") == "projects"
    assert grupo_de("/api/v1/projects/0b6a1c9e-1111-4222-8333-944445555666/tasks", 2) == "projects/tasks"
    assert grupo_de("/api/v1/sd/tickets/123", 2) == "sd/tickets"
    t = datetime(2026, 11, 30, 10, 37, 12, tzinfo=timezone.utc)
    assert inicio_de_franja(t, 15) == datetime(2026, 11, 30, 10, 30, tzinfo=timezone.utc)
    assert inicio_de_franja(t, 60) == datetime(2026, 11, 30, 10, 0, tzinfo=timezone.utc)
    assert inicio_de_franja(t, 1440) == datetime(2026, 11, 30, 0, 0, tzinfo=timezone.utc)


# ── GRC ─────────────────────────────────────────────────────────────────────

def test_el_informe_de_cumplimiento_mide_el_acceso_privilegiado(db, dos_empresas, superadmin_token):
    from app.services import informe_de_cumplimiento as informe
    control = next(c for c in informe.generar(db, "1")["controls"] if c["id"] == "platform_privileged_access")
    assert control["measured"]["accesses_30d"] >= 1 and control["measured"]["without_reason"] == 0
    assert control["status"] == "pass"


def test_la_tarea_periodica_cierra_caducados_y_purga(db, dos_empresas, superadmin_token):
    from app.db.contexto_de_tenant import con_empresa
    from app.services.lecturas_de_superadmin import tarea_por_empresa
    acceso = _accesos(db)[-1]
    acceso.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
    db.commit()
    with con_empresa(db, "1"):
        r = tarea_por_empresa(db, "1")
        db.commit()
    assert r["caducados"] == 1
    assert _accesos(db)[-1].cierre == "caducado"


def test_el_proceso_bpm_esta_en_el_catalogo():
    from app.services.bpmn_process_service import PROCESS_CATALOGUE
    proceso = next(p for p in PROCESS_CATALOGUE if p["key"] == "superadmin_company_access")
    assert proceso["category"] == "admin" and len(proceso["steps"]) == 7


def test_la_tarea_esta_programada():
    from app.worker import celery_app
    tareas = {v["task"] for v in celery_app.conf.beat_schedule.values()}
    assert "app.worker.volcar_lecturas_de_superadmin" in tareas


def test_el_motor_analitico_no_consulta_otra_empresa_que_la_elegida():
    """30-11-2026: `_org` del motor ya no acepta un `org_id` distinto de la empresa en sesión."""
    import inspect
    from app.api.v1.endpoints import analitica

    fuente = inspect.getsource(analitica._org)
    assert "org_id != current_user.organization_id" in fuente
    assert "is_superadmin" not in fuente
