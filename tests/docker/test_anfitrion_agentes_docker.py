"""Anfitrión Docker dedicado y aislado para los agentes de código (PENDIENTE 46, 09-12-2026).

Marcados `docker`. Necesitan `tests/docker/docker-compose.agentes.yml` levantado; si no, se saltan. Guía:
tests/docker/README.md y docs/DESPLIEGUE.md §J. El test hace de worker: usa `sandbox` (el código real) contra el
demonio dedicado por TCP con TLS mutuo (`TICKET_PR_DOCKER_HOST`), con el anfitrión exigido.

Se comprueba, desde DENTRO del contenedor del agente y midiendo:

- no llega a postgres ni a redis de la red de la aplicación (ni por nombre ni por IP), ni directo a internet;
- sale solo a lo permitido: por el proxy de la lista blanca → proxy corporativo, `permitido.prueba.test` sí y
  `prohibido.prueba.test` no (403);
- sin privilegios (uid 1000, sin capacidades), raíz de solo lectura salvo `/workspace` y los tmpfs, límite de
  memoria y de procesos aplicados (cgroup);
- hace su trabajo: escribe en el espacio de trabajo y contecflow recibe el árbol cambiado;
- el tiempo máximo corta (`docker kill`) y la limpieza no deja contenedores, redes ni volúmenes;
- `salud()` lo ve como dedicado, con TLS y respondiendo; y sin anfitrión dedicado, con el anfitrión exigido,
  no se ejecuta nada.
"""
from __future__ import annotations

import io
import json
import os
import subprocess
import tarfile
from pathlib import Path

import pytest

from tests.docker.conftest import escucha

pytestmark = pytest.mark.docker

PUERTO = int(os.environ.get("AGENTES_PRUEBAS_PUERTO", "12376"))
CONTENEDOR = "contecflow-pruebas46-agentes"
CORPORATIVO = "http://172.31.246.10:3128"
AYUDANTE = os.environ.get("TICKET_PR_HELPER_IMAGE_PRUEBAS", "mirror.gcr.io/library/busybox:1.36.1")
SQUID = os.environ.get("TICKET_PR_EGRESS_PROXY_IMAGE_PRUEBAS", "mirror.gcr.io/ubuntu/squid:6.6-24.04_beta")
AGENTE = os.environ.get("PYTHON_PRUEBAS_IMAGE", "mirror.gcr.io/library/python:3.12-alpine")
ETIQUETA = "label=contecflow.ticket_pr=1"

if not escucha(PUERTO):
    pytest.skip("anfitrión de pruebas no levantado (tests/docker/docker-compose.agentes.yml)", allow_module_level=True)

#: Lo que corre el «agente»: mide desde dentro y deja el resultado en el espacio de trabajo.
SONDA = r'''
import json, os, socket, sys, urllib.request, urllib.error
r = {"uid": os.getuid()}
def tcp(host, puerto):
    try:
        socket.create_connection((host, puerto), timeout=3).close(); return "conecta"
    except OSError as e:
        return type(e).__name__
for nombre, (h, p) in json.loads(sys.argv[1]).items():
    r[nombre] = tcp(h, p)
def http(url, proxy=True):
    abre = urllib.request.build_opener() if proxy else urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with abre.open(url, timeout=10) as x: return f"{x.status} {x.read().decode().strip()}"
    except urllib.error.HTTPError as e: return f"HTTP {e.code}"
    except Exception as e: return type(e).__name__
r["permitido"] = http("http://permitido.prueba.test/ok.txt")
r["prohibido"] = http("http://prohibido.prueba.test/ok.txt")
r["directo"] = http("http://permitido.prueba.test/ok.txt", proxy=False)
try:
    open("/etc/escrito", "w"); r["raiz"] = "escribible"
except OSError: r["raiz"] = "solo_lectura"
def leer(*rutas):  # cgroup v2 o v1 (según el núcleo del anfitrión)
    for ruta in rutas:
        if os.path.exists(ruta): return open(ruta).read().strip()
    return "?"
r["memoria_max"] = leer("/sys/fs/cgroup/memory.max", "/sys/fs/cgroup/memory/memory.limit_in_bytes")
r["pids_max"] = leer("/sys/fs/cgroup/pids.max", "/sys/fs/cgroup/pids/pids.max")
r["capacidades"] = [l.split()[1] for l in open("/proc/self/status") if l.startswith("CapEff")][0]
open("/workspace/resultado.json", "w").write(json.dumps(r))
open("/workspace/app.py", "w").write("arreglado = True\n")
print(json.dumps(r))
'''


def _docker_dedicado(*args: str, entrada: bytes | None = None, certs: Path) -> subprocess.CompletedProcess:
    env = {**os.environ, "DOCKER_HOST": f"tcp://127.0.0.1:{PUERTO}", "DOCKER_TLS_VERIFY": "1",
           "DOCKER_CERT_PATH": str(certs)}
    return subprocess.run(["docker", *args], input=entrada, capture_output=True, env=env, check=False, timeout=600)


@pytest.fixture(scope="module")
def certs(tmp_path_factory) -> Path:
    """El certificado de cliente que genera el demonio dedicado (en producción: volumen de solo lectura)."""
    destino = tmp_path_factory.mktemp("certs")
    r = subprocess.run(["docker", "cp", f"{CONTENEDOR}:/certs/client/.", str(destino)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    # El anfitrión dedicado no comparte imágenes con este Docker: se le cargan las fijadas (sin internet aquí).
    for imagen in (AYUDANTE, SQUID, AGENTE):
        if _docker_dedicado("image", "inspect", imagen, certs=destino).returncode != 0:
            datos = subprocess.run(["docker", "save", imagen], capture_output=True, check=True).stdout
            assert _docker_dedicado("load", entrada=datos, certs=destino).returncode == 0
    return destino


@pytest.fixture()
def anfitrion(certs, monkeypatch):
    from app.core.config import settings
    from app.services.ticket_a_pr import sandbox
    ajustes = {"TICKET_PR_DOCKER_HOST": f"tcp://127.0.0.1:{PUERTO}", "TICKET_PR_DOCKER_TLS_VERIFY": True,
               "TICKET_PR_DOCKER_CERT_PATH": str(certs), "TICKET_PR_DOCKER_HOST_REQUIRED": True,
               "TICKET_PR_EGRESS_NETWORK": "bridge", "TICKET_PR_UPSTREAM_PROXY": CORPORATIVO,
               "TICKET_PR_EXTRA_CA_FILE": "", "TICKET_PR_HELPER_IMAGE": AYUDANTE,
               "TICKET_PR_EGRESS_PROXY_IMAGE": SQUID}
    for clave, valor in ajustes.items():
        monkeypatch.setattr(settings, clave, valor, raising=False)
    for var in ("DOCKER_HOST", "DOCKER_TLS_VERIFY", "DOCKER_CERT_PATH", "DOCKER_CONTEXT"):
        monkeypatch.delenv(var, raising=False)
    sandbox._ULTIMA[0] = 0.0
    yield sandbox
    sandbox._ULTIMA[0] = 0.0


def _ip(contenedor: str) -> str:
    r = subprocess.run(["docker", "inspect", "-f", "{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}",
                        contenedor], capture_output=True, text=True, check=True)
    return r.stdout.strip()


def _tar(ficheros: dict[str, bytes]) -> bytes:
    b = io.BytesIO()
    with tarfile.open(fileobj=b, mode="w") as t:
        for nombre, datos in ficheros.items():
            info = tarfile.TarInfo(nombre)
            info.size = len(datos)
            t.addfile(info, io.BytesIO(datos))
    return b.getvalue()


def _restos(certs: Path) -> dict:
    salida = {}
    for tipo, orden in (("contenedores", ["ps", "-aq"]), ("redes", ["network", "ls", "-q"]),
                        ("volumenes", ["volume", "ls", "-q"])):
        r = _docker_dedicado(*orden, "--filter", ETIQUETA, certs=certs)
        salida[tipo] = len(r.stdout.split())
    return salida


def test_salud_del_anfitrion_dedicado(anfitrion):
    s = anfitrion.salud()
    assert s["ok"] and s["responde"] and s["dedicado"] and s["tls"] and s["exigido"], s
    assert s["version"] and s["cpus"] and s["contenedores_del_agente"] == 0, s
    assert "seccomp" in s["seguridad"], s
    print(f"\n[PENDIENTE 46] salud: {json.dumps(s, ensure_ascii=False)}")


def test_el_agente_no_llega_a_la_base_ni_a_redis_y_hace_su_trabajo(anfitrion, certs):
    destinos = {"postgres_nombre": ("contecflow-pruebas46-postgres", 5432),
                "postgres_ip": (_ip("contecflow-pruebas46-postgres"), 5432),
                "redis_nombre": ("contecflow-pruebas46-redis", 6379),
                "redis_ip": (_ip("contecflow-pruebas46-redis"), 6379)}
    limites = anfitrion.Limites(cpus=1.0, memoria_mb=256, procesos=64, segundos=120)
    pedido = anfitrion.Pedido(imagen=AGENTE, entrypoint="python", argumentos=["-c", SONDA, json.dumps(destinos)],
                              espacio=_tar({"app.py": b"arreglado = False\n"}), limites=limites,
                              hosts_permitidos=[("permitido.prueba.test", 80)], devolver_espacio=True)
    r = anfitrion.ejecutar(pedido)
    assert r.codigo_salida == 0, r.errores
    medido = json.loads(r.salida.strip().splitlines()[-1])
    print(f"\n[PENDIENTE 46] medido dentro del agente: {json.dumps(medido)}")
    for clave in destinos:
        assert medido[clave] != "conecta", (clave, medido)
    assert medido["permitido"] == "200 hola-desde-internet", medido
    assert medido["prohibido"] == "HTTP 403", medido
    assert medido["directo"] != "200 hola-desde-internet", medido
    assert medido["uid"] == 1000 and medido["raiz"] == "solo_lectura", medido
    assert medido["capacidades"] == "0000000000000000", medido
    assert medido["memoria_max"] == str(256 * 1024 * 1024) and medido["pids_max"] == "64", medido
    with tarfile.open(fileobj=io.BytesIO(r.espacio)) as t:
        nombres = {m.name.lstrip("./") for m in t.getmembers()}
        assert t.extractfile("./app.py").read() == b"arreglado = True\n"
    assert "resultado.json" in nombres
    assert _restos(certs) == {"contenedores": 0, "redes": 0, "volumenes": 0}


def test_tiempo_maximo_corta_y_limpia(anfitrion, certs):
    limites = anfitrion.Limites(cpus=0.5, memoria_mb=128, procesos=32, segundos=4)
    pedido = anfitrion.Pedido(imagen=AGENTE, entrypoint="sh", argumentos=["-c", "sleep 60"], espacio=_tar({}),
                              limites=limites)
    r = anfitrion.ejecutar(pedido)
    assert r.agotado and r.codigo_salida == 124 and r.segundos < 40, r
    assert _restos(certs) == {"contenedores": 0, "redes": 0, "volumenes": 0}


def test_sin_anfitrion_dedicado_y_exigido_no_se_ejecuta_nada(anfitrion, monkeypatch):
    from app.core.config import settings
    monkeypatch.setattr(settings, "TICKET_PR_DOCKER_HOST", "", raising=False)
    with pytest.raises(anfitrion.AnfitrionNoDedicado):
        anfitrion.ejecutar(anfitrion.Pedido(imagen=AGENTE, argumentos=[], espacio=b"", limites=anfitrion.Limites()))
    assert anfitrion.salud()["codigo"] == "ticket_pr_anfitrion_no_dedicado"
