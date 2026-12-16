"""Auditorías F3: planificación recurrente, LPA y escalado (docs/AUDITORIAS.md §12).

Lo crítico:
- RRULE con `dateutil.rrule` (subconjunto validado, 422 `aud_rrule_no_valida`);
- programa `borrador → aprobado → en_curso → cerrado`; sus planes solo generan con el programa aprobado;
- generación idempotente por la clave de ocurrencia (único `uq_aud_auditorias_org_clave_plan`): «generar» dos
  veces no duplica; asignación por rotación que nunca pone al responsable del ámbito si el tipo exige
  independencia (D14) y salta las ausencias aprobadas;
- LPA: preguntas del banco copiadas a la auditoría (al azar o rotando), evaluadas con la lógica común como una
  sección más; cobertura por capa;
- escalado por reglas (vencida, acción vencida, NC mayor, nota roja): una vez por regla y objeto, aviso por el
  sistema común, registro encadenado, resolución al dejar de cumplirse;
- calendario y cumplimiento; capacidades (403) y aislamiento (404);
- migración 231 (una sola cabeza), tareas del worker, BPM, códigos de error, textos y pantallas.
"""
from __future__ import annotations

import importlib.util
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

from tests.conftest import auth
from tests.test_auditorias_f2 import _plantilla_publicada, _preparar
from tests.test_certificaciones import _otra_empresa

REPO = Path(__file__).resolve().parents[1]
BASE = "/api/v1/auditorias"
IDIOMAS = ("es", "en", "zh")


def _hoy():
    from app.core import timeutil
    return timeutil.today()


def _zona_de(usuario):
    from app.core import timeutil
    return timeutil.using_zone(timeutil.zone_for_user(usuario))


def _ambito(db, admin, responsable_id="pm-test-id", nombre="Línea 1"):
    from app.services.auditorias import datos
    a = datos.crear_ambito(db, admin, {"nombre": nombre, "nivel": "linea", "responsable_id": responsable_id})
    db.commit()
    return a


def _plan(client, token, **campos):
    r = client.post(f"{BASE}/planes", headers=auth(token), json={"nombre": "Plan diario", "tipo": "calidad", **campos})
    assert r.status_code == 201, r.text
    return r.json()["data"]


# ── Recurrencia ──────────────────────────────────────────────────────────────

def test_rrule_normaliza_y_rechaza_lo_que_no_es_de_dias():
    from app.core.errores import ErrorDeDominio
    from app.services.auditorias import recurrencia
    assert recurrencia.normalizar("rrule:byday=mo,we;freq=weekly") == "FREQ=WEEKLY;BYDAY=MO,WE"
    assert recurrencia.normalizar("") is None
    assert recurrencia.normalizar("FREQ=MONTHLY;BYMONTHDAY=-1;UNTIL=20271231T000000Z") == \
        "FREQ=MONTHLY;BYMONTHDAY=-1;UNTIL=20271231"
    for mala in ("FREQ=HOURLY", "FREQ=DAILY;BYHOUR=8", "BYDAY=MO", "FREQ=WEEKLY;BYDAY=XX", "FREQ=DAILY;COUNT=2;UNTIL=20270101",
                 "FREQ=MONTHLY;BYMONTHDAY=0", "FREQ=DAILY;INTERVAL=0", "nada"):
        with pytest.raises(ErrorDeDominio):
            recurrencia.normalizar(mala)
    fechas = recurrencia.ocurrencias("FREQ=WEEKLY;BYDAY=MO,TH", date(2026, 12, 1), date(2026, 12, 31),
                                     desde=date(2026, 12, 20))
    assert fechas == [date(2026, 12, 21), date(2026, 12, 24), date(2026, 12, 28), date(2026, 12, 31)]


def test_la_frecuencia_semilla_de_los_niveles_lpa_es_valida():
    from app.services.auditorias import catalogo, recurrencia
    for n in catalogo.cargar(forzar=True)["niveles"]:
        assert recurrencia.normalizar(n["frecuencia"]) is not None, n["nivel"]


# ── Programas y planes ───────────────────────────────────────────────────────

def test_programa_borrador_no_genera_y_aprobado_si(client, db, admin_token, pm_token):
    admin = _preparar(db)
    pid, _ = _plantilla_publicada(client, admin_token, clave="aud_f3_prog")
    r = client.post(f"{BASE}/programas", headers=auth(admin_token), json={"nombre": "Programa del año", "anio": _hoy().year})
    assert r.status_code == 201, r.text
    prog = r.json()["data"]
    assert prog["codigo"].startswith("PRA-") and prog["estado"] == "borrador" and prog["transiciones"] == ["aprobado"]
    plan = _plan(client, admin_token, plantilla_id=pid, programa_id=prog["id"], rrule="FREQ=DAILY", antelacion_dias=2,
                 auditores=["dev-test-id"])
    assert plan["codigo"].startswith("PLA-")
    r = client.post(f"{BASE}/planes/{plan['id']}/generar", headers=auth(admin_token))
    assert r.status_code == 409 and r.json()["code"] == "aud_plan_inactivo"
    # Transición no permitida.
    r = client.post(f"{BASE}/programas/{prog['id']}/estado", headers=auth(admin_token), json={"estado": "cerrado"})
    assert r.status_code == 409 and r.json()["code"] == "aud_transicion_no_permitida"
    # F6 (§15.4, SoD): quien propone el programa no lo aprueba; lo aprueba otra persona.
    r = client.post(f"{BASE}/programas/{prog['id']}/estado", headers=auth(pm_token), json={"estado": "aprobado"})
    assert r.status_code == 200 and r.json()["data"]["aprobado_por"]
    r = client.post(f"{BASE}/planes/{plan['id']}/generar", headers=auth(admin_token))
    assert r.status_code == 200, r.text
    assert r.json()["data"]["creadas"] >= 1
    assert client.get(f"{BASE}/programas/{prog['id']}", headers=auth(admin_token)).json()["data"]["estado"] == "en_curso"
    assert admin.organization_id


def test_generar_es_idempotente_y_asigna_por_rotacion_con_independencia(client, db, admin_token):
    from app.models.auditorias import AudAuditoria
    admin = _preparar(db)
    pid, _ = _plantilla_publicada(client, admin_token, clave="aud_f3_rot")
    amb = _ambito(db, admin, responsable_id="pm-test-id")
    # `calidad` exige independencia: el responsable del ámbito (pm) nunca audita su ámbito.
    plan = _plan(client, admin_token, plantilla_id=pid, rrule="FREQ=DAILY", antelacion_dias=3, ambito_ids=[amb.id],
                 auditores=["pm-test-id", "dev-test-id", "admin-test-id"], estrategia="rotacion", ventana_dias=1)
    r = client.post(f"{BASE}/planes/{plan['id']}/generar", headers=auth(admin_token))
    assert r.status_code == 200, r.text
    inf = r.json()["data"]
    assert inf["creadas"] == 4 and inf["saltadas"] == 0       # hoy y tres días más
    filas = db.query(AudAuditoria).filter(AudAuditoria.plan_id == plan["id"]).order_by(AudAuditoria.fecha_prevista).all()
    assert len(filas) == 4
    assert all(a.auditado_id == "pm-test-id" and a.auditor_usuario_id != "pm-test-id" for a in filas)
    assert {a.auditor_usuario_id for a in filas} == {"dev-test-id", "admin-test-id"}   # rota entre los libres
    assert all(a.estado == "asignada" and a.clave_plan.startswith(plan["id"]) for a in filas)
    assert all(a.ventana_hasta == a.fecha_prevista + timedelta(days=1) for a in filas)
    # Otra vez: nada nuevo (ya generado hasta la antelación).
    assert client.post(f"{BASE}/planes/{plan['id']}/generar", headers=auth(admin_token)).json()["data"]["creadas"] == 0
    # Y aunque se vuelva a pedir desde el principio, la clave de ocurrencia no deja duplicar.
    from app.models.auditorias import AudPlan
    from app.services.auditorias.planificacion import generar_plan
    p = db.get(AudPlan, plan["id"])
    p.generado_hasta = None
    with _zona_de(admin):   # como en la petición: «hoy» es el día de la persona, no el UTC
        r2 = generar_plan(db, p)
    db.commit()
    assert r2["creadas"] == 0 and r2["saltadas"] == 4
    assert db.query(AudAuditoria).filter(AudAuditoria.plan_id == plan["id"]).count() == 4


def test_la_clave_de_ocurrencia_es_unica_por_empresa(db):
    from sqlalchemy.exc import IntegrityError
    from app.models.auditorias import AudAuditoria
    from app.services.auditorias import catalogo
    admin = _preparar(db)
    org = admin.organization_id
    catalogo.asegurar_tipos(db, org)
    db.commit()
    for i in range(2):
        db.add(AudAuditoria(organization_id=org, origen="auditorias", codigo=f"AUD-9{i}00", tipo="calidad",
                            estado="planificada", clave_plan="plan-x:2027-01-01:-"))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_ausencia_aprobada_se_salta(db):
    from app.models.auditorias import AudPlan
    from app.models.resources import Absence, AbsenceStatus
    from app.services.auditorias.planificacion import elegir_auditor
    admin = _preparar(db)
    org = admin.organization_id
    dia = _hoy() + timedelta(days=1)
    db.add(Absence(organization_id=org, user_id="dev-test-id", type="vacation", status=AbsenceStatus.approved,
                   start_date=dia, end_date=dia, is_active=True))
    db.commit()
    plan = AudPlan(organization_id=org, codigo="PLA-9999", nombre="x", tipo="cinco_s", auditores=["dev-test-id", "pm-test-id"],
                   estrategia="fija", rotacion_indice=0)
    assert elegir_auditor(db, plan, dia, None) == "pm-test-id"
    assert elegir_auditor(db, plan, dia + timedelta(days=1), None) == "dev-test-id"


def test_plan_sin_recurrencia_ni_nivel_es_422_y_rrule_mala_tambien(client, db, admin_token):
    _preparar(db)
    r = client.post(f"{BASE}/planes", headers=auth(admin_token), json={"nombre": "x", "tipo": "calidad"})
    assert r.status_code == 422 and r.json()["code"] == "aud_plan_sin_recurrencia"
    r = client.post(f"{BASE}/planes", headers=auth(admin_token), json={"nombre": "x", "tipo": "calidad", "rrule": "FREQ=HOURLY"})
    assert r.status_code == 422 and r.json()["code"] == "aud_rrule_no_valida"
    r = client.post(f"{BASE}/planes/previsualizar", headers=auth(admin_token), json={"rrule": "FREQ=WEEKLY;BYDAY=FR", "n": 3})
    assert r.status_code == 200 and len(r.json()["data"]["fechas"]) == 3


def test_borrar_plan_con_auditorias_lo_desactiva(client, db, admin_token):
    _preparar(db)
    pid, _ = _plantilla_publicada(client, admin_token, clave="aud_f3_borrar")
    plan = _plan(client, admin_token, plantilla_id=pid, rrule="FREQ=DAILY", antelacion_dias=0)
    assert client.post(f"{BASE}/planes/{plan['id']}/generar", headers=auth(admin_token)).json()["data"]["creadas"] == 1
    r = client.delete(f"{BASE}/planes/{plan['id']}", headers=auth(admin_token))
    assert r.status_code == 200 and r.json()["data"] == {"borrado": False, "desactivado": True}
    plan2 = _plan(client, admin_token, plantilla_id=pid, rrule="FREQ=DAILY")
    assert client.delete(f"{BASE}/planes/{plan2['id']}", headers=auth(admin_token)).json()["data"]["borrado"] is True


# ── Calendario y cumplimiento ────────────────────────────────────────────────

def test_calendario_y_cumplimiento(client, db, admin_token, dev_token):
    from app.models.auditorias import AudAuditoria
    _preparar(db)
    pid, _ = _plantilla_publicada(client, admin_token, clave="aud_f3_cal")
    plan = _plan(client, admin_token, plantilla_id=pid, rrule="FREQ=DAILY", antelacion_dias=1, auditores=["dev-test-id"])
    client.post(f"{BASE}/planes/{plan['id']}/generar", headers=auth(admin_token))
    hoy = _hoy()
    f = {"desde": hoy.isoformat(), "hasta": (hoy + timedelta(days=10)).isoformat()}
    cal = client.get(f"{BASE}/calendario", headers=auth(admin_token), params=f).json()["data"]
    assert len(cal["auditorias"]) == 2
    assert any(p["plan_id"] == plan["id"] and p["virtual"] for p in cal["previstas"])     # aún sin generar
    # Sin gestionar: solo las suyas y sin previstas.
    cal_dev = client.get(f"{BASE}/calendario", headers=auth(dev_token), params=f).json()["data"]
    assert len(cal_dev["auditorias"]) == 2 and cal_dev["previstas"] == []
    # Una vencida (fecha pasada, sin hacer) y una hecha a tiempo.
    a1, a2 = db.query(AudAuditoria).filter(AudAuditoria.plan_id == plan["id"]).order_by(AudAuditoria.fecha_prevista).all()
    a1.fecha_prevista = a1.ventana_hasta = hoy - timedelta(days=3)
    a2.estado, a2.enviada_en = "cerrada", datetime.now(timezone.utc)
    db.commit()
    c = client.get(f"{BASE}/cumplimiento", headers=auth(admin_token),
                   params={"desde": (hoy - timedelta(days=30)).isoformat(), "hasta": (hoy + timedelta(days=30)).isoformat()}).json()["data"]
    assert c["total"]["vencida"] == 1 and c["total"]["a_tiempo"] == 1 and c["total"]["cumplimiento"] == 50
    assert c["grupos"][0]["clave"] == plan["id"]
    assert client.get(f"{BASE}/cumplimiento", headers=auth(admin_token), params={"agrupar": "otro"}).status_code == 422


# ── LPA ──────────────────────────────────────────────────────────────────────

def _plan_lpa(client, db, token, seleccion="aleatoria", n=2):
    from app.services.formularios.plantillas import asegurar_biblioteca
    admin = _preparar(db)
    asegurar_biblioteca(db, admin.organization_id)
    db.commit()
    lpa = next(p for p in client.get(f"{BASE}/catalogo", headers=auth(token)).json()["data"]["plantillas"] if p["clave"] == "lpa")
    niveles = client.get(f"{BASE}/niveles-lpa", headers=auth(token)).json()["data"]
    assert [x["nivel"] for x in niveles] == [1, 2, 3, 4]
    return _plan(client, token, nombre="LPA línea", tipo="lpa", plantilla_id=lpa["id"], nivel_lpa=1,
                 auditores=["dev-test-id"], banco_clave="lpa_proceso", banco_preguntas=n, banco_seleccion=seleccion,
                 rrule="FREQ=DAILY", antelacion_dias=2)


def test_lpa_copia_preguntas_del_banco_y_las_evalua_la_logica_comun(client, db, admin_token, dev_token):
    from app.models.auditorias import AudAuditoria
    plan = _plan_lpa(client, db, admin_token)
    assert client.post(f"{BASE}/planes/{plan['id']}/generar", headers=auth(admin_token)).json()["data"]["creadas"] == 3
    a = db.query(AudAuditoria).filter(AudAuditoria.plan_id == plan["id"]).order_by(AudAuditoria.fecha_prevista).first()
    copia = a.preguntas_banco
    assert copia["banco"] == "lpa_proceso" and copia["seleccion"] == "aleatoria" and len(copia["preguntas"]) == 2
    assert all(p["visible_si"] is None for p in copia["preguntas"])
    ficha = client.get(f"{BASE}/{a.id}", headers=auth(dev_token)).json()["data"]
    banco = [s for s in ficha["definicion"]["secciones"] if s["clave"].startswith("banco_lpa")]
    assert len(banco) == 1 and [p["clave"] for p in banco[0]["preguntas"]] == [p["clave"] for p in copia["preguntas"]]
    # Se responde como cualquier pregunta: la evaluación común la cuenta.
    assert client.post(f"{BASE}/{a.id}/empezar", headers=auth(dev_token), json={}).status_code == 200
    clave = copia["preguntas"][0]["clave"]
    r = client.put(f"{BASE}/{a.id}/respuestas", headers=auth(dev_token), json={"respuestas": [{"pregunta": clave, "valor": "nok"}]})
    assert r.status_code == 200, r.text
    assert r.json()["data"]["evaluacion"]["preguntas"][clave]["falla"] is True
    # Cambiar el banco no altera la auditoría hecha (copia).
    from app.models.formularios import FrmBanco, FrmPregunta
    b = db.query(FrmBanco).filter(FrmBanco.organization_id == a.organization_id, FrmBanco.clave == "lpa_proceso").first()
    db.query(FrmPregunta).filter(FrmPregunta.banco_id == b.id).delete()
    db.commit()
    db.refresh(a)
    assert len(a.preguntas_banco["preguntas"]) == 2


def test_lpa_rotativa_recorre_el_banco(client, db, admin_token):
    from app.models.auditorias import AudAuditoria
    plan = _plan_lpa(client, db, admin_token, seleccion="rotativa", n=1)
    client.post(f"{BASE}/planes/{plan['id']}/generar", headers=auth(admin_token))
    filas = db.query(AudAuditoria).filter(AudAuditoria.plan_id == plan["id"]).order_by(AudAuditoria.fecha_prevista).all()
    claves = [f.preguntas_banco["preguntas"][0]["clave"] for f in filas]
    assert len(claves) == 3 and len(set(claves)) == 3          # el banco sembrado tiene 3: una distinta cada vez


def test_niveles_lpa_crud_y_cobertura(client, db, admin_token, pm_token):
    _preparar(db)
    client.get(f"{BASE}/niveles-lpa", headers=auth(admin_token))
    nombres = {"es": "Calidad", "en": "Quality", "zh": "质量"}
    r = client.post(f"{BASE}/niveles-lpa", headers=auth(admin_token), json={"nivel": 5, "nombres": nombres,
                                                                           "frecuencia": "freq=monthly", "escala_a_nivel": 4})
    assert r.status_code == 201, r.text
    n5 = r.json()["data"]
    assert n5["frecuencia"] == "FREQ=MONTHLY"
    r = client.post(f"{BASE}/niveles-lpa", headers=auth(admin_token), json={"nivel": 5, "nombres": nombres})
    assert r.status_code == 409 and r.json()["code"] == "aud_nivel_repetido"
    assert client.post(f"{BASE}/niveles-lpa", headers=auth(admin_token),
                       json={"nivel": 6, "nombres": {"es": "x"}}).status_code == 422
    # Administrar: el PM (gestiona) no toca niveles.
    assert client.patch(f"{BASE}/niveles-lpa/{n5['id']}", headers=auth(pm_token), json={"rol": "pm"}).status_code == 403
    _plan(client, admin_token, tipo="lpa", nivel_lpa=5)
    r = client.delete(f"{BASE}/niveles-lpa/{n5['id']}", headers=auth(admin_token))
    assert r.status_code == 409 and r.json()["code"] == "aud_nivel_en_uso"
    cob = client.get(f"{BASE}/lpa/cobertura", headers=auth(admin_token)).json()["data"]
    assert {x["nivel"] for x in cob["niveles"]} >= {1, 2, 3, 4, 5}


# ── Escalado ─────────────────────────────────────────────────────────────────

def test_reglas_de_escalado_sembradas_y_editables(client, db, admin_token, pm_token):
    _preparar(db)
    reglas = client.get(f"{BASE}/reglas-escalado", headers=auth(admin_token)).json()["data"]
    assert {r["evento"] for r in reglas} == {"auditoria_vencida", "accion_vencida", "nc_mayor", "nota_roja"}
    assert all(set(r["nombres"]) >= set(IDIOMAS) for r in reglas)
    nueva = {"clave": "vencida_direccion", "nombres": {"es": "A dirección", "en": "To management", "zh": "给管理层"},
             "evento": "auditoria_vencida", "tras_horas": 120, "destino": "rol", "destino_valor": "admin",
             "condicion": {"familias": ["calidad"]}}
    assert client.post(f"{BASE}/reglas-escalado", headers=auth(pm_token), json=nueva).status_code == 403
    r = client.post(f"{BASE}/reglas-escalado", headers=auth(admin_token), json=nueva)
    assert r.status_code == 201, r.text
    assert client.post(f"{BASE}/reglas-escalado", headers=auth(admin_token), json=nueva).json()["code"] == "aud_regla_repetida"
    assert client.post(f"{BASE}/reglas-escalado", headers=auth(admin_token),
                       json={**nueva, "clave": "otra", "condicion": {"familias": ["inventada"]}}).status_code == 422
    assert client.post(f"{BASE}/reglas-escalado", headers=auth(admin_token),
                       json={**nueva, "clave": "otra2", "destino": "usuario", "destino_valor": None}).status_code == 422


def test_escalado_de_auditoria_vencida_una_vez_y_se_resuelve(client, db, admin_token):
    from app.models.auditorias import AudAuditoria, AudEscalado
    from app.models.enterprise import AuditLog
    from app.models.enterprise import Notification
    from app.services.auditorias import escalado
    admin = _preparar(db)
    org = admin.organization_id
    pid, _ = _plantilla_publicada(client, admin_token, clave="aud_f3_esc")
    a = client.post(BASE, headers=auth(admin_token), json={"tipo": "calidad", "plantilla_id": pid,
                                                           "auditor_usuario_id": "dev-test-id",
                                                           "fecha_prevista": (_hoy() - timedelta(days=5)).isoformat()}).json()["data"]
    momento = datetime.now(timezone.utc) + timedelta(hours=1)
    inf = escalado.evaluar(db, org, momento)
    assert inf["escalados"] >= 2          # 24 h al responsable y 72 h al nivel superior (sembradas)
    filas = db.query(AudEscalado).filter(AudEscalado.organization_id == org, AudEscalado.entidad_id == a["id"]).all()
    assert {f.evento for f in filas} == {"auditoria_vencida"} and sorted(f.nivel for f in filas) == [1, 2]
    assert all(f.destinatario_id == "admin-test-id" and f.detalle["codigo"] == a["codigo"] for f in filas)
    assert db.query(Notification).filter(Notification.user_id == "admin-test-id",
                                         Notification.resource == "auditorias").count() >= 1
    assert db.query(AuditLog).filter(AuditLog.resource == "auditorias", AuditLog.action == "ESCALATE").count() >= 2
    # Una vez por regla y objeto.
    assert escalado.evaluar(db, org, momento)["escalados"] == 0
    # Hecha: el escalado queda resuelto.
    au = db.get(AudAuditoria, a["id"])
    au.estado = "cerrada"
    db.commit()
    assert escalado.evaluar(db, org, momento)["resueltos"] == 2
    lista = client.get(f"{BASE}/escalados", headers=auth(admin_token), params={"solo_abiertos": True}).json()["data"]
    assert all(e["entidad_id"] != a["id"] for e in lista)


def test_escalado_respeta_el_interruptor_y_las_horas(client, db, admin_token):
    from app.models.auditorias import AudConfiguracion, AudEscalado
    from app.services.auditorias import escalado
    admin = _preparar(db)
    org = admin.organization_id
    pid, _ = _plantilla_publicada(client, admin_token, clave="aud_f3_horas")
    client.post(BASE, headers=auth(admin_token), json={"tipo": "calidad", "plantilla_id": pid,
                                                      "fecha_prevista": (_hoy() - timedelta(days=1)).isoformat()})
    # Vencida ayer: la regla de 72 h aún no toca (como mucho, la de 24 h).
    escalado.evaluar(db, org, datetime.now(timezone.utc))
    from app.models.auditorias import AudReglaEscalado
    r72 = db.query(AudReglaEscalado).filter(AudReglaEscalado.organization_id == org,
                                            AudReglaEscalado.clave == "auditoria_vencida_nivel_superior").one()
    assert db.query(AudEscalado).filter(AudEscalado.regla_id == r72.id).count() == 0
    r = client.patch(f"{BASE}/configuracion/planificacion", headers=auth(admin_token), json={"escalado_activo": False})
    assert r.status_code == 200 and r.json()["data"]["escalado_activo"] is False
    assert db.query(AudConfiguracion).filter(AudConfiguracion.organization_id == org).one().escalado_activo is False
    antes = db.query(AudEscalado).filter(AudEscalado.organization_id == org).count()
    assert escalado.evaluar(db, org, datetime.now(timezone.utc) + timedelta(days=10))["escalados"] == 0
    assert db.query(AudEscalado).filter(AudEscalado.organization_id == org).count() == antes


def test_las_reglas_de_la_empresa_se_cambian_y_mandan(db, client, admin_token, pm_token):
    from datetime import date
    from app.models.auditorias import AudAccion, AudAuditoria, AudHallazgo
    from app.services.auditorias import catalogo, hallazgos
    admin = _preparar(db)
    org, ruta = admin.organization_id, f"{BASE}/configuracion/planificacion"
    assert client.get(ruta, headers=auth(admin_token)).json()["data"]["dias_verificacion_eficacia"] == 30
    cambio = {"dias_verificacion_eficacia": 0, "firma_exigida": True, "proyecto_acciones_id": None}
    assert client.patch(ruta, headers=auth(pm_token), json=cambio).status_code == 403
    assert client.patch(ruta, headers=auth(admin_token), json={"dias_verificacion_eficacia": 366}).status_code == 422
    assert client.patch(ruta, headers=auth(admin_token), json={"proyecto_acciones_id": "de-otra"}).status_code == 404
    r = client.patch(ruta, headers=auth(admin_token), json=cambio)
    assert r.status_code == 200, r.text
    assert r.json()["data"]["firma_exigida"] is True and r.json()["data"]["planificador_activo"] is True
    catalogo.asegurar_tipos(db, org)
    a = AudAuditoria(organization_id=org, origen="auditorias", codigo="AUD-8101", tipo="calidad", estado="enviada")
    db.add(a)
    db.flush()
    h = AudHallazgo(organization_id=org, origen="auditorias", auditoria_id=a.id, codigo="HAL-8101", tipo="nc_mayor",
                    titulo="Pasillo", estado="abierto")
    db.add(h)
    db.flush()
    x = AudAccion(organization_id=org, origen="auditorias", hallazgo_id=h.id, clase="correctiva", plan="Despejar",
                  estado="abierta", responsable_id=admin.id)
    db.add(x)
    db.commit()
    hallazgos.marcar_hecha(db, admin, x.id)
    db.refresh(x)
    assert x.verificar_el == _hoy()   # sin espera: la verificación ya se puede hacer


def test_escalado_de_nc_mayor_y_nota_roja(db):
    from app.models.auditorias import AudAuditoria, AudEscalado, AudHallazgo
    from app.services.auditorias import catalogo, escalado
    admin = _preparar(db)
    org = admin.organization_id
    catalogo.asegurar_tipos(db, org)
    a = AudAuditoria(organization_id=org, origen="auditorias", codigo="AUD-8001", tipo="calidad", estado="enviada",
                     semaforo="rojo", nota=40, enviada_en=datetime.now(timezone.utc) - timedelta(hours=2),
                     responsable_id="admin-test-id", auditado_id="pm-test-id")
    db.add(a)
    db.flush()
    db.add(AudHallazgo(organization_id=org, origen="auditorias", auditoria_id=a.id, codigo="HAL-8001", tipo="nc_mayor",
                       titulo="Pasillo bloqueado", estado="abierto"))
    db.commit()
    escalado.evaluar(db, org, datetime.now(timezone.utc) + timedelta(minutes=5))
    eventos = {(e.evento, e.entidad, e.destinatario_id) for e in db.query(AudEscalado).filter(AudEscalado.organization_id == org)}
    assert ("nc_mayor", "hallazgo", "pm-test-id") in eventos            # destino: auditado
    assert any(ev == "nota_roja" and ent == "auditoria" for ev, ent, _ in eventos)


# ── Capacidades, aislamiento y GRC ───────────────────────────────────────────

def test_capacidades_y_aislamiento(client, db, admin_token, dev_token):
    _preparar(db)
    assert client.post(f"{BASE}/programas", headers=auth(dev_token), json={"nombre": "x"}).status_code == 403
    assert client.post(f"{BASE}/planes", headers=auth(dev_token), json={"nombre": "x", "tipo": "calidad"}).status_code == 403
    assert client.get(f"{BASE}/reglas-escalado", headers=auth(dev_token)).status_code == 403
    assert client.get(f"{BASE}/programas", headers=auth(dev_token)).status_code == 200
    prog = client.post(f"{BASE}/programas", headers=auth(admin_token), json={"nombre": "Mío"}).json()["data"]
    from app.services.auditorias import planificacion
    otra = _otra_empresa(db)
    from app.core.errores import ErrorDeDominio
    with pytest.raises(ErrorDeDominio) as e:
        planificacion.ver_programa(db, otra, prog["id"])
    assert e.value.status_code == 404
    assert planificacion.listar_programas(db, otra) == []


def test_rgpd_copia_incluye_escalados_y_planes(db):
    from app.models.auditorias import AudEscalado, AudPlan
    from app.services.auditorias import catalogo, rgpd
    admin = _preparar(db)
    org = admin.organization_id
    catalogo.asegurar_tipos(db, org)
    db.add(AudPlan(organization_id=org, codigo="PLA-7001", nombre="x", tipo="calidad", auditores=["dev-test-id"],
                   estrategia="fija", rotacion_indice=0))
    db.add(AudEscalado(organization_id=org, evento="nc_mayor", entidad="hallazgo", entidad_id="h1", nivel=1,
                       destinatario_id="dev-test-id", detalle={"codigo": "HAL-1"}))
    db.commit()
    c = rgpd.copia(db, "dev-test-id", org)
    assert c["audit_escalations"][0]["codigo"] == "HAL-1"
    assert c["audit_plans"][0] == {"codigo": "PLA-7001", "papel": "auditor"}
    from app.models.user import User
    inf = rgpd.suprimir(db, db.get(User, "dev-test-id"))
    assert inf["planes"] == 1


def test_retencion_conoce_los_escalados():
    from app.db.bloqueo_legal import TIPOS
    assert "auditoria_escalados" in TIPOS
    for idioma in IDIOMAS:
        assert "retencion_tipo_auditoria_escalados" in (REPO / f"frontend/src/i18n/langs/{idioma}.mjs").read_text(encoding="utf-8")


# ── Migración, worker, BPM, códigos, textos y pantallas ──────────────────────

def _m231():
    spec = importlib.util.spec_from_file_location("m231", REPO / "alembic" / "versions" / "231_auditorias_f3.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_migracion_231_encadenada_y_columnas_de_los_modelos():
    from app.db.base import Base
    import app.models  # noqa: F401
    m = _m231()
    assert m.revision == "231_auditorias_f3" and m.down_revision == "230_bitacoras_en_auditoria_comun"
    for tabla, columnas in m.nombres_de_columnas().items():
        assert columnas <= set(Base.metadata.tables[tabla].c.keys()), tabla
    for tabla, nombre, cols in m.INDICES_NUEVOS:
        ix = next(i for i in Base.metadata.tables[tabla].indexes if i.name == nombre)
        assert ix.unique and ix.columns.keys() == cols and cols[0] == "organization_id"
    src = (REPO / "alembic/versions/231_auditorias_f3.py").read_text(encoding="utf-8")
    assert "app.services" not in src and "app.models" not in src
    # Una sola cabeza: nadie más cuelga de la 230 salvo la 231 (o lo que venga después de ella).
    hijas_230 = [p.name for p in (REPO / "alembic/versions").glob("*.py")
                 if re.search(r'^down_revision\s*=\s*"230_bitacoras_en_auditoria_comun"', p.read_text(encoding="utf-8"), re.M)]
    assert hijas_230 == ["231_auditorias_f3.py"]


def test_migracion_231_sube_y_baja_en_sqlite():
    import sqlalchemy as sa
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    m = _m231()
    motor = sa.create_engine("sqlite://")
    with motor.begin() as conn:
        md = sa.MetaData()
        for t in ("aud_planes", "aud_auditorias", "aud_escalados", "aud_configuracion"):
            cols = [sa.Column("id", sa.String(36), primary_key=True), sa.Column("organization_id", sa.String(36))]
            if t == "aud_escalados":
                cols += [sa.Column("regla_id", sa.String(36)), sa.Column("entidad", sa.String(20)),
                         sa.Column("entidad_id", sa.String(36))]
            sa.Table(t, md, *cols)
        md.create_all(conn)
        ctx = MigrationContext.configure(conn)
        op = Operations(ctx)
        m.op = op
        m.upgrade()
        m.upgrade()                                   # idempotente
        cols = {c["name"] for c in sa.inspect(conn).get_columns("aud_auditorias")}
        assert {"preguntas_banco", "clave_plan", "aviso_previo_en"} <= cols
        m.downgrade()
        cols = {c["name"] for c in sa.inspect(conn).get_columns("aud_auditorias")}
        assert "clave_plan" not in cols


def test_tareas_del_worker_y_su_documentacion():
    from app.worker import celery_app
    beat = celery_app.conf.beat_schedule
    assert beat["auditorias-planificar"]["task"] == "app.worker.auditorias_planificar"
    assert beat["auditorias-escalar"]["task"] == "app.worker.auditorias_escalar"
    assert "app.worker.auditorias_planificar" in celery_app.tasks and "app.worker.auditorias_escalar" in celery_app.tasks
    doc = (REPO / "docs/WORKER_TASKS.md").read_text(encoding="utf-8")
    assert "`auditorias-planificar`" in doc and "`auditorias-escalar`" in doc
    src = (REPO / "app/worker.py").read_text(encoding="utf-8")
    assert '_por_organizacion("auditorias_planificar", planificar)' in src


def test_bpm_de_planificacion_lpa_y_escalado():
    from app.services.bpmn_process_service import PROCESS_CATALOGUE
    claves = {e["key"]: e for e in PROCESS_CATALOGUE}
    for k, pasos in (("audit_program", 8), ("layered_process_audit", 7), ("lpa_escalation", 7)):
        assert len(claves[k]["steps"]) == pasos, k
        for idioma in IDIOMAS:
            texto = (REPO / f"frontend/src/pages/bpm/catalogo/textosLineales/{idioma}.ts").read_text(encoding="utf-8")
            assert f'"{k}"' in texto, (k, idioma)
        assert f"id: '{k}'" in (REPO / "frontend/src/pages/bpm/catalogo/estructuraLineal.ts").read_text(encoding="utf-8")
    reglas = (REPO / "app/data/auditorias/reglas_escalado.yaml").read_text(encoding="utf-8")
    assert "proceso_bpm: lpa_escalation" in reglas


def test_codigos_de_error_y_avisos_en_tres_idiomas():
    import json
    from app.core.codigos_de_error import TODOS as CATALOGO
    from app.services.textos_de_salida_auditorias import TEXTOS_AUDITORIAS
    datos = json.loads((REPO / "scripts/codemods/errores_con_codigo/auditorias.json").read_text(encoding="utf-8"))
    for c in ("aud_rrule_no_valida", "aud_plan_sin_recurrencia", "aud_plan_inactivo", "aud_nivel_repetido",
              "aud_nivel_en_uso", "aud_regla_repetida"):
        assert set(datos["codigos"][c]) == set(IDIOMAS) and c in CATALOGO, c
    for q in ("aud_programa", "aud_plan", "aud_nivel_lpa", "aud_regla_escalado", "aud_escalado"):
        assert set(datos["que"][q]) == set(IDIOMAS), q
    for clave in ("aviso_previo", "escalado_auditoria_vencida", "escalado_accion_vencida", "escalado_nc_mayor",
                  "escalado_nota_roja"):
        for sufijo in ("", "_cuerpo"):
            assert set(TEXTOS_AUDITORIAS[f"aud.aviso.{clave}{sufijo}"]) == set(IDIOMAS)


def test_rutas_contadas_y_pantallas():
    src = (REPO / "tests/test_guardas_deniegan.py").read_text(encoding="utf-8")
    assert re.search(r"^RUTAS_ESPERADAS = \d+  # 30-11-2026 \(Auditorías F3", src, re.M) or "Auditorías F3" in src
    pagina = (REPO / "frontend/src/pages/auditorias/AuditoriasPage.tsx").read_text(encoding="utf-8")
    for pestana in ("'planificacion'", "'lpa'", "'escalado'"):
        assert pestana in pagina
    for comp in ("Planificacion", "Lpa", "Escalado"):
        texto = (REPO / f"frontend/src/components/auditorias/{comp}.tsx").read_text(encoding="utf-8")
        assert "from '../ui'" in texto and "style={{" not in texto
    for idioma in IDIOMAS:
        langs = (REPO / f"frontend/src/i18n/langs/{idioma}.mjs").read_text(encoding="utf-8")
        for k in ("pl_calendario", "lpa_cobertura", "esc_reglas", "pl_estrategia_rotacion", "esc_evento_nota_roja"):
            assert f"    {k}:" in langs, (idioma, k)


def test_endpoints_montados_antes_que_la_ficha():
    src = (REPO / "app/api/v1/endpoints/auditorias.py").read_text(encoding="utf-8")
    assert src.index("router.include_router(_planificacion.router)") < src.index('@router.get("/{auditoria_id}"')
