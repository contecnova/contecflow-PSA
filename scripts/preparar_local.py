"""Modo local de setup.bat y setup.sh: la lógica que comparten (01-12-2026, cierre 3k).

Antes cada lanzador hacía estos pasos a su manera y no hacían lo mismo: setup.sh levantaba
PostgreSQL y Redis en Docker y setup.bat no; setup.bat escribía secretos de desarrollo fijos si
faltaban y setup.sh aleatorios; setup.sh rehacía siempre `contecflow.db` aunque la base del `.env`
fuera otra; cada uno llevaba su lista de valores de ENVIRONMENT. Aquí está una sola vez:

    python scripts/preparar_local.py env                    # crea o completa el .env
    python scripts/preparar_local.py infra                  # PostgreSQL y Redis en Docker, si procede
    python scripts/preparar_local.py base [--rehacer-vacia] # comprueba, migra y prepara la base
    python scripts/preparar_local.py aviso-docker           # al parar: ¿siguen contenedores en marcha?

Imprime sus mensajes con el mismo formato que `scripts/docker_stack.py` ([INFO], [OK], [WARN],
[ERROR]) y sale con 0 si todo va bien o 1 si el lanzador debe pararse.

`env`: si no hay `.env` (o está vacío) copia `.env.example`. Después, sin pisar nada válido, rellena
lo que falta o es un marcador (`CHANGE_ME…`): `SECRET_KEY` (también si mide menos de 32),
`CLIENT_PORTAL_SECRET`, `WEBHOOK_SECRET`, `SUPERADMIN_EMAIL`, `SUPERADMIN_PASSWORD` y
`DEFAULT_USER_PASSWORD` (también si son débiles), `ENVIRONMENT` (`development`),
`ANALITICA_CLAVE_FIRMA` y el origen de la web local en `ALLOWED_ORIGINS` (`FRONTEND_PORT`). Si
`ENVIRONMENT` no es un valor admitido (app/core/entornos_admitidos.py) se para: la API no arrancaría.

`infra` (modo `setup dev`): levanta `postgres` y `redis` del compose y pone `DATABASE_URL`/`REDIS_URL`
en ellos. 02-12-2026: SQLite ya no es una base de trabajo (incidente del pool agotado: en SQLite no hay
tiempo máximo de consulta ni se comporta como producción). Si el `.env` apunta a una SQLite, se pasa
al PostgreSQL de Docker con un aviso; el fichero SQLite se deja intacto (no se migran sus datos). Sin
Docker, se para con un mensaje claro: ya no se cae a SQLite en silencio. Un PostgreSQL propio en el
`.env` o un `DATABASE_URL` del entorno del proceso no se tocan. `CONTECFLOW_INFRA_DOCKER=0` solo vale
con un PostgreSQL propio.

`base`: SQLite → `PRAGMA quick_check` (si falla, quita `-wal`/`-shm` y repite); con
`--rehacer-vacia`, una SQLite sin usuarios se borra y se rehace. Después `scripts/migrar.py`,
`scripts/comprobar_esquema.py`, `scripts/rol_de_aplicacion.py` y `scripts/estado_pgvector.py`.
"""
from __future__ import annotations

import base64
import json
import os
import re
import secrets
import shutil
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
ENV = RAIZ / ".env"
EJEMPLO = RAIZ / ".env.example"
for _p in (str(RAIZ), str(RAIZ / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from app.core.entornos_admitidos import ALIAS_DE_ENTORNO, ENTORNOS_SEGUROS  # noqa: E402  (solo datos: sin dependencias)
from docker_stack import (  # noqa: E402  (biblioteca estándar)
    Env, _compose_base, _daemon_vivo, _volumen_existe, asegurar_volumenes_persistentes, aviso, fallo, info, ok,
)

DEBILES = {"password", "admin", "admin123", "123456", "contecflow2024!", "changeme"}
_MARCADORES = ("CHANGE_ME", "REPLACE_ME", "TODO", "PLACEHOLDER", "YOUR_")


def _marcador(valor: str) -> bool:
    return not valor or valor.upper().startswith(_MARCADORES)


def _leer_crudo(env: Env, clave: str) -> str:
    """Como `Env.leer` pero sin convertir los marcadores en vacío."""
    valor = ""
    for linea in env.texto.splitlines():
        if linea.startswith(clave + "="):
            valor = linea.split("=", 1)[1].strip()
    return valor


def _contrasena() -> str:
    return secrets.token_urlsafe(18) + "Aa1!"


# ── env ───────────────────────────────────────────────────────────────────────

def preparar_env() -> int:
    vacio = not ENV.exists() or not ENV.read_text(encoding="utf-8", errors="replace").strip()
    if vacio:
        if EJEMPLO.exists():
            # Se escribe en el fichero (no se sustituye): vale también si .env es un montaje.
            with open(EJEMPLO, encoding="utf-8", newline="") as f:
                plantilla = f.read()
            with open(ENV, "w", encoding="utf-8", newline="") as f:
                f.write(plantilla)
            info("Archivo .env creado desde .env.example. Edita ANTHROPIC_API_KEY para activar la IA completa.")
        else:
            ENV.write_text("", encoding="utf-8")
            info("Archivo .env creado (no hay .env.example).")
    env = Env(ENV)

    if _marcador(_leer_crudo(env, "DATABASE_URL")):
        env.poner("DATABASE_URL", "sqlite:///./contecflow.db")
    secreto = _leer_crudo(env, "SECRET_KEY")
    if len(secreto) < 32 or _marcador(secreto):
        env.poner("SECRET_KEY", secrets.token_hex(32))
        aviso("SECRET_KEY ausente o insegura en .env: generada una aleatoria")
    # PENDIENTE 21 (06-12-2026): llavero propio de la cadena de auditoría (con la clave de hasta ahora detrás).
    import llavero_de_auditoria
    if llavero_de_auditoria.asegurar(env.leer, env.poner):
        info("AUDIT_CHAIN_KEYS generado en .env (llavero de la cadena de auditoría; conserva la clave anterior)")
    # PENDIENTE 54 (09-12-2026): clave maestra del KMS «local» (docs/seguridad/cifrado_en_reposo.md). Solo si falta:
    # una que ya existe NUNCA se cambia (dejaría ilegible lo cifrado con las claves de las empresas).
    if _marcador(_leer_crudo(env, "KMS_LOCAL_MASTER_KEY")):
        env.poner("KMS_LOCAL_MASTER_KEY", base64.b64encode(os.urandom(32)).decode())
        info("KMS_LOCAL_MASTER_KEY generado en .env (clave maestra del KMS local; guárdala con las copias)")
    for clave in ("CLIENT_PORTAL_SECRET", "WEBHOOK_SECRET"):
        if _marcador(_leer_crudo(env, clave)):
            env.poner(clave, secrets.token_hex(32))
            info(f"{clave} generado en .env")
    if _marcador(_leer_crudo(env, "SUPERADMIN_EMAIL")):
        env.poner("SUPERADMIN_EMAIL", "admin@company.com")
    if not _leer_crudo(env, "ENVIRONMENT"):
        env.poner("ENVIRONMENT", "development")
        info("ENVIRONMENT no estaba en .env: se fija development")
    # Contraseñas iniciales (01-12-2026, decisión del usuario): si FALTAN (o son un marcador) se
    # generan. Una que ya existe NUNCA se cambia en desarrollo o pruebas aunque sea débil (son las
    # credenciales de demo de quien instala): solo se avisa. Fuera de desarrollo/pruebas una débil se
    # sustituye por una aleatoria y se dice con claridad (la semilla y el resumen final la usan).
    entorno_seguro = _leer_crudo(env, "ENVIRONMENT").strip().strip('"').strip("'").lower() in ENTORNOS_SEGUROS
    for clave in ("SUPERADMIN_PASSWORD", "DEFAULT_USER_PASSWORD"):
        valor = _leer_crudo(env, clave)
        if _marcador(valor):
            env.poner(clave, _contrasena())
            info(f"{clave} no estaba en .env: generada una aleatoria (el resumen final la enseña)")
        elif valor.lower() in DEBILES:
            if entorno_seguro:
                aviso(f"{clave} del .env es débil: se conserva (desarrollo/pruebas). Cámbiala antes de producción.")
            else:
                env.poner(clave, _contrasena())
                aviso(f"{clave} del .env era débil y ENVIRONMENT no es de desarrollo ni pruebas: "
                      "SE HA SUSTITUIDO por una aleatoria en .env (cámbiala allí si quieres otra).")
    if not _leer_crudo(env, "ANALITICA_CLAVE_FIRMA"):
        env.poner("ANALITICA_CLAVE_FIRMA", base64.b64encode(os.urandom(32)).decode())
        aviso("ANALITICA_CLAVE_FIRMA generada en .env (firma los recibos del motor analítico): "
              "inclúyela en tus copias del .env")

    # El origen de la web local (Vite en FRONTEND_PORT) tiene que estar en ALLOWED_ORIGINS o el CSRF
    # rechaza el login; la API en BACKEND_PORT también (su /docs).
    origenes = [f"http://localhost:{os.environ.get('FRONTEND_PORT') or '3000'}",
                f"http://localhost:{os.environ.get('BACKEND_PORT') or '8000'}"]
    crudo = _leer_crudo(env, "ALLOWED_ORIGINS")
    try:
        actuales = json.loads(crudo) if crudo else []
        if not isinstance(actuales, list):
            raise ValueError
    except ValueError:
        actuales = [o.strip() for o in crudo.split(",") if o.strip()]
    faltan = [o for o in origenes if o not in actuales]
    if faltan:
        env.poner("ALLOWED_ORIGINS", json.dumps(actuales + faltan, separators=(",", ":")))
        info("ALLOWED_ORIGINS: añadido " + ", ".join(faltan))

    entorno = _leer_crudo(env, "ENVIRONMENT").strip().strip('"').strip("'").lower()
    if entorno not in ALIAS_DE_ENTORNO:
        canonicos = sorted(set(ALIAS_DE_ENTORNO.values()))
        alias = sorted(k for k, v in ALIAS_DE_ENTORNO.items() if k != v)
        fallo(f"ENVIRONMENT={entorno} en .env no es válido: la API no arrancaría.")
        fallo(f"Usa {', '.join(canonicos)} (alias: {', '.join(alias)}).")
        return 1
    return 0


# ── infra ─────────────────────────────────────────────────────────────────────

def _url_de_la_base(env: Env) -> str:
    return os.environ.get("DATABASE_URL") or _leer_crudo(env, "DATABASE_URL") or "sqlite:///./contecflow.db"


def _fichero_sqlite(url: str) -> Path | None:
    if not url.lower().startswith("sqlite:///"):
        return None
    ruta = url[len("sqlite:///"):]
    if not ruta or ruta == ":memory:":
        return None
    p = Path(ruta)
    return p if p.is_absolute() else (RAIZ / p).resolve()


def _usuarios_sqlite(fichero: Path) -> int:
    """Usuarios con contraseña en una SQLite; 0 si no existe, está vacía o no tiene la tabla."""
    if not fichero.exists():
        return 0
    try:
        con = sqlite3.connect(f"file:{fichero.as_posix()}?mode=ro", uri=True)
        try:
            return int(con.execute("SELECT count(*) FROM users WHERE hashed_password IS NOT NULL").fetchone()[0])
        finally:
            con.close()
    except sqlite3.Error:
        return 0


def _puertos_docker() -> tuple[str, str]:
    return os.environ.get("CF_POSTGRES_PORT") or "5434", os.environ.get("CF_REDIS_PORT") or "6381"


def _es_postgres_de_docker(url: str) -> bool:
    puerto_pg, _ = _puertos_docker()
    return bool(re.match(rf"postgresql[^:]*://[^@]+@(127\.0\.0\.1|localhost):{puerto_pg}/", url))


def _docker_listo() -> bool:
    """Como `docker_daemon_arrancar` de antes en setup.sh: si el daemon está parado, lo intenta encender."""
    if not shutil.which("docker"):
        return False
    if not _daemon_vivo():
        from docker_stack import asegurar_docker
        try:
            asegurar_docker()
        except SystemExit:
            return False
    return bool(_compose_base())


def _compose(*args: str, capturar: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(_compose_base() + list(args), cwd=RAIZ, capture_output=capturar, text=True)


def _completar_env_compose(env: Env) -> None:
    """El compose exige estas variables con `${VAR:?}`: se generan una vez y se guardan en .env."""
    for clave in ("POSTGRES_USER", "POSTGRES_DB", "MINIO_ROOT_USER"):
        if not env.leer(clave):
            env.poner(clave, "contecflow")
            aviso(f"{clave} no estaba definida; se fijó 'contecflow' en .env")
    for clave, volumen in (("POSTGRES_PASSWORD", "contecflow_postgres_data"),
                           ("MINIO_ROOT_PASSWORD", "contecflow_s3_data"), ("REDIS_PASSWORD", None)):
        if not env.leer(clave):
            if volumen and _volumen_existe(volumen):
                # Con el volumen ya inicializado, un secreto nuevo no coincidiría con el de su creación.
                env.poner(clave, "contecflow_dev")
                aviso(f"{clave} faltaba con el volumen {volumen} ya creado; se aplicó el valor local histórico")
            else:
                env.poner(clave, secrets.token_urlsafe(24))
                aviso(f"{clave} no estaba definida; se generó y se guardó en .env")


def _esperar(prueba, segundos: int) -> bool:
    limite = time.time() + segundos
    while time.time() < limite:
        if prueba():
            return True
        time.sleep(1)
    return False


def preparar_infra() -> int:
    if (os.environ.get("CONTECFLOW_INFRA_DOCKER") or "auto").strip().lower() in ("0", "no", "off", "false"):
        if _fichero_sqlite(_url_de_la_base(Env(ENV))) is not None:
            fallo("CONTECFLOW_INFRA_DOCKER=0 con una base SQLite: ya no se trabaja con SQLite. Quita la "
                  "variable (se usará PostgreSQL en Docker) o pon un PostgreSQL propio en DATABASE_URL.")
            return 1
        info("Infraestructura Docker omitida (CONTECFLOW_INFRA_DOCKER=0): se usa el PostgreSQL del .env")
        return 0
    if os.environ.get("DATABASE_URL"):
        info("DATABASE_URL viene del entorno: no se levanta PostgreSQL en Docker ni se toca el .env")
        return 0
    env = Env(ENV)
    url = _url_de_la_base(env)
    fichero = _fichero_sqlite(url)
    docker_pg = _es_postgres_de_docker(url)
    if fichero is not None:
        n = _usuarios_sqlite(fichero)
        if n:
            aviso(f"La base del .env es SQLite ({fichero.name}, {n} usuarios). Se pasa a PostgreSQL en Docker; "
                  "el fichero se deja intacto y sus datos NO se migran (setup demo|clean siembra la nueva).")
    elif not docker_pg:
        info("La base del .env es un PostgreSQL propio: no se levanta el de Docker")
        return 0

    if not _docker_listo() or not (RAIZ / "docker-compose.yml").exists():
        if docker_pg:
            fallo("El .env usa el PostgreSQL de Docker y Docker no responde. Arranca Docker y repite, "
                  "o cambia DATABASE_URL en el .env.")
            return 1
        fallo("Docker no está disponible y el modo dev necesita PostgreSQL y Redis en Docker. "
              "Instala o arranca Docker Desktop (setup check lo comprueba) y repite.")
        return 1

    _completar_env_compose(env)
    asegurar_volumenes_persistentes()
    puerto_pg, puerto_redis = _puertos_docker()
    # Puertos del host: CF_POSTGRES_PORT / CF_REDIS_PORT mueven también lo que publica el compose.
    os.environ.setdefault("POSTGRES_PORT", f"127.0.0.1:{puerto_pg}")
    os.environ.setdefault("REDIS_PORT", f"127.0.0.1:{puerto_redis}")
    info("Docker detectado. Levantando la infraestructura (PostgreSQL + Redis)...")
    # Solo los dos servicios: el almacén S3 va bajo perfil (en local la app guarda en uploads/).
    r = _compose("up", "-d", "postgres", "redis", capturar=False)
    usuario, base = env.leer("POSTGRES_USER"), env.leer("POSTGRES_DB")
    if r.returncode == 0:
        listo = _esperar(lambda: _compose("exec", "-T", "postgres", "pg_isready", "-U", usuario,
                                          "-d", base).returncode == 0, 30)
    else:
        listo = False
    if not listo:
        if docker_pg:
            fallo("PostgreSQL de Docker no respondió en 30 s; revisa: docker compose logs postgres")
            return 1
        fallo("PostgreSQL de Docker no respondió en 30 s; revisa: docker compose logs postgres")
        return 1
    redis_ok = _esperar(lambda: "PONG" in (_compose(
        "exec", "-T", "redis", "sh", "-c",
        'redis-cli ${REDIS_PASSWORD:+--no-auth-warning -a "$REDIS_PASSWORD"} ping').stdout or ""), 15)
    if not redis_ok:
        aviso("Redis de Docker no respondió en 15 s: las tareas irán con el planificador integrado")
    if not docker_pg:
        env.poner("DATABASE_URL", f"postgresql+psycopg2://{usuario}:{env.leer('POSTGRES_PASSWORD')}"
                                  f"@127.0.0.1:{puerto_pg}/{base}")
        env.poner("REDIS_URL", f"redis://127.0.0.1:{puerto_redis}/0")
        ok(".env actualizado: DATABASE_URL → PostgreSQL de Docker | REDIS_URL → Redis de Docker")
    ok(f"PostgreSQL (127.0.0.1:{puerto_pg}) y Redis (127.0.0.1:{puerto_redis}) listos")
    return 0


# ── base ──────────────────────────────────────────────────────────────────────

def _quick_check(fichero: Path) -> str:
    try:
        con = sqlite3.connect(str(fichero))
        try:
            return str(con.execute("PRAGMA quick_check").fetchone()[0])
        finally:
            con.close()
    except sqlite3.Error as e:
        return f"{type(e).__name__}: {e}"


def _script(nombre: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(RAIZ / "scripts" / nombre)], cwd=RAIZ)


def _linea(nombre: str) -> str:
    r = subprocess.run([sys.executable, str(RAIZ / "scripts" / nombre)], cwd=RAIZ, capture_output=True, text=True)
    return ((r.stdout or "").strip().splitlines() or [""])[-1]


def preparar_base(rehacer_vacia: bool) -> int:
    fichero = _fichero_sqlite(_url_de_la_base(Env(ENV)))
    if fichero is not None and fichero.exists():
        estado = _quick_check(fichero)
        if estado != "ok":
            aviso(f"SQLite quick_check falló: {estado}. Se quitan -wal/-shm y se repite...")
            for sufijo in ("-wal", "-shm"):
                Path(str(fichero) + sufijo).unlink(missing_ok=True)
            estado = _quick_check(fichero)
            if estado != "ok":
                fallo(f"La base SQLite {fichero.name} sigue dañada: {estado}")
                fallo("Restaura una copia (setup restore <carpeta>) o bórrala y repite el setup.")
                return 1
            ok("SQLite recuperada tras quitar -wal/-shm")
        if rehacer_vacia and not _usuarios_sqlite(fichero):
            info(f"Base SQLite sin usuarios ({fichero.name}): se rehace desde cero")
            for sufijo in ("", "-wal", "-shm", "-journal"):
                try:
                    Path(str(fichero) + sufijo).unlink(missing_ok=True)
                except OSError:
                    fallo(f"No se pudo borrar {fichero.name}{sufijo} (¿está abierta en otro programa?)")
                    return 1

    info("Aplicando migraciones con Alembic...")
    if _script("migrar.py").returncode != 0:
        fallo("Las migraciones han fallado. La aplicación NO se arranca con un esquema a medias.")
        fallo("Revisa el error de arriba; si la base está dañada, restaura una copia antes de reintentar.")
        return 1
    # alembic_version puede decir head sin haber ejecutado las revisiones (stamp a mano, base copiada
    # de otra máquina): se comprueba el esquema real.
    if _script("comprobar_esquema.py").returncode != 0:
        return 1
    ok("Esquema al día")

    salida = _linea("rol_de_aplicacion.py")
    if salida.startswith("OK"):
        ok("RLS: " + salida[3:])
    elif salida.startswith("SKIP"):
        info("RLS: omitido (" + salida[5:] + ")")
    elif salida:
        aviso("RLS: no se pudo preparar el rol de aplicación (" + salida[5:] + "); la aplicación sigue con el dueño")
    salida = _linea("estado_pgvector.py")
    if salida.startswith("OK"):
        ok("Documentos: " + salida[3:])
    elif salida.startswith("WARN"):
        aviso("Documentos: " + salida[5:])
    elif salida:
        info("Documentos: " + salida[5:])
    return 0


# ── aviso-docker ──────────────────────────────────────────────────────────────

def aviso_docker() -> int:
    """Al parar la app: la infraestructura de Docker sigue a propósito (no se pierde nada)."""
    if not shutil.which("docker") or not (RAIZ / "docker-compose.yml").exists() or not _daemon_vivo():
        return 0
    if not _compose_base():
        return 0
    r = _compose("ps", "--quiet")
    if r.returncode == 0 and (r.stdout or "").strip():
        info("Docker (PostgreSQL y Redis) sigue activo, a propósito.")
        info("  Para pararlo: setup docker-stop   (conserva los datos)")
    return 0


def main(argv: list[str]) -> int:
    orden = argv[1] if len(argv) > 1 else ""
    os.chdir(RAIZ)
    if orden == "env":
        return preparar_env()
    if orden == "infra":
        return preparar_infra()
    if orden == "base":
        return preparar_base("--rehacer-vacia" in argv[2:])
    if orden == "aviso-docker":
        return aviso_docker()
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
