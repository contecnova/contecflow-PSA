"""PENDIENTE 40 (09-12-2026): fichas de enlace genéricas y favoritos de documentos.

- Fichas enlazables: cada modelo las declara (`__ficha__ = Ficha(...)`) y el registro se descubre; el vigilante
  obliga a decidir para cada modelo con empresa, código y nombre (o deja su motivo aquí). Búsqueda por código o
  nombre con la capacidad de esa ficha, solo de la empresa; la lista de enlaces trae «código · nombre» y la ruta.
- Favoritos: marcar (idempotente) y quitar, auditado; la lista solo trae los míos, que puedo leer y fuera de la
  papelera; nadie más los ve; se borran con el documento.
"""
from __future__ import annotations

from tests.conftest import auth
from tests.test_gestor_documental_f1 import _carpeta, _codigo, _conceder, _subir

API = "/api/v1/documents"

#: Modelos con empresa, código y nombre que NO son fichas enlazables a documentos, con su motivo (medido el 09-12-2026:
#: 31 tablas con empresa + código + nombre; 28 declaradas como ficha, 3 aquí; 32 fichas en total con cliente, hito,
#: gasto y presupuesto, que no tienen código).
SIN_FICHA = {
    "email_templates": "plantilla de correo: configuración, no un registro de trabajo",
    "aud_ambitos": "catálogo de ámbitos de auditoría (configuración); los documentos van a la auditoría o al programa",
    "alm_cost_centers": "estructura de costes (dato maestro); los documentos van al activo o al contrato",
    "grc_sod_rules": ("regla de segregación de funciones (configuración del control, migración 379); los documentos "
                      "van al riesgo, al control o a la auditoría que la revisa"),
    "registros_de_conector": ("copia de lo leído de un sistema externo (conectores del marketplace, PENDIENTE 42); "
                              "los documentos van a la persona, al cliente o a la ficha propia enlazada"),
}


def test_el_registro_sale_de_los_modelos_y_no_de_una_lista():
    from app.services.documentos import enlaces, fichas
    reg = fichas.registro()
    # Las 10 de siempre siguen (hay enlaces guardados con esas claves) y entran las nuevas.
    assert {"project", "client", "milestone", "task", "ticket", "contract", "lesson", "expense", "budget",
            "kb_article"} <= set(reg)
    assert {"opportunity", "risk", "ci", "problem", "auditoria", "supplier_contract", "demand_request"} <= set(reg)
    assert not hasattr(enlaces, "ENTIDADES")
    for clave, e in reg.items():
        from app.core.capacidades import CAPACIDADES
        assert e.ficha.capacidad in CAPACIDADES, clave
        assert "organization_id" in {c.name for c in e.modelo.__table__.columns}, clave


def test_vigilante_cada_modelo_con_codigo_y_nombre_decide_si_es_ficha():
    import app.models  # noqa: F401
    from app.db.base import Base
    from app.services.documentos import fichas
    tablas_ficha = {e.modelo.__tablename__ for e in fichas.registro().values()}
    sin_decidir = set()
    for mapper in Base.registry.mappers:
        t = getattr(mapper.class_, "__table__", None)
        if t is None:
            continue
        cols = {c.name for c in t.columns}
        tiene_codigo = cols & {"code", "codigo", "number", "numero"}
        tiene_nombre = cols & {"name", "nombre", "title", "titulo"}
        if "organization_id" in cols and tiene_codigo and tiene_nombre and t.name not in tablas_ficha | set(SIN_FICHA):
            sin_decidir.add(t.name)
    assert not sin_decidir, f"declara `__ficha__` en el modelo o deja el motivo en SIN_FICHA: {sorted(sin_decidir)}"


def _oportunidad(db, ident="opp-fichas", org="1", codigo="OPP-0099", nombre="Renovación anual"):
    from app.models.pipeline import Opportunity
    db.add(Opportunity(id=ident, organization_id=org, code=codigo, name=nombre, client_name="Cliente"))
    db.commit()
    return ident


def test_buscar_y_enlazar_una_ficha_nueva_con_codigo_y_nombre(client, db, admin_token):
    _oportunidad(db)
    tipos = client.get(f"{API}/fichas-enlazables", headers=auth(admin_token)).json()["data"]["items"]
    assert any(x["entidad"] == "opportunity" for x in tipos)
    r = client.get(f"{API}/fichas-enlazables/opportunity", params={"q": "OPP-0099"}, headers=auth(admin_token))
    assert r.status_code == 200, r.text
    assert r.json()["data"]["items"] == [{"id": "opp-fichas", "etiqueta": "OPP-0099 · Renovación anual"}]
    r = client.get(f"{API}/fichas-enlazables/opportunity", params={"q": "renovación"}, headers=auth(admin_token))
    assert [x["id"] for x in r.json()["data"]["items"]] == ["opp-fichas"]
    doc = _subir(client, admin_token, "Propuesta firmada")
    r = client.post(f"{API}/{doc}/enlaces", json={"entidad": "opportunity", "entidad_id": "opp-fichas"},
                    headers=auth(admin_token))
    assert r.status_code == 200, r.text
    items = client.get(f"{API}/{doc}/enlaces", headers=auth(admin_token)).json()["data"]["items"]
    assert [(e["entidad"], e["nombre"]) for e in items] == [("opportunity", "OPP-0099 · Renovación anual")]


def test_la_ruta_de_la_pantalla_va_con_el_enlace(client, db, admin_token):
    from app.models.project import Project, ProjectStatus, ProjectType
    db.add(Project(id="prj-fichas", organization_id="1", code="PRJ-FCH", name="Fichas", project_type=ProjectType.consulting,
                   status=ProjectStatus.active, created_by="admin-test-id"))
    db.commit()
    doc = _subir(client, admin_token, "Acta", project_id="prj-fichas")
    (e,) = client.get(f"{API}/{doc}/enlaces", headers=auth(admin_token)).json()["data"]["items"]
    assert e["nombre"] == "PRJ-FCH · Fichas" and e["ruta"] == "/projects/prj-fichas"


def test_buscar_exige_la_capacidad_de_esa_ficha(client, db, dev_token):
    # `opportunity` pide `comercial.gestionar` (responsables); un empleado no lista las de toda la empresa.
    r = client.get(f"{API}/fichas-enlazables/opportunity", headers=auth(dev_token))
    assert r.status_code == 403 and _codigo(r) == "capacidad_requerida"
    tipos = client.get(f"{API}/fichas-enlazables", headers=auth(dev_token)).json()["data"]["items"]
    assert "opportunity" not in {x["entidad"] for x in tipos}


def test_buscar_y_enlazar_no_ven_otra_empresa(client, db, admin_token):
    from app.models.mfa import Organization
    if db.get(Organization, "org-fichas-b") is None:
        db.add(Organization(id="org-fichas-b", name="Otra fichas", slug="otra-fichas", is_active=True))
        db.commit()
    _oportunidad(db, "opp-ajena", org="org-fichas-b", codigo="OPP-7777", nombre="Ajena")
    r = client.get(f"{API}/fichas-enlazables/opportunity", params={"q": "OPP-7777"}, headers=auth(admin_token))
    assert r.json()["data"]["items"] == []
    doc = _subir(client, admin_token, "No se enlaza fuera")
    r = client.post(f"{API}/{doc}/enlaces", json={"entidad": "opportunity", "entidad_id": "opp-ajena"},
                    headers=auth(admin_token))
    assert r.status_code == 404


def test_entidad_desconocida_da_422(client, admin_token):
    r = client.get(f"{API}/fichas-enlazables/nave", headers=auth(admin_token))
    assert r.status_code == 422 and _codigo(r) == "documentos_entidad_no_valida"


# ── Favoritos ────────────────────────────────────────────────────────────────

def test_favoritos_marcar_quitar_y_auditoria(client, db, admin_token):
    from app.models.documents import DocumentoFavorito
    from app.models.enterprise import AuditLog
    doc = _subir(client, admin_token, "Mi favorito")
    for _ in range(2):
        r = client.put(f"{API}/{doc}/favorito", headers=auth(admin_token))
        assert r.status_code == 200 and r.json()["data"] == {"favorito": True}
    assert db.query(DocumentoFavorito).filter(DocumentoFavorito.documento_id == doc).count() == 1
    items = client.get(f"{API}/favoritos", headers=auth(admin_token)).json()["data"]["items"]
    assert [i["id"] for i in items] == [doc] and items[0]["title"] == "Mi favorito"
    r = client.delete(f"{API}/{doc}/favorito", headers=auth(admin_token))
    assert r.status_code == 200 and r.json()["data"] == {"favorito": False}
    assert client.get(f"{API}/favoritos", headers=auth(admin_token)).json()["data"]["items"] == []
    acciones = [a.action for a in db.query(AuditLog).filter(AuditLog.resource_id == doc,
                                                            AuditLog.action.in_(("FAVORITE", "UNFAVORITE")))]
    assert sorted(acciones) == ["FAVORITE", "UNFAVORITE"]


def test_favoritos_son_de_cada_uno_y_respetan_permisos_y_papelera(client, db, admin_token, dev_token):
    carpeta = _carpeta(client, admin_token, "Compartida fav")
    _conceder(client, admin_token, carpeta, user_id="dev-test-id")
    doc = _subir(client, admin_token, "Compartido", carpeta=carpeta)
    assert client.put(f"{API}/{doc}/favorito", headers=auth(dev_token)).status_code == 200
    # El de otro no sale en los míos.
    assert client.get(f"{API}/favoritos", headers=auth(admin_token)).json()["data"]["items"] == []
    assert [i["id"] for i in client.get(f"{API}/favoritos", headers=auth(dev_token)).json()["data"]["items"]] == [doc]
    # En la papelera deja de salir.
    assert client.post(f"{API}/{doc}/papelera", headers=auth(admin_token)).status_code == 200
    assert client.get(f"{API}/favoritos", headers=auth(dev_token)).json()["data"]["items"] == []


def test_no_se_marca_un_documento_que_no_puedo_leer(client, db, admin_token, dev_token):
    carpeta = _carpeta(client, admin_token, "Privada fav")
    _conceder(client, admin_token, carpeta, user_id="dev-test-id", denegar=True)
    doc = _subir(client, admin_token, "Privado", carpeta=carpeta)
    assert client.put(f"{API}/{doc}/favorito", headers=auth(dev_token)).status_code in (403, 404)
