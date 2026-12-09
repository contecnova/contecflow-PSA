"""Clientes Git (GitHub y GitLab) para «Del ticket al PR», detrás de una sola interfaz de proveedor.

Todo por la API HTTP del proveedor y desde el servidor (por el validador único
de salidas `app/core/outbound_url.py`): el contenedor del agente nunca recibe una
credencial de Git ni habla con el host Git.

- **GitHub**: GitHub App de la empresa. Por ejecución se pide un **token de
  instalación** (1 h) limitado a ESE repositorio y a los permisos mínimos
  `contents: write`, `pull_requests: write`, `statuses: write`. La rama
  protegida la protege GitHub (reglas de rama: exigir el estado
  `contecflow/cab` y revisión); contecflow solo crea `contecflow/...`.
- **GitLab** (gitlab.com o autoalojado: `gitlab_base_url`, también bajo una
  subruta): token de proyecto (rol Developer, alcance `api`) guardado cifrado.
  Las ramas protegidas no admiten push de Developer; el MR se abre como
  «Draft:» (GitLab no deja fusionar un borrador) y con el estado
  `contecflow/cab` (estado de commit = pipeline externa; «Pipelines must succeed»).

PENDIENTE 45 (09-12-2026): lo común vive en `ClienteGit` y cada proveedor solo
pone sus rutas y cabeceras: la petición (`_api`, con el código de error del
catálogo y el paso), la descarga por estrategia (`archive` del proveedor o
`partial_clone` común, `clonado.py`), el estado de la CI del commit (`estado_ci`,
sin contar el propio `contecflow/cab`) y los comentarios en el PR/MR (`comentar`).

Operaciones: rama base → sha; código en ese sha; rama nueva con un commit
(blobs/árbol/commit/ref en GitHub; API de commits en GitLab); abrir PR/MR; marcarlo
listo; publicar el estado del CAB; estado de la CI; comentar; leer el estado del
PR; prueba de credenciales. `ClienteGitSimulado` es el de los tests de flujo; el
doble HTTP de la API de GitLab está en `tests/test_ticket_a_pr_gitlab.py`.
"""
from __future__ import annotations

import base64
import logging
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Optional
from urllib.parse import quote, urlparse

from app.services.ticket_a_pr import clonado as _clonado
from app.services.ticket_a_pr.diff import Cambio
from app.services.textos_de_salida import texto

logger = logging.getLogger(__name__)

CONTEXTO_DE_ESTADO = "contecflow/cab"
ESTADOS = ("pending", "success", "failure")
#: Estado de la CI del commit (sin `contecflow/cab`), de peor a mejor; `none`: no hay CI.
ESTADOS_CI = ("failed", "canceled", "running", "pending", "success", "none")
PREFIJO_BORRADOR = "Draft: "

#: Transporte HTTP de los tests (doble de la API del proveedor). En producción, `None`.
_transporte = None


class ErrorGit(RuntimeError):
    """Fallo del proveedor Git, con código del catálogo y el estado HTTP (sin el cuerpo remoto)."""

    def __init__(self, codigo: str, estado: Optional[int] = None, paso: str = ""):
        super().__init__(f"{codigo} {paso} {estado or ''}".strip())
        self.codigo, self.estado, self.paso = codigo, estado, paso

    @property
    def params(self) -> dict:
        return {"paso": self.paso, "estado": self.estado or 0}


def _cliente_http(defecto: float = 30):
    """Cliente HTTP del proveedor git. La espera es `OUTBOUND_HTTP_TIMEOUT_SECONDS`
    si el operador la fija; si no, `defecto` (300 s para descargar el código,
    120 s para publicar, 30 s el resto)."""
    from app.core.outbound_url import cliente_httpx
    from app.services.settings_service import outbound_http_timeout
    extra = {"transport": _transporte} if _transporte is not None else {}
    return cliente_httpx(timeout=outbound_http_timeout(default=defecto), follow_redirects=True, **extra)


def _exigir(r, codigo: str, paso: str, *esperados: int) -> None:
    if r.status_code not in (esperados or (200,)):
        raise ErrorGit(codigo, r.status_code, paso)


def resumir_ci(estados: list[str]) -> str:
    """Un estado para todos los de la CI de un commit: manda el peor."""
    if not estados:
        return "none"
    for candidato in ESTADOS_CI:
        if candidato in estados:
            return candidato
    return "pending"


class ClienteGit(ABC):
    """Interfaz común de proveedor de repositorio. Los proveedores ponen rutas y cabeceras."""

    proveedor: str = ""
    #: Lo medido en la última descarga (modo, segundos, ficheros, bytes); lo apunta el servicio en el log.
    ultima_descarga: Optional[dict] = None

    # ── Lo que pone cada proveedor ──
    @abstractmethod
    def _cabeceras(self, repo: str) -> dict: ...

    @abstractmethod
    def _url(self, repo: str, ruta: str) -> str: ...

    @abstractmethod
    def url_de_clonado(self, repo: str) -> str: ...

    @abstractmethod
    def credencial_de_clonado(self, repo: str) -> tuple[str, str]:
        """(usuario, token) para git por HTTPS (va en una cabecera, nunca en la URL)."""

    @abstractmethod
    def _archivo(self, repo: str, sha: str) -> bytes:
        """El archivo (tar o tar.gz) del commit `sha` por la API del proveedor."""

    @abstractmethod
    def _estados_ci(self, repo: str, sha: str) -> list[str]:
        """Los estados de la CI del commit en `ESTADOS_CI`, sin contar `contecflow/cab`."""

    @abstractmethod
    def sha_de_rama(self, repo: str, rama: str) -> str: ...

    @abstractmethod
    def publicar(self, repo: str, base_sha: str, rama: str, cambios: list[Cambio], mensaje: str) -> str: ...

    @abstractmethod
    def abrir_pr(self, repo: str, rama: str, base: str, titulo: str, cuerpo: str) -> tuple[int, str]: ...

    @abstractmethod
    def actualizar_pr(self, repo: str, numero: int, *, cuerpo: Optional[str] = None,
                      listo: Optional[bool] = None) -> None: ...

    @abstractmethod
    def poner_estado(self, repo: str, sha: str, estado: str, descripcion: str, url: str) -> None: ...

    @abstractmethod
    def comentar(self, repo: str, numero: int, cuerpo: str) -> None: ...

    @abstractmethod
    def estado_pr(self, repo: str, numero: int) -> str:
        """open | merged | closed"""

    @abstractmethod
    def probar(self, repo: Optional[str]) -> dict:
        """{"ok", "detail", "verificado"}: credencial válida y, con `repo`, acceso a ese repositorio."""

    # ── Lo común ──
    def _pedir(self, metodo: str, repo: str, ruta: str = "", *, url: Optional[str] = None,
               cabeceras: Optional[dict] = None, defecto: float = 30, **kwargs):
        import httpx
        from app.core.outbound_url import es_fallo_de_confianza_tls
        destino = url or self._url(repo, ruta)
        try:
            with _cliente_http(defecto) as c:
                return c.request(metodo, destino,
                                 headers=cabeceras if cabeceras is not None else self._cabeceras(repo), **kwargs)
        except httpx.TransportError as exc:
            # Detrás de un proxy que inspecciona TLS sin su CA: código claro con el host, no «error interno».
            if es_fallo_de_confianza_tls(exc):
                raise ErrorGit("ticket_pr_tls_no_confiable", None, urlparse(destino).hostname or "") from exc
            raise

    def _api(self, metodo: str, repo: str, ruta: str, codigo: str, paso: str, *esperados: int, **kwargs):
        r = self._pedir(metodo, repo, ruta, **kwargs)
        _exigir(r, codigo, paso, *esperados)
        return r

    def descargar(self, repo: str, sha: str, *, modo: str = "archive",
                  opciones: Optional[_clonado.OpcionesDeClonado] = None) -> bytes:
        """El código del commit `sha`: archivo del proveedor o clonado parcial (repositorios grandes)."""
        if modo == "partial_clone" and opciones is not None:
            from app.core.outbound_url import cabecera_basic
            usuario, token = self.credencial_de_clonado(repo)
            res = _clonado.clonar(self.url_de_clonado(repo), sha, opciones, autorizacion=cabecera_basic(usuario, token))
            self.ultima_descarga = res.medidas
            return res.tar
        inicio = time.monotonic()
        datos = self._archivo(repo, sha)
        self.ultima_descarga = {"modo": "archive", "segundos": round(time.monotonic() - inicio, 3),
                                "bytes_archivo": len(datos)}
        return datos

    def estado_ci(self, repo: str, sha: str) -> str:
        return resumir_ci(self._estados_ci(repo, sha))


# ── GitHub ───────────────────────────────────────────────────────────────────

_CI_GITHUB = {"success": "success", "failure": "failed", "error": "failed", "pending": "pending"}


@dataclass
class ClienteGitHub(ClienteGit):
    app_id: str
    installation_id: str
    private_key: str
    api_url: str = "https://api.github.com"
    _token: Optional[str] = field(default=None, repr=False)
    _repo_del_token: Optional[str] = field(default=None, repr=False)

    proveedor = "github"

    def __repr__(self) -> str:
        return f"ClienteGitHub(app={self.app_id}, instalacion={self.installation_id})"

    def _jwt(self) -> str:
        import jwt
        ahora = int(time.time())
        return jwt.encode({"iat": ahora - 60, "exp": ahora + 540, "iss": str(self.app_id)}, self.private_key,
                          algorithm="RS256")

    def _cabeceras_de_la_app(self) -> dict:
        return {"Authorization": f"Bearer {self._jwt()}", "Accept": "application/vnd.github+json"}

    def _token_para(self, repo: str) -> str:
        """Token de instalación limitado a `repo` y a los permisos mínimos (no se guarda)."""
        if self._token and self._repo_del_token == repo:
            return self._token
        nombre = repo.split("/", 1)[-1]
        r = self._api("POST", repo, "", "ticket_pr_git_credencial", "token", 201,
                      url=f"{self.api_url.rstrip('/')}/app/installations/{self.installation_id}/access_tokens",
                      cabeceras=self._cabeceras_de_la_app(),
                      json={"repositories": [nombre],
                            "permissions": {"contents": "write", "pull_requests": "write", "statuses": "write"}})
        self._token, self._repo_del_token = r.json()["token"], repo
        return self._token

    def _cabeceras(self, repo: str) -> dict:
        return {"Authorization": f"Bearer {self._token_para(repo)}", "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28"}

    def _url(self, repo: str, ruta: str) -> str:
        return f"{self.api_url.rstrip('/')}/repos/{repo}{ruta}"

    def url_de_clonado(self, repo: str) -> str:
        """api.github.com → github.com; GitHub Enterprise `https://host/api/v3` → `https://host`."""
        p = urlparse(self.api_url.rstrip("/"))
        host = p.netloc[len("api."):] if p.netloc.startswith("api.") and not p.path else p.netloc
        ruta = p.path[:-len("/api/v3")] if p.path.endswith("/api/v3") else p.path
        return f"{p.scheme}://{host}{ruta}/{repo}.git"

    def credencial_de_clonado(self, repo: str) -> tuple[str, str]:
        return "x-access-token", self._token_para(repo)

    def sha_de_rama(self, repo: str, rama: str) -> str:
        r = self._api("GET", repo, f"/git/ref/heads/{quote(rama, safe='/')}", "ticket_pr_git_rama_no_encontrada", "rama")
        return r.json()["object"]["sha"]

    def _archivo(self, repo: str, sha: str) -> bytes:
        return self._api("GET", repo, f"/tarball/{sha}", "ticket_pr_git_descarga", "tarball", defecto=300).content

    def publicar(self, repo: str, base_sha: str, rama: str, cambios: list[Cambio], mensaje: str) -> str:
        def post(ruta: str, paso: str, datos: dict) -> dict:
            return self._api("POST", repo, ruta, "ticket_pr_git_publicar", paso, 201, defecto=120, json=datos).json()

        arbol_base = self._api("GET", repo, f"/git/commits/{base_sha}", "ticket_pr_git_publicar", "commit base",
                               defecto=120).json()["tree"]["sha"]
        entradas = []
        for cambio in cambios:
            if cambio.accion == "delete":
                entradas.append({"path": cambio.ruta, "mode": "100644", "type": "blob", "sha": None})
                continue
            blob = post("/git/blobs", "blob", {"content": base64.b64encode(cambio.contenido or b"").decode(),
                                               "encoding": "base64"})
            entradas.append({"path": cambio.ruta, "mode": "100755" if cambio.ejecutable else "100644",
                             "type": "blob", "sha": blob["sha"]})
        arbol = post("/git/trees", "tree", {"base_tree": arbol_base, "tree": entradas})
        sha = post("/git/commits", "commit", {"message": mensaje, "tree": arbol["sha"], "parents": [base_sha]})["sha"]
        # La rama es nueva: si ya existe, falla (nunca se reescribe una rama, y menos la protegida).
        post("/git/refs", "ref", {"ref": f"refs/heads/{rama}", "sha": sha})
        return sha

    def abrir_pr(self, repo: str, rama: str, base: str, titulo: str, cuerpo: str) -> tuple[int, str]:
        d = self._api("POST", repo, "/pulls", "ticket_pr_git_pr", "pull", 201,
                      json={"title": titulo[:250], "head": rama, "base": base, "body": cuerpo[:60000],
                            "maintainer_can_modify": False}).json()
        return int(d["number"]), str(d["html_url"])

    def actualizar_pr(self, repo: str, numero: int, *, cuerpo: Optional[str] = None,
                      listo: Optional[bool] = None) -> None:
        if cuerpo is None:
            return                      # en GitHub el merge lo bloquea el estado, no el borrador
        self._api("PATCH", repo, f"/pulls/{numero}", "ticket_pr_git_pr", "pull update", json={"body": cuerpo[:60000]})

    def poner_estado(self, repo: str, sha: str, estado: str, descripcion: str, url: str) -> None:
        self._api("POST", repo, f"/statuses/{sha}", "ticket_pr_git_estado", "status", 201,
                  json={"state": estado, "description": descripcion[:139], "context": CONTEXTO_DE_ESTADO,
                        "target_url": url or None})

    def _estados_ci(self, repo: str, sha: str) -> list[str]:
        d = self._api("GET", repo, f"/commits/{sha}/status", "ticket_pr_git_estado", "status get").json()
        return [_CI_GITHUB.get(s.get("state"), "pending") for s in d.get("statuses") or []
                if s.get("context") != CONTEXTO_DE_ESTADO]

    def comentar(self, repo: str, numero: int, cuerpo: str) -> None:
        self._api("POST", repo, f"/issues/{numero}/comments", "ticket_pr_git_pr", "comment", 201,
                  json={"body": cuerpo[:60000]})

    def estado_pr(self, repo: str, numero: int) -> str:
        d = self._api("GET", repo, f"/pulls/{numero}", "ticket_pr_git_pr", "pull get").json()
        return "merged" if d.get("merged") else ("closed" if d.get("state") == "closed" else "open")

    def probar(self, repo: Optional[str]) -> dict:
        r = self._pedir("GET", "", url=f"{self.api_url.rstrip('/')}/app/installations/{self.installation_id}",
                        cabeceras=self._cabeceras_de_la_app())
        if r.status_code != 200:
            return {"ok": False, "verificado": "nada", "detail": f"GitHub App HTTP {r.status_code}"}
        if not repo:
            return {"ok": True, "verificado": "credencial", "detail": texto("git.github_ok")}
        try:
            r = self._pedir("GET", repo)
        except ErrorGit as e:
            return {"ok": False, "verificado": "credencial", "detail": f"GitHub token {e.estado}"}
        if r.status_code != 200:
            return {"ok": False, "verificado": "credencial", "detail": f"GitHub repo HTTP {r.status_code}"}
        return {"ok": True, "verificado": "credencial_y_uso", "detail": texto("git.github_token", repo=repo)}


# ── GitLab ───────────────────────────────────────────────────────────────────

_CI_GITLAB = {"success": "success", "failed": "failed", "canceled": "canceled", "running": "running",
              "skipped": "success", "manual": "pending"}


@dataclass
class ClienteGitLab(ClienteGit):
    token: str
    base_url: str = "https://gitlab.com"

    proveedor = "gitlab"

    def __repr__(self) -> str:
        return f"ClienteGitLab({self.base_url})"

    def _cabeceras(self, repo: str = "") -> dict:
        return {"PRIVATE-TOKEN": self.token}

    def _raiz(self) -> str:
        return self.base_url.rstrip("/")

    def _url(self, repo: str, ruta: str) -> str:
        return f"{self._raiz()}/api/v4/projects/{quote(repo, safe='')}{ruta}"

    def url_de_clonado(self, repo: str) -> str:
        return f"{self._raiz()}/{repo}.git"

    def credencial_de_clonado(self, repo: str) -> tuple[str, str]:
        # GitLab acepta cualquier usuario con un token de proyecto; `oauth2` es el convenio.
        return "oauth2", self.token

    def sha_de_rama(self, repo: str, rama: str) -> str:
        r = self._api("GET", repo, f"/repository/branches/{quote(rama, safe='')}",
                      "ticket_pr_git_rama_no_encontrada", "rama")
        return r.json()["commit"]["id"]

    def _archivo(self, repo: str, sha: str) -> bytes:
        return self._api("GET", repo, "/repository/archive.tar.gz", "ticket_pr_git_descarga", "archive",
                         defecto=300, params={"sha": sha}).content

    def publicar(self, repo: str, base_sha: str, rama: str, cambios: list[Cambio], mensaje: str) -> str:
        acciones = []
        for cambio in cambios:
            if cambio.accion == "delete":
                acciones.append({"action": "delete", "file_path": cambio.ruta})
            else:
                acciones.append({"action": cambio.accion, "file_path": cambio.ruta, "encoding": "base64",
                                 "content": base64.b64encode(cambio.contenido or b"").decode(),
                                 "execute_filemode": bool(cambio.ejecutable)})
        # `branch` nueva desde `start_sha`: GitLab la crea; si ya existe, falla.
        r = self._api("POST", repo, "/repository/commits", "ticket_pr_git_publicar", "commits", 201, defecto=120,
                      json={"branch": rama, "start_sha": base_sha, "commit_message": mensaje, "actions": acciones})
        return r.json()["id"]

    def abrir_pr(self, repo: str, rama: str, base: str, titulo: str, cuerpo: str) -> tuple[int, str]:
        d = self._api("POST", repo, "/merge_requests", "ticket_pr_git_pr", "merge request", 201,
                      json={"source_branch": rama, "target_branch": base,
                            "title": f"{PREFIJO_BORRADOR}{titulo}"[:250], "description": cuerpo[:60000],
                            "remove_source_branch": True}).json()
        return int(d["iid"]), str(d["web_url"])

    def actualizar_pr(self, repo: str, numero: int, *, cuerpo: Optional[str] = None,
                      listo: Optional[bool] = None) -> None:
        datos: dict = {}
        if cuerpo is not None:
            datos["description"] = cuerpo[:60000]
        if listo is not None:
            titulo = str(self._api("GET", repo, f"/merge_requests/{numero}", "ticket_pr_git_pr",
                                   "merge request get").json().get("title") or "")
            sin = titulo[len(PREFIJO_BORRADOR):] if titulo.startswith(PREFIJO_BORRADOR) else titulo
            datos["title"] = sin if listo else f"{PREFIJO_BORRADOR}{sin}"
        if datos:
            self._api("PUT", repo, f"/merge_requests/{numero}", "ticket_pr_git_pr", "merge request update", json=datos)

    def poner_estado(self, repo: str, sha: str, estado: str, descripcion: str, url: str) -> None:
        gl = {"pending": "pending", "success": "success", "failure": "failed"}[estado]
        self._api("POST", repo, f"/statuses/{sha}", "ticket_pr_git_estado", "status", 200, 201,
                  json={"state": gl, "name": CONTEXTO_DE_ESTADO, "description": descripcion[:255],
                        "target_url": url or None})

    def _estados_ci(self, repo: str, sha: str) -> list[str]:
        """Los trabajos de las pipelines del commit y los estados externos (el último de cada nombre)."""
        filas = self._api("GET", repo, f"/repository/commits/{sha}/statuses", "ticket_pr_git_estado", "status get",
                          params={"per_page": 100}).json()
        salida = []
        for s in filas or []:
            if s.get("name") == CONTEXTO_DE_ESTADO:
                continue
            estado = _CI_GITLAB.get(s.get("status"), "pending")
            salida.append("success" if estado == "failed" and s.get("allow_failure") else estado)
        return salida

    def comentar(self, repo: str, numero: int, cuerpo: str) -> None:
        self._api("POST", repo, f"/merge_requests/{numero}/notes", "ticket_pr_git_pr", "note", 201,
                  json={"body": cuerpo[:60000]})

    def estado_pr(self, repo: str, numero: int) -> str:
        estado = self._api("GET", repo, f"/merge_requests/{numero}", "ticket_pr_git_pr", "merge request get").json().get("state")
        return "merged" if estado == "merged" else ("closed" if estado in ("closed", "locked") else "open")

    def probar(self, repo: Optional[str]) -> dict:
        r = self._pedir("GET", "", url=f"{self._raiz()}/api/v4/personal_access_tokens/self")
        if r.status_code != 200:
            return {"ok": False, "verificado": "nada", "detail": f"GitLab token HTTP {r.status_code}"}
        if not repo:
            return {"ok": True, "verificado": "credencial", "detail": texto("git.gitlab_ok")}
        r = self._pedir("GET", repo)
        if r.status_code != 200:
            return {"ok": False, "verificado": "credencial", "detail": texto("int.prueba.http", servicio="GitLab", estado=r.status_code)}
        return {"ok": True, "verificado": "credencial_y_uso", "detail": texto("git.acceso_proyecto", repo=repo)}


# ── Simulado (tests) ─────────────────────────────────────────────────────────

class ClienteGitSimulado(ClienteGit):
    """Repositorio en memoria: `ficheros` del árbol base; registra lo publicado, los PR y los estados."""

    def __init__(self, ficheros: Optional[dict[str, bytes]] = None, proveedor: str = "github"):
        self.proveedor = proveedor
        self.ficheros = ficheros if ficheros is not None else {"app.py": b"print('roto')\n", "README.md": b"# demo\n"}
        self.publicados: list[dict] = []
        self.prs: list[dict] = []
        self.estados: list[dict] = []
        self.actualizaciones: list[dict] = []
        self.comentarios: list[dict] = []
        self.descargas: list[dict] = []
        self.estado = "open"
        self.ci: list[str] = []

    # Sin red: las piezas HTTP del proveedor no se usan.
    def _cabeceras(self, repo: str) -> dict:
        return {}

    def _url(self, repo: str, ruta: str) -> str:
        return f"https://git.example/{repo}{ruta}"

    def url_de_clonado(self, repo: str) -> str:
        return f"https://git.example/{repo}.git"

    def credencial_de_clonado(self, repo: str) -> tuple[str, str]:
        return "simulado", "simulado"

    def descargar(self, repo: str, sha: str, *, modo: str = "archive",
                  opciones: Optional[_clonado.OpcionesDeClonado] = None) -> bytes:
        self.descargas.append({"repo": repo, "sha": sha, "modo": modo,
                               "rutas": list(opciones.rutas) if opciones else []})
        self.ultima_descarga = {"modo": modo, "segundos": 0.0, "ficheros": len(self.ficheros)}
        return self._archivo(repo, sha)

    def _estados_ci(self, repo: str, sha: str) -> list[str]:
        return list(self.ci)

    def comentar(self, repo: str, numero: int, cuerpo: str) -> None:
        self.comentarios.append({"numero": numero, "cuerpo": cuerpo})

    def sha_de_rama(self, repo: str, rama: str) -> str:
        return "a" * 40

    def _archivo(self, repo: str, sha: str) -> bytes:
        import io
        import tarfile
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w:gz") as tar:
            for ruta, contenido in self.ficheros.items():
                info = tarfile.TarInfo(f"owner-repo-{sha[:7]}/{ruta}")
                info.size = len(contenido)
                tar.addfile(info, io.BytesIO(contenido))
        return buf.getvalue()

    def publicar(self, repo: str, base_sha: str, rama: str, cambios: list[Cambio], mensaje: str) -> str:
        self.publicados.append({"repo": repo, "base": base_sha, "rama": rama, "mensaje": mensaje,
                                "cambios": [(c.ruta, c.accion) for c in cambios]})
        return "b" * 40

    def abrir_pr(self, repo: str, rama: str, base: str, titulo: str, cuerpo: str) -> tuple[int, str]:
        self.prs.append({"repo": repo, "rama": rama, "base": base, "titulo": titulo, "cuerpo": cuerpo})
        return len(self.prs), f"https://git.example/{repo}/pull/{len(self.prs)}"

    def actualizar_pr(self, repo: str, numero: int, *, cuerpo: Optional[str] = None,
                      listo: Optional[bool] = None) -> None:
        self.actualizaciones.append({"numero": numero, "cuerpo": cuerpo, "listo": listo})

    def poner_estado(self, repo: str, sha: str, estado: str, descripcion: str, url: str) -> None:
        self.estados.append({"sha": sha, "estado": estado, "descripcion": descripcion})

    def estado_pr(self, repo: str, numero: int) -> str:
        return self.estado

    def probar(self, repo: Optional[str]) -> dict:
        return {"ok": True, "verificado": "credencial_y_uso", "detail": "simulado"}


_forzado: Optional[ClienteGit] = None


def forzar_cliente(cliente: Optional[ClienteGit]) -> None:
    """Los tests fijan un cliente simulado (sin red ni credenciales)."""
    global _forzado
    _forzado = cliente


def cliente_para(proveedor: str, credenciales: dict) -> ClienteGit:
    """El cliente del proveedor con las credenciales de la empresa; 409 si faltan."""
    from app.core.codigos_de_error import ErrorConCodigo
    if _forzado is not None:
        return _forzado
    if proveedor == "github":
        app_id, inst, clave = (credenciales.get("github_app_id"), credenciales.get("github_installation_id"),
                               credenciales.get("github_private_key"))
        if not (app_id and inst and clave):
            raise ErrorConCodigo("ticket_pr_git_sin_credencial", proveedor="GitHub")
        return ClienteGitHub(str(app_id), str(inst), str(clave),
                             str(credenciales.get("github_api_url") or "https://api.github.com"))
    if proveedor == "gitlab":
        token = credenciales.get("gitlab_token")
        if not token:
            raise ErrorConCodigo("ticket_pr_git_sin_credencial", proveedor="GitLab")
        return ClienteGitLab(str(token), str(credenciales.get("gitlab_base_url") or "https://gitlab.com"))
    raise ErrorConCodigo("ticket_pr_proveedor_git_no_valido", proveedor=str(proveedor)[:20])
