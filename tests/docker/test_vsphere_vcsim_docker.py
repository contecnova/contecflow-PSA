"""Descubrimiento de vSphere contra `vcsim` en Docker (PENDIENTE 47, agente W2).

`vcsim` es el simulador de vCenter de govmomi (VMware): la misma API SOAP. El compose lo levanta
con 1 centro de datos, 1 clúster, 3 hosts y 4 VM por host (`-host 3 -vm 4`; vcsim añade además
un host suelto con sus VM). Se prueba el código de producción: `discover_vsphere` (lo que acaba
en la CMDB), la paginación del `PropertyCollector`, la prueba de conexión de la ruta
`POST /sd/cmdb/discovery/providers/{id}/test`, la contraseña mala y la verificación del
certificado con la CA de la conexión (`ca_cert`) en un vcsim aparte con certificado propio.
"""
from __future__ import annotations

import datetime
import ipaddress
import json
import socket
import subprocess
import time
import uuid
from types import SimpleNamespace

import pytest

from tests.docker.conftest import exigir

USUARIO, CLAVE = "contecflow", "clave-de-prueba"
IMAGEN = "mirror.gcr.io/vmware/vcsim:v0.56.2"


@pytest.fixture
def conf():
    puerto = exigir("vcsim", plazo=60)
    return {"host": "127.0.0.1", "port": puerto, "user": USUARIO, "password": CLAVE,
            "disable_ssl_verification": True}


def _inventario(conf):
    from pyVim.connect import Disconnect, SmartConnect
    from pyVmomi import vim
    from app.services.cmdb.descubrimiento_vsphere import contexto_tls
    si = SmartConnect(host=conf["host"], port=conf["port"], user=USUARIO, pwd=CLAVE, sslContext=contexto_tls(conf))
    try:
        c = si.RetrieveContent()
        vista = c.viewManager.CreateContainerView(c.rootFolder, [vim.VirtualMachine, vim.HostSystem], True)
        vms = [o for o in vista.view if isinstance(o, vim.VirtualMachine)]
        hosts = [o for o in vista.view if isinstance(o, vim.HostSystem)]
        vista.Destroy()
        return len(vms), len(hosts)
    finally:
        Disconnect(si)


def test_descubre_vm_y_hosts_como_en_vcenter(conf):
    from app.services.cmdb import discovery
    cis = discovery.discover_vsphere(conf)
    vms = [c for c in cis if c["ci_type"] == "virtual_machine"]
    hosts = [c for c in cis if c["ci_type"] == "server"]
    assert (len(vms), len(hosts)) == _inventario(conf)
    vm = vms[0]
    assert vm["status"] == "active" and vm["description"] == "VMware VM — poweredOn"
    uuid.UUID(vm["external_id"])
    attrs = json.loads(vm["attributes"])
    assert attrs["num_cpu"] >= 1 and attrs["memory_mb"] > 0 and attrs["moref"].startswith("vm-")
    host = hosts[0]
    assert host["status"] == "active" and host["external_id"].startswith("host-")
    assert json.loads(host["attributes"])["cpu_cores"] >= 1
    assert len({c["external_id"] for c in cis}) == len(cis)


def test_por_paginas_da_lo_mismo(conf, monkeypatch):
    from app.core.config import settings
    from app.services.cmdb import descubrimiento_vsphere as vs
    from pyVmomi import vim
    with vs.sesion(conf) as si:
        todos, una = vs.propiedades_por_paginas(si, {vim.VirtualMachine: ("name",)}, tam=1000)
        monkeypatch.setattr(settings, "CONECTOR_TAM_PAGINA", 3)
        paginados, paginas = vs.propiedades_por_paginas(si, {vim.VirtualMachine: ("name",)})
        monkeypatch.setattr(settings, "CONECTOR_MAX_PAGINAS", 2)
        with pytest.raises(RuntimeError, match="tope de 2"):
            vs.propiedades_por_paginas(si, {vim.VirtualMachine: ("name",)})
    assert una == 1 and paginas == -(-len(todos) // 3) and paginas > 2
    assert sorted(p["name"] for _, p in paginados) == sorted(p["name"] for _, p in todos)


def test_prueba_de_conexion_y_contrasena_mala(conf):
    from app.services.cmdb import discovery
    proveedor = SimpleNamespace(provider_type="vsphere", config_json=json.dumps(conf))
    r = discovery.probar_proveedor(proveedor)
    assert r["ok"] is True and "API" in r["version"], r
    malo = SimpleNamespace(provider_type="vsphere", config_json=json.dumps({**conf, "password": "mala"}))
    r = discovery.probar_proveedor(malo)
    assert r == {"ok": False, "error": "vim.fault.InvalidLogin", "status": None}
    assert discovery.discover_vsphere({**conf, "password": "mala"}) == []


def _certificado(directorio):
    """CA propia y certificado del servidor para 127.0.0.1 (lo que haría un vCenter con PKI de empresa).

    Con las extensiones que exige la verificación estricta de Python 3.13 (`VERIFY_X509_STRICT`):
    `KeyUsage` y `SubjectKeyIdentifier` en la CA y `AuthorityKeyIdentifier` en el del servidor.
    """
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import NameOID
    ahora = datetime.datetime.now(datetime.timezone.utc)
    clave_ca, clave = ec.generate_private_key(ec.SECP256R1()), ec.generate_private_key(ec.SECP256R1())
    nombre_ca = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "CA de pruebas contecflow")])
    ca = (x509.CertificateBuilder().subject_name(nombre_ca).issuer_name(nombre_ca).public_key(clave_ca.public_key())
          .serial_number(x509.random_serial_number()).not_valid_before(ahora).not_valid_after(ahora + datetime.timedelta(days=1))
          .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
          .add_extension(x509.KeyUsage(digital_signature=False, content_commitment=False, key_encipherment=False,
                                       data_encipherment=False, key_agreement=False, key_cert_sign=True,
                                       crl_sign=True, encipher_only=False, decipher_only=False), critical=True)
          .add_extension(x509.SubjectKeyIdentifier.from_public_key(clave_ca.public_key()), critical=False)
          .sign(clave_ca, hashes.SHA256()))
    cert = (x509.CertificateBuilder().subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "127.0.0.1")]))
            .issuer_name(nombre_ca).public_key(clave.public_key()).serial_number(x509.random_serial_number())
            .not_valid_before(ahora).not_valid_after(ahora + datetime.timedelta(days=1))
            .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]), critical=False)
            .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(clave_ca.public_key()), critical=False)
            .sign(clave_ca, hashes.SHA256()))
    (directorio / "srv.pem").write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    (directorio / "srv.key").write_bytes(clave.private_bytes(serialization.Encoding.PEM,
                                                             serialization.PrivateFormat.TraditionalOpenSSL,
                                                             serialization.NoEncryption()))
    directorio.chmod(0o755)  # vcsim no corre como root: tiene que poder leerlos
    for f in ("srv.pem", "srv.key"):
        (directorio / f).chmod(0o644)
    return ca.public_bytes(serialization.Encoding.PEM).decode()


def _puerto_libre() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def test_certificado_verificado_con_la_ca_de_la_conexion(conf, tmp_path):
    from app.services.cmdb import discovery
    ca = _certificado(tmp_path)
    puerto = _puerto_libre()
    nombre = f"contecflow-vcsim-tls-{uuid.uuid4().hex[:8]}"
    subprocess.run(["docker", "run", "-d", "--rm", "--name", nombre, "-p", f"127.0.0.1:{puerto}:8989",
                    "-v", f"{tmp_path}:/certs:ro", IMAGEN, "-l", "0.0.0.0:8989", "-username", USUARIO,
                    "-password", CLAVE, "-tlscert", "/certs/srv.pem", "-tlskey", "/certs/srv.key",
                    "-host", "1", "-vm", "1"], check=True, capture_output=True, timeout=60)
    try:
        # El puerto lo abre Docker antes de que vcsim escuche: se espera a que vcsim anuncie su URL.
        fin = time.monotonic() + 30
        while time.monotonic() < fin and "GOVC_URL" not in subprocess.run(
                ["docker", "logs", nombre], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                timeout=30).stdout:
            time.sleep(0.5)
        base = {"host": "127.0.0.1", "port": puerto, "user": USUARIO, "password": CLAVE}
        sin_ca = discovery.probar_proveedor(SimpleNamespace(provider_type="vsphere", config_json=json.dumps(base)))
        assert sin_ca["ok"] is False and sin_ca["error"] == "SSLCertVerificationError"
        con_ca = discovery.probar_proveedor(SimpleNamespace(provider_type="vsphere",
                                                            config_json=json.dumps({**base, "ca_cert": ca})))
        assert con_ca["ok"] is True, con_ca
        assert discovery.discover_vsphere({**base, "ca_cert": ca})
    finally:
        subprocess.run(["docker", "rm", "-f", nombre], capture_output=True, timeout=60)
