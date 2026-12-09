"""Certificar contecflow (propuesta de Certificaciones §5, fase 4; 29-11-2026).

- contenido del programa «contecflow como proveedor» (referencias a controles y rutas de evidencia);
- programa creado por la API: SOC 1, declaración con justificaciones y exclusiones, evidencias de cobertura,
  tareas de carencias; idempotente;
- exportación del registro de auditoría a SIEM (ECS y CEF) y su auditoría;
- registro de acciones del superadmin (filtro de quién y qué método);
- proceso de versión (`scripts/release.py`): versión, independencia del revisor y coautores;
- aviso de seguridad a clientes: solo superadmin;
- arreglo de `programas._medida` (las medidas tras `retencion_datos` no se calculaban).

Escritas sin ejecutar (la prueba general es al final de la ronda).
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

from tests.conftest import auth

RAIZ = Path(__file__).resolve().parent.parent
DATOS = RAIZ / "app" / "data" / "certificaciones"


def _release():
    spec = importlib.util.spec_from_file_location("release_contecflow", RAIZ / "scripts" / "release.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ── Contenido ───────────────────────────────────────────────────────────────

def test_contenido_del_programa_referencia_controles_y_rutas_que_existen():
    d = yaml.safe_load((DATOS / "contecflow_proveedor.yaml").read_text(encoding="utf8"))
    controles = {c["clave_comun"] for c in yaml.safe_load((DATOS / "controles.yaml").read_text(encoding="utf8"))}
    marcos = {m["clave"] for m in yaml.safe_load((DATOS / "marcos.yaml").read_text(encoding="utf8"))}
    assert {o["marco"] for o in d["programa"]["objetivos"]} == {"iso27001", "tisax", "nis2", "iec62443", "soc1"}
    assert {o["marco"] for o in d["programa"]["objetivos"]} - {"soc1"} <= marcos
    for obj in d["soc1"]["objetivos_de_control"]:
        assert set(obj["controles"]) <= controles, obj["id"]
    assert set(d["no_aplica"]) <= controles
    assert all(str(v).strip() for v in d["no_aplica"].values())
    for clave, cob in d["cobertura"].items():
        assert clave in controles, clave
        assert cob["estado"] in ("cubierto", "parcial", "implementado"), clave
        for ruta in cob["evidencia"]:
            assert (RAIZ / ruta).exists(), f"{clave}: {ruta}"
    claves = set()
    for c in d["carencias"]:
        assert c["estado"] in ("cubierta", "implementada", "pendiente"), c["clave"]
        assert set(c["controles"]) <= controles, c["clave"]
        assert c["clave"] not in claves
        claves.add(c["clave"])
        if c["estado"] == "pendiente":
            assert c.get("tamano") in ("grande", "pequena") and c["descripcion"].strip()
    assert {"siem", "pam-registro-superadmin", "vulnerabilidades-aviso", "desarrollo-seguro"} <= {
        c["clave"] for c in d["carencias"] if c["estado"] == "implementada"}


# ── Programa por la API ─────────────────────────────────────────────────────

def test_crear_programa_contecflow_idempotente(client, admin_token, db):
    from app.models.certificaciones import CertAplicabilidad, CertControlTarea, CertEvidencia, CertMarco
    cab = auth(admin_token)
    r = client.get("/api/v1/certificaciones/programas/contecflow", headers=cab)
    assert r.status_code == 200 and r.json()["data"]["existe"] is False
    r = client.post("/api/v1/certificaciones/programas/contecflow", headers=cab)
    assert r.status_code == 200, r.text
    d = r.json()["data"]
    assert d["nuevo"] is True
    pid = d["programa"]["id"]
    assert {o["marco"] for o in d["programa"]["objetivos"]} >= {"iso27001", "tisax", "nis2", "iec62443", "soc1"}
    # PENDIENTE 54 (09-12-2026): una tarea por carencia pendiente del yaml (antes se fijaba «>= 5»; al cerrar las
    # carencias del 54 quedan menos). Se mide contra el propio yaml.
    pendientes = [c for c in yaml.safe_load((RAIZ / "app/data/certificaciones/contecflow_proveedor.yaml").read_text(
        encoding="utf-8"))["carencias"] if c["estado"] == "pendiente"]
    assert d["resumen"]["filas"] > 100 and d["resumen"]["evidencias"] > 20
    assert d["resumen"]["tareas_creadas"] == len(pendientes) >= 1
    assert db.query(CertMarco).filter(CertMarco.clave == "soc1").count() == 1
    filas = db.query(CertAplicabilidad).filter(CertAplicabilidad.programa_id == pid).all()
    assert all(f.justificacion for f in filas)
    assert any(not f.aplica for f in filas)  # exclusiones motivadas
    assert db.query(CertEvidencia).filter(CertEvidencia.programa_id == pid,
                                          CertEvidencia.titulo.like("Cobertura del producto%")).count() == d["resumen"]["evidencias"]
    enlaces = db.query(CertControlTarea).count()
    # Segunda vez: no duplica nada.
    r2 = client.post("/api/v1/certificaciones/programas/contecflow", headers=cab)
    assert r2.status_code == 200 and r2.json()["data"]["nuevo"] is False
    assert r2.json()["data"]["resumen"]["evidencias"] == 0 and r2.json()["data"]["resumen"]["tareas_creadas"] == 0
    assert db.query(CertControlTarea).count() == enlaces
    assert client.get("/api/v1/certificaciones/programas/contecflow", headers=cab).json()["data"]["existe"] is True


def test_programa_contecflow_exige_gestionar(client, dev_token):
    assert client.post("/api/v1/certificaciones/programas/contecflow", headers=auth(dev_token)).status_code == 403


def test_aviso_de_seguridad_solo_superadmin(client, admin_token):
    r = client.post("/api/v1/certificaciones/contecflow/avisos-seguridad", headers=auth(admin_token),
                    json={"titulo": "Prueba", "gravedad": "alta"})
    assert r.status_code == 403


def test_aviso_de_seguridad_del_superadmin_llega_a_los_admins(client, superadmin_token, db):
    from app.models.enterprise import AuditLog
    r = client.post("/api/v1/certificaciones/contecflow/avisos-seguridad", headers=auth(superadmin_token),
                    json={"titulo": "Dependencia vulnerable", "gravedad": "alta", "version_corregida": "v1.4.1",
                          "referencia": "CVE-2026-0001"})
    assert r.status_code == 200, r.text
    assert r.json()["data"]["empresas"] >= 1
    assert db.query(AuditLog).filter(AuditLog.action == "NOTIFY", AuditLog.resource == "certificaciones").count() >= 1


# ── SIEM ────────────────────────────────────────────────────────────────────

def test_siem_ecs_y_cef_formato_y_auditoria(client, admin_token, db):
    from app.models.enterprise import AuditLog
    cab = auth(admin_token)
    r = client.get("/api/v1/enterprise/audit-log/siem?formato=ecs", headers=cab)
    assert r.status_code == 200
    lineas = [json.loads(x) for x in r.text.splitlines() if x.strip()]
    if lineas:
        assert {"@timestamp", "event", "user", "organization"} <= set(lineas[0])
        assert "old_values" not in json.dumps(lineas[0])
    ultimo = r.headers.get("X-Ultimo-Seq")
    r2 = client.get("/api/v1/enterprise/audit-log/siem", headers=cab,
                    params={"formato": "cef", **({"desde_seq": ultimo} if ultimo else {})})
    assert r2.status_code == 200
    for x in r2.text.splitlines():
        assert x.startswith("CEF:0|contecnova|contecflow|")
    assert db.query(AuditLog).filter(AuditLog.resource == "audit_siem", AuditLog.action == "EXPORT").count() >= 2
    assert client.get("/api/v1/enterprise/audit-log/siem?formato=xml", headers=cab).status_code == 422
    # La cadena global (acciones del superadmin) no es para un admin de empresa.
    assert client.get("/api/v1/enterprise/audit-log/siem?plataforma=true", headers=cab).status_code == 403


def test_cef_escapa_separadores():
    from datetime import datetime, timezone
    from app.models.enterprise import AuditLog
    from app.services.auditoria_siem import a_cef, a_ecs
    f = AuditLog(id="x", organization_id="o", user_id="u", user_name="Ana|B=C", action="UPDATE", resource="re|cur",
                 resource_id="1", old_values='{"a": 1}', new_values='{"b": "secreto"}',
                 metadata_='{"impersonated_by": "root"}', created_at=datetime(2026, 11, 29, tzinfo=timezone.utc),
                 seq=7, entry_hash="h")
    linea = a_cef(f)
    assert "re\\|cur" in linea and "suser=Ana|B\\=C" in linea and "cs6=root" in linea and "secreto" not in linea
    e = a_ecs(f)
    assert e["contecflow"]["changed_fields"] == ["a", "b"] and e["user"]["effective"]["id"] == "root"
    assert "secreto" not in json.dumps(e)


# ── Superadmin ──────────────────────────────────────────────────────────────

def test_registro_superadmin_ignora_lecturas_y_no_superadmins(monkeypatch):
    from app.services import accion_superadmin
    llamadas = []
    monkeypatch.setattr("app.db.session.SessionLocal", lambda: llamadas.append(1) or (_ for _ in ()).throw(RuntimeError()))
    peticion = SimpleNamespace(method="GET", url=SimpleNamespace(path="/api/v1/x"), headers={}, client=None,
                               state=SimpleNamespace())
    accion_superadmin.registrar(peticion, SimpleNamespace(is_superadmin=True, id="s", full_name="Root"))
    peticion.method = "POST"
    accion_superadmin.registrar(peticion, SimpleNamespace(is_superadmin=False, id="u", full_name="Ana"))
    assert llamadas == []
    # Un fallo al registrar no rompe la petición.
    accion_superadmin.registrar(peticion, SimpleNamespace(is_superadmin=True, id="s", full_name="Root"))
    assert llamadas == [1]


def test_peticion_del_superadmin_que_modifica_queda_auditada(client, superadmin_token, db, monkeypatch):
    from app.models.enterprise import AuditLog
    from tests.conftest import TestSession
    # El registro va en una sesión aparte (`SessionLocal()`); en los tests, sobre la base de los tests.
    monkeypatch.setattr("app.db.session.SessionLocal", TestSession)
    antes = db.query(AuditLog).filter(AuditLog.action == "SUPERADMIN_ACTION").count()
    client.post("/api/v1/certificaciones/contecflow/avisos-seguridad", headers=auth(superadmin_token),
                json={"titulo": "Registro", "gravedad": "baja"})
    db.expire_all()
    assert db.query(AuditLog).filter(AuditLog.action == "SUPERADMIN_ACTION").count() == antes + 1


# ── Proceso de versión ──────────────────────────────────────────────────────

def test_release_formato_de_version():
    rel = _release()
    assert rel.PATRON_VERSION.match("v1.4.0") and rel.PATRON_VERSION.match("v1.4.0-rc.1")
    assert not rel.PATRON_VERSION.match("1.4.0") and not rel.PATRON_VERSION.match("v1.4")


def test_release_independencia_del_revisor():
    rel = _release()
    commits = [{"sha": "a", "autor": "Ana", "email": "ana@x.com", "confirmado_por": "GitHub",
                "email_confirmado": "noreply@github.com", "asunto": "c", "coautores": [
                    {"nombre": "Claude", "email": "noreply@anthropic.com"}]},
               {"sha": "b", "autor": "Ana", "email": "ana@x.com", "confirmado_por": "Luis",
                "email_confirmado": "luis@x.com", "asunto": "d", "coautores": []}]
    assert rel.es_parte({"nombre": "Ana", "email": "ANA@x.com"}, commits)
    assert rel.es_parte({"nombre": "Luis", "email": "otro@x.com"}, commits)       # confirmó un commit
    assert rel.es_parte({"nombre": "Otra", "email": "noreply@anthropic.com"}, commits)  # coautora
    assert not rel.es_parte({"nombre": "Marta", "email": "marta@x.com"}, commits)
    correos, _ = rel.personas_del_rango(commits)
    assert "noreply@github.com" not in correos  # confirmador neutro de la forja


# ── Medidas automáticas ─────────────────────────────────────────────────────

def test_medidas_tras_retencion_se_calculan(db, admin_token):
    from app.models.user import User
    from app.services.certificaciones import programas
    org = db.query(User).filter(User.username == "admin").first().organization_id
    estado, medido = programas._medida(db, org, "inventario_activos_cmdb", {"controls": []})
    assert estado in ("pass", "attention") and "elementos" in medido
