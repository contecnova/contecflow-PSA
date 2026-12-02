from fastapi.testclient import TestClient
from app.main import app
from app.models.user import User
from app.core.security import create_access_token
from app.models.semantic_engine import SemProfile

client = TestClient(app)

def test_list_profiles_with_users_tenant_filter(db):
    # Crear dos usuarios en diferentes organizaciones
    org1 = "org-1"
    org2 = "org-2"
    user1 = User(
        id="u1",
        username="user1",
        email="user1@example.com",
        full_name="User Org1",
        organization_id=org1,
        is_active=True,
        role="employee",
        status="active",
        weekly_capacity_hours=40.0,
        currency="EUR",
        hashed_password="test"
    )
    user2 = User(
        id="u2",
        username="user2",
        email="user2@example.com",
        full_name="User Org2",
        organization_id=org2,
        is_active=True,
        role="employee",
        status="active",
        weekly_capacity_hours=40.0,
        currency="EUR",
        hashed_password="test"
    )
    # 01-12-2026: claves ajenas encendidas en las pruebas (conftest): las empresas existen.
    from tests.conftest import organizaciones
    organizaciones(db, org1, org2)
    db.add(user1)
    db.add(user2)
    db.commit()
    # Crear perfiles semánticos para ambos.
    #
    # Auditoria 2026-08: con `organization_id` **explicito**. Antes no lo
    # llevaban y el test pasaba porque en la suite no corria ni el sellado ni el
    # filtro; ahora el perfil sin organizacion recibe la de la sesion del
    # fixture, que no es ninguna de estas dos, y el listado sale vacio para los
    # dos usuarios. Un test de aislamiento que da vacio a todos no prueba
    # aislamiento: prueba que no hay datos.
    profile1 = SemProfile(user_id="u1", organization_id=org1, profile_text="Perfil Org1")
    profile2 = SemProfile(user_id="u2", organization_id=org2, profile_text="Perfil Org2")
    db.add(profile1)
    db.add(profile2)
    db.commit()
    # Simular login como user1 (org1)
    db.info["organization_id"] = org1
    token1 = create_access_token("u1", extra={"organization_id": org1})
    response = client.get(
        "/api/v1/semantic/profiles",
        headers={"Authorization": f"Bearer {token1}"}
    )
    assert response.status_code == 200
    data = response.json()["items"]
    # Solo debe aparecer el perfil de user1
    assert any(p["user_id"] == "u1" for p in data)
    assert not any(p["user_id"] == "u2" for p in data)
    # Simular login como user2 (org2)
    db.info["organization_id"] = org2
    token2 = create_access_token("u2", extra={"organization_id": org2})
    response = client.get(
        "/api/v1/semantic/profiles",
        headers={"Authorization": f"Bearer {token2}"}
    )
    assert response.status_code == 200
    data = response.json()["items"]
    assert any(p["user_id"] == "u2" for p in data)
    assert not any(p["user_id"] == "u1" for p in data)
