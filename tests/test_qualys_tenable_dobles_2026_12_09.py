"""Qualys VM y Tenable.io con dobles HTTP fieles (PENDIENTE 47).

El doble sustituye `app.core.outbound_url.peticion` (la única salida) y responde con la forma
documentada de cada API:
- Qualys VM API v2 `POST /api/2.0/fo/asset/host/vm/detection/`: `HOST_LIST_VM_DETECTION_OUTPUT`
  con `<WARNING><CODE>1980</CODE><URL>…&amp;id_min=N</URL></WARNING>` si la respuesta viene
  truncada; 409 al pasar la concurrencia de la suscripción; `host list` para la prueba.
- Tenable.io `POST /vulns/export` → `{export_uuid}`, `GET …/status` (`QUEUED` → `FINISHED` con
  `chunks_available`), `GET …/chunks/{n}` (lista de vulnerabilidades), 429 con `Retry-After`,
  y `GET /session` para la prueba de conexión.
"""
from __future__ import annotations

from types import SimpleNamespace

import httpx
import pytest


def _resp(status=200, *, json=None, text=None, headers=None):
    if json is not None:
        return httpx.Response(status, json=json, headers=headers, request=httpx.Request("GET", "https://x.test"))
    return httpx.Response(status, text=text or "", headers={"content-type": "text/xml", **(headers or {})},
                          request=httpx.Request("GET", "https://x.test"))


@pytest.fixture
def red(monkeypatch):
    from app.core import outbound_url, reintentos_http
    esperas, vistas, guion = [], [], []
    monkeypatch.setattr(reintentos_http, "dormir", esperas.append)

    def peticion(metodo, url, **kw):
        vistas.append((metodo, url, kw.get("data"), kw.get("json")))
        return guion.pop(0)
    monkeypatch.setattr(outbound_url, "peticion", peticion)
    return SimpleNamespace(esperas=esperas, vistas=vistas, guion=guion)


def _deteccion(host_id, qid, warning_id_min=None):
    aviso = (f"<WARNING><CODE>1980</CODE><TEXT>1000 record limit exceeded. Use URL to get next batch of results."
             f"</TEXT><URL><![CDATA[https://qualysapi.qualys.eu/api/2.0/fo/asset/host/vm/detection/?action=list"
             f"&truncation_limit=1000&id_min={warning_id_min}]]></URL></WARNING>") if warning_id_min else ""
    return f"""<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE HOST_LIST_VM_DETECTION_OUTPUT SYSTEM "https://qualysapi.qualys.eu/api/2.0/fo/asset/host/vm/detection/host_list_vm_detection_output.dtd">
<HOST_LIST_VM_DETECTION_OUTPUT><RESPONSE><DATETIME>2026-12-09T09:00:00Z</DATETIME><HOST_LIST>
<HOST><ID>{host_id}</ID><IP>10.0.0.{host_id}</IP><TRACKING_METHOD>IP</TRACKING_METHOD>
<DNS><![CDATA[srv{host_id}.empresa.local]]></DNS><DETECTION_LIST><DETECTION><QID>{qid}</QID><TYPE>Confirmed</TYPE>
<SEVERITY>5</SEVERITY><STATUS>Active</STATUS><FIRST_FOUND_DATETIME>2026-11-01T00:00:00Z</FIRST_FOUND_DATETIME>
</DETECTION></DETECTION_LIST></HOST></HOST_LIST>{aviso}</RESPONSE></HOST_LIST_VM_DETECTION_OUTPUT>"""


def test_qualys_pagina_con_id_min_y_reintenta_el_409(red):
    from app.services.cmdb_software.riesgo import terceros
    red.guion += [_resp(409, text="<SIMPLE_RETURN><CODE>1960</CODE></SIMPLE_RETURN>"),
                  _resp(text=_deteccion(1, 38739, warning_id_min=2)), _resp(text=_deteccion(2, 38170))]
    conf = {"url": "https://qualysapi.qualys.eu", "username": "u", "password": "p", "with_kb": False}
    filas = terceros.recoger_qualys(conf)
    assert len(filas) == 2 and len(red.esperas) == 1
    assert red.vistas[2][2]["id_min"] == "2" and "id_min" not in red.vistas[1][2]


def test_prueba_de_qualys_ligera_aunque_haya_mas_de_1000_equipos(red):
    from app.services.cmdb_software.riesgo import terceros
    red.guion.append(_resp(text="""<?xml version="1.0" encoding="UTF-8" ?><HOST_LIST_OUTPUT><RESPONSE>
<HOST_LIST><HOST><ID>1</ID><IP>10.0.0.1</IP></HOST></HOST_LIST><WARNING><CODE>1980</CODE>
<URL><![CDATA[https://qualysapi.qualys.eu/api/2.0/fo/asset/host/?action=list&id_min=2]]></URL></WARNING>
</RESPONSE></HOST_LIST_OUTPUT>"""))
    r = terceros._probar_qualys({"url": "https://qualysapi.qualys.eu", "username": "u", "password": "p"})
    assert r == {"ok": True, "verificado": "credencial_y_uso", "devices": 1}
    metodo, url, datos, _ = red.vistas[0]
    assert url.endswith("/api/2.0/fo/asset/host/") and datos == {"action": "list", "truncation_limit": 1}


def _vuln(n):
    return {"asset": {"uuid": f"a-{n}", "hostname": f"srv{n}", "ipv4": f"10.0.0.{n}"},
            "plugin": {"id": 19506 + n, "name": f"Plugin {n}", "cve": [f"CVE-2024-000{n}"], "cvss3_base_score": 9.8},
            "severity": "critical", "state": "OPEN", "first_found": "2026-11-01T00:00:00.000Z"}


def test_tenable_exportacion_asincrona_con_trozos_y_429(red):
    from app.services.cmdb_software.riesgo import terceros
    uuid_ = "d1e3c1a8-0000-4000-8000-000000000001"
    red.guion += [_resp(json={"export_uuid": uuid_}),
                  _resp(json={"status": "QUEUED", "chunks_available": []}),
                  _resp(json={"status": "FINISHED", "chunks_available": [1, 2]}),
                  _resp(429, json={"statusCode": 429, "error": "Too Many Requests"}, headers={"Retry-After": "7"}),
                  _resp(json=[_vuln(1)]), _resp(json=[_vuln(2)])]
    filas = terceros.recoger_tenable({"access_key": "a", "secret_key": "s", "poll_seconds": 1})
    assert len(filas) == 2
    assert red.esperas == [1.0, 7.0]   # una consulta de estado en cola y el Retry-After del 429
    assert red.vistas[0][3] == {"num_assets": 500}
    assert red.vistas[-1][1].endswith(f"/vulns/export/{uuid_}/chunks/2")


def test_prueba_de_tenable_no_lanza_exportaciones(red):
    from app.services.cmdb_software.riesgo import terceros
    red.guion.append(_resp(json={"id": 2, "username": "api@empresa.test", "permissions": 64}))
    assert terceros._probar_tenable({"access_key": "a", "secret_key": "s"}) == {"ok": True, "verificado": "credencial"}
    assert [(m, u) for m, u, *_ in red.vistas] == [("GET", "https://cloud.tenable.com/session")]
