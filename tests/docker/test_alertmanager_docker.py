"""Alertmanager real → entrada de alertas de contecflow (PENDIENTE 47).

Se dispara una alerta en Alertmanager (API v2) y se recibe, en un servidor HTTP del propio
test, la notificación que Alertmanager manda al webhook configurado en
tests/docker/config/alertmanager.yml. Con esa carga **real** se comprueba lo que hace
contecflow: el token por `Authorization: Bearer`, `version: "4"`, la clave por `fingerprint`
y el paso de `firing` a `resolved`. La carga recibida se guarda en
tests/docker/muestras/alertmanager_webhook.json para el test sin Docker.
"""
from __future__ import annotations

import json
import threading
import time
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import httpx
import pytest

from tests.docker.conftest import CARPETA, exigir

PUERTO_RECEPTOR = 18099
TOKEN = "token-de-prueba-alertmanager"


@pytest.fixture
def receptor():
    recibidas: list[tuple[dict, dict]] = []

    class _H(BaseHTTPRequestHandler):
        def do_POST(self):  # noqa: N802
            cuerpo = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            recibidas.append((dict(self.headers), json.loads(cuerpo)))
            self.send_response(200)
            self.end_headers()

        def log_message(self, *a):
            pass

    servidor = ThreadingHTTPServer(("0.0.0.0", PUERTO_RECEPTOR), _H)
    hilo = threading.Thread(target=servidor.serve_forever, daemon=True)
    hilo.start()
    yield recibidas
    servidor.shutdown()


def _esperar(recibidas, n, plazo=60):
    fin = time.monotonic() + plazo
    while len(recibidas) < n and time.monotonic() < fin:
        time.sleep(0.5)
    assert len(recibidas) >= n, f"Alertmanager no notificó ({len(recibidas)}/{n}) en {plazo}s"


def test_alertmanager_real_notifica_y_contecflow_lo_entiende(receptor):
    from app.services.service_desk import monitoring_ingest as svc

    puerto = exigir("alertmanager", plazo=30)
    base = f"http://127.0.0.1:{puerto}/api/v2/alerts"
    etiquetas = {"alertname": f"DiscoLleno{int(time.time())}", "instance": "srv-pruebas-01", "severity": "critical"}
    notas = {"summary": "Disco al 95 %", "description": "/var al 95 % en srv-pruebas-01"}
    inicio = datetime.now(timezone.utc)
    r = httpx.post(base, json=[{"labels": etiquetas, "annotations": notas, "startsAt": inicio.isoformat()}])
    assert r.status_code == 200, r.text
    _esperar(receptor, 1)

    cabeceras, carga = receptor[0]
    assert carga["version"] == "4"
    assert cabeceras.get("Authorization") == f"Bearer {TOKEN}"
    assert svc.token_de_cabeceras(None, cabeceras["Authorization"]) == TOKEN
    alertas = svc.leer(carga)
    assert len(alertas) == 1
    a = alertas[0]
    assert a.estado == "firing" and a.gravedad == "critical" and a.titulo == "Disco al 95 %"
    assert a.ci == "srv-pruebas-01"
    huella = carga["alerts"][0]["fingerprint"]
    assert a.clave == f"alertmanager:{huella}"

    # Se recupera: la misma alerta con endsAt en el pasado → notificación `resolved`.
    fin = datetime.now(timezone.utc) - timedelta(seconds=1)
    r = httpx.post(base, json=[{"labels": etiquetas, "annotations": notas, "startsAt": inicio.isoformat(),
                                "endsAt": fin.isoformat()}])
    assert r.status_code == 200
    _esperar(receptor, 2)
    _, resuelta = receptor[-1]
    alerta = svc.leer(resuelta)[0]
    assert alerta.estado == "resolved" and alerta.clave == a.clave   # misma clave → cierra la misma

    muestras = CARPETA / "muestras"
    muestras.mkdir(exist_ok=True)
    (muestras / "alertmanager_webhook.json").write_text(
        json.dumps({"firing": carga, "resolved": resuelta}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
