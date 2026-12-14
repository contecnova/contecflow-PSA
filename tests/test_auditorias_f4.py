"""Auditorías F4: trabajo sin conexión en el móvil (PWA, D7; 30-11-2026).

Docs: docs/AUDITORIAS.md §13. Lo crítico:
- la lista para llevar y el PAQUETE (definición congelada, ámbito mínimo, respuestas, política de la copia local con
  su caducidad por empresa) solo para quien puede ejecutar la auditoría; la descarga queda en el registro;
- la subida va por las rutas de F2 con el bloque `sin_conexion`: registro `SYNC_OFFLINE` (quién, dispositivo, cuándo
  se capturó y cuándo se sincronizó), idempotencia de evidencias y firmas por huella y del envío repetido;
- CONFLICTO: si otro auditor tiene la auditoría o cambió de estado, lo hecho se deposita como copia (idempotente
  por clave; ficheros en Documentos, confidencial como mínimo) y se resuelve a mano: aplicar (quien la hizo, con la
  auditoría en curso; el servidor reevalúa) o descartar con motivo. No se pierde nada;
- política de la empresa (`auditorias.administrar`), retención y RGPD de las copias, migración 234 (aditiva,
  autónoma, sube y baja en SQLite, una sola cabeza), BPM, códigos, textos y pantallas.
"""
from __future__ import annotations

import importlib.util
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from tests.conftest import auth
from tests.test_auditorias_f2 import _auditoria, _plantilla_publicada, _preparar
from tests.test_certificaciones import _otra_empresa

REPO = Path(__file__).resolve().parents[1]
BASE = "/api/v1/auditorias"
IDIOMAS = ("es", "en", "zh")
PNG = (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4"
       b"\x89\x00\x00\x00\rIDATx\x9cc\xf8\xff\xff?\x00\x05\xfe\x02\xfe\xa7\x35\x81\x84\x00\x00\x00\x00IEND\xaeB`\x82")
SC = {"dispositivo": "a1b2c3 · Android · Chrome · PWA", "lote": "x:1",
      "capturado_desde": "2026-11-30T08:00:00Z", "capturado_hasta": "2026-11-30T08:10:00Z"}


def _asignada(client, db, admin_token, clave):
    _preparar(db)
    pid, _ = _plantilla_publicada(client, admin_token, clave)
    return _auditoria(client, admin_token, pid, auditor_usuario_id="dev-test-id")["id"]


def _eventos(db, accion):
    from app.models.enterprise import AuditLog
    return db.query(AuditLog).filter(AuditLog.resource == "auditorias", AuditLog.action == accion).all()


# ── Lista para llevar y paquete ──────────────────────────────────────────────

def test_lista_para_llevar_y_paquete(client, db, admin_token, dev_token, pm_token):
    aid = _asignada(client, db, admin_token, "aud_f4_paq")
    r = client.get(f"{BASE}/sin-conexion", headers=auth(dev_token))
    assert r.status_code == 200, r.text
    d = r.json()["data"]
    assert aid in [a["id"] for a in d["auditorias"]]
    assert d["politica"]["dias_copia_local"] == 7 and d["politica"]["borrar_local_al_salir"] is True
    r = client.get(f"{BASE}/{aid}/sin-conexion", headers={**auth(dev_token), "user-agent": "pytest-movil"})
    assert r.status_code == 200, r.text
    p = r.json()["data"]
    assert p["auditoria"]["id"] == aid and p["user_id"] == "dev-test-id" and p["organization_id"]
    assert [q["clave"] for q in p["definicion"]["secciones"][0]["preguntas"]] == ["pasillos", "etiquetas", "nota"]
    assert p["version"]["huella"] and p["ubicacion_permitida"] is False      # D8: apagada por defecto
    caduca = datetime.fromisoformat(p["caduca_en"].replace("Z", "+00:00"))
    assert timedelta(days=6) < caduca - datetime.now(timezone.utc) <= timedelta(days=7)
    descargas = _eventos(db, "DOWNLOAD_OFFLINE")
    assert descargas and "pytest-movil" in (descargas[-1].metadata_ or "")
    # Quien no es el auditor (aunque gestione) no se la lleva; tampoco sale en su lista.
    r = client.get(f"{BASE}/{aid}/sin-conexion", headers=auth(pm_token))
    assert r.status_code in (403, 404)
    assert aid not in [a["id"] for a in client.get(f"{BASE}/sin-conexion", headers=auth(pm_token)).json()["data"]["auditorias"]]


def test_paquete_de_otra_empresa_es_404(client, db, admin_token):
    from app.core.errores import ErrorDeDominio
    from app.services.auditorias import sin_conexion
    aid = _asignada(client, db, admin_token, "aud_f4_ajena")
    with pytest.raises(ErrorDeDominio) as e:
        sin_conexion.paquete(db, _otra_empresa(db), aid)
    assert e.value.status_code == 404


def test_capacidades(client, db, admin_token, sub_token, dev_token):
    aid = _asignada(client, db, admin_token, "aud_f4_cap")
    assert client.get(f"{BASE}/{aid}/sin-conexion", headers=auth(sub_token)).status_code == 403
    assert client.patch(f"{BASE}/configuracion/sin-conexion", headers=auth(dev_token),
                        json={"dias_copia_local": 3}).status_code == 403
    assert client.post(f"{BASE}/{aid}/sin-conexion/copias", headers=auth(sub_token),
                       json={"clave": "k"}).status_code == 403


# ── Subida por las rutas de F2 con el registro de la sincronización ─────────

def test_sincronizacion_registrada_e_idempotente(client, db, admin_token, dev_token):
    from app.models.auditorias import AudAuditoria, AudEvidencia
    aid = _asignada(client, db, admin_token, "aud_f4_sync")
    r = client.post(f"{BASE}/{aid}/empezar", headers=auth(dev_token), json={"idioma": "es", "sin_conexion": SC})
    assert r.status_code == 200, r.text
    a = db.get(AudAuditoria, aid)
    db.refresh(a)
    assert a.sin_conexion is True and a.dispositivo.startswith("a1b2c3")
    # Empezar otra vez (reintento del dispositivo) no falla.
    assert client.post(f"{BASE}/{aid}/empezar", headers=auth(dev_token), json={"sin_conexion": SC}).status_code == 200
    lote = [{"pregunta": "pasillos", "valor": "ok", "clave_idempotencia": "f4-1", "respondida_en": "2026-11-30T08:02:00Z"},
            {"pregunta": "etiquetas", "valor": "ok", "clave_idempotencia": "f4-2", "respondida_en": "2026-11-30T08:03:00Z"}]
    for _ in range(2):                                     # el mismo lote dos veces: no duplica
        r = client.put(f"{BASE}/{aid}/respuestas", headers=auth(dev_token), json={"respuestas": lote, "sin_conexion": SC})
        assert r.status_code == 200, r.text
    assert r.json()["data"]["evaluacion"]["nota"] == 100   # el servidor reevalúa siempre
    # Evidencia: la misma foto dos veces (se cortó la red) es la misma evidencia.
    ids = []
    for _ in range(2):
        r = client.post(f"{BASE}/{aid}/evidencias", headers=auth(dev_token),
                        data={"tipo": "foto", "pregunta": "pasillos", "tomada_en": "2026-11-30T08:04:00Z",
                              "sin_conexion": '{"dispositivo": "a1b2c3", "capturado_desde": "2026-11-30T08:04:00Z"}'},
                        files={"fichero": ("p.png", PNG, "image/png")})
        assert r.status_code == 201, r.text
        ids.append(r.json()["data"]["id"])
    assert ids[0] == ids[1]
    assert db.query(AudEvidencia).filter(AudEvidencia.auditoria_id == aid, AudEvidencia.tipo == "foto").count() == 1
    for _ in range(2):                                     # la firma repetida tampoco duplica
        r = client.post(f"{BASE}/{aid}/firmas", headers=auth(dev_token), data={"rol": "auditor"},
                        files={"fichero": ("f.png", PNG, "image/png")})
        assert r.status_code == 200, r.text
    assert db.query(AudEvidencia).filter(AudEvidencia.auditoria_id == aid, AudEvidencia.tipo == "firma").count() == 1
    for _ in range(2):                                     # enviar repetido desde el dispositivo: el segundo no falla
        r = client.post(f"{BASE}/{aid}/enviar", headers=auth(dev_token), json={"sin_conexion": SC})
        assert r.status_code == 200, r.text
    assert r.json()["data"]["estado"] == "enviada"
    # Registro: quién, desde qué dispositivo, cuándo se capturó y cuándo se sincronizó.
    syncs = _eventos(db, "SYNC_OFFLINE")
    assert len(syncs) >= 4
    texto = " ".join(s.metadata_ or "" for s in syncs)
    assert "a1b2c3" in texto and "capturado_desde" in texto and "sincronizado_en" in texto


# ── Conflictos: depósito, resolución y sin pérdida ───────────────────────────

def test_conflicto_se_deposita_y_se_resuelve_sin_perder_nada(client, db, admin_token, dev_token, pm_token):
    from app.models.auditorias import AudCopiaSinConexion
    from app.models.documents import Document
    aid = _asignada(client, db, admin_token, "aud_f4_conf")
    assert client.get(f"{BASE}/{aid}/sin-conexion", headers=auth(dev_token)).status_code == 200
    # Mientras el auditor estaba sin red, se la reasignan a otra persona.
    r = client.patch(f"{BASE}/{aid}", headers=auth(admin_token), json={"auditor_usuario_id": "pm-test-id"})
    assert r.status_code == 200, r.text
    # Al volver la red, su «empezar» choca: es un conflicto (la PWA lo detecta por el código).
    r = client.post(f"{BASE}/{aid}/empezar", headers=auth(dev_token), json={"sin_conexion": SC})
    # Ya no participa (ni auditor, ni equipo, ni responsable): no la ve, 404 `no_encontrado`, que la PWA
    # también trata como conflicto (§13.4, `sin_conexion.CONFLICTOS`); si siguiera en ella, 403.
    from app.services.auditorias.sin_conexion import CONFLICTOS
    assert (r.status_code, r.json()["code"]) == (404, "no_encontrado") and r.json()["code"] in CONFLICTOS
    copia = {"clave": f"{aid[:8]}:a1b2c3:1", "motivo": "aud_no_eres_el_auditor", "sin_conexion": SC,
             "respuestas": [{"pregunta": "pasillos", "valor": "nok", "comentario": "Palés", "respondida_en": "2026-11-30T08:02:00Z"}],
             "evidencias": [{"local_id": "local:f1", "tipo": "foto", "pregunta": "pasillos",
                             "tomada_en": "2026-11-30T08:03:00Z", "ubicacion": {"lat": 40.4, "lon": -3.7}}]}
    r = client.post(f"{BASE}/{aid}/sin-conexion/copias", headers=auth(dev_token), json=copia)
    assert r.status_code == 201, r.text
    c = r.json()["data"]
    assert c["estado"] == "pendiente" and c["motivo"] == "aud_no_eres_el_auditor" and c["respuestas"][0]["comentario"] == "Palés"
    assert c["evidencias"][0]["ubicacion"] is None        # D8: sin ubicación si el tipo no la exige
    # Idempotente por clave: el reintento devuelve la misma copia.
    r = client.post(f"{BASE}/{aid}/sin-conexion/copias", headers=auth(dev_token), json=copia)
    assert r.json()["data"]["id"] == c["id"]
    assert db.query(AudCopiaSinConexion).filter(AudCopiaSinConexion.auditoria_id == aid).count() == 1
    # El fichero de la evidencia va a Documentos, clasificado (dato personal: confidencial como mínimo).
    r = client.post(f"{BASE}/copias-sin-conexion/{c['id']}/ficheros", headers=auth(dev_token),
                    data={"local_id": "local:f1"}, files={"fichero": ("p.png", PNG, "image/png")})
    assert r.status_code == 200, r.text
    doc_id = r.json()["data"]["evidencias"][0]["document_id"]
    doc = db.get(Document, doc_id)
    assert doc is not None and doc.clasificacion in ("confidencial", "restringido")
    assert client.get(f"{BASE}/copias-sin-conexion/{c['id']}/ficheros/{doc_id}", headers=auth(dev_token)).status_code == 200
    # Visible para quien la hizo y para quien gestiona.
    for token in (dev_token, admin_token, pm_token):
        lista = client.get(f"{BASE}/copias-sin-conexion", headers=auth(token), params={"auditoria_id": aid}).json()["data"]
        assert [x["id"] for x in lista] == [c["id"]]
    # Aplicar: no puede porque no la tiene en curso.
    r = client.post(f"{BASE}/copias-sin-conexion/{c['id']}/aplicar", headers=auth(dev_token))
    assert r.status_code == 409
    # Descartar: con motivo (sin motivo, 422); queda como registro.
    assert client.post(f"{BASE}/copias-sin-conexion/{c['id']}/descartar", headers=auth(admin_token),
                       json={"motivo": ""}).status_code == 422
    r = client.post(f"{BASE}/copias-sin-conexion/{c['id']}/descartar", headers=auth(admin_token),
                    json={"motivo": "Ya la hizo la nueva auditora"})
    assert r.status_code == 200 and r.json()["data"]["estado"] == "descartada"
    assert client.post(f"{BASE}/copias-sin-conexion/{c['id']}/descartar", headers=auth(admin_token),
                       json={"motivo": "otra vez"}).status_code == 409
    assert db.get(AudCopiaSinConexion, c["id"]) is not None
    assert _eventos(db, "CONFLICT_OFFLINE") and _eventos(db, "DISCARD_OFFLINE")


def test_aplicar_copia_con_la_auditoria_en_curso(client, db, admin_token, dev_token):
    from app.models.auditorias import AudEvidencia, AudRespuesta
    aid = _asignada(client, db, admin_token, "aud_f4_aplicar")
    assert client.post(f"{BASE}/{aid}/empezar", headers=auth(dev_token), json={}).status_code == 200
    r = client.post(f"{BASE}/{aid}/sin-conexion/copias", headers=auth(dev_token), json={
        "clave": "aplicar-1", "motivo": "error",
        "respuestas": [{"pregunta": "pasillos", "valor": "ok"}, {"pregunta": "etiquetas", "valor": "nok"},
                       {"pregunta": "no_existe", "valor": "ok"}],
        "evidencias": [{"local_id": "local:z", "tipo": "foto", "pregunta": "etiquetas"}]})
    assert r.status_code == 201, r.text
    cid = r.json()["data"]["id"]
    client.post(f"{BASE}/copias-sin-conexion/{cid}/ficheros", headers=auth(dev_token), data={"local_id": "local:z"},
                files={"fichero": ("z.png", PNG, "image/png")})
    r = client.post(f"{BASE}/copias-sin-conexion/{cid}/aplicar", headers=auth(dev_token))
    assert r.status_code == 200, r.text
    d = r.json()["data"]
    assert d["copia"]["estado"] == "aplicada" and d["evaluacion"]["nota"] == 50
    assert {x.pregunta_clave for x in db.query(AudRespuesta).filter(AudRespuesta.auditoria_id == aid)} == {"pasillos", "etiquetas"}
    assert db.query(AudEvidencia).filter(AudEvidencia.auditoria_id == aid, AudEvidencia.tipo == "foto").count() == 1
    # Solo una vez.
    assert client.post(f"{BASE}/copias-sin-conexion/{cid}/aplicar", headers=auth(dev_token)).status_code == 409


# ── Política de la empresa ───────────────────────────────────────────────────

def test_politica_de_la_copia_local(client, db, admin_token, dev_token):
    aid = _asignada(client, db, admin_token, "aud_f4_pol")
    r = client.patch(f"{BASE}/configuracion/sin-conexion", headers=auth(admin_token),
                     json={"dias_copia_local": 3, "dias_descarga": 14, "borrar_local_al_salir": False, "foto_max_kb": 800})
    assert r.status_code == 200, r.text
    assert r.json()["data"]["dias_copia_local"] == 3 and r.json()["data"]["borrar_local_al_salir"] is False
    assert client.patch(f"{BASE}/configuracion/sin-conexion", headers=auth(admin_token),
                        json={"dias_copia_local": 0}).status_code == 422
    p = client.get(f"{BASE}/{aid}/sin-conexion", headers=auth(dev_token)).json()["data"]
    caduca = datetime.fromisoformat(p["caduca_en"].replace("Z", "+00:00"))
    assert caduca - datetime.now(timezone.utc) <= timedelta(days=3)
    assert p["politica"]["foto_max_kb"] == 800
    assert any(e.resource_name == "configuracion:sin_conexion" for e in _eventos(db, "UPDATE"))


# ── GRC: retención y RGPD ────────────────────────────────────────────────────

def test_retencion_conoce_las_copias():
    from app.db.bloqueo_legal import TIPOS
    assert "auditoria_copias_sin_conexion" in TIPOS
    for idioma in IDIOMAS:
        assert "retencion_tipo_auditoria_copias_sin_conexion" in (REPO / f"frontend/src/i18n/langs/{idioma}.mjs").read_text(encoding="utf-8")


def test_rgpd_copia_y_supresion_de_las_copias(db):
    from app.models.auditorias import AudAuditoria, AudCopiaSinConexion
    from app.models.user import User
    from app.services.auditorias import catalogo, rgpd
    admin = _preparar(db)
    org = admin.organization_id
    catalogo.asegurar_tipos(db, org)
    a = AudAuditoria(organization_id=org, codigo="AUD-9401", tipo="calidad", estado="en_curso",
                     bloqueada_por="dev-test-id", dispositivo="a1b2c3 · Android", sin_conexion=True)
    db.add(a)
    db.flush()
    db.add(AudCopiaSinConexion(organization_id=org, auditoria_id=a.id, clave="rgpd-1", user_id="dev-test-id",
                               dispositivo="a1b2c3 · Android", motivo="aud_bloqueada", estado="pendiente",
                               respuestas=[{"pregunta": "p", "valor": "ok"}],
                               evidencias=[{"local_id": "local:1", "tipo": "foto", "ubicacion": {"lat": 1.0, "lon": 2.0}}]))
    db.commit()
    c = rgpd.copia(db, "dev-test-id", org)
    assert c["audit_offline_copies"][0]["dispositivo"] == "a1b2c3 · Android"
    assert c["audit_offline_copies"][0]["evidencias"][0]["ubicacion"] == {"lat": 1.0, "lon": 2.0}
    informe = rgpd.suprimir(db, db.get(User, "dev-test-id"))
    db.commit()
    assert informe["copias_sin_conexion"] == 1 and informe["dispositivos"] >= 1
    copia = db.query(AudCopiaSinConexion).filter(AudCopiaSinConexion.clave == "rgpd-1").one()
    assert copia.dispositivo is None and copia.evidencias[0]["ubicacion"] is None
    assert copia.respuestas == [{"pregunta": "p", "valor": "ok"}]          # el registro se conserva
    assert db.get(AudAuditoria, a.id).dispositivo is None


# ── Migración 234 ────────────────────────────────────────────────────────────

def _m234():
    spec = importlib.util.spec_from_file_location("m234", REPO / "alembic" / "versions" / "234_auditorias_f4.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_migracion_234_encadenada_autonoma_e_igual_que_el_modelo():
    import sqlalchemy as sa
    from app.db.base import Base
    import app.models  # noqa: F401
    m = _m234()
    assert m.revision == "234_auditorias_f4" and m.down_revision == "233_citas_de_nexusassist"
    src = (REPO / "alembic/versions/234_auditorias_f4.py").read_text(encoding="utf-8")
    assert "app.services" not in src and "app.models" not in src
    for tabla, columnas in m.nombres_de_columnas().items():
        assert columnas <= set(Base.metadata.tables[tabla].c.keys()), tabla
    modelo = Base.metadata.tables[m.TABLA]
    congeladas = {c.name: c for c in m._columnas_de_la_tabla() if isinstance(c, sa.Column)}
    # La 274 (PENDIENTE 37) añade `externo` a esta tabla; la 234 sigue congelada.
    import importlib.util
    spec = importlib.util.spec_from_file_location("m274", REPO / "alembic/versions/274_auditorias_en_campo.py")
    m274 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m274)
    assert set(congeladas) | m274.nombres_de_columnas().get(m.TABLA, set()) == set(modelo.c.keys())
    assert congeladas["organization_id"].nullable is False and modelo.c.organization_id.nullable is False
    assert {i.name for i in modelo.indexes} == {n for n, _c, _u in m.INDICES}
    for nombre, cols, unico in m.INDICES:
        if unico:
            assert cols[0] == "organization_id", nombre
    # Una sola cabeza: de la 233 solo cuelga la 234.
    hijas = [p.name for p in (REPO / "alembic/versions").glob("*.py")
             if re.search(r'^down_revision\s*=\s*"233_citas_de_nexusassist"', p.read_text(encoding="utf-8"), re.M)]
    assert hijas == ["234_auditorias_f4.py"]


def test_migracion_234_sube_y_baja_en_sqlite():
    import sqlalchemy as sa
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    m = _m234()
    motor = sa.create_engine("sqlite://")
    with motor.begin() as conn:
        md = sa.MetaData()
        for t in ("organizations", "users", "aud_auditorias", "aud_configuracion"):
            sa.Table(t, md, sa.Column("id", sa.String(36), primary_key=True), sa.Column("organization_id", sa.String(36)))
        md.create_all(conn)
        m.op = Operations(MigrationContext.configure(conn))
        m.upgrade()
        m.upgrade()                                       # idempotente
        insp = sa.inspect(conn)
        assert {"dias_copia_local", "dias_descarga"} <= {c["name"] for c in insp.get_columns("aud_configuracion")}
        assert "aud_copias_sin_conexion" in insp.get_table_names()
        assert "uq_aud_copias_sin_conexion_org_clave" in {i["name"] for i in insp.get_indexes("aud_copias_sin_conexion")}
        m.downgrade()
        insp = sa.inspect(conn)
        assert "aud_copias_sin_conexion" not in insp.get_table_names()
        assert "dias_copia_local" not in {c["name"] for c in insp.get_columns("aud_configuracion")}


# ── BPM, códigos, textos, rutas y pantallas ──────────────────────────────────

def test_bpm_refleja_el_trabajo_sin_conexion():
    from app.services.bpmn_process_service import PROCESS_CATALOGUE
    p = {e["key"]: e for e in PROCESS_CATALOGUE}["audit_execution"]
    assert len(p["steps"]) == 8 and "sin conexión" in p["description"] and "informe PDF" in p["description"]
    assert any("sin conexión" in s for s in p["steps"])
    for idioma, palabra in (("es", "sin conexión"), ("en", "offline"), ("zh", "离线")):
        texto = (REPO / f"frontend/src/pages/bpm/catalogo/textosLineales/{idioma}.ts").read_text(encoding="utf-8")
        bloque = texto.split('"audit_execution"', 1)[1].split('"audit_nonconformity_capa"', 1)[0]
        assert palabra in bloque, idioma


def test_codigos_y_textos():
    import json
    datos = json.loads((REPO / "scripts/codemods/errores_con_codigo/auditorias.json").read_text(encoding="utf-8"))
    for codigo in ("aud_copia_repetida", "aud_copia_resuelta"):
        assert set(datos["codigos"][codigo]) == set(IDIOMAS)
    assert set(datos["que"]["aud_copia_sin_conexion"]) == set(IDIOMAS)
    from app.core.codigos_de_error import MENSAJES_DEL_OPERADOR
    assert "aud_copia_resuelta" in MENSAJES_DEL_OPERADOR
    from app.services.textos_de_salida_auditorias import TEXTOS_AUDITORIAS
    for sufijo in ("", "_cuerpo"):
        assert set(TEXTOS_AUDITORIAS[f"aud.aviso.copia_sin_conexion{sufijo}"]) == set(IDIOMAS)
    for idioma in IDIOMAS:
        langs = (REPO / f"frontend/src/i18n/langs/{idioma}.mjs").read_text(encoding="utf-8")
        for k in ("sc_titulo", "sc_una_por_pantalla", "sc_conflicto", "sc_motivo_aud_bloqueada", "sc_op_evidencia",
                  "sc_cfg_dias_copia_local", "sc_cfg_dias_copia_local_ayuda", "sc_trabajar_sin_conexion"):
            assert f"    {k}:" in langs, (idioma, k)
        assert "    auditorias_pendientes:" in langs, idioma


def test_rutas_contadas_pantallas_y_pwa():
    src = (REPO / "tests/test_guardas_deniegan.py").read_text(encoding="utf-8")
    assert "Auditorías F4" in src
    from app.main import app
    rutas = {(m, r.path) for r in app.routes for m in getattr(r, "methods", set())}
    for metodo, ruta in (("GET", "/api/v1/auditorias/sin-conexion"), ("GET", "/api/v1/auditorias/{auditoria_id}/sin-conexion"),
                         ("POST", "/api/v1/auditorias/{auditoria_id}/sin-conexion/copias"),
                         ("POST", "/api/v1/auditorias/copias-sin-conexion/{copia_id}/aplicar"),
                         ("PATCH", "/api/v1/auditorias/configuracion/sin-conexion")):
        assert (metodo, ruta) in rutas, ruta
    app_tsx = (REPO / "frontend/src/App.tsx").read_text(encoding="utf-8")
    assert '"/auditorias/:id/movil"' in app_tsx
    assert "'/auditorias/:id/movil'" in (REPO / "frontend/src/permisos/navegacion.ts").read_text(encoding="utf-8")
    for f in ("pages/auditorias/EjecutorMovilPage.tsx", "components/auditorias/SinConexion.tsx"):
        texto = (REPO / f"frontend/src/{f}").read_text(encoding="utf-8")
        assert "style={{" not in texto and ("from '../ui'" in texto or "from '../../components/ui'" in texto)
    movil = (REPO / "frontend/src/pages/auditorias/EjecutorMovilPage.tsx").read_text(encoding="utf-8")
    assert "lib/formularios/evaluar" in movil and "ZonaDeBotones" in movil       # evaluación común y botones grandes
    almacen = (REPO / "frontend/src/lib/auditorias/almacenSinConexion.ts").read_text(encoding="utf-8")
    assert "contecflow_auditorias_" in almacen and "cifrarJson" in almacen
    # 14-12-2026 (punto 62): PENDIENTE 72 (ad0516bf) carga el almacén al salir (import dinámico, fuera del primer
    # pintado) y borra con `borrarAlSalirDe(previo)`; el alias `borrarCopiasDeAuditorias` ya no existe.
    auth = (REPO / "frontend/src/context/AuthContext.tsx").read_text(encoding="utf-8")
    assert "import('../lib/auditorias/almacenSinConexion')" in auth and "borrarAlSalirDe(previo)" in auth
    assert "almacenSinConexion" in (REPO / "frontend/src/utils/limpiezaDeSesion.ts").read_text(encoding="utf-8")
    # v27 vació los estáticos de antes de F4; cualquier versión posterior también (02-12-2026: v28).
    version_sw = re.search(r"contecflow-pwa-v(\d+)", (REPO / "frontend/public/sw.js").read_text(encoding="utf-8"))
    assert version_sw and int(version_sw.group(1)) >= 27
    assert (REPO / "frontend/src/lib/auditorias/almacenSinConexion.test.ts").exists()
