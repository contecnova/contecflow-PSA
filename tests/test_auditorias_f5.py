"""Auditorías F5: externos que ejecutan y autoevaluaciones por los portales (30-11-2026).

Docs: docs/AUDITORIAS.md §14. Lo crítico (escritos sin ejecutar; se ejecutan en la prueba general):
- el enlace del auditor externo: alcance mínimo (una auditoría o un plan), plazo con tope, revocación, solo la huella
  del token, el MISMO 401 para un token malo, caducado o revocado (sin enumeración), 404 fuera del alcance, código
  por correo opcional con intentos limitados y bloqueo, registro de cada acceso y acción;
- ejecuta con la ejecución común (respuestas, evidencias, firma, envío; el servidor reevalúa) y nadie de dentro la
  toma; la revisa una persona interna (hallazgos como F2);
- independencia (D14) y SoD: conflicto de interés con tipo independiente → 409; el auditado no concede el acceso;
- autoevaluaciones: se asignan a proveedores/clientes, solo ven lo suyo, responden y la empresa revisa; la del
  proveedor pasa a su evaluación de riesgo (D-19) una sola vez;
- multitenant, RGPD de externos, migración 236 (aditiva, autónoma, una cabeza), BPM, códigos, textos y pantallas.
"""
from __future__ import annotations

import importlib.util
import re
from datetime import timedelta
from pathlib import Path

import pytest

from app.core import timeutil
from tests.conftest import auth
from tests.test_auditorias_f2 import _plantilla_publicada, _preparar
from tests.test_certificaciones import _otra_empresa


pytestmark = pytest.mark.usefixtures("reloj_fijo")


REPO = Path(__file__).resolve().parents[1]
BASE = "/api/v1/auditorias"
PNG = (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4"
       b"\x89\x00\x00\x00\rIDATx\x9cc\xf8\xff\xff?\x00\x05\xfe\x02\xfe\xa7\x35\x81\x84\x00\x00\x00\x00IEND\xaeB`\x82")


def _org(db, user_id="admin-test-id"):
    from app.models.user import User
    return db.get(User, user_id).organization_id


def _auditor(db, *, conflictos=None, email="auditora@example.com"):
    from app.models.certificaciones import CertAuditor
    a = CertAuditor(organization_id=_org(db), nombre="Auditora Externa", email=email, activo=True,
                    independencia_declarada=True, nda_firmado_el=timeutil.today() - timedelta(days=1),
                    conflictos_interes=conflictos)
    db.add(a)
    db.commit()
    return a


def _auditoria(client, admin_token, pid, tipo="calidad", **extra):
    r = client.post(BASE, headers=auth(admin_token), json={"tipo": tipo, "plantilla_id": pid, **extra})
    assert r.status_code == 201, r.text
    return r.json()["data"]["id"]


def _enlace(client, admin_token, auditor_id, aid, **extra):
    r = client.post(f"{BASE}/accesos", headers=auth(admin_token),
                    json={"auditor_id": auditor_id, "auditoria_id": aid, "dias": 3, **extra})
    assert r.status_code == 201, r.text
    return r.json()["data"]


def _eventos(db, accion):
    from app.models.enterprise import AuditLog
    return db.query(AuditLog).filter(AuditLog.resource == "auditorias", AuditLog.action == accion).all()


# ── Enlace: conceder, alcance, ejecución común y registro ────────────────────

def test_auditor_externo_ejecuta_con_la_ejecucion_comun(client, db, admin_token, dev_token):
    from app.models.auditorias import AudAcceso, AudAuditoria, AudRespuesta
    _preparar(db)
    pid, _ = _plantilla_publicada(client, admin_token, "aud_f5_ext")
    aid = _auditoria(client, admin_token, pid)
    au = _auditor(db)
    d = _enlace(client, admin_token, au.id, aid)
    token = d["token"]
    assert d["url"] == f"/auditoria-externa/{token}" and d["modo"] == "ejecucion"
    x = db.get(AudAcceso, d["id"])
    assert x.token_hash != token and len(x.token_hash) == 64            # solo la huella
    a = db.get(AudAuditoria, aid)
    db.refresh(a)
    assert a.ejecutor_externo == "auditor" and a.externo_objeto_id == au.id
    # Nadie de dentro la toma.
    assert client.post(f"{BASE}/{aid}/empezar", headers=auth(admin_token), json={}).status_code == 409
    # Sin sesión: inicio, ficha, empezar, responder, firmar y enviar.
    r = client.get(f"{BASE}/externo/{token}")
    assert r.status_code == 200, r.text
    assert r.json()["data"]["requiere_codigo"] is False
    assert [x["id"] for x in r.json()["data"]["auditorias"]] == [aid]
    r = client.get(f"{BASE}/externo/{token}/auditorias/{aid}")
    assert r.status_code == 200 and "hallazgos" not in r.json()["data"]           # nada interno
    assert client.post(f"{BASE}/externo/{token}/auditorias/{aid}/empezar", json={}).status_code == 200
    lote = [{"pregunta": "pasillos", "valor": "ok", "clave_idempotencia": "f5-1"},
            {"pregunta": "etiquetas", "valor": "ok", "clave_idempotencia": "f5-2"}]
    for _ in range(2):
        r = client.put(f"{BASE}/externo/{token}/auditorias/{aid}/respuestas", json={"respuestas": lote})
        assert r.status_code == 200, r.text
    assert r.json()["data"]["evaluacion"]["nota"] == 100                          # reevalúa el servidor
    filas = db.query(AudRespuesta).filter(AudRespuesta.auditoria_id == aid).all()
    assert filas and all(f.respondida_por_externo == f"auditor:{au.id}" for f in filas)
    r = client.post(f"{BASE}/externo/{token}/auditorias/{aid}/firmas",
                    files={"fichero": ("firma.png", PNG, "image/png")})
    assert r.status_code == 200, r.text
    r = client.post(f"{BASE}/externo/{token}/auditorias/{aid}/enviar", json={})
    assert r.status_code == 200, r.text  # PENDIENTE 94: completa (nota 100) y firmada; un 422 sería un fallo
    assert _eventos(db, "SUBMIT")
    # Cada consulta, en el registro del acceso y en la auditoría encadenada.
    reg = client.get(f"{BASE}/accesos/{d['id']}/registro", headers=auth(admin_token)).json()["data"]
    assert {"vista", "auditoria"} <= {x["recurso"] for x in reg}
    assert _eventos(db, "START") and _eventos(db, "ANSWER") and _eventos(db, "EXTERNAL_READ")


def test_token_malo_caducado_o_revocado_es_el_mismo_401(client, db, admin_token, reloj_fijo):
    from app.models.auditorias import AudAcceso
    _preparar(db)
    pid, _ = _plantilla_publicada(client, admin_token, "aud_f5_401")
    aid = _auditoria(client, admin_token, pid)
    au = _auditor(db)
    d = _enlace(client, admin_token, au.id, aid)
    malo = client.get(f"{BASE}/externo/{'x' * 43}")
    assert malo.status_code == 401 and malo.json()["code"] == "aud_acceso_no_valido"
    assert client.post(f"{BASE}/accesos/{d['id']}/revocar", headers=auth(admin_token)).status_code == 200
    revocado = client.get(f"{BASE}/externo/{d['token']}")
    assert revocado.status_code == 401 and revocado.json()["code"] == "aud_acceso_no_valido"
    d2 = _enlace(client, admin_token, au.id, aid)
    x = db.get(AudAcceso, d2["id"])
    x.hasta = x.desde
    db.commit()
    reloj_fijo.avanzar(seconds=1)  # el reloj está quieto: sin esto «ahora» sigue siendo `hasta`
    caducado = client.get(f"{BASE}/externo/{d2['token']}")
    assert caducado.status_code == 401 and caducado.json()["code"] == "aud_acceso_no_valido"


def test_fuera_del_alcance_es_404_y_otra_empresa_no_se_ve(client, db, admin_token):
    _preparar(db)
    pid, _ = _plantilla_publicada(client, admin_token, "aud_f5_alc")
    aid = _auditoria(client, admin_token, pid)
    otra = _auditoria(client, admin_token, pid)
    d = _enlace(client, admin_token, _auditor(db).id, aid)
    assert client.get(f"{BASE}/externo/{d['token']}/auditorias/{otra}").status_code == 404
    from app.core.errores import ErrorDeDominio
    from app.services.auditorias import externos
    with pytest.raises(ErrorDeDominio) as e:
        externos.listar_accesos(db, _otra_empresa(db))
        externos.revocar(db, _otra_empresa(db), d["id"])
    assert e.value.status_code in (403, 404)


def test_modo_lectura_no_escribe(client, db, admin_token):
    _preparar(db)
    pid, _ = _plantilla_publicada(client, admin_token, "aud_f5_lec")
    aid = _auditoria(client, admin_token, pid)
    d = _enlace(client, admin_token, _auditor(db).id, aid, modo="lectura")
    assert client.get(f"{BASE}/externo/{d['token']}/auditorias/{aid}").status_code == 200
    r = client.post(f"{BASE}/externo/{d['token']}/auditorias/{aid}/empezar", json={})
    assert r.status_code == 403 and r.json()["code"] == "aud_acceso_solo_lectura"


def test_codigo_por_correo_intentos_y_bloqueo(client, db, admin_token, monkeypatch):
    from app.models.auditorias import AudAcceso
    from app.services.auditorias import externos
    _preparar(db)
    pid, _ = _plantilla_publicada(client, admin_token, "aud_f5_cod")
    aid = _auditoria(client, admin_token, pid)
    enviados = []
    monkeypatch.setattr(externos, "_correo", lambda db, org, para, idioma, clave, **p: enviados.append((clave, p)))
    d = _enlace(client, admin_token, _auditor(db).id, aid, exige_codigo=True)
    token = d["token"]
    r = client.get(f"{BASE}/externo/{token}")
    assert r.json()["data"]["requiere_codigo"] is True and "auditorias" not in r.json()["data"]
    assert client.get(f"{BASE}/externo/{token}/auditorias/{aid}").json()["code"] == "aud_codigo_necesario"
    assert client.post(f"{BASE}/externo/{token}/codigo").status_code == 200
    codigo = [p for c, p in enviados if c == "codigo"][-1]["codigo"]
    x = db.get(AudAcceso, d["id"])
    db.refresh(x)
    assert x.codigo_hash and codigo not in (x.codigo_hash or "")                  # solo la huella
    # Fallos hasta el tope de la empresa (5): bloqueo de 15 minutos.
    for _ in range(4):
        assert client.post(f"{BASE}/externo/{token}/codigo/verificar", json={"codigo": "000000x"}).status_code == 401
    r = client.post(f"{BASE}/externo/{token}/codigo/verificar", json={"codigo": "000000x"})
    assert r.status_code == 429 and r.json()["code"] == "aud_acceso_bloqueado"
    assert client.get(f"{BASE}/externo/{token}").status_code == 429
    db.refresh(x)
    x.bloqueado_hasta = None
    db.commit()
    client.post(f"{BASE}/externo/{token}/codigo")
    codigo = [p for c, p in enviados if c == "codigo"][-1]["codigo"]
    r = client.post(f"{BASE}/externo/{token}/codigo/verificar", json={"codigo": codigo})
    assert r.status_code == 200, r.text
    sesion = r.json()["data"]["sesion"]
    ok = client.get(f"{BASE}/externo/{token}/auditorias/{aid}", headers={"X-Sesion-Externa": sesion})
    assert ok.status_code == 200
    assert _eventos(db, "CODE_FAIL") and _eventos(db, "CODE_OK")


def test_independencia_y_sod(client, db, admin_token):
    from app.models.auditorias import AudAuditoria
    _preparar(db)
    pid, _ = _plantilla_publicada(client, admin_token, "aud_f5_sod")
    aid = _auditoria(client, admin_token, pid)
    r = client.post(f"{BASE}/accesos", headers=auth(admin_token),
                    json={"auditor_id": _auditor(db, conflictos="Fue consultor del área").id, "auditoria_id": aid})
    assert r.status_code == 409 and r.json()["code"] == "aud_externo_con_conflicto"
    # El auditado no concede el acceso a su propia auditoría (tipo con independencia).
    a = db.get(AudAuditoria, aid)
    a.auditado_id = "admin-test-id"
    db.commit()
    r = client.post(f"{BASE}/accesos", headers=auth(admin_token), json={"auditor_id": _auditor(db).id, "auditoria_id": aid})
    assert r.status_code == 403 and r.json()["code"] == "aud_sod_auditor_es_auditado"


def test_alcance_unico_y_plazo_maximo(client, db, admin_token):
    _preparar(db)
    au = _auditor(db)
    r = client.post(f"{BASE}/accesos", headers=auth(admin_token), json={"auditor_id": au.id})
    assert r.status_code == 422 and r.json()["code"] == "aud_alcance_unico"
    pid, _ = _plantilla_publicada(client, admin_token, "aud_f5_plazo")
    aid = _auditoria(client, admin_token, pid)
    client.patch(f"{BASE}/configuracion/externos", headers=auth(admin_token), json={"externos_max_dias": 5})
    r = client.post(f"{BASE}/accesos", headers=auth(admin_token), json={"auditor_id": au.id, "auditoria_id": aid, "dias": 10})
    assert r.status_code == 422 and r.json()["code"] == "aud_acceso_demasiado_largo"


def test_capacidades(client, db, dev_token, sub_token):
    assert client.post(f"{BASE}/accesos", headers=auth(dev_token), json={"auditor_id": "x", "auditoria_id": "y"}).status_code == 403
    assert client.post(f"{BASE}/autoevaluaciones", headers=auth(sub_token),
                       json={"destino": "proveedor", "ids": ["x"]}).status_code == 403
    assert client.patch(f"{BASE}/configuracion/externos", headers=auth(dev_token), json={}).status_code == 403


# ── Autoevaluaciones de proveedores (portal) y D-19 ──────────────────────────

def _proveedor_con_contacto(db, user_id="sub-test-id"):
    from app.models.enterprise import Subcontractor, SubcontractorWorker
    org = _org(db)
    sub = Subcontractor(organization_id=org, code="SUB-F5", name="Proveedor F5", is_active=True)
    db.add(sub)
    db.flush()
    db.add(SubcontractorWorker(organization_id=org, subcontractor_id=sub.id, user_id=user_id, name="Contacto",
                               supplier_portal=True, is_active=True))
    db.commit()
    return sub


def test_autoevaluacion_de_proveedor_por_el_portal_y_riesgo(client, db, admin_token, sub_token):
    from app.models.proveedores import SupplierRiskAssessment
    from app.services.auditorias import externos
    _preparar(db)
    sub = _proveedor_con_contacto(db)
    from app.services.formularios.plantillas import asegurar_biblioteca
    asegurar_biblioteca(db, _org(db))
    from app.models.formularios import FrmPlantilla
    p = db.query(FrmPlantilla).filter(FrmPlantilla.organization_id == _org(db),
                                      FrmPlantilla.clave == "autoevaluacion_proveedor").one()
    r = client.post(f"{BASE}/autoevaluaciones", headers=auth(admin_token),
                    json={"destino": "proveedor", "ids": [sub.id], "plantilla_id": p.id})
    assert r.status_code == 201, r.text
    aid = r.json()["data"]["creadas"][0]["id"]
    # El portal del proveedor solo ve lo suyo.
    lista = client.get("/api/v1/supplier-portal/autoevaluaciones", headers=auth(sub_token))
    # PENDIENTE 94: antes un 403 se saltaba; el contacto del portal lo crea `_proveedor_con_contacto`: debe entrar.
    assert lista.status_code == 200, lista.text
    assert [x["id"] for x in lista.json()["data"]] == [aid]
    assert client.post(f"/api/v1/supplier-portal/autoevaluaciones/{aid}/empezar", headers=auth(sub_token),
                       json={}).status_code == 200
    preguntas = ["certificacion_seguridad", "doble_factor", "incidentes", "minimo_acceso", "datos_en_ue",
                 "plan_continuidad", "alternativa", "cuentas_auditadas"]
    lote = [{"pregunta": k, "valor": "si" if i % 2 else "no"} for i, k in enumerate(preguntas)]
    assert client.put(f"/api/v1/supplier-portal/autoevaluaciones/{aid}/respuestas", headers=auth(sub_token),
                      json={"respuestas": lote}).status_code == 200
    # La propuesta de riesgo sale de las etiquetas de riesgo y la confirma una persona una sola vez.
    from app.models.auditorias import AudAuditoria
    a = db.get(AudAuditoria, aid)
    a.estado = "en_revision"
    db.commit()
    prop = client.get(f"{BASE}/{aid}/evaluacion-de-riesgo", headers=auth(admin_token)).json()["data"]
    assert set(prop["criterios"]) <= {"data_access", "criticality", "dependency", "financial", "location", "security"}
    assert prop["criterios"] and all(1 <= v <= 5 for v in prop["criterios"].values())
    r = client.post(f"{BASE}/{aid}/evaluacion-de-riesgo", headers=auth(admin_token), json={})
    assert r.status_code == 201, r.text
    assert db.query(SupplierRiskAssessment).filter(SupplierRiskAssessment.auditoria_id == aid).count() == 1
    assert client.post(f"{BASE}/{aid}/evaluacion-de-riesgo", headers=auth(admin_token), json={}).json()["code"] \
        == "aud_riesgo_ya_evaluado"
    assert externos.FAMILIAS_DE_PORTAL["proveedor"] == ("proveedor", "autoevaluacion")


def test_cliente_del_portal_solo_ve_lo_de_su_empresa_cliente(db):
    from app.core.errores import ErrorDeDominio
    from app.models.client_portal import ClientUser
    from app.services.auditorias import externos
    cu = ClientUser(organization_id=_org(db), client_org_id=None, full_name="Cliente", email="c@example.com")
    with pytest.raises(ErrorDeDominio) as e:
        externos.actor_de_cliente(cu)
    assert e.value.status_code == 403
    cu.client_org_id = "cliente-1"
    actor = externos.actor_de_cliente(cu)
    assert actor.bloqueo == "cliente:cliente-1" and actor.clave.startswith("cliente:cliente-1:")
    with pytest.raises(ErrorDeDominio) as e:
        externos.portal_auditoria(db, actor, "no-existe")
    assert e.value.status_code == 404


# ── RGPD, migración, BPM, códigos, textos y pantallas ────────────────────────

def test_rgpd_de_externos(db):
    from app.services.auditorias import externos
    assert externos.copia_rgpd(db, [], _org(db)) == {}
    informe = externos.suprimir_rgpd(db, ["cliente:nadie:nadie"], _org(db))
    # 01-12-2026 (migración 260): también borra la IP de sus consultas por enlace (tabla aparte).
    # PENDIENTE 37: también sus copias sin conexión (migración 274).
    assert set(informe) == {"respuestas", "evidencias", "auditorias", "held", "ips_de_consultas", "copias_sin_conexion"}
    fuente = (REPO / "app/services/cab_service/gdpr.py").read_text(encoding="utf-8")
    assert "externos_aud.suprimir_rgpd" in fuente and "externos_aud.copia_rgpd" in fuente


def _m236():
    spec = importlib.util.spec_from_file_location("m236", REPO / "alembic" / "versions" / "236_auditorias_f5.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_migracion_236_encadenada_autonoma_y_una_cabeza():
    m = _m236()
    assert m.revision == "236_auditorias_f5" and m.down_revision == "235_analitica_tipo_de_personal"
    fuente = (REPO / "alembic" / "versions" / "236_auditorias_f5.py").read_text(encoding="utf-8")
    assert "app.services" not in fuente and "app.models" not in fuente
    hijas = [p.name for p in (REPO / "alembic" / "versions").glob("*.py")
             if re.search(r'^down_revision\s*=\s*"235_analitica_tipo_de_personal"', p.read_text(encoding="utf-8"), re.M)]
    assert hijas == ["236_auditorias_f5.py"]
    import app.models  # noqa: F401
    from app.db.base import Base
    for tabla, cols in m.nombres_de_columnas().items():
        assert cols <= set(Base.metadata.tables[tabla].c.keys()), tabla
    assert "auditoria_id" in Base.metadata.tables["supplier_risk_assessments"].c


def test_migracion_236_sube_y_baja_en_sqlite(tmp_path):
    import sqlalchemy as sa
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    m = _m236()
    motor = sa.create_engine(f"sqlite:///{tmp_path / 'f5.db'}")
    with motor.begin() as cx:
        cx.execute(sa.text("CREATE TABLE aud_auditorias (id VARCHAR(36) PRIMARY KEY, organization_id VARCHAR(36))"))
        cx.execute(sa.text("CREATE TABLE aud_accesos (id VARCHAR(36) PRIMARY KEY)"))
        cx.execute(sa.text("CREATE TABLE supplier_risk_assessments (id VARCHAR(36) PRIMARY KEY)"))
        ctx = MigrationContext.configure(cx)
        m.op = Operations(ctx)
        m.upgrade()
        m.upgrade()                                   # idempotente
        cols = {c["name"] for c in sa.inspect(cx).get_columns("aud_auditorias")}
        assert {"ejecutor_externo", "externo_objeto_id", "bloqueada_por_externo"} <= cols
        m.downgrade()
        cols = {c["name"] for c in sa.inspect(cx).get_columns("supplier_risk_assessments")}
        assert "auditoria_id" not in cols


def test_bpm_codigos_textos_y_pantallas():
    from app.core.codigos_de_error import TODOS
    from app.core.procesos_de_modulo import PROCESOS_DE_MODULO
    from app.services.bpmn_process_service import PROCESS_CATALOGUE
    from app.services.textos_de_salida_auditorias import TEXTOS_AUDITORIAS
    claves = {p["key"]: p for p in PROCESS_CATALOGUE}
    assert len(claves["external_audit"]["steps"]) == 7 and len(claves["supplier_audit"]["steps"]) == 7
    assert {"external_audit", "supplier_audit"} <= set(PROCESOS_DE_MODULO["auditorias"])
    for c in ("aud_ejecucion_externa", "aud_acceso_no_valido", "aud_codigo_no_valido", "aud_acceso_bloqueado",
              "aud_riesgo_ya_evaluado", "aud_sin_criterios_de_riesgo"):
        assert c in TODOS
    for k in ("aud.correo.acceso_cuerpo", "aud.correo.codigo_cuerpo", "aud.correo.autoevaluacion_cuerpo",
              "aud.aviso.autoevaluacion"):
        assert set(TEXTOS_AUDITORIAS[k]) == {"es", "en", "fr", "de", "it", "pt", "pl", "zh"}
    fe = REPO / "frontend" / "src"
    for f in ("pages/auditorias/AuditorExternoPage.tsx", "components/auditorias/Externos.tsx",
              "components/auditorias/EjecutorExterno.tsx", "pages/portal-client/PortalAutoevaluaciones.tsx",
              "services/api/auditoriasExternos.ts"):
        assert (fe / f).exists(), f
    for lang in ("es", "en", "fr", "de", "it", "pt", "pl", "zh"):
        assert '"autoeval.titulo"' in (fe / "i18n" / "portal" / f"{lang}.ts").read_text(encoding="utf-8"), lang
