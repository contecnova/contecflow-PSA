"""PENDIENTE 95a (migración 379): cada regla SoD tiene código «SOD-001» (serie común, único por empresa) y nombre.

- El código lo pone la numeración común (`sod_rule`) y es de solo lectura.
- El nombre es obligatorio al crear (422 si falta o es solo espacios) y se puede cambiar.
- Las reglas de serie guardan su nombre por clave (`sod_nombre.*`) y se leen en el idioma de quien mira.
- Comprobación SoD e infracciones dicen la regla por su código y nombre.
"""
import re

from app.db.session import sin_filtro_de_tenant
from app.models.billing_reports import SodRule, SodViolation
from tests.conftest import auth

_SOD = "/api/v1/grc/sod-rules"


def _cuerpo(**cambios):
    base = {"name": "Gastos sin control", "module_a": "expenses", "action_a": "crear", "module_b": "expenses",
            "action_b": "aprobar", "risk": "high", "description": "x"}
    return {**base, **cambios}


def test_el_alta_numera_la_regla_con_la_serie_comun(client, admin_token):
    h = auth(admin_token)
    client.get(_SOD, headers=h)   # siembra las de serie (SOD-001…)
    sembradas = client.get(_SOD, headers=h).json()["items"]
    codigos = [r["code"] for r in sembradas]
    assert codigos and all(re.fullmatch(r"SOD-\d{3,}", c) for c in codigos)
    assert len(set(codigos)) == len(codigos)
    assert codigos == sorted(codigos), "la lista sale por código"
    # La de gastos ya es de serie: se retira para poder darla de alta a mano.
    gastos = next(r for r in sembradas if r["module_a"] == "expenses" and r["action_b"] == "aprobar")
    assert client.delete(f"{_SOD}/{gastos['id']}", headers=h).status_code == 200
    r = client.post(_SOD, headers=h, json=_cuerpo(code="SOD-777"))
    assert r.status_code == 200, r.text
    nueva = r.json()["data"]
    mayor = max(int(c.split("-")[1]) for c in codigos)
    assert nueva["code"] == f"SOD-{mayor + 1:03d}", "sigue la serie; el código enviado se ignora"
    assert nueva["name"] == "Gastos sin control"


def test_el_nombre_es_obligatorio_y_se_puede_cambiar(client, admin_token):
    h = auth(admin_token)
    sin_nombre = _cuerpo()
    del sin_nombre["name"]
    assert client.post(_SOD, headers=h, json=sin_nombre).status_code == 422
    assert client.post(_SOD, headers=h, json=_cuerpo(name="   ")).status_code == 422
    regla = client.post(_SOD, headers=h, json=_cuerpo(module_a="contracts", module_b="contracts")).json()["data"]
    r = client.patch(f"{_SOD}/{regla['id']}", headers=h, json={"name": "  Contratos  ", "code": "SOD-999"})
    assert r.status_code == 200, r.text
    assert r.json()["data"]["name"] == "Contratos" and r.json()["data"]["code"] == regla["code"]
    assert client.patch(f"{_SOD}/{regla['id']}", headers=h, json={"name": ""}).status_code == 422


def test_el_nombre_de_las_reglas_de_serie_se_traduce(client, admin_token, db):
    from app.services.grc_service import nombre_de_regla_sod
    from app.services.grc_sod import DEFAULT_SOD_RULES
    from app.services.textos_de_salida import TEXTOS
    from app.services.textos_guardados import pintar
    client.get(_SOD, headers=auth(admin_token))   # siembra
    with sin_filtro_de_tenant(db):
        reglas = db.query(SodRule).filter(SodRule.organization_id == "1").all()
    assert len(reglas) >= len(DEFAULT_SOD_RULES)
    assert all(r.nombre_clave in TEXTOS for r in reglas if r.nombre_clave)
    facturas = next(r for r in reglas if r.nombre_clave == "sod_nombre.invoices_crear__invoices_aprobar")
    assert pintar(facturas.nombre_clave, None, facturas.name, "en") == "Invoice creation and approval"
    assert pintar(facturas.nombre_clave, None, facturas.name, "zh") == "发票创建与审批"
    assert nombre_de_regla_sod(facturas)
    for clave in {r.nombre_clave for r in reglas if r.nombre_clave}:
        textos = TEXTOS[clave]
        assert textos["es"] and textos["en"] and textos["zh"] and textos["zh"] != textos["en"], clave


def test_reenviar_el_nombre_que_se_ve_no_quita_la_traduccion(client, admin_token, db):
    h = auth(admin_token)
    regla = next(r for r in client.get(_SOD, headers=h).json()["items"] if r["module_a"] == "budgets")
    r = client.patch(f"{_SOD}/{regla['id']}", headers=h, json={"name": regla["name"], "risk": "low"})
    assert r.status_code == 200, r.text
    with sin_filtro_de_tenant(db):
        db.expire_all()
        assert db.get(SodRule, regla["id"]).nombre_clave, "sigue siendo el nombre de serie"
    client.patch(f"{_SOD}/{regla['id']}", headers=h, json={"name": "Presupuestos (propio)"})
    with sin_filtro_de_tenant(db):
        db.expire_all()
        fila = db.get(SodRule, regla["id"])
        assert fila.nombre_clave is None and fila.name == "Presupuestos (propio)"


def test_comprobacion_e_infracciones_dicen_codigo_y_nombre(client, admin_token, db):
    h = auth(admin_token)
    regla = next(r for r in client.get(_SOD, headers=h).json()["items"] if r["module_a"] == "budgets")
    assert client.patch(f"{_SOD}/{regla['id']}", headers=h, json={"roles_conflict": ["pm"]}).status_code == 200
    datos = client.get("/api/v1/grc/sod-check", headers=h).json()["data"]
    propios = [v for v in datos["violations"] if v["rule_id"] == regla["id"]]
    assert propios and all(v["rule_code"] == regla["code"] and v["rule_name"] == regla["name"] for v in propios)
    db.add(SodViolation(id="viol-95a", organization_id="1", rule_id=regla["id"], user_id="pm-test-id"))
    db.commit()
    items = client.get("/api/v1/grc/violations", headers=h).json()["items"]
    v = next(x for x in items if x["id"] == "viol-95a")
    assert v["rule_code"] == regla["code"] and v["rule_name"] == regla["name"]
