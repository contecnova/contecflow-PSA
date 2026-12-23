"""Contecflow para FDE (PENDIENTE 75, migración 313). Ver docs/FDE.md.

Lo que se mide:
- privilegios: `fde.trabajo` (internos) y `fde.gestionar` (dirección y PM); cuenta ajena → 403;
- asignación y tarjeta de «Mis cuentas»;
- despliegue: credenciales solo como referencia al PAM (con secreto → 422) e historial por la cadena;
- valor entregado con mediciones e indicadores;
- del campo al producto: petición de campo → necesidad con peso → aceptada con épica nueva;
- activos: validar solo con gestión; incorporación por fases en orden; estancias sin solape y gastos por viaje;
- alerta de cuenta en rojo a líder y jefe (y resuelta al salir del rojo); foto del mes en la cadena;
- carrera: preparar es idempotente y deja el rol FDE con su menú `personalizado:FDE`;
- retención y bloqueo legal de las estancias.
"""
from __future__ import annotations

from datetime import date, timedelta

import pytest

from app.core import timeutil
from tests.conftest import auth

pytestmark = pytest.mark.usefixtures("reloj_fijo")

B = "/api/v1/fde"


def _usuario(db, username):
    from app.models.user import User
    return db.query(User).filter(User.username == username).first()


def _cliente(db, nombre="Acme Despliegue", con_proyecto=True):
    from app.models.clients import Client, ClientContact
    from app.models.project import Project
    c = Client(organization_id="1", name=nombre, is_active=True)
    db.add(c)
    db.flush()
    contacto = ClientContact(organization_id="1", client_id=c.id, full_name="Lucía Cliente")
    db.add(contacto)
    p = None
    if con_proyecto:
        p = Project(organization_id="1", code=f"FDE-{nombre[:3].upper()}", name=f"Implantación {nombre}",
                    project_type="consulting", status="active", client_id=c.id)
        db.add(p)
    db.commit()
    return c, contacto, p


def _asignar(client, token, user_id, client_id, papel="lider"):
    r = client.post(f"{B}/asignaciones", headers=auth(token),
                    json={"user_id": user_id, "client_id": client_id, "papel": papel})
    assert r.status_code == 200, r.text
    return r.json()["data"]


def test_privilegios(client, db, dev_token, sub_token, pm_token):
    assert client.get(f"{B}/cuentas", headers=auth(sub_token)).status_code == 403
    assert client.get(f"{B}/cuentas", headers=auth(dev_token)).status_code == 200
    assert client.get(f"{B}/asignaciones", headers=auth(dev_token)).status_code == 403
    assert client.get(f"{B}/asignaciones", headers=auth(pm_token)).status_code == 200
    assert client.post(f"{B}/perfil/preparar", headers=auth(dev_token)).status_code == 403


def test_asignacion_tarjeta_y_cuenta_ajena(client, db, dev_token, pm_token):
    c, _, _ = _cliente(db)
    otro, _, _ = _cliente(db, "Otra Cuenta")
    dev = _usuario(db, "dev_test")
    _asignar(client, pm_token, dev.id, c.id)
    r = client.get(f"{B}/cuentas", headers=auth(dev_token))
    cuentas = r.json()["data"]["cuentas"]
    assert [x["cliente"] for x in cuentas] == ["Acme Despliegue"]
    assert cuentas[0]["papel"] == "lider" and cuentas[0]["salud"]["color"]
    # Cuenta ajena: ni salud ni despliegues.
    assert client.get(f"{B}/cuentas/{otro.id}/salud", headers=auth(dev_token)).status_code == 403
    r = client.post(f"{B}/despliegues", headers=auth(dev_token), json={"client_id": otro.id, "nombre": "X"})
    assert r.status_code == 403
    assert "fde_sin_acceso_cuenta" in r.text
    assert client.get(f"{B}/cuentas/{c.id}/salud", headers=auth(dev_token)).status_code == 200


def test_despliegue_credenciales_e_historial(client, db, dev_token, pm_token):
    c, _, _ = _cliente(db)
    _asignar(client, pm_token, _usuario(db, "dev_test").id, c.id)
    h = auth(dev_token)
    for mala in ({"credenciales_ref": "password=hunter2"},
                 {"configuracion": {"api_key": "abc"}},
                 {"url": "https://user:clave@acme.example/app"}):
        r = client.post(f"{B}/despliegues", headers=h, json={"client_id": c.id, "nombre": "Pro", **mala})
        assert r.status_code == 422, (mala, r.text)
    r = client.post(f"{B}/despliegues", headers=h, json={
        "client_id": c.id, "nombre": "Producción Acme", "entorno": "pro", "version": "1.0.0",
        "credenciales_ref": "pam:acme/pro", "configuracion": {"region": "eu-west"}})
    assert r.status_code == 200, r.text
    codigo = r.json()["data"]["codigo"]
    assert codigo.startswith("DSP-")
    assert client.patch(f"{B}/despliegues/{codigo}", headers=h, json={"version": "1.1.0"}).status_code == 200
    ficha = client.get(f"{B}/despliegues/{codigo}", headers=h).json()["data"]
    versiones = [x["version"] for x in ficha["historial"]]
    assert versiones[:2] == ["1.1.0", "1.0.0"]
    assert ficha["historial"][0]["origen"] == "auditoria" and ficha["historial"][0]["anterior"] == "1.0.0"


def test_valor_e_indicadores(client, db, dev_token, pm_token):
    c, contacto, p = _cliente(db)
    _asignar(client, pm_token, _usuario(db, "dev_test").id, c.id)
    h = auth(dev_token)
    r = client.post(f"{B}/valor", headers=h, json={
        "client_id": c.id, "proyecto": p.code, "indicador": "Horas de conciliación al mes", "unidad": "h",
        "valor_partida": 120, "objetivo": 40, "fecha_comprometida": str(timeutil.today() + timedelta(days=90)),
        "responsable_contacto_id": contacto.id, "ahorro_anual": "18000.00"})
    assert r.status_code == 200, r.text
    codigo = r.json()["data"]["codigo"]
    assert client.post(f"{B}/valor/{codigo}/mediciones", headers=h, json={"valor": 60}).status_code == 200
    datos = client.get(f"{B}/valor", headers=h, params={"client_id": c.id}).json()["data"]
    res = datos["resultados"][0]
    assert res["codigo"] == codigo and res["progreso"] == 75.0
    assert "indicadores" in datos
    r = client.post(f"{B}/valor", headers=h, json={"client_id": c.id, "indicador": "x", "estado": "inventado"})
    assert r.status_code == 422


def test_del_campo_al_producto(client, db, dev_token, pm_token):
    c, _, p = _cliente(db)
    _asignar(client, pm_token, _usuario(db, "dev_test").id, c.id)
    r = client.post(f"{B}/peticiones", headers=auth(dev_token), json={
        "client_id": c.id, "titulo": "Exportar a SAP", "descripcion": "Necesitan el asiento diario"})
    assert r.status_code == 200, r.text
    pet = r.json()["data"]
    assert pet["origen"] == "campo" and pet["codigo"].startswith("FR-")
    # Agrupar y decidir es de gestión.
    assert client.post(f"{B}/necesidades", headers=auth(dev_token),
                       json={"titulo": "Conector SAP", "peticiones": [pet["codigo"]]}).status_code == 403
    r = client.post(f"{B}/necesidades", headers=auth(pm_token), json={
        "titulo": "Conector SAP", "descripcion": "Asientos", "urgencia": "alta", "peticiones": [pet["codigo"]]})
    assert r.status_code == 200, r.text
    nec = r.json()["data"]
    assert nec["peso"]["clientes"] == 1 and nec["peso"]["valor"] > 0
    r = client.post(f"{B}/necesidades/{nec['codigo']}/decision", headers=auth(pm_token),
                    json={"estado": "aceptada", "proyecto": p.code})
    assert r.status_code == 200, r.text
    assert r.json()["data"]["epica"]["proyecto"] == p.code
    lista = client.get(f"{B}/peticiones", headers=auth(dev_token), params={"origen": "campo"}).json()["data"]
    assert [x["codigo"] for x in lista] == [pet["codigo"]]


def test_activos_validar_solo_gestion(client, db, dev_token, pm_token):
    c, _, _ = _cliente(db)
    _asignar(client, pm_token, _usuario(db, "dev_test").id, c.id)
    r = client.post(f"{B}/activos", headers=auth(dev_token), json={"nombre": "Conector SAP", "tipo": "conector"})
    assert r.status_code == 200, r.text
    codigo = r.json()["data"]["codigo"]
    assert r.json()["data"]["estado"] == "borrador"
    assert client.patch(f"{B}/activos/{codigo}", headers=auth(dev_token), json={"estado": "validado"}).status_code == 403
    assert client.patch(f"{B}/activos/{codigo}", headers=auth(pm_token), json={"estado": "validado"}).status_code == 200
    r = client.post(f"{B}/activos/{codigo}/usos", headers=auth(dev_token), json={"client_id": c.id})
    assert r.status_code == 200, r.text
    assert r.json()["data"]["clientes"] == 1, r.text


def test_incorporacion_fases_en_orden(client, db, dev_token, pm_token):
    c, contacto, _ = _cliente(db)
    _asignar(client, pm_token, _usuario(db, "dev_test").id, c.id)
    h = auth(dev_token)
    r = client.post(f"{B}/incorporacion", headers=h, json={"client_id": c.id, "nombre": "ERP clientes",
                                                           "responsable_contacto_id": contacto.id})
    assert r.status_code == 200, r.text
    codigo = r.json()["data"]["codigo"]
    from app.models.fde import FASES_DE_INCORPORACION as F
    assert client.post(f"{B}/incorporacion/{codigo}/fases", headers=h, json={"fase": F[1]}).status_code == 422
    assert client.post(f"{B}/incorporacion/{codigo}/fases", headers=h, json={"fase": F[0]}).status_code == 200
    r = client.post(f"{B}/incorporacion/{codigo}/fases", headers=h, json={"fase": F[1]})
    assert r.status_code == 200 and r.json()["data"]["avance"] > 0


def test_estancias_solape_y_gastos(client, db, dev_token, pm_token):
    from app.models.expenses import Expense
    c, _, p = _cliente(db)
    dev = _usuario(db, "dev_test")
    _asignar(client, pm_token, dev.id, c.id)
    h = auth(dev_token)
    hoy = timeutil.today()
    r = client.post(f"{B}/estancias", headers=h, json={"client_id": c.id, "desde": str(hoy),
                                                       "hasta": str(hoy + timedelta(days=4)), "ubicacion": "Bilbao"})
    assert r.status_code == 200, r.text
    codigo = r.json()["data"]["codigo"]
    r = client.post(f"{B}/estancias", headers=h, json={"client_id": c.id, "desde": str(hoy + timedelta(days=2)),
                                                       "hasta": str(hoy + timedelta(days=6))})
    assert r.status_code == 409
    db.add(Expense(organization_id="1", code="EXP-9001", user_id=dev.id, category="travel", description="Hotel",
                   amount=300, expense_date=hoy + timedelta(days=1), trip=codigo, project_id=p.id))
    db.commit()
    ficha = client.get(f"{B}/estancias/{codigo}", headers=h).json()["data"]
    assert [g["codigo"] for g in ficha["gastos"]] == ["EXP-9001"] and ficha["gastos"][0]["por_viaje"]
    assert ficha["total_gastos"] == 300.0


def test_alerta_de_cuenta_en_rojo(client, db, pm_token, monkeypatch):
    from app.models.alert import Alert, AlertType
    from app.models.enterprise import AuditLog
    from app.services import alert_service
    from app.services.fde import salud
    c, _, _ = _cliente(db)
    dev, pm = _usuario(db, "dev_test"), _usuario(db, "pm_test")
    dev.manager_id = pm.id
    db.commit()
    _asignar(client, pm_token, dev.id, c.id)
    rojo = {"puntuacion": 30.0, "color": "rojo", "con_datos": True, "cobertura": 1.0,
            "componentes": {"incidencias": {"value": 10.0, "con_datos": True, "peso": 0.2}}}
    monkeypatch.setattr(salud, "calcular", lambda *_a, **_k: rojo)
    engine = alert_service.AlertEngine(db)
    assert salud.revisar_alertas(engine) == 2
    assert salud.revisar_alertas(engine) == 0      # sin duplicados
    abiertas = db.query(Alert).filter(Alert.alert_type == AlertType.fde_account_red,
                                      Alert.is_resolved.is_(False)).all()
    assert {a.user_id for a in abiertas} == {dev.id, pm.id}
    assert db.query(AuditLog).filter(AuditLog.resource == salud.RECURSO_FOTO,
                                     AuditLog.resource_id == c.id).count() == 1
    monkeypatch.setattr(salud, "calcular", lambda *_a, **_k: {**rojo, "puntuacion": 85.0, "color": "verde"})
    salud.revisar_alertas(engine)
    assert db.query(Alert).filter(Alert.alert_type == AlertType.fde_account_red,
                                  Alert.is_resolved.is_(False)).count() == 0


def test_carrera_y_menu_del_rol(client, db, admin_token, dev_token):
    r1 = client.post(f"{B}/perfil/preparar", headers=auth(admin_token))
    assert r1.status_code == 200, r1.text
    d1 = r1.json()["data"]
    assert d1["competencias"] > 0 and d1["cursos"] > 0 and d1["evaluacion"] == 1
    assert d1["rol_y_menu"] is not None
    d2 = client.post(f"{B}/perfil/preparar", headers=auth(admin_token)).json()["data"]
    assert (d2["competencias"], d2["cursos"], d2["evaluacion"]) == (0, 0, 0)
    from app.services.settings_service import menu_por_defecto as m
    assert m.clave_personalizada("FDE") == "personalizado:FDE"
    r = client.get(f"{B}/carrera", headers=auth(dev_token))
    assert r.status_code == 200 and r.json()["data"]["cursos"]


def test_estancias_con_retencion_y_bloqueo():
    from app.db.bloqueo_legal import TIPOS
    t = TIPOS["estancias_en_cliente"]
    assert t.campos == ("id", "user_id", "client_id")
    assert t.modelo().__tablename__ == "estancias_en_cliente"


def test_de_madrugada_la_asignacion_de_hoy_cuenta_en_la_zona_de_la_empresa(db, reloj_fijo, monkeypatch):
    """23-12-2026: a las 23:30 UTC en Madrid ya es mañana. El alta (en una petición) pone el día de la persona; la
    revisión de alertas (fuera de una petición) debe usar el de la empresa, no el UTC, o la cuenta no cuenta."""
    from datetime import UTC, datetime

    from app.core.config import settings
    from app.models.fde import AsignacionFde
    from app.services.fde import salud
    monkeypatch.setattr(settings, "DEFAULT_TIMEZONE", "Europe/Madrid")
    reloj_fijo.fijar(datetime(2026, 12, 22, 23, 30, tzinfo=UTC))
    c, _, _ = _cliente(db)
    dev = _usuario(db, "dev_test")
    db.add(AsignacionFde(organization_id="1", client_id=c.id, user_id=dev.id, papel="lider",
                         desde=date(2026, 12, 23)))
    db.commit()
    assert ("1", c.id) in salud._cuentas_vigentes(db)
