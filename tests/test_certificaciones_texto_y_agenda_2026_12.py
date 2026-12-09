"""PENDIENTE 39 (09-12-2026): texto oficial desde fichero y agenda y muestras editables.

- `POST /certificaciones/catalogo/texto-oficial/fichero`: subida validada (tope de tamaño de la empresa,
  perfil `TEXT_IMPORT`: solo .csv/.txt/.json, ejecutables fuera), contenido leído como datos (nada se
  ejecuta), mismo cruce que la importación pegada y auditoría con el nombre y la huella del fichero.
- `PATCH /auditorias/{id}` de una auditoría de Certificaciones: agenda y muestras validadas fila a fila,
  con guarda `certificaciones.auditar`, cerradas intocables (409) y el antes/después en la cadena.
"""
from __future__ import annotations

import hashlib
import json

import pytest

from tests.conftest import auth
from tests.test_auditorias_f2 import _preparar
from tests.test_certificaciones import _programa, _usuario, contenido  # noqa: F401 (fixture)

CERT = "/api/v1/certificaciones"
AUD = "/api/v1/auditorias"


def _codigo(e) -> str:
    return e.value.code


# ── Lectura del fichero ──────────────────────────────────────────────────────

@pytest.mark.parametrize("nombre,contenido_,esperado", [
    ("t.csv", "tisax;4.1.1;Texto A\n", [{"marco": "tisax", "id_control": "4.1.1", "texto_oficial": "Texto A"}]),
    ("t.csv", "﻿marco,id_control,texto_oficial,otra\ntisax,4.1.1,\"Uno, dos\",x\n",
     [{"marco": "tisax", "id_control": "4.1.1", "texto_oficial": "Uno, dos"}]),
    ("t.txt", "tisax\t4.1.1\tTab\t4.1.1a\n",
     [{"marco": "tisax", "id_control": "4.1.1", "texto_oficial": "Tab", "id_control_nuevo": "4.1.1a"}]),
    ("t.json", json.dumps([{"marco": "tisax", "id_control": "4.1.1", "texto_oficial": "J", "raro": {"a": 1}}]),
     [{"marco": "tisax", "id_control": "4.1.1", "texto_oficial": "J"}]),
    ("t.json", json.dumps({"filas": [{"marco": "tisax", "id_control": "4.1.1"}]}),
     [{"marco": "tisax", "id_control": "4.1.1"}]),
    # Una «fórmula» o un script se guardan como texto: nada del fichero se interpreta.
    ("t.csv", "tisax;4.1.1;=cmd|' /C calc'!A0\n",
     [{"marco": "tisax", "id_control": "4.1.1", "texto_oficial": "=cmd|' /C calc'!A0"}]),
])
def test_filas_de_fichero_lee_csv_txt_y_json_como_datos(nombre, contenido_, esperado):
    from app.services.certificaciones.texto_oficial import filas_de_fichero
    assert filas_de_fichero(nombre, contenido_.encode("utf-8")) == esperado


@pytest.mark.parametrize("nombre,contenido_,codigo", [
    ("t.csv", "tisax;4.1.1;caf\xe9\n".encode("latin-1"), "cert_texto_oficial_codificacion"),
    ("t.json", b"[{\"marco\": ", "cert_texto_oficial_formato"),
    ("t.json", b"[1, 2]", "cert_texto_oficial_formato"),
    ("t.csv", b"\n\n", "cert_texto_oficial_formato"),
])
def test_filas_de_fichero_rechaza_lo_que_no_entiende(nombre, contenido_, codigo):
    from app.core.errores import ErrorDeDominio
    from app.services.certificaciones.texto_oficial import filas_de_fichero
    with pytest.raises(ErrorDeDominio) as e:
        filas_de_fichero(nombre, contenido_)
    assert _codigo(e) == codigo


def test_filas_de_fichero_tiene_tope_de_filas(monkeypatch):
    from app.core.errores import ErrorDeDominio
    from app.services.certificaciones import texto_oficial
    monkeypatch.setattr(texto_oficial, "MAX_FILAS", 2)
    with pytest.raises(ErrorDeDominio) as e:
        texto_oficial.filas_de_fichero("t.csv", b"a;1\na;2\na;3\n")
    assert _codigo(e) == "cert_texto_oficial_demasiadas_filas"


# ── La ruta de subida ────────────────────────────────────────────────────────

def _subir(client, token, nombre, datos: bytes, tipo="text/csv", titular="Empresa SA"):
    return client.post(f"{CERT}/catalogo/texto-oficial/fichero", headers=auth(token),
                       files={"fichero": (nombre, datos, tipo)}, data={"titular": titular})


def test_subida_importa_y_deja_la_huella_del_fichero_en_la_cadena(client, db, admin_token, contenido):  # noqa: F811
    from app.models.certificaciones import CertCorrespondencia
    from app.models.enterprise import AuditLog
    from app.services.certificaciones import catalogo
    _usuario(db, "admin-test-id")
    catalogo.sembrar(db, "1")
    db.commit()
    datos = "marco;id_control;texto_oficial\ntisax;4.1.1;Texto con licencia\ntisax;9.9.9;no casa\n".encode()
    r = _subir(client, admin_token, "tisax.csv", datos)
    assert r.status_code == 200, r.text
    d = r.json()["data"]
    assert d["actualizados"] == 1 and d["filas"] == 2 and len(d["sin_casar"]) == 1
    db.expire_all()
    c = db.query(CertCorrespondencia).filter(CertCorrespondencia.organization_id == "1",
                                             CertCorrespondencia.id_control == "4.1.1").one()
    assert c.texto_oficial == "Texto con licencia"
    fila = (db.query(AuditLog).filter(AuditLog.resource == "certificaciones", AuditLog.action == "IMPORT")
            .order_by(AuditLog.created_at.desc()).first())
    detalle = " ".join(x or "" for x in (fila.old_values, fila.new_values, fila.metadata_))
    assert hashlib.sha256(datos).hexdigest() in detalle and "tisax.csv" in detalle and "Empresa SA" in detalle


@pytest.mark.parametrize("nombre,datos,tipo,estado", [
    ("ejecutable.csv", b"MZ\x90\x00binario", "text/csv", 415),          # bytes de ejecutable con extensión de texto
    ("script.sh", b"#!/bin/sh\necho hola\n", "text/plain", 415),        # extensión fuera del perfil
    ("hoja.xlsx", b"PK\x03\x04", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", 415),
    ("pagina.csv", b"<html></html>", "text/html", 415),                 # MIME declarado fuera del perfil
])
def test_subida_rechaza_tipos_fuera_del_perfil(client, db, admin_token, contenido, nombre, datos, tipo, estado):  # noqa: F811
    _usuario(db, "admin-test-id")
    r = _subir(client, admin_token, nombre, datos, tipo)
    assert r.status_code == estado, r.text


def test_subida_respeta_el_tope_de_tamano_de_la_empresa(client, db, admin_token, contenido, monkeypatch):  # noqa: F811
    from app.core.config import settings
    _usuario(db, "admin-test-id")
    monkeypatch.setattr(settings, "MAX_FILE_SIZE_MB", 1)
    r = _subir(client, admin_token, "grande.csv", b"tisax;4.1.1;" + b"x" * (1024 * 1024 + 10))
    assert r.status_code == 413, r.text


def test_subida_exige_administrar(client, db, pm_token, contenido):  # noqa: F811
    r = _subir(client, pm_token, "t.csv", b"tisax;4.1.1;x\n")
    assert r.status_code == 403
    assert r.json().get("code") == "capacidad_requerida" or "capacidad_requerida" in r.text


# ── Agenda y muestras ────────────────────────────────────────────────────────

def _auditoria_cert(client, db, token):
    from app.services.auditorias import catalogo
    admin = _preparar(db)
    p = _programa(db, admin)
    catalogo.sembrar_tipos(db, admin.organization_id)
    db.commit()
    r = client.post(AUD, headers=auth(token), json={"programa_cert_id": p.id, "tipo": "interna", "plan": "Alcance"})
    assert r.status_code == 201, r.text
    return r.json()["data"]


def test_agenda_y_muestras_se_validan_y_quedan_en_la_cadena(client, db, admin_token, contenido):  # noqa: F811
    from app.models.enterprise import AuditLog
    a = _auditoria_cert(client, db, admin_token)
    agenda = [{"fecha": "2027-01-15", "hora_inicio": "09:00", "hora_fin": "10:30", "tema": " Apertura ",
               "lugar": "Sala 1", "participantes": "Dirección", "sobra": "fuera"}]
    muestras = [{"control": "A.5.15", "descripcion": "Altas y bajas de 2026", "referencia": "REQ-1"}]
    r = client.patch(f"{AUD}/{a['id']}", headers=auth(admin_token), json={"agenda": agenda, "muestras": muestras})
    assert r.status_code == 200, r.text
    d = r.json()["data"]
    assert d["agenda"] == [{"fecha": "2027-01-15", "hora_inicio": "09:00", "hora_fin": "10:30", "tema": "Apertura",
                            "lugar": "Sala 1", "participantes": "Dirección"}]
    assert d["muestras"] == [{"control": "A.5.15", "descripcion": "Altas y bajas de 2026", "referencia": "REQ-1",
                              "estado": "pedida"}]
    fila = (db.query(AuditLog).filter(AuditLog.resource == "certificaciones", AuditLog.action == "UPDATE")
            .order_by(AuditLog.created_at.desc()).first())
    detalle = " ".join(x or "" for x in (fila.old_values, fila.new_values, fila.metadata_))
    assert "Apertura" in detalle and "A.5.15" in detalle


@pytest.mark.parametrize("cambio,campo", [
    ({"agenda": [{"fecha": "2027-01-15"}]}, "agenda.tema"),
    ({"agenda": [{"tema": "x", "hora_inicio": "25:00"}]}, "agenda.hora_inicio"),
    ({"agenda": [{"tema": "x", "hora_inicio": "11:00", "hora_fin": "10:00"}]}, "agenda.hora_fin"),
    ({"agenda": [{"tema": "x", "fecha": "15/01/2027"}]}, "agenda.fecha"),
    ({"agenda": ["texto suelto"]}, "agenda"),
    ({"muestras": [{"control": "A.5.15"}]}, "muestras.descripcion"),
    ({"muestras": [{"descripcion": "x", "estado": "perdida"}]}, "muestras.estado"),
])
def test_agenda_y_muestras_no_validas_dan_422(client, db, admin_token, contenido, cambio, campo):  # noqa: F811
    a = _auditoria_cert(client, db, admin_token)
    r = client.patch(f"{AUD}/{a['id']}", headers=auth(admin_token), json=cambio)
    assert r.status_code == 422, r.text
    assert campo in r.text


def test_auditoria_cerrada_no_cambia_agenda_ni_muestras(client, db, admin_token, contenido):  # noqa: F811
    a = _auditoria_cert(client, db, admin_token)
    r = client.patch(f"{AUD}/{a['id']}", headers=auth(admin_token), json={"estado": "cerrada", "conclusion": "favorable"})
    assert r.status_code == 200, r.text
    r = client.patch(f"{AUD}/{a['id']}", headers=auth(admin_token), json={"muestras": [{"descripcion": "tarde"}]})
    assert r.status_code == 409 and "cert_auditoria_cerrada" in r.text


def test_agenda_exige_certificaciones_auditar(client, db, admin_token, dev_token, contenido):  # noqa: F811
    a = _auditoria_cert(client, db, admin_token)
    r = client.patch(f"{AUD}/{a['id']}", headers=auth(dev_token), json={"agenda": [{"tema": "x"}]})
    assert r.status_code in (403, 404), r.text
