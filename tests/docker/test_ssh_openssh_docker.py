"""Escaneo de software por SSH contra un OpenSSH real (PENDIENTE 47).

El código de producción (`escaneos._ssh`, `recoger`) contra el contenedor `openssh`
(Alpine, usuario y clave de prueba): clave de equipo en `known_hosts` con `RejectPolicy`,
clave de equipo desconocida rechazada, contraseña mala, la orden de la prueba de
conexión y el inventario (sistema, paquetes `apk` con su purl).
"""
from __future__ import annotations

import socket

import pytest

from tests.docker.conftest import PUERTOS, exigir

USUARIO, CLAVE = "escaneo", "clave-de-prueba"


def _known_hosts(puerto: int) -> str:
    """Lo que daría `ssh-keyscan -p <puerto> 127.0.0.1` (la clave pública del equipo)."""
    import paramiko
    with socket.create_connection(("127.0.0.1", puerto), timeout=10) as sock:
        t = paramiko.Transport(sock)
        t.start_client(timeout=10)
        clave = t.get_remote_server_key()
        t.close()
    return f"[127.0.0.1]:{puerto} {clave.get_name()} {clave.get_base64()}"


@pytest.fixture
def conf():
    puerto = exigir("openssh", plazo=60)
    return {"hosts": f"127.0.0.1:{puerto}", "username": USUARIO, "password": CLAVE,
            "known_hosts": _known_hosts(puerto), "timeout": 20, "all_packages": True}


def test_inventario_real_por_ssh(conf):
    from app.services.cmdb_software import escaneos
    [inv] = escaneos.recoger("sw_ssh", conf)
    assert "error" not in inv, inv
    assert inv["host"]["os_type"] == "linux" and inv["host"]["kernel_version"]
    nombres = {i["name"] for i in inv["instances"]}
    assert "Alpine Linux" in nombres
    so = next(i for i in inv["instances"] if i["name"] == "Alpine Linux")
    assert so["cpe"].startswith("cpe:2.3:o:alpinelinux:alpine_linux:")
    openssh = [i for i in inv["instances"] if i.get("key", "").startswith("pkg:apk:openssh")]
    assert openssh and openssh[0]["purl"].startswith("pkg:apk/alpine/openssh")


def test_la_orden_de_la_prueba_de_conexion(conf):
    from app.services.cmdb_software import escaneos
    ejecutar, cerrar = escaneos._ssh(conf["hosts"], conf)
    try:
        rc, salida = ejecutar("uname -sr")
    finally:
        cerrar()
    assert rc == 0 and salida.startswith("Linux ")


def test_clave_de_equipo_desconocida_y_contrasena_mala(conf):
    from app.services.cmdb_software import escaneos
    sin_clave = {k: v for k, v in conf.items() if k != "known_hosts"}
    [r] = escaneos.recoger("sw_ssh", sin_clave)
    assert r["error"] == "SSHException" and "not found in known_hosts" in r["detail"]

    [r] = escaneos.recoger("sw_ssh", {**conf, "password": "mala"})
    assert r["error"] == "AuthenticationException"

    otra = conf["known_hosts"].rsplit(" ", 1)[0] + " " + "AAAAC3NzaC1lZDI1NTE5AAAAIBkU0r2l4b0K3jA9p8Z1y7Ww6Q1Xc5fYQ2c1qk1n0m4M"
    [r] = escaneos.recoger("sw_ssh", {**conf, "known_hosts": otra})
    assert "error" in r, "una clave de equipo distinta tiene que rechazarse"
