"""Descubrimiento de Azure con el SDK real contra un doble HTTPS fiel (PENDIENTE 47, agente W2).

No hay emulador de Azure Resource Manager. El doble es un servidor HTTPS local (CA propia) con lo
documentado de Entra ID y ARM:

- `GET {authority}/{tenant}/v2.0/.well-known/openid-configuration` y
  `POST {authority}/{tenant}/oauth2/v2.0/token` (`grant_type=client_credentials`, `client_secret`,
  `scope={resource_manager}/.default`); secreto malo → 401 `invalid_client` (AADSTS7000215);
- `GET /subscriptions/{s}/providers/Microsoft.Compute/virtualMachines` con `nextLink` absoluto y,
  con `statusOnly=true`, el `instanceView` de cada máquina; un 429 con `Retry-After` la primera vez;
- por grupo de recursos, `…/resourceGroups/{rg}/…/virtualMachines` y `…/{vm}/instanceView`.

https://learn.microsoft.com/rest/api/compute/virtual-machines/list-all
https://learn.microsoft.com/entra/identity-platform/v2-oauth2-client-creds-grant-flow
"""
from __future__ import annotations

import datetime
import ipaddress
import json
import ssl
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import pytest

pytest.importorskip("azure.mgmt.compute")
pytest.importorskip("azure.identity")

TENANT, SUB, CLIENTE, SECRETO = "inquilino-1", "00000000-0000-0000-0000-000000000001", "app-1", "secreto-de-prueba"


def _vm(n: int, rg: str, estado: str) -> dict:
    return {"id": f"/subscriptions/{SUB}/resourceGroups/{rg}/providers/Microsoft.Compute/virtualMachines/vm{n}",
            "name": f"vm{n}", "location": "westeurope", "tags": {"Environment": "staging"} if n == 1 else {},
            "properties": {"hardwareProfile": {"vmSize": "Standard_B2s"},
                           "storageProfile": {"imageReference": {"sku": "22_04-lts"}, "osDisk": {"osType": "Linux"}}},
            "_estado": estado}


VMS = [_vm(1, "rg-web", "running"), _vm(2, "rg-web", "deallocated"), _vm(3, "RG-Datos", "running")]


def _estado(vm):
    return {"statuses": [{"code": "ProvisioningState/succeeded"}, {"code": f"PowerState/{vm['_estado']}"}]}


def _certificados(carpeta):
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import NameOID
    ahora = datetime.datetime.now(datetime.timezone.utc)
    kca, k = ec.generate_private_key(ec.SECP256R1()), ec.generate_private_key(ec.SECP256R1())
    nca = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "CA de pruebas")])
    ca = (x509.CertificateBuilder().subject_name(nca).issuer_name(nca).public_key(kca.public_key())
          .serial_number(x509.random_serial_number()).not_valid_before(ahora)
          .not_valid_after(ahora + datetime.timedelta(days=1))
          .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
          .add_extension(x509.KeyUsage(False, False, False, False, False, True, True, False, False), critical=True)
          .add_extension(x509.SubjectKeyIdentifier.from_public_key(kca.public_key()), critical=False)
          .sign(kca, hashes.SHA256()))
    srv = (x509.CertificateBuilder().subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "127.0.0.1")]))
           .issuer_name(nca).public_key(k.public_key()).serial_number(x509.random_serial_number())
           .not_valid_before(ahora).not_valid_after(ahora + datetime.timedelta(days=1))
           .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]), critical=False)
           .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(kca.public_key()), critical=False)
           .sign(kca, hashes.SHA256()))
    (carpeta / "ca.pem").write_bytes(ca.public_bytes(serialization.Encoding.PEM))
    (carpeta / "srv.pem").write_bytes(srv.public_bytes(serialization.Encoding.PEM))
    (carpeta / "srv.key").write_bytes(k.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                                      serialization.NoEncryption()))


@pytest.fixture
def doble(tmp_path, monkeypatch):
    _certificados(tmp_path)
    estado = {"arm": [], "tokens": [], "429": 1}

    class Manejador(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _json(self, codigo, cuerpo, cabeceras=None):
            datos = json.dumps(cuerpo).encode()
            self.send_response(codigo)
            self.send_header("Content-Type", "application/json")
            for k, v in (cabeceras or {}).items():
                self.send_header(k, v)
            self.send_header("Content-Length", str(len(datos)))
            self.end_headers()
            self.wfile.write(datos)

        def do_POST(self):  # noqa: N802
            form = parse_qs(self.rfile.read(int(self.headers["Content-Length"])).decode())
            estado["tokens"].append(form)
            if self.path != f"/{TENANT}/oauth2/v2.0/token" or form.get("client_secret") != [SECRETO]:
                return self._json(401, {"error": "invalid_client", "error_description":
                                        "AADSTS7000215: Invalid client secret provided."})
            self._json(200, {"token_type": "Bearer", "expires_in": 3599, "access_token": "token-arm"})

        def do_GET(self):  # noqa: N802
            u = urlparse(self.path)
            q = parse_qs(u.query)
            if u.path == f"/{TENANT}/v2.0/.well-known/openid-configuration":
                return self._json(200, {"token_endpoint": f"{base}/{TENANT}/oauth2/v2.0/token",
                                        "authorization_endpoint": f"{base}/{TENANT}/oauth2/v2.0/authorize",
                                        "issuer": f"{base}/{TENANT}/v2.0"})
            estado["arm"].append((u.path, q))
            if self.headers.get("Authorization") != "Bearer token-arm":
                return self._json(401, {"error": {"code": "InvalidAuthenticationToken", "message": "x"}})
            vms_sub = f"/subscriptions/{SUB}/providers/Microsoft.Compute/virtualMachines"
            if u.path == vms_sub:
                if estado["429"]:
                    estado["429"] -= 1
                    return self._json(429, {"error": {"code": "TooManyRequests", "message": "x"}}, {"Retry-After": "1"})
                if q.get("statusOnly") == ["true"]:
                    return self._json(200, {"value": [{"id": v["id"], "name": v["name"],
                                                       "properties": {"instanceView": _estado(v)}} for v in VMS]})
                if q.get("$skiptoken") == ["2"]:
                    return self._json(200, {"value": [_limpia(v) for v in VMS[2:]]})
                return self._json(200, {"value": [_limpia(v) for v in VMS[:2]],
                                        "nextLink": f"{base}{vms_sub}?api-version={q['api-version'][0]}&$skiptoken=2"})
            rg = f"/subscriptions/{SUB}/resourceGroups/rg-web/providers/Microsoft.Compute/virtualMachines"
            if u.path == rg:
                return self._json(200, {"value": [_limpia(v) for v in VMS[:2]]})
            for v in VMS:
                if u.path == v["id"] + "/instanceView":
                    return self._json(200, _estado(v))
            self._json(404, {"error": {"code": "NotFound", "message": u.path}})

    def _limpia(v):
        return {k: x for k, x in v.items() if not k.startswith("_")}

    srv = ThreadingHTTPServer(("127.0.0.1", 0), Manejador)
    # En Windows setup.bat instala pip-system-certs, que cambia ssl.SSLContext por el de truststore: ese pide
    # certificado al cliente también en el lado servidor. El doble usa la clase original de la biblioteca.
    clase = getattr(sys.modules[ssl.SSLContext.__module__], "_original_SSLContext", ssl.SSLContext)
    ctx = clase(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(tmp_path / "srv.pem", tmp_path / "srv.key")
    srv.socket = ctx.wrap_socket(srv.socket, server_side=True)
    base = f"https://127.0.0.1:{srv.server_address[1]}"
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    # La CA del doble (`connection_verify` de azure-core, en el token y en ARM); y sin el proxy del entorno.
    from app.services.cmdb import descubrimiento_azure
    original = descubrimiento_azure._opciones_http
    monkeypatch.setattr(descubrimiento_azure, "_opciones_http",
                        lambda: {**original(), "connection_verify": str(tmp_path / "ca.pem")})
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    monkeypatch.setenv("no_proxy", "127.0.0.1")
    import time
    esperas = []
    monkeypatch.setattr(time, "sleep", esperas.append)
    estado.update(esperas=esperas, conf={
        "subscription_id": SUB, "tenant_id": TENANT, "client_id": CLIENTE, "client_secret": SECRETO,
        "authority": base, "resource_manager_url": base})
    yield estado
    srv.shutdown()


def test_descubre_con_paginas_429_y_un_solo_statusonly(doble):
    from app.services.cmdb import discovery
    cis = discovery.discover_azure(doble["conf"])
    assert [c["name"] for c in cis] == ["vm1", "vm2", "vm3"]
    assert [c["status"] for c in cis] == ["active", "maintenance", "active"]
    vm1 = json.loads(cis[0]["attributes"])
    assert (vm1["resource_group"], vm1["vm_size"], vm1["power_state"]) == ("rg-web", "Standard_B2s", "running")
    assert cis[0]["environment"] == "staging" and cis[0]["version"] == "22_04-lts"
    rutas = [p for p, _ in doble["arm"]]
    assert not any(p.endswith("/instanceView") for p in rutas)  # antes: una llamada por máquina
    assert len(rutas) == 4  # 429, página 1, página 2 (nextLink), statusOnly
    assert 1.0 in doble["esperas"]  # Retry-After respetado
    token = doble["tokens"][0]
    assert token["grant_type"] == ["client_credentials"] and token["client_id"] == [CLIENTE]
    assert token["scope"][0].endswith("/.default")


def test_por_grupo_de_recursos(doble):
    from app.services.cmdb import discovery
    cis = discovery.discover_azure({**doble["conf"], "resource_group": "rg-web"})
    assert [(c["name"], c["status"]) for c in cis] == [("vm1", "active"), ("vm2", "maintenance")]


def test_prueba_de_conexion_y_secreto_malo(doble):
    from types import SimpleNamespace

    from app.services.cmdb import discovery
    r = discovery.probar_proveedor(SimpleNamespace(provider_type="azure", config_json=json.dumps(doble["conf"])))
    assert r == {"ok": True, "verificado": "credencial_y_uso"}
    malo = {**doble["conf"], "client_secret": "malo"}
    r = discovery.probar_proveedor(SimpleNamespace(provider_type="azure", config_json=json.dumps(malo)))
    assert r["ok"] is False and r["error"] == "ClientAuthenticationError" and "AADSTS" not in json.dumps(r)
    assert discovery.discover_azure(malo) == []


def test_grupo_de_recursos_de_un_id():
    from app.services.cmdb.descubrimiento_azure import grupo_de_recursos
    assert grupo_de_recursos(VMS[2]["id"]) == "RG-Datos"
    assert grupo_de_recursos("raro") == ""


def test_autoridad_propia_sin_descubrimiento_de_instancia():
    from app.services.cmdb.descubrimiento_azure import _autoridad
    assert _autoridad(None) == {}
    assert _autoridad("https://login.chinacloudapi.cn") == {"authority": "https://login.chinacloudapi.cn"}
    assert _autoridad("https://adfs.empresa.local/") == {"authority": "https://adfs.empresa.local/",
                                                         "disable_instance_discovery": True}
