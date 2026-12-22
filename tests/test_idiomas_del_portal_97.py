"""PENDIENTE 97 (21-12-2026, docs/DECISIONES.md §14): idiomas del portal de clientes por empresa.

Cada empresa elige cuáles de los 8 idiomas del portal ofrece (al menos uno) y el de por defecto (uno de los
activos). Los de operador (es/en/zh) no se tocan. Sin migración: dos ajustes por empresa del grupo
`portal_idiomas` (`app/services/idiomas_del_portal.py`).
"""
from __future__ import annotations

from tests.conftest import auth, organizaciones

URL = "/api/v1/settings/portal-languages"


def _guardar(client, token, activos, defecto):
    return client.put(URL, headers=auth(token), json={"idiomas_activos": activos, "idioma_por_defecto": defecto})


def _contacto(db, idioma=None, org="1", email="ana@portal.com"):
    from app.models.client_portal import ClientUser
    from app.services.client_portal_service import hash_password
    c = ClientUser(full_name="Ana", email=email, organization_id=org, is_active=True, language=idioma,
                   hashed_password=hash_password("Clave-del-portal-1"))
    db.add(c)
    db.commit()
    return c


def _me(client, email="ana@portal.com"):
    r = client.post("/api/v1/portal/auth/login", json={"email": email, "password": "Clave-del-portal-1"})
    assert r.status_code == 200, r.text
    cab = {"Authorization": f"Bearer {r.cookies.get('portal_access_token')}"}
    r = client.get("/api/v1/portal/auth/me", headers=cab)
    assert r.status_code == 200, r.text
    return r.json()["data"]


def test_de_fabrica_los_8_y_el_de_la_empresa(client, admin_token, db):
    from app.services.traduccion.idiomas import IDIOMAS_DEL_PORTAL
    r = client.get(URL, headers=auth(admin_token))
    assert r.status_code == 200, r.text
    datos = r.json()["data"]
    assert datos["idiomas_activos"] == list(IDIOMAS_DEL_PORTAL)
    assert datos["idioma_por_defecto"] in IDIOMAS_DEL_PORTAL
    assert datos["idiomas_del_portal"] == list(IDIOMAS_DEL_PORTAL)


def test_guardar_los_dos_juntos_y_auditado(client, admin_token, db):
    from app.models.enterprise import AuditLog
    from app.models.settings import AppSetting
    r = _guardar(client, admin_token, ["fr", "es", "fr"], "fr")
    assert r.status_code == 200, r.text
    assert r.json()["data"] == {"idiomas_activos": ["es", "fr"], "idioma_por_defecto": "fr"}
    filas = {f.key: f.value for f in db.query(AppSetting).filter(AppSetting.organization_id == "1",
                                                                 AppSetting.key.like("PORTAL_%LANGUAGE%"))}
    assert filas == {"PORTAL_LANGUAGES": "es,fr", "PORTAL_DEFAULT_LANGUAGE": "fr"}
    assert client.get(URL, headers=auth(admin_token)).json()["data"]["idiomas_activos"] == ["es", "fr"]
    rastro = db.query(AuditLog).filter(AuditLog.resource == "portal_idiomas").all()
    assert len(rastro) == 1 and rastro[0].organization_id == "1" and rastro[0].user_id == "admin-test-id"
    assert "fr" in rastro[0].new_values


def test_validacion_422_con_codigo(client, admin_token, db):
    r = _guardar(client, admin_token, [], "es")
    assert r.status_code == 422 and r.json()["code"] == "portal_idiomas_sin_activos", r.text
    r = _guardar(client, admin_token, ["es", "fr"], "de")
    assert r.status_code == 422 and r.json()["code"] == "portal_idioma_por_defecto_inactivo", r.text
    r = _guardar(client, admin_token, ["es", "ja"], "es")
    assert r.status_code == 422 and r.json()["code"] == "portal_idioma_no_admitido", r.text
    # Por la ruta genérica de un ajuste suelto, la misma regla contra el otro ajuste.
    assert _guardar(client, admin_token, ["es", "fr"], "fr").status_code == 200
    r = client.put("/api/v1/settings/runtime/portal_idiomas/PORTAL_DEFAULT_LANGUAGE", headers=auth(admin_token),
                   json={"value": "de"})
    assert r.status_code == 422 and r.json()["code"] == "portal_idioma_por_defecto_inactivo", r.text
    r = client.put("/api/v1/settings/runtime/portal_idiomas/PORTAL_LANGUAGES", headers=auth(admin_token),
                   json={"value": "es,en"})
    assert r.status_code == 422 and r.json()["code"] == "portal_idioma_por_defecto_inactivo", r.text


def test_solo_el_administrador(client, dev_token, pm_token):
    assert client.get(URL, headers=auth(dev_token)).status_code == 403
    assert _guardar(client, pm_token, ["es"], "es").status_code == 403


def test_el_portal_solo_da_los_activos(client, admin_token, db):
    assert _guardar(client, admin_token, ["es", "fr"], "fr").status_code == 200
    _contacto(db)
    me = _me(client)
    assert me["idiomas_activos"] == ["es", "fr"] and me["idioma_por_defecto"] == "fr"
    assert me["language"] is None
    assert me["idioma_de_la_empresa"] in ("es", "fr") and me["idioma_de_la_instalacion"] in ("es", "fr")


def test_idioma_guardado_desactivado_cae_al_de_por_defecto(client, admin_token, db):
    from app.services.idiomas_del_portal import idioma_para_el_cliente
    assert _guardar(client, admin_token, ["es", "fr"], "fr").status_code == 200
    contacto = _contacto(db, idioma="de")
    assert _me(client)["language"] == "fr"
    assert idioma_para_el_cliente(db, contacto) == "fr"            # avisos y correos
    contacto.language = "es"
    db.commit()
    assert idioma_para_el_cliente(db, contacto) == "es"            # el suyo, si está activo


def test_aislamiento_entre_empresas(client, admin_token, db):
    from app.services import idiomas_del_portal
    from app.services.traduccion.idiomas import IDIOMAS_DEL_PORTAL
    organizaciones(db, "org-idiomas-b")
    db.commit()
    assert _guardar(client, admin_token, ["es", "fr"], "fr").status_code == 200
    assert idiomas_del_portal.ficha(db, "org-idiomas-b")["idiomas_activos"] == list(IDIOMAS_DEL_PORTAL)
    idiomas_del_portal.guardar(db, "org-idiomas-b", ["pl"], "pl")
    assert idiomas_del_portal.ficha(db, "org-idiomas-b") == {"idiomas_activos": ["pl"], "idioma_por_defecto": "pl"}
    assert idiomas_del_portal.ficha(db, "1") == {"idiomas_activos": ["es", "fr"], "idioma_por_defecto": "fr"}


def test_sin_consultas_por_peticion_con_la_cache(db):
    """La ficha sale de la foto de ajustes de la empresa: con la caché caliente, ninguna consulta."""
    from sqlalchemy import event

    from app.services import idiomas_del_portal
    idiomas_del_portal.ficha(db, "1")  # calienta la foto
    consultas = []
    motor = db.get_bind()
    oyente = lambda *a, **k: consultas.append(a[2])  # noqa: E731
    event.listen(motor, "before_cursor_execute", oyente)
    try:
        idiomas_del_portal.ficha(db, "1")
    finally:
        event.remove(motor, "before_cursor_execute", oyente)
    assert consultas == []


# ── PENDIENTE 99 (resto del 97): la ficha del cliente solo ofrece los idiomas activos ─────────────


def test_la_ficha_del_cliente_solo_ofrece_los_activos(client, db, admin_token):
    from app.models.clients import Client
    from tests.conftest import auth
    cliente = Client(name="Cliente idiomas 99", is_active=True, organization_id="1")
    db.add(cliente)
    db.commit()
    r = client.put("/api/v1/settings/portal-languages", headers=auth(admin_token),
                   json={"idiomas_activos": ["es", "en"], "idioma_por_defecto": "en"})
    assert r.status_code == 200, r.text
    r = client.get(f"/api/v1/clients/{cliente.id}/portal-config", headers=auth(admin_token))
    assert r.status_code == 200, r.text
    datos = r.json()["data"]
    assert datos["idiomas_activos"] == ["es", "en"] and datos["default_language"] == "en"
    r = client.patch(f"/api/v1/clients/{cliente.id}/portal-config", headers=auth(admin_token),
                     json={"default_language": "fr"})
    assert r.status_code == 422 and "portal_idioma_por_defecto_inactivo" in r.text
    r = client.patch(f"/api/v1/clients/{cliente.id}/portal-config", headers=auth(admin_token),
                     json={"default_language": "es"})
    assert r.status_code == 200, r.text
