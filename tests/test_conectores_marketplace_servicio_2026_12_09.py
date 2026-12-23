"""PENDIENTE 42 (segunda parte, 09-12-2026): configurar, probar y sincronizar los conectores del marketplace.

Con la base de pruebas y dobles HTTP (sin red): credenciales por empresa cifradas y nunca devueltas,
espejo `registros_de_conector` con huella, personas casadas por correo, clientes conciliados, borrado de
lo que la fuente ya no tiene (salvo bloqueo legal), auditoría HMAC, RGPD por correo, Salesforce de
salida y bidireccional con sus reglas de conflicto, rutas con guarda y la migración 279 ida y vuelta.
"""
from __future__ import annotations

import importlib.util
import json
from datetime import timedelta
from pathlib import Path

import pytest
from fastapi import HTTPException

from app.core.errores import ErrorDeDominio
from tests.conectores_dobles import Doble, Resp

REPO = Path(__file__).resolve().parents[1]
ORG = "org-conectores-42"
OTRA = "org-conectores-42-b"


class _U:
    def __init__(self, uid="u-con-42", org=ORG):
        self.id, self.organization_id = uid, org
        self.full_name = self.username = uid
        self.email = f"{uid}@example.com"


@pytest.fixture(autouse=True)
def _empresas(db):
    from tests.conftest import organizaciones, usuario_de_prueba
    organizaciones(db, ORG, OTRA)
    usuario_de_prueba(db, "u-con-42", ORG)
    u = usuario_de_prueba(db, "ana-42", ORG)
    u.email = "ana@ej.com"
    db.commit()


def _instalar(db, slug, config, org=ORG, direccion=None):
    from app.services import marketplace_service as svc
    d = svc.install_integration_connector(connector_slug=slug, name=f"{slug} prueba", config=config,
                                          sync_direction=direccion, sync_frequency="hourly", organization_id=org,
                                          user_id="u-con-42", db=db)
    return d["id"]


def _bamboo(directorio, ausencias=()):
    return Doble([("GET", r"/employees/directory$", Resp(200, {"employees": directorio})),
                  ("GET", r"/time_off/requests/$", Resp(200, list(ausencias))),
                  ("GET", r"/meta/fields$", Resp(200, []))])


def _auditoria(db, accion, recurso_id):
    from app.models.enterprise import AuditLog
    return db.query(AuditLog).filter(AuditLog.action == accion, AuditLog.resource_id == recurso_id).all()


# ── Catálogo ───────────────────────────────────────────────────────────────

def test_catalogo_trae_los_7_certificados_con_codigo_y_textos():
    from app.services.conectores_marketplace.proveedores import SLUGS
    from app.services.conectores_marketplace.sincronizacion import campos, tiene_codigo
    from app.services.marketplace_service import CONNECTOR_CATALOG
    from app.services.textos_de_salida import TEXTOS
    por_slug = {c["slug"]: c for c in CONNECTOR_CATALOG}
    for slug in (*SLUGS, "salesforce"):
        assert por_slug[slug]["is_certified"] and tiene_codigo(slug) and campos(slug)
        assert all(TEXTOS[f"marketplace.desc.{slug}"][i] for i in ("es", "en", "zh"))
        assert TEXTOS[f"marketplace.desc.{slug}"]["en"] == por_slug[slug]["description"]


def test_listado_dice_campos_entidades_y_sentidos(db):
    from app.services import marketplace_service as svc
    lista = {c["slug"]: c for c in svc.list_marketplace_connectors(None, False, ORG, db)}
    assert lista["bamboohr"]["entidades"] == ["persona", "ausencia"] and lista["bamboohr"]["sentidos"] == ["inbound"]
    assert {c["clave"] for c in lista["sap_s4"]["campos"]} >= {"base_url", "contrasena", "crear_clientes"}
    assert lista["salesforce"]["sentidos"] == ["bidirectional", "inbound", "outbound"]
    assert lista["gitlab"]["con_codigo"] is False
    # PENDIENTE 133 (22-12-2026): los de serie sin código del marketplace no se ofrecen.
    assert not {"hubspot", "zendesk", "servicenow"} & set(lista)


# ── Configuración (credenciales por empresa) ─────────────────────────────

def test_config_cifrada_no_se_devuelve_y_el_secreto_vacio_se_conserva(db):
    from app.services.conectores_marketplace import sincronizacion as s
    from app.services.marketplace_service import config_de_instancia
    from app.models.marketplace import IntegrationInstance
    iid = _instalar(db, "bamboohr", {"subdominio": "acme", "api_key": "k-secreta"})
    pub = s.config_publica(db, iid, ORG)
    assert "k-secreta" not in json.dumps(pub)
    api = next(c for c in pub["campos"] if c["clave"] == "api_key")
    assert api["valor"] is None and api["puesto"] is True
    s.guardar_config(db, _U(), iid, {"subdominio": "acme2", "api_key": ""})
    cfg = config_de_instancia(db, db.get(IntegrationInstance, iid))
    assert cfg == {"subdominio": "acme2", "api_key": "k-secreta"}
    auditado = _auditoria(db, "UPDATE", iid)
    assert auditado and "k-secreta" not in auditado[-1].new_values
    assert json.loads(auditado[-1].new_values)["campos_cambiados"] == ["subdominio"]
    for malo, codigo in (({"inventado": "x"}, 422), ({"subdominio": ""}, 422)):
        with pytest.raises((HTTPException, ErrorDeDominio)) as e:
            s.guardar_config(db, _U(), iid, malo)
        assert e.value.status_code == codigo
    # Otra empresa no la ve.
    with pytest.raises((HTTPException, ErrorDeDominio)) as e:
        s.config_publica(db, iid, OTRA)
    assert e.value.status_code == 404


def test_cambiar_credenciales_descarta_el_token_guardado(db):
    from app.models.marketplace import IntegrationInstance
    from app.services.conectores_marketplace import sincronizacion as s
    from app.services.marketplace_service import config_de_instancia
    iid = _instalar(db, "workday", {"host": "https://wd.example.com", "tenant": "t", "client_id": "c",
                                    "client_secret": "s", "refresh_token": "r", "access_token": "viejo",
                                    "token_caduca_en": 9e12})
    s.guardar_config(db, _U(), iid, {"refresh_token": "r-nuevo"})
    cfg = config_de_instancia(db, db.get(IntegrationInstance, iid))
    assert "access_token" not in cfg and cfg["refresh_token"] == "r-nuevo"
    with pytest.raises((HTTPException, ErrorDeDominio)) as e:
        s.guardar_config(db, _U(), iid, {"host": "http://wd.example.com"})       # sin HTTPS
    assert e.value.status_code == 422


# ── Prueba y sincronización ────────────────────────────────────────────────

def test_probar_dice_lo_verificado_y_los_fallos_con_codigo(db):
    from app.services.conectores_marketplace import sincronizacion as s
    iid = _instalar(db, "bamboohr", {"subdominio": "acme", "api_key": "k"})
    ok = s.probar(db, iid, ORG, http=_bamboo([{"id": 1}]))
    assert ok["ok"] and ok["verificado"] == "credencial_y_uso" and ok["llamadas"] == 2
    mal = s.probar(db, iid, ORG, http=Doble([("GET", "meta", Resp(401, {"message": "Invalid API key"}))]))
    assert mal == {**mal, "ok": False, "codigo": "AUTH_FAILED", "status": 401}


def test_sincroniza_casa_personas_no_reescribe_lo_igual_y_borra_lo_que_ya_no_esta(db):
    from app.models.conectores_marketplace import RegistroDeConector
    from app.services.conectores_marketplace import sincronizacion as s
    iid = _instalar(db, "bamboohr", {"subdominio": "acme", "api_key": "k"})
    directorio = [{"id": "1", "displayName": "Ana", "workEmail": "ANA@ej.com"},
                  {"id": "2", "displayName": "Externo", "workEmail": "x@otra.com"}]
    aus = [{"id": "a1", "employeeId": "1", "start": "2026-12-20", "end": "2026-12-21", "status": {"status": "approved"}}]
    r = s.sincronizar(db, instance_id=iid, org_id=ORG, actor_id="u-con-42", http=_bamboo(directorio, aus))
    assert r["ok"] and r["entidades"]["persona"]["nuevos"] == 2 and r["entidades"]["ausencia"]["nuevos"] == 1
    filas = {f.id_externo: f for f in db.query(RegistroDeConector).filter(RegistroDeConector.instance_id == iid)}
    assert filas["1"].user_id == "ana-42" and filas["2"].user_id is None and filas["a1"].user_id == "ana-42"
    assert filas["1"].organization_id == ORG
    r2 = s.sincronizar(db, instance_id=iid, org_id=ORG, http=_bamboo(directorio, aus))
    assert r2["entidades"]["persona"] == {**r2["entidades"]["persona"], "iguales": 2, "nuevos": 0, "cambiados": 0}
    r3 = s.sincronizar(db, instance_id=iid, org_id=ORG, http=_bamboo(directorio[:1], aus))
    assert r3["entidades"]["persona"]["borrados"] == 1
    assert _auditoria(db, "SYNC", iid) and len(_auditoria(db, "SYNC", iid)) == 3
    from app.models.marketplace import IntegrationInstance
    inst = db.get(IntegrationInstance, iid)
    assert inst.last_sync_status == "ok" and inst.last_sync_at is not None


def test_un_fallo_en_una_entidad_no_para_las_demas_ni_borra(db):
    from app.services.conectores_marketplace import sincronizacion as s
    iid = _instalar(db, "bamboohr", {"subdominio": "acme", "api_key": "k"})
    http = Doble([("GET", r"/employees/directory$", Resp(200, {"employees": [{"id": "1", "displayName": "Ana"}]})),
                  ("GET", r"/time_off/requests/$", Resp(403, {"message": "sin permiso"}))])
    r = s.sincronizar(db, instance_id=iid, org_id=ORG, http=http)
    assert r["estado"] == "partial" and r["errores"][0]["codigo"] == "FORBIDDEN"
    assert r["entidades"]["persona"]["nuevos"] == 1 and "ausencia" not in r["entidades"]


def test_bloqueo_legal_impide_borrar_lo_traido(db):
    from app.models.conectores_marketplace import RegistroDeConector
    from app.models.governance import LegalHold
    from app.services.conectores_marketplace import sincronizacion as s
    iid = _instalar(db, "bamboohr", {"subdominio": "acme", "api_key": "k"})
    s.sincronizar(db, instance_id=iid, org_id=ORG, http=_bamboo([{"id": "9", "workEmail": "litigio@ej.com"}]))
    db.add(LegalHold(organization_id=ORG, created_by="u-con-42", case_reference="CASO-1", reason="r",
                     entity="registros_de_conector", field="correo", value="litigio@ej.com", is_active=True))
    db.commit()
    r = s.sincronizar(db, instance_id=iid, org_id=ORG, http=_bamboo([]))
    assert r["entidades"]["persona"]["borrados"] == 0
    assert db.query(RegistroDeConector).filter(RegistroDeConector.correo == "litigio@ej.com").count() == 1


def test_erp_concilia_clientes_por_nif_y_crea_los_que_faltan_con_auditoria(db):
    from app.models.clients import Client
    from app.services.conectores_marketplace import sincronizacion as s
    db.add(Client(organization_id=ORG, name="Acme Existente", tax_id="ESB1"))
    db.commit()
    iid = _instalar(db, "sap_s4", {"base_url": "https://s4.example.com", "usuario": "u", "contrasena": "p"})
    http = Doble([("GET", "A_Customer$", Resp(200, {"d": {"results": [
                      {"Customer": "1", "CustomerName": "ACME SA", "VATRegistration": "ESB1"},
                      {"Customer": "2", "CustomerName": "Nueva SL"}]}})),
                  ("GET", "A_BillingDocument$", Resp(200, {"d": {"results": [
                      {"BillingDocument": "90000001", "BillingDocumentDate": "2026-12-01", "TotalNetAmount": "1000",
                       "TransactionCurrency": "EUR", "SoldToParty": "1"}]}})),
                  ("GET", "A_JournalEntryItemBasic$", Resp(200, {"d": {"results": []}}))])
    r = s.sincronizar(db, instance_id=iid, org_id=ORG, actor_id="u-con-42", http=http)
    assert r["entidades"]["cliente"]["clientes_creados"] == 1 and r["entidades"]["factura"]["nuevos"] == 1
    nuevos = db.query(Client).filter(Client.organization_id == ORG, Client.name == "Nueva SL").all()
    assert len(nuevos) == 1 and _auditoria(db, "CREATE", nuevos[0].id)
    lista = s.registros(db, iid, ORG, entidad="cliente")
    assert {i["cliente"] for i in lista["items"]} == {"Acme Existente", "Nueva SL"}
    assert all(k not in lista["items"][0] for k in ("id_externo", "huella"))


def test_desinstalar_borra_lo_traido_y_las_credenciales(db):
    from app.models.conectores_marketplace import RegistroDeConector
    from app.services import marketplace_service as svc
    from app.services.conectores_marketplace import sincronizacion as s
    from app.services.integration_credentials_service import CONEXION_MARKETPLACE, secreto_de_conexion
    iid = _instalar(db, "bamboohr", {"subdominio": "acme", "api_key": "k"})
    s.sincronizar(db, instance_id=iid, org_id=ORG, http=_bamboo([{"id": "1", "workEmail": "a@b.com"}]))
    svc.uninstall_integration_connector(iid, ORG, db, user=None)
    assert db.query(RegistroDeConector).filter(RegistroDeConector.instance_id == iid).count() == 0
    assert secreto_de_conexion(db, CONEXION_MARKETPLACE, iid, "config") is None


def test_pasada_programada_respeta_la_frecuencia(db, monkeypatch):
    from app.models.marketplace import IntegrationInstance
    from app.services.conectores_marketplace import http as http_mod
    from app.services.conectores_marketplace import sincronizacion as s
    from app.core.timeutil import utcnow
    monkeypatch.setattr(http_mod, "cliente_para", lambda db, m: _bamboo([{"id": "1"}]))
    iid = _instalar(db, "bamboohr", {"subdominio": "acme", "api_key": "k"})
    assert s.pasada_programada(db, ORG) == {"sincronizadas": 1, "errores": 0}
    assert s.pasada_programada(db, ORG)["sincronizadas"] == 0                 # aún no toca
    inst = db.get(IntegrationInstance, iid)
    inst.last_sync_at = utcnow() - timedelta(hours=2)
    inst.sync_frequency = "manual"
    db.commit()
    assert s.pasada_programada(db, ORG)["sincronizadas"] == 0                 # manual: nunca


# ── RGPD ──────────────────────────────────────────────────────────────────

def test_rgpd_copia_y_supresion_por_correo_con_bloqueo(db):
    from app.models.governance import LegalHold
    from app.services.conectores_marketplace import rgpd
    from app.services.conectores_marketplace import sincronizacion as s
    iid = _instalar(db, "greenhouse", {"api_key": "gh"})
    http = Doble([("GET", r"/jobs$", Resp(200, [])),
                  ("GET", r"/candidates$", Resp(200, [{"id": 5, "first_name": "Eva", "last_name": "Sol",
                                                        "email_addresses": [{"value": "eva@cand.com"}]}]))])
    s.sincronizar(db, instance_id=iid, org_id=ORG, http=http)
    copia = rgpd.copia(db, "EVA@cand.com", ORG)["connector_records"]
    assert copia[0]["nombre"] == "Eva Sol" and copia[0]["entidad"] == "candidato"
    assert rgpd.copia(db, "eva@cand.com", OTRA)["connector_records"] == []
    hold = LegalHold(organization_id=ORG, created_by="u-con-42", case_reference="CASO-9", reason="r",
                     entity="registros_de_conector", field="correo", value="eva@cand.com", is_active=True)
    db.add(hold)
    db.commit()
    with pytest.raises((HTTPException, ErrorDeDominio)) as e:
        rgpd.exigir_sin_bloqueo_legal(db, "eva@cand.com", ORG)
    assert e.value.status_code == 409
    hold.is_active = False
    db.commit()
    assert rgpd.suprimir(db, "eva@cand.com", ORG) == {"erased": 1}
    db.commit()
    assert not rgpd.hay_datos(db, "eva@cand.com", ORG)


def test_tipo_de_retencion_registrado():
    from app.db.bloqueo_legal import TIPOS
    assert {"correo", "instance_id", "proveedor"} <= set(TIPOS["registros_de_conector"].campos)


# ── Salesforce: salida y bidireccional ────────────────────────────────────

SF = "https://acme.my.salesforce.com"


def _sf(db, regla="salesforce", direccion="bidirectional", **extra):
    return _instalar(db, "salesforce", {"instance_url": SF, "access_token": "sf-t", "conflictos": regla, **extra},
                     direccion=direccion)


def _opp(db, nombre, ext=None, etapa="proposal", importe=1000):
    from app.models.pipeline import Opportunity, OpportunityStage
    o = Opportunity(organization_id=ORG, code=f"OPP-{nombre}", name=nombre, client_name="C",
                    stage=OpportunityStage(etapa), expected_revenue=importe, external_id=ext)
    db.add(o)
    db.commit()
    return o


def test_salesforce_hace_los_tres_sentidos():
    from app.services import salesforce_service
    assert set(salesforce_service.SENTIDOS_IMPLEMENTADOS) == {"inbound", "outbound", "bidirectional"}


def test_salesforce_salida_crea_y_enlaza_y_actualiza(db):
    from app.services import salesforce_service as sf
    iid = _sf(db, direccion="outbound")
    nueva = _opp(db, "Nueva")
    _opp(db, "Enlazada", ext="006A", etapa="won", importe=5000)
    _opp(db, "Perdida", etapa="lost")
    http = Doble([("POST", r"/sobjects/Opportunity$", Resp(201, {"id": "006NEW", "success": True})),
                  ("PATCH", r"/sobjects/Opportunity/006A$", Resp(204, None))])
    r = sf.sincronizar_oportunidades(db, instance_id=iid, direction="outbound", org_id=ORG, http=http)
    assert r["ok"] and r["created_outbound"] == 1 and r["synced_outbound"] == 2
    db.refresh(nueva)
    assert nueva.external_id == "006NEW"
    cuerpo = http.llamadas_a("006A$")[0][2]["json"]
    assert cuerpo == {**cuerpo, "StageName": "Closed Won", "Amount": 5000.0, "Name": "Enlazada"}
    alta = http.llamadas_a(r"Opportunity$")[0][2]["json"]
    assert alta["StageName"] == "Proposal/Price Quote" and "CloseDate" in alta     # Salesforce la exige
    assert len(http.llamadas_a("Opportunity")) == 2                                  # la perdida no se crea
    assert _auditoria(db, "SYNC", iid)
    # Segunda pasada sin cambios locales: nada que enviar.
    r2 = sf.sincronizar_oportunidades(db, instance_id=iid, direction="outbound", org_id=ORG, http=Doble([]))
    assert r2["synced_outbound"] == 0 and r2["ok"]


@pytest.mark.parametrize("regla,ganador", [("salesforce", "salesforce"), ("contecflow", "contecflow"),
                                           ("mas_reciente", "salesforce")])
def test_salesforce_bidireccional_resuelve_conflictos(db, regla, ganador):
    from app.core.timeutil import utcnow
    from app.models.marketplace import IntegrationInstance
    from app.services import salesforce_service as sf
    iid = _sf(db, regla=regla, crear_en_salesforce="no")
    o = _opp(db, "Comun", ext="006C")
    inst = db.get(IntegrationInstance, iid)
    inst.last_sync_at = utcnow() - timedelta(hours=1)
    o.name = "Cambiada en contecflow"
    db.commit()
    db.refresh(o)
    despues = (utcnow() + timedelta(minutes=5)).strftime("%Y-%m-%dT%H:%M:%S.000+0000")
    registro = {"Id": "006C", "Name": "Cambiada en Salesforce", "Amount": 7, "StageName": "Negotiation/Review",
                "LastModifiedDate": despues}
    http = Doble([("GET", r"/query$", Resp(200, {"records": [registro], "done": True})),
                  ("PATCH", r"/sobjects/Opportunity/006C$", Resp(204, None))])
    r = sf.sincronizar_oportunidades(db, instance_id=iid, direction="bidirectional", org_id=ORG, http=http)
    assert r["conflicts"] == [{"codigo": "OPP-Comun", "nombre": "Cambiada en contecflow" if ganador == "contecflow"
                               else r["conflicts"][0]["nombre"], "ganador": ganador}]
    db.refresh(o)
    if ganador == "salesforce":
        assert o.name == "Cambiada en Salesforce" and not http.llamadas_a("006C$")
    else:
        assert o.name == "Cambiada en contecflow"
        assert http.llamadas_a("006C$")[0][2]["json"]["Name"] == "Cambiada en contecflow"
    assert "LastModifiedDate >" in http.llamadas_a("/query$")[0][2]["params"]["q"]
    auditado = json.loads(_auditoria(db, "SYNC", iid)[-1].new_values)
    assert auditado["conflictos"][0]["ganador"] == ganador and auditado["regla_de_conflicto"] == regla


def test_salesforce_resolver_conflicto_mas_reciente():
    from datetime import datetime, timezone
    from app.services.salesforce_service import resolver_conflicto
    a, b = datetime(2026, 12, 9, 10, tzinfo=timezone.utc), datetime(2026, 12, 9, 11, tzinfo=timezone.utc)
    assert resolver_conflicto("mas_reciente", a, b) == "contecflow"
    assert resolver_conflicto("mas_reciente", b, a) == "salesforce"
    assert resolver_conflicto("raro", a, b) == "salesforce"


def test_salesforce_renueva_el_token_tras_401_y_pagina(db):
    from app.models.marketplace import IntegrationInstance
    from app.services import salesforce_service as sf
    from app.services.marketplace_service import config_de_instancia
    iid = _sf(db, direccion="inbound", refresh_token="rt", client_id="cid", client_secret="cs")
    pagina1 = {"records": [{"Id": "0061", "Name": "Uno", "StageName": "Prospecting"}],
               "nextRecordsUrl": "/services/data/v57.0/query/01g-2000"}
    pagina2 = {"records": [{"Id": "0062", "Name": "Dos", "StageName": "Closed Won", "Account": {"Name": "ACME"}}]}
    http = Doble([("GET", r"/query$", [Resp(401, [{"errorCode": "INVALID_SESSION_ID"}]), Resp(200, pagina1)]),
                  ("GET", r"/query/01g-2000$", Resp(200, pagina2)),
                  ("POST", r"login.salesforce.com/services/oauth2/token$",
                   Resp(200, {"access_token": "sf-nuevo", "instance_url": SF}))])
    r = sf.sincronizar_oportunidades(db, instance_id=iid, direction="inbound", org_id=ORG, http=http)
    assert r["synced_inbound"] == 2 and r["ok"]
    assert http.llamadas_a("/query/01g")[0][2]["headers"]["Authorization"] == "Bearer sf-nuevo"
    assert config_de_instancia(db, db.get(IntegrationInstance, iid))["access_token"] == "sf-nuevo"


def test_salesforce_prueba_dice_si_puede_escribir(db):
    from app.services.conectores_marketplace import sincronizacion as s
    iid = _sf(db)
    http = Doble([("GET", r"/limits$", Resp(200, {})), ("GET", r"/query$", Resp(200, {"records": []})),
                  ("GET", r"/sobjects/Opportunity/describe$", Resp(200, {"createable": True, "updateable": True}))])
    r = s.probar(db, iid, ORG, http=http)
    assert r["ok"] and r["salida"] is True and r["verificado"] == "credencial_y_uso"


# ── Rutas ─────────────────────────────────────────────────────────────────

def test_rutas_configurar_probar_sincronizar_y_ver(client, admin_token, dev_token, db, monkeypatch):
    from app.services.conectores_marketplace import http as http_mod
    monkeypatch.setattr(http_mod, "cliente_para", lambda db, m: _bamboo([{"id": "1", "displayName": "Ana",
                                                                           "workEmail": "z@ej.com"}]))
    h = {"Authorization": f"Bearer {admin_token}"}
    r = client.post("/api/v1/integrations/instances", headers=h, json={
        "connector_slug": "bamboohr", "name": "BambooHR", "config": {"subdominio": "acme", "api_key": "k-api"}})
    assert r.status_code in (200, 201), r.text
    iid = r.json()["data"]["id"]
    r = client.get(f"/api/v1/integrations/instances/{iid}/config", headers=h)
    assert r.status_code == 200 and "k-api" not in r.text
    r = client.put(f"/api/v1/integrations/instances/{iid}/config", headers=h, json={"config": {"subdominio": "acme"}})
    assert r.status_code == 200
    r = client.post(f"/api/v1/integrations/instances/{iid}/test", headers=h)
    assert r.status_code == 200 and r.json()["data"]["ok"] is True
    r = client.post(f"/api/v1/integrations/instances/{iid}/sync", headers=h)
    assert r.status_code in (200, 202), r.text
    r = client.get(f"/api/v1/integrations/instances/{iid}/records?entidad=persona", headers=h)
    assert r.status_code == 200 and r.json()["data"]["items"][0]["nombre"] == "Ana"
    hd = {"Authorization": f"Bearer {dev_token}"}
    for metodo, ruta in (("get", "config"), ("put", "config"), ("post", "test"), ("post", "sync"), ("get", "records")):
        kw = {"json": {"config": {}}} if metodo == "put" else {}
        assert getattr(client, metodo)(f"/api/v1/integrations/instances/{iid}/{ruta}", headers=hd, **kw).status_code == 403


# ── Migración 279 ─────────────────────────────────────────────────────────

def _m279():
    ruta = REPO / "alembic" / "versions" / "279_conectores_del_marketplace_con_codigo.py"
    spec = importlib.util.spec_from_file_location("m279", ruta)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_migracion_279_sube_y_baja_en_sqlite(tmp_path):
    import sqlalchemy as sa
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    m = _m279()
    motor = sa.create_engine(f"sqlite:///{tmp_path / 'm279.db'}")
    with motor.begin() as cx:
        cx.execute(sa.text("CREATE TABLE integration_connectors (id VARCHAR(36) PRIMARY KEY, slug VARCHAR(50), "
                           "organization_id VARCHAR(36), is_active BOOLEAN, is_certified BOOLEAN, description TEXT, "
                           "auth_scheme VARCHAR(30))"))
        cx.execute(sa.text("CREATE TABLE integration_instances (id VARCHAR(36) PRIMARY KEY, connector_id VARCHAR(36), "
                           "sync_direction VARCHAR(20))"))
        cx.execute(sa.text("INSERT INTO integration_instances VALUES ('i1','4','bidirectional'), ('i2','1','outbound'), "
                           "('i3','99','bidirectional')"))
        cx.execute(sa.text("INSERT INTO integration_connectors VALUES "
                           "('1','workday',NULL,0,0,:wd,'api_key'), ('2','greenhouse',NULL,0,0,'cambiada','api_key'), "
                           "('3','workday','org-propia',0,0,'mía','api_key'), ('4','salesforce',NULL,1,1,:sf,'oauth2')"),
                   {"wd": m.CONECTORES["workday"][0], "sf": m.SALESFORCE_277})
        m.op = Operations(MigrationContext.configure(cx))

        def filas():
            return {r[0]: tuple(r[1:]) for r in cx.execute(sa.text(
                "SELECT id, is_active, is_certified, description, auth_scheme FROM integration_connectors"))}

        m.upgrade()
        m.upgrade()                                                  # idempotente
        f = filas()
        assert f["1"] == (1, 1, m.CONECTORES["workday"][1], "oauth2")
        assert f["2"][:3] == (1, 1, "cambiada")                       # descripción de la empresa: no se toca
        assert f["3"][:2] == (0, 0)                                   # el propio de una empresa no se toca
        assert f["4"][2] == m.SALESFORCE_AHORA
        assert "registros_de_conector" in sa.inspect(cx).get_table_names()
        sentidos = dict(cx.execute(sa.text("SELECT id, sync_direction FROM integration_instances")).all())
        assert sentidos == {"i1": "inbound", "i2": "inbound", "i3": "bidirectional"}   # otro conector: no se toca
        m.downgrade()
        f = filas()
        assert f["1"] == (0, 0, m.CONECTORES["workday"][0], "api_key") and f["4"][2] == m.SALESFORCE_277
        assert "registros_de_conector" not in sa.inspect(cx).get_table_names()
        m.upgrade()
        assert "registros_de_conector" in sa.inspect(cx).get_table_names()
