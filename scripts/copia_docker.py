"""Copias de seguridad del stack Docker, en Python para Windows, macOS y Linux (02-12-2026).

Hasta ahora solo existían `scripts/backup.sh` y `scripts/restore.sh` (bash): en Windows sin Git Bash
no había forma de copiar el stack Docker, que desde el 02-12-2026 es el modo por defecto de
setup.bat y setup.sh. Hace lo mismo que esos scripts y con el mismo formato de copia:

    python scripts/copia_docker.py backup [--etiqueta -antes-de-actualizar]
    python scripts/copia_docker.py verificar <carpeta>
    python scripts/copia_docker.py restore <carpeta> [--si]

Lo llaman `setup backup`, `setup restore <carpeta>` y `setup update` (copia previa).

Qué copia
  * La base: `pg_dump -Fc` dentro del contenedor `postgres` (con el usuario dueño), comprobada con
    `pg_restore --list` antes de darla por buena.
  * Los ficheros de la app: el volumen `contecflow_uploads_data` (/app/uploads: adjuntos de conversaciones,
    documentos sin S3...) en `uploads.tar.gz` (02-12-2026; las copias anteriores no lo llevan y siguen valiendo).
  * Los ficheros: el volumen S3 (`S3_VOLUME`, por defecto `contecflow_s3_data`) en `ficheros.tar.gz`,
    empaquetado por un contenedor `alpine` de solo lectura y comprobado al terminar.
  * `MANIFIESTO`: fecha, motor, revisión de Alembic y SHA-256 de cada pieza (`sha256sum -c` lo valida;
    restore.sh también lo acepta).

Restaurar
  1. Verifica huellas y paquete; si algo falla, no toca nada.
  2. Pide confirmación (escribir RESTAURAR) salvo `--si`.
  3. Hace antes una copia de lo actual (`...-antes-de-restaurar`).
  4. Para api/worker/beat, borra y crea la base (13-12-2026: con `--clean` quedaban las tablas que la copia no
     tenía, p. ej. las de una migración más nueva al volver atrás de una actualización), `pg_restore --no-owner
     --single-transaction --exit-on-error` (si falla, la base queda vacía, nunca a medias, y la copia sigue
     ahí), sustituye el volumen S3 y vuelve a arrancarlos.

Las copias contienen datos personales: misma protección y retención que la base (BACKUP_KEEP,
14 por defecto; `backups/` está en .gitignore). Ver docs/DESPLIEGUE.md §H y README «Copias».
"""
from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import subprocess
import sys
import tarfile
from datetime import datetime
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))
from docker_stack import ENV, RAIZ, Env, _compose_base, asegurar_docker, info, ok  # noqa: E402

PREFIJO = "contecflow-docker-"
BASE = "base.dump"
FICHEROS = "ficheros.tar.gz"
SUBIDOS = "uploads.tar.gz"          # 02-12-2026: volumen contecflow_uploads_data (opcional en copias anteriores)
VOLUMEN_SUBIDOS = "contecflow_uploads_data"
MOTOR = "postgresql-docker"


class ErrorDeCopia(Exception):
    """Fallo con mensaje para el operador."""


def _env() -> Env:
    if not ENV.exists():
        raise ErrorDeCopia("No hay .env: arranca antes con setup (lo crea)")
    return Env(ENV)


def _ajuste(env: Env, clave: str, defecto: str) -> str:
    return os.environ.get(clave) or env.leer(clave) or defecto


def _sha256(ruta: Path) -> str:
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def _ejecutar(orden: list, que: str, *, entrada=None, salida=None, capturar=False) -> subprocess.CompletedProcess:
    r = subprocess.run(orden, cwd=RAIZ, stdin=entrada, stdout=salida if salida else (subprocess.PIPE if capturar else None),
                       stderr=subprocess.PIPE)
    if r.returncode != 0:
        raise ErrorDeCopia(f"{que} terminó con {r.returncode}: {(r.stderr or b'').decode(errors='replace').strip()[:500]}")
    return r


def _contenedor_vivo(nombre: str) -> bool:
    r = subprocess.run(["docker", "inspect", "-f", "{{.State.Running}}", nombre], capture_output=True, text=True)
    return r.returncode == 0 and r.stdout.strip() == "true"


def _comprobar_tar(ruta: Path) -> None:
    try:
        with tarfile.open(ruta, "r:gz") as t:
            for m in t.getmembers():
                limpio = os.path.normpath(m.name)
                if os.path.isabs(m.name) or limpio.startswith(".."):
                    raise ErrorDeCopia(f"{FICHEROS} contiene una ruta fuera del volumen: {m.name}")
    except (tarfile.TarError, OSError, EOFError) as e:
        raise ErrorDeCopia(f"{FICHEROS} dañado: {e}") from e


def _podar(directorio: Path, conservar: int) -> None:
    if conservar <= 0 or not directorio.is_dir():
        return
    copias = sorted((d for d in directorio.iterdir() if d.name.startswith(PREFIJO)
                     and "antes-de-" not in d.name), reverse=True)
    for vieja in copias[conservar:]:
        shutil.rmtree(vieja, ignore_errors=True)
        print(f"  borrada la copia antigua {vieja.name}")


def hacer_copia(etiqueta: str = "") -> Path:
    asegurar_docker()
    env = _env()
    usuario, base = env.leer("POSTGRES_USER"), env.leer("POSTGRES_DB")
    if not usuario or not base:
        raise ErrorDeCopia("Faltan POSTGRES_USER o POSTGRES_DB en el .env")
    if not _contenedor_vivo("contecflow-postgres"):
        raise ErrorDeCopia("El contenedor contecflow-postgres no está en marcha: arranca con setup start")
    volumen = _ajuste(env, "S3_VOLUME", "contecflow_s3_data")
    destino_base = Path(_ajuste(env, "BACKUP_DIR", str(RAIZ / "backups")))
    if not destino_base.is_absolute():
        destino_base = RAIZ / destino_base
    sello = datetime.now().strftime("%Y%m%d-%H%M%S")
    carpeta = destino_base / f"{PREFIJO}{sello}{etiqueta}"
    carpeta.mkdir(parents=True, exist_ok=False)
    compose = _compose_base()
    try:
        info(f"Base de datos ({base})...")
        with open(carpeta / BASE, "wb") as f:
            _ejecutar(compose + ["exec", "-T", "postgres", "pg_dump", "-U", usuario, "-d", base, "-Fc"],
                      "pg_dump", salida=f)
        with open(carpeta / BASE, "rb") as f:
            _ejecutar(compose + ["exec", "-T", "postgres", "pg_restore", "--list"], "pg_restore --list",
                      entrada=f, capturar=True)
        r = subprocess.run(compose + ["exec", "-T", "postgres", "psql", "-U", usuario, "-d", base, "-tAc",
                                      "select version_num from alembic_version"],
                           cwd=RAIZ, capture_output=True, text=True)
        revision = " ".join((r.stdout or "").split()) or "desconocida"
        info(f"Ficheros (volumen {volumen})...")
        if subprocess.run(["docker", "volume", "inspect", volumen], capture_output=True).returncode != 0:
            raise ErrorDeCopia(f"No existe el volumen {volumen}")
        with open(carpeta / FICHEROS, "wb") as f:
            _ejecutar(["docker", "run", "--rm", "-v", f"{volumen}:/datos:ro", "alpine",
                       "tar", "czf", "-", "-C", "/datos", "."], "empaquetar ficheros", salida=f)
        _comprobar_tar(carpeta / FICHEROS)
        piezas = [BASE, FICHEROS]
        if subprocess.run(["docker", "volume", "inspect", VOLUMEN_SUBIDOS], capture_output=True).returncode == 0:
            info(f"Ficheros de la app (volumen {VOLUMEN_SUBIDOS})...")
            with open(carpeta / SUBIDOS, "wb") as f:
                _ejecutar(["docker", "run", "--rm", "-v", f"{VOLUMEN_SUBIDOS}:/datos:ro", "alpine",
                           "tar", "czf", "-", "-C", "/datos", "."], "empaquetar uploads", salida=f)
            _comprobar_tar(carpeta / SUBIDOS)
            piezas.append(SUBIDOS)
        lineas = [f"fecha: {sello}", f"motor: {MOTOR}", f"alembic: {revision}"]
        lineas += [f"{_sha256(carpeta / p)}  {p}" for p in piezas]
        (carpeta / "MANIFIESTO").write_text("\n".join(lineas) + "\n", encoding="utf-8", newline="\n")
    except BaseException:
        shutil.rmtree(carpeta, ignore_errors=True)
        raise
    ok(f"Copia en {carpeta} (alembic {revision})")
    _podar(destino_base, int(_ajuste(env, "BACKUP_KEEP", "14") or 14))
    return carpeta


def verificar(ruta: str) -> tuple[Path, dict]:
    carpeta = Path(ruta).resolve()
    if carpeta.is_file() and carpeta.name == "MANIFIESTO":
        carpeta = carpeta.parent
    manifiesto = carpeta / "MANIFIESTO"
    if not manifiesto.exists():
        raise ErrorDeCopia(f"No hay MANIFIESTO en {carpeta}")
    datos, huellas = {}, {}
    for linea in manifiesto.read_text(encoding="utf-8").splitlines():
        if len(linea) > 66 and linea[64:66] == "  ":
            huellas[linea[66:]] = linea[:64]
        elif ": " in linea:
            clave, valor = linea.split(": ", 1)
            datos[clave] = valor
    for pieza in (BASE, FICHEROS):
        if pieza not in huellas:
            raise ErrorDeCopia(f"MANIFIESTO sin huella de {pieza} (¿es una copia del modo dev? usa setup dev restore)")
        if not (carpeta / pieza).exists():
            raise ErrorDeCopia(f"Falta {pieza} en la copia")
        if _sha256(carpeta / pieza) != huellas[pieza]:
            raise ErrorDeCopia(f"La huella de {pieza} no coincide: la copia está dañada o alterada")
    _comprobar_tar(carpeta / FICHEROS)
    if SUBIDOS in huellas:   # opcional: las copias anteriores al 02-12-2026 no la llevan
        if not (carpeta / SUBIDOS).exists() or _sha256(carpeta / SUBIDOS) != huellas[SUBIDOS]:
            raise ErrorDeCopia(f"La huella de {SUBIDOS} no coincide o falta: la copia está dañada o alterada")
        _comprobar_tar(carpeta / SUBIDOS)
    ok(f"Copia íntegra: {carpeta} (alembic {datos.get('alembic', '?')})")
    return carpeta, datos


def _base_nueva(compose: list, usuario: str, base: str) -> None:
    """Borra y crea la base vacía (desde la base de mantenimiento `postgres`), cortando antes las conexiones."""
    for sql in (f"SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = '{base}' "
                "AND pid <> pg_backend_pid()",
                f'DROP DATABASE IF EXISTS "{base}"',
                f'CREATE DATABASE "{base}" OWNER "{usuario}"'):
        _ejecutar(compose + ["exec", "-T", "postgres", "psql", "-v", "ON_ERROR_STOP=1", "-tA", "-U", usuario,
                             "-d", "postgres", "-c", sql], "rehacer la base", capturar=True)


def restaurar(ruta: str, confirmado: bool) -> None:
    carpeta, datos = verificar(ruta)
    asegurar_docker()
    env = _env()
    usuario, base = env.leer("POSTGRES_USER"), env.leer("POSTGRES_DB")
    volumen = _ajuste(env, "S3_VOLUME", "contecflow_s3_data")
    if not confirmado:
        print(f"Se SUSTITUIRÁN la base {base} y el volumen {volumen} por los de la copia.")
        print("Antes se guardará una copia de lo actual en backups/.")
        try:
            respuesta = input("Escribe RESTAURAR para seguir: ")
        except EOFError:
            respuesta = ""
        if respuesta.strip() != "RESTAURAR":
            raise ErrorDeCopia("Cancelado: no se ha tocado nada")
    previa = hacer_copia("-antes-de-restaurar")
    info(f"Copia de lo actual en {previa}")
    compose = _compose_base()
    info("Parando la aplicación (api, worker, beat)...")
    subprocess.run(compose + ["--profile", "app", "stop", "api", "worker", "beat"], cwd=RAIZ, capture_output=True)
    try:
        info("Base de datos (nueva, desde la copia)...")
        _base_nueva(compose, usuario, base)
        with open(carpeta / BASE, "rb") as f:
            _ejecutar(compose + ["exec", "-T", "postgres", "pg_restore", "-U", usuario, "-d", base, "--no-owner",
                                 "--single-transaction", "--exit-on-error"], "pg_restore", entrada=f)
        info("Ficheros...")
        with open(carpeta / FICHEROS, "rb") as f:
            _ejecutar(["docker", "run", "--rm", "-i", "-v", f"{volumen}:/datos", "alpine", "sh", "-c",
                       "find /datos -mindepth 1 -delete && tar xzf - -C /datos"], "restaurar ficheros", entrada=f)
        if (carpeta / SUBIDOS).exists():
            info("Ficheros de la app (uploads)...")
            with open(carpeta / SUBIDOS, "rb") as f:
                _ejecutar(["docker", "run", "--rm", "-i", "-v", f"{VOLUMEN_SUBIDOS}:/datos", "alpine", "sh", "-c",
                           "find /datos -mindepth 1 -delete && tar xzf - -C /datos"], "restaurar uploads", entrada=f)
    finally:
        info("Arrancando la aplicación...")
        subprocess.run(compose + ["--profile", "app", "start", "api", "worker", "beat"], cwd=RAIZ, capture_output=True)
    ok(f"Restaurada {carpeta.name} (alembic {datos.get('alembic', '?')}). "
       "Si la copia es de una versión anterior, `setup update` aplica las migraciones que falten.")


def main(argv: Optional[list] = None) -> int:
    p = argparse.ArgumentParser(description="Copias del stack Docker de Contecflow (base + volumen S3)")
    sub = p.add_subparsers(dest="orden", required=True)
    b = sub.add_parser("backup")
    b.add_argument("--etiqueta", default="")
    v = sub.add_parser("verificar")
    v.add_argument("copia")
    r = sub.add_parser("restore")
    r.add_argument("copia")
    r.add_argument("--si", action="store_true", help="no pedir confirmación")
    a = p.parse_args(argv)
    try:
        if a.orden == "backup":
            hacer_copia(a.etiqueta)
        elif a.orden == "verificar":
            verificar(a.copia)
        else:
            restaurar(a.copia, a.si)
    except ErrorDeCopia as e:
        print(f"[ERROR] {e}", file=sys.stderr)
        return 1
    except OSError as e:
        print(f"[ERROR] {type(e).__name__}: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
