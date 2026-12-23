"""Contenedor efímero por ejecución (TICKET_A_PR.md §Aislamiento). Sin Docker, NADA se ejecuta.

Por qué así: el agente ejecuta órdenes de shell con los permisos de quien lo
arranca y su análisis de órdenes es aproximado; el código del repositorio del
cliente tampoco es de fiar (los tests lo ejecutan). Por eso cada fase corre en su
propio contenedor, que se destruye al terminar, con:

- **red interna** (`docker network create --internal`): sin salida directa ni
  acceso a la red de la plataforma. La única salida es un **proxy** (squid) en
  otro contenedor, unido a esa red y a la de salida, que solo deja pasar
  `CONNECT` a los hosts de la lista blanca (API del modelo y, si la empresa lo
  pide, registros de paquetes). El host Git NO está en la lista: el código se
  baja y el PR se abre desde el servidor por API, así que el contenedor nunca
  ve una credencial de Git;
- **sin secretos de la plataforma**: nada se monta del host; el espacio de
  trabajo es un volumen propio que se rellena por la entrada estándar (tar) y
  se vacía por la salida estándar. Las variables del modelo van en un fichero
  `--env-file` temporal (0600) que se borra en cuanto se crea el contenedor;
- **usuario sin privilegios** (1000:1000), `--cap-drop ALL`,
  `no-new-privileges`, raíz de **solo lectura** (`--read-only`, `/tmp` y `HOME`
  en tmpfs) y el espacio de trabajo de solo lectura en la fase PLAN;
- **límites** de CPU, memoria (sin swap), procesos y **tiempo** (al pasarlo,
  `docker kill`);
- **destrucción**: contenedores, red y volumen se borran siempre (`finally`), y
  lo que quede de un worker caído a mitad lo barre `limpiar_huerfanos`.

**Anfitrión dedicado (PENDIENTE 46, docs/DESPLIEGUE.md §J).** Con
`TICKET_PR_DOCKER_HOST` (`tcp://…:2376`, TLS mutuo con `TICKET_PR_DOCKER_CERT_PATH`)
todo lo anterior ocurre en otra máquina Docker, sin acceso a la base de datos ni a
la red interna de la aplicación; el worker no recibe el socket de Docker. Con
`TICKET_PR_DOCKER_HOST_REQUIRED` el socket local no vale. `salud()` lo comprueba.

**Proxy corporativo (PENDIENTE 44).** `TICKET_PR_UPSTREAM_PROXY`: el proxy de la
lista blanca reenvía a ese proxy (`cache_peer … parent`, nunca directo). Si el
proxy inspecciona TLS, `TICKET_PR_EXTRA_CA_FILE` es el almacén de confianza del
agente (un volumen de solo lectura, nunca un montaje del host). Además, el proxy
de la lista blanca no conecta con redes privadas aunque el nombre esté permitido
(salvo los hosts de `OUTBOUND_PRIVATE_HOSTS_ALLOWED`).

Se habla con Docker por su CLI (`TICKET_PR_DOCKER_BIN`), con argumentos en lista
(nunca `shell=True`). `ordenes_*` construyen las órdenes sin ejecutarlas: los
tests las comprueban sin Docker.
"""
from __future__ import annotations

import base64
import logging
import os
import shutil
import subprocess
import tempfile
import time
import uuid
from dataclasses import dataclass, field
from typing import Optional
import io
import json as _json
import re
import tarfile
from app.core.outbound_url import _hosts_privados_permitidos
from app.services.ticket_a_pr.config import RANGOS
from datetime import datetime
from urllib.parse import urlparse

logger = logging.getLogger(__name__)

USUARIO = "1000:1000"
ETIQUETA = "contecflow.ticket_pr=1"
ALIAS_DEL_PROXY = "egress"
PUERTO_DEL_PROXY = 3128
#: Almacén de confianza del agente (volumen de solo lectura) y las variables que lo apuntan
#: (OpenSSL/Python, Node/Bun, requests, curl y git).
RUTA_CA = "/etc/contecflow/ca"
FICHERO_CA = "ca.pem"
VARIABLES_CA = ("SSL_CERT_FILE", "NODE_EXTRA_CA_CERTS", "REQUESTS_CA_BUNDLE", "CURL_CA_BUNDLE", "GIT_SSL_CAINFO")
#: Redes a las que el proxy de la lista blanca no conecta aunque el nombre esté permitido (RFC 1918,
#: bucle, enlace local, CGNAT, ULA): un nombre permitido que resuelve a la red interna no la abre.
#: Solo IPv4: la imagen de squid no tiene IPv6 activado (y por tanto tampoco sale por IPv6).
REDES_PRIVADAS = ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "127.0.0.0/8", "169.254.0.0/16",
                  "100.64.0.0/10", "0.0.0.0/8")


class DockerNoDisponible(RuntimeError):
    """No hay Docker (o no responde): el módulo lo dice y no ejecuta nada."""
    codigo = "ticket_pr_docker_no_disponible"


class AnfitrionNoDedicado(DockerNoDisponible):
    """`TICKET_PR_DOCKER_HOST_REQUIRED` y el Docker es el local: no se ejecuta nada."""
    codigo = "ticket_pr_anfitrion_no_dedicado"


class CaNoValida(RuntimeError):
    """`TICKET_PR_EXTRA_CA_FILE` no existe o no es un PEM con certificados."""
    codigo = "ticket_pr_ca_no_valida"


@dataclass(frozen=True)
class Limites:
    cpus: float = 2.0
    memoria_mb: int = 4096
    procesos: int = 512
    segundos: int = 900


@dataclass
class Pedido:
    imagen: str
    argumentos: list[str]
    espacio: bytes                                   # tar con el espacio de trabajo
    limites: Limites
    hosts_permitidos: list[tuple[str, int]] = field(default_factory=list)   # (host, puerto)
    entorno: dict[str, str] = field(default_factory=dict)                  # va por --env-file (0600)
    entrypoint: Optional[str] = None
    solo_lectura: bool = False                       # espacio de trabajo de solo lectura (PLAN)
    devolver_espacio: bool = False


@dataclass
class Resultado:
    codigo_salida: int
    salida: str
    errores: str
    segundos: int
    espacio: Optional[bytes] = None
    agotado: bool = False


def _settings():
    from app.core.config import settings
    return settings


def _docker() -> str:
    return str(getattr(_settings(), "TICKET_PR_DOCKER_BIN", "docker") or "docker")


def es_dedicado() -> bool:
    """¿Los agentes van a un anfitrión Docker aparte (TCP), no al socket local del worker?"""
    host = str(getattr(_settings(), "TICKET_PR_DOCKER_HOST", "") or "").strip().lower()
    return bool(host) and not host.startswith(("unix://", "npipe://"))


def entorno_docker() -> dict[str, str]:
    """Entorno del cliente `docker`: el del proceso con el anfitrión de los agentes encima.

    `DOCKER_TLS_VERIFY` se quita (no se pone a 0) cuando no se verifica: el cliente lo
    toma como verdadero con cualquier valor.
    """
    s = _settings()
    env = dict(os.environ)
    host = str(getattr(s, "TICKET_PR_DOCKER_HOST", "") or "").strip()
    if not host:
        return env
    env["DOCKER_HOST"] = host
    env.pop("DOCKER_CONTEXT", None)
    if host.lower().startswith("tcp://") and getattr(s, "TICKET_PR_DOCKER_TLS_VERIFY", True):
        env["DOCKER_TLS_VERIFY"] = "1"
    else:
        env.pop("DOCKER_TLS_VERIFY", None)
    certificados = str(getattr(s, "TICKET_PR_DOCKER_CERT_PATH", "") or "").strip()
    if certificados:
        env["DOCKER_CERT_PATH"] = certificados
    return env


def _correr(args: list[str], *, entrada: Optional[bytes] = None, timeout: float = 120,
            binario: bool = False) -> subprocess.CompletedProcess:
    env = entorno_docker()
    if binario or entrada is not None:
        return subprocess.run([_docker(), *args], input=entrada, capture_output=True, timeout=timeout, check=False,
                              env=env)
    return subprocess.run([_docker(), *args], capture_output=True, timeout=timeout, check=False,
                          encoding="utf-8", errors="replace", env=env)


#: Última comprobación (instante, resultado): la pantalla pregunta a menudo y
#: `docker version` cuesta un proceso; 30 s bastan para decir «no hay Docker».
_ULTIMA: list = [0.0, (False, None)]
_VIGENCIA_S = 30.0


def disponible() -> tuple[bool, Optional[str]]:
    """(¿hay Docker y responde el demonio?, versión del servidor)."""
    ahora = time.monotonic()
    if ahora - _ULTIMA[0] < _VIGENCIA_S:
        return _ULTIMA[1]
    resultado: tuple[bool, Optional[str]] = (False, None)
    if shutil.which(_docker()):
        try:
            r = _correr(["version", "--format", "{{.Server.Version}}"], timeout=15)
            if r.returncode == 0:
                resultado = (True, (r.stdout or "").strip()[:40] or None)
        except (OSError, subprocess.SubprocessError):
            logger.info("ticket_pr: docker no responde", exc_info=True)
    _ULTIMA[0], _ULTIMA[1] = ahora, resultado
    return resultado


def exigir_docker() -> None:
    if getattr(_settings(), "TICKET_PR_DOCKER_HOST_REQUIRED", False) and not es_dedicado():
        raise AnfitrionNoDedicado("anfitrión dedicado obligatorio")
    ok, _ = disponible()
    if not ok:
        raise DockerNoDisponible("docker no disponible")


def salud() -> dict:
    """Salud del anfitrión de los agentes (pantalla de configuración y prueba de conexión).

    Mide con `docker info`: si responde, si es dedicado y por TLS, versión, CPUs, memoria,
    opciones de seguridad del demonio (seccomp, apparmor, userns, rootless), contenedores del
    agente que hay ahora y si la imagen del proxy y la del ayudante están. `ok` = responde y,
    si se exige dedicado, lo es. Nunca devuelve rutas de certificados ni direcciones.
    """
    s = _settings()
    dedicado = es_dedicado()
    exigido = bool(getattr(s, "TICKET_PR_DOCKER_HOST_REQUIRED", False))
    salida: dict = {"ok": False, "responde": False, "dedicado": dedicado, "exigido": exigido,
                    "tls": dedicado and bool(getattr(s, "TICKET_PR_DOCKER_TLS_VERIFY", True)),
                    "version": None, "cpus": None, "memoria_mb": None, "seguridad": [],
                    "contenedores_del_agente": None, "proxy_superior": bool(getattr(s, "TICKET_PR_UPSTREAM_PROXY", "")),
                    "ca_extra": bool(getattr(s, "TICKET_PR_EXTRA_CA_FILE", "")), "codigo": None}
    if not shutil.which(_docker()):
        salida["codigo"] = DockerNoDisponible.codigo
        return salida
    try:
        r = _correr(["info", "--format", "{{json .}}"], timeout=20)
        if r.returncode == 0:
            info = _json.loads(r.stdout or "{}")
            salida.update(responde=True, version=str(info.get("ServerVersion") or "")[:40] or None,
                          cpus=info.get("NCPU"), memoria_mb=int(info.get("MemTotal") or 0) // (1024 * 1024) or None,
                          seguridad=sorted({str(o).split(",")[0].removeprefix("name=")
                                            for o in (info.get("SecurityOptions") or [])}))
            r = _correr(["ps", "-q", "--filter", f"label={ETIQUETA}"], timeout=20)
            if r.returncode == 0:
                salida["contenedores_del_agente"] = len([x for x in (r.stdout or "").split() if x])
    except (OSError, subprocess.SubprocessError, ValueError):
        logger.info("ticket_pr: salud del anfitrión", exc_info=True)
    if not salida["responde"]:
        salida["codigo"] = DockerNoDisponible.codigo
    elif exigido and not dedicado:
        salida["codigo"] = AnfitrionNoDedicado.codigo
    salida["ok"] = salida["responde"] and (dedicado or not exigido)
    return salida


def descargar_imagen(imagen: str, timeout: float = 600) -> bool:
    """`docker pull` de la imagen fijada (prueba de conexión). True si se descarga o ya está."""
    try:
        r = _correr(["pull", "--quiet", imagen], timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        logger.info("ticket_pr: no se pudo descargar %s", imagen, exc_info=True)
        return False
    return r.returncode == 0


# ── Órdenes (puras: se prueban sin Docker) ───────────────────────────────────

def _proxy_superior(url: str) -> Optional[tuple[str, int]]:
    """(host, puerto) de `TICKET_PR_UPSTREAM_PROXY` (`http://host:puerto`); `None` si está vacío."""
    if not (url or "").strip():
        return None
    p = urlparse(url if "://" in url else f"http://{url}")
    if not p.hostname or p.scheme not in ("http", ""):
        raise ValueError("ticket_pr_config_no_valida")
    return p.hostname, p.port or 3128


def configuracion_del_proxy(hosts: list[tuple[str, int]], superior: Optional[tuple[str, int]] = None,
                            privados_permitidos: tuple[str, ...] = ()) -> str:
    """squid.conf: solo esos hosts y puertos, nunca a redes privadas (salvo los hosts privados
    declarados), sin caché; con `superior`, todo sale por el proxy corporativo y nunca directo."""
    dominios = sorted({h.lower() for h, _ in hosts})
    puertos = sorted({int(p) for _, p in hosts} | {443})
    privados = sorted({h.lower() for h in privados_permitidos} & set(dominios))
    lineas = [
        f"http_port {PUERTO_DEL_PROXY}",
        "acl CONNECT method CONNECT",
        f"acl puertos port {' '.join(str(p) for p in puertos)}",
        f"acl permitidos dstdomain -n {' '.join(dominios)}" if dominios else "acl permitidos dstdomain -n .invalid",
        f"acl privadas dst {' '.join(REDES_PRIVADAS)}",
        "http_access deny !puertos",
    ]
    if privados:
        lineas += [f"acl privados_permitidos dstdomain -n {' '.join(privados)}", "http_access allow privados_permitidos"]
    if superior is None:
        # Sin proxy superior el propio squid resuelve y conecta: un nombre permitido que resuelve a la red
        # interna no pasa. Con proxy superior squid no resuelve (sin DNS externo esperaría 30 s por petición)
        # y la salida la decide el proxy corporativo.
        lineas.append("http_access deny privadas")
    lineas += [
        "http_access allow permitidos",
        "http_access deny all",
        "cache deny all",
        "via off",
        "forwarded_for delete",
        "access_log stdio:/dev/stdout",
        "cache_log /dev/stderr",
        "pid_filename none",
        "pinger_enable off",
        "coredump_dir /tmp",
    ]
    if superior is not None:
        lineas += [f"cache_peer {superior[0]} parent {int(superior[1])} 0 no-query no-digest default",
                   "never_direct allow all"]
    return "\n".join(lineas) + "\n"


def red_de_salida(nombres: dict, configurada: str) -> tuple[str, Optional[list[str]]]:
    """La red del proxy hacia fuera. 15-12-2026 (revisión multitenant): sin una red fijada por el operador (vacía o
    `bridge`), cada ejecución tiene la suya (`cf-tpr-out-…`) y su proxy no comparte red con los de otras empresas.
    Una red con nombre (`TICKET_PR_EGRESS_NETWORK`, p. ej. la que llega al proxy corporativo) se respeta tal cual."""
    configurada = (configurada or "").strip()
    if configurada and configurada != "bridge":
        return configurada, None
    return nombres["salida"], ["network", "create", "--label", ETIQUETA, nombres["salida"]]


def ordenes_de_preparacion(nombres: dict, helper: str) -> list[list[str]]:
    """Red interna, volumen y relleno del volumen (tar por la entrada estándar)."""
    return [
        ["network", "create", "--internal", "--label", ETIQUETA, nombres["red"]],
        ["volume", "create", "--label", ETIQUETA, nombres["volumen"]],
        ["run", "--rm", "-i", "--network", "none", "--label", ETIQUETA, "--user", "0:0", "--cap-drop", "ALL",
         "--cap-add", "CHOWN", "--cap-add", "DAC_OVERRIDE", "--cap-add", "FOWNER",
         "--security-opt", "no-new-privileges", "-v", f"{nombres['volumen']}:/workspace",
         "--entrypoint", "sh", helper, "-c", "tar -x -C /workspace && chown -R 1000:1000 /workspace"],
    ]


def orden_del_proxy(nombres: dict, imagen: str, hosts: list[tuple[str, int]], red: str = "bridge",
                    superior: Optional[tuple[str, int]] = None, privados_permitidos: tuple[str, ...] = ()) -> list[str]:
    """El proxy de la lista blanca. Arranca ya como su usuario sin privilegios (`TICKET_PR_EGRESS_PROXY_USER`),
    sin ninguna capacidad y con la raíz de solo lectura. Medido el 09-12-2026: con `SETUID/SETGID` squid
    bajaba de root a `proxy` y moría al reabrir `/dev/stdout` («Cannot open '/dev/stdout' for writing»), así que
    el agente se quedaba sin salida (`Try again` al resolver el alias del proxy)."""
    conf = base64.b64encode(configuracion_del_proxy(hosts, superior, privados_permitidos).encode()).decode()
    usuario = str(getattr(_settings(), "TICKET_PR_EGRESS_PROXY_USER", "") or "proxy")
    return ["run", "-d", "--name", nombres["proxy"], "--label", ETIQUETA, "--network", red or "bridge",
            "--user", usuario, "--cap-drop", "ALL", "--read-only", "--tmpfs", "/tmp:rw,nosuid,size=64m",  # noqa: S108 - tmpfs dentro del contenedor, no el /tmp del anfitrión
            "--security-opt", "no-new-privileges", "--memory", "256m", "--pids-limit", "128",
            "-e", f"SQUID_CONF_B64={conf}", "--entrypoint", "sh", imagen, "-c",
            'echo "$SQUID_CONF_B64" | base64 -d > /tmp/squid.conf && exec squid -N -f /tmp/squid.conf']


def orden_del_agente(nombres: dict, pedido: Pedido, fichero_de_entorno: Optional[str],
                     con_ca: bool = False) -> list[str]:
    lim = pedido.limites
    montaje = f"{nombres['volumen']}:/workspace" + (":ro" if pedido.solo_lectura else "")
    args = ["create", "--name", nombres["agente"], "--label", ETIQUETA,
            "--network", nombres["red"] if pedido.hosts_permitidos else "none",
            "--read-only", "--tmpfs", "/tmp:rw,nosuid,size=512m", "--tmpfs", "/home/agent:rw,nosuid,size=1024m",  # noqa: S108 - tmpfs dentro del contenedor
            "--user", USUARIO, "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
            "--pids-limit", str(lim.procesos), "--cpus", str(lim.cpus),
            "--memory", f"{lim.memoria_mb}m", "--memory-swap", f"{lim.memoria_mb}m",
            "-e", "HOME=/home/agent", "-v", montaje, "-w", "/workspace"]
    if pedido.hosts_permitidos:
        proxy = f"http://{ALIAS_DEL_PROXY}:{PUERTO_DEL_PROXY}"
        for var in ("HTTPS_PROXY", "HTTP_PROXY", "https_proxy", "http_proxy"):
            args += ["-e", f"{var}={proxy}"]
        args += ["-e", "NO_PROXY=", "-e", "no_proxy="]
    if con_ca:
        args += ["-v", f"{nombres['ca']}:{RUTA_CA}:ro"]
        for var in VARIABLES_CA:
            args += ["-e", f"{var}={RUTA_CA}/{FICHERO_CA}"]
    if fichero_de_entorno:
        args += ["--env-file", fichero_de_entorno]
    if pedido.entrypoint:
        args += ["--entrypoint", pedido.entrypoint]
    return args + [pedido.imagen, *pedido.argumentos]


def orden_de_exportacion(nombres: dict, helper: str) -> list[str]:
    return ["run", "--rm", "--network", "none", "--label", ETIQUETA, "--user", "0:0", "--cap-drop", "ALL",
            "--cap-add", "DAC_READ_SEARCH", "--security-opt", "no-new-privileges",
            "-v", f"{nombres['volumen']}:/workspace:ro", "--entrypoint", "tar", helper, "-c", "-C", "/workspace", "."]


def ordenes_de_ca(nombres: dict, helper: str) -> list[list[str]]:
    """Volumen con el almacén de confianza del agente, relleno por la entrada estándar (tar)."""
    return [
        ["volume", "create", "--label", ETIQUETA, nombres["ca"]],
        ["run", "--rm", "-i", "--network", "none", "--label", ETIQUETA, "--user", "0:0", "--cap-drop", "ALL",
         "--security-opt", "no-new-privileges", "-v", f"{nombres['ca']}:/ca", "--entrypoint", "sh", helper, "-c",
         "tar -x -C /ca && chmod -R a+rX /ca"],
    ]


def ordenes_de_limpieza(nombres: dict) -> list[list[str]]:
    """`rm -f -v`: la imagen del proxy (squid) declara `VOLUME /var/log/squid /var/spool/squid` y sin `-v` cada
    ejecución dejaba 2 volúmenes anónimos en el anfitrión (medido el 11-12-2026, PENDIENTE 62)."""
    return [["rm", "-f", "-v", nombres["agente"]], ["rm", "-f", "-v", nombres["proxy"]],
            ["network", "rm", nombres["red"]], ["network", "rm", nombres["salida"]],
            ["volume", "rm", "-f", nombres["volumen"]],
            ["volume", "rm", "-f", nombres["ca"]]]


def nombres_para(sufijo: Optional[str] = None) -> dict:
    s = sufijo or uuid.uuid4().hex[:12]
    return {"red": f"cf-tpr-net-{s}", "salida": f"cf-tpr-out-{s}", "volumen": f"cf-tpr-vol-{s}", "proxy": f"cf-tpr-proxy-{s}",
            "agente": f"cf-tpr-agent-{s}", "ca": f"cf-tpr-ca-{s}"}


def leer_ca(ruta: str) -> bytes:
    """El paquete PEM de `TICKET_PR_EXTRA_CA_FILE` (al menos un certificado) o `CaNoValida`."""
    try:
        with open(ruta, "rb") as f:
            datos = f.read(8 * 1024 * 1024)
    except OSError as exc:
        raise CaNoValida(ruta) from exc
    if b"-----BEGIN CERTIFICATE-----" not in datos:
        raise CaNoValida(ruta)
    return datos


def _tar_de_un_fichero(nombre: str, datos: bytes) -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as tar:
        info = tarfile.TarInfo(nombre)
        info.size, info.mode = len(datos), 0o644
        tar.addfile(info, io.BytesIO(datos))
    return buffer.getvalue()


def _edad_min(creado: str, ahora: float) -> Optional[float]:
    """Minutos desde `creado` (RFC 3339 de `inspect`, con nanosegundos); `None` si no se entiende."""
    m = re.match(r"^(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(?:\.(\d+))?(Z|[+-]\d\d:\d\d)?", (creado or "").strip())
    if not m:
        return None
    zona = "+00:00" if m.group(3) in (None, "Z") else m.group(3)
    texto = f"{m.group(1)}.{(m.group(2) or '0')[:6]}{zona}"
    return (ahora - datetime.fromisoformat(texto).timestamp()) / 60


def limpiar_huerfanos(max_edad_min: Optional[int] = None) -> dict:
    """Borra contenedores, redes y volúmenes del agente (etiqueta `ETIQUETA`) más viejos que
    `max_edad_min` (por defecto `TICKET_PR_ORPHAN_MAX_AGE_MIN`, nunca menos que el BUILD más largo
    admitido): lo que dejó un worker caído a mitad. Devuelve cuántos de cada uno."""
    minimo = int(RANGOS["build_timeout_min"][1]) + 5
    limite = max(int(max_edad_min if max_edad_min is not None
                     else getattr(_settings(), "TICKET_PR_ORPHAN_MAX_AGE_MIN", 300)), minimo)
    ahora = time.time()
    borrados = {"contenedores": 0, "redes": 0, "volumenes": 0}
    for tipo, listar, formato, borrar in (
            ("contenedores", ["ps", "-aq", "--filter", f"label={ETIQUETA}"], "{{.Created}}", ["rm", "-f", "-v"]),
            ("redes", ["network", "ls", "-q", "--filter", f"label={ETIQUETA}"], "{{.Created}}", ["network", "rm"]),
            ("volumenes", ["volume", "ls", "-q", "--filter", f"label={ETIQUETA}"], "{{.CreatedAt}}",
             ["volume", "rm", "-f"])):
        r = _correr(listar, timeout=60)
        ids = [x for x in (r.stdout or "").split() if x] if r.returncode == 0 else []
        for ident in ids:
            orden = ["inspect", "--format", formato, ident] if tipo == "contenedores" else \
                [listar[0], "inspect", "--format", formato, ident]
            edad = _edad_min((_correr(orden, timeout=30).stdout or ""), ahora)
            if edad is not None and edad >= limite and _correr([*borrar, ident], timeout=60).returncode == 0:
                borrados[tipo] += 1
    if any(borrados.values()):
        logger.warning("ticket_pr: restos del agente borrados (más de %s min): %s", limite, borrados)
    return borrados


def limpiar_huerfanos_si_hay_docker() -> Optional[dict]:
    """La limpieza que lanza el worker antes de sincronizar (PENDIENTE 46): sin Docker no hace nada y un fallo
    no para la sincronización (queda en el log con su traza). Aquí y no en `app/worker.py` (10-12-2026,
    PENDIENTE 62): el worker solo envuelve servicios y no traga errores."""
    try:
        return limpiar_huerfanos() if disponible()[0] else None
    except Exception:  # la limpieza no para la sincronización
        logger.warning("ticket_pr: limpieza de restos del agente fallida", exc_info=True)
        return None


# ── Ejecución ────────────────────────────────────────────────────────────────

def _fichero_de_entorno(entorno: dict[str, str]) -> Optional[str]:
    if not entorno:
        return None
    fd, ruta = tempfile.mkstemp(prefix="cf-tpr-", suffix=".env")
    try:
        os.chmod(ruta, 0o600)
    except OSError:
        logger.warning("ticket_pr: no se pudo restringir los permisos del fichero de entorno (secretos)", exc_info=True)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        for k, v in entorno.items():
            f.write(f"{k}={str(v).replace(chr(10), ' ')}\n")
    return ruta


def _borrar(ruta: Optional[str]) -> None:
    if ruta:
        try:
            os.remove(ruta)
        except OSError:
            logger.warning("ticket_pr: no se pudo borrar el fichero de entorno (secretos) %s", ruta, exc_info=True)


def _exigir(r: subprocess.CompletedProcess, paso: str) -> None:
    if r.returncode != 0:
        err = r.stderr if isinstance(r.stderr, str) else (r.stderr or b"").decode("utf-8", "replace")
        raise RuntimeError(f"docker {paso}: {err.strip()[:300]}")


def ejecutar(pedido: Pedido) -> Resultado:
    """Prepara, ejecuta y destruye. Lanza `DockerNoDisponible` si no hay Docker."""
    exigir_docker()
    s = _settings()
    helper = s.TICKET_PR_HELPER_IMAGE
    nombres = nombres_para()
    entorno_en_disco: Optional[str] = None
    ruta_ca = str(getattr(s, "TICKET_PR_EXTRA_CA_FILE", "") or "").strip()
    ca = leer_ca(ruta_ca) if ruta_ca and pedido.hosts_permitidos else None
    superior = _proxy_superior(str(getattr(s, "TICKET_PR_UPSTREAM_PROXY", "") or ""))
    inicio = time.monotonic()
    try:
        red, volumen, relleno = ordenes_de_preparacion(nombres, helper)
        if pedido.hosts_permitidos:
            _exigir(_correr(red), "network create")
        _exigir(_correr(volumen), "volume create")
        _exigir(_correr(relleno, entrada=pedido.espacio, timeout=300, binario=True), "preparar espacio")
        if ca is not None:
            crear_ca, rellenar_ca = ordenes_de_ca(nombres, helper)
            _exigir(_correr(crear_ca), "volume create ca")
            _exigir(_correr(rellenar_ca, entrada=_tar_de_un_fichero(FICHERO_CA, ca), timeout=120, binario=True),
                    "preparar ca")
        if pedido.hosts_permitidos:
            salida, crear_salida = red_de_salida(nombres, str(getattr(s, "TICKET_PR_EGRESS_NETWORK", "") or ""))
            if crear_salida:
                _exigir(_correr(crear_salida), "network create salida")
            _exigir(_correr(orden_del_proxy(nombres, s.TICKET_PR_EGRESS_PROXY_IMAGE, pedido.hosts_permitidos,
                                            red=salida,
                                            superior=superior,
                                            privados_permitidos=tuple(sorted(_hosts_privados_permitidos()))),
                            timeout=120), "proxy")
            _exigir(_correr(["network", "connect", "--alias", ALIAS_DEL_PROXY, nombres["red"], nombres["proxy"]]),
                    "network connect")
        entorno_en_disco = _fichero_de_entorno(pedido.entorno)
        _exigir(_correr(orden_del_agente(nombres, pedido, entorno_en_disco, con_ca=ca is not None), timeout=120),
                "create")
        _borrar(entorno_en_disco)           # Docker ya lo ha leído: no queda en disco
        entorno_en_disco = None
        agotado = False
        try:
            r = _correr(["start", "-a", nombres["agente"]], timeout=pedido.limites.segundos)
            codigo, salida, errores = r.returncode, r.stdout or "", r.stderr or ""
        except subprocess.TimeoutExpired as exc:
            agotado = True
            _correr(["kill", nombres["agente"]], timeout=30)
            codigo = 124
            salida = exc.stdout.decode("utf-8", "replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
            errores = exc.stderr.decode("utf-8", "replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
        espacio = None
        if pedido.devolver_espacio and not agotado:
            r = _correr(orden_de_exportacion(nombres, helper), timeout=300, binario=True)
            _exigir(r, "exportar espacio")
            espacio = r.stdout
        return Resultado(codigo, salida, errores, int(time.monotonic() - inicio), espacio, agotado)
    finally:
        _borrar(entorno_en_disco)
        for orden in ordenes_de_limpieza(nombres):
            try:
                _correr(orden, timeout=60)
            except (OSError, subprocess.SubprocessError):
                logger.warning("ticket_pr: limpieza «docker %s» fallida", " ".join(orden), exc_info=True)
