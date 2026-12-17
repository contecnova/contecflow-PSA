"""PENDIENTE 55 [A2]: el correo propio se cambia con enlace al buzón nuevo y sesión de la misma persona."""
from __future__ import annotations

import json

from app.services.seguridad_de_cuentas import cambio_de_correo
from tests.conftest import auth


def _enviados(monkeypatch):
    enviados = []
    monkeypatch.setattr(cambio_de_correo, "_enviar",
                        lambda db, user, para, clave, **p: enviados.append((para, clave, p)) or True)
    return enviados


def _token(enviados):
    (url,) = [p["url"] for _, clave, p in enviados if clave == "cambio_correo.confirmar"]
    return url.split("confirmar_correo=", 1)[1]


def test_flujo_completo_por_la_api(client, db, dev_token, monkeypatch):
    from app.models.enterprise import AuditLog
    from app.models.user import User
    enviados = _enviados(monkeypatch)
    r = client.patch("/api/v1/users/me", json={"email": "Nuevo@Ejemplo.com", "phone": "600"}, headers=auth(dev_token))
    assert r.status_code == 200, r.text
    assert r.json()["data"]["correo_pendiente"] == "nuevo@ejemplo.com"
    assert r.json()["data"]["email"] == "dev@contecflow.com" and r.json()["data"]["phone"] == "600"
    assert [(para, clave) for para, clave, _ in enviados] == [
        ("nuevo@ejemplo.com", "cambio_correo.confirmar"), ("dev@contecflow.com", "cambio_correo.aviso_antiguo")]
    token = _token(enviados)

    r = client.post("/api/v1/users/me/confirmar-correo", json={"token": token}, headers=auth(dev_token))
    assert r.status_code == 200, r.text
    db.expire_all()
    assert db.get(User, "dev-test-id").email == "nuevo@ejemplo.com"
    filas = db.query(AuditLog).filter(AuditLog.resource_id == "dev-test-id").all()
    assert any(json.loads(f.new_values or "{}").get("email") == "nuevo@ejemplo.com" for f in filas)
    assert any("cambio_de_correo_solicitado" in (f.metadata_ or "") for f in filas)
    # Un solo uso: la huella del correo anterior ya no casa.
    r = client.post("/api/v1/users/me/confirmar-correo", json={"token": token}, headers=auth(dev_token))
    assert r.status_code == 401


def test_el_enlace_de_otra_persona_no_vale(client, db, dev_token, pm_token, monkeypatch):
    enviados = _enviados(monkeypatch)
    client.patch("/api/v1/users/me", json={"email": "x@ejemplo.com"}, headers=auth(dev_token))
    r = client.post("/api/v1/users/me/confirmar-correo", json={"token": _token(enviados)}, headers=auth(pm_token))
    assert r.status_code == 401


def test_correo_ocupado_y_admin_tampoco_cambia_el_suyo_sin_enlace(client, db, admin_token, monkeypatch):
    _enviados(monkeypatch)
    r = client.patch("/api/v1/users/me", json={"email": "pm@contecflow.com"}, headers=auth(admin_token))
    assert r.status_code == 400
    r = client.patch("/api/v1/users/admin-test-id", json={"email": "otro@ejemplo.com"}, headers=auth(admin_token))
    assert r.status_code == 403 and "correo_propio_por_enlace" in r.text
    # El de otra persona, sí (auditado).
    r = client.patch("/api/v1/users/pm-test-id", json={"email": "pm2@ejemplo.com"}, headers=auth(admin_token))
    assert r.status_code == 200, r.text


def test_correo_de_otra_empresa_da_400_y_no_500(client, db, dev_token, monkeypatch):
    """La comprobación previa solo ve la empresa propia; la unicidad es de toda la plataforma."""
    from app.models.user import User
    enviados = _enviados(monkeypatch)
    monkeypatch.setattr(cambio_de_correo, "_exigir_libre", lambda *a: None)
    client.patch("/api/v1/users/me", json={"email": "pm@contecflow.com"}, headers=auth(dev_token))
    r = client.post("/api/v1/users/me/confirmar-correo", json={"token": _token(enviados)}, headers=auth(dev_token))
    assert r.status_code == 400 and "email_ya_registrado" in r.text
    db.expire_all()
    assert db.get(User, "dev-test-id").email == "dev@contecflow.com"
