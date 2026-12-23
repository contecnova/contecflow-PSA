"""Clonado parcial para repositorios grandes en «Del ticket al PR» (PENDIENTE 45, 09-12-2026).

Igual para todos los proveedores (GitHub, GitLab): cada cliente solo dice la URL de clonado y la
credencial (`ClienteGit.url_de_clonado` / `credencial_de_clonado`); aquí está todo lo demás.

En vez del archivo completo del commit (`archive`), con `partial_clone`:

1. `git fetch --depth 1 --filter=blob:none <sha>`: solo el commit y sus árboles, ningún contenido;
2. si el repositorio tiene **rutas** (sparse), solo esas carpetas o ficheros (más los ficheros de la raíz);
3. `git checkout`: git pide en un lote solo los contenidos que caen dentro.

Límites (configurables por empresa, `limits.max_repo_mb` y `limits.clone_timeout_s`): el tiempo es para
todo el clonado (al pasarlo, se mata el grupo de procesos de git) y el tamaño se comprueba sobre lo
que queda en disco; nada pasa de ahí al agente.

Seguridad: solo `https` (los tests usan `file`), URL validada por el guardia de salidas y la IP fijada
(`http.curloptResolve`: sin DNS rebinding), sin redirecciones, sin configuración del sistema ni del
usuario, sin ganchos, sin submódulos ni LFS, sin terminal; la credencial va en una variable de entorno
de configuración de git (`GIT_CONFIG_*`), nunca en la URL ni en los argumentos del proceso. El
directorio temporal se borra siempre.
"""
from __future__ import annotations

import io
import os
import shutil
import signal
import subprocess
import tarfile
import tempfile
import time
from dataclasses import dataclass, field
from typing import Optional
from urllib.parse import urlparse

from app.core.codigos_de_error import ErrorConCodigo
from app.core.outbound_url import es_fallo_de_confianza_tls

#: Modos de descarga del código (por empresa y, si se quiere, por repositorio).
MODOS_DE_DESCARGA = ("archive", "partial_clone")

#: Variables del entorno del servidor que git puede necesitar (proxy de salida y CA); nada más pasa.
_ENTORNO_PERMITIDO = ("PATH", "HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy", "NO_PROXY", "no_proxy",
                      "SSL_CERT_FILE", "GIT_SSL_CAINFO", "LANG", "LC_ALL")


@dataclass(frozen=True)
class OpcionesDeClonado:
    max_bytes: int
    timeout_s: int
    rutas: tuple[str, ...] = ()
    protocolos: tuple[str, ...] = ("https",)


@dataclass
class Clonado:
    tar: bytes
    medidas: dict = field(default_factory=dict)


def _error(codigo: str, **params) -> ErrorConCodigo:
    return ErrorConCodigo(codigo, **params)


def patrones_sparse(rutas: tuple[str, ...]) -> list[str]:
    """Patrones de sparse-checkout (no cono): los ficheros de la raíz y cada ruta pedida."""
    salida = ["/*", "!/*/"]
    for ruta in rutas:
        limpia = str(ruta or "").strip().strip("/")
        if not limpia or ".." in limpia.split("/") or "\n" in limpia or limpia.startswith("!"):
            continue
        salida.append(f"/{limpia}")
    return salida


def _fijar_ip(url: str, protocolos: tuple[str, ...]) -> Optional[str]:
    """Valida la URL con el guardia de salidas y devuelve `host:puerto:ip` para `http.curloptResolve`."""
    p = urlparse(url)
    if p.scheme not in protocolos:
        raise _error("ticket_pr_git_clonado", paso="url")
    if p.scheme not in ("http", "https"):
        return None                          # `file` (solo tests)
    # import tardío: los tests sustituyen `validate_outbound_url`
    from app.core.outbound_url import validate_outbound_url, validar_host_saliente
    validate_outbound_url(url, field="git_url")
    ips = validar_host_saliente(p.hostname or "", field="git_url")
    if not ips:
        return None                          # host interno permitido expresamente (OUTBOUND_PRIVATE_HOSTS_ALLOWED)
    puerto = p.port or (443 if p.scheme == "https" else 80)
    return f"{p.hostname}:{puerto}:{ips[0]}"


def _entorno(casa: str, protocolos: tuple[str, ...], autorizacion: Optional[str], resolver: Optional[str]) -> dict:
    env = {k: v for k, v in os.environ.items() if k in _ENTORNO_PERMITIDO}
    config = [("protocol.allow", "never"), ("http.followRedirects", "false"), ("core.hooksPath", os.devnull),
              ("core.fsmonitor", "false"), ("advice.detachedHead", "false"), ("submodule.recurse", "false"),
              ("fetch.recurseSubmodules", "false"), ("core.symlinks", "true")]
    config += [(f"protocol.{p}.allow", "always") for p in protocolos]
    if autorizacion:
        config.append(("http.extraHeader", f"Authorization: {autorizacion}"))
    if resolver:
        config.append(("http.curloptResolve", resolver))
    env.update({"HOME": casa, "GIT_TERMINAL_PROMPT": "0", "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
                "GIT_LFS_SKIP_SMUDGE": "1", "GIT_ASKPASS": "", "SSH_ASKPASS": "", "GIT_CONFIG_COUNT": str(len(config))})
    for i, (clave, valor) in enumerate(config):
        env[f"GIT_CONFIG_KEY_{i}"], env[f"GIT_CONFIG_VALUE_{i}"] = clave, valor
    return env


def _git(git_bin: str, args: list[str], cwd: str, env: dict, hasta: float, paso: str, timeout_s: int) -> None:
    """Una orden de git dentro del plazo total; al pasarlo, se mata su grupo de procesos."""
    queda = hasta - time.monotonic()
    if queda <= 0:
        raise _error("ticket_pr_git_clonado_tiempo", segundos=timeout_s)
    proc = subprocess.Popen([git_bin, *args], cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                            stderr=subprocess.PIPE, start_new_session=True)
    try:
        _, err = proc.communicate(timeout=queda)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:  # motivo: proceso ya terminado: objetivo cumplido
            pass
        proc.communicate()
        raise _error("ticket_pr_git_clonado_tiempo", segundos=timeout_s) from None
    if proc.returncode != 0:
        # El mensaje de git no sale: puede llevar la URL interna; solo el paso y el código.
        if es_fallo_de_confianza_tls(err or b""):
            raise _error("ticket_pr_tls_no_confiable", paso=f"git {paso}")
        raise _error("ticket_pr_git_clonado", paso=f"{paso} ({proc.returncode})")


def _tamano(directorio: str) -> int:
    total = 0
    for raiz, _, ficheros in os.walk(directorio):
        for f in ficheros:
            try:
                total += os.lstat(os.path.join(raiz, f)).st_size
            except OSError:
                continue
    return total


def _a_tar(trabajo: str, max_bytes: int) -> tuple[bytes, int, int]:
    """El árbol de trabajo (sin `.git`) como tar bajo `repo/`, como los archivos de los proveedores."""
    buf = io.BytesIO()
    ficheros = total = 0
    with tarfile.open(fileobj=buf, mode="w") as tar:
        for raiz, dirs, nombres in os.walk(trabajo):
            dirs[:] = sorted(d for d in dirs if not (raiz == trabajo and d == ".git"))
            for nombre in sorted(nombres):
                ruta = os.path.join(raiz, nombre)
                total += os.lstat(ruta).st_size
                if total > max_bytes:
                    raise ValueError("ticket_pr_repo_demasiado_grande")
                tar.add(ruta, arcname="repo/" + os.path.relpath(ruta, trabajo), recursive=False)
                ficheros += 1
    return buf.getvalue(), ficheros, total


def clonar(url: str, sha: str, opciones: OpcionesDeClonado, autorizacion: Optional[str] = None) -> Clonado:
    """Clonado parcial de `sha` desde `url`: el tar del árbol (sin `.git`) y lo medido."""
    if not sha or not all(c in "0123456789abcdef" for c in sha.lower()) or len(sha) < 7:
        raise _error("ticket_pr_git_clonado", paso="sha")
    git_bin = shutil.which("git")
    if git_bin is None:
        raise _error("ticket_pr_git_clonado", paso="git")
    resolver = _fijar_ip(url, opciones.protocolos)
    inicio = time.monotonic()
    hasta = inicio + opciones.timeout_s
    temporal = tempfile.mkdtemp(prefix="contecflow-clon-")
    try:
        casa, trabajo = os.path.join(temporal, "casa"), os.path.join(temporal, "trabajo")
        os.makedirs(casa)
        env = _entorno(casa, opciones.protocolos, autorizacion, resolver)

        def git(paso: str, *args: str, cwd: str = trabajo) -> None:
            _git(git_bin, list(args), cwd, env, hasta, paso, opciones.timeout_s)

        git("init", "init", "-q", trabajo, cwd=temporal)
        git("remote", "remote", "add", "origin", url)
        if opciones.rutas:
            git("sparse", "config", "core.sparseCheckout", "true")
            with open(os.path.join(trabajo, ".git", "info", "sparse-checkout"), "w", encoding="utf-8") as f:
                f.write("\n".join(patrones_sparse(opciones.rutas)) + "\n")
        git("fetch", "fetch", "-q", "--depth=1", "--filter=blob:none", "--no-tags", "origin", sha)
        descargado_sin_contenido = _tamano(os.path.join(trabajo, ".git"))
        git("checkout", "-c", "core.sparseCheckoutCone=false", "checkout", "-q", "--detach", sha)
        descargado = _tamano(os.path.join(trabajo, ".git"))
        datos, ficheros, total = _a_tar(trabajo, opciones.max_bytes)
        return Clonado(tar=datos, medidas={
            "modo": "partial_clone", "segundos": round(time.monotonic() - inicio, 3), "ficheros": ficheros,
            "bytes_arbol": total, "bytes_git": descargado, "bytes_git_sin_contenido": descargado_sin_contenido,
            "rutas": len(opciones.rutas)})
    finally:
        shutil.rmtree(temporal, ignore_errors=True)
