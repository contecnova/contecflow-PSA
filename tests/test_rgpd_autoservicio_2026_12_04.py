"""Autoservicio RGPD (04-12-2026): la persona pide sus derechos sobre sí misma y ve SUS solicitudes.

Docs: README §15.3 «Autoservicio del interesado», docs/BPM.md (proceso de solicitudes RGPD).
El registro único es `gdpr_requests`; la tramitación sigue siendo del administrador.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models.cab import GDPRRequest, GDPRRequestStatus, GDPRRequestType
from tests.conftest import auth

CLAVE = "Clave-del-portal-autoservicio-1"
OTRA_EMPRESA = "org-rgpd-autoservicio"


def _usuario(db, username):
    from app.models.user import User
    return db.query(User).filter(User.username == username).first()


def _pedir(client, token, tipo="access", notas=None):
    return client.post("/api/v1/mis-datos-rgpd/solicitudes", headers=auth(token),
                       json={"request_type": tipo, "notes": notas})


# ── Personas de la aplicación ─────────────────────────────────────────────────

def test_pido_sobre_mi_mismo_y_queda_pendiente_con_plazo(client, db, dev_token):
    r = _pedir(client, dev_token, "access")
    assert r.status_code == 200, r.text
    fila = db.query(GDPRRequest).filter(GDPRRequest.id == r.json()["data"]["id"]).one()
    yo = _usuario(db, "dev_test")
    assert fila.subject_user_id == yo.id and fila.requestor_id == yo.id
    assert fila.status == GDPRRequestStatus.pending and fila.deadline is not None
    mias = client.get("/api/v1/mis-datos-rgpd/solicitudes", headers=auth(dev_token)).json()["data"]
    assert [s["status"] for s in mias] == ["pending"] and mias[0]["request_type"] == "access"


def test_el_sujeto_sale_de_la_sesion_no_del_cuerpo(client, db, dev_token, pm_token):
    otro = _usuario(db, "pm_test")
    r = client.post("/api/v1/mis-datos-rgpd/solicitudes", headers=auth(dev_token),
                    json={"request_type": "erasure", "subject_user_id": otro.id, "subject_email": "x@y.com"})
    assert r.status_code == 200, r.text
    fila = db.query(GDPRRequest).filter(GDPRRequest.id == r.json()["data"]["id"]).one()
    assert fila.subject_user_id == _usuario(db, "dev_test").id
    assert client.get("/api/v1/mis-datos-rgpd/solicitudes", headers=auth(pm_token)).json()["data"] == []


def test_no_veo_ni_descargo_las_solicitudes_de_otro(client, db, dev_token, pm_token):
    r = _pedir(client, dev_token, "portability")
    assert r.status_code == 200, r.text
    id_ajeno = r.json()["data"]["id"]
    assert client.get("/api/v1/mis-datos-rgpd/solicitudes", headers=auth(pm_token)).json()["data"] == []
    assert client.get(f"/api/v1/mis-datos-rgpd/solicitudes/{id_ajeno}/copia", headers=auth(pm_token)).status_code == 404


def test_rectificacion_exige_decir_que_se_corrige(client, dev_token):
    r = _pedir(client, dev_token, "rectification", "  ")
    assert r.status_code == 422 and r.json().get("code") == "rgpd_rectificacion_sin_texto"
    assert _pedir(client, dev_token, "rectification", "Mi apellido está mal escrito").status_code == 200


def test_no_se_duplica_una_solicitud_abierta_del_mismo_tipo(client, dev_token):
    assert _pedir(client, dev_token, "access").status_code == 200
    r = _pedir(client, dev_token, "access")
    assert r.status_code == 409 and r.json().get("code") == "rgpd_solicitud_abierta"
    assert _pedir(client, dev_token, "portability").status_code == 200


def test_un_tipo_que_no_existe_se_rechaza(client, dev_token):
    r = _pedir(client, dev_token, "inventado")
    assert r.status_code == 422 and r.json().get("code") == "rgpd_tipo_no_soportado"


def test_la_copia_completada_se_descarga_y_queda_auditada(client, db, dev_token):
    from app.models.enterprise import AuditLog
    from app.services.cab_service.gdpr import _guardar_copia
    id_ = _pedir(client, dev_token, "access").json()["data"]["id"]
    assert client.get(f"/api/v1/mis-datos-rgpd/solicitudes/{id_}/copia", headers=auth(dev_token)).status_code == 404  # aún pendiente
    fila = db.query(GDPRRequest).filter(GDPRRequest.id == id_).one()
    fila.status, fila.completed_at = GDPRRequestStatus.completed, datetime.now(timezone.utc)
    _guardar_copia(fila, {"profile": {"nombre": "Dev"}})
    db.commit()
    lista = client.get("/api/v1/mis-datos-rgpd/solicitudes", headers=auth(dev_token)).json()["data"]
    assert lista[0]["has_export"] is True
    r = client.get(f"/api/v1/mis-datos-rgpd/solicitudes/{id_}/copia", headers=auth(dev_token))
    assert r.status_code == 200 and r.json()["profile"]["nombre"] == "Dev"
    assert db.query(AuditLog).filter(AuditLog.action == "EXPORT", AuditLog.resource_id == id_).count() == 1


def test_la_alta_queda_en_la_auditoria_comun(client, db, dev_token):
    from app.models.enterprise import AuditLog
    id_ = _pedir(client, dev_token, "restriction").json()["data"]["id"] if hasattr(GDPRRequestType, "restriction") \
        else _pedir(client, dev_token, "erasure").json()["data"]["id"]
    assert db.query(GDPRRequest).filter(GDPRRequest.id == id_).count() == 1
    assert db.query(AuditLog).filter(AuditLog.action == "GDPR_REQUEST").count() >= 1


def test_sin_sesion_no_hay_acceso(client):
    assert client.get("/api/v1/mis-datos-rgpd/solicitudes").status_code in (401, 403)
    assert client.get("/api/v1/portal/mis-datos-rgpd/solicitudes").status_code in (401, 403)


# ── Portal de clientes (por correo) y multitenant ─────────────────────────────

@pytest.fixture()
def dos_contactos(db):
    """El mismo correo en la empresa de pruebas («1») y en otra: cada uno con su cuenta del portal."""
    from app.models.client_portal import ClientUser
    from app.models.mfa import Organization
    from app.services.client_portal_service import hash_password
    db.add(Organization(id=OTRA_EMPRESA, name="Otra SA RGPD", slug="otra-sa-rgpd", is_active=True))
    db.flush()
    correo = f"interesado-{uuid.uuid4().hex[:6]}@portal.com"
    a = ClientUser(full_name="Ana Uno", email=correo, organization_id="1", is_active=True, hashed_password=hash_password(CLAVE))
    b = ClientUser(full_name="Ana Dos", email=correo.upper(), organization_id=OTRA_EMPRESA, is_active=True, hashed_password=hash_password(CLAVE))
    db.add_all([a, b])
    db.commit()
    return correo, a, b


def _entrar(correo, empresa):
    """Cliente HTTP propio (cookies aparte) con la sesión del portal en esa empresa."""
    http = TestClient(app)
    r = http.post("/api/v1/portal/auth/login", json={"email": correo, "password": CLAVE, "organization_id": empresa})
    assert r.status_code == 200, r.text
    token = r.cookies.get("portal_access_token")
    assert token
    return http, {"Authorization": f"Bearer {token}"}


def test_el_contacto_del_portal_pide_por_su_correo(db, dos_contactos):
    correo, a, _ = dos_contactos
    http, cab = _entrar(correo, "1")
    r = http.post("/api/v1/portal/mis-datos-rgpd/solicitudes", headers=cab, json={"request_type": "erasure"})
    assert r.status_code == 200, r.text
    fila = db.query(GDPRRequest).filter(GDPRRequest.id == r.json()["data"]["id"]).one()
    assert fila.subject_email == correo and fila.subject_user_id is None and fila.requestor_id is None
    assert fila.organization_id == "1" and fila.status == GDPRRequestStatus.pending and fila.deadline is not None
    lista = http.get("/api/v1/portal/mis-datos-rgpd/solicitudes", headers=cab).json()["data"]
    assert [(s["request_type"], s["status"]) for s in lista] == [("erasure", "pending")]


def test_el_sujeto_del_portal_sale_de_la_sesion_no_del_cuerpo(db, dos_contactos):
    correo, _, _ = dos_contactos
    http, cab = _entrar(correo, "1")
    r = http.post("/api/v1/portal/mis-datos-rgpd/solicitudes", headers=cab,
                  json={"request_type": "access", "subject_email": "otra@persona.com", "subject_user_id": "x"})
    assert r.status_code == 200, r.text
    assert db.query(GDPRRequest).filter(GDPRRequest.id == r.json()["data"]["id"]).one().subject_email == correo


def test_multitenant_el_mismo_correo_en_otra_empresa_no_ve_mis_solicitudes(db, dos_contactos):
    correo, _, _ = dos_contactos
    http1, cab1 = _entrar(correo, "1")
    http2, cab2 = _entrar(correo, OTRA_EMPRESA)
    id1 = http1.post("/api/v1/portal/mis-datos-rgpd/solicitudes", headers=cab1, json={"request_type": "portability"}).json()["data"]["id"]
    assert http2.get("/api/v1/portal/mis-datos-rgpd/solicitudes", headers=cab2).json()["data"] == []
    assert http2.get(f"/api/v1/portal/mis-datos-rgpd/solicitudes/{id1}/copia", headers=cab2).status_code == 404
    # y cada empresa guarda la suya, sin cruzarse
    http2.post("/api/v1/portal/mis-datos-rgpd/solicitudes", headers=cab2, json={"request_type": "portability"})
    assert {f.organization_id for f in db.query(GDPRRequest).filter(GDPRRequest.request_type == GDPRRequestType.portability,
                                                                    GDPRRequest.subject_email.ilike(correo)).all()} == {"1", OTRA_EMPRESA}


def test_una_persona_de_la_aplicacion_no_ve_las_del_portal_ni_al_reves(client, db, dev_token, dos_contactos):
    correo, _, _ = dos_contactos
    http, cab = _entrar(correo, "1")
    http.post("/api/v1/portal/mis-datos-rgpd/solicitudes", headers=cab, json={"request_type": "access"})
    assert client.get("/api/v1/mis-datos-rgpd/solicitudes", headers=auth(dev_token)).json()["data"] == []
    _pedir(client, dev_token, "portability")
    tipos = [s["request_type"] for s in http.get("/api/v1/portal/mis-datos-rgpd/solicitudes", headers=cab).json()["data"]]
    assert tipos == ["access"]


def test_el_contacto_descarga_su_copia_completada(db, dos_contactos):
    from app.services.cab_service.gdpr import _guardar_copia
    correo, _, _ = dos_contactos
    http, cab = _entrar(correo, "1")
    id_ = http.post("/api/v1/portal/mis-datos-rgpd/solicitudes", headers=cab, json={"request_type": "access"}).json()["data"]["id"]
    fila = db.query(GDPRRequest).filter(GDPRRequest.id == id_).one()
    fila.status, fila.completed_at = GDPRRequestStatus.completed, datetime.now(timezone.utc)
    _guardar_copia(fila, {"contactos": [correo]})
    db.commit()
    r = http.get(f"/api/v1/portal/mis-datos-rgpd/solicitudes/{id_}/copia", headers=cab)
    assert r.status_code == 200 and r.json()["contactos"] == [correo]
