"""«Del ticket al PR» de punta a punta detrás de un proxy que inspecciona TLS (PENDIENTE 44, 09-12-2026).

Marcados `docker`. Necesitan el GitLab CE de `docker-compose.gitlab.yml` preparado (`preparar_gitlab.sh`) y la
prueba del proxy preparada (`preparar_proxy_tls.sh`: PKI, mitmproxy, «internet» y el doble del motor). Sin eso,
se saltan. Guía: tests/docker/README.md y docs/integraciones/TICKET_A_PR.md §14.

Qué es real y qué es doble (docs/DECISIONES.md §8, sin credenciales):

- **Real**: el flujo entero de contecflow (API → PLAN → aprobación → BUILD → diff → MR → cambio), el cliente
  GitLab contra GitLab CE, `MotorOpenCode` y `sandbox.ejecutar` en Docker (contenedor del agente sin privilegios
  en red interna, proxy squid de la lista blanca), el proxy corporativo **mitmproxy** que abre el TLS y lo
  vuelve a firmar con su CA, y la confianza (o no) en esa CA en el servidor y en el agente.
- **Doble**: el modelo de IA (`proxy_tls/modelo`, compatible con OpenAI) y la CLI de OpenCode
  (`proxy_tls/motor`, misma línea de órdenes, configuración y eventos JSON): la imagen real y un modelo real
  piden credenciales.

Lo que se demuestra:

1. servidor sin la CA del proxy → la ejecución falla con `ticket_pr_tls_no_confiable` y el host de Git;
2. servidor con la CA y agente sin ella → falla con `ticket_pr_tls_no_confiable` en el paso `agente`;
3. con la CA en los dos → sale el MR en GitLab (borrador, rama `contecflow/…`, el cambio del agente dentro) y
   mitmproxy ha visto descifradas las llamadas al modelo y a GitLab.
"""
from __future__ import annotations

import os
import subprocess
import uuid
from datetime import date, timedelta
from pathlib import Path

import httpx
import pytest

from tests.conftest import auth
from tests.docker.conftest import escucha
from tests.test_ticket_a_pr import BASE, _encender, _proyecto, _ticket

pytestmark = pytest.mark.docker

AQUI = Path(__file__).parent
SALIDA = AQUI / "salida" / "proxy_tls"
CONFIANZA = SALIDA / "confianza-con-proxy.pem"
PUERTO_PROXY = int(os.environ.get("PROXY_TLS_PUERTO", "18080"))
IMAGEN_MOTOR = os.environ.get("MOTOR_DOBLE_IMAGE", "contecflow-pruebas/opencode-doble:44")
CLAVE_MODELO = os.environ.get("MODELO_CLAVE", "clave-de-prueba-del-modelo")
GIT_HOST = "git.prueba.test"
MODELO_URL = "https://api.modelo.prueba.test/v1"
SQUID = os.environ.get("TICKET_PR_EGRESS_PROXY_IMAGE_PRUEBAS", "mirror.gcr.io/ubuntu/squid:6.6-24.04_beta")
AYUDANTE = os.environ.get("TICKET_PR_HELPER_IMAGE_PRUEBAS", "mirror.gcr.io/library/busybox:1.36.1")
CODIGO_CON_FALLO = "def guardar(datos):\n    return None\n"


def _gitlab() -> dict:
    datos = {k: v for k, v in os.environ.items() if k.startswith("GITLAB_PRUEBAS_")}
    env = AQUI / ".env.gitlab-pruebas"
    if env.exists():
        for linea in env.read_text().splitlines():
            if "=" in linea:
                k, v = linea.split("=", 1)
                datos.setdefault(k.strip(), v.strip())
    return datos


_GL = _gitlab()
if not (_GL.get("GITLAB_PRUEBAS_URL") and _GL.get("GITLAB_PRUEBAS_TOKEN")):
    pytest.skip("GitLab de pruebas no preparado (tests/docker/README.md)", allow_module_level=True)
if not (CONFIANZA.exists() and escucha(PUERTO_PROXY)):
    pytest.skip("prueba del proxy con inspección TLS no preparada (tests/docker/preparar_proxy_tls.sh)",
                allow_module_level=True)

URL_DIRECTA = _GL["GITLAB_PRUEBAS_URL"].rstrip("/")    # solo para preparar y comprobar (no es lo probado)
ROOT = _GL["GITLAB_PRUEBAS_TOKEN"]


def _root(metodo: str, ruta: str, **kw) -> httpx.Response:
    with httpx.Client(trust_env=False, timeout=60) as c:
        return c.request(metodo, f"{URL_DIRECTA}/api/v4{ruta}", headers={"PRIVATE-TOKEN": ROOT}, **kw)


@pytest.fixture(scope="module")
def proyecto():
    """Proyecto con `app.py` con el fallo y un token de proyecto (Developer, `api`), como en producción."""
    nombre = f"tpr44-{uuid.uuid4().hex[:8]}"
    r = _root("POST", "/projects", json={"name": nombre, "path": nombre, "default_branch": "main",
                                         "visibility": "private", "initialize_with_readme": True})
    assert r.status_code == 201, r.text
    p = r.json()
    r = _root("POST", f"/projects/{p['id']}/repository/files/app.py",
              json={"branch": "main", "content": CODIGO_CON_FALLO, "commit_message": "app con fallo"})
    assert r.status_code == 201, r.text
    caduca = (date.today() + timedelta(days=2)).isoformat()
    r = _root("POST", f"/projects/{p['id']}/access_tokens",
              json={"name": "contecflow", "scopes": ["api"], "access_level": 30, "expires_at": caduca})
    assert r.status_code == 201, r.text
    yield {"id": p["id"], "ruta": p["path_with_namespace"], "token": r.json()["token"]}
    _root("DELETE", f"/projects/{p['id']}")


@pytest.fixture()
def detras_del_proxy(monkeypatch):
    """El servidor (este proceso) y el agente salen por mitmproxy, como en una red corporativa."""
    from app.core.config import settings
    from app.services.ticket_a_pr import git_clientes, motor, sandbox
    proxy = f"http://127.0.0.1:{PUERTO_PROXY}"
    for var in ("HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy"):
        monkeypatch.setenv(var, proxy)
    for var in ("NO_PROXY", "no_proxy", "ALL_PROXY", "all_proxy", "REQUESTS_CA_BUNDLE"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.delenv("SSL_CERT_FILE", raising=False)          # cada test decide si el servidor confía
    ajustes = {"TICKET_PR_UPSTREAM_PROXY": "http://contecflow-pruebas-mitmproxy:8080",
               "TICKET_PR_EGRESS_NETWORK": "contecflow-pruebas-salida", "TICKET_PR_ENGINE_EGRESS_HOSTS": "",
               "TICKET_PR_EGRESS_PROXY_IMAGE": SQUID, "TICKET_PR_HELPER_IMAGE": AYUDANTE,
               "TICKET_PR_EXTRA_CA_FILE": "", "TICKET_PR_DOCKER_HOST": "", "TICKET_PR_DOCKER_HOST_REQUIRED": False}
    for clave, valor in ajustes.items():
        monkeypatch.setattr(settings, clave, valor, raising=False)
    sandbox._ULTIMA[0] = 0.0
    git_clientes.forzar_cliente(None)
    motor.forzar_motor(None)                                     # el motor real: MotorOpenCode
    ok, _ = sandbox.disponible()
    if not ok:
        pytest.skip("Docker no responde")
    return settings


def _preparar(client, db, admin_token, proyecto) -> tuple:
    from app.models.ai_providers import AIProvider
    from app.services import integration_credentials_service as cred
    p = AIProvider(name="Modelo de pruebas", provider="azure", default_model="modelo-de-pruebas",
                   api_base_url=MODELO_URL, is_default=True, organization_id="1")
    db.add(p)
    db.flush()
    cred.guardar_secreto_de_conexion(db, proveedor=cred.CONEXION_IA, conexion_id=p.id, clave="api_key",
                                     valor=CLAVE_MODELO, organization_id="1")
    for clave, valor in (("gitlab_token", proyecto["token"]), ("gitlab_base_url", f"https://{GIT_HOST}")):
        cred.set_credential(db, "ticket_pr", clave, valor, "1")
    db.commit()
    imagen, version = IMAGEN_MOTOR.rsplit(":", 1)
    _encender(client, admin_token, engine_image=imagen, engine_version=version)
    pr = _proyecto(db, codigo=f"P{uuid.uuid4().hex[:4].upper()}")
    t = _ticket(db, pr.id, descripcion="guardar() devuelve None y la pantalla dice que no se ha guardado")
    r = client.post(f"{BASE}/repos", headers=auth(admin_token),
                    json={"project_id": pr.id, "provider": "gitlab", "repo_full_name": proyecto["ruta"],
                          "default_branch": "main"})
    assert r.status_code == 200, r.text
    return t, r.json()["data"]


def _lanzar(client, pm_token, t, repo) -> dict:
    r = client.post(f"{BASE}/origen/ticket/{t.id}/ejecuciones", headers=auth(pm_token),
                    json={"repo_id": repo["id"], "base_branch": "main"})
    assert r.status_code == 200, r.text
    return r.json()["data"]


def _sin_restos() -> list[str]:
    r = subprocess.run(["docker", "ps", "-aq", "--filter", "label=contecflow.ticket_pr=1"], capture_output=True,
                       text=True, check=False)
    return [x for x in r.stdout.split() if x]


def test_servidor_sin_la_ca_del_proxy_falla_con_codigo_claro(client, db, admin_token, pm_token, proyecto,
                                                            detras_del_proxy):
    t, repo = _preparar(client, db, admin_token, proyecto)
    run = _lanzar(client, pm_token, t, repo)
    assert run["status"] == "failed", run
    assert run["status_code"] == "ticket_pr_tls_no_confiable", (run["status_code"], run["status_params"])
    assert (run.get("status_params") or {}).get("paso") == GIT_HOST, run


def test_agente_sin_la_ca_del_proxy_falla_con_codigo_claro(client, db, admin_token, pm_token, proyecto,
                                                          detras_del_proxy, monkeypatch):
    monkeypatch.setenv("SSL_CERT_FILE", str(CONFIANZA))          # el servidor sí confía: baja el código
    t, repo = _preparar(client, db, admin_token, proyecto)
    run = _lanzar(client, pm_token, t, repo)
    assert run["status"] == "failed", run
    assert run["status_code"] == "ticket_pr_tls_no_confiable", (run["status_code"], run["status_params"])
    assert (run.get("status_params") or {}).get("paso") == "agente", run
    assert not _sin_restos(), "quedaron contenedores del agente"


def test_con_la_ca_del_proxy_sale_el_mr(client, db, admin_token, pm_token, proyecto, detras_del_proxy, monkeypatch):
    from app.models.ticket_a_pr import TicketPrRun
    monkeypatch.setenv("SSL_CERT_FILE", str(CONFIANZA))
    monkeypatch.setattr(detras_del_proxy, "TICKET_PR_EXTRA_CA_FILE", str(CONFIANZA), raising=False)
    desde = subprocess.run(["date", "-u", "+%Y-%m-%dT%H:%M:%S"], capture_output=True, text=True).stdout.strip()
    t, repo = _preparar(client, db, admin_token, proyecto)
    run = _lanzar(client, pm_token, t, repo)
    assert run["status"] == "awaiting_approval", run
    assert "FICHEROS" in (run.get("plan_text") or "") or run.get("plan_files") == ["app.py"], run
    r = client.post(f"{BASE}/ejecuciones/{run['id']}/plan", headers=auth(admin_token), json={"approve": True})
    assert r.status_code == 200, r.text
    run = client.get(f"{BASE}/ejecuciones/{run['id']}", headers=auth(pm_token)).json()["data"]
    assert run["status"] == "awaiting_cab", run
    # El MR existe en GitLab: borrador, rama nueva y el cambio que escribió el agente.
    mr = _root("GET", f"/projects/{proyecto['id']}/merge_requests/{run['pr_number']}").json()
    assert mr["draft"] is True and mr["target_branch"] == "main"
    assert mr["source_branch"].startswith("contecflow/")
    r = _root("GET", f"/projects/{proyecto['id']}/repository/files/app.py/raw", params={"ref": mr["source_branch"]})
    assert r.status_code == 200 and "return bool(datos)" in r.text, r.text
    fila = db.get(TicketPrRun, run["id"])
    assert (fila.tokens_in or 0) > 0 and (fila.agent_seconds or 0) >= 0
    # mitmproxy abrió el TLS de las dos salidas: el agente (al modelo) y el servidor (a GitLab).
    r = subprocess.run(["docker", "logs", "--since", desde, "contecflow-pruebas-mitmproxy"], capture_output=True,
                       text=True)
    log = r.stdout + r.stderr
    assert "POST https://api.modelo.prueba.test/v1/chat/completions" in log
    # mitmdump acorta las URL largas: basta con ver las escrituras (POST) a la API de GitLab por el proxy.
    assert f"POST https://{GIT_HOST}/api/v4/projects/" in log, log[-2000:]
    assert not _sin_restos(), "quedaron contenedores del agente"
    print(f"\n[PENDIENTE 44] MR !{run['pr_number']} en {proyecto['ruta']} por mitmproxy; "
          f"llamadas al modelo vistas: {log.count('api.modelo.prueba.test/v1/chat/completions')}, "
          f"a GitLab: {log.count('https://' + GIT_HOST + '/api/v4/')}")
