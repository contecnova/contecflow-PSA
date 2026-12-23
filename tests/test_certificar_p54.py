"""PENDIENTE 54 (09-12-2026): certificar contecflow — elevación temporal (JIT), clasificación, cifrado en reposo con
KMS (con un KMS doble: la prueba con un KMS real es del usuario), cierre de periodos común y zonas y conductos.

Docs: docs/seguridad/elevacion_temporal.md, docs/seguridad/clasificacion_de_la_informacion.md,
docs/seguridad/cifrado_en_reposo.md, docs/CIERRE_DE_PERIODOS.md, docs/CMDB_ZONAS_Y_CONDUCTOS.md.
"""
from __future__ import annotations

import base64
import json
import os
from datetime import timedelta

import pytest

from app.core import timeutil
from app.core.errores import ErrorDeDominio
from app.models.enterprise import AuditLog
from app.models.user import User
from tests.conftest import auth


pytestmark = pytest.mark.usefixtures("reloj_fijo")


@pytest.fixture(autouse=True)
def _sesiones_aparte_en_la_base_de_los_tests(monkeypatch):
    """El registro de uso de la elevación y el cifrado abren su propia sesión (`SessionLocal()`): en los tests, la
    de los tests (como tests/test_certificar_contecflow_2026_11.py)."""
    from tests.conftest import TestSession
    monkeypatch.setattr("app.db.session.SessionLocal", TestSession)


def _usuario(db, nombre: str) -> User:
    return db.query(User).filter(User.username == nombre).first()


# ── 1. Elevación temporal (JIT) ───────────────────────────────────────────────

def test_jit_pedir_aprobar_usar_y_rastro(client, db, dev_token, admin_token):
    # Sin elevación, el empleado no ve las claves de cifrado.
    assert client.get("/api/v1/cifrado/claves", headers=auth(dev_token)).status_code == 403
    estado = client.get("/api/v1/pam/elevaciones", headers=auth(dev_token)).json()["data"]
    capacidades = [e["capacidad"] for e in estado["elevables"]]
    assert "cifrado.administrar" in capacidades and all(e["descripcion"] for e in estado["elevables"])
    assert not any(c.startswith("pam.") for c in capacidades)
    assert estado["puede_aprobar"] is False

    r = client.post("/api/v1/pam/elevaciones", headers=auth(dev_token),
                    json={"capacidades": ["cifrado.administrar"], "motivo": "Revisar la incidencia mayor", "minutos": 30})
    assert r.status_code == 200, r.text
    codigo = r.json()["data"]["codigo"]
    assert codigo.startswith("ELV-") and r.json()["data"]["estado"] == "pendiente"
    # Pendiente aún no da nada; y no se piden dos a la vez.
    assert client.get("/api/v1/cifrado/claves", headers=auth(dev_token)).status_code == 403
    r = client.post("/api/v1/pam/elevaciones", headers=auth(dev_token),
                    json={"capacidades": ["cifrado.administrar"], "motivo": "Otra petición distinta"})
    assert r.status_code == 409 and r.json()["code"] == "pam_ya_pendiente"
    # El solicitante no puede aprobar (no tiene pam.aprobar) — y el aprobador sí.
    assert client.post(f"/api/v1/pam/elevaciones/{codigo}/aprobar", headers=auth(dev_token), json={}).status_code == 403
    r = client.post(f"/api/v1/pam/elevaciones/{codigo}/aprobar", headers=auth(admin_token), json={"comentario": "ok"})
    assert r.status_code == 200, r.text
    assert r.json()["data"]["estado"] == "activa"

    # Con la elevación activa entra; la lectura queda en la cadena con el código.
    assert client.get("/api/v1/cifrado/claves", headers=auth(dev_token)).status_code == 200
    me = client.get("/api/v1/auth/me", headers=auth(dev_token)).json()
    assert "cifrado.administrar" in (me.get("capacidades") or me.get("data", {}).get("capacidades", []))
    db.expire_all()
    usos = db.query(AuditLog).filter(AuditLog.action == "ELEVATED_ACCESS").all()
    assert usos and json.loads(usos[-1].metadata_)["elevation"] == codigo
    assert json.loads(usos[-1].metadata_)["ruta"] == "/api/v1/cifrado/claves"
    acciones = {a for (a,) in db.query(AuditLog.action).filter(AuditLog.resource == "pam_elevaciones")}
    assert {"REQUEST", "APPROVE", "ELEVATED_ACCESS"} <= acciones

    # La da por acabada: ya no entra.
    r = client.post(f"/api/v1/pam/elevaciones/{codigo}/terminar", headers=auth(dev_token), json={})
    assert r.status_code == 200 and r.json()["data"]["estado"] == "caducada"
    assert client.get("/api/v1/cifrado/claves", headers=auth(dev_token)).status_code == 403


def test_jit_sod_y_caducidad_automatica(db):
    from app.models.pam import ElevacionDePrivilegios as E
    from app.services import pam
    admin = _usuario(db, "admin")
    dev = _usuario(db, "dev_test")
    ahora = timeutil.utcnow_aware()
    propia = E(organization_id=admin.organization_id, codigo="ELV-0901", user_id=admin.id,
               capacidades=["cifrado.administrar"], motivo="propia", minutos=10, estado="pendiente",
               solicitud_caduca_el=ahora + timedelta(hours=1))
    vieja = E(organization_id=dev.organization_id, codigo="ELV-0902", user_id=dev.id, capacidades=["cifrado.administrar"],
              motivo="vieja", minutos=10, estado="activa", solicitud_caduca_el=ahora,
              empieza_el=ahora - timedelta(minutes=20), caduca_el=ahora - timedelta(minutes=10))
    db.add_all([propia, vieja])
    db.commit()
    with pytest.raises(ErrorDeDominio) as exc:
        pam.decidir(db, admin, "ELV-0901", True, None)
    assert exc.value.code == "pam_sod_misma_persona"
    # Fuera de la ventana no cuenta aunque siga «activa», y la tarea la marca caducada con rastro.
    assert pam.elevacion_para(db, dev, "cifrado.administrar") is None
    pam.caducar(db, dev.organization_id)   # (decidir ya la pasó: caducar se llama al empezar)
    assert pam.caducar(db, dev.organization_id) == 0
    db.refresh(vieja)
    assert vieja.estado == "caducada"
    assert db.query(AuditLog).filter(AuditLog.action == "EXPIRE", AuditLog.resource_name == "ELV-0902").count() == 1


def test_jit_no_se_eleva_a_plataforma_ni_a_pam(client, dev_token):
    for capacidad in ("plataforma.empresas", "pam.aprobar"):
        r = client.post("/api/v1/pam/elevaciones", headers=auth(dev_token),
                        json={"capacidades": [capacidad], "motivo": "Intento de saltarse la SoD"})
        assert r.status_code == 422 and r.json()["code"] == "pam_capacidad_no_elevable"


# ── 3. Cifrado en reposo con un KMS doble ─────────────────────────────────────

class KMSDoble:
    """Envuelve con XOR y una marca; cuenta las llamadas (el KMS de la nube no guarda la DEK)."""
    llamadas = {"envolver": 0, "desenvolver": 0}

    def __init__(self, referencia):
        self.referencia = referencia or "doble"

    def envolver(self, dek: bytes) -> bytes:
        KMSDoble.llamadas["envolver"] += 1
        return b"DOBLE" + bytes(b ^ 0x5A for b in dek)

    def desenvolver(self, sobre: bytes) -> bytes:
        KMSDoble.llamadas["desenvolver"] += 1
        assert sobre.startswith(b"DOBLE")
        return bytes(b ^ 0x5A for b in sobre[5:])


@pytest.fixture
def kms_doble():
    from app.services.cifrado import proveedores, sobres
    proveedores.registrar("doble", KMSDoble)
    sobres.olvidar()
    yield KMSDoble
    proveedores._FABRICAS.pop("doble", None)
    sobres.olvidar()


def test_cifrado_alta_rotacion_secretos_ficheros_e_informe(client, db, admin_token, kms_doble, monkeypatch, tmp_path):
    from app.core.encryption import decrypt_value
    from app.db import cadena_auditoria
    from app.services.cifrado import cifrar_secreto, sobres
    admin = _usuario(db, "admin")
    org = admin.organization_id
    r = client.post("/api/v1/cifrado/claves", headers=auth(admin_token),
                    json={"proveedor": "doble", "referencia": "arn:aws:kms:eu-west-1:123456789012:key/abc-def"})
    assert r.status_code == 200, r.text
    assert r.json()["data"]["version"] == 1 and r.json()["data"]["referencia"].startswith("…")
    # Secreto: sobre de la empresa; decrypt_value lo abre; otra empresa no.
    valor = cifrar_secreto(db, org, "token-muy-secreto")
    assert valor.startswith("env1:") and "token-muy-secreto" not in valor
    assert decrypt_value(valor) == "token-muy-secreto"
    ajeno = valor.replace(f"env1:{org}:", "env1:otra-empresa-0000-0000-0000-000000000000:")
    with pytest.raises(ErrorDeDominio) as exc:
        sobres.descifrar_texto(ajeno)
    assert exc.value.code in ("kms_sobre_no_valido", "kms_clave_no_encontrada")
    # Ficheros del almacén local: se guardan cifrados y salen en claro.
    from app.services import s3_service
    monkeypatch.setattr(s3_service, "_LOCAL_UPLOAD_ROOT", tmp_path)
    almacen = s3_service.LocalFileStorage()
    clave, _ = almacen.upload_file(b"%PDF-1.4 prototipo", "a.pdf", "doc-1", 1, organization_id=org)
    assert (tmp_path / clave).read_bytes().startswith(sobres.CABECERA_FICHERO)
    assert almacen.get_file_bytes(clave) == b"%PDF-1.4 prototipo"
    # Rotación: v2 activa, v1 retirada pero sigue abriendo lo suyo; recifrar pasa el secreto a v2.
    r = client.post("/api/v1/cifrado/claves", headers=auth(admin_token), json={"proveedor": "doble"})
    assert r.json()["data"]["version"] == 2
    assert decrypt_value(valor) == "token-muy-secreto"
    assert sobres.recifrar_texto(valor, db).startswith(f"env1:{org}:2:")
    assert almacen.get_file_bytes(clave) == b"%PDF-1.4 prototipo"
    estado = client.get("/api/v1/cifrado/claves", headers=auth(admin_token)).json()["data"]
    assert [c["estado"] for c in estado["claves"]] == ["activa", "retirada"]
    assert all("dek" not in json.dumps(c) for c in estado["claves"])
    # Informe firmado y verificable sin acceso.
    doc = client.post("/api/v1/cifrado/informe", headers=auth(admin_token)).json()["data"]
    assert doc["version_activa"] == 2 and all(c["ok"] for c in doc["comprobacion"])
    assert cadena_auditoria.comprobar_firma(doc)
    doc["version_activa"] = 9
    assert not cadena_auditoria.comprobar_firma(doc)
    acciones = {a for (a,) in db.query(AuditLog.action).filter(AuditLog.resource == "claves_de_cifrado")}
    assert {"CREATE", "ROTATE", "VERIFY", "GENERATE"} <= acciones


def test_kms_local_con_clave_de_env(db, monkeypatch):
    from app.core.config import settings
    from app.services.cifrado import proveedores
    monkeypatch.setattr(settings, "KMS_LOCAL_MASTER_KEY", base64.b64encode(os.urandom(32)).decode())
    kms = proveedores.proveedor("local", None)
    dek = os.urandom(32)
    sobre = kms.envolver(dek)
    assert sobre != dek and kms.desenvolver(sobre) == dek
    anterior = settings.KMS_LOCAL_MASTER_KEY
    monkeypatch.setattr(settings, "KMS_LOCAL_MASTER_KEY", base64.b64encode(os.urandom(32)).decode())
    monkeypatch.setattr(settings, "KMS_LOCAL_MASTER_KEY_PREVIOUS", anterior)
    assert proveedores.proveedor("local", None).desenvolver(sobre) == dek
    monkeypatch.setattr(settings, "KMS_LOCAL_MASTER_KEY", "")
    with pytest.raises(ErrorDeDominio) as exc:
        proveedores.proveedor("local", None)
    assert exc.value.code == "kms_local_sin_clave"


# ── 2. Clasificación de la información y prototipos ───────────────────────────

def _proyecto_y_ticket(db, org: str, codigo: str = "PRJ-CLS-1"):
    from app.models.project import Project, ProjectStatus, ProjectType
    from app.models.service_desk._enums import TicketPriority, TicketStatus, TicketType
    from app.models.service_desk.tickets import Ticket
    p = Project(organization_id=org, code=codigo, name="Prototipo X", status=ProjectStatus.active,
                project_type=ProjectType.consulting)
    db.add(p)
    db.flush()
    t = Ticket(organization_id=org, number="TCK-CLS-1", ticket_type=TicketType.incident, title="Fallo en X",
               description="Detalle", status=TicketStatus.new, priority=TicketPriority.p3_medium, project_id=p.id)
    db.add(t)
    db.commit()
    return p, t


def test_clasificacion_catalogo_asignar_marca_prototipo_y_exportacion(client, db, admin_token):
    admin = _usuario(db, "admin")
    org = admin.organization_id
    p, t = _proyecto_y_ticket(db, org)
    niveles = client.get("/api/v1/clasificacion/niveles", headers=auth(admin_token)).json()["data"]
    assert [n["clave"] for n in niveles] == ["publico", "interno", "confidencial", "restringido"]
    # Nivel propio de prototipo sobre «restringido», que no se exporta.
    r = client.put("/api/v1/clasificacion/niveles/prototipo", headers=auth(admin_token),
                   json={"nombre": "Prototipo TISAX", "base": "restringido", "prototipo": True, "exportable": False})
    assert r.status_code == 200, r.text
    # El nivel D6 se personaliza (nombre), no se rebasa.
    r = client.put("/api/v1/clasificacion/niveles/interno", headers=auth(admin_token),
                   json={"nombre": "Uso interno", "base": "restringido"})
    assert r.json()["data"]["base"] == "interno"
    assert client.put("/api/v1/clasificacion/proyectos/PRJ-CLS-1", headers=auth(admin_token),
                      json={"nivel": "inexistente"}).json()["code"] == "clasificacion_nivel_no_valido"
    r = client.put("/api/v1/clasificacion/proyectos/PRJ-CLS-1", headers=auth(admin_token), json={"nivel": "prototipo"})
    assert r.status_code == 200 and r.json()["data"]["prototipo"] is True
    # Marca en el detalle y lectura registrada (TISAX).
    d = client.get(f"/api/v1/projects/{p.id}", headers=auth(admin_token)).json()["data"]
    assert d["marca_clasificacion"]["clave"] == "prototipo" and d["marca_clasificacion"]["efectiva"] == "restringido"
    db.expire_all()
    assert db.query(AuditLog).filter(AuditLog.action == "READ_PROTOTYPE", AuditLog.resource == "projects").count() == 1
    # El ticket hereda la base efectiva y el prototipo de su proyecto.
    d = client.get(f"/api/v1/sd/tickets/{t.id}", headers=auth(admin_token)).json()["data"]
    assert d["marca_clasificacion"]["efectiva"] == "restringido" and d["marca_clasificacion"]["prototipo"] is True
    # Exportación: el proyecto de prototipo no sale y la exclusión queda en la auditoría.
    r = client.get("/api/v1/analytics/exports/projects-csv", headers=auth(admin_token))
    assert r.status_code == 200, r.text
    assert "PRJ-CLS-1" not in r.text
    exportacion = db.query(AuditLog).filter(AuditLog.action == "EXPORT", AuditLog.resource == "projects").first()
    assert json.loads(exportacion.new_values)["excluidas_por_clasificacion"] == 1
    # En uso: no se borra.
    r = client.delete("/api/v1/clasificacion/niveles/prototipo", headers=auth(admin_token))
    assert r.status_code == 409 and r.json()["code"] == "clasificacion_nivel_en_uso"
    acciones = {a for (a,) in db.query(AuditLog.action).filter(AuditLog.resource.in_(("projects", "niveles_de_clasificacion")))}
    assert {"CREATE", "CLASSIFY", "READ_PROTOTYPE", "EXPORT"} <= acciones


def test_clasificacion_impide_ia_externa_en_tickets(client, db, admin_token, dev_token):
    admin = _usuario(db, "admin")
    p, t = _proyecto_y_ticket(db, admin.organization_id, "PRJ-CLS-2")
    client.put("/api/v1/clasificacion/tickets/TCK-CLS-1", headers=auth(admin_token), json={"nivel": "confidencial"})
    r = client.post(f"/api/v1/sd/tickets/{t.id}/ai-suggest", headers=auth(admin_token), json={})
    assert r.status_code == 409 and r.json()["code"] == "clasificacion_impide_ia"
    # Y un empleado sin `clasificacion.asignar` no cambia el nivel.
    r = client.put("/api/v1/clasificacion/tickets/TCK-CLS-1", headers=auth(dev_token), json={"nivel": "publico"})
    assert r.status_code == 403


# ── 4. Cierre de periodos común ───────────────────────────────────────────────

def _mes_pasado():
    hoy = timeutil.today()
    return (hoy.year, hoy.month - 1) if hoy.month > 1 else (hoy.year - 1, 12)


def _gasto(db, user, dia):
    from app.models.expenses import Expense
    return Expense(organization_id=user.organization_id, code=f"EXP-{dia.isoformat()}", user_id=user.id,
                   category="travel", description="Taxi", amount=10, expense_date=dia)


def test_cierre_bloquea_escrituras_y_reabre_con_sod(client, db, admin_token, hr_token):
    from datetime import date

    from app.models.billing_reports import Invoice, InvoiceStatus
    anio, mes = _mes_pasado()
    dia = date(anio, mes, 15)
    admin = _usuario(db, "admin")
    db.add(_gasto(db, admin, dia))
    factura = Invoice(organization_id=admin.organization_id, number="INV-CIERRE-1", issue_date=dia,
                      status=InvoiceStatus.draft)
    db.add(factura)
    db.commit()
    r = client.post("/api/v1/cierre/periodos", headers=auth(hr_token), json={"ambito": "gastos", "anio": anio, "mes": mes})
    assert r.status_code == 200, r.text
    client.post("/api/v1/cierre/periodos", headers=auth(hr_token), json={"ambito": "facturas", "anio": anio, "mes": mes})
    assert client.post("/api/v1/cierre/periodos", headers=auth(hr_token),
                       json={"ambito": "gastos", "anio": anio + 1, "mes": 12}).json()["code"] == "cierre_periodo_futuro"
    # Ni alta, ni cambio, ni baja en el mes cerrado, venga de donde venga (ORM directo).
    db.expire_all()
    db.add(_gasto(db, admin, date(anio, mes, 20)))
    with pytest.raises(ErrorDeDominio) as exc:
        db.flush()
    assert exc.value.code == "periodo_cerrado"
    db.rollback()
    from app.models.expenses import Expense
    g = db.query(Expense).filter(Expense.code == f"EXP-{dia.isoformat()}").first()
    g.amount = 99
    with pytest.raises(ErrorDeDominio):
        db.flush()
    db.rollback()
    # Cobrar una factura de un periodo cerrado sí se puede; cambiar su importe no.
    f = db.query(Invoice).filter(Invoice.number == "INV-CIERRE-1").first()
    f.status, f.paid_date = InvoiceStatus.paid, timeutil.today()
    db.commit()
    f.total = 1000
    with pytest.raises(ErrorDeDominio):
        db.flush()
    db.rollback()
    # Reapertura: la pide RRHH; quien la pide no aprueba; la aprueba el admin.
    r = client.post("/api/v1/cierre/reaperturas", headers=auth(hr_token),
                    json={"ambito": "gastos", "anio": anio, "mes": mes, "motivo": "Gasto mal imputado"})
    assert r.status_code == 200, r.text
    codigo = r.json()["data"]["codigo"]
    assert codigo.startswith("RPE-")
    assert client.post(f"/api/v1/cierre/reaperturas/{codigo}/aprobar", headers=auth(hr_token), json={}).status_code == 403
    r = client.post(f"/api/v1/cierre/reaperturas/{codigo}/aprobar", headers=auth(admin_token), json={"comentario": "ok"})
    assert r.status_code == 200 and r.json()["data"]["estado"] == "aprobada"
    db.expire_all()
    db.add(_gasto(db, admin, date(anio, mes, 21)))
    db.commit()
    acciones = {a for (a,) in db.query(AuditLog.action).filter(AuditLog.resource == "periodos_cerrados")}
    assert {"CLOSE", "REQUEST", "APPROVE", "REOPEN"} <= acciones
    estado = client.get("/api/v1/cierre/periodos", headers=auth(admin_token)).json()["data"]
    assert [p["ambito"] for p in estado["periodos"]] == ["facturas"] and estado["puede_aprobar"] is True


def test_cierre_sod_misma_persona_e_ingresos(client, db, admin_token):
    anio, mes = _mes_pasado()
    r = client.post("/api/v1/cierre/periodos", headers=auth(admin_token), json={"ambito": "ingresos", "anio": anio, "mes": mes})
    assert r.status_code == 200, r.text
    from app.models.revenue import RevenuePeriodClose
    assert db.query(RevenuePeriodClose).count() == 1
    # Reabrir desde ingresos ya no reabre: pide la reapertura.
    r = client.delete(f"/api/v1/revenue-recognition/period-closes/{anio}/{mes}", headers=auth(admin_token),
                      params={"motivo": "Revisión del contrato"})
    assert r.status_code == 200 and r.json()["data"]["pendiente"] is True
    codigo = r.json()["data"]["reapertura"]
    assert db.query(RevenuePeriodClose).count() == 1
    r = client.post(f"/api/v1/cierre/reaperturas/{codigo}/aprobar", headers=auth(admin_token), json={})
    assert r.status_code == 409 and r.json()["code"] == "cierre_sod_misma_persona"


# ── 5. Zonas y conductos (IEC 62443-3-2) ──────────────────────────────────────

def test_zonas_conductos_y_ci(client, db, admin_token, dev_token):
    from app.models.service_desk._enums import CIType
    from app.models.service_desk.cmdb import ConfigurationItem
    admin = _usuario(db, "admin")
    db.add(ConfigurationItem(organization_id=admin.organization_id, code="CI-PLC-1", name="PLC línea 1",
                             ci_type=CIType.server))
    db.commit()
    assert client.get("/api/v1/cmdb/zonas", headers=auth(dev_token)).status_code == 403
    r = client.put("/api/v1/cmdb/zonas/Z-OT", headers=auth(admin_token),
                   json={"name": "Planta (OT)", "sl_objetivo": {"iac": 3, "dc": 3}, "sl_alcanzado": {"iac": 2}})
    assert r.status_code == 200, r.text
    assert r.json()["data"]["sl_objetivo"]["iac"] == 3 and r.json()["data"]["sl_objetivo"]["uc"] == 2   # por defecto
    client.put("/api/v1/cmdb/zonas/Z-IT", headers=auth(admin_token), json={"name": "Oficina (IT)"})
    assert client.put("/api/v1/cmdb/zonas/Z-X", headers=auth(admin_token),
                      json={"name": "Mal", "sl_objetivo": {"iac": 7}}).json()["code"] == "cmdb_sl_no_valido"
    assert client.put("/api/v1/cmdb/zonas/conductos/C-1", headers=auth(admin_token),
                      json={"name": "Mismo", "origen": "Z-OT", "destino": "Z-OT"}).json()["code"] == "cmdb_conducto_misma_zona"
    r = client.put("/api/v1/cmdb/zonas/conductos/C-1", headers=auth(admin_token),
                   json={"name": "OT a IT", "origen": "Z-OT", "destino": "Z-IT", "protocolos": "OPC UA/4840", "cifrado": True})
    assert r.status_code == 200, r.text
    assert client.put("/api/v1/cmdb/zonas/cis/CI-PLC-1", headers=auth(admin_token), json={"zona": "Z-OT"}).status_code == 200
    d = client.get("/api/v1/cmdb/zonas", headers=auth(admin_token)).json()["data"]
    ot = next(z for z in d["zonas"] if z["code"] == "Z-OT")
    assert ot["cis"] == 1 and ot["brecha"]["iac"] == 1 and ot["brecha"]["dc"] == 3 and ot["cumple"] is False
    assert d["conductos"][0]["origen"] == "Z-OT" and d["conductos"][0]["destino_nombre"] == "Oficina (IT)"
    # Baja de la zona: el CI queda sin zona y el conducto de baja.
    assert client.delete("/api/v1/cmdb/zonas/Z-OT", headers=auth(admin_token)).status_code == 200
    d = client.get("/api/v1/cmdb/zonas", headers=auth(admin_token)).json()["data"]
    assert [z["code"] for z in d["zonas"]] == ["Z-IT"] and d["conductos"] == [] and d["cis_sin_zona"] >= 1
    acciones = {(r_, a) for r_, a in db.query(AuditLog.resource, AuditLog.action).filter(
        AuditLog.resource.in_(("cmdb_zonas", "cmdb_conductos", "sd_configuration_items")))}
    assert {("cmdb_zonas", "CREATE"), ("cmdb_conductos", "CREATE"), ("sd_configuration_items", "ZONE_ASSIGN"),
            ("cmdb_zonas", "DELETE")} <= acciones


def test_clasificacion_un_nivel_con_base_no_d6_no_tira_el_catalogo(db):
    """13-12-2026: un nivel propio con una base que no es D6 (dato corrupto de la demo) tiraba el catálogo y con él
    la ficha de cada ticket (500 en `index()`); ahora se ignora."""
    from app.models.clasificacion import NivelDeClasificacion
    from app.services import clasificacion
    org = _usuario(db, "admin").organization_id
    db.add(NivelDeClasificacion(organization_id=org, clave="corrupto", nombre="Corrupto", base="texto inventado"))
    db.flush()
    clasificacion._olvidar(db)
    claves = [n["clave"] for n in clasificacion.catalogo(db, org)]
    assert "corrupto" not in claves and claves[:4] == ["publico", "interno", "confidencial", "restringido"]
    assert clasificacion.marca(db, org, None)["base"] in claves
    db.rollback()
