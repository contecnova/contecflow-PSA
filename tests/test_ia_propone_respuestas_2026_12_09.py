"""PENDIENTE 49 (09-12-2026): la IA PROPONE respuestas en la PIR y en la ejecución de auditorías.

Lo que se vigila:
- bloqueo explícito: nunca en evaluaciones de desempeño, actas ni formularios públicos (ni en otro uso que no sea
  `pir` o `auditoria`); ningún módulo de esos usos importa el servicio ni tiene rutas de IA, y en la interfaz el
  panel solo lo usan la ficha de PIR y el ejecutor de auditorías;
- nada se guarda al proponer; la persona acepta o edita y guarda por la ruta de siempre; la cadena de auditoría
  guarda qué propuso la IA (`IA_PROPUESTA`) y qué se aceptó o editó (`IA_DECISION`);
- punto único `call_ai` con la función del Hub (tope de gasto: si se agota, no hay propuesta ni rastro de una);
  regla D6 (lo confidencial sin IA local no sale); RGPD (finalidad IA: fuera quien tiene limitación);
- migración 281 ida y vuelta.
"""
from __future__ import annotations

import importlib.util
import json
import re
from pathlib import Path

import pytest

from tests.conftest import auth

RAIZ = Path(__file__).resolve().parents[1]
PIR = "/api/v1/pir"
AUD = "/api/v1/auditorias"


class _IA:
    def __init__(self, respuesta):
        self.respuesta, self.llamadas = respuesta, []

    def __call__(self, db, messages, system=None, **kw):
        self.llamadas.append({"messages": messages, "system": system, **kw})
        return self.respuesta if isinstance(self.respuesta, str) else json.dumps(self.respuesta)


def _ia(monkeypatch, respuesta):
    doble = _IA(respuesta)
    monkeypatch.setattr("app.services.ai_provider_service.call_ai", doble)
    return doble


def _cadena(db, accion, recurso):
    from app.models.enterprise import AuditLog
    return [json.loads(x.metadata_ or "{}") for x in db.query(AuditLog).filter(
        AuditLog.action == accion, AuditLog.resource == recurso).order_by(AuditLog.created_at).all()]


# ── Bloqueo por uso (vigilantes) ─────────────────────────────────────────────

def test_solo_pir_y_auditorias_nunca_desempeno_actas_ni_publicos():
    from app.models.formularios import USOS
    from app.services.formularios import ia_respuestas
    assert set(ia_respuestas.USOS_CON_IA) == {"pir", "auditoria"}
    assert {"desempeno", "acta", "publico"} <= set(ia_respuestas.USOS_SIN_IA)
    assert not set(ia_respuestas.USOS_SIN_IA) & set(ia_respuestas.USOS_CON_IA)
    for uso in USOS:
        if uso in ia_respuestas.USOS_CON_IA:
            ia_respuestas.exigir_uso(uso)
            continue
        with pytest.raises(Exception) as e:
            ia_respuestas.exigir_uso(uso)
        assert getattr(e.value, "status_code", None) == 403, uso


def test_proponer_en_un_uso_prohibido_no_llama_a_la_ia(db, monkeypatch):
    from app.services.formularios import ia_respuestas
    doble = _ia(monkeypatch, {})
    defi = {"secciones": [{"clave": "s", "preguntas": [{"clave": "a", "tipo": "texto_corto"}]}]}
    for uso in ("desempeno", "acta", "publico"):
        with pytest.raises(Exception) as e:
            ia_respuestas.proponer(db, None, uso=uso, org="1", definicion=defi, respuestas={}, contexto="x",
                                   clasificacion="interno", idioma="es", modulo_ia="pir", recurso="x", ident="1",
                                   nombre=None)
        assert getattr(e.value, "status_code", None) == 403
    assert doble.llamadas == []


def test_vigilante_nadie_mas_usa_el_servicio_ni_tiene_rutas_de_ia():
    permitidos = {"app/services/formularios/ia_respuestas.py", "app/services/pir/ia.py", "app/services/pir/servicio.py",
                  "app/services/auditorias/ia.py", "app/services/auditorias/ejecucion.py"}
    # 10-12-2026 (PENDIENTE 62): `as_posix()` para que las rutas casen también en Windows.
    usan = {p.relative_to(RAIZ).as_posix() for p in (RAIZ / "app").rglob("*.py")
            if "ia_respuestas" in p.read_text(encoding="utf-8")}
    assert usan == permitidos, usan - permitidos
    from app.main import app
    rutas = [getattr(r, "path", "") for r in app.routes]
    assert sorted(r for r in rutas if r.endswith("/ia/respuestas")) == [
        "/api/v1/auditorias/{auditoria_id}/ia/respuestas", "/api/v1/pir/{pir_id}/ia/respuestas"]
    for r in rutas:
        if re.search(r"desempen|evaluaciones|/actas?\b|/acta/|public", r):
            assert "/ia" not in r, r
    # Interfaz: el panel común solo en la ficha de PIR y en el ejecutor de auditorías.
    src = RAIZ / "frontend" / "src"
    panel = {p.relative_to(src).as_posix() for p in src.rglob("*.tsx")
             if "RespuestasConIa" in p.read_text(encoding="utf-8") and p.name != "RespuestasConIa.tsx"
             and "__tests__" not in p.parts}
    assert panel == {"components/pir/FichaDePir.tsx", "components/auditorias/Ejecutor.tsx"}, panel


# ── PIR ──────────────────────────────────────────────────────────────────────

def _pir(db, client, admin_token, ia_activada=True):
    from tests.test_pir import _cambio, _config, _usuario
    admin = _usuario(db, "admin-test-id")
    _config(db, org=admin.organization_id, ia_activada=ia_activada)
    ch = _cambio(db, org=admin.organization_id, implementation_plan="Ventana del sábado; sin parada.")
    r = client.post(PIR, headers=auth(admin_token), json={"origen_tipo": "change", "origen_id": ch.id})
    assert r.status_code in (200, 201), r.text
    return r.json()["data"]


PROPUESTA_PIR = {
    "c_objetivos": {"valor": "si", "comentario": "Se cumplió el plan", "motivo": "Resultado global éxito"},
    "c_ventana": {"valor": "quizá", "motivo": "no vale"},                                  # opción inexistente
    "p_bien": {"valor": "La ventana del sábado sin parada", "motivo": "plan de implantación"},
    "otra": {"valor": "x"},                                                             # no es de la lista
}


def test_pir_apagada_por_defecto(db, client, admin_token, monkeypatch):
    doble = _ia(monkeypatch, PROPUESTA_PIR)
    p = _pir(db, client, admin_token, ia_activada=False)
    assert p["permisos"]["ia_proponer"] is False
    r = client.post(f"{PIR}/{p['id']}/ia/respuestas", headers=auth(admin_token), json={})
    assert r.status_code == 409 and r.json().get("code") == "pir_ia_desactivada"
    assert doble.llamadas == []


def test_pir_propone_sin_guardar_y_la_cadena_dice_que_se_acepto(db, client, admin_token, monkeypatch):
    doble = _ia(monkeypatch, PROPUESTA_PIR)
    p = _pir(db, client, admin_token)
    assert p["permisos"]["ia_proponer"] is True
    antes = client.get(f"{PIR}/{p['id']}", headers=auth(admin_token)).json()["data"]["formulario"]["respuestas"]
    r = client.post(f"{PIR}/{p['id']}/ia/respuestas", headers=auth(admin_token), json={"idioma": "es"})
    assert r.status_code == 200, r.text
    d = r.json()["data"]
    por = {x["pregunta"]: x for x in d["propuestas"]}
    assert set(por) == {"c_objetivos", "p_bien"} and d["descartadas"] == 2 and d["token"]
    assert por["c_objetivos"]["comentario"] == "Se cumplió el plan", "criterios llevan comentario"
    assert por["p_bien"]["comentario"] is None, "las preguntas abiertas no tienen comentario en la pantalla"
    # Punto único y función del Hub; sin nombres de personas en lo que se manda.
    [llamada] = doble.llamadas
    assert llamada["module"] == "pir" and llamada["organization_id"]
    assert "Ventana del sábado" in llamada["messages"][0]["content"]
    # No se guardó nada del formulario.
    despues = client.get(f"{PIR}/{p['id']}", headers=auth(admin_token)).json()["data"]["formulario"]["respuestas"]
    assert despues == antes
    # La cadena: valor de lo cerrado y huella de todo (el texto libre, solo la huella).
    [prop] = _cadena(db, "IA_PROPUESTA", "pir")
    assert prop["uso"] == "pir" and prop["local"] is False
    assert prop["preguntas"]["c_objetivos"]["valor"] == "si" and "valor" not in prop["preguntas"]["p_bien"]
    # La persona acepta «objetivos» tal cual y edita «bien»; guarda por la ruta de siempre.
    resp = {"c_objetivos": {"valor": "si", "comentario": "Se cumplió el plan"}, "p_bien": {"valor": "Lo escribí yo"}}
    r = client.patch(f"{PIR}/{p['id']}", headers=auth(admin_token),
                     json={"respuestas": resp, "ia": {"token": d["token"], "preguntas": ["c_objetivos", "p_bien"]}})
    assert r.status_code == 200, r.text
    [dec] = _cadena(db, "IA_DECISION", "pir")
    assert dec["propuesta_id"] == prop["propuesta_id"]
    assert dec["aceptadas"] == ["c_objetivos"] and dec["editadas"] == ["p_bien"] and "p_bien" in dec["huellas_editadas"]
    # Un token alterado o de otra PIR no vale.
    otro = _pir(db, client, admin_token)
    r = client.patch(f"{PIR}/{otro['id']}", headers=auth(admin_token),
                     json={"respuestas": resp, "ia": {"token": d["token"], "preguntas": ["c_objetivos"]}})
    assert r.status_code == 422 and r.json().get("code") == "frm_ia_propuesta_no_valida"
    r = client.patch(f"{PIR}/{p['id']}", headers=auth(admin_token),
                     json={"respuestas": resp, "ia": {"token": d["token"][:-2] + "00", "preguntas": ["c_objetivos"]}})
    assert r.status_code == 422


def test_pir_lo_confidencial_sin_ia_local_no_sale(db, client, admin_token, monkeypatch):
    from app.services.conocimiento import proveedores
    doble = _ia(monkeypatch, PROPUESTA_PIR)
    monkeypatch.setattr(proveedores, "para_clasificacion",
                        lambda db, org, nivel, capacidad="chat": proveedores.Eleccion(permitido=False, por_encima=True))
    p = _pir(db, client, admin_token)
    r = client.post(f"{PIR}/{p['id']}/ia/respuestas", headers=auth(admin_token), json={})
    assert r.status_code == 409 and r.json().get("code") == "frm_ia_confidencial"
    assert doble.llamadas == [] and _cadena(db, "IA_PROPUESTA", "pir") == []


def test_pir_con_ia_local_va_solo_a_ella(db, client, admin_token, monkeypatch):
    from app.services.conocimiento import proveedores

    class _Local:
        id, name = "prov-local", "local"
    doble = _ia(monkeypatch, PROPUESTA_PIR)
    monkeypatch.setattr(proveedores, "para_clasificacion", lambda db, org, nivel, capacidad="chat": proveedores.Eleccion(
        permitido=True, proveedor=_Local(), modelo="modelo-local", local=True, por_encima=True))
    monkeypatch.setattr(proveedores, "nombre", lambda p: "local:local")
    p = _pir(db, client, admin_token)
    assert client.post(f"{PIR}/{p['id']}/ia/respuestas", headers=auth(admin_token), json={}).status_code == 200
    [llamada] = doble.llamadas
    assert llamada["provider_id"] == "prov-local" and llamada["respaldo"] is False and llamada["model"] == "modelo-local"
    assert _cadena(db, "IA_PROPUESTA", "pir")[0]["local"] is True


def test_pir_tope_de_gasto_agotado_no_hay_propuesta(db, client, admin_token, monkeypatch):
    from app.services.ai_provider_service.gasto import PresupuestoDeIAAgotado

    def agotado(*a, **k):
        raise PresupuestoDeIAAgotado("tope")
    monkeypatch.setattr("app.services.ai_provider_service.call_ai", agotado)
    p = _pir(db, client, admin_token)
    r = client.post(f"{PIR}/{p['id']}/ia/respuestas", headers=auth(admin_token), json={})
    assert r.status_code >= 400 and _cadena(db, "IA_PROPUESTA", "pir") == []


def test_pir_rgpd_incidencias_de_personas_limitadas_no_van_a_la_ia(db, client, admin_token, monkeypatch):
    import uuid
    from app.models.cab import RgpdLimitacion
    from app.models.service_desk import Ticket
    from app.models.user import User
    doble = _ia(monkeypatch, PROPUESTA_PIR)
    p = _pir(db, client, admin_token)
    org = db.get(User, "admin-test-id").organization_id
    tickets = []
    for titulo, quien in (("Caída del correo", "pm-test-id"), ("Lentitud del ERP", "dev-test-id")):
        t = Ticket(organization_id=org, ticket_type="incident", number=f"INC-{uuid.uuid4().hex[:6]}", title=titulo, description="d",
                   requester_user_id=quien)
        db.add(t)
        tickets.append(t)
    db.add(RgpdLimitacion(organization_id=org, subject_user_id="dev-test-id", motivo="art. 18"))
    db.commit()
    r = client.patch(f"{PIR}/{p['id']}", headers=auth(admin_token), json={"incidencias": [t.id for t in tickets]})
    assert r.status_code == 200, r.text
    assert client.post(f"{PIR}/{p['id']}/ia/respuestas", headers=auth(admin_token), json={}).status_code == 200
    enviado = doble.llamadas[0]["messages"][0]["content"]
    assert "Caída del correo" in enviado and "Lentitud del ERP" not in enviado
    from app.models.enterprise import AuditLog
    assert db.query(AuditLog).filter(AuditLog.action == "RGPD_TRATAMIENTO_EXCLUIDO",
                                     AuditLog.resource_name == "pir.ia").count() == 1


# ── Auditorías ───────────────────────────────────────────────────────────────

def _auditoria_en_curso(db, client, admin_token, dev_token, auditado="pm-test-id"):
    from app.models.auditorias import AudConfiguracion
    from tests.test_auditorias_f2 import _auditoria, _plantilla_publicada, _preparar
    admin = _preparar(db)
    db.add(AudConfiguracion(organization_id=admin.organization_id, ia_activada=True))
    db.commit()
    pid, _ = _plantilla_publicada(client, admin_token, clave="aud_p49")
    a = _auditoria(client, admin_token, pid, auditor_usuario_id="dev-test-id", auditado_id=auditado)
    assert client.post(f"{AUD}/{a['id']}/empezar", headers=auth(dev_token), json={}).status_code == 200
    return a


def test_auditoria_propone_solo_al_auditor_y_registra_lo_aceptado(db, client, admin_token, dev_token, monkeypatch):
    doble = _ia(monkeypatch, {"pasillos": {"valor": "ok", "motivo": "foto de la planta"},
                              "etiquetas": {"valor": "nok", "comentario": "Faltan dos"},
                              "nota": {"valor": "Orden general correcto"}})
    a = _auditoria_en_curso(db, client, admin_token, dev_token)
    assert client.post(f"{AUD}/{a['id']}/ia/respuestas", headers=auth(admin_token), json={}).status_code == 403
    r = client.post(f"{AUD}/{a['id']}/ia/respuestas", headers=auth(dev_token), json={"idioma": "es"})
    assert r.status_code == 200, r.text
    d = r.json()["data"]
    assert {x["pregunta"] for x in d["propuestas"]} == {"pasillos", "etiquetas", "nota"}
    assert doble.llamadas[0]["module"] == "auditorias"
    from app.models.auditorias import AudRespuesta
    assert db.query(AudRespuesta).filter(AudRespuesta.auditoria_id == a["id"]).count() == 0, "no guarda nada"
    lote = [{"pregunta": "pasillos", "valor": "ok"}, {"pregunta": "etiquetas", "valor": "ok"}]
    r = client.put(f"{AUD}/{a['id']}/respuestas", headers=auth(dev_token), json={
        "respuestas": lote, "ia": {"token": d["token"], "preguntas": ["pasillos", "etiquetas"]}})
    assert r.status_code == 200, r.text
    [prop] = _cadena(db, "IA_PROPUESTA", "auditorias")
    [dec] = _cadena(db, "IA_DECISION", "auditorias")
    assert prop["preguntas"]["pasillos"]["valor"] == "ok" and dec["propuesta_id"] == prop["propuesta_id"]
    assert dec["aceptadas"] == ["pasillos"] and dec["editadas"] == ["etiquetas"]
    # Lo ya respondido no se vuelve a proponer.
    client.post(f"{AUD}/{a['id']}/ia/respuestas", headers=auth(dev_token), json={})
    assert "[pasillos]" not in doble.llamadas[1]["messages"][0]["content"].split("# PREGUNTAS")[1]


def test_auditoria_de_persona_limitada_no_va_a_la_ia(db, client, admin_token, dev_token, monkeypatch):
    from app.models.cab import RgpdLimitacion
    from app.models.user import User
    doble = _ia(monkeypatch, {})
    a = _auditoria_en_curso(db, client, admin_token, dev_token)
    db.add(RgpdLimitacion(organization_id=db.get(User, "admin-test-id").organization_id,
                          subject_user_id="pm-test-id", motivo="art. 18"))
    db.commit()
    r = client.post(f"{AUD}/{a['id']}/ia/respuestas", headers=auth(dev_token), json={})
    assert r.status_code == 409 and r.json().get("code") == "frm_ia_rgpd"
    assert doble.llamadas == []


# ── Hub, textos y migración ──────────────────────────────────────────────────

def test_funcion_del_hub_y_codigos_en_tres_idiomas():
    from app.core.codigos_de_error import MENSAJES_DEL_OPERADOR
    from app.services.ai_provider_service.rutas import MODULOS_DE_IA
    assert "pir" in MODULOS_DE_IA and "auditorias" in MODULOS_DE_IA
    codigos = ("frm_ia_prohibida", "frm_ia_confidencial", "frm_ia_respuesta_no_valida", "frm_ia_propuesta_no_valida",
               "frm_ia_rgpd", "pir_ia_desactivada")
    for c in codigos:
        assert c in MENSAJES_DEL_OPERADOR, c
    for lang in ("es", "en", "zh"):
        txt = (RAIZ / "frontend" / "src" / "i18n" / "langs" / f"{lang}.mjs").read_text(encoding="utf-8")
        for c in codigos + ("ia_proponer_respuestas", "ia_aceptar_todas", "cfg_ia"):
            assert re.search(rf"\b{c}:", txt), (lang, c)


def _m281():
    spec = importlib.util.spec_from_file_location("m281", RAIZ / "alembic/versions/281_ia_en_la_pir.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_migracion_281_autonoma_una_cabeza_y_como_el_modelo():
    from app.db.base import Base
    import app.models  # noqa: F401
    m = _m281()
    src = (RAIZ / "alembic/versions/281_ia_en_la_pir.py").read_text(encoding="utf-8")
    assert "app.services" not in src and "app.models" not in src
    assert m.down_revision == "285_quien_entrega_y_quien_cambia_la_linea_base"
    assert "ia_activada" in Base.metadata.tables["pir_configuracion"].c
    hijas = [p.name for p in (RAIZ / "alembic/versions").glob("*.py")
             if re.search(rf'^down_revision\s*=\s*"{m.down_revision}"', p.read_text(encoding="utf-8"), re.M)]
    assert hijas == ["281_ia_en_la_pir.py"]


def test_migracion_281_sube_y_baja_en_sqlite():
    import sqlalchemy as sa
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    m = _m281()
    motor = sa.create_engine("sqlite://")
    with motor.begin() as conn:
        md = sa.MetaData()
        sa.Table("pir_configuracion", md, sa.Column("id", sa.String(36), primary_key=True),
                 sa.Column("segregacion", sa.Boolean()))
        md.create_all(conn)
        conn.execute(sa.text("INSERT INTO pir_configuracion (id, segregacion) VALUES ('c', 1)"))
        m.op = Operations(MigrationContext.configure(conn))
        m.upgrade()
        m.upgrade()                                                        # idempotente
        assert conn.execute(sa.text("SELECT ia_activada FROM pir_configuracion")).scalar() in (0, False)
        m.downgrade()
        m.downgrade()                                                      # idempotente
        assert "ia_activada" not in {c["name"] for c in sa.inspect(conn).get_columns("pir_configuracion")}
        assert conn.execute(sa.text("SELECT segregacion FROM pir_configuracion")).scalar() in (1, True)
