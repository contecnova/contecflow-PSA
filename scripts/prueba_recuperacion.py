"""Prueba de recuperación ante desastres (DR) con acta medida (PENDIENTE 54, 09-12-2026).

Restaura una copia de `setup backup` (formato de `scripts/copia_docker.py`) en un entorno LIMPIO y
desechable, comprueba que lo restaurado está entero y mide RTO y RPO. No toca la base ni los volúmenes
del usuario: crea un PostgreSQL propio (`contecflow-dr-<hex>`, solo en 127.0.0.1 y puerto libre) y un
volumen propio para los ficheros, y los borra al terminar aunque algo falle.

    python scripts/prueba_recuperacion.py [<carpeta de la copia>] [--sin-cadena]
    ./setup.sh prueba-recuperacion [<copia>]      setup.bat prueba-recuperacion [<copia>]

Sin carpeta usa la copia más reciente de `BACKUP_DIR` (por defecto `backups/`).

Pasos (cada uno con su tiempo en el acta):
  1. verificar: huellas del MANIFIESTO y paquetes (el mismo `verificar` que usa `setup restore`);
  2. entorno: PostgreSQL limpio (`DR_IMAGEN_POSTGRES`, la del compose por defecto) y volumen nuevo;
  3. base: `pg_restore --no-owner --no-privileges` de `base.dump`;
  4. ficheros: `ficheros.tar.gz` (y `uploads.tar.gz` si viene) en el volumen nuevo;
  5. comprobaciones: revisión de Alembic igual a la del MANIFIESTO, tablas y filas restauradas,
     ficheros restaurados = ficheros de la copia y, con la `SECRET_KEY` del despliegue, la cadena HMAC
     de `audit_logs` de cada empresa (`app/db/cadena_auditoria.verificar`).

Medidas:
  * RTO medido = desde que empieza la restauración (paso 2) hasta que todo está comprobado (paso 5);
  * RPO medido = antigüedad de la copia restaurada al hacer la prueba (lo que se perdería si el desastre
    fuera ahora). Objetivos: `DR_RTO_OBJETIVO_MIN` y `DR_RPO_OBJETIVO_HORAS` (`.env`).

El acta (`<BACKUP_DIR>/actas-dr/acta-dr-<fecha>.json` y `.md`, con la huella SHA-256 del JSON) es la
evidencia del control «recuperacion-desastres» de la certificación: se adjunta en Certificaciones como
evidencia del programa. Sale con 0 si cumple los objetivos y todo cuadra, 1 si no, 2 si no hay Docker.
Ver docs/seguridad/plan_de_dr.md.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import secrets
import socket
import subprocess
import sys
import tarfile
import time
from datetime import datetime
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))
from copia_docker import BASE, FICHEROS, PREFIJO, SUBIDOS, ErrorDeCopia, verificar  # noqa: E402
from docker_stack import ENV, RAIZ, Env  # noqa: E402

USUARIO_DR = "contecflow_dr"
BASE_DR = "contecflow_dr"
FORMATO_FECHA_COPIA = "%Y%m%d-%H%M%S"
# Ajustes con su valor de partida (el mismo que `.env.example`); se cambian en el `.env` o el entorno.
AJUSTES = {
    "DR_RTO_OBJETIVO_MIN": "60",
    "DR_RPO_OBJETIVO_HORAS": "24",
    "DR_IMAGEN_POSTGRES": "pgvector/pgvector:pg16",
    "DR_ESPERA_POSTGRES_S": "90",
    "DR_RESTOS_TRAS_HORAS": "6",
}
# 14-12-2026: si la prueba se corta de golpe (proceso matado), `EntornoLimpio.__exit__` no llega a correr y el
# PostgreSQL desechable sigue vivo con la copia restaurada (datos personales, en memoria). Se vio uno de 22 h. Cada
# entorno lleva esta etiqueta y la siguiente prueba borra los que pasen de `DR_RESTOS_TRAS_HORAS`.
ETIQUETA = "contecflow.dr=1"
PREFIJO_DR = "contecflow-dr-"

# Recuento exacto de filas de todas las tablas del esquema public, en una sola consulta.
SQL_FILAS = (
    "select table_name, (xpath('/row/c/text()', query_to_xml("
    "format('select count(*) as c from public.%I', table_name), false, true, '')))[1]::text::bigint "
    "from information_schema.tables where table_schema='public' and table_type='BASE TABLE' order by 1"
)


class ErrorDePrueba(Exception):
    """Fallo con mensaje para el operador."""


def ajuste(clave: str, env: Optional[Env] = None) -> str:
    env = env or Env(ENV)
    return os.environ.get(clave) or env.leer(clave) or AJUSTES[clave]


def _docker(*args: str, entrada=None, check: bool = True) -> subprocess.CompletedProcess:
    r = subprocess.run(["docker", *args], stdin=entrada, capture_output=True)
    if check and r.returncode != 0:
        raise ErrorDePrueba(f"docker {args[0]} terminó con {r.returncode}: {r.stderr.decode(errors='replace')[:400]}")
    return r


def docker_disponible() -> bool:
    try:
        return subprocess.run(["docker", "info"], capture_output=True).returncode == 0
    except FileNotFoundError:
        return False


def puerto_libre() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def copia_mas_reciente(directorio: Path) -> Path:
    copias = sorted(d for d in directorio.glob(f"{PREFIJO}*") if d.is_dir() and "antes-de-" not in d.name)
    if not copias:
        raise ErrorDePrueba(f"No hay copias en {directorio}: haz antes `setup backup`")
    return copias[-1]


def fecha_de_la_copia(datos: dict) -> datetime:
    try:
        return datetime.strptime(datos.get("fecha", ""), FORMATO_FECHA_COPIA)
    except ValueError as e:
        raise ErrorDePrueba(f"MANIFIESTO con fecha ilegible: {datos.get('fecha')!r}") from e


def ficheros_del_paquete(ruta: Path) -> tuple[int, int]:
    """(número de ficheros, bytes) que contiene un paquete de la copia."""
    with tarfile.open(ruta, "r:gz") as t:
        regulares = [m for m in t.getmembers() if m.isfile()]
    return len(regulares), sum(m.size for m in regulares)


def volumenes_de(contenedor: str) -> list[str]:
    return [f"{contenedor}-ficheros", f"{contenedor}-uploads"]


def borrar_restos(horas: float, ahora: Optional[datetime] = None) -> list[str]:
    """Borra los entornos de pruebas anteriores (contenedor y volúmenes) creados hace más de `horas`.

    Solo los de este script: nombre `contecflow-dr-<hex>` (los anteriores a la etiqueta no la llevan). Nunca toca la
    base ni los volúmenes del usuario. Devuelve los contenedores borrados.
    """
    from datetime import timezone
    ahora = ahora or datetime.now(timezone.utc)
    nombres = _docker("ps", "-a", "--filter", f"name=^{PREFIJO_DR}", "--format", "{{.Names}}",
                      check=False).stdout.decode().split()
    borrados = []
    for nombre in nombres:
        if not nombre.startswith(PREFIJO_DR) or nombre.count("-") != 2:
            continue
        creado = _docker("inspect", "-f", "{{.Created}}", nombre, check=False).stdout.decode().strip()
        try:
            cuando = datetime.fromisoformat(creado[:26].rstrip("Z") + "+00:00")
        except ValueError:
            continue
        if (ahora - cuando).total_seconds() < horas * 3600:
            continue  # puede ser otra prueba en marcha
        _docker("rm", "-f", "-v", nombre, check=False)
        for v in volumenes_de(nombre):
            _docker("volume", "rm", "-f", v, check=False)
        borrados.append(nombre)
    return borrados


class EntornoLimpio:
    """PostgreSQL y volumen desechables; se borran al salir pase lo que pase."""

    def __init__(self, imagen: str, espera_s: int):
        sufijo = secrets.token_hex(4)
        self.contenedor = f"{PREFIJO_DR}{sufijo}"
        self.volumenes = volumenes_de(self.contenedor)
        self.imagen, self.espera_s = imagen, espera_s
        self.clave = secrets.token_urlsafe(18)
        self.puerto = puerto_libre()

    @property
    def url(self) -> str:
        return f"postgresql+psycopg2://{USUARIO_DR}:{self.clave}@127.0.0.1:{self.puerto}/{BASE_DR}"

    def __enter__(self) -> "EntornoLimpio":
        for v in self.volumenes:
            _docker("volume", "create", "--label", ETIQUETA, v)
        _docker("run", "-d", "--name", self.contenedor, "--label", ETIQUETA, "-p", f"127.0.0.1:{self.puerto}:5432",
                "-e", f"POSTGRES_USER={USUARIO_DR}", "-e", f"POSTGRES_PASSWORD={self.clave}",
                "-e", f"POSTGRES_DB={BASE_DR}", "--tmpfs", "/var/lib/postgresql/data", self.imagen)
        self._esperar()
        return self

    def _esperar(self) -> None:
        limite = time.monotonic() + self.espera_s
        while time.monotonic() < limite:
            # Por TCP: el servidor provisional de initdb solo escucha en el socket local.
            if _docker("exec", self.contenedor, "pg_isready", "-h", "127.0.0.1", "-U", USUARIO_DR,
                       check=False).returncode == 0:
                return
            time.sleep(1)
        raise ErrorDePrueba(f"PostgreSQL limpio no responde tras {self.espera_s} s")

    def __exit__(self, *exc) -> None:
        _docker("rm", "-f", "-v", self.contenedor, check=False)
        for v in self.volumenes:
            _docker("volume", "rm", "-f", v, check=False)

    def psql(self, sql: str) -> str:
        r = _docker("exec", self.contenedor, "psql", "-U", USUARIO_DR, "-d", BASE_DR, "-tAF", "\t", "-c", sql)
        return r.stdout.decode()

    def restaurar_base(self, dump: Path) -> None:
        with open(dump, "rb") as f:
            r = _docker("exec", "-i", self.contenedor, "pg_restore", "-U", USUARIO_DR, "-d", BASE_DR,
                        "--no-owner", "--no-privileges", "--exit-on-error", entrada=f, check=False)
        if r.returncode != 0:
            raise ErrorDePrueba(f"pg_restore falló: {r.stderr.decode(errors='replace')[:600]}")

    def restaurar_ficheros(self, paquete: Path, volumen: str) -> tuple[int, int]:
        with open(paquete, "rb") as f:
            _docker("run", "--rm", "-i", "-v", f"{volumen}:/datos", "alpine", "tar", "xzf", "-", "-C", "/datos",
                    entrada=f)
        r = _docker("run", "--rm", "-v", f"{volumen}:/datos:ro", "alpine", "sh", "-c",
                    "find /datos -type f | wc -l; find /datos -type f -exec cat {} + | wc -c")
        numeros = r.stdout.decode().split()
        return int(numeros[0]), int(numeros[1])


def filas_por_tabla(entorno: EntornoLimpio) -> dict[str, int]:
    filas = {}
    for linea in entorno.psql(SQL_FILAS).splitlines():
        if "\t" in linea:
            tabla, n = linea.split("\t", 1)
            filas[tabla] = int(n or 0)
    return filas


def verificar_cadena(url: str) -> dict:
    """Verifica la cadena HMAC de cada empresa en la base restaurada con el código de la app.

    Corre en un proceso aparte con DATABASE_URL apuntando a la base limpia; la clave (`SECRET_KEY`)
    es la del despliegue (`.env` o entorno). Sin clave no se puede verificar y se dice así.
    """
    env = Env(ENV)
    if not (os.environ.get("SECRET_KEY") or env.leer("SECRET_KEY")):
        return {"verificada": False, "motivo": "sin SECRET_KEY del despliegue"}
    entorno = dict(os.environ, DATABASE_URL=url, DATABASE_MIGRATIONS_URL=url, PYTHONUTF8="1")
    r = subprocess.run([sys.executable, str(Path(__file__).resolve()), "_cadena"], cwd=RAIZ, env=entorno,
                       capture_output=True, text=True)
    if r.returncode != 0:
        return {"verificada": False, "motivo": (r.stderr or r.stdout).strip()[-400:]}
    return json.loads(r.stdout.strip().splitlines()[-1])


def _cadena_en_este_proceso() -> int:
    sys.path.insert(0, str(RAIZ))
    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import Session

    from app.db.cadena_auditoria import verificar as verificar_empresa

    motor = create_engine(os.environ["DATABASE_URL"])
    with Session(motor) as db:
        empresas = [f[0] for f in db.execute(text("select distinct organization_id from audit_logs "
                                                  "where organization_id is not null"))]
        resultados = {str(o): verificar_empresa(db, str(o)) for o in empresas}
    motor.dispose()
    rotas = sum(1 for r in resultados.values() if not r["ok"])
    print(json.dumps({"verificada": True, "empresas": len(resultados), "empresas_rotas": rotas,
                      "filas": sum(r["rows_checked"] for r in resultados.values())}))
    return 0


def _cronometro():
    inicio = time.monotonic()
    return lambda: round(time.monotonic() - inicio, 2)


def _restaurar_y_medir(carpeta: Path, datos: dict, entorno: EntornoLimpio, con_cadena: bool) -> dict:
    pasos, comprobaciones = {}, {}
    t = _cronometro()
    entorno.restaurar_base(carpeta / BASE)
    pasos["base_s"] = t()
    t = _cronometro()
    ficheros = {}
    for paquete, volumen in ((FICHEROS, entorno.volumenes[0]), (SUBIDOS, entorno.volumenes[1])):
        if (carpeta / paquete).exists():
            ficheros[paquete] = {"copia": ficheros_del_paquete(carpeta / paquete),
                                 "restaurados": entorno.restaurar_ficheros(carpeta / paquete, volumen)}
    pasos["ficheros_s"] = t()
    t = _cronometro()
    revision = " ".join(entorno.psql("select version_num from alembic_version").split())
    filas = filas_por_tabla(entorno)
    comprobaciones["alembic"] = {"copia": datos.get("alembic"), "restaurada": revision,
                                 "ok": revision == datos.get("alembic")}
    comprobaciones["tablas"] = {"total": len(filas), "con_filas": sum(1 for n in filas.values() if n),
                                "filas": sum(filas.values()), "ok": bool(filas)}
    comprobaciones["ficheros"] = {k: {"copia": list(v["copia"]), "restaurados": list(v["restaurados"]),
                                      "ok": tuple(v["copia"]) == tuple(v["restaurados"])} for k, v in ficheros.items()}
    if con_cadena:
        cadena = verificar_cadena(entorno.url)
        cadena["ok"] = bool(cadena.get("verificada")) and not cadena.get("empresas_rotas")
        comprobaciones["cadena_auditoria"] = cadena
    pasos["comprobaciones_s"] = t()
    return {"pasos": pasos, "comprobaciones": comprobaciones, "filas_por_tabla": filas}


def _todo_cuadra(comprobaciones: dict) -> bool:
    if not comprobaciones["alembic"]["ok"] or not comprobaciones["tablas"]["ok"]:
        return False
    if not all(f["ok"] for f in comprobaciones["ficheros"].values()):
        return False
    return comprobaciones.get("cadena_auditoria", {"ok": True})["ok"]


def prueba(carpeta: Path, con_cadena: bool = True, ahora: Optional[datetime] = None) -> dict:
    env = Env(ENV)
    rto_obj = float(ajuste("DR_RTO_OBJETIVO_MIN", env))
    rpo_obj = float(ajuste("DR_RPO_OBJETIVO_HORAS", env))
    t = _cronometro()
    carpeta, datos = verificar(str(carpeta))
    verificar_s = t()
    rpo_h = round(((ahora or datetime.now()) - fecha_de_la_copia(datos)).total_seconds() / 3600, 3)
    t_rto = _cronometro()
    for resto in borrar_restos(float(ajuste("DR_RESTOS_TRAS_HORAS", env))):
        print(f"[AVISO] Borrado el entorno de una prueba anterior que no terminó: {resto}", file=sys.stderr)
    with EntornoLimpio(ajuste("DR_IMAGEN_POSTGRES", env), int(ajuste("DR_ESPERA_POSTGRES_S", env))) as entorno:
        entorno_s = t_rto()
        medido = _restaurar_y_medir(carpeta, datos, entorno, con_cadena)
        rto_min = round(t_rto() / 60, 3)
    medido["pasos"] = {"verificar_s": verificar_s, "entorno_s": entorno_s, **medido["pasos"]}
    cumple = {"rto": rto_min <= rto_obj, "rpo": rpo_h <= rpo_obj}
    return {
        "fecha": datetime.now().isoformat(timespec="seconds"),
        "copia": carpeta.name,
        "manifiesto": datos,
        "rto": {"medido_min": rto_min, "objetivo_min": rto_obj, "cumple": cumple["rto"]},
        "rpo": {"medido_h": rpo_h, "objetivo_h": rpo_obj, "cumple": cumple["rpo"]},
        **medido,
        "resultado": "apto" if all(cumple.values()) and _todo_cuadra(medido["comprobaciones"]) else "no_apto",
    }


def acta_markdown(acta: dict) -> str:
    c = acta["comprobaciones"]
    lineas = [
        f"# Acta de la prueba de recuperación — {acta['fecha']}", "",
        f"- Copia: `{acta['copia']}` (Alembic `{acta['manifiesto'].get('alembic')}`)",
        f"- **Resultado: {acta['resultado'].upper().replace('_', ' ')}**",
        f"- RTO medido: {acta['rto']['medido_min']} min (objetivo {acta['rto']['objetivo_min']} min)",
        f"- RPO medido: {acta['rpo']['medido_h']} h (objetivo {acta['rpo']['objetivo_h']} h)", "",
        "| Paso | Segundos |", "|---|---|",
        *[f"| {k[:-2]} | {v} |" for k, v in acta["pasos"].items()], "",
        "| Comprobación | Resultado |", "|---|---|",
        f"| Alembic igual a la copia | {'sí' if c['alembic']['ok'] else 'no'} |",
        f"| Tablas / con filas / filas | {c['tablas']['total']} / {c['tablas']['con_filas']} / {c['tablas']['filas']} |",
        *[f"| {k}: ficheros y bytes copia → restaurados | {v['copia']} → {v['restaurados']} |"
          for k, v in c["ficheros"].items()],
    ]
    if "cadena_auditoria" in c:
        ca = c["cadena_auditoria"]
        detalle = (f"{ca.get('empresas')} empresas, {ca.get('filas')} filas, rotas {ca.get('empresas_rotas')}"
                   if ca.get("verificada") else f"no verificada: {ca.get('motivo')}")
        lineas.append(f"| Cadena HMAC de auditoría | {detalle} |")
    return "\n".join(lineas) + "\n"


def guardar_acta(acta: dict, directorio: Path) -> Path:
    directorio.mkdir(parents=True, exist_ok=True)
    nombre = f"acta-dr-{datetime.now().strftime(FORMATO_FECHA_COPIA)}"
    cuerpo = json.dumps(acta, ensure_ascii=False, indent=2, sort_keys=True)
    (directorio / f"{nombre}.json").write_text(cuerpo, encoding="utf-8")
    huella = hashlib.sha256(cuerpo.encode()).hexdigest()
    (directorio / f"{nombre}.md").write_text(acta_markdown(acta) + f"\nSHA-256 del JSON: `{huella}`\n",
                                              encoding="utf-8")
    return directorio / f"{nombre}.md"


def _directorio_copias() -> Path:
    destino = Path(os.environ.get("BACKUP_DIR") or Env(ENV).leer("BACKUP_DIR") or str(RAIZ / "backups"))
    return destino if destino.is_absolute() else RAIZ / destino


def main(argv: Optional[list] = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["_cadena"]:
        return _cadena_en_este_proceso()
    p = argparse.ArgumentParser(description="Prueba de recuperación ante desastres con acta (RTO/RPO medidos)")
    p.add_argument("copia", nargs="?", help="carpeta de la copia (por defecto la más reciente)")
    p.add_argument("--sin-cadena", action="store_true", help="no verificar la cadena HMAC de auditoría")
    a = p.parse_args(argv)
    if not docker_disponible():
        print("[ERROR] Docker no responde: la prueba necesita Docker", file=sys.stderr)
        return 2
    try:
        copias = _directorio_copias()
        carpeta = Path(a.copia) if a.copia else copia_mas_reciente(copias)
        acta = prueba(carpeta, con_cadena=not a.sin_cadena)
        ruta = guardar_acta(acta, copias / "actas-dr")
    except (ErrorDePrueba, ErrorDeCopia, OSError) as e:
        print(f"[ERROR] {e}", file=sys.stderr)
        return 1
    print(acta_markdown(acta))
    print(f"Acta: {ruta}")
    return 0 if acta["resultado"] == "apto" else 1


if __name__ == "__main__":
    raise SystemExit(main())
