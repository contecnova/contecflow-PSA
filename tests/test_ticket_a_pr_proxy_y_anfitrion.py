"""«Del ticket al PR» detrás de un proxy con inspección TLS (PENDIENTE 44) y anfitrión dedicado (PENDIENTE 46).

Piezas puras, sin Docker ni red (las pruebas de punta a punta están en `tests/docker/`:
`test_ticket_a_pr_proxy_tls_docker.py` y `test_anfitrion_agentes_docker.py`):

- el cliente HTTP vigilado respeta el proxy del entorno (`HTTPS_PROXY`/`NO_PROXY`) sin perder la validación;
- un certificado no confiable da `ticket_pr_tls_no_confiable` (servidor Git, clonado y agente), no «error interno»;
- squid: proxy superior (nunca directo), redes privadas denegadas, hosts privados declarados; sin privilegios;
- almacén de confianza del agente en un volumen de solo lectura; el PEM se valida;
- anfitrión dedicado: entorno del cliente `docker`, exigido, salud y limpieza de restos (con un Docker simulado).
"""
from __future__ import annotations

import json
import ssl
import subprocess
import time
from datetime import datetime, timedelta, timezone

import httpx
import pytest


# ── PENDIENTE 44: proxy del entorno en el cliente vigilado ───────────────────

def test_cliente_vigilado_respeta_el_proxy_del_entorno(monkeypatch):
    from app.core.outbound_url import cliente_httpx, cliente_httpx_async
    for var in ("https_proxy", "http_proxy", "no_proxy", "all_proxy", "ALL_PROXY"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("HTTPS_PROXY", "http://proxy.empresa.invalid:8080")
    monkeypatch.setenv("NO_PROXY", "interno.empresa.invalid")
    for fabrica in (cliente_httpx, cliente_httpx_async):
        montajes = {m.pattern: t for m, t in fabrica()._mounts.items()}
        assert montajes["https://"] is not None and montajes["all://*interno.empresa.invalid"] is None
        # El transporte del proxy es el vigilado (comprueba la IP a la que conecta).
        assert type(montajes["https://"]._pool._network_backend).__name__ == "_Red"
    # Quien da su transporte (dobles de los tests) o `trust_env=False` no recibe proxy.
    assert cliente_httpx(transport=httpx.MockTransport(lambda r: httpx.Response(200)))._mounts == {}
    assert cliente_httpx(trust_env=False)._mounts == {}


def test_sin_proxy_en_el_entorno_no_cambia_nada(monkeypatch):
    from app.core.outbound_url import cliente_httpx
    for var in ("HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy", "ALL_PROXY", "all_proxy"):
        monkeypatch.delenv(var, raising=False)
    assert not any(cliente_httpx()._mounts.values())


@pytest.mark.parametrize("texto, esperado", [
    ("[SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: unable to get local issuer certificate", True),
    ("self signed certificate in certificate chain", True),                 # Node/Bun (OpenCode 1.2.10)
    ("SELF_SIGNED_CERT_IN_CHAIN", True),
    ("Error: unable to verify the first certificate", True),                # OpenCode 1.2.10 real tras mitmproxy
    ("x509: certificate signed by unknown authority", True),                # Go
    ("SSL certificate problem: self-signed certificate in certificate chain", True),   # curl/git
    ("Connection refused", False), ("HTTP 401", False), ("", False),
])
def test_detector_de_tls_no_confiable(texto, esperado):
    from app.core.outbound_url import es_fallo_de_confianza_tls
    assert es_fallo_de_confianza_tls(texto) is esperado


def test_detector_sigue_la_cadena_de_causas():
    from app.core.outbound_url import es_fallo_de_confianza_tls
    try:
        try:
            raise ssl.SSLCertVerificationError(1, "algo")
        except ssl.SSLError as interior:
            raise httpx.ConnectError("fallo") from interior
    except httpx.ConnectError as exc:
        assert es_fallo_de_confianza_tls(exc)
    assert not es_fallo_de_confianza_tls(httpx.ConnectError("Connection refused"))


def test_git_con_certificado_no_confiable_da_codigo_y_host(monkeypatch):
    from app.services.ticket_a_pr import git_clientes

    def manejar(request):
        raise httpx.ConnectError("[SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed", request=request)

    monkeypatch.setattr(git_clientes, "_transporte", httpx.MockTransport(manejar))
    c = git_clientes.ClienteGitLab("glpat-x", "https://git.empresa.invalid")
    with pytest.raises(git_clientes.ErrorGit) as e:
        c.sha_de_rama("grupo/app", "main")
    assert e.value.codigo == "ticket_pr_tls_no_confiable" and e.value.paso == "git.empresa.invalid"


def test_git_caido_sin_tls_sigue_siendo_un_fallo_de_red(monkeypatch):
    from app.services.ticket_a_pr import git_clientes

    def manejar(request):
        raise httpx.ConnectError("Connection refused", request=request)

    monkeypatch.setattr(git_clientes, "_transporte", httpx.MockTransport(manejar))
    with pytest.raises(httpx.ConnectError):
        git_clientes.ClienteGitLab("glpat-x", "https://git.empresa.invalid").sha_de_rama("grupo/app", "main")


def _contexto():
    from app.services.ticket_a_pr.diff import Arbol, Fichero
    from app.services.ticket_a_pr.motor import Contexto, Modelo
    from app.services.ticket_a_pr.sandbox import Limites
    return Contexto(run_id="r", instruccion="arregla", arbol=Arbol({"a.py": Fichero(b"x")}),
                    modelo=Modelo("azure", "m", "k" * 20, "https://api.modelo.invalid/v1"), imagen="x:1",
                    limites=Limites())


def test_agente_sin_la_ca_del_proxy_da_codigo_claro(monkeypatch):
    from app.services.ticket_a_pr import opencode, sandbox
    evento = {"type": "error", "error": {"data": {"message": "self signed certificate in certificate chain"}}}
    monkeypatch.setattr(sandbox, "ejecutar", lambda p: sandbox.Resultado(0, json.dumps(evento), "", 3))
    r = opencode.MotorOpenCode().planificar(_contexto())
    assert not r.ok and r.codigo == "ticket_pr_tls_no_confiable" and r.params == {"paso": "agente"}
    # Otro error del modelo sigue siendo `ticket_pr_motor_error`.
    evento["error"]["data"]["message"] = "401 clave no válida"
    monkeypatch.setattr(sandbox, "ejecutar", lambda p: sandbox.Resultado(0, json.dumps(evento), "", 3))
    assert opencode.MotorOpenCode().planificar(_contexto()).codigo == "ticket_pr_motor_error"


def test_clonado_con_certificado_no_confiable(monkeypatch, tmp_path):
    from app.core.codigos_de_error import ErrorConCodigo
    from app.services.ticket_a_pr import clonado

    class Proceso:
        returncode, pid = 128, 0

        def communicate(self, timeout=None):
            return b"", b"fatal: unable to access: SSL certificate problem: self-signed certificate in chain"

    monkeypatch.setattr(clonado.subprocess, "Popen", lambda *a, **k: Proceso())
    with pytest.raises(ErrorConCodigo) as e:
        clonado._git("git", ["fetch"], str(tmp_path), {}, time.monotonic() + 30, "fetch", 30)
    assert e.value.codigo == "ticket_pr_tls_no_confiable"


# ── PENDIENTE 44: squid y almacén de confianza ───────────────────────────────

def test_squid_con_proxy_superior_nunca_sale_directo():
    from app.services.ticket_a_pr.sandbox import _proxy_superior, configuracion_del_proxy
    conf = configuracion_del_proxy([("api.modelo.invalid", 443)], _proxy_superior("http://proxy.empresa:8080"))
    assert "cache_peer proxy.empresa parent 8080 0 no-query no-digest default" in conf
    assert "never_direct allow all" in conf and "http_access deny all" in conf
    assert _proxy_superior("") is None and _proxy_superior("proxy:3128") == ("proxy", 3128)
    with pytest.raises(ValueError):
        _proxy_superior("socks5://proxy:1080")


def test_squid_deniega_redes_privadas_salvo_hosts_declarados():
    from app.services.ticket_a_pr.sandbox import configuracion_del_proxy
    conf = configuracion_del_proxy([("api.modelo.invalid", 443), ("ollama.lan", 11434)],
                                   privados_permitidos=("ollama.lan", "otro.lan"))
    lineas = conf.splitlines()
    assert "acl privados_permitidos dstdomain -n ollama.lan" in lineas      # solo los que están en la lista blanca
    assert lineas.index("http_access allow privados_permitidos") < lineas.index("http_access deny privadas") \
        < lineas.index("http_access allow permitidos")
    assert "10.0.0.0/8" in conf and "pinger_enable off" in conf


def test_proxy_de_la_lista_blanca_sin_privilegios(monkeypatch):
    from app.core.config import settings
    from app.services.ticket_a_pr import sandbox
    monkeypatch.setattr(settings, "TICKET_PR_EGRESS_PROXY_USER", "proxy", raising=False)
    orden = sandbox.orden_del_proxy(sandbox.nombres_para("a"), "squid:1", [("h", 443)], red="salida")
    assert orden[orden.index("--network") + 1] == "salida" and orden[orden.index("--user") + 1] == "proxy"
    assert "--read-only" in orden and "--cap-add" not in orden and "ALL" in orden


def test_almacen_de_confianza_del_agente_en_volumen_de_solo_lectura(tmp_path):
    from app.services.ticket_a_pr import sandbox
    nombres = sandbox.nombres_para("b")
    pedido = sandbox.Pedido(imagen="m:1", argumentos=[], espacio=b"", limites=sandbox.Limites(),
                            hosts_permitidos=[("h", 443)])
    orden = sandbox.orden_del_agente(nombres, pedido, None, con_ca=True)
    montajes = [orden[i + 1] for i, a in enumerate(orden) if a == "-v"]
    assert f"{nombres['ca']}:{sandbox.RUTA_CA}:ro" in montajes and not any(m.startswith("/") for m in montajes)
    for var in sandbox.VARIABLES_CA:
        assert f"{var}={sandbox.RUTA_CA}/{sandbox.FICHERO_CA}" in orden
    assert ["volume", "rm", "-f", nombres["ca"]] in sandbox.ordenes_de_limpieza(nombres)
    # PENDIENTE 62 (11-12-2026): sin `-v` quedaban los volúmenes anónimos del VOLUME de squid.
    assert ["rm", "-f", "-v", nombres["proxy"]] in sandbox.ordenes_de_limpieza(nombres)
    crear, rellenar = sandbox.ordenes_de_ca(nombres, "busybox:1")
    assert crear[:2] == ["volume", "create"] and "none" in rellenar
    pem = tmp_path / "ca.pem"
    pem.write_text("-----BEGIN CERTIFICATE-----\nMIIB\n-----END CERTIFICATE-----\n")
    assert sandbox.leer_ca(str(pem)).startswith(b"-----BEGIN")
    (tmp_path / "malo.pem").write_text("no es un certificado")
    for ruta in (str(tmp_path / "malo.pem"), str(tmp_path / "no-existe.pem")):
        with pytest.raises(sandbox.CaNoValida):
            sandbox.leer_ca(ruta)


# ── PENDIENTE 46: anfitrión dedicado ─────────────────────────────────────────

@pytest.fixture()
def ajustes(monkeypatch):
    from app.core.config import settings
    from app.services.ticket_a_pr import sandbox

    def poner(**valores):
        for clave, valor in valores.items():
            monkeypatch.setattr(settings, clave, valor, raising=False)
    poner(TICKET_PR_DOCKER_HOST="", TICKET_PR_DOCKER_TLS_VERIFY=True, TICKET_PR_DOCKER_CERT_PATH="",
          TICKET_PR_DOCKER_HOST_REQUIRED=False)
    for var in ("DOCKER_HOST", "DOCKER_TLS_VERIFY", "DOCKER_CERT_PATH", "DOCKER_CONTEXT"):
        monkeypatch.delenv(var, raising=False)
    sandbox._ULTIMA[0] = 0.0
    yield poner
    sandbox._ULTIMA[0] = 0.0


def test_entorno_del_cliente_docker(ajustes, monkeypatch):
    from app.services.ticket_a_pr import sandbox
    assert not sandbox.es_dedicado() and "DOCKER_HOST" not in sandbox.entorno_docker()
    ajustes(TICKET_PR_DOCKER_HOST="tcp://agentes:2376", TICKET_PR_DOCKER_CERT_PATH="/certs/agentes")
    monkeypatch.setenv("DOCKER_CONTEXT", "otro")
    env = sandbox.entorno_docker()
    assert sandbox.es_dedicado() and env["DOCKER_HOST"] == "tcp://agentes:2376"
    assert env["DOCKER_TLS_VERIFY"] == "1" and env["DOCKER_CERT_PATH"] == "/certs/agentes" and "DOCKER_CONTEXT" not in env
    # Sin verificar: la variable se QUITA (el cliente toma «0» como verdadero).
    monkeypatch.setenv("DOCKER_TLS_VERIFY", "1")
    ajustes(TICKET_PR_DOCKER_TLS_VERIFY=False)
    assert "DOCKER_TLS_VERIFY" not in sandbox.entorno_docker()
    ajustes(TICKET_PR_DOCKER_HOST="unix:///var/run/docker.sock")
    assert not sandbox.es_dedicado()


def test_anfitrion_exigido_sin_dedicado_no_ejecuta_nada(ajustes):
    from app.services.ticket_a_pr import sandbox
    ajustes(TICKET_PR_DOCKER_HOST_REQUIRED=True)
    with pytest.raises(sandbox.AnfitrionNoDedicado) as e:
        sandbox.exigir_docker()
    assert e.value.codigo == "ticket_pr_anfitrion_no_dedicado"
    assert isinstance(e.value, sandbox.DockerNoDisponible)        # el servicio lo trata igual: 409, nada se ejecuta


def _docker_simulado(monkeypatch, respuestas):
    from app.services.ticket_a_pr import sandbox
    llamadas = []

    def correr(args, **kw):
        llamadas.append(args)
        for prefijo, (codigo, salida) in respuestas.items():
            if tuple(args[:len(prefijo)]) == prefijo:
                return subprocess.CompletedProcess(args, codigo, salida, "")
        return subprocess.CompletedProcess(args, 0, "", "")

    monkeypatch.setattr(sandbox, "_correr", correr)
    monkeypatch.setattr(sandbox.shutil, "which", lambda b: "/usr/bin/docker")
    return llamadas


def test_salud_del_anfitrion(ajustes, monkeypatch):
    from app.services.ticket_a_pr import sandbox
    ajustes(TICKET_PR_DOCKER_HOST="tcp://agentes:2376", TICKET_PR_DOCKER_HOST_REQUIRED=True)
    info = {"ServerVersion": "27.5.1", "NCPU": 4, "MemTotal": 8 * 1024 ** 3,
            "SecurityOptions": ["name=seccomp,profile=builtin", "name=rootless", "name=cgroupns"]}
    _docker_simulado(monkeypatch, {("info",): (0, json.dumps(info)), ("ps",): (0, "abc\ndef\n")})
    s = sandbox.salud()
    assert s["ok"] and s["dedicado"] and s["tls"] and s["version"] == "27.5.1" and s["memoria_mb"] == 8192
    assert s["seguridad"] == ["cgroupns", "rootless", "seccomp"] and s["contenedores_del_agente"] == 2
    assert "agentes" not in json.dumps(s)                          # nunca la dirección del anfitrión
    _docker_simulado(monkeypatch, {("info",): (1, "")})
    assert sandbox.salud()["codigo"] == "ticket_pr_docker_no_disponible"


def test_limpiar_restos_respeta_la_edad_minima(ajustes, monkeypatch):
    from app.services.ticket_a_pr import sandbox
    from app.services.ticket_a_pr.config import RANGOS
    viejo = (datetime.now(timezone.utc) - timedelta(hours=10)).strftime("%Y-%m-%dT%H:%M:%S.123456789Z")
    joven = (datetime.now(timezone.utc) - timedelta(minutes=30)).strftime("%Y-%m-%dT%H:%M:%SZ")
    llamadas = _docker_simulado(monkeypatch, {
        ("ps",): (0, "c1\nc2\n"), ("network", "ls"): (0, "n1\n"), ("volume", "ls"): (0, "v1\n"),
        ("inspect", "--format", "{{.Created}}", "c1"): (0, viejo),
        ("inspect", "--format", "{{.Created}}", "c2"): (0, joven),
        ("network", "inspect"): (0, viejo), ("volume", "inspect"): (0, joven)})
    # Pedir 0 minutos no borra nada en marcha: el mínimo es el BUILD más largo admitido + 5.
    assert sandbox.limpiar_huerfanos(0) == {"contenedores": 1, "redes": 1, "volumenes": 0}
    assert ["rm", "-f", "-v", "c1"] in llamadas and ["rm", "-f", "-v", "c2"] not in llamadas
    assert RANGOS["build_timeout_min"][1] + 5 < 10 * 60


def test_la_sincronizacion_periodica_limpia_restos(monkeypatch):
    from app import worker
    from app.services.ticket_a_pr import sandbox
    vistos = []
    monkeypatch.setattr(sandbox, "disponible", lambda: (True, "27"))
    monkeypatch.setattr(sandbox, "limpiar_huerfanos", lambda *a, **k: vistos.append(1) or {})
    monkeypatch.setattr(worker, "_por_organizacion", lambda nombre, fn: nombre)
    assert worker.ticket_pr_sincronizar() == "ticket_pr_sincronizar" and vistos == [1]


def test_prueba_de_conexion_incluye_el_anfitrion(client, db, admin_token, monkeypatch):
    from app.services.ticket_a_pr import sandbox
    from tests.conftest import auth
    monkeypatch.setattr(sandbox, "disponible", lambda: (False, None))
    monkeypatch.setattr(sandbox, "salud", lambda: {"ok": False, "dedicado": False, "contenedores_del_agente": 7,
                                                   "codigo": "ticket_pr_docker_no_disponible"})
    r = client.post("/api/v1/ticket-pr/prueba", headers=auth(admin_token))
    assert r.status_code == 200, r.text
    datos = r.json()["data"]
    assert datos["comprobaciones"]["anfitrion"] is False and datos["detalle"]["anfitrion"]["dedicado"] is False
    # 15-12-2026 (multitenant): los 7 del anfitrión común no se enseñan; solo las ejecuciones activas propias.
    assert datos["detalle"]["anfitrion"]["contenedores_del_agente"] == 0
