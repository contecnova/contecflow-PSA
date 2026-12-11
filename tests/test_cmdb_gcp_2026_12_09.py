"""Descubrimiento de GCP con el SDK real contra un doble HTTP fiel (PENDIENTE 47, agente W2).

No hay emulador de Compute Engine. El doble es un servidor HTTP local que implementa lo documentado:

- la credencial de la cuenta de servicio: el SDK manda un **JWT autofirmado** como `Bearer` (RS256 con
  la clave privada de la cuenta, `iss` = su correo y `scope` = compute.readonly), que Google acepta sin
  pasar por `token_uri`; el doble verifica la firma con la clave pública. Si se pidiera, `token_uri` hace
  el intercambio `jwt-bearer` por un `access_token`;
- `GET /compute/v1/projects/{p}/aggregated/instances` con `Authorization: Bearer`, `maxResults`,
  `pageToken` → `items` por zona (con `warning` en las zonas vacías) y `nextPageToken`;
- un 429 la primera vez (`rateLimitExceeded`), que el cliente tiene que reintentar.

https://cloud.google.com/compute/docs/reference/rest/v1/instances/aggregatedList
https://developers.google.com/identity/protocols/oauth2/service-account#httprest
"""
from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import pytest

pytest.importorskip("google.cloud.compute_v1")

PROYECTO = "contecflow-pruebas"


def _instancia(n: int, zona: str) -> dict:
    return {"id": str(1000 + n), "name": f"vm-{n}", "status": "RUNNING" if n % 2 else "TERMINATED",
            "zone": f"https://www.googleapis.com/compute/v1/projects/{PROYECTO}/zones/{zona}",
            "machineType": f"https://www.googleapis.com/compute/v1/projects/{PROYECTO}/zones/{zona}/machineTypes/e2-small",
            "labels": {"environment": "staging"} if n == 1 else {},
            "networkInterfaces": [{"networkIP": f"10.0.0.{n}"}],
            "disks": [{"source": f"https://www.googleapis.com/compute/v1/projects/{PROYECTO}/zones/{zona}/disks/d{n}"}]}


INSTANCIAS = [(_instancia(n, "europe-west1-b" if n < 4 else "us-central1-a")) for n in range(1, 6)]


@pytest.fixture
def doble():
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    clave = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    estado = {"tokens": [], "peticiones": [], "429": 1, "correo": f"descubrimiento@{PROYECTO}.iam.gserviceaccount.com"}

    def _autorizado(cabecera: str) -> bool:
        import jwt
        if cabecera == "Bearer token-de-acceso":
            return True
        try:
            reclamos = jwt.decode(cabecera.removeprefix("Bearer "), clave.public_key(), algorithms=["RS256"],
                                  options={"verify_aud": False})
        except jwt.PyJWTError:
            return False
        estado["tokens"].append(reclamos)
        return reclamos.get("iss") == estado["correo"]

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
            import jwt
            form = parse_qs(self.rfile.read(int(self.headers["Content-Length"])).decode())
            assert form["grant_type"] == ["urn:ietf:params:oauth:grant-type:jwt-bearer"]
            try:
                reclamos = jwt.decode(form["assertion"][0], clave.public_key(), algorithms=["RS256"],
                                      audience=estado["token_uri"])
            except jwt.PyJWTError:  # lo que responde Google a una firma que no casa
                return self._json(400, {"error": "invalid_grant", "error_description": "Invalid JWT Signature."})
            estado["tokens"].append(reclamos)
            self._json(200, {"access_token": "token-de-acceso", "expires_in": 3599, "token_type": "Bearer"})

        def do_GET(self):  # noqa: N802
            u = urlparse(self.path)
            q = parse_qs(u.query)
            estado["peticiones"].append((u.path, q, self.headers.get("Authorization")))
            if not _autorizado(self.headers.get("Authorization") or ""):
                return self._json(401, {"error": {"code": 401, "message": "Request had invalid authentication credentials."}})
            if u.path != f"/compute/v1/projects/{PROYECTO}/aggregated/instances":
                return self._json(404, {"error": {"code": 404, "message": "not found"}})
            if estado["429"]:
                estado["429"] -= 1
                return self._json(429, {"error": {"code": 429, "message": "Rate Limit Exceeded",
                                                  "errors": [{"reason": "rateLimitExceeded"}]}})
            tam = int(q.get("maxResults", ["500"])[0])
            desde = int(q.get("pageToken", ["0"])[0])
            trozo = INSTANCIAS[desde:desde + tam]
            items = {"zones/asia-east1-a": {"warning": {"code": "NO_RESULTS_ON_PAGE", "message": "vacía"}}}
            for vm in trozo:
                items.setdefault(f"zones/{vm['zone'].rsplit('/', 1)[-1]}", {"instances": []})["instances"].append(vm)
            cuerpo = {"kind": "compute#instanceAggregatedList", "id": f"projects/{PROYECTO}/aggregated/instances",
                      "items": items}
            if desde + tam < len(INSTANCIAS):
                cuerpo["nextPageToken"] = str(desde + tam)
            self._json(200, cuerpo)

    srv = ThreadingHTTPServer(("127.0.0.1", 0), Manejador)
    hilo = threading.Thread(target=srv.serve_forever, daemon=True)
    hilo.start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    estado["token_uri"] = f"{base}/token"
    cuenta = {"type": "service_account", "project_id": PROYECTO, "private_key_id": "clave-1",
              "private_key": clave.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                                 serialization.NoEncryption()).decode(),
              "client_email": f"descubrimiento@{PROYECTO}.iam.gserviceaccount.com", "client_id": "1",
              "token_uri": estado["token_uri"]}
    estado["conf"] = {"project_id": PROYECTO, "service_account_json": json.dumps(cuenta), "api_endpoint": base}
    yield estado
    srv.shutdown()


@pytest.fixture
def sin_esperas(monkeypatch):
    import time
    monkeypatch.setattr(time, "sleep", lambda s: None)


def test_descubre_todas_las_paginas_y_reintenta_el_429(doble, monkeypatch, sin_esperas):
    from app.core.config import settings
    from app.services.cmdb import discovery
    monkeypatch.setattr(settings, "CONECTOR_TAM_PAGINA", 2)
    cis = discovery.discover_gcp(doble["conf"])
    # `items` es un mapa por zona (protobuf `map`): la API no garantiza el orden entre zonas de una página.
    assert sorted(c["name"] for c in cis) == [f"vm-{n}" for n in range(1, 6)]
    cis.sort(key=lambda c: c["name"])
    paginas = [q for p, q, _ in doble["peticiones"] if p.endswith("/aggregated/instances")]
    assert len(paginas) == 4  # el 429 y 3 páginas de 2
    assert paginas[1]["maxResults"] == ["2"]
    assert paginas[2]["pageToken"] == ["2"]
    t = doble["tokens"][0]
    assert t["iss"] == f"descubrimiento@{PROYECTO}.iam.gserviceaccount.com"
    assert "compute.readonly" in t["scope"]
    vm1 = cis[0]
    assert (vm1["status"], vm1["environment"], vm1["ip_address"], vm1["version"]) == (
        "active", "staging", "10.0.0.1", "e2-small")
    assert json.loads(vm1["attributes"])["zone"] == "europe-west1-b" and cis[1]["status"] == "maintenance"


def test_prueba_de_conexion(doble, sin_esperas):
    from types import SimpleNamespace

    from app.services.cmdb import discovery
    r = discovery.probar_proveedor(SimpleNamespace(provider_type="gcp", config_json=json.dumps(doble["conf"])))
    assert r == {"ok": True, "verificado": "credencial_y_uso", "proyecto": PROYECTO}
    ultima = [q for p, q, _ in doble["peticiones"]][-1]
    assert ultima["maxResults"] == ["1"]


def test_credencial_rechazada_da_la_clase_no_el_texto(doble, sin_esperas):
    from types import SimpleNamespace

    from app.services.cmdb import discovery
    otra = json.loads(doble["conf"]["service_account_json"])
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    otra["private_key"] = rsa.generate_private_key(public_exponent=65537, key_size=2048).private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()).decode()
    conf = {**doble["conf"], "service_account_json": json.dumps(otra)}
    r = discovery.probar_proveedor(SimpleNamespace(provider_type="gcp", config_json=json.dumps(conf)))
    assert r["ok"] is False and r["error"] and "status" in r
    assert discovery.discover_gcp(conf) == []
