"""Auditorías en campo (09-12-2026, PENDIENTE 37; docs/AUDITORIAS.md §17).

- Ámbitos con su QR: alta y cambios (`auditorias.administrar`), QR nuevo que invalida el anterior, etiqueta SVG,
  leer un QR (el ámbito y lo que hay por hacer) y nada del código en la cadena (solo su huella); otra empresa, 404.
- El QR leído en el sitio va con empezar o enviar y lo compara el SERVIDOR; el paquete del móvil lleva la huella, no
  el código.
- Tope del vídeo (comprimido en el dispositivo; el servidor lo hace cumplir) y evidencia anotada.
- Auditoría in situ desde una autoevaluación: a mano (una viva por autoevaluación) y sola si llega en rojo.
- Externos sin conexión: el bloque `sin_conexion` queda en la cadena, la copia de lo que no se pudo aplicar se
  deposita por el canal (idempotente) con sus ficheros, dentro se ve con el nombre de la entidad y solo se descarta;
  RGPD de las copias de fuera.
- Paneles predefinidos en `informes.yaml` y migración 274 (autónoma, una cabeza, sube y baja en SQLite).
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import re
from pathlib import Path

import pytest

from tests.conftest import auth
from tests.test_auditorias_f2 import _plantilla_publicada, _preparar
from tests.test_auditorias_f5 import PNG, _auditor, _auditoria, _enlace, _eventos, _org

REPO = Path(__file__).resolve().parents[1]
BASE = "/api/v1/auditorias"


def _ambito(client, admin_token, nombre="Línea 1", **extra):
    r = client.post(f"{BASE}/ambitos", headers=auth(admin_token), json={"nombre": nombre, "nivel": "linea", **extra})
    assert r.status_code == 201, r.text
    return r.json()["data"]


def _codigo_qr(db, ambito_id):
    from app.models.auditorias import AudAmbito
    a = db.get(AudAmbito, ambito_id)
    db.refresh(a)
    return a.codigo_qr


# ── Ámbitos y QR ─────────────────────────────────────────────────────────────

def test_ambitos_con_su_qr_y_etiqueta(client, db, admin_token, dev_token):
    _preparar(db)
    assert client.post(f"{BASE}/ambitos", headers=auth(dev_token), json={"nombre": "X"}).status_code == 403
    a = _ambito(client, admin_token, codigo="L1")
    assert a["tiene_qr"] is True and "codigo_qr" not in a                  # el código no sale nunca en la API
    assert client.post(f"{BASE}/ambitos", headers=auth(admin_token),
                       json={"nombre": "Otra", "codigo": "L1"}).json()["code"] == "aud_ambito_codigo_repetido"
    primero = _codigo_qr(db, a["id"])
    r = client.get(f"{BASE}/ambitos/{a['id']}/qr", headers=auth(admin_token))
    assert r.status_code == 200 and r.headers["content-type"].startswith("image/svg")
    assert b"<svg" in r.content
    r = client.patch(f"{BASE}/ambitos/{a['id']}", headers=auth(admin_token), json={"nombre": "Línea 1 bis"})
    assert r.status_code == 200 and r.json()["data"]["nombre"] == "Línea 1 bis"
    assert client.post(f"{BASE}/ambitos/{a['id']}/qr", headers=auth(admin_token)).status_code == 200
    segundo = _codigo_qr(db, a["id"])
    assert segundo and segundo != primero
    # Leer un QR: el anterior ya no vale; el nuevo, por código o por la dirección de la etiqueta.
    assert client.get(f"{BASE}/ambitos/qr/{primero}", headers=auth(admin_token)).status_code == 404
    r = client.get(f"{BASE}/ambitos/qr/{segundo}", headers=auth(admin_token))
    assert r.status_code == 200 and r.json()["data"]["ambito"]["nombre"] == "Línea 1 bis"
    from app.services.auditorias.ambitos import leer_codigo
    assert leer_codigo(f"https://app.example/auditorias/qr/{segundo}?x=1") == segundo
    assert leer_codigo("https://otra.example/nada") is None
    # La cadena guarda solo la huella del QR, nunca el código.
    for ev in _eventos(db, "UPDATE"):
        assert primero not in str(ev.new_values or "") and segundo not in str(ev.new_values or "")
        assert primero not in str(ev.old_values or "")


def test_ambito_de_otra_empresa_es_404(client, db, admin_token):
    from app.services.auditorias import ambitos
    from tests.test_certificaciones import _otra_empresa
    _preparar(db)
    a = _ambito(client, admin_token)
    ajeno = _otra_empresa(db)
    for hacer in (lambda: ambitos.imagen_qr(db, ajeno, a["id"]), lambda: ambitos.editar(db, ajeno, a["id"], {"nombre": "x"}),
                  lambda: ambitos.por_qr(db, ajeno, _codigo_qr(db, a["id"]))):
        with pytest.raises(Exception) as e:
            hacer()
        assert getattr(e.value, "status_code", None) == 404


def test_qr_leido_lo_compara_el_servidor(client, db, admin_token):
    from app.models.auditorias import AudAuditoria
    _preparar(db)
    pid, _ = _plantilla_publicada(client, admin_token, "aud_campo_qr")
    amb = _ambito(client, admin_token)
    codigo = _codigo_qr(db, amb["id"])
    bien = _auditoria(client, admin_token, pid, ambito_id=amb["id"], auditor_usuario_id="admin-test-id")
    mal = _auditoria(client, admin_token, pid, ambito_id=amb["id"], auditor_usuario_id="admin-test-id")
    # El paquete del móvil lleva la huella del QR, no el código.
    paq = client.get(f"{BASE}/{bien}/sin-conexion", headers=auth(admin_token)).json()["data"]
    assert paq["ambito"]["qr_huella"] == hashlib.sha256(codigo.encode()).hexdigest()
    assert "codigo_qr" not in paq["ambito"]
    r = client.post(f"{BASE}/{bien}/empezar", headers=auth(admin_token),
                    json={"ambito_qr": {"codigo": f"https://x.example/auditorias/qr/{codigo}"}})
    assert r.status_code == 200, r.text
    assert r.json()["data"]["ambito_qr_coincide"] is True and r.json()["data"]["ambito_qr_en"]
    r = client.post(f"{BASE}/{mal}/empezar", headers=auth(admin_token), json={"ambito_qr": {"codigo": "otro"}})
    assert r.json()["data"]["ambito_qr_coincide"] is False
    assert any(json.loads(e.new_values or "{}").get("ambito_qr") == "coincide" for e in _eventos(db, "START"))
    a = db.get(AudAuditoria, bien)
    db.refresh(a)
    assert a.ambito_qr_coincide is True


# ── Vídeo y anotación ────────────────────────────────────────────────────────

def test_tope_del_video_y_foto_anotada(client, db, admin_token):
    from app.models.auditorias import AudEvidencia
    _preparar(db)
    pid, _ = _plantilla_publicada(client, admin_token, "aud_campo_video")
    aid = _auditoria(client, admin_token, pid, auditor_usuario_id="admin-test-id")
    assert client.patch(f"{BASE}/configuracion/sin-conexion", headers=auth(admin_token),
                        json={"video_max_kb": 1}).json()["data"]["video_max_kb"] == 1
    assert client.post(f"{BASE}/{aid}/empezar", headers=auth(admin_token), json={}).status_code == 200
    r = client.post(f"{BASE}/{aid}/evidencias", headers=auth(admin_token), data={"tipo": "video"},
                    files={"fichero": ("v.webm", b"0" * 2048, "video/webm")})
    assert r.status_code == 413 and r.json()["code"] == "aud_video_demasiado_grande"
    r = client.post(f"{BASE}/{aid}/evidencias", headers=auth(admin_token), data={"tipo": "foto", "anotada": "true"},
                    files={"fichero": ("f.png", PNG, "image/png")})
    assert r.status_code == 201, r.text
    assert db.get(AudEvidencia, r.json()["data"]["id"]).anotada is True


# ── Auditoría in situ desde la autoevaluación ────────────────────────────────

def _autoevaluacion(client, db, admin_token, pid, estado="enviada", semaforo=None):
    from app.models.auditorias import AudAuditoria
    from tests.test_auditorias_f5 import _proveedor_con_contacto
    sub = _proveedor_con_contacto(db)
    amb = _ambito(client, admin_token, nombre="Proveedor F5", objeto_tipo="proveedor", objeto_id=sub.id)
    aid = _auditoria(client, admin_token, pid, ambito_id=amb["id"])
    a = db.get(AudAuditoria, aid)
    a.ejecutor_externo, a.externo_objeto_id, a.estado, a.semaforo = "proveedor", sub.id, estado, semaforo
    db.commit()
    return a


def test_in_situ_a_mano_desde_la_autoevaluacion(client, db, admin_token, dev_token):
    from app.models.auditorias import AudAuditoria
    _preparar(db)
    pid, _ = _plantilla_publicada(client, admin_token, "aud_campo_in_situ")
    origen = _autoevaluacion(client, db, admin_token, pid)
    assert client.post(f"{BASE}/{origen.id}/in-situ", headers=auth(dev_token), json={}).status_code == 403
    interna = _auditoria(client, admin_token, pid)
    assert client.post(f"{BASE}/{interna}/in-situ", headers=auth(admin_token), json={}).json()["code"] \
        == "aud_in_situ_no_aplica"
    r = client.post(f"{BASE}/{origen.id}/in-situ", headers=auth(admin_token), json={})
    assert r.status_code == 201, r.text
    nueva = db.get(AudAuditoria, r.json()["data"]["id"])
    assert nueva.origen_auditoria_id == origen.id and nueva.version_id == origen.version_id
    assert nueva.ambito_id == origen.ambito_id and nueva.ejecutor_externo is None and nueva.fecha_prevista
    assert r.json()["data"]["origen_auditoria"]["codigo"] == origen.codigo
    ficha = client.get(f"{BASE}/{origen.id}", headers=auth(admin_token)).json()["data"]
    assert [x["codigo"] for x in ficha["auditorias_in_situ"]] == [nueva.codigo]
    assert ficha["permisos"]["in_situ"] is False                          # una viva por autoevaluación
    assert client.post(f"{BASE}/{origen.id}/in-situ", headers=auth(admin_token), json={}).json()["code"] \
        == "aud_in_situ_ya_existe"


def test_in_situ_sola_si_la_autoevaluacion_llega_en_rojo(client, db, admin_token):
    from app.services.auditorias import in_situ
    _preparar(db)
    pid, _ = _plantilla_publicada(client, admin_token, "aud_campo_in_situ_auto")
    verde = _autoevaluacion(client, db, admin_token, pid, semaforo="verde")
    assert in_situ.si_hace_falta(db, verde) is None                       # apagado por defecto
    r = client.patch(f"{BASE}/configuracion/externos", headers=auth(admin_token),
                     json={"in_situ_si_rojo": True, "in_situ_dias": 10})
    assert r.status_code == 200 and r.json()["data"]["in_situ_si_rojo"] is True
    assert in_situ.si_hace_falta(db, verde) is None                       # solo en rojo
    verde.semaforo = "rojo"
    nueva = in_situ.si_hace_falta(db, verde)
    db.commit()
    assert nueva is not None and nueva.origen_auditoria_id == verde.id and nueva.creado_por is None
    assert in_situ.si_hace_falta(db, verde) is None                       # una sola
    creadas = [e for e in _eventos(db, "CREATE") if json.loads(e.new_values or "{}").get("in_situ_de") == verde.codigo]
    assert len(creadas) == 1 and creadas[0].user_name == "sistema" and creadas[0].user_id is None


# ── Externos sin conexión ────────────────────────────────────────────────────

def test_externo_sin_conexion_registra_y_deposita_la_copia(client, db, admin_token):
    from app.models.auditorias import AudAuditoria, AudCopiaSinConexion
    _preparar(db)
    pid, _ = _plantilla_publicada(client, admin_token, "aud_campo_ext")
    aid = _auditoria(client, admin_token, pid)
    au = _auditor(db)
    token = _enlace(client, admin_token, au.id, aid)["token"]
    ruta = f"{BASE}/externo/{token}/auditorias/{aid}"
    ficha = client.get(ruta).json()["data"]
    assert ficha["almacen"].startswith("ext-") and au.id not in ficha["almacen"]   # huella, nunca ids
    assert {"video_max_kb", "dias_copia_local", "borrar_local_al_salir"} <= set(ficha["politica"])
    bloque = {"dispositivo": "abc · Android · Chrome", "lote": "x:1", "capturado_desde": "2026-12-09T08:00:00+00:00"}
    assert client.post(f"{ruta}/empezar", json={"sin_conexion": bloque}).status_code == 200
    r = client.put(f"{ruta}/respuestas", json={"respuestas": [{"pregunta": "pasillos", "valor": "ok",
                                                               "clave_idempotencia": "campo-1"}],
                                               "sin_conexion": bloque})
    assert r.status_code == 200, r.text
    que = {json.loads(e.metadata_ or "{}").get("que") for e in _eventos(db, "SYNC_OFFLINE")}
    assert {"empezar", "respuestas"} <= que
    # La empresa la anula mientras tanto: lo hecho sin red se guarda como copia (idempotente) con su fichero.
    a = db.get(AudAuditoria, aid)
    a.estado = "anulada"
    db.commit()
    copia = {"clave": "ext-copia-1", "motivo": "aud_estado_no_permite",
             "respuestas": [{"pregunta": "etiquetas", "valor": "nok"}],
             "evidencias": [{"local_id": "local:1", "tipo": "foto", "pregunta": "etiquetas", "anotada": True}],
             "sin_conexion": bloque}
    r1 = client.post(f"{ruta}/sin-conexion/copias", json=copia)
    r2 = client.post(f"{ruta}/sin-conexion/copias", json=copia)
    assert r1.status_code == 201, r1.text
    assert r1.json()["data"]["id"] == r2.json()["data"]["id"]
    cid = r1.json()["data"]["id"]
    r = client.post(f"{ruta}/sin-conexion/copias/{cid}/ficheros", data={"local_id": "local:1"},
                    files={"fichero": ("f.png", PNG, "image/png")})
    assert r.status_code == 201 and r.json()["data"]["evidencias"][0]["con_fichero"] is True
    c = db.get(AudCopiaSinConexion, cid)
    assert c.externo == f"auditor:{au.id}" and c.user_id is None
    # Dentro: con el nombre de la entidad, no se aplica (la haría la persona de fuera) y se descarta con motivo.
    lista = client.get(f"{BASE}/copias-sin-conexion", headers=auth(admin_token)).json()["data"]
    fila = next(x for x in lista if x["id"] == cid)
    assert fila["de_fuera"] is True and fila["autor"] == "Auditora Externa"
    assert client.post(f"{BASE}/copias-sin-conexion/{cid}/aplicar", headers=auth(admin_token)).status_code == 403
    assert client.post(f"{BASE}/copias-sin-conexion/{cid}/descartar", headers=auth(admin_token),
                       json={"motivo": "Rehecha in situ"}).status_code == 200
    # RGPD: la copia de fuera entra en la copia del externo y su supresión quita quién, dispositivo y ubicación.
    from app.services.auditorias import externos
    datos = externos.copia_rgpd(db, [f"auditor:{au.id}"], _org(db))
    assert len(datos["audit_external_offline_copies"]) == 1
    informe = externos.suprimir_rgpd(db, [f"auditor:{au.id}"], _org(db))
    db.commit()
    db.refresh(c)
    assert informe["copias_sin_conexion"] == 1 and c.externo.startswith("suprimido:") and c.dispositivo is None


# ── Paneles y migración ──────────────────────────────────────────────────────

def test_paneles_predefinidos_de_auditorias():
    import yaml
    from app.services.analitica import informes
    metricas = {m["clave"]: m for m in yaml.safe_load((REPO / "app/data/analitica/metricas.yaml").read_text(
        encoding="utf-8"))["metricas"]}
    propios = {i["clave"]: i for i in informes.informes_de_sistema() if i["clave"].startswith("aud_panel_")}
    assert set(propios) == {"aud_panel_direccion", "aud_panel_calidad", "aud_panel_planta_lpa", "aud_panel_proveedores"}
    for i in propios.values():
        assert set(i["nombre"]) == set(i["descripcion"]) == {"es", "en", "zh"}
        for b in i["bloques"]:
            m = metricas[b["metrica"]]
            assert m["categoria"] == "auditorias", b
            assert set(b.get("dimensiones") or []) <= set(m.get("dimensiones") or []), b


def _m274():
    spec = importlib.util.spec_from_file_location("m274", REPO / "alembic/versions/274_auditorias_en_campo.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_migracion_274_autonoma_sin_bifurcar_e_igual_que_los_modelos():
    from app.db.base import Base
    import app.models  # noqa: F401
    m = _m274()
    src = (REPO / "alembic/versions/274_auditorias_en_campo.py").read_text(encoding="utf-8")
    assert "app.services" not in src and "app.models" not in src
    for tabla, columnas in m.nombres_de_columnas().items():
        assert columnas <= set(Base.metadata.tables[tabla].c.keys()), tabla
    hijas = [p.name for p in (REPO / "alembic/versions").glob("*.py")
             if re.search(rf'^down_revision\s*=\s*"{m.down_revision}"', p.read_text(encoding="utf-8"), re.M)]
    assert hijas == ["274_auditorias_en_campo.py"]
    # Después de la 274 cuelgan otras (280, PENDIENTE 38): a lo sumo una hija, la cadena no se bifurca (la cabeza
    # única la vigila `alembic heads`).
    assert len([p.name for p in (REPO / "alembic/versions").glob("*.py")
                if re.search(rf'^down_revision\s*=\s*"{m.revision}"', p.read_text(encoding="utf-8"), re.M)]) <= 1


def test_migracion_274_sube_y_baja_en_sqlite():
    import sqlalchemy as sa
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    m = _m274()
    motor = sa.create_engine("sqlite://")
    with motor.begin() as conn:
        md = sa.MetaData()
        for t in ("aud_auditorias", "aud_configuracion", "aud_copias_sin_conexion"):
            sa.Table(t, md, sa.Column("id", sa.String(36), primary_key=True), sa.Column("organization_id", sa.String(36)))
        md.create_all(conn)
        m.op = Operations(MigrationContext.configure(conn))
        m.upgrade()
        m.upgrade()                                                       # idempotente
        insp = sa.inspect(conn)
        assert {"video_max_kb", "in_situ_si_rojo", "in_situ_dias"} <= {c["name"] for c in insp.get_columns("aud_configuracion")}
        cols = {c["name"] for c in insp.get_columns("aud_auditorias")}
        assert {"origen_auditoria_id", "ambito_qr_en", "ambito_qr_coincide"} <= cols
        assert "externo" in {c["name"] for c in insp.get_columns("aud_copias_sin_conexion")}
        assert m.ORIGEN_INDICE in {i["name"] for i in insp.get_indexes("aud_auditorias")}
        m.downgrade()
        m.downgrade()                                                     # idempotente
        insp = sa.inspect(conn)
        assert "origen_auditoria_id" not in {c["name"] for c in insp.get_columns("aud_auditorias")}
        assert "video_max_kb" not in {c["name"] for c in insp.get_columns("aud_configuracion")}
        assert "externo" not in {c["name"] for c in insp.get_columns("aud_copias_sin_conexion")}


@pytest.mark.parametrize("codigo", ["aud_video_demasiado_grande", "aud_ambito_codigo_repetido", "aud_ambito_sin_qr",
                                    "aud_in_situ_no_aplica", "aud_in_situ_ya_existe"])
def test_codigos_nuevos_en_el_catalogo(codigo):
    from app.core.codigos_de_error import MENSAJES_DEL_OPERADOR
    assert codigo in MENSAJES_DEL_OPERADOR
