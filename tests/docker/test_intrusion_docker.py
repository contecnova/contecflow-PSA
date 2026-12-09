"""Pruebas de intrusión con nuclei de verdad en Docker (PENDIENTE 54, DECISIONES §8).

Control positivo: un servidor de pega sin cabeceras y que sirve un `.env` debe dar los hallazgos de las plantillas
del producto (y el resultado «no superada»). Lo que se midió contra la API en producción está en
docs/seguridad/pruebas_de_intrusion.md. Se salta si no hay Docker o la imagen de nuclei.
"""
from __future__ import annotations

import socket
import subprocess
import sys
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

import pruebas_intrusion as pi  # noqa: E402


def _imagen_presente() -> bool:
    if not pi.docker_disponible():
        return False
    imagen = pi.ajuste("INTRUSION_IMAGEN_NUCLEI")
    return subprocess.run(["docker", "image", "inspect", imagen], capture_output=True).returncode == 0


pytestmark = pytest.mark.skipif(not _imagen_presente(), reason="sin Docker o sin la imagen de nuclei")


@pytest.fixture
def servidor_vulnerable(tmp_path):
    (tmp_path / ".env").write_text("SECRET_KEY=filtrada\n")
    (tmp_path / "health").write_text("ok")
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        puerto = s.getsockname()[1]
    servidor = ThreadingHTTPServer(("127.0.0.1", puerto), partial(SimpleHTTPRequestHandler, directory=str(tmp_path)))
    hilo = threading.Thread(target=servidor.serve_forever, daemon=True)
    hilo.start()
    yield f"http://127.0.0.1:{puerto}"
    servidor.shutdown()


def test_las_plantillas_validan():
    r = subprocess.run(["docker", "run", "--rm", "-v", f"{pi.PLANTILLAS}:/t:ro", pi.ajuste("INTRUSION_IMAGEN_NUCLEI"),
                        "-duc", "-validate", "-t", "/t"], capture_output=True, text=True)
    assert r.returncode == 0 and "validated successfully" in (r.stdout + r.stderr), r.stderr[-800:]


def test_detecta_un_servidor_vulnerable(servidor_vulnerable, tmp_path, monkeypatch):
    monkeypatch.setenv("INTRUSION_DIR", str(tmp_path / "informes"))
    resumen, salida = pi.pruebas(servidor_vulnerable, None, con_zap=False, con_nuclei=True)
    reglas = {(h["regla"], h["gravedad"]) for h in resumen["hallazgos"]}
    assert ("contecflow-ficheros-sensibles", "high") in reglas
    assert ("contecflow-cabeceras-de-seguridad", "medium") in reglas
    assert resumen["falla"] and (salida / "resumen.md").exists()
