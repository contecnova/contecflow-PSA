"""Software de la CMDB y habilidades con muchas filas (PENDIENTE 86, 16-12-2026): el número de consultas no depende de
cuántos productos, versiones o personas hay, y la cuenta de cada uno es la misma que antes."""
from __future__ import annotations

import uuid
from datetime import timedelta

import pytest

from app.core import timeutil
from app.models.cmdb_software import SoftwareComponent, SoftwareInstance, SoftwareProduct, SoftwareVersion
from app.models.resources import Skill, UserSkill
from app.models.user import User
from app.services import skill_service
from app.services.cmdb_software import analisis
from tests.conftest import auth
from tests.test_listas_sin_consultas_por_fila import _contar

ORG = "1"


def _software(db, i: int) -> tuple[str, str]:
    """Un producto con una rama sin soporte, una instancia en esa rama y un componente de la versión vigente."""
    hoy = timeutil.today()
    p = SoftwareProduct(organization_id=ORG, name=f"Producto {i}", match_key=f"p86-{i}-{uuid.uuid4().hex[:6]}")
    db.add(p)
    db.flush()
    rama = SoftwareVersion(organization_id=ORG, product_id=p.id, version="8", cycle="8", eol_date=hoy - timedelta(days=1))
    concreta = SoftwareVersion(organization_id=ORG, product_id=p.id, version="8.1", cycle="8.1",
                               support_end=hoy - timedelta(days=1))
    nueva = SoftwareVersion(organization_id=ORG, product_id=p.id, version="9.0", cycle="9.0",
                            eol_date=hoy + timedelta(days=4000))
    db.add_all([rama, concreta, nueva])
    db.flush()
    inst = SoftwareInstance(organization_id=ORG, product_id=p.id, version="8.1.27", environment="prod")
    comp = SoftwareComponent(organization_id=ORG, parent_version_id=nueva.id, component_product_id=p.id,
                             component_version="8.4.0")
    db.add_all([inst, comp])
    db.commit()
    return inst.id, comp.id


@pytest.mark.parametrize("calculo", [analisis.cuadro_de_mando, analisis.fin_de_vida, analisis.deriva, analisis.licencias])
def test_el_analisis_no_crece_con_el_software(db, calculo):
    _software(db, 0)
    calculo(db, ORG)                # ajustes en caché
    with _contar(db) as con_uno:
        calculo(db, ORG)
    for i in range(1, 6):
        _software(db, i)
    with _contar(db) as con_seis:
        calculo(db, ORG)
    assert con_seis[0] <= con_uno[0] <= 20


def test_el_ciclo_de_vida_es_el_de_la_rama_mas_concreta(db):
    inst, comp = _software(db, 9)
    eol = analisis.fin_de_vida(db, ORG)
    de_instancia = next(x for x in eol["instances"] if x["id"] == inst)
    de_componente = next(x for x in eol["components"] if x["component_id"] == comp)
    assert (de_instancia["lifecycle"], de_instancia["cycle"]) == ("unsupported", "8.1")
    assert (de_componente["lifecycle"], de_componente["cycle"], de_componente["parent_version"]) == ("eol", "8", "9.0")
    assert analisis.cuadro_de_mando(db, ORG)["eol"] == eol["summary"]


def test_las_habilidades_de_todos_son_las_de_cada_uno(client, db, dev_token):
    personas = [u.id for u in db.query(User).filter(User.organization_id == ORG).limit(3)]
    skills = [Skill(organization_id=ORG, name=f"Skill 86 {n}-{uuid.uuid4().hex[:4]}", category="technical") for n in "BA"]
    db.add_all(skills)
    db.flush()
    db.add_all([UserSkill(organization_id=ORG, user_id=u, skill_id=s.id, level="expert") for u in personas for s in skills])
    db.commit()
    with _contar(db) as consultas:
        todas = skill_service.habilidades_por_persona(db)
    assert consultas[0] == 1
    for u in personas:
        assert sorted(x["skill_id"] for x in todas[u]) == sorted(x.skill_id for x in skill_service.get_user_skills(db, u))
        assert [x["skill_name"] for x in todas[u]] == sorted(x["skill_name"] for x in todas[u])
    r = client.get("/api/v1/skills/users", headers=auth(dev_token))
    assert r.status_code == 200 and personas[0] in r.json()["data"]


def test_la_matriz_solo_lleva_las_habilidades_que_se_tienen(client, db, admin_token):
    persona = db.query(User).filter(User.organization_id == ORG, User.is_active.is_(True)).first()
    tiene, no_tiene = (Skill(organization_id=ORG, name=f"Matriz {uuid.uuid4().hex[:6]}", category="tool") for _ in range(2))
    db.add_all([tiene, no_tiene])
    db.flush()
    db.add(UserSkill(organization_id=ORG, user_id=persona.id, skill_id=tiene.id, level="basic", certified=True))
    db.commit()
    datos = client.get("/api/v1/skills/matrix", headers=auth(admin_token)).json()["data"]
    fila = next(u for u in datos["users"] if u["user_id"] == persona.id)["skills"]
    assert {tiene.id, no_tiene.id} <= {s["id"] for s in datos["skills"]}
    assert fila[tiene.id]["level"] == "basic" and fila[tiene.id]["certified"] and no_tiene.id not in fila
