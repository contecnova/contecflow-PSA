"""«Del ticket al PR» contra un GitLab CE de verdad en Docker (PENDIENTE 45, 09-12-2026).

Marcados `docker`: necesitan el GitLab de `tests/docker/docker-compose.gitlab.yml` arrancado y preparado
(`tests/docker/preparar_gitlab.sh`, que deja la URL y un token de root en `tests/docker/.env.gitlab-pruebas`).
Sin eso, se saltan. Guía: tests/docker/README.md.

Cada ejecución crea un proyecto nuevo y un **token de proyecto** (Developer, `api`), que es lo que usa
contecflow en producción, y comprueba lo que los dobles no pueden:

- el cliente GitLab real: rama → sha, archivo, commit con acciones (`start_sha`, `execute_filemode`), MR en
  borrador, estado `contecflow/cab` (pipeline externa), CI del commit, nota, quitar el borrador, estado del MR,
  prueba de credenciales con un token de PROYECTO (`personal_access_tokens/self`);
- que «Pipelines must succeed» + «Draft:» bloquean de verdad el merge hasta que contecflow publica `success`
  y quita el borrador (lo fusiona una persona: aquí, root por la API);
- clonado parcial (`--filter=blob:none` + sparse) por HTTP contra GitLab, medido frente al archivo completo
  con un repositorio grande generado y empujado en el propio test.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import time
import uuid
from datetime import date, timedelta
from pathlib import Path

import httpx
import pytest

pytestmark = pytest.mark.docker

_ENV = Path(__file__).parent / ".env.gitlab-pruebas"
GIT = shutil.which("git") or "git"


def _config() -> dict:
    datos = {k: v for k, v in os.environ.items() if k.startswith("GITLAB_PRUEBAS_")}
    if _ENV.exists():
        for linea in _ENV.read_text().splitlines():
            if "=" in linea:
                k, v = linea.split("=", 1)
                datos.setdefault(k.strip(), v.strip())
    return datos


_CFG = _config()
if not (_CFG.get("GITLAB_PRUEBAS_URL") and _CFG.get("GITLAB_PRUEBAS_TOKEN")):
    pytest.skip("GitLab de pruebas no preparado (tests/docker/README.md)", allow_module_level=True)

URL = _CFG["GITLAB_PRUEBAS_URL"].rstrip("/")
ROOT = _CFG["GITLAB_PRUEBAS_TOKEN"]


def _api(metodo: str, ruta: str, token: str = ROOT, **kw) -> httpx.Response:
    return httpx.request(metodo, f"{URL}/api/v4{ruta}", headers={"PRIVATE-TOKEN": token}, timeout=60, **kw)


@pytest.fixture(scope="module")
def proyecto():
    """Proyecto nuevo con código, binarios y «Pipelines must succeed»; token de proyecto Developer."""
    nombre = f"tpr-{uuid.uuid4().hex[:8]}"
    r = _api("POST", "/projects", json={"name": nombre, "path": nombre, "initialize_with_readme": True,
                                         "default_branch": "main", "visibility": "private",
                                         "only_allow_merge_if_pipeline_succeeds": True})
    assert r.status_code == 201, r.text
    p = r.json()
    ruta = p["path_with_namespace"]
    caduca = (date.today() + timedelta(days=2)).isoformat()
    r = _api("POST", f"/projects/{p['id']}/access_tokens",
             json={"name": "contecflow", "scopes": ["api"], "access_level": 30, "expires_at": caduca})
    assert r.status_code == 201, r.text
    yield {"id": p["id"], "ruta": ruta, "token": r.json()["token"]}
    _api("DELETE", f"/projects/{p['id']}")


@pytest.fixture()
def salida_local(monkeypatch):
    """La instancia es local: se declara como host interno permitido (como haría el operador)."""
    from app.core.config import settings
    monkeypatch.setattr(settings, "OUTBOUND_PRIVATE_HOSTS_ALLOWED", "localhost,127.0.0.1", raising=False)
    from app.services.ticket_a_pr import git_clientes
    git_clientes.forzar_cliente(None)


def _cliente(proyecto):
    from app.services.ticket_a_pr.git_clientes import ClienteGitLab
    return ClienteGitLab(proyecto["token"], URL)


def _esperar(cond, segundos: float = 90, paso: float = 2):
    fin = time.monotonic() + segundos
    while time.monotonic() < fin:
        valor = cond()
        if valor:
            return valor
        time.sleep(paso)
    return cond()


def test_mr_en_borrador_estado_del_cab_y_merge_bloqueado_hasta_aprobar(proyecto, salida_local):
    from app.services.ticket_a_pr.diff import Cambio, leer_tar
    c, repo = _cliente(proyecto), proyecto["ruta"]
    assert c.probar(repo)["verificado"] == "credencial_y_uso"
    base = c.sha_de_rama(repo, "main")
    arbol = leer_tar(c.descargar(repo, base), quitar_prefijo=True)
    assert "README.md" in arbol.ficheros
    rama = f"contecflow/inc-1-{uuid.uuid4().hex[:6]}"
    head = c.publicar(repo, base, rama, [Cambio("app.py", "create", b"print('ok')\n", False),
                                         Cambio("run.sh", "create", b"#!/bin/sh\necho ok\n", True)], "Arreglo")
    iid, url = c.abrir_pr(repo, rama, "main", "Arreglo", "Propuesta del agente")
    assert url.startswith(URL) and f"/merge_requests/{iid}" in url
    mr = _api("GET", f"/projects/{proyecto['id']}/merge_requests/{iid}").json()
    assert mr["draft"] is True and mr["title"] == "Draft: Arreglo"
    c.poner_estado(repo, head, "pending", "Pendiente del CAB", "")
    assert c.estado_ci(repo, head) == "none"           # el propio estado no cuenta como CI del repositorio
    # Borrador + pipeline pendiente: ni root puede fusionar.
    r = _api("PUT", f"/projects/{proyecto['id']}/merge_requests/{iid}/merge")
    assert r.status_code in (405, 406, 422), r.text
    # El CAB aprueba: success + sin borrador + nota.
    c.poner_estado(repo, head, "success", "Cambio aprobado por el CAB", "")
    c.actualizar_pr(repo, iid, listo=True)
    c.comentar(repo, iid, "Cambio aprobado por el CAB")
    notas = _api("GET", f"/projects/{proyecto['id']}/merge_requests/{iid}/notes").json()
    assert any(n["body"] == "Cambio aprobado por el CAB" for n in notas)
    assert _api("GET", f"/projects/{proyecto['id']}/merge_requests/{iid}").json()["draft"] is False
    assert c.estado_pr(repo, iid) == "open"
    # Una persona fusiona (root por la API); GitLab tarda unos segundos en recalcular si se puede.
    fusion = _esperar(lambda: _api("PUT", f"/projects/{proyecto['id']}/merge_requests/{iid}/merge").status_code == 200)
    assert fusion, "GitLab no dejó fusionar con el estado en success y sin borrador"
    assert c.estado_pr(repo, iid) == "merged"
    # El ejecutable llegó como ejecutable (execute_filemode).
    arbol = _api("GET", f"/projects/{proyecto['id']}/repository/tree", params={"ref": "main"}).json()
    assert any(e["name"] == "run.sh" and e["mode"] == "100755" for e in arbol)


def _empujar_repo_grande(proyecto, destino: Path) -> str:
    env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t.invalid", "GIT_COMMITTER_NAME": "t",
           "GIT_COMMITTER_EMAIL": "t@t.invalid"}

    def git(*args):
        subprocess.run([GIT, *args], cwd=destino, check=True, capture_output=True, env=env)

    git("init", "-q", "-b", "grande")
    for i in range(40):
        (destino / "src" / f"mod{i:02d}").mkdir(parents=True)
        for j in range(50):
            (destino / "src" / f"mod{i:02d}" / f"f{j:02d}.py").write_text(f"def f_{i}_{j}():\n    return {i * j}\n" * 20)
    (destino / "assets").mkdir()
    for version in range(2):
        for k in range(12):
            (destino / "assets" / f"bin{k:02d}.dat").write_bytes(os.urandom(2 * 1024 * 1024))
        (destino / "README.md").write_text(f"# grande v{version}\n")
        git("add", "-A")
        git("commit", "-q", "-m", f"v{version}")
    host = URL.split("://", 1)[1]
    git("push", "-q", f"http://root:{ROOT}@{host}/{proyecto['ruta']}.git", "grande")
    return subprocess.run([GIT, "rev-parse", "HEAD"], cwd=destino, capture_output=True, text=True,
                          check=True).stdout.strip()


def test_repositorio_grande_archivo_frente_a_clonado_parcial_medido(proyecto, salida_local, tmp_path):
    from app.services.ticket_a_pr.clonado import OpcionesDeClonado
    from app.services.ticket_a_pr.diff import leer_tar
    origen = tmp_path / "origen"
    origen.mkdir()
    sha = _empujar_repo_grande(proyecto, origen)
    c, repo = _cliente(proyecto), proyecto["ruta"]
    max_bytes = 200 * 1024 * 1024
    archivo = c.descargar(repo, sha)
    m_archivo = dict(c.ultima_descarga)
    todo = c.descargar(repo, sha, modo="partial_clone",
                       opciones=OpcionesDeClonado(max_bytes=max_bytes, timeout_s=300, protocolos=("http",)))
    m_todo = dict(c.ultima_descarga)
    solo_src = c.descargar(repo, sha, modo="partial_clone",
                           opciones=OpcionesDeClonado(max_bytes=max_bytes, timeout_s=300, rutas=("src",),
                                                      protocolos=("http",)))
    m_src = dict(c.ultima_descarga)
    print(f"\n[PENDIENTE 45] GitLab CE: archivo {m_archivo['bytes_archivo'] / 1048576:.1f} MB en "
          f"{m_archivo['segundos']:.2f} s; parcial árbol entero .git={m_todo['bytes_git'] / 1048576:.1f} MB, "
          f"{m_todo['ficheros']} ficheros en {m_todo['segundos']:.2f} s; parcial rutas=src "
          f".git={m_src['bytes_git'] / 1048576:.2f} MB, {m_src['ficheros']} ficheros en {m_src['segundos']:.2f} s")
    a = leer_tar(archivo, quitar_prefijo=True, max_bytes=max_bytes)
    t = leer_tar(todo, quitar_prefijo=True, max_bytes=max_bytes)
    s = leer_tar(solo_src, quitar_prefijo=True, max_bytes=max_bytes)
    assert set(a.ficheros) == set(t.ficheros) and len(t.ficheros) == 2013
    assert all(a.ficheros[r].contenido == t.ficheros[r].contenido for r in ("README.md", "assets/bin00.dat"))
    assert len(s.ficheros) == 2001 and not any(r.startswith("assets/") for r in s.ficheros)
    assert m_src["bytes_git"] < m_todo["bytes_git"] / 4
