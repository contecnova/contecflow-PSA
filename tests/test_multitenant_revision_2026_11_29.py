"""Revisión multitenant de punta a punta (29-11-2026): dos empresas, A no ve ni toca lo de B.

Docs: docs/seguridad/multitenant.md (tabla de hallazgos). Cada bloque es un hallazgo
medido en el código y su arreglo:

- escrituras fuera de la empresa (fila nueva con la empresa de otro, fila movida) y
  cambios en filas GLOBALES de los catálogos desde una empresa (`app/db/session.py`);
- UPDATE/DELETE masivos que alcanzaban las filas globales;
- filas nuevas de catálogo/ajuste sin empresa que quedaban globales (sellado);
- `app_settings` como almacén por empresa (`settings_service.por_empresa`);
- claves de almacenamiento: path traversal y choques entre empresas (`s3_service`);
- `/ws/notifications/stats` y el token de WebSocket;
- bot de Teams/Slack sin vínculo con varias empresas;
- correo entrante con una dirección declarada por dos empresas;
- buzón del Service Desk sin respaldo global;
- portal: notas internas en los hilos antiguos, lista sin proyectos, aprobar sin permiso;
- tarea de conector sin empresa.
"""
from __future__ import annotations

import types

import pytest
from sqlalchemy import update

from app.core.errores import ErrorDeDominio
from app.db.session import TenantIsolationError, con_empresa, contexto_de_sistema
from app.models.mfa import Organization
from app.models.settings import AppSetting, Department, IntegrationCredential
from tests.conftest import TestSession, auth, fila_global

A, B = "org-a-2911", "org-b-2911"


@pytest.fixture
def dos_empresas(db):
    for org in (A, B):
        if db.get(Organization, org) is None:
            db.add(Organization(id=org, name=org, slug=org, is_active=True))
    db.commit()
    s = TestSession()
    try:
        yield s
    finally:
        s.rollback()
        s.close()


def _ajuste(s, clave):
    with contexto_de_sistema(s, "test"):
        return sorted((f.organization_id or "", f.value) for f in s.query(AppSetting).filter(AppSetting.key == clave))


# ── Escrituras fuera de la empresa ───────────────────────────────────────────

def test_EL_HALLAZGO_una_empresa_no_crea_filas_con_la_empresa_de_otra(dos_empresas):
    s = dos_empresas
    with con_empresa(s, A):
        s.add(Department(name="dep-colado", organization_id=B))
        with pytest.raises(TenantIsolationError):
            s.flush()


def test_una_empresa_no_mueve_sus_filas_a_otra(db, dos_empresas):
    db.add(Department(name="dep-de-a", organization_id=A))
    db.commit()
    s = dos_empresas
    with con_empresa(s, A):
        dep = s.query(Department).filter(Department.name == "dep-de-a").one()
        dep.organization_id = B
        with pytest.raises(TenantIsolationError):
            s.flush()


def test_escribir_en_otra_empresa_se_dice_con_con_empresa(dos_empresas):
    s = dos_empresas
    with con_empresa(s, B):
        s.add(Department(name="dep-de-b", organization_id=B))
        s.commit()
    with contexto_de_sistema(s, "test"):
        assert s.query(Department).filter(Department.name == "dep-de-b").one().organization_id == B


def test_los_usuarios_si_se_reparten_entre_empresas(dos_empresas):
    """Excepción escrita (`ESCRITURA_ENTRE_EMPRESAS_PERMITIDA`): el admin con pertenencia en varias."""
    from app.models.user import User, UserRole, UserStatus
    s = dos_empresas
    with con_empresa(s, A):
        s.add(User(id="u-2911", username="u2911", email="u2911@example.com", full_name="U 2911",
                   role=UserRole.employee, status=UserStatus.active, is_active=True, organization_id=B,
                   hashed_password="x", weekly_capacity_hours=40.0, currency="EUR"))
        s.commit()


# ── Filas globales de los catálogos ──────────────────────────────────────────

def _global(db, clave="x.global.2911", valor="fabrica"):
    with fila_global(db):
        db.add(AppSetting(key=clave, value=valor))
        db.commit()
    return clave


def test_EL_HALLAZGO_una_empresa_no_cambia_una_fila_global(db, dos_empresas):
    clave = _global(db)
    s = dos_empresas
    with con_empresa(s, A):
        fila = s.query(AppSetting).filter(AppSetting.key == clave).one()   # la ve (es global)
        fila.value = "pisado por A"
        with pytest.raises(ErrorDeDominio) as e:
            s.flush()
    assert e.value.status_code == 403 and e.value.code == "valor_sistema_no_editable"
    s.rollback()
    assert _ajuste(s, clave) == [("", "fabrica")]


def test_una_empresa_no_borra_una_fila_global(db, dos_empresas):
    clave = _global(db)
    s = dos_empresas
    with con_empresa(s, A):
        s.delete(s.query(AppSetting).filter(AppSetting.key == clave).one())
        with pytest.raises(ErrorDeDominio):
            s.flush()


@pytest.mark.parametrize("forma", ["query", "orm", "core"])
def test_EL_HALLAZGO_un_update_masivo_de_empresa_no_alcanza_las_globales(db, dos_empresas, forma):
    clave = _global(db)
    s = dos_empresas
    with con_empresa(s, A):
        s.add(AppSetting(key=clave, value="de A"))
        s.flush()
        if forma == "query":
            s.query(AppSetting).filter(AppSetting.key == clave).update({"value": "x"}, synchronize_session=False)
        elif forma == "orm":
            s.execute(update(AppSetting).where(AppSetting.key == clave).values(value="x"))
        else:
            s.execute(update(AppSetting.__table__).where(AppSetting.__table__.c.key == clave).values(value="x"))
        s.commit()
    assert _ajuste(s, clave) == [("", "fabrica"), (A, "x")]


def test_EL_HALLAZGO_una_fila_de_catalogo_creada_por_una_empresa_es_suya(dos_empresas):
    """Antes el sellado saltaba los modelos `_tenant_filter_include_global`: quedaba GLOBAL."""
    s = dos_empresas
    with con_empresa(s, A):
        s.add(AppSetting(key="x.creada.2911", value="1"))
        s.commit()
    assert _ajuste(s, "x.creada.2911") == [(A, "1")]
    with con_empresa(s, B):
        assert s.query(AppSetting).filter(AppSetting.key == "x.creada.2911").count() == 0


# ── app_settings como almacén por empresa ────────────────────────────────────

def test_guardar_ajuste_propio_no_toca_la_global_y_cada_empresa_lee_lo_suyo(db, dos_empresas):
    from app.services.settings_service.por_empresa import fila_de_ajuste_para_leer, guardar_ajuste_propio
    clave = _global(db, "x.almacen.2911", "g")
    s = dos_empresas
    with con_empresa(s, A):
        guardar_ajuste_propio(s, clave, "a")
        s.commit()
    assert _ajuste(s, clave) == [("", "g"), (A, "a")]
    with con_empresa(s, A):
        assert fila_de_ajuste_para_leer(s, clave).value == "a"
    with con_empresa(s, B):
        assert fila_de_ajuste_para_leer(s, clave).value == "g"


# (24-11-2026) Las plantillas por persona del constructor de entidades pasaron a informes del
# generador único (`report_definitions`, por empresa; migración 221).


# ── Ficheros ─────────────────────────────────────────────────────────────────

def test_EL_HALLAZGO_la_clave_no_sale_de_uploads_por_el_nombre_del_fichero():
    from app.services.s3_service import clave_de_documento
    clave = clave_de_documento("a./../../../../x", "pending", 1, A)
    assert clave.startswith(f"documents/{A}/pending/v1/") and clave.endswith(".bin") and ".." not in clave
    with pytest.raises(ValueError):
        clave_de_documento("f.pdf", "../otra", 1, A)
    with pytest.raises(ValueError):
        clave_de_documento("f.pdf", "doc", 1, "../org")


def test_el_almacen_local_escribe_dentro_y_con_la_empresa(tmp_path, monkeypatch):
    from app.services import s3_service
    monkeypatch.setattr(s3_service, "_LOCAL_UPLOAD_ROOT", tmp_path)
    almacen = s3_service.LocalFileStorage()
    clave, n = almacen.upload_file(b"%PDF-1.4", "a./../../../../x", "pending", 1, organization_id=A)
    ruta = (tmp_path / clave).resolve()
    assert ruta.is_relative_to(tmp_path.resolve()) and ruta.read_bytes() == b"%PDF-1.4" and n == 8
    assert f"/{A}/" in clave
    otra, _ = almacen.upload_file(b"%PDF-1.4", "b.pdf", "pending", 1, organization_id=B)
    assert otra != clave and f"/{B}/" in otra


# ── Tiempo real ──────────────────────────────────────────────────────────────

def test_EL_HALLAZGO_las_conexiones_de_la_plataforma_no_las_ve_una_empresa(client, admin_token):
    r = client.get("/api/v1/ws/notifications/stats", headers=auth(admin_token))
    assert r.status_code == 403


def test_el_superadmin_si_ve_las_conexiones(client, superadmin_token):
    r = client.get("/api/v1/ws/notifications/stats", headers=auth(superadmin_token))
    assert r.status_code == 200 and "total_connections" in r.json()


def test_el_token_del_websocket_lleva_la_empresa_activa(client, admin_token, db):
    from app.core.security import decode_token
    from app.models.user import User
    r = client.get("/api/v1/ws/token", headers=auth(admin_token))
    assert r.status_code == 200
    org = db.get(User, "admin-test-id").organization_id
    assert decode_token(r.json()["token"]).get("org") == (str(org) if org else None)


# ── Entradas sin usuario: bots, correo, buzón ────────────────────────────────

def test_EL_HALLAZGO_el_bot_de_teams_sin_vinculo_no_identifica_por_nombre_entre_empresas(db, seed_multitenant):
    from app.services.integrations import find_user_by_slack_name
    from app.services.vinculos_de_bot import usuario_de_teams
    # outsider (org-b-test) existe; sin vínculo y con dos empresas activas, nadie.
    # 29-11-2026 (multitenant §6.2): Teams ya no busca por nombre en ningún caso.
    assert usuario_de_teams(db, "TEN-X", "aad-de-nadie") is None
    assert find_user_by_slack_name(db, "outsider") is None


def test_con_una_sola_empresa_activa_teams_sigue_exigiendo_el_vinculo(db, seed_multitenant):
    # 29-11-2026 (multitenant §6.2): antes, con una sola empresa activa, el nombre
    # visible bastaba. Ahora ni así: sin vínculo no se identifica a nadie.
    from app.services.vinculos_de_bot import usuario_de_teams
    db.get(Organization, "org-a-test").is_active = False
    db.commit()
    assert usuario_de_teams(db, "TEN-X", "aad-de-outsider") is None


def test_EL_HALLAZGO_una_direccion_de_soporte_de_dos_empresas_no_es_de_ninguna(db, dos_empresas):
    from app.services.service_desk.inbound_mail import organizacion_por_direccion
    db.add(AppSetting(key="SD_INBOUND_ADDRESS", value="soporte@b.example", organization_id=B))
    db.commit()
    assert organizacion_por_direccion(db, ["Soporte@B.example"]) == B
    db.add(AppSetting(key="SD_INBOUND_ADDRESS", value="soporte@b.example", organization_id=A))
    db.commit()
    assert organizacion_por_direccion(db, ["soporte@b.example"]) is None


def test_EL_HALLAZGO_el_buzon_de_una_empresa_no_hereda_el_global(db, dos_empresas):
    from app.services.integration_credentials_service import get_credential, invalidate_cache
    with fila_global(db):
        db.add(IntegrationCredential(provider="sd_mailbox", key="host", value="imap.plataforma.example"))
        db.commit()
    db.add(IntegrationCredential(provider="sd_mailbox", key="protocol", value="imap", organization_id=A))
    db.commit()
    invalidate_cache()
    assert get_credential(db, "sd_mailbox", "protocol", org_id=A) == "imap"
    assert get_credential(db, "sd_mailbox", "host", org_id=A) is None
    assert get_credential(db, "sd_mailbox", "host", org_id=None) == "imap.plataforma.example"


def test_la_tarea_de_conector_sin_empresa_no_corre():
    from app.worker import sync_connector_data
    r = sync_connector_data("conector-x", None)
    assert r["ok"] is False and r["error"] == "sin_organizacion"


# ── Portal de clientes ───────────────────────────────────────────────────────

def _cliente(proyectos, **extra):
    return types.SimpleNamespace(id="cliente-2911", client_org_id=None, get_project_ids=lambda: list(proyectos),
                                 can_approve_deliverables=True, **extra)


def test_EL_HALLAZGO_el_cliente_no_ve_notas_internas_en_los_hilos_antiguos(db, seed_multitenant):
    from app.models.client_portal import ClientMessage
    from app.services.portal_conversation_service.hilos_antiguos import (
        _get_legacy_thread_for_client, _list_legacy_threads_for_client)
    raiz = ClientMessage(id="raiz-2911", project_id="project-a-test", organization_id="org-a-test",
                         thread_id="raiz-2911", subject="Hola", body="mensaje visible", sender_user_id="admin-test-id")
    db.add(raiz)
    db.flush()
    db.add_all([
        ClientMessage(project_id="project-a-test", organization_id="org-a-test", parent_id="raiz-2911",
                      thread_id="raiz-2911", body="NOTA INTERNA respuesta", is_internal=True, sender_user_id="admin-test-id"),
        ClientMessage(id="interna-2911", project_id="project-a-test", organization_id="org-a-test",
                      thread_id="interna-2911", subject="Interno", body="NOTA INTERNA raiz", is_internal=True,
                      sender_user_id="admin-test-id"),
    ])
    db.commit()
    cliente = _cliente(["project-a-test"])
    lista = _list_legacy_threads_for_client(cliente, db)
    assert "NOTA INTERNA" not in repr(lista) and len(lista) == 1
    assert lista[0]["id"] == "legacy:raiz-2911"
    _raiz, respuestas = _get_legacy_thread_for_client("legacy:raiz-2911", cliente, db)
    assert respuestas == []                     # la única respuesta era interna
    with pytest.raises(ValueError):             # la raíz interna no existe para el cliente
        _get_legacy_thread_for_client("legacy:interna-2911", cliente, db)


def test_aprobar_en_el_portal_exige_el_permiso_de_aprobar(db):
    from app.services.client_portal_service.peticiones import client_decide_fr
    from app.services.client_portal_service.uat import submit_uat_result
    sin_permiso = _cliente([], can_request_changes=True)
    sin_permiso.can_approve_deliverables = False
    pago = types.SimpleNamespace(approved=True, notes=None, result="passed", test_cases=None)
    for llamada in (lambda: client_decide_fr("fr-x", pago, sin_permiso, db),
                    lambda: submit_uat_result("uat-x", pago, sin_permiso, db)):
        with pytest.raises(ErrorDeDominio) as e:
            llamada()
        assert e.value.status_code == 403
