"""vSphere sin Docker (PENDIENTE 47, agente W2): de propiedades a CI, TLS y prueba de conexión.

Contra vcsim real: tests/docker/test_vsphere_vcsim_docker.py.
"""
from __future__ import annotations

import json
import ssl
from types import SimpleNamespace

from app.services.cmdb import descubrimiento_vsphere as vs


def test_vm_y_host_como_ci():
    vm = vs.vm_como_ci(SimpleNamespace(_moId="vm-1"), {
        "name": "web01", "config.instanceUuid": "u-1", "config.guestFullName": "Ubuntu", "config.hardware.numCPU": 2,
        "config.hardware.memoryMB": 4096, "guest.ipAddress": "10.0.0.5", "runtime.powerState": "poweredOff"},
        "2026-12-09T00:00:00", "vsphere")
    assert (vm["external_id"], vm["status"], vm["hostname"], vm["ip_address"]) == ("u-1", "maintenance", "web01", "10.0.0.5")
    assert json.loads(vm["attributes"]) == {"num_cpu": 2, "memory_mb": 4096, "guest_os": "Ubuntu",
                                            "power_state": "poweredOff", "moref": "vm-1"}
    host = vs.host_como_ci(SimpleNamespace(_moId="host-9"), {
        "name": "esx1", "runtime.connectionState": "connected", "summary.hardware.cpuModel": "Xeon",
        "summary.hardware.memorySize": 8 * 1024 ** 3}, "t", "vsphere")
    assert host["status"] == "active" and host["external_id"] == "host-9"
    assert json.loads(host["attributes"])["memory_mb"] == 8192


def test_tls_verifica_por_defecto():
    assert vs.contexto_tls({}).verify_mode == ssl.CERT_REQUIRED
    assert vs.contexto_tls({"disable_ssl_verification": True}).verify_mode == ssl.CERT_NONE


def test_prueba_de_conexion_de_vsphere_enrutada(monkeypatch):
    from app.services.cmdb import discovery
    vistos = []
    monkeypatch.setattr(vs, "probar", lambda conf: vistos.append(conf) or {"ok": True})
    r = discovery.probar_proveedor(SimpleNamespace(provider_type="vsphere", config_json='{"host": "vc"}'))
    assert r == {"ok": True} and vistos == [{"host": "vc"}]
    r = discovery.probar_proveedor(SimpleNamespace(provider_type="azure", config_json="{}"))
    assert r == {"ok": False, "code": "cmdb_discovery_sin_prueba"}
