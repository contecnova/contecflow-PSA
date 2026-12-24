"""Modo Docker completo de Contecflow: `setup.sh docker` y `setup.bat docker` (22-11-2026).

Un único script para los dos lanzadores, para que hagan exactamente lo mismo en
Windows, macOS y Linux. Solo usa la biblioteca estándar: corre con cualquier
Python 3.8+ (el del sistema o el de .venv), sin instalar dependencias.

02-12-2026: es el modo POR DEFECTO de los dos lanzadores (`setup install|demo|clean|start|stop|
update|status|check|backup|restore`); el modo sin contenedores para programar es `setup dev ...`.

    python scripts/docker_stack.py comprobar                    # controles previos (setup check)
    python scripts/docker_stack.py arrancar [demo|clean|preguntar]
    python scripts/docker_stack.py actualizar                   # setup update
    python scripts/docker_stack.py reconstruir                  # reinicio tras una actualización (PENDIENTE 53)
    python scripts/docker_stack.py parar
    python scripts/docker_stack.py estado
    python scripts/docker_stack.py limpiar     # docker-clean: borra solo los volúmenes regenerables

`comprobar` (también al principio de `arrancar` y `actualizar`): Docker instalado (en Windows, si
falta, lo instala con winget; WSL2 comprobado), daemon en marcha (lo enciende), Docker Compose v2
(≥ 2.20 recomendado), memoria de Docker (≥ 4 GB; aviso por debajo de 6), disco libre (≥ 10 GB;
aviso por debajo de 20), puertos publicados libres o ya del propio stack, git, y aviso si el modo
dev sigue arrancado (dos planificadores sobre la misma base).

`actualizar`: controles; `git pull --ff-only` si el repositorio no tiene cambios locales; copia
de seguridad previa (scripts/copia_docker.py) si la base ya tiene esquema; `pull` de las imágenes
de terceros; reconstrucción con `--pull`; migraciones (servicio `migrate`) y espera de salud.

`arrancar`:
  1. Controles previos (`comprobar`).
  2. Completa el .env con lo que el compose exige y falta (credenciales de
     Postgres/S3, rol de aplicación APP_DB_USER/APP_DB_PASSWORD, METRICS_AUTH_TOKEN, usuario y contraseña de Grafana, el origen
     de la web en ALLOWED_ORIGINS). Los secretos se GENERAN una vez y se guardan
     en .env; nunca se escriben en el repositorio. Lo que ya tiene valor no se toca.
  3. Crea los volúmenes persistentes si faltan (contecflow_postgres_data,
     contecflow_s3_data). NUNCA los borra ni los recrea.
  4. Exporta las CAs del equipo para los builds (proxy corporativo; DESPLIEGUE §G),
     construye las imágenes y levanta infraestructura + perfil `app` + perfil
     `observability` (el servicio `migrate` aplica las migraciones antes de la
     API; si fallan, la API no arranca y se enseña su log).
  5. Intenta el perfil `host-metrics` (node-exporter, cAdvisor) aparte: si en
     Docker Desktop no arrancan, avisa y sigue.
  6. Espera a que la API esté sana, alinea la contraseña de Grafana con el .env
     y, si se pide (`demo`/`clean`), siembra los datos dentro del contenedor.
  7. Enseña las URLs.

`parar`: `docker compose down` de todos los perfiles, SIN `-v`: los datos se
conservan. Documentación: docs/OBSERVABILIDAD.md.
"""
from __future__ import annotations

import base64
import json
import os
import platform
import re
import secrets
import shutil
import subprocess
import sys
import time
from collections import deque
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
ENV = RAIZ / ".env"
PERFILES = ["--profile", "app", "--profile", "observability"]
TODOS_LOS_PERFILES = PERFILES + ["--profile", "s3", "--profile", "host-metrics"]
VOLUMENES_PERSISTENTES = ("contecflow_postgres_data", "contecflow_s3_data", "contecflow_uploads_data")
#: Los que escriben en la base (se paran para copiar, rehacer o sembrar) y todos los de la aplicación.
SERVICIOS_QUE_ESCRIBEN = ("api", "worker", "worker-pesadas", "beat")
SERVICIOS_DE_LA_APP = (*SERVICIOS_QUE_ESCRIBEN, "web")
_MARCADORES = ("CHANGE_ME", "REPLACE_ME", "TODO", "PLACEHOLDER", "YOUR_")


def info(msg: str) -> None:
    print(f"[INFO] {msg}", flush=True)


def ok(msg: str) -> None:
    print(f"[OK] {msg}", flush=True)


def aviso(msg: str) -> None:
    print(f"[WARN] {msg}", flush=True)


def fallo(msg: str) -> None:
    print(f"[ERROR] {msg}", flush=True)


# ── Docker ────────────────────────────────────────────────────────────────────

def _compose_base() -> list:
    if subprocess.run(["docker", "compose", "version"], capture_output=True).returncode == 0:
        return ["docker", "compose"]
    if shutil.which("docker-compose"):
        return ["docker-compose"]
    return []


def compose(*args, capturar=False, comprobar=False):
    base = _compose_base()
    r = subprocess.run(base + list(args), cwd=RAIZ, capture_output=capturar, text=True)
    if comprobar and r.returncode != 0:
        raise SystemExit(r.returncode)
    return r


#: PENDIENTE 164: por qué falla una construcción (en este orden) y qué decir.
FALLOS_DE_CONSTRUCCION = (
    ("certificados", re.compile(r"SELF_SIGNED_CERT|CERTIFICATE_VERIFY_FAILED|unable to get local issuer", re.I)),
    ("red", re.compile(r"Read timed out|ReadTimeoutError|Connection ?reset|ConnectionResetError|IncompleteRead|ETIMEDOUT"
                       r"|ECONNRESET|TLS handshake timeout|i/o timeout|Temporary failure in name resolution", re.I)),
)
MENSAJES_DE_CONSTRUCCION = {
    "certificados": "La red usa un proxy con su propia CA y este equipo no la tiene instalada. docs/DESPLIEGUE.md §G, "
                    "Docker detrás de un proxy.",
    "red": "La descarga de paquetes se cortó (red lenta o inestable). Vuelve a lanzar el setup: los paquetes de Python ya "
           "descargados quedan en caché. Más margen: PIP_ESPERA_S y PIP_REINTENTOS en el .env (docs/DESPLIEGUE.md §G).",
    "otro": "Revisa el mensaje de arriba.",
}


def causa_del_fallo(salida: str) -> str:
    """`certificados`, `red` u `otro`, según la salida de la construcción."""
    return next((causa for causa, patron in FALLOS_DE_CONSTRUCCION if patron.search(salida or "")), "otro")


def _construir(*args) -> tuple:
    """`compose build` enseñando la salida según sale: (código, últimas líneas)."""
    cola: deque = deque(maxlen=400)
    with subprocess.Popen(_compose_base() + [*PERFILES, "build", *args], cwd=RAIZ, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace") as p:
        for linea in p.stdout:
            print(linea, end="", flush=True)
            cola.append(linea)
    return p.returncode, "".join(cola)


def construir_imagenes(actualizar_bases: bool = False) -> str:
    """Construye las dos imágenes de una en una. Devuelve "" si salen bien o la causa del fallo."""
    for servicio in ("migrate", "web"):
        codigo, salida = _construir(*(["--pull"] if actualizar_bases else []), servicio)
        if codigo != 0:
            # Un corte puntual del constructor (BuildKit «rpc error ... EOF») no debe tumbar el arranque:
            # un reintento, ya con la caché de lo construido (02-12-2026).
            aviso(f"La construcción de {servicio} ha fallado; se reintenta una vez...")
            codigo, salida = _construir(servicio)
        if codigo != 0:
            return causa_del_fallo(salida)
    return ""


def _servicios_en_marcha() -> list:
    r = compose(*PERFILES, "ps", "--status", "running", "--services", capturar=True)
    vivos = (r.stdout or "").split() if r.returncode == 0 else []
    return [s for s in SERVICIOS_DE_LA_APP if s in vivos]


def _ultimas_lineas(texto: str, n: int = 8) -> str:
    """Últimas `n` líneas no vacías de una salida (para enseñar el error real sin volcarlo entero)."""
    lineas = [l for l in (texto or "").splitlines() if l.strip()]
    return "\n".join(lineas[-n:]) or "(sin salida)"


def _daemon_vivo() -> bool:
    return subprocess.run(["docker", "info"], capture_output=True).returncode == 0


def _usuario() -> str:
    """Quién ejecuta esto, por el sistema: la variable USER falta en cron, systemd y algunos `su`."""
    import pwd
    return pwd.getpwuid(os.geteuid()).pw_name


def _sin_permiso_de_docker() -> bool:
    """Linux: el daemon está en marcha, pero esta sesión no puede hablar con él (falta el grupo docker)."""
    if platform.system() != "Linux" or os.geteuid() == 0:
        return False
    r = subprocess.run(["docker", "info"], capture_output=True, text=True, env={**os.environ, "LC_ALL": "C"})
    return r.returncode != 0 and "permission denied" in (r.stdout + r.stderr).lower()


def _seguir_con_el_grupo_docker() -> None:
    """17-12-2026: el grupo docker recién concedido no vale en la sesión abierta. En vez de pedir que se cierre,
    se relanza esta misma orden con `sg docker`. No vuelve si lo consigue; si no puede, lo explica y para."""
    import grp
    import shlex
    try:
        miembro = _usuario() in grp.getgrnam("docker").gr_mem
    except KeyError:
        miembro = False
    if miembro and shutil.which("sg") and not os.environ.get("CONTECFLOW_CON_GRUPO_DOCKER"):
        info("Tu usuario ya está en el grupo docker, pero esta sesión aún no: se sigue con el grupo activado.")
        sys.stdout.flush()
        os.environ["CONTECFLOW_CON_GRUPO_DOCKER"] = "1"
        os.execvp("sg", ["sg", "docker", "-c", shlex.join([sys.executable, *sys.argv])])
    if miembro:
        fallo("Tu usuario ya está en el grupo docker, pero esta sesión aún no. Cierra la sesión, vuelve a entrar y "
              "repite este comando.")
    else:
        fallo("Docker está en marcha, pero tu usuario no tiene permiso para usarlo. Ejecuta "
              "`sudo usermod -aG docker $USER`, cierra la sesión, vuelve a entrar y repite este comando.")
    raise SystemExit(1)


def asegurar_docker() -> None:
    if not shutil.which("docker"):
        fallo("Docker no está instalado. Instala Docker Desktop (Windows/macOS) o Docker Engine (Linux).")
        raise SystemExit(1)
    if _sin_permiso_de_docker():
        _seguir_con_el_grupo_docker()
    if not _daemon_vivo():
        aviso("El daemon de Docker no responde; intentando arrancarlo (hasta 3 min)...")
        sistema = platform.system()
        try:
            if sistema == "Windows":
                for exe in (Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Docker" / "Docker"
                            / "Docker Desktop.exe",):
                    if exe.exists():
                        subprocess.Popen([str(exe)], close_fds=True)
            elif sistema == "Darwin":
                subprocess.run(["open", "-ga", "Docker"], capture_output=True)
            elif shutil.which("systemctl"):
                sudo = ["sudo"] if os.geteuid() != 0 and shutil.which("sudo") else []
                subprocess.run([*sudo, "systemctl", "start", "docker"], stdout=subprocess.DEVNULL)
        except OSError:
            pass
        limite = time.time() + 180
        while not _daemon_vivo():
            if _sin_permiso_de_docker():
                _seguir_con_el_grupo_docker()
            if time.time() > limite:
                fallo("Docker no arrancó en 3 min. Ábrelo a mano y repite.")
                raise SystemExit(1)
            time.sleep(3)
    if not _compose_base():
        fallo("No se encuentra `docker compose` ni `docker-compose`.")
        raise SystemExit(1)
    ok("Docker disponible")


def _volumen_existe(nombre: str) -> bool:
    return subprocess.run(["docker", "volume", "inspect", nombre], capture_output=True).returncode == 0


def asegurar_volumenes_persistentes() -> None:
    """Equivale a `ensure_persistent_volumes` de setup.sh: crea, nunca borra."""
    creados = []
    for v in VOLUMENES_PERSISTENTES:
        if not _volumen_existe(v):
            subprocess.run(["docker", "volume", "create", v], capture_output=True, check=False)
            creados.append(v)
    if creados:
        info("Volúmenes persistentes creados: " + ", ".join(creados))
    else:
        ok("Volúmenes persistentes ya presentes (protegidos de 'down -v')")
    # 02-12-2026: la app corre como appuser (uid 10001) y un volumen recién creado es de root: sin esto, la API no
    # arrancaba (PermissionError en uploads/). Idempotente; solo la raíz del volumen y lo que no sea ya suyo.
    if _volumen_existe("contecflow_uploads_data"):
        subprocess.run(["docker", "run", "--rm", "-v", "contecflow_uploads_data:/datos", "alpine", "sh", "-c",
                        "find /datos ! -user 10001 -exec chown 10001:10001 {} +"], capture_output=True, check=False)



def asegurar_carpeta_de_actualizaciones() -> None:
    """Carpeta del anfitrión que comparten la API y el ejecutor de actualizaciones (docker-compose.yml, api).

    09-12-2026 (PENDIENTE 53): sin ella, la API (appuser, uid 10001) no podía escribir en `ACTUALIZACIONES_DIR` y el
    aviso de versión daba 500. Se crea si falta y se deja del usuario de la app con el mismo método que el volumen de
    `uploads` (un contenedor efímero), así funciona sin sudo en Linux; en Docker Desktop no hace falta.

    23-12-2026 (PENDIENTE 160): dejarla solo del uid 10001 rompía al ejecutor, que corre en el anfitrión con el
    usuario de quien instala (PermissionError al crear `ejecutor.lock`), y se repetía en cada arranque, también en el
    reinicio de la propia actualización. Ahora es COMPARTIDA: dueño, quien instala (`SUDO_UID` si va con sudo);
    grupo, el de la app (10001); grupo con escritura y setgid en las carpetas, para que lo que cree cualquiera de
    los dos siga siendo del grupo y lo pueda escribir el otro.
    """
    carpeta = RAIZ / "backups" / "actualizaciones"
    carpeta.mkdir(parents=True, exist_ok=True)
    if os.name == "posix":
        subprocess.run(["docker", "run", "--rm", "-v", f"{carpeta}:/datos", "alpine", "sh", "-c",
                        orden_de_permisos_compartidos("/datos", *dueno_del_anfitrion())],
                       capture_output=True, check=False)


UID_DE_LA_APP = 10001


def dueno_del_anfitrion() -> tuple[int, int]:
    """(uid, gid) de quien instala: el de `sudo` si se lanzó con sudo, si no el del proceso."""
    uid = int(os.environ.get("SUDO_UID") or os.getuid())  # type: ignore[attr-defined]  # solo POSIX
    gid = int(os.environ.get("SUDO_GID") or os.getgid())  # type: ignore[attr-defined]
    return uid, gid


def orden_de_permisos_compartidos(ruta: str, uid: int, _gid: int = 0) -> str:
    """Orden `sh` (en un contenedor efímero) que deja `ruta` del anfitrión y del grupo de la app, con escritura de
    grupo y setgid en las carpetas. Idempotente."""
    return (f"chown -R {int(uid)}:{UID_DE_LA_APP} {ruta} && chmod -R g+rwX {ruta} && "
            f"find {ruta} -type d -exec chmod g+s {{}} +")


# ── .env ──────────────────────────────────────────────────────────────────────

class Env:
    """Lectura y alta de claves en .env conservando todo lo demás (y sus finales de línea)."""

    def __init__(self, ruta: Path):
        self.ruta = ruta
        # Sin traducir los saltos (newline=""): `read_text` convierte CRLF en LF y
        # el .env de Windows se reescribía con LF.
        self.texto = ""
        if ruta.exists():
            with open(ruta, encoding="utf-8", newline="") as f:
                self.texto = f.read()
        self.salto = "\r\n" if "\r\n" in self.texto else "\n"

    def leer(self, clave: str) -> str:
        valor = ""
        for linea in self.texto.splitlines():
            if linea.startswith(clave + "="):
                valor = linea.split("=", 1)[1].strip()
        if valor.upper().startswith(_MARCADORES):
            return ""
        return valor

    def poner(self, clave: str, valor: str) -> None:
        lineas = self.texto.splitlines()
        for i, linea in enumerate(lineas):
            if linea.startswith(clave + "="):
                lineas[i] = f"{clave}={valor}"
                break
        else:
            lineas.append(f"{clave}={valor}")
        self.texto = self.salto.join(lineas) + self.salto
        self.ruta.write_text(self.texto, encoding="utf-8", newline="")


def _secreto(n: int = 24) -> str:
    return secrets.token_urlsafe(n)


def _contrasena() -> str:
    return secrets.token_urlsafe(15).replace("-", "x").replace("_", "y") + "Aa1!"


def _puerto(valor: str, defecto: str) -> tuple:
    """`127.0.0.1:8080` | `8080` → ('localhost', '8080')."""
    valor = (valor or defecto).strip()
    if ":" in valor:
        host, puerto = valor.rsplit(":", 1)
    else:
        host, puerto = "", valor
    if host in ("", "127.0.0.1", "0.0.0.0"):
        host = "localhost"
    return host, puerto


def _volumen_con_datos(nombre: str) -> bool:
    if not _volumen_existe(nombre):
        return False
    r = subprocess.run(["docker", "run", "--rm", "-v", f"{nombre}:/datos:ro", "alpine", "ls", "-A", "/datos"],
                       capture_output=True, text=True)
    return r.returncode != 0 or bool((r.stdout or "").strip())   # si no se puede mirar, se supone que hay datos


def _exigir_env_si_hay_datos() -> None:
    """PENDIENTE 164: sin .env pero con una base de antes, un .env nuevo trae otras claves: la base rechaza la
    contraseña y lo cifrado no se puede leer. Se para y se explica, salvo que se pida a propósito."""
    if os.environ.get("CONTECFLOW_ENV_NUEVO") == "1" or not _volumen_con_datos("contecflow_postgres_data"):
        return
    fallo("No hay .env, pero ya existe una base de datos de Contecflow (volumen contecflow_postgres_data). Un .env nuevo "
          "llevaría otras claves y lo cifrado con las antiguas no se podría leer.")
    fallo("Recupera el .env de esa instalación (tu copia o, si siguen creados, los contenedores: "
          "`docker inspect contecflow-api`) y repite.")
    fallo("Si no te importa perder lo cifrado, repite con la variable de entorno CONTECFLOW_ENV_NUEVO=1.")
    raise SystemExit(1)


def asegurar_env() -> Env:
    nuevo = not ENV.exists()
    env = Env(ENV)
    if nuevo:
        _exigir_env_si_hay_datos()
        info("No hay .env: se crea uno mínimo con secretos aleatorios.")
        env.poner("ENVIRONMENT", "development")
    # 23-12-2026 (PENDIENTE 160): también con un .env que ya existe pero no los trae (preparado a mano o por un
    # instalador con solo unos ajustes): antes no se completaban y `migrate` caía con «SECRET_KEY Field required».
    # Solo los que FALTAN; nunca se cambia uno que ya está. ENVIRONMENT no: sin él la app se trata como producción.
    faltaban = []
    for clave, valor in (("SECRET_KEY", lambda: secrets.token_hex(32)),
                         ("CLIENT_PORTAL_SECRET", lambda: secrets.token_hex(32)),
                         ("SUPERADMIN_EMAIL", lambda: "admin@company.com"),
                         ("SUPERADMIN_PASSWORD", _contrasena), ("DEFAULT_USER_PASSWORD", _contrasena),
                         # Motor analítico (D8): clave de firma de recibos, una por despliegue.
                         ("ANALITICA_CLAVE_FIRMA", lambda: base64.b64encode(os.urandom(32)).decode())):
        if not env.leer(clave):
            env.poner(clave, valor())
            faltaban.append(clave)
    if faltaban and not nuevo:
        info("Completado en .env lo que faltaba: " + ", ".join(faltaban))

    # PENDIENTE 21 (06-12-2026): llavero propio de la cadena de auditoría (con la clave de hasta ahora detrás).
    import llavero_de_auditoria
    if llavero_de_auditoria.asegurar(env.leer, env.poner):
        info("AUDIT_CHAIN_KEYS generado en .env (llavero de la cadena de auditoría; conserva la clave anterior)")

    # PENDIENTE 140: llavero del cifrado de campos, independiente de SECRET_KEY; solo si falta. Lo cifrado antes
    # (con la clave derivada de SECRET_KEY) se sigue leyendo; `scripts/recifrar_campos.py --aplicar` lo pasa al llavero.
    if not env.leer("FIELD_ENCRYPTION_KEYS"):
        env.poner("FIELD_ENCRYPTION_KEYS", base64.b64encode(os.urandom(32)).decode())
        info("FIELD_ENCRYPTION_KEYS generado en .env (llavero del cifrado de campos)")

    # PENDIENTE 54: clave maestra del KMS «local»; solo si falta (nunca se cambia una existente).
    if not env.leer("KMS_LOCAL_MASTER_KEY"):
        env.poner("KMS_LOCAL_MASTER_KEY", base64.b64encode(os.urandom(32)).decode())
        info("KMS_LOCAL_MASTER_KEY generado en .env (clave maestra del KMS local)")

    for clave in ("POSTGRES_USER", "POSTGRES_DB", "MINIO_ROOT_USER"):
        if not env.leer(clave):
            env.poner(clave, "contecflow")
            aviso(f"{clave} no estaba definida; se fijó 'contecflow' en .env")

    # Igual que setup.sh: con el volumen ya inicializado, un secreto nuevo no
    # coincidiría con el que se usó al crearlo.
    for clave, volumen in (("POSTGRES_PASSWORD", "contecflow_postgres_data"),
                           ("MINIO_ROOT_PASSWORD", "contecflow_s3_data")):
        if not env.leer(clave):
            if _volumen_existe(volumen):
                env.poner(clave, "contecflow_dev")
                aviso(f"{clave} faltaba con el volumen {volumen} ya creado; se aplicó el valor local histórico")
            else:
                env.poner(clave, _secreto())
                aviso(f"{clave} no estaba definida; se generó y se guardó en .env")

    # Auditoría 22-11-2026 (A1): la API, el worker y el beat conectan con un rol
    # sin superusuario ni BYPASSRLS (RLS armado), igual que setup.sh; el
    # servicio `migrate` lo crea o actualiza con el dueño (`python -m app.db.rls`).
    # El compose ya no cae al superusuario si faltan.
    if not env.leer("APP_DB_USER"):
        env.poner("APP_DB_USER", "contecflow_app")
    if not env.leer("APP_DB_PASSWORD"):
        env.poner("APP_DB_PASSWORD", _secreto())
        aviso("APP_DB_PASSWORD no estaba definida; se generó y se guardó en .env (rol de aplicación, RLS)")

    # Auditoría 22-11-2026 (M5): Redis con contraseña (requirepass en el compose;
    # la app la inyecta en REDIS_URL). No depende de ningún volumen.
    # PENDIENTE 130: rol del exportador de PostgreSQL (pg_monitor, con topes), en vez del superusuario.
    if not env.leer("MONITOR_DB_USER"):
        env.poner("MONITOR_DB_USER", "contecflow_monitor")
    if not env.leer("MONITOR_DB_PASSWORD"):
        env.poner("MONITOR_DB_PASSWORD", _secreto())
        aviso("MONITOR_DB_PASSWORD no estaba definida; se generó y se guardó en .env (exportador de métricas)")
    if not env.leer("REDIS_PASSWORD"):
        env.poner("REDIS_PASSWORD", _secreto())
        aviso("REDIS_PASSWORD no estaba definida; se generó y se guardó en .env (Redis con contraseña)")

    if not env.leer("ENVIRONMENT"):
        env.poner("ENVIRONMENT", "development")
    if not env.leer("METRICS_AUTH_TOKEN"):
        env.poner("METRICS_AUTH_TOKEN", _secreto(32))
        aviso("METRICS_AUTH_TOKEN no estaba definido; se generó y se guardó en .env (Prometheus lo usa)")
    if not env.leer("GRAFANA_ADMIN_USER"):
        env.poner("GRAFANA_ADMIN_USER", "admin")
    if not env.leer("GRAFANA_ADMIN_PASSWORD") or env.leer("GRAFANA_ADMIN_PASSWORD") == "admin":
        env.poner("GRAFANA_ADMIN_PASSWORD", _contrasena())
        aviso("GRAFANA_ADMIN_PASSWORD no estaba definida; se generó y se guardó en .env")

    # La web en Docker sale por WEB_PORT: su origen tiene que estar en
    # ALLOWED_ORIGINS o el middleware CSRF rechaza el login (403).
    host, puerto = _puerto(env.leer("WEB_PORT"), "127.0.0.1:8080")
    origenes_web = [f"http://{host}:{puerto}"] + ([f"http://127.0.0.1:{puerto}"] if host == "localhost" else [])
    crudo = env.leer("ALLOWED_ORIGINS")
    try:
        actuales = json.loads(crudo) if crudo else []
        if not isinstance(actuales, list):
            raise ValueError
    except ValueError:
        actuales = [o.strip() for o in crudo.split(",") if o.strip()]
    faltan = [o for o in origenes_web if o not in actuales]
    if faltan:
        env.poner("ALLOWED_ORIGINS", json.dumps(actuales + faltan, separators=(",", ":")))
        info("ALLOWED_ORIGINS: añadido " + ", ".join(faltan))
    # 02-12-2026: dirección pública del stack (web y API salen las dos por nginx en WEB_PORT). El compose la
    # pasa como FRONTEND_URL y BACKEND_URL; sin ella la app daba los puertos del modo dev (5173/8000) en la
    # URL del MCP, enlaces de correo y retornos de SSO. En producción, la de verdad (https://…).
    if not env.leer("PUBLIC_URL"):
        env.poner("PUBLIC_URL", origenes_web[0])
        info(f"PUBLIC_URL: {origenes_web[0]} (cámbiala por la dirección real en producción)")
    return env


# ── Arranque ──────────────────────────────────────────────────────────────────

def _estado_contenedor(nombre: str) -> tuple:
    r = subprocess.run(["docker", "inspect", "-f",
                        "{{.State.Status}}|{{.State.ExitCode}}|{{if .State.Health}}{{.State.Health.Status}}{{end}}",
                        nombre], capture_output=True, text=True)
    if r.returncode != 0:
        return ("ausente", "", "")
    partes = (r.stdout.strip().split("|") + ["", "", ""])[:3]
    return tuple(partes)


def esperar_sano(nombre: str, segundos: int) -> bool:
    limite = time.time() + segundos
    while time.time() < limite:
        estado, _, salud = _estado_contenedor(nombre)
        if salud == "healthy" or (estado == "running" and salud == ""):
            return True
        if estado in ("exited", "dead"):
            return False
        time.sleep(3)
    return False


def _migraciones_ok() -> bool:
    estado, codigo, _ = _estado_contenedor("contecflow-migrate")
    return estado == "exited" and codigo == "0"


def _sincronizar_grafana(env: Env) -> None:
    """Grafana solo aplica GF_SECURITY_ADMIN_PASSWORD al crear su base: si el
    volumen ya existía, se alinea la contraseña con la del .env."""
    if not esperar_sano("contecflow-grafana", 120):
        aviso("Grafana no está sana todavía: docker compose logs grafana")
        return
    r = compose("exec", "-T", "grafana", "grafana", "cli", "admin", "reset-admin-password",
                env.leer("GRAFANA_ADMIN_PASSWORD"), capturar=True)
    if r.returncode != 0:
        aviso("No se pudo alinear la contraseña de Grafana con el .env (la del primer arranque sigue valiendo).")


def _sembrar(modo: str) -> None:
    # 15-12-2026: con el worker y el beat en marcha, sus tareas (p. ej. los plazos OLA de los tickets) escribían en
    # la base a la vez que la siembra y se bloqueaban mutuamente con la cadena de auditoría (deadlock en
    # historia.p65_ml). Se paran mientras se siembra y se arrancan SIEMPRE al terminar, también si falla.
    trabajadores = [s for s in SERVICIOS_QUE_ESCRIBEN if s != "api"]
    info("Parando los workers y beat mientras se siembra...")
    compose(*PERFILES, "stop", *trabajadores, capturar=True)
    try:
        if modo == "demo":
            info("Cargando datos demo en la base del contenedor...")
            r = compose("exec", "-T", "api", "python", "-m", "app.db.seed")
        else:
            info("Dejando la base con solo el administrador...")
            r = compose("exec", "-T", "api", "python", "scripts/reset_to_admin_only.py")
    finally:
        compose(*PERFILES, "start", *trabajadores, capturar=True)
    if r.returncode != 0:
        fallo(f"El sembrado ({modo}) ha fallado: revisa el mensaje de arriba.")
        raise SystemExit(1)
    ok(f"Datos {modo} cargados")
    # PENDIENTE 79 (13-12-2026): el resumen mensual de imputaciones de lo recién sembrado. No es fatal: el beat
    # lo rehace y, sin él, el panel suma en vivo.
    r = compose("exec", "-T", "api", "python", "-m", "app.services.resumen_de_imputaciones", "actualizar")
    if r.returncode != 0:
        aviso("El resumen de imputaciones no se ha rehecho; lo hará el worker (resumen_imputaciones_actualizar).")


def _hay_usuarios() -> bool:
    r = compose("exec", "-T", "api", "python", "-c",
                "from app.db.session import SessionLocal, declarar_sistema\n"
                "from app.models.user import User\n"
                "db=declarar_sistema(SessionLocal(), 'setup: comprobar usuarios')\n"

                "print(db.query(User).filter(User.hashed_password.isnot(None)).count())\n"
                "db.close()", capturar=True)
    try:
        return int((r.stdout or "0").strip().splitlines()[-1]) > 0
    except (ValueError, IndexError):
        return True  # si no se sabe, no se asusta a nadie


def orden(nombre: str) -> str:
    """Cómo se escribe una orden del lanzador en este sistema."""
    return f"setup.bat {nombre}" if sys.platform == "win32" else f"./setup.sh {nombre}"


def urls(env: Env) -> None:
    web = _puerto(env.leer("WEB_PORT"), "127.0.0.1:8080")
    graf = _puerto(env.leer("GRAFANA_PORT"), "127.0.0.1:3001")
    prom = _puerto(env.leer("PROMETHEUS_PORT"), "127.0.0.1:9090")
    alm = _puerto(env.leer("ALERTMANAGER_PORT"), "127.0.0.1:9093")
    print("")
    print("============================================")
    print("  Contecflow en Docker")
    print("============================================")
    print(f"  App:           http://{web[0]}:{web[1]}")
    print(f"  Entrar:        {env.leer('SUPERADMIN_EMAIL') or 'admin'}   (contraseña: SUPERADMIN_PASSWORD en .env)")
    print(f"  API (docs):    http://{web[0]}:{web[1]}/api/v1/docs")
    print(f"  Grafana:       http://{graf[0]}:{graf[1]}   (usuario: {env.leer('GRAFANA_ADMIN_USER') or 'admin'};"
          " contraseña: GRAFANA_ADMIN_PASSWORD en .env)")
    print(f"  Prometheus:    http://{prom[0]}:{prom[1]}")
    print(f"  Alertmanager:  http://{alm[0]}:{alm[1]}")
    print("")
    print("  Logs:  docker compose logs -f api worker beat")
    print(f"  Parar: {orden('stop')}   (conserva los datos)")
    print("")


def _psql(env: "Env", sql: str):
    """Ejecuta SQL dentro del contenedor de la base con el usuario propietario."""
    usuario = env.leer("POSTGRES_USER") or "postgres"
    base = env.leer("POSTGRES_DB") or usuario
    return subprocess.run(["docker", "exec", "contecflow-postgres", "psql", "-v", "ON_ERROR_STOP=1", "-tA",
                           "-U", usuario, "-d", base, "-c", sql], capture_output=True, text=True)


def preparar_base(env: "Env") -> None:
    """Deja la base lista ANTES de migrar, sin borrar nunca datos (30-11-2026).

    - Intercalación: al pasar de la imagen `postgres:16-alpine` (musl) a `pgvector/pgvector:pg16`
      (glibc) las reglas de ordenación de texto cambian y los índices de texto quedan desordenados.
      Se compara la versión guardada (`datcollversion`) con la real; si no casan, `REINDEX DATABASE`
      y `REFRESH COLLATION VERSION`. Idempotente: con versiones iguales no hace nada.
    - pgvector: `CREATE EXTENSION IF NOT EXISTS vector` si la imagen la trae (si no, el índice de
      documentos busca por texto completo y la instalación sigue).
    """
    info("Preparando la base de datos (intercalación y pgvector)...")
    r = compose("up", "-d", "postgres", capturar=True)
    if r.returncode != 0:
        # 09-12-2026 (PENDIENTE 48): si `compose up` falla (p. ej. la descarga de la imagen da
        # 429 Too Many Requests en Docker Hub) el contenedor ni existe y su log sale vacío: se
        # enseña el error real de compose y la salida para el límite de descargas.
        fallo("La base de datos no arranca: " + _ultimas_lineas(r.stderr or r.stdout))
        if "429" in (r.stderr or "") or "toomanyrequests" in (r.stderr or "").lower():
            aviso("Docker Hub limita las descargas anónimas: inicia sesión (`docker login`) o configura "
                  "un espejo en el daemon (registry-mirrors) y vuelve a lanzar el setup (DESPLIEGUE §G).")
        raise SystemExit(1)
    if not esperar_sano("contecflow-postgres", 180):
        fallo("La base de datos no arranca. Últimas líneas de su log:")
        compose("logs", "--tail", "40", "postgres")
        raise SystemExit(1)
    base = env.leer("POSTGRES_DB") or (env.leer("POSTGRES_USER") or "postgres")
    q = _psql(env, "SELECT coalesce(datcollversion,''), coalesce(pg_database_collation_actual_version(oid),''), "
                   "coalesce(shobj_description(oid, 'pg_database'),'') FROM pg_database WHERE datname = current_database()")
    if q.returncode == 0 and q.stdout.count("|") >= 2:
        guardada, real, comentario = q.stdout.strip().split("|", 2)
        # Alpine (musl) no guarda versión (`datcollversion` NULL) y PostgreSQL no deja «refrescar» desde
        # NULL; la versión ya reindexada se anota en el comentario de la base (`contecflow:intercalacion=`).
        anotada = ""
        for trozo in comentario.split(";"):
            if trozo.strip().startswith("contecflow:intercalacion="):
                anotada = trozo.strip().split("=", 1)[1]
        hecha = guardada or anotada
        if real and hecha != real:
            aviso(f"La intercalación de la base ha cambiado ({hecha or 'sin versión'} -> {real}): reindexando (puede tardar)...")
            r1 = _psql(env, f'REINDEX DATABASE "{base}"')
            if r1.returncode != 0:
                fallo("No se pudo reindexar la base: " + r1.stderr.strip()[:300])
                raise SystemExit(1)
            if guardada:
                _psql(env, f'ALTER DATABASE "{base}" REFRESH COLLATION VERSION')
            otras = [t.strip() for t in comentario.split(";") if t.strip() and not t.strip().startswith("contecflow:intercalacion=")]
            nuevo_comentario = "; ".join(otras + [f"contecflow:intercalacion={real}"]).replace("'", "''")
            _psql(env, f"COMMENT ON DATABASE \"{base}\" IS '{nuevo_comentario}'")
            ok("Base reindexada y versión de intercalación anotada")
        else:
            ok("Intercalación de la base al día")
    else:
        aviso("No se pudo comprobar la intercalación de la base: " + (q.stderr or "").strip()[:200])
    v = _psql(env, "SELECT 1 FROM pg_available_extensions WHERE name = 'vector'")
    if v.returncode == 0 and v.stdout.strip() == "1":
        a = _psql(env, "CREATE EXTENSION IF NOT EXISTS vector")
        if a.returncode == 0:
            ok("pgvector activo (búsqueda por significado en el índice de documentos)")
        else:
            aviso("pgvector disponible pero no se pudo activar: " + a.stderr.strip()[:200])
    else:
        aviso("La imagen de la base no trae pgvector: el índice de documentos buscará por texto completo")
    # 14-12-2026 (PENDIENTE 13): la migración 265 crea `pg_stat_statements` una sola vez y, si falla, solo
    # deja un NOTICE. Al verificar la pila se encontró una base CON la librería precargada y SIN la extensión:
    # el exportador no daba `pg_stat_statements_*`, los paneles de Grafana salían vacíos y `make
    # consultas-lentas` no funcionaba, sin que nada lo dijera. Como pgvector, se asegura en cada arranque.
    e = _psql(env, "CREATE EXTENSION IF NOT EXISTS pg_stat_statements")
    if e.returncode == 0:
        ok("pg_stat_statements activo (consultas lentas y paneles de rendimiento)")
    else:
        aviso("pg_stat_statements no se pudo activar (sin consultas lentas en Grafana): " + e.stderr.strip()[:200])


def _entra_en_la_base() -> bool:
    """¿Vale por la red la contraseña del .env? (dentro del contenedor, en local, entra cualquiera)."""
    return subprocess.run(
        ["docker", "exec", "contecflow-postgres", "sh", "-c",
         'PGPASSWORD="$POSTGRES_PASSWORD" psql -h "$(hostname -i | cut -d" " -f1)" -U "$POSTGRES_USER" -d postgres '
         '-tAc "select 1"'], capture_output=True, text=True).returncode == 0


def alinear_contrasena_de_la_base(env: "Env") -> None:
    """PENDIENTE 164: el volumen conserva la contraseña con la que se creó y el compose no la cambia. Con otra en el
    .env, `migrate` fallaba («password authentication failed»), en modo demo con la base ya vaciada. Manda la del .env."""
    if _entra_en_la_base():
        return
    usuario, clave = env.leer("POSTGRES_USER"), env.leer("POSTGRES_PASSWORD")
    aviso("La base no acepta la contraseña del .env (se creó con otra): se le pone la del .env...")
    sql = 'ALTER ROLE "{}" PASSWORD \'{}\';'.format(usuario.replace('"', '""'), clave.replace("'", "''"))
    # Por la entrada estándar: en los argumentos, la contraseña se vería en la lista de procesos.
    subprocess.run(["docker", "exec", "-i", "contecflow-postgres", "psql", "-v", "ON_ERROR_STOP=1", "-q", "-U", usuario,
                    "-d", "postgres"], input=sql, capture_output=True, text=True)
    if not _entra_en_la_base():
        fallo("No se ha podido alinear la contraseña de PostgreSQL con la del .env. No se ha borrado nada.")
        raise SystemExit(1)
    ok("Contraseña de la base alineada con el .env")


CERTIFICADOS_DEL_EQUIPO = RAIZ / "deploy" / "ca" / "equipo.pem"


def _pem(der: bytes) -> str:
    cuerpo = base64.encodebytes(der).decode("ascii").replace("\n", "")
    lineas = [cuerpo[i:i + 64] for i in range(0, len(cuerpo), 64)]
    return "-----BEGIN CERTIFICATE-----\n" + "\n".join(lineas) + "\n-----END CERTIFICATE-----\n"


def exportar_certificados_del_equipo() -> int:
    """30-11-2026: detrás de un proxy corporativo que inspecciona TLS, `npm ci` y `pip install`
    dentro del build fallan con SELF_SIGNED_CERT_IN_CHAIN: el contenedor no confía en la CA de la
    empresa, que el equipo sí tiene. Se exportan las raíces en las que confía ESTE equipo a
    deploy/ca/equipo.pem (fuera de git) y el compose las pasa a los builds como secreto de build
    (no quedan en la imagen). Windows: almacenes ROOT y CA del sistema; resto: el paquete de CAs
    del sistema. Siempre deja el fichero (vacío si no hay nada): el compose lo exige."""
    CERTIFICADOS_DEL_EQUIPO.parent.mkdir(parents=True, exist_ok=True)
    vistos, pems = set(), []
    if sys.platform == "win32":
        import ssl
        for almacen in ("ROOT", "CA"):
            try:
                certs = ssl.enum_certificates(almacen)
            except OSError:
                continue
            for der, codificacion, uso in certs:
                if codificacion != "x509_asn" or der in vistos:
                    continue
                if uso is not True and "1.3.6.1.5.5.7.3.1" not in uso:   # solo los válidos para servidor TLS
                    continue
                vistos.add(der)
                pems.append(_pem(der))
        texto = "".join(pems)
    else:
        import ssl
        candidatos = [ssl.get_default_verify_paths().cafile, "/etc/ssl/certs/ca-certificates.crt",
                      "/etc/pki/tls/certs/ca-bundle.crt", "/etc/ssl/cert.pem"]
        texto = ""
        for c in candidatos:
            if c and Path(c).is_file():
                texto = Path(c).read_text(encoding="utf-8", errors="ignore")
                break
        pems = [None] * texto.count("BEGIN CERTIFICATE")
    if not CERTIFICADOS_DEL_EQUIPO.exists() or CERTIFICADOS_DEL_EQUIPO.read_text(encoding="utf-8", errors="ignore") != texto:
        CERTIFICADOS_DEL_EQUIPO.write_text(texto, encoding="utf-8", newline="\n")
    return len(pems)


# ── Controles previos (02-12-2026) ───────────────────────────────────────────

MIN_RAM_GB, AVISO_RAM_GB = 4, 6
MIN_DISCO_GB, AVISO_DISCO_GB = 10, 20


#: Paquetes de la distribución con Docker Engine y Compose v2, por gestor (los de Debian no traen Compose v2).
PAQUETES_DE_DOCKER = {
    "apt-get": (["apt-get", "update"], ["apt-get", "install", "-y", "docker.io", "docker-compose-v2"]),
    "dnf": (["dnf", "install", "-y", "moby-engine", "docker-compose"],),
    "pacman": (["pacman", "-Sy", "--noconfirm", "docker", "docker-compose"],),
    "zypper": (["zypper", "--non-interactive", "install", "docker", "docker-compose"],),
    "apk": (["apk", "add", "--no-cache", "docker", "docker-cli-compose"],),
}


def _instalar_docker_en_linux() -> bool:
    """Con el gestor de paquetes del sistema y sudo (como winget en Windows). False si no se puede."""
    gestor = next((g for g in PAQUETES_DE_DOCKER if shutil.which(g)), None)
    sudo = [] if os.geteuid() == 0 else ["sudo"]
    if not gestor or (sudo and not shutil.which("sudo")):
        return False
    info(f"Docker no está instalado. Instalándolo con {gestor} (pedirá tu contraseña)...")
    for orden in PAQUETES_DE_DOCKER[gestor]:
        if subprocess.run([*sudo, *orden]).returncode != 0:
            return False
    if shutil.which("systemctl"):
        subprocess.run([*sudo, "systemctl", "enable", "--now", "docker"], capture_output=True)
    if sudo:
        subprocess.run([*sudo, "usermod", "-aG", "docker", _usuario()], capture_output=True)
    return bool(shutil.which("docker"))


def _instalar_docker() -> None:
    """Docker no está: se instala (winget, Homebrew o el gestor de la distribución); si no se puede, se explica."""
    sistema = platform.system()
    if sistema == "Windows" and shutil.which("winget"):
        info("Docker Desktop no está instalado. Instalándolo con winget (Windows pedirá permisos)...")
        r = subprocess.run(["winget", "install", "-e", "--id", "Docker.DockerDesktop",
                            "--accept-package-agreements", "--accept-source-agreements"])
        if r.returncode == 0:
            ok("Docker Desktop instalado. Cierra la sesión de Windows (o reinicia), abre Docker Desktop "
               "una vez para aceptar sus condiciones y repite este comando.")
        else:
            fallo("winget no pudo instalar Docker Desktop: "
                  "https://docs.docker.com/desktop/setup/install/windows-install/")
    elif sistema == "Darwin" and shutil.which("brew"):
        info("Docker Desktop no está instalado. Instalándolo con Homebrew (macOS puede pedir tu contraseña)...")
        if subprocess.run(["brew", "install", "--cask", "docker"]).returncode == 0:
            ok("Docker Desktop instalado. Ábrelo una vez para aceptar sus condiciones y repite este comando.")
        else:
            fallo("Homebrew no pudo instalar Docker Desktop: "
                  "https://docs.docker.com/desktop/setup/install/mac-install/")
    elif sistema == "Darwin":
        fallo("Instala Docker Desktop: https://docs.docker.com/desktop/setup/install/mac-install/ "
              "(o Homebrew, https://brew.sh, y repite: este comando lo instalará).")
    elif sistema == "Linux" and _instalar_docker_en_linux():
        ok("Docker instalado.")
        return   # sigue: asegurar_docker activa el grupo docker en esta misma orden
    else:
        fallo("Instala Docker Engine y el plugin compose: https://docs.docker.com/engine/install/ "
              "(y añade tu usuario al grupo docker).")
    raise SystemExit(1)


def _wsl_listo() -> bool:
    if platform.system() != "Windows":
        return True
    try:
        return subprocess.run(["wsl", "--status"], capture_output=True, timeout=30).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def _version_compose() -> tuple:
    r = subprocess.run(["docker", "compose", "version", "--short"], capture_output=True, text=True)
    if r.returncode != 0:
        return ()
    try:
        return tuple(int(x) for x in r.stdout.strip().lstrip("v").split("-")[0].split(".")[:2])
    except ValueError:
        return ()


def _puertos_del_stack(env: "Env") -> list:
    """(nombre, variable, puerto) de lo que publica el stack en el equipo."""
    lista = [("web", "WEB_PORT", "127.0.0.1:8080"), ("Grafana", "GRAFANA_PORT", "127.0.0.1:3001"),
             ("Prometheus", "PROMETHEUS_PORT", "127.0.0.1:9090"),
             ("Alertmanager", "ALERTMANAGER_PORT", "127.0.0.1:9093"),
             ("PostgreSQL", "POSTGRES_PORT", "127.0.0.1:" + (os.environ.get("CF_POSTGRES_PORT") or "5434")),
             ("Redis", "REDIS_PORT", "127.0.0.1:" + (os.environ.get("CF_REDIS_PORT") or "6381"))]
    return [(n, v, _puerto(os.environ.get(v) or env.leer(v), d)[1]) for n, v, d in lista]


def _puerto_ocupado(puerto: str) -> bool:
    import socket
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(1)
        return s.connect_ex(("127.0.0.1", int(puerto))) == 0


def _puertos_propios() -> set:
    r = subprocess.run(["docker", "ps", "--filter", "name=contecflow-", "--format", "{{.Ports}}"],
                       capture_output=True, text=True)
    propios = set()
    for linea in (r.stdout or "").splitlines():
        for trozo in linea.split(","):
            if "->" in trozo:
                propios.add(trozo.split("->")[0].rsplit(":", 1)[-1].strip())
    return propios


def comprobar() -> None:
    """Todo lo que el stack necesita del equipo; para con un mensaje claro si algo falta."""
    info("Controles previos del equipo...")
    if not shutil.which("docker"):
        _instalar_docker()
    if not _wsl_listo():
        fallo("WSL2 no está disponible y Docker Desktop lo necesita. En una consola de administrador: "
              "`wsl --install`, reinicia y repite.")
        raise SystemExit(1)
    asegurar_docker()
    version = _version_compose()
    if not version:
        fallo("Hace falta Docker Compose v2 (`docker compose`); `docker-compose` v1 ya no está soportado. "
              "Actualiza Docker Desktop o el plugin compose.")
        raise SystemExit(1)
    if version < (2, 20):
        aviso(f"Docker Compose {'.'.join(map(str, version))}: se recomienda 2.20 o superior (actualiza Docker).")
    r = subprocess.run(["docker", "info", "--format", "{{.MemTotal}}"], capture_output=True, text=True)
    try:
        ram = int(r.stdout.strip()) / 1024 ** 3
    except ValueError:
        ram = 0
    if ram and ram < MIN_RAM_GB:
        fallo(f"Docker solo tiene {ram:.1f} GB de memoria; el stack necesita al menos {MIN_RAM_GB} GB "
              "(Docker Desktop → Settings → Resources, o .wslconfig en Windows).")
        raise SystemExit(1)
    if ram and ram < AVISO_RAM_GB:
        aviso(f"Docker tiene {ram:.1f} GB de memoria; con menos de {AVISO_RAM_GB} GB el stack irá justo.")
    libre = shutil.disk_usage(RAIZ).free / 1024 ** 3
    if libre < MIN_DISCO_GB:
        fallo(f"Solo quedan {libre:.1f} GB libres en el disco; hacen falta al menos {MIN_DISCO_GB} GB "
              "(imágenes, base y copias). Libera espacio (p. ej. `docker system prune`).")
        raise SystemExit(1)
    if libre < AVISO_DISCO_GB:
        aviso(f"Quedan {libre:.1f} GB libres en el disco; se recomiendan {AVISO_DISCO_GB} GB.")
    if ENV.exists():
        propios = _puertos_propios()
        ocupados = [(n, v, p) for n, v, p in _puertos_del_stack(Env(ENV))
                    if p not in propios and _puerto_ocupado(p)]
        if ocupados:
            for n, v, p in ocupados:
                fallo(f"El puerto {p} ({n}) lo usa otro programa. Ciérralo o cambia {v} en el .env.")
            raise SystemExit(1)
    puerto_dev = os.environ.get("BACKEND_PORT") or "8000"
    if _puerto_ocupado(puerto_dev):
        aviso(f"Hay algo escuchando en {puerto_dev} (¿el modo dev?). Páralo con `setup dev stop`: dos "
              "planificadores sobre la misma base duplican las tareas programadas.")
    if not shutil.which("git"):
        aviso("git no está instalado: `setup update` no podrá traer el código nuevo.")
    ok(f"Equipo listo (Compose {'.'.join(map(str, version))}, Docker {ram:.1f} GB, disco libre {libre:.0f} GB)")


def _traer_codigo() -> None:
    if not (RAIZ / ".git").exists() or not shutil.which("git"):
        aviso("No es un repositorio git (o falta git): se actualiza con el código que hay.")
        return
    cambios = subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"], cwd=RAIZ,
                             capture_output=True, text=True).stdout.strip()
    if cambios:
        aviso("Hay cambios locales sin confirmar: no se trae código nuevo (se reconstruye con el actual).")
        return
    info("Trayendo el código nuevo (git pull --ff-only)...")
    if subprocess.run(["git", "pull", "--ff-only"], cwd=RAIZ).returncode != 0:
        aviso("git pull no se ha podido hacer (¿sin red o ramas divergentes?): se sigue con el código actual.")
    else:
        ok("Código al día")


def _base_con_esquema(env: "Env") -> bool:
    r = compose("exec", "-T", "postgres", "psql", "-U", env.leer("POSTGRES_USER"), "-d", env.leer("POSTGRES_DB"),
                "-tAc", "select count(*) from alembic_version", capturar=True)
    return r.returncode == 0 and (r.stdout or "").strip() not in ("", "0")


def rehacer_base_desde_cero(env: "Env") -> None:
    """`setup demo`: la demo se carga siempre sobre una base NUEVA (13-12-2026, decisión del usuario).

    Antes sembraba encima de lo que hubiera. Ahora: copia de seguridad si la base tiene esquema (sin copia
    no se borra nada), se paran los servicios que la usan, se borra y se crea la base vacía, y `preparar_base`
    vuelve a activar pgvector. Las migraciones las aplica después el servicio `migrate` al levantar.
    """
    usuario = env.leer("POSTGRES_USER") or "postgres"
    base = env.leer("POSTGRES_DB") or usuario
    if _base_con_esquema(env):
        info("Modo demo: copia de seguridad de la base actual antes de rehacerla...")
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import copia_docker
        try:
            ruta = copia_docker.hacer_copia("-antes-de-demo")
        except copia_docker.ErrorDeCopia as e:
            fallo(f"No se ha podido hacer la copia previa ({e}); no se borra la base sin copia.")
            raise SystemExit(1)
        ok(f"Copia guardada: {ruta}")
    if _estado_contenedor("contecflow-api")[0] != "ausente":
        compose(*PERFILES, "stop", *SERVICIOS_DE_LA_APP, capturar=True)
    info("Modo demo: base de datos nueva desde cero...")
    for sql in (f"SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = '{base}' AND pid <> pg_backend_pid()",
                f'DROP DATABASE IF EXISTS "{base}"',
                f'CREATE DATABASE "{base}" OWNER "{usuario}"'):
        r = subprocess.run(["docker", "exec", "contecflow-postgres", "psql", "-v", "ON_ERROR_STOP=1", "-tA",
                            "-U", usuario, "-d", "postgres", "-c", sql], capture_output=True, text=True)
        if r.returncode != 0:
            fallo("No se ha podido rehacer la base: " + (r.stderr or r.stdout).strip()[:300])
            raise SystemExit(1)
    preparar_base(env)
    ok("Base nueva lista: se migra y se carga la demo")


def actualizar() -> None:
    comprobar()
    _traer_codigo()
    env = asegurar_env()
    asegurar_volumenes_persistentes()
    compose("up", "-d", "postgres", capturar=True)
    if esperar_sano("contecflow-postgres", 60) and _base_con_esquema(env):
        # 13-12-2026: se para lo que escribe antes de copiar; si no, lo guardado entre la copia y la migración
        # no estaría en la copia. `arrancar` lo vuelve a levantar.
        if _estado_contenedor("contecflow-api")[0] != "ausente":
            compose(*PERFILES, "stop", *SERVICIOS_QUE_ESCRIBEN, capturar=True)
        info("Copia de seguridad antes de actualizar...")
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import copia_docker
        try:
            copia_docker.hacer_copia("-antes-de-actualizar")
        except copia_docker.ErrorDeCopia as e:
            fallo(f"No se ha podido hacer la copia previa ({e}); no se actualiza sin copia.")
            compose(*PERFILES, "start", *SERVICIOS_QUE_ESCRIBEN, capturar=True)
            raise SystemExit(1)
    info("Descargando las versiones nuevas de las imágenes de terceros...")
    if compose(*PERFILES, "pull", "--ignore-buildable", "--quiet", capturar=True).returncode != 0:
        aviso("No se han podido descargar todas las imágenes (¿sin red?): se usan las que hay.")
    arrancar("", reconstruir=True, controles=False)
    ok("Actualización completada")


def _preguntar_modo() -> str:
    if not sys.stdin.isatty():
        info("Base sin usuarios y sin consola: se siembra en modo demo")
        return "demo"
    print("\nInicialización de datos\n  1) demo  - carga datos de demo\n  2) clean - base vacía salvo usuario admin")
    try:
        eleccion = input("Elige [1/2] (por defecto 1): ").strip()
    except EOFError:
        eleccion = ""
    return "clean" if eleccion == "2" else "demo"


def arrancar(modo: str = "", reconstruir: bool = False, controles: bool = True) -> None:
    if controles:
        comprobar()
    env = asegurar_env()
    asegurar_volumenes_persistentes()
    asegurar_carpeta_de_actualizaciones()
    preparar_base(env)
    alinear_contrasena_de_la_base(env)

    n = exportar_certificados_del_equipo()
    info(f"Certificados de confianza del equipo para construir las imágenes: {n}")
    info("Construyendo imágenes (la primera vez tarda varios minutos: API y frontend)...")
    # api, worker, beat y migrate comparten la imagen contecflow-api:local: se construye una vez
    # (con migrate) y no cuatro (cada exportación cuesta más de un minuto). Más la web.
    # 02-12-2026: con el stack en marcha, api (~3 GB) y worker (~1,6 GB) dejaban sin memoria al constructor
    # (Docker Desktop con 7,6 GB) y BuildKit moría con «rpc error ... EOF». Se paran antes (el `up` de abajo
    # los recrea igualmente) y las dos imágenes se construyen de una en una, no a la vez.
    en_marcha = _servicios_en_marcha()
    if en_marcha:
        info("Parando api, workers, beat y web para construir con memoria suficiente (se recrean ahora)...")
        compose(*PERFILES, "stop", *en_marcha, capturar=True)
    causa = construir_imagenes(actualizar_bases=reconstruir)
    if causa:
        fallo("No se han podido construir las imágenes. " + MENSAJES_DE_CONSTRUCCION[causa])
        if en_marcha:
            compose(*PERFILES, "start", *en_marcha, capturar=True)
            info("La base no se ha tocado y la aplicación anterior vuelve a estar en marcha.")
        raise SystemExit(1)
    # PENDIENTE 164: la base se rehace con las imágenes ya construidas. Antes se vaciaba primero, y un corte de red al
    # construir dejaba la instalación con la base vacía y sin migrar.
    if modo == "demo":
        rehacer_base_desde_cero(env)

    info("Levantando todo (infraestructura + app + observabilidad)...")
    r = compose(*PERFILES, "up", "-d")
    if r.returncode != 0:
        if _estado_contenedor("contecflow-migrate")[0] != "ausente" and not _migraciones_ok():
            fallo("Las migraciones (servicio migrate) han fallado; la API no arranca con un esquema a medias:")
            compose("logs", "--tail", "60", "migrate")
        else:
            fallo("docker compose up ha fallado; revisa el mensaje de arriba.")
        raise SystemExit(1)
    if _migraciones_ok():
        ok("Migraciones aplicadas (scripts/migrar.py + políticas RLS)")
    # nginx resuelve la API al arrancar: si `up` ha recreado la API, la web seguía apuntando a la dirección
    # vieja y daba 502 (02-12-2026). Reiniciarla siempre cuesta un segundo y lo evita.
    compose(*PERFILES, "restart", "web", capturar=True)

    info("Métricas de máquina y contenedores (node-exporter, cAdvisor)...")
    r = compose("--profile", "host-metrics", "up", "-d", "node-exporter", "cadvisor", capturar=True)
    if r.returncode != 0:
        aviso("node-exporter/cAdvisor no arrancaron (habitual en algunas versiones de Docker Desktop). "
              "El resto funciona; esos paneles quedan vacíos. docs/OBSERVABILIDAD.md §Docker Desktop.")

    info("Esperando a que la API esté sana (hasta 5 min)...")
    if not esperar_sano("contecflow-api", 300):
        fallo("La API no está sana. Últimas líneas de su log:")
        compose("logs", "--tail", "60", "api")
        raise SystemExit(1)
    ok("API sana")
    for nombre in ("contecflow-worker", "contecflow-beat", "contecflow-web", "contecflow-prometheus",
                   "contecflow-alertmanager"):
        if not esperar_sano(nombre, 90):
            aviso(f"{nombre} no está en marcha: docker compose logs {nombre.split('-', 1)[1]}")
    _sincronizar_grafana(env)

    if modo == "preguntar":
        modo = _preguntar_modo() if not _hay_usuarios() else ""
        if not modo:
            info("La base ya tiene usuarios: se conserva")
    if modo in ("demo", "clean"):
        _sembrar(modo)
    elif not _hay_usuarios():
        aviso(f"La base no tiene usuarios todavía. Siembra con:  {orden('demo')}   o   {orden('clean')}")
    urls(env)


def parar() -> None:
    asegurar_docker()
    info("Parando todos los contenedores de Contecflow (los datos se conservan en los volúmenes)...")
    r = compose(*TODOS_LOS_PERFILES, "down")
    if r.returncode != 0:
        raise SystemExit(r.returncode)
    ok("Docker detenido (datos conservados en volúmenes)")


def limpiar() -> int:
    """`setup docker-clean` (01-12-2026: antes cada lanzador lo hacía a su manera y con su lista de
    entornos). Para todos los perfiles y borra los volúmenes REGENERABLES (`down -v`). PostgreSQL y S3
    son volúmenes externos, protegidos de `down -v` a propósito: se conservan. Solo en desarrollo o
    pruebas (`ENTORNOS_SEGUROS`); sin ENVIRONMENT en el .env se trata como producción."""
    sys.path.insert(0, str(RAIZ))
    from app.core.entornos_admitidos import ENTORNOS_SEGUROS  # solo datos

    entorno = (Env(ENV).leer("ENVIRONMENT") or "production").strip().strip('"').strip("'").lower()
    if entorno not in ENTORNOS_SEGUROS:
        fallo(f"docker-clean borra los volúmenes y ENVIRONMENT={entorno}. Solo en desarrollo o pruebas.")
        return 2
    asegurar_docker()
    info("Parando Docker (todos los perfiles) y borrando los volúmenes regenerables...")
    r = compose(*TODOS_LOS_PERFILES, "down", "-v", "--remove-orphans")
    if r.returncode != 0:
        return r.returncode
    ok("Docker detenido; borrados Redis, Prometheus, Alertmanager y Grafana.")
    aviso("Se CONSERVAN los datos de PostgreSQL y S3 (volúmenes externos "
          + " y ".join(VOLUMENES_PERSISTENTES) + ").")
    aviso("Para borrarlos de verdad: docker volume rm " + " ".join(VOLUMENES_PERSISTENTES))
    return 0


def estado() -> None:
    asegurar_docker()
    compose(*TODOS_LOS_PERFILES, "ps")
    if ENV.exists():
        urls(Env(ENV))


def main(argv: list) -> int:
    orden = argv[1] if len(argv) > 1 else ""
    if orden == "arrancar":
        modo = (argv[2] if len(argv) > 2 else "").lower()
        modo = {"seed": "demo", "zero": "clean", "cero": "clean", "admin-only": "clean",
                "admin_only": "clean"}.get(modo, modo)
        if modo not in ("", "demo", "clean", "preguntar"):
            fallo(f"Modo de datos inválido: {modo} (usa demo|clean)")
            return 1
        arrancar(modo)
    elif orden == "comprobar":
        comprobar()
    elif orden == "actualizar":
        actualizar()
    elif orden == "reconstruir":
        # PENDIENTE 53: reinicio tras instalar una versión desde Configuración (app/services/actualizaciones/
        # ejecutor.py). Sin traer código ni copia (ya la hizo el ejecutor): reconstruye las imágenes con el código
        # instalado y levanta el stack (el servicio migrate aplica scripts/migrar.py antes que la API).
        arrancar("", reconstruir=True, controles=False)
    elif orden == "parar":
        parar()
    elif orden == "limpiar":
        return limpiar()
    elif orden == "estado":
        estado()
    else:
        print(__doc__)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
