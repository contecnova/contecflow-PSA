"""«Del ticket al PR» con GitLab y repositorios grandes (PENDIENTE 45, 09-12-2026).

Docs: docs/integraciones/TICKET_A_PR.md §6 y §13. Sin red ni credenciales: un **doble HTTP de la API v4 de
GitLab** (`GitLabDoble`, por `httpx.MockTransport` en el mismo `cliente_httpx` del validador de salidas) y
repositorios git locales generados en el propio test. Lo crítico:

- el cliente GitLab real (`ClienteGitLab`) habla la API: rama → sha, archivo, commit con acciones, MR en
  borrador («Draft:»), quitar el borrador al aprobarse, estado `contecflow/cab`, CI del commit sin contar
  el propio estado, notas en el MR, estado del MR y prueba de credenciales; URL de instancia autoalojada
  (también bajo una subruta) y errores con su código del catálogo;
- el flujo completo (plan → aprobación → build → MR → cambio → CAB) con `ClienteGitLab` contra el doble;
- la interfaz es la misma para GitHub (comentarios y CI con su doble mínimo);
- los webhooks de GitLab (mismo secreto por empresa que la integración Git) llevan a la ejecución el MR
  fusionado y el estado de la pipeline, solo en su empresa;
- clonado parcial (`--filter=blob:none` + sparse) medido con un repositorio grande generado: baja menos
  que el clonado completo, respeta las rutas, el tamaño máximo y el tiempo máximo.

Los tests contra un GitLab CE de verdad (Docker) están en `tests/docker/test_ticket_a_pr_gitlab_docker.py`.
"""
from __future__ import annotations

import base64
import io
import json
import os
import shutil
import subprocess
import tarfile
import time
from urllib.parse import parse_qs, unquote

import httpx
import pytest

from app.models.ticket_a_pr import TicketPrRun
from tests.conftest import auth
from tests.test_ticket_a_pr import BASE, _encender, _lanzar, _proveedor_de_ia, _proyecto, _ticket, cab, motor  # noqa: F401

TOKEN = "glpat-token-de-pruebas-0123456789"
INSTANCIA = "https://git.empresa.invalid/gitlab"     # autoalojada y bajo una subruta
PROYECTO = "grupo/sub/app"
GIT = shutil.which("git") or "git"


# ── Doble HTTP de la API v4 de GitLab ────────────────────────────────────────

class GitLabDoble:
    """Lo justo de la API v4 de GitLab que usa `ClienteGitLab`, con estado en memoria."""

    def __init__(self, prefijo: str = "/gitlab", ficheros: dict | None = None):
        self.prefijo = prefijo
        self.ficheros = ficheros or {"app.py": b"print('roto')\n", "README.md": b"# demo\n"}
        self.ramas = {"main": "c" * 40}
        self.commits: list[dict] = []
        self.mrs: dict[int, dict] = {}
        self.notas: dict[int, list[str]] = {}
        self.estados: dict[str, list[dict]] = {}
        self.peticiones: list[tuple[str, str]] = []

    def transporte(self) -> httpx.MockTransport:
        return httpx.MockTransport(self.manejar)

    def _json(self, codigo: int, datos) -> httpx.Response:
        return httpx.Response(codigo, json=datos)

    def manejar(self, req: httpx.Request) -> httpx.Response:
        ruta = req.url.raw_path.decode().split("?", 1)[0]
        self.peticiones.append((req.method, ruta))
        if req.headers.get("PRIVATE-TOKEN") != TOKEN:
            return self._json(401, {"message": "401 Unauthorized"})
        api = f"{self.prefijo}/api/v4/"
        if not ruta.startswith(api):
            return self._json(404, {"message": "404 Not Found"})
        partes = ruta[len(api):].split("/")
        if partes[:2] == ["personal_access_tokens", "self"]:
            return self._json(200, {"id": 1, "name": "contecflow", "scopes": ["api"], "active": True})
        if partes[0] != "projects" or len(partes) < 2 or unquote(partes[1]) != PROYECTO:
            return self._json(404, {"message": "404 Project Not Found"})
        resto, cuerpo = partes[2:], json.loads(req.content or b"{}") if req.content else {}
        consulta = parse_qs(req.url.query.decode() if isinstance(req.url.query, bytes) else req.url.query)
        if not resto:
            return self._json(200, {"id": 7, "path_with_namespace": PROYECTO})
        if resto[:2] == ["repository", "branches"]:
            rama = unquote(resto[2])
            if rama not in self.ramas:
                return self._json(404, {"message": "404 Branch Not Found"})
            return self._json(200, {"name": rama, "commit": {"id": self.ramas[rama]}})
        if resto[:2] == ["repository", "archive.tar.gz"]:
            sha = consulta["sha"][0]
            buf = io.BytesIO()
            with tarfile.open(fileobj=buf, mode="w:gz") as tar:
                for nombre, contenido in self.ficheros.items():
                    info = tarfile.TarInfo(f"app-{sha}-{sha}/{nombre}")
                    info.size = len(contenido)
                    tar.addfile(info, io.BytesIO(contenido))
            return httpx.Response(200, content=buf.getvalue())
        if resto == ["repository", "commits"] and req.method == "POST":
            if cuerpo["branch"] in self.ramas:
                return self._json(400, {"message": "A branch called this already exists"})
            sha = f"{len(self.commits) + 1:040x}"
            self.ramas[cuerpo["branch"]] = sha
            self.commits.append({**cuerpo, "id": sha})
            return self._json(201, {"id": sha})
        if resto[:2] == ["repository", "commits"] and resto[3:] == ["statuses"]:
            return self._json(200, self.estados.get(resto[2], []))
        if resto[0] == "statuses" and req.method == "POST":
            sha = resto[1]
            self.estados.setdefault(sha, [])
            self.estados[sha] = [e for e in self.estados[sha] if e["name"] != cuerpo["name"]] + [
                {"name": cuerpo["name"], "status": cuerpo["state"], "description": cuerpo["description"],
                 "allow_failure": False}]
            return self._json(201, {"id": len(self.estados[sha]), "status": cuerpo["state"]})
        if resto == ["merge_requests"] and req.method == "POST":
            iid = len(self.mrs) + 1
            self.mrs[iid] = {**cuerpo, "iid": iid, "state": "opened",
                             "web_url": f"https://git.empresa.invalid/gitlab/{PROYECTO}/-/merge_requests/{iid}"}
            return self._json(201, self.mrs[iid])
        if resto[0] == "merge_requests" and len(resto) >= 2:
            iid = int(resto[1])
            if iid not in self.mrs:
                return self._json(404, {"message": "404 Not found"})
            if resto[2:] == ["notes"] and req.method == "POST":
                self.notas.setdefault(iid, []).append(cuerpo["body"])
                return self._json(201, {"id": len(self.notas[iid])})
            if req.method == "PUT":
                self.mrs[iid].update(cuerpo)
            return self._json(200, self.mrs[iid])
        return self._json(404, {"message": "404 Not Found"})


@pytest.fixture()
def gitlab(monkeypatch):
    from app.services.ticket_a_pr import git_clientes
    doble = GitLabDoble()
    monkeypatch.setattr(git_clientes, "_transporte", doble.transporte())
    git_clientes.forzar_cliente(None)
    yield doble


def _cliente():
    from app.services.ticket_a_pr.git_clientes import ClienteGitLab
    return ClienteGitLab(TOKEN, INSTANCIA + "/")


# ── Cliente GitLab contra el doble ───────────────────────────────────────────

def test_cliente_gitlab_operaciones_contra_la_api(gitlab):
    from app.services.ticket_a_pr.diff import Cambio, leer_tar
    c = _cliente()
    assert c.sha_de_rama(PROYECTO, "main") == "c" * 40
    arbol = leer_tar(c.descargar(PROYECTO, "c" * 40), quitar_prefijo=True)
    assert set(arbol.ficheros) == {"app.py", "README.md"} and c.ultima_descarga["modo"] == "archive"
    sha = c.publicar(PROYECTO, "c" * 40, "contecflow/inc-1-abc", [
        Cambio("app.py", "update", b"print('ok')\n", False), Cambio("viejo.txt", "delete", None, False),
        Cambio("run.sh", "create", b"#!/bin/sh\n", True)], "Arreglo")
    commit = gitlab.commits[0]
    assert commit["start_sha"] == "c" * 40 and commit["branch"] == "contecflow/inc-1-abc"
    assert [(a["action"], a["file_path"]) for a in commit["actions"]] == [
        ("update", "app.py"), ("delete", "viejo.txt"), ("create", "run.sh")]
    assert base64.b64decode(commit["actions"][0]["content"]) == b"print('ok')\n"
    assert commit["actions"][2]["execute_filemode"] is True
    # MR en borrador: GitLab no deja fusionar un «Draft:».
    iid, url = c.abrir_pr(PROYECTO, "contecflow/inc-1-abc", "main", "Arreglo", "cuerpo")
    assert gitlab.mrs[iid]["title"] == "Draft: Arreglo" and url.endswith(f"/merge_requests/{iid}")
    assert gitlab.mrs[iid]["remove_source_branch"] is True
    c.poner_estado(PROYECTO, sha, "pending", "Pendiente del CAB", "https://contecflow.invalid/x")
    c.poner_estado(PROYECTO, sha, "failure", "Rechazado", "")
    assert gitlab.estados[sha][-1]["name"] == "contecflow/cab" and gitlab.estados[sha][-1]["status"] == "failed"
    # La CI no cuenta el propio estado: sin otra CI, «none»; con trabajos, manda el peor.
    assert c.estado_ci(PROYECTO, sha) == "none"
    gitlab.estados[sha] += [{"name": "test", "status": "success"}, {"name": "lint", "status": "running"}]
    assert c.estado_ci(PROYECTO, sha) == "running"
    gitlab.estados[sha] += [{"name": "e2e", "status": "failed", "allow_failure": True}]
    assert c.estado_ci(PROYECTO, sha) == "running"
    gitlab.estados[sha] += [{"name": "unit", "status": "failed", "allow_failure": False}]
    assert c.estado_ci(PROYECTO, sha) == "failed"
    c.comentar(PROYECTO, iid, "Cambio aprobado por el CAB")
    assert gitlab.notas[iid] == ["Cambio aprobado por el CAB"]
    c.actualizar_pr(PROYECTO, iid, cuerpo="nuevo", listo=True)
    assert gitlab.mrs[iid]["title"] == "Arreglo" and gitlab.mrs[iid]["description"] == "nuevo"
    c.actualizar_pr(PROYECTO, iid, listo=False)
    assert gitlab.mrs[iid]["title"] == "Draft: Arreglo"
    assert c.estado_pr(PROYECTO, iid) == "open"
    gitlab.mrs[iid]["state"] = "merged"
    assert c.estado_pr(PROYECTO, iid) == "merged"
    # Todo por la API de la instancia autoalojada (subruta incluida) y con el proyecto codificado.
    assert all(r.startswith("/gitlab/api/v4/") for _, r in gitlab.peticiones)
    assert any("/projects/grupo%2Fsub%2Fapp/" in r for _, r in gitlab.peticiones)


def test_errores_con_codigo_del_catalogo(gitlab):
    from app.services.ticket_a_pr.git_clientes import ClienteGitLab, ErrorGit
    c = _cliente()
    with pytest.raises(ErrorGit) as e:
        c.sha_de_rama(PROYECTO, "no-existe")
    assert e.value.codigo == "ticket_pr_git_rama_no_encontrada" and e.value.params == {"paso": "rama", "estado": 404}
    c.publicar(PROYECTO, "c" * 40, "contecflow/x", [], "m")
    with pytest.raises(ErrorGit) as e:      # la rama ya existe: nunca se reescribe
        c.publicar(PROYECTO, "c" * 40, "contecflow/x", [], "m")
    assert e.value.codigo == "ticket_pr_git_publicar" and e.value.estado == 400
    malo = ClienteGitLab("glpat-otro", INSTANCIA)
    assert malo.probar(None) == {"ok": False, "verificado": "nada", "detail": "GitLab token HTTP 401"}
    assert c.probar(None)["verificado"] == "credencial"
    assert c.probar(PROYECTO)["verificado"] == "credencial_y_uso"
    assert c.probar("grupo/otro")["ok"] is False
    # El token nunca sale en la representación del cliente (logs).
    assert TOKEN not in repr(c)


def test_cliente_para_usa_la_url_de_la_instancia_y_el_token_de_la_empresa():
    from app.core.codigos_de_error import ErrorConCodigo
    from app.services.ticket_a_pr import git_clientes
    git_clientes.forzar_cliente(None)
    c = git_clientes.cliente_para("gitlab", {"gitlab_token": TOKEN, "gitlab_base_url": INSTANCIA})
    assert isinstance(c, git_clientes.ClienteGitLab) and c.base_url == INSTANCIA
    assert c.url_de_clonado(PROYECTO) == f"{INSTANCIA}/{PROYECTO}.git"
    assert c.credencial_de_clonado(PROYECTO) == ("oauth2", TOKEN)
    assert git_clientes.cliente_para("gitlab", {"gitlab_token": TOKEN}).base_url == "https://gitlab.com"
    with pytest.raises(ErrorConCodigo) as e:
        git_clientes.cliente_para("gitlab", {"gitlab_base_url": INSTANCIA})
    assert e.value.codigo == "ticket_pr_git_sin_credencial"


def test_misma_interfaz_en_github_comentarios_ci_y_url_de_clonado(monkeypatch):
    """La misma interfaz de proveedor: GitHub pone solo sus rutas (doble mínimo de su API)."""
    from app.services.ticket_a_pr import git_clientes
    vistas = []

    def manejar(req: httpx.Request) -> httpx.Response:
        vistas.append((req.method, req.url.path))
        if req.url.path.endswith("/access_tokens"):
            return httpx.Response(201, json={"token": "ghs_token"})
        if req.url.path.endswith("/status"):
            return httpx.Response(200, json={"statuses": [
                {"context": "contecflow/cab", "state": "failure"}, {"context": "ci/test", "state": "success"}]})
        if req.url.path.endswith("/comments"):
            return httpx.Response(201, json={"id": 1})
        return httpx.Response(404)

    monkeypatch.setattr(git_clientes, "_transporte", httpx.MockTransport(manejar))
    monkeypatch.setattr(git_clientes.ClienteGitHub, "_jwt", lambda self: "jwt")
    gh = git_clientes.ClienteGitHub("1", "2", "clave")
    assert gh.estado_ci("acme/app", "d" * 40) == "success"     # el propio contecflow/cab no cuenta
    gh.comentar("acme/app", 5, "hola")
    assert ("POST", "/repos/acme/app/issues/5/comments") in vistas
    assert gh.url_de_clonado("acme/app") == "https://github.com/acme/app.git"
    assert git_clientes.ClienteGitHub("1", "2", "k", "https://ghe.empresa.invalid/api/v3").url_de_clonado("a/b") \
        == "https://ghe.empresa.invalid/a/b.git"
    assert gh.credencial_de_clonado("acme/app") == ("x-access-token", "ghs_token")
    assert git_clientes.resumir_ci([]) == "none" and git_clientes.resumir_ci(["success", "canceled"]) == "canceled"


# ── Flujo completo con GitLab (cliente real contra el doble) ─────────────────

def _credenciales_gitlab(db, org="1"):
    from app.services import integration_credentials_service as cred
    for clave, valor in (("gitlab_token", TOKEN), ("gitlab_base_url", INSTANCIA)):
        cred.set_credential(db, "ticket_pr", clave, valor, org)
    db.commit()


def _preparado_gitlab(client, db, admin_token, **repo_extra):
    _proveedor_de_ia(db)
    p = _proyecto(db)
    t = _ticket(db, p.id)
    _encender(client, admin_token)
    _credenciales_gitlab(db)
    r = client.post(f"{BASE}/repos", headers=auth(admin_token),
                    json={"project_id": p.id, "provider": "gitlab", "repo_full_name": PROYECTO,
                          "default_branch": "main", **repo_extra})
    assert r.status_code == 200, r.text
    return t, r.json()["data"]


def test_flujo_completo_con_gitlab_mr_en_borrador_y_cab(client, db, admin_token, pm_token, dev_token, motor,  # noqa: F811
                                                         gitlab, cab):  # noqa: F811
    t, repo = _preparado_gitlab(client, db, admin_token)
    run = _lanzar(client, pm_token, t.id, repo["id"]).json()["data"]
    assert run["status"] == "awaiting_approval", run
    r = client.post(f"{BASE}/ejecuciones/{run['id']}/plan", headers=auth(admin_token), json={"approve": True})
    assert r.status_code == 200, r.text
    run = client.get(f"{BASE}/ejecuciones/{run['id']}", headers=auth(pm_token)).json()["data"]
    assert run["status"] == "awaiting_cab", run
    mr = gitlab.mrs[run["pr_number"]]
    assert mr["title"].startswith("Draft: ") and mr["target_branch"] == "main"
    assert mr["source_branch"].startswith("contecflow/inc-")
    assert gitlab.estados[gitlab.commits[0]["id"]][0]["status"] == "pending"
    assert run["ci_state"] == "none"
    # El log apunta lo medido de la descarga (modo, ficheros, tamaño, tiempo).
    fila = db.get(TicketPrRun, run["id"])
    assert "archive" in (fila.log_redacted or "")
    # Una pipeline del repositorio en marcha → `ci_state`; el CAB aprueba → sin borrador y nota en el MR.
    gitlab.estados[fila.head_sha].append({"name": "test", "status": "running"})
    r = client.post(f"/api/v1/sd/changes/{run['change']['id']}/cab/vote", headers=auth(dev_token),
                    json={"approve": True})
    assert r.status_code == 200, r.text
    r = client.post(f"{BASE}/ejecuciones/{run['id']}/sincronizar", headers=auth(pm_token))
    datos = r.json()["data"]
    assert datos["status"] == "cab_approved" and datos["ci_state"] == "running"
    assert not mr["title"].startswith("Draft: ")
    assert [e["status"] for e in gitlab.estados[fila.head_sha] if e["name"] == "contecflow/cab"] == ["success"]
    assert len(gitlab.notas[run["pr_number"]]) == 1
    # Una persona fusiona en GitLab; contecflow solo lo lee.
    mr["state"] = "merged"
    r = client.post(f"{BASE}/ejecuciones/{run['id']}/sincronizar", headers=auth(pm_token))
    assert r.json()["data"]["status"] == "merged"
    assert not any(m == "PUT" and r.endswith("/merge") for m, r in gitlab.peticiones)


# ── Webhooks de GitLab (secreto por empresa) ────────────────────────────────

def _run_con_mr(db, org="1", repo=PROYECTO, numero=3, sha="e" * 40, proveedor="gitlab"):
    run = TicketPrRun(organization_id=org, source_type="ticket", provider=proveedor, repo_full_name=repo,
                      base_branch="main", instruction="x", status="awaiting_cab", pr_number=numero, head_sha=sha)
    db.add(run)
    db.commit()
    return run


def _secreto_de_webhook(db, org, valor):
    from app.core.encryption import encrypt_value
    from app.models.settings import IntegrationCredential
    db.add(IntegrationCredential(provider="webhooks", key="gitlab_secret", value_encrypted=encrypt_value(valor),
                                 organization_id=org))
    db.commit()


def test_webhook_de_gitlab_con_su_secreto_lleva_mr_y_pipeline_a_la_ejecucion(client, db):
    from app.models.mfa import Organization
    db.add(Organization(id="2", name="Otra", slug="otra-org", is_active=True))
    db.commit()
    nuestra, ajena = _run_con_mr(db), _run_con_mr(db, org="2")
    _secreto_de_webhook(db, "1", "secreto-de-la-empresa-1")
    url = "/api/v1/git/webhooks/gitlab/test-org"
    pipeline = {"object_kind": "pipeline", "project": {"path_with_namespace": PROYECTO},
                "object_attributes": {"sha": "e" * 40, "status": "failed", "source": "push"}}
    # Sin el secreto de la empresa, 403 y nada cambia.
    r = client.post(url, json=pipeline, headers={"X-Gitlab-Token": "otro"})
    assert r.status_code == 403
    r = client.post(url, json=pipeline, headers={"X-Gitlab-Token": "secreto-de-la-empresa-1"})
    assert r.status_code == 200, r.text
    db.expire_all()
    assert db.get(TicketPrRun, nuestra.id).ci_state == "failed"
    assert db.get(TicketPrRun, ajena.id).ci_state is None            # otra empresa: no se toca
    # La pipeline externa que crea el propio estado `contecflow/cab` no es la CI del repositorio.
    externa = {**pipeline, "object_attributes": {"sha": "e" * 40, "status": "success", "source": "external",
                                                  "name": "contecflow/cab"}}
    client.post(url, json=externa, headers={"X-Gitlab-Token": "secreto-de-la-empresa-1"})
    db.expire_all()
    assert db.get(TicketPrRun, nuestra.id).ci_state == "failed"
    # MR fusionado (por una persona) → la ejecución pasa a `merged` al momento, auditado.
    mr = {"object_kind": "merge_request", "project": {"path_with_namespace": PROYECTO},
          "object_attributes": {"iid": 3, "state": "merged", "source_branch": "contecflow/x", "title": "t"}}
    r = client.post(url, json=mr, headers={"X-Gitlab-Token": "secreto-de-la-empresa-1"})
    assert r.status_code == 200, r.text
    db.expire_all()
    assert db.get(TicketPrRun, nuestra.id).status == "merged"
    assert db.get(TicketPrRun, ajena.id).status == "awaiting_cab"
    from app.models.enterprise import AuditLog
    fila = db.query(AuditLog).filter(AuditLog.resource == "ticket_pr_run", AuditLog.resource_id == nuestra.id).first()
    assert fila is not None and fila.action == "TICKET_PR_CAB_SYNC"


def test_webhook_de_github_mismo_camino(db):
    from app.services.git_service import process_github_webhook
    run = _run_con_mr(db, repo="acme/app", numero=9, sha="f" * 40, proveedor="github")
    process_github_webhook(db, "status", {"repository": {"full_name": "acme/app"}, "sha": "f" * 40,
                                          "state": "success", "context": "ci/test"}, "1")
    process_github_webhook(db, "status", {"repository": {"full_name": "acme/app"}, "sha": "f" * 40,
                                          "state": "failure", "context": "contecflow/cab"}, "1")
    db.expire_all()
    assert db.get(TicketPrRun, run.id).ci_state == "success"
    process_github_webhook(db, "pull_request", {"action": "closed", "repository": {"full_name": "acme/app"},
                                                "pull_request": {"number": 9, "state": "closed", "merged": False,
                                                                 "head": {"ref": "x"}, "title": "t"}}, "1")
    db.expire_all()
    assert db.get(TicketPrRun, run.id).status == "closed"


# ── Repositorios grandes: configuración ──────────────────────────────────────

def test_repo_con_clonado_parcial_y_rutas_validado_y_auditado(client, db, admin_token):
    p = _proyecto(db)
    base = {"project_id": p.id, "provider": "gitlab", "repo_full_name": PROYECTO, "default_branch": "main"}
    for malo in ({"download_mode": "rsync"}, {"sparse_paths": ["../fuera"]}, {"sparse_paths": ["src/*"]}):
        r = client.post(f"{BASE}/repos", headers=auth(admin_token), json={**base, **malo})
        assert r.status_code == 422 and r.json()["code"] == "ticket_pr_config_no_valida", r.text
    r = client.post(f"{BASE}/repos", headers=auth(admin_token),
                    json={**base, "download_mode": "partial_clone", "sparse_paths": ["src/", "docs"]})
    assert r.status_code == 200, r.text
    repo = r.json()["data"]
    assert repo["download_mode"] == "partial_clone" and repo["sparse_paths"] == ["src", "docs"]
    r = client.patch(f"{BASE}/config", headers=auth(admin_token),
                     json={"download_mode": "partial_clone", "limits": {"clone_timeout_s": 5}})
    assert r.status_code == 422
    r = client.patch(f"{BASE}/config", headers=auth(admin_token),
                     json={"download_mode": "partial_clone", "limits": {"clone_timeout_s": 120}})
    cfg = r.json()["data"]["config"]
    assert r.status_code == 200 and cfg["limits"]["clone_timeout_s"] == 120 and cfg["download_mode"] == "partial_clone"
    from app.models.enterprise import AuditLog
    assert db.query(AuditLog).filter(AuditLog.resource == "ticket_pr_repo", AuditLog.action == "CREATE").count() == 1


def test_el_flujo_baja_con_el_modo_y_las_rutas_del_repositorio(client, db, admin_token, pm_token, motor):  # noqa: F811
    from app.services.ticket_a_pr import git_clientes
    g = git_clientes.ClienteGitSimulado(proveedor="gitlab")
    git_clientes.forzar_cliente(g)
    try:
        t, repo = _preparado_gitlab(client, db, admin_token, download_mode="partial_clone", sparse_paths=["src"])
        _lanzar(client, pm_token, t.id, repo["id"])
    finally:
        git_clientes.forzar_cliente(None)
    assert g.descargas and g.descargas[0]["modo"] == "partial_clone" and g.descargas[0]["rutas"] == ["src"]


# ── Repositorios grandes: clonado parcial medido ─────────────────────────────

def _git(*args, cwd):
    subprocess.run([GIT, *args], cwd=cwd, check=True, capture_output=True,
                   env={**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t.invalid",
                        "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t.invalid"})


@pytest.fixture(scope="module")
def repo_grande(tmp_path_factory):
    """Repositorio grande generado: 2 000 ficheros de código, 24 MB de binarios en `assets/` y una historia
    con versiones anteriores de los binarios (otros 24 MB que el clonado superficial no baja)."""
    origen = tmp_path_factory.mktemp("grande") / "origen"
    origen.mkdir()
    _git("init", "-q", "-b", "main", cwd=origen)
    _git("config", "uploadpack.allowFilter", "true", cwd=origen)
    _git("config", "uploadpack.allowAnySHA1InWant", "true", cwd=origen)
    for i in range(40):
        (origen / "src" / f"mod{i:02d}").mkdir(parents=True)
        for j in range(50):
            (origen / "src" / f"mod{i:02d}" / f"f{j:02d}.py").write_text(f"def f_{i}_{j}():\n    return {i * j}\n" * 20)
    (origen / "assets").mkdir()
    for version in range(2):
        for k in range(12):
            (origen / "assets" / f"bin{k:02d}.dat").write_bytes(os.urandom(2 * 1024 * 1024))
        (origen / "README.md").write_text(f"# grande v{version}\n")
        _git("add", "-A", cwd=origen)
        _git("commit", "-q", "-m", f"v{version}", cwd=origen)
    sha = subprocess.run([GIT, "rev-parse", "HEAD"], cwd=origen, capture_output=True, text=True,
                         check=True).stdout.strip()
    return origen, sha


def test_clonado_parcial_de_un_repositorio_grande_medido(repo_grande, tmp_path):
    from app.services.ticket_a_pr.clonado import OpcionesDeClonado, clonar
    from app.services.ticket_a_pr.diff import leer_tar
    origen, sha = repo_grande
    url = f"file://{origen}"
    max_bytes = 200 * 1024 * 1024
    # Referencia: clonado completo (toda la historia y todos los contenidos).
    inicio = time.monotonic()
    _git("clone", "-q", "--no-local", url, str(tmp_path / "completo"), cwd=tmp_path)
    s_completo = time.monotonic() - inicio
    git_completo = sum(f.stat().st_size for f in (tmp_path / "completo" / ".git").rglob("*") if f.is_file())
    # Clonado parcial del commit, todo el árbol.
    todo = clonar(url, sha, OpcionesDeClonado(max_bytes=max_bytes, timeout_s=120, protocolos=("file",)))
    # Clonado parcial con rutas (sparse): solo el código, sin los binarios.
    solo_src = clonar(url, sha, OpcionesDeClonado(max_bytes=max_bytes, timeout_s=120, rutas=("src",),
                                                  protocolos=("file",)))
    print(f"\n[PENDIENTE 45] repositorio grande: completo .git={git_completo / 1048576:.1f} MB en {s_completo:.2f} s; "
          f"parcial (árbol entero) .git={todo.medidas['bytes_git'] / 1048576:.1f} MB "
          f"(sin contenidos {todo.medidas['bytes_git_sin_contenido'] / 1048576:.2f} MB), "
          f"{todo.medidas['ficheros']} ficheros en {todo.medidas['segundos']:.2f} s; "
          f"parcial con rutas=src .git={solo_src.medidas['bytes_git'] / 1048576:.2f} MB, "
          f"{solo_src.medidas['ficheros']} ficheros en {solo_src.medidas['segundos']:.2f} s")
    arbol = leer_tar(todo.tar, quitar_prefijo=True, max_bytes=max_bytes)
    assert len(arbol.ficheros) == 2000 + 12 + 1
    # Sin historia: la mitad de los binarios (la versión anterior) no se baja.
    assert todo.medidas["bytes_git"] < git_completo * 0.75
    # Sin contenidos (antes del checkout), casi nada.
    assert todo.medidas["bytes_git_sin_contenido"] < 2 * 1024 * 1024
    # Con rutas: solo `src/` y los ficheros de la raíz; ningún binario.
    arbol_src = leer_tar(solo_src.tar, quitar_prefijo=True, max_bytes=max_bytes)
    assert len(arbol_src.ficheros) == 2001 and not any(r.startswith("assets/") for r in arbol_src.ficheros)
    assert solo_src.medidas["bytes_git"] < 5 * 1024 * 1024
    # Ni rastro de `.git` en lo que llega al agente.
    assert not any(r.startswith(".git") for r in arbol.ficheros)


def test_clonado_parcial_respeta_tamano_tiempo_y_protocolo(repo_grande):
    from app.core.codigos_de_error import ErrorConCodigo
    from app.services.ticket_a_pr.clonado import OpcionesDeClonado, clonar, patrones_sparse
    origen, sha = repo_grande
    url = f"file://{origen}"
    with pytest.raises(ValueError, match="ticket_pr_repo_demasiado_grande"):
        clonar(url, sha, OpcionesDeClonado(max_bytes=1024 * 1024, timeout_s=120, protocolos=("file",)))
    with pytest.raises(ErrorConCodigo) as e:
        clonar(url, sha, OpcionesDeClonado(max_bytes=10 ** 9, timeout_s=0, protocolos=("file",)))
    assert e.value.codigo == "ticket_pr_git_clonado_tiempo"
    # En producción solo https: `file://` (o cualquier otro) no se admite.
    with pytest.raises(ErrorConCodigo) as e:
        clonar(url, sha, OpcionesDeClonado(max_bytes=10 ** 9, timeout_s=60))
    assert e.value.codigo == "ticket_pr_git_clonado"
    with pytest.raises(ErrorConCodigo):
        clonar(url, "no-es-un-sha", OpcionesDeClonado(max_bytes=10 ** 9, timeout_s=60, protocolos=("file",)))
    # El guardia de salidas: una instancia en la red local no vale sin permiso expreso.
    from app.core.errores import ErrorDeDominio
    with pytest.raises((ErrorDeDominio, ErrorConCodigo)):
        clonar("https://127.0.0.1/grupo/app.git", sha, OpcionesDeClonado(max_bytes=10 ** 9, timeout_s=60))
    assert patrones_sparse(("src/", "../x", "!y", "docs")) == ["/*", "!/*/", "/src", "/docs"]


def test_la_credencial_del_clonado_no_va_en_la_url_ni_en_los_argumentos():
    from app.services.ticket_a_pr.clonado import _entorno
    env = _entorno("/tmp/casa", ("https",), "Basic dG9rZW4=", "git.empresa.invalid:443:203.0.113.5")
    claves = {env[f"GIT_CONFIG_KEY_{i}"]: env[f"GIT_CONFIG_VALUE_{i}"] for i in range(int(env["GIT_CONFIG_COUNT"]))}
    assert claves["http.extraHeader"] == "Authorization: Basic dG9rZW4="
    assert claves["http.curloptResolve"] == "git.empresa.invalid:443:203.0.113.5"
    assert claves["protocol.allow"] == "never" and claves["protocol.https.allow"] == "always"
    assert claves["http.followRedirects"] == "false" and env["GIT_TERMINAL_PROMPT"] == "0"
    assert env["GIT_CONFIG_NOSYSTEM"] == "1" and "SECRET_KEY" not in env and "DATABASE_URL" not in env


# ── Migración 300 ────────────────────────────────────────────────────────────

_MIGRACION = "alembic/versions/300_ticket_a_pr_gitlab_y_repos_grandes.py"


def test_migracion_300_cabeza_unica():
    import re
    from pathlib import Path
    raiz = Path(__file__).resolve().parent.parent
    revisiones, bajadas = set(), set()
    for p in (raiz / "alembic/versions").glob("*.py"):
        s = p.read_text(encoding="utf-8")
        r = re.search(r'^revision\s*(?::\s*str)?\s*=\s*["\']([^"\']+)', s, re.M)
        d = re.search(r"^down_revision[^=]*=\s*(.+)$", s, re.M)
        if r:
            revisiones.add(r.group(1))
        if d:
            bajadas.update(re.findall(r"[\"']([^\"']+)[\"']", d.group(1)))
    # 10-12-2026 (PENDIENTE 62): la 300 dejó de ser la última (301-308 cuelgan detrás); lo que se vigila es que
    # está en la cadena y que sigue habiendo una sola cabeza (test_alembic_schema_parity::test_hay_una_sola_cabeza).
    assert "300_ticket_a_pr_gitlab_y_repos_grandes" in revisiones
    assert len(revisiones - bajadas) == 1


def _aplicar_300(url: str, pasos: tuple[str, ...], monkeypatch) -> list[set]:
    import importlib.util
    from pathlib import Path
    import sqlalchemy as sa
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    spec = importlib.util.spec_from_file_location("m300", Path(__file__).resolve().parent.parent / _MIGRACION)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    engine = sa.create_engine(url)
    vistas = []
    for paso in pasos:
        with engine.begin() as c:
            monkeypatch.setattr(m, "op", Operations(MigrationContext.configure(c)))
            getattr(m, paso)()
        insp = sa.inspect(engine)
        vistas.append({c["name"] for t in ("ticket_pr_repos", "ticket_pr_runs") for c in insp.get_columns(t)})
    engine.dispose()
    return vistas


def test_migracion_300_ida_y_vuelta_en_sqlite(tmp_path, monkeypatch):
    import sqlalchemy as sa
    url = f"sqlite:///{tmp_path / 'm.db'}"
    with sa.create_engine(url).begin() as c:
        c.exec_driver_sql("CREATE TABLE ticket_pr_repos (id VARCHAR(36) PRIMARY KEY, provider VARCHAR(20))")
        c.exec_driver_sql("INSERT INTO ticket_pr_repos VALUES ('r1', 'gitlab')")
        c.exec_driver_sql("CREATE TABLE ticket_pr_runs (id VARCHAR(36) PRIMARY KEY, status VARCHAR(30))")
    nuevas = {"download_mode", "sparse_paths", "ci_state"}
    vistas = _aplicar_300(url, ("upgrade", "upgrade", "downgrade", "downgrade", "upgrade"), monkeypatch)
    assert [nuevas <= v for v in vistas] == [True, True, False, False, True]
    assert not any(nuevas & v for v in vistas[2:4])
    with sa.create_engine(url).begin() as c:       # los datos de antes siguen
        assert c.exec_driver_sql("SELECT provider FROM ticket_pr_repos WHERE id='r1'").scalar() == "gitlab"


@pytest.mark.docker
def test_migracion_300_ida_y_vuelta_en_postgresql(monkeypatch):
    """Con `PRUEBAS_POSTGRES_URL` (p. ej. un postgres:16 en Docker); si no, se salta."""
    url = os.environ.get("PRUEBAS_POSTGRES_URL")
    if not url:
        pytest.skip("sin PRUEBAS_POSTGRES_URL")
    import sqlalchemy as sa
    with sa.create_engine(url).begin() as c:
        c.exec_driver_sql("DROP TABLE IF EXISTS ticket_pr_runs, ticket_pr_repos")
        c.exec_driver_sql("CREATE TABLE ticket_pr_repos (id VARCHAR(36) PRIMARY KEY, provider VARCHAR(20))")
        c.exec_driver_sql("CREATE TABLE ticket_pr_runs (id VARCHAR(36) PRIMARY KEY, status VARCHAR(30))")
    nuevas = {"download_mode", "sparse_paths", "ci_state"}
    vistas = _aplicar_300(url, ("upgrade", "upgrade", "downgrade", "downgrade", "upgrade"), monkeypatch)
    assert [nuevas <= v for v in vistas] == [True, True, False, False, True]
