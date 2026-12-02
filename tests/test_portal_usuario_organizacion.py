"""El usuario del portal y su organizacion (auditoria 2026-11)."""
from __future__ import annotations




def test_la_via_de_la_pantalla_tambien_hereda_la_del_cliente(client, superadmin_token, db):
    """La pantalla da de alta por POST /portal/clients, no por /clients/{id}/portal-users.

    Con un administrador normal el filtro de organizacion ya hace que coincidan
    (solo ve clientes de la suya); difieren con el superadministrador, que da
    de alta usuarios para clientes de cualquier organizacion.
    """
    from app.models.client_portal import ClientUser
    from app.models.clients import Client
    from tests.conftest import auth, organizaciones

    # Claves ajenas encendidas en la suite (cierre 01-12-2026): las empresas tienen que existir.
    organizaciones(db, "org-beta")
    db.add(Client(id="cli-pant", name="Beta", organization_id="org-beta"))
    db.commit()
    alta = {"full_name": "Ana", "email": "ana@beta-demo.com", "password": "Clave-segura-123", "client_org_id": "cli-pant"}
    # 30-11-2026 (docs/seguridad/multitenant.md §5.1): el superadmin solo ve datos de la
    # empresa elegida en su sesión (la fixture entra en «1»). Desde ahí el cliente de
    # «org-beta» no existe: 404, y no un acceso creado en «1» colgado de un cliente ajeno.
    r = client.post("/api/v1/portal/clients", headers=auth(superadmin_token), json=alta)
    assert r.status_code == 404 and r.json()["code"] == "cliente_no_encontrado", r.text
    assert db.query(ClientUser).filter_by(email="ana@beta-demo.com").first() is None
    eleccion = client.post("/api/v1/plataforma/acceso-empresa", headers=auth(superadmin_token),
                           json={"organization_id": "org-beta", "motivo": "pruebas: alta en la empresa del cliente"})
    assert eleccion.status_code == 200, eleccion.text
    r = client.post("/api/v1/portal/clients", headers=auth(superadmin_token), json=alta)
    assert r.status_code == 200, r.text
    assert db.query(ClientUser).filter_by(email="ana@beta-demo.com").one().organization_id == "org-beta"
