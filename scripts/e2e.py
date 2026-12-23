"""Pruebas extremo a extremo (e2e/): flujos completos de negocio en un navegador real, sobre una copia aislada.

    python scripts/e2e.py                    # todo: prepara, ejecuta e2e/ y lo recoge todo
    python scripts/e2e.py -k ausencia        # lo que no reconoce se pasa a pytest
    python scripts/e2e.py --ver              # con el navegador visible (y más lento, para seguirlo)
    python scripts/e2e.py --historia         # siembra además la historia de 10 años (~7 min más)
    python scripts/e2e.py --capturas         # recorridos del manual en es/en/zh, guardando sus capturas
    python scripts/e2e.py --movil            # los mismos flujos en un teléfono de 360×740 (táctil)
    python scripts/e2e.py --abrir 60         # sin pruebas: la copia abierta 60 min (UAT manual o diagnóstico)

Qué hace, sin tocar nunca nada del usuario (ni su base `contecflow-postgres`, ni su Redis, ni sus ficheros):

1. PostgreSQL de usar y tirar (`pgvector/pgvector:pg16`, nombre único `contecflow-e2e-pg-<hex>`, datos en tmpfs,
   solo en 127.0.0.1 y en un puerto libre). Lo mismo que `scripts/test_postgres.py`, del que reutiliza las piezas.
2. Migra (`alembic upgrade head`), crea el rol de aplicación sin superusuario ni BYPASSRLS (`python -m app.db.rls`)
   y siembra la demo (`python -m app.db.seed`, sin la historia salvo `--historia`).
3. Levanta la API (uvicorn, con el rol de aplicación: RLS de verdad) y la web (Vite con su proxy) en puertos libres,
   con ficheros subidos en una carpeta temporal, sin Redis (planificador integrado apagado) y sin claves de IA.
4. Ejecuta `pytest e2e/` con Playwright (Chromium). Cada flujo cita sus casos del UAT (`@pytest.mark.uat(...)`) y
   el resumen final dice qué casos de `docs/uat/` han quedado comprobados de forma automática.
5. Para y borra todo lo suyo (procesos por su árbol, contenedor por su nombre exacto), también si falla o con Ctrl+C.

Sale con el código de pytest (2 si no hay Docker, 3 si la preparación falla). Documentado en `docs/uat/README.md`.
"""
from __future__ import annotations

import argparse
import os
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "scripts"))

from test_postgres import IMAGEN, _docker, docker_disponible, esperar_postgres, puerto_libre  # noqa: E402

BASE = "contecflow_e2e"
ROL_APP = "contecflow_app_e2e"
WIN = os.name == "nt"


def _log(msg: str) -> None:
    print(f"[e2e] {msg}", flush=True)


#: Secretos de la pasada: los mismos para la siembra y la API (las contraseñas y lo cifrado dependen de ellos; con uno
#: distinto en cada proceso ninguna credencial sembrada valía). Nuevos en cada pasada, nunca los del `.env`.
_SECRETOS = {
    "SECRET_KEY": "e2e-" + secrets.token_hex(24),
    "CLIENT_PORTAL_SECRET": "e2e-portal-" + secrets.token_hex(16),
}


def _entorno(url: str, carpeta: Path, clave: str, **extra: str) -> dict:
    """Entorno de la copia: todo lo que podría apuntar a algo del usuario se pisa aquí (el `.env` queda debajo)."""
    env = dict(os.environ)
    env.update(
        PYTHONUTF8="1",
        ENVIRONMENT="development",
        DATABASE_URL=url,
        DATABASE_MIGRATIONS_URL=url,
        REDIS_URL="",
        REDIS_PASSWORD="",
        UPLOAD_DIR=str(carpeta / "uploads"),
        **_SECRETOS,
        SUPERADMIN_EMAIL="admin@example.com",
        SUPERADMIN_PASSWORD=clave,
        DEFAULT_USER_PASSWORD=clave,
        AI_API_KEY="",
        ANTHROPIC_API_KEY="",
        AI_PROVIDER="",
        ENABLE_APSCHEDULER="0",
        ENABLE_CELERY_BEAT="0",
    )
    env.update(extra)
    return env


def _ejecutar(paso: list[str], env: dict) -> None:
    t0 = time.monotonic()
    _log("python " + " ".join(paso))
    r = subprocess.run([sys.executable, *paso], cwd=RAIZ, env=env, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise RuntimeError(f"{' '.join(paso)} falló:\n{r.stdout[-3000:]}\n{r.stderr[-3000:]}")
    _log(f"  hecho en {time.monotonic() - t0:.0f} s")


def _lanzar(cmd: list[str], env: dict, log: Path, cwd: Path) -> subprocess.Popen:
    flags = subprocess.CREATE_NEW_PROCESS_GROUP if WIN else 0
    return subprocess.Popen(cmd, cwd=cwd, env=env, stdout=log.open("w", encoding="utf-8"), stderr=subprocess.STDOUT,
                            creationflags=flags, start_new_session=not WIN)


def _parar(proc: subprocess.Popen | None) -> None:
    if not proc or proc.poll() is not None:
        return
    if WIN:
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True)
    else:
        import signal
        os.killpg(proc.pid, signal.SIGTERM)
    try:
        proc.wait(timeout=15)
    except subprocess.TimeoutExpired:
        proc.kill()


def _esperar_http(url: str, segundos: int, proc: subprocess.Popen, log: Path) -> None:
    limite = time.monotonic() + segundos
    while time.monotonic() < limite:
        if proc.poll() is not None:
            raise RuntimeError(f"{url}: el proceso terminó antes de responder:\n{log.read_text(encoding='utf-8')[-3000:]}")
        try:
            with urllib.request.urlopen(url, timeout=5) as r:  # noqa: S310 - url http://127.0.0.1 que arma el propio script
                if r.status < 500:
                    return
        except Exception:  # noqa: BLE001, S110 — aún arrancando: se reintenta en la vuelta siguiente
            pass
        time.sleep(1)
    raise RuntimeError(f"{url} no responde tras {segundos} s:\n{log.read_text(encoding='utf-8')[-3000:]}")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(allow_abbrev=False, description=__doc__.splitlines()[0],
                                epilog="Lo que no reconoce se pasa a pytest.")
    p.add_argument("--ver", action="store_true", help="navegador visible y a cámara lenta")
    p.add_argument("--historia", action="store_true", help="siembra también la historia de 10 años")
    p.add_argument("--abrir", type=int, metavar="MIN", default=0,
                   help="no ejecuta pruebas: deja la copia abierta MIN minutos (UAT manual o diagnóstico) y la borra")
    p.add_argument("--capturas", action="store_true",
                   help="solo los recorridos del manual, en es/en/zh, y guarda sus capturas (frontend/public/manual)")
    p.add_argument("--movil", action="store_true",
                   help="los flujos en un teléfono de 360×740 táctil (PENDIENTE 143); sin los recorridos del manual")
    p.add_argument("--imagen", default=os.environ.get("CONTECFLOW_TEST_PG_IMAGE", IMAGEN))
    a, resto = p.parse_known_args(argv)

    motivo = docker_disponible()
    if motivo:
        print(f"[e2e] ERROR: Docker no está disponible: {motivo}", file=sys.stderr)
        return 2

    nombre = "contecflow-e2e-pg-" + secrets.token_hex(4)
    clave_pg = secrets.token_urlsafe(18)
    clave = f"E2e{secrets.token_urlsafe(14)}#7x"
    puerto_pg, puerto_api, puerto_web = puerto_libre(), puerto_libre(), puerto_libre()
    carpeta = Path(tempfile.mkdtemp(prefix="contecflow-e2e-"))
    api = web = None
    t_inicio = time.monotonic()
    try:
        _log(f"contenedor {nombre} en 127.0.0.1:{puerto_pg} (tmpfs)")
        _docker("run", "-d", "--rm", "--name", nombre, "--label", "contecflow.e2e=1",
                "-e", "POSTGRES_USER=postgres", "-e", f"POSTGRES_PASSWORD={clave_pg}", "-e", "POSTGRES_DB=postgres",
                "-p", f"127.0.0.1:{puerto_pg}:5432", "--tmpfs", "/var/lib/postgresql/data:rw", a.imagen,
                capturar=False)
        servidor = f"postgresql://postgres:{clave_pg}@127.0.0.1:{puerto_pg}"
        esperar_postgres(f"{servidor}/postgres")
        from sqlalchemy import create_engine
        motor = create_engine(f"{servidor}/postgres", isolation_level="AUTOCOMMIT")
        with motor.connect() as c:
            c.exec_driver_sql(f'CREATE DATABASE "{BASE}"')
        motor.dispose()

        url_dueno = f"{servidor}/{BASE}"
        clave_app = secrets.token_urlsafe(18)
        url_app = f"postgresql://{ROL_APP}:{clave_app}@127.0.0.1:{puerto_pg}/{BASE}"
        env = _entorno(url_dueno, carpeta, clave, APP_DB_USER=ROL_APP, APP_DB_PASSWORD=clave_app)
        _ejecutar(["-m", "alembic", "upgrade", "head"], env)
        _ejecutar(["-m", "app.db.rls"], env)
        _ejecutar(["-m", "app.db.seed", *([] if a.historia else ["--sin-historia"])], env)
        if a.historia:      # como `setup` tras la demo: sin el resumen, los paneles suman 10 años en vivo
            _ejecutar(["-m", "app.services.resumen_de_imputaciones", "reconstruir"], env)

        env_api = _entorno(url_app, carpeta, clave, DATABASE_MIGRATIONS_URL=url_dueno,
                           ALLOWED_ORIGINS=f'["http://127.0.0.1:{puerto_web}","http://localhost:{puerto_web}"]',
                           PUBLIC_URL=f"http://127.0.0.1:{puerto_web}", FRONTEND_URL=f"http://127.0.0.1:{puerto_web}")
        log_api = carpeta / "api.log"
        api = _lanzar([sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1",
                       "--port", str(puerto_api), "--log-level", "info"], env_api, log_api, RAIZ)
        _log(f"API en 127.0.0.1:{puerto_api}")
        _esperar_http(f"http://127.0.0.1:{puerto_api}/health", 300, api, log_api)

        env_web = dict(os.environ, API_URL=f"http://127.0.0.1:{puerto_api}", VITE_PORT=str(puerto_web))
        env_web.pop("VITE_API_URL", None)
        log_web = carpeta / "web.log"
        node = shutil.which("node") or "node"
        web = _lanzar([node, "node_modules/vite/bin/vite.js", "--host", "127.0.0.1", "--port", str(puerto_web),
                       "--strictPort"], env_web, log_web, RAIZ / "frontend")
        url_web = f"http://127.0.0.1:{puerto_web}"
        _log(f"web en {url_web}")
        _esperar_http(url_web, 180, web, log_web)
        _log(f"preparado en {time.monotonic() - t_inicio:.0f} s")
        if a.abrir:
            _log(f"copia abierta {a.abrir} min: {url_web} · usuarios de la demo · contraseña {clave}")
            _log(f"base (dueño): {url_dueno}")
            time.sleep(a.abrir * 60)
            return 0

        env_pytest = dict(os.environ, PYTHONUTF8="1", E2E_URL=url_web, E2E_CLAVE=clave,
                          E2E_RESULTADOS=str(RAIZ / "e2e" / "resultados"))
        for k in ("DATABASE_URL", "DATABASE_MIGRATIONS_URL"):
            env_pytest.pop(k, None)
        resultados = RAIZ / "e2e" / "resultados"
        args = ["-m", "pytest", "e2e", "-c", "e2e/pytest.ini", "--browser", "chromium",
                "--screenshot", "only-on-failure", "--output", str(resultados / "capturas"), *resto]
        env_pytest["E2E_PANTALLA"] = "movil" if a.movil else "escritorio"
        if a.capturas:
            env_pytest["E2E_CAPTURAS"] = "1"
            args += [] if "-k" in resto else ["-k", "manual"]
        if a.ver:
            args += ["--headed", "--slowmo", "300"]
        _log("pytest " + " ".join(args[2:]))
        return subprocess.run([sys.executable, *args], cwd=RAIZ, env=env_pytest).returncode
    except KeyboardInterrupt:
        print("\n[e2e] interrumpido", file=sys.stderr)
        return 130
    except Exception as exc:  # noqa: BLE001
        print(f"[e2e] ERROR preparando la copia: {exc}", file=sys.stderr)
        return 3
    finally:
        _parar(web)
        _parar(api)
        # Los logs de la copia, junto al informe (fuera de git), para diagnosticar un fallo.
        destino = RAIZ / "e2e" / "resultados"
        for log in ("api.log", "web.log"):
            if (carpeta / log).exists():
                destino.mkdir(parents=True, exist_ok=True)
                shutil.copy(carpeta / log, destino / log)
        r = _docker("rm", "-f", "-v", nombre, check=False)
        _log(f"contenedor {nombre} " + ("borrado" if r.returncode == 0 else "no se pudo borrar: " + r.stderr.strip()))
        shutil.rmtree(carpeta, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
