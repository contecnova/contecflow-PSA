"""Ejecutor de una actualización aprobada (docs/DECISIONES.md §4, «Aceptación»). Biblioteca estándar.

Corre fuera de la petición web: en el anfitrión (`setup.sh actualizar`, `setup.bat actualizar` o
`scripts/actualizar.py vigilar` como servicio; modo `anfitrion`, el de Docker) o lanzado por la API en segundo plano
(modo `proceso`, instalaciones locales). Toma una **orden** firmada por la aplicación al aprobarse la solicitud
(HMAC con la `SECRET_KEY` de la instalación) y hace, por este orden:

1. `orden`: firma de la orden, SoD (quien propone no aprueba), versión instalada igual a la de la solicitud.
2. `descarga`: manifiesto, firma y paquete de la versión desde el origen; la política N-1 se vuelve a comprobar
   con la lista publicada.
3. `verificacion`: firma SSH del manifiesto contra los firmantes permitidos de la instalación, producto y versión
   del manifiesto, y SHA-256 del paquete igual al del manifiesto.
4. `parada`: para la aplicación (api, worker y beat en Docker; `setup dev stop` en local; o
   `ACTUALIZACIONES_CMD_PARAR`) para que nadie escriba entre la copia y el final: sin esto, lo que se guardara durante
   la actualización se perdería al volver atrás (13-12-2026).
5. `copia`: copia previa de la base (`scripts/copia_local.py` o `scripts/copia_docker.py`, las mismas de
   `setup backup`) y de los ficheros que se van a cambiar o borrar.
6. `instalacion`: sustituye el código por el del paquete (nunca toca `ACTUALIZACIONES_CONSERVAR`: `.env`, datos,
   copias, entornos) y borra lo que la versión anterior traía y la nueva ya no.
7. `migracion`: `scripts/migrar.py` de la versión nueva (en Docker lo ejecuta el servicio `migrate` al reiniciar).
8. `reinicio`: local (`setup dev stop` + `setup dev start` en segundo plano) o Docker (`docker_stack.py reconstruir`).
9. `salud`: `GET /health` hasta `ACTUALIZACIONES_SALUD_INTENTOS` veces.

Si falla cualquier paso desde la copia, **vuelve atrás sola**: restaura los ficheros y la base de la copia previa,
reinicia y comprueba la salud otra vez. En Docker la base se restaura en una base NUEVA (borrar y crear), así
no queda nada de lo que hubiera creado la migración de la versión nueva. Cada paso se apunta en un diario (`solicitudes/<id>/diario.jsonl`) que la
aplicación lleva a la cadena de auditoría HMAC en cuanto vuelve a estar en marcha (con la aplicación parada desde antes de la
copia, restaurar la base no pierde nada guardado por las personas).
"""
from __future__ import annotations

import logging
import hashlib
import hmac
import json
import os
import shlex
import shutil
import subprocess
import sys
import tarfile
import time
import urllib.request
from pathlib import Path
from typing import Mapping, Optional

from app.core import actualizaciones_ajustes as aj
from app.services.actualizaciones import firma as fir
from app.services.actualizaciones import origen as ori
from app.services.actualizaciones import versiones as ver

INSTALADA = "instalada.json"
ESTADOS_FINALES = ("completada", "revertida", "fallida", "fallida_sin_revertir")
PASOS = ("orden", "descarga", "verificacion", "parada", "copia", "instalacion", "migracion", "reinicio", "salud")
PASOS_DE_VUELTA = ("revertir_ficheros", "revertir_base", "revertir_reinicio", "revertir_salud")
_CONTEXTO_HMAC = b"contecflow-actualizaciones-orden"
CODIGO_SCRIPTS = Path(__file__).resolve().parents[3] / "scripts"


class PasoFallido(Exception):
    """Un paso no se ha podido completar (el mensaje va al diario)."""


def ahora() -> str:
    # import tardío: los tests sustituyen `utcnow_aware`
    from app.core.timeutil import utcnow_aware  # PENDIENTE 146: un único reloj
    return utcnow_aware().replace(microsecond=0).isoformat()


# ── Carpeta de trabajo, versión instalada y órdenes ───────────────────────────

def carpeta_de_trabajo(raiz: Path, ajustes: Mapping) -> Path:
    ruta = Path(str(ajustes.get("ACTUALIZACIONES_DIR") or aj.DEFECTOS["ACTUALIZACIONES_DIR"]))
    return ruta if ruta.is_absolute() else Path(raiz) / ruta


def leer_instalada(raiz: Path, ajustes: Mapping) -> dict:
    """`instalada.json` (versión, ficheros e historial que deja el ejecutor) o, si no hay, la `VERSION` de los ajustes."""
    ruta = carpeta_de_trabajo(raiz, ajustes) / INSTALADA
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
        if ver.analizar(datos.get("version", "")):
            return datos
    except (OSError, ValueError):  # motivo: dato opcional ilegible: se ignora
        pass
    return {"version": ver.normalizar(str(ajustes.get("VERSION") or "0.0.0")), "ficheros": None, "historial": []}


def _clave_hmac(secreto: str) -> bytes:
    if not secreto:
        raise PasoFallido("no hay SECRET_KEY para firmar o comprobar la orden")
    return hmac.new(secreto.encode("utf-8"), _CONTEXTO_HMAC, hashlib.sha256).digest()


def _canon(orden: Mapping) -> bytes:
    return json.dumps({k: v for k, v in orden.items() if k != "firma"}, sort_keys=True, ensure_ascii=False,
                      separators=(",", ":")).encode("utf-8")


def firmar_orden(orden: dict, secreto: str) -> dict:
    return {**orden, "firma": hmac.new(_clave_hmac(secreto), _canon(orden), hashlib.sha256).hexdigest()}


def orden_firmada(orden: Mapping, secreto: str) -> bool:
    esperada = hmac.new(_clave_hmac(secreto), _canon(orden), hashlib.sha256).hexdigest()
    return hmac.compare_digest(esperada, str(orden.get("firma") or ""))


def escribir_orden(trabajo: Path, orden: dict) -> Path:
    carpeta = trabajo / "ordenes"
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / f"{orden['id']}.json"
    temporal = ruta.with_suffix(".tmp")
    temporal.write_text(json.dumps(orden, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(temporal, ruta)
    return ruta


def carpeta_de_solicitud(trabajo: Path, solicitud_id: str) -> Path:
    if not solicitud_id or any(c in solicitud_id for c in "/\\.") :
        raise PasoFallido("identificador de solicitud no válido")
    return trabajo / "solicitudes" / solicitud_id


def leer_diario(trabajo: Path, solicitud_id: str) -> list[dict]:
    ruta = carpeta_de_solicitud(trabajo, solicitud_id) / "diario.jsonl"
    if not ruta.exists():
        return []
    filas = []
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        try:
            filas.append(json.loads(linea))
        except ValueError:
            continue
    return filas


def leer_resultado(trabajo: Path, solicitud_id: str) -> Optional[dict]:
    ruta = carpeta_de_solicitud(trabajo, solicitud_id) / "resultado.json"
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def ordenes_pendientes(trabajo: Path) -> list[dict]:
    """Órdenes escritas por la aplicación que aún no tienen resultado (la más antigua primero)."""
    carpeta = trabajo / "ordenes"
    if not carpeta.is_dir():
        return []
    pendientes = []
    for ruta in sorted(carpeta.glob("*.json"), key=lambda p: p.stat().st_mtime):
        try:
            orden = json.loads(ruta.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if leer_resultado(trabajo, str(orden.get("id", ""))) is None:
            pendientes.append(orden)
    return pendientes


# ── Latido del vigilante (PENDIENTE 160) ──────────────────────────────────────

LATIDO = "vigilante.json"


def escribir_latido(trabajo: Path, cada: int) -> None:
    """Lo deja `scripts/actualizar.py vigilar` en cada vuelta: así la pantalla sabe si alguien aplicaría lo aprobado."""
    trabajo.mkdir(parents=True, exist_ok=True)
    temporal = trabajo / (LATIDO + ".tmp")
    temporal.write_text(json.dumps({"fecha": ahora(), "cada": int(cada), "pid": os.getpid()}), encoding="utf-8")
    os.replace(temporal, trabajo / LATIDO)


def leer_latido(trabajo: Path) -> dict:
    try:
        return json.loads((trabajo / LATIDO).read_text(encoding="utf-8"))
    except (OSError, ValueError):  # motivo: sin latido = vigilante parado
        return {}


def vigilante_vivo(latido: Mapping, margen: int = 3) -> bool:
    """Vivo si el último latido no tiene más de `margen` vueltas (más un minuto, por el tiempo de aplicar)."""
    from datetime import datetime  # import tardío: como `ahora`
    from app.core.timeutil import utcnow_aware
    try:
        ultimo = datetime.fromisoformat(str(latido["fecha"]))
        cada = int(latido.get("cada") or 0)
    except (KeyError, ValueError, TypeError):
        return False
    return (utcnow_aware() - ultimo).total_seconds() <= margen * max(cada, 10) + 60


def ejecutor_activo(trabajo: Path) -> bool:
    """Hay quien aplique lo aprobado: latido reciente o una actualización en marcha ahora mismo (mientras aplica,
    el vigilante no late; sin esto la pantalla avisaba en falso durante una actualización larga)."""
    if vigilante_vivo(leer_latido(trabajo)):
        return True
    bloqueo = trabajo / "ejecutor.lock"
    try:
        return time.time() - bloqueo.stat().st_mtime < Bloqueo.CADUCA_S
    except OSError:
        return False


class Diario:
    def __init__(self, trabajo: Path, solicitud_id: str):
        self.carpeta = carpeta_de_solicitud(trabajo, solicitud_id)
        self.carpeta.mkdir(parents=True, exist_ok=True)
        self.ruta = self.carpeta / "diario.jsonl"
        self.n = len(leer_diario(trabajo, solicitud_id))

    def apuntar(self, paso: str, estado: str, detalle: str = "", **datos) -> None:
        self.n += 1
        fila = {"n": self.n, "paso": paso, "estado": estado, "detalle": (detalle or "")[:2000], "fecha": ahora(), **datos}
        with open(self.ruta, "a", encoding="utf-8") as f:
            f.write(json.dumps(fila, ensure_ascii=False) + "\n")
        print(f"[actualizar] {paso}: {estado}{' — ' + detalle if detalle else ''}", flush=True)

    def terminar(self, estado: str, **datos) -> dict:
        resultado = {"estado": estado, "fecha": ahora(), **datos}
        (self.carpeta / "resultado.json").write_text(json.dumps(resultado, ensure_ascii=False, indent=2), encoding="utf-8")
        return resultado


class Bloqueo:
    """Una sola actualización a la vez en la instalación (fichero exclusivo; caduca a las 6 h por si quedó colgado)."""

    CADUCA_S = 6 * 3600

    def __init__(self, trabajo: Path):
        self.ruta = trabajo / "ejecutor.lock"

    def __enter__(self):
        self.ruta.parent.mkdir(parents=True, exist_ok=True)
        try:
            if self.ruta.exists() and time.time() - self.ruta.stat().st_mtime > self.CADUCA_S:
                self.ruta.unlink()
            fd = os.open(self.ruta, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError as e:
            raise PasoFallido("ya hay una actualización en marcha en esta instalación") from e
        with os.fdopen(fd, "w") as f:
            f.write(f"{os.getpid()} {ahora()}")
        return self

    def __exit__(self, *_):
        self.ruta.unlink(missing_ok=True)


# ── Ficheros del paquete ──────────────────────────────────────────────────────

def _protegidos(ajustes: Mapping, raiz: Path, trabajo: Path) -> list[str]:
    lista = [p.strip().strip("/") for p in str(ajustes.get("ACTUALIZACIONES_CONSERVAR") or "").split(",") if p.strip()]
    try:
        lista.append(trabajo.resolve().relative_to(Path(raiz).resolve()).as_posix())
    except ValueError:  # motivo: dato opcional ilegible: se ignora
        pass
    return lista


def _es_protegido(rel: str, protegidos: list[str]) -> bool:
    return any(rel == p or rel.startswith(p + "/") for p in protegidos)


def extraer_paquete(paquete: Path, destino: Path, version: str) -> list[str]:
    """Extrae `contecflow-<v>/…` en `destino` y devuelve las rutas relativas. Solo ficheros y carpetas normales,
    sin rutas absolutas ni `..` (un paquete con otra cosa se rechaza entero)."""
    prefijo = f"contecflow-{ver.normalizar(version)}/"
    if destino.exists():
        shutil.rmtree(destino)
    destino.mkdir(parents=True)
    ficheros = []
    with tarfile.open(paquete, "r:gz") as tar:
        miembros = tar.getmembers()
        for m in miembros:
            nombre = m.name
            if m.isdir() and nombre.rstrip("/") + "/" == prefijo:
                continue
            if not nombre.startswith(prefijo) or nombre.startswith("/") or ".." in Path(nombre).parts:
                raise PasoFallido(f"el paquete trae una ruta fuera de {prefijo}: {nombre}")
            if not (m.isfile() or m.isdir()):
                raise PasoFallido(f"el paquete trae algo que no es fichero ni carpeta: {nombre}")
        for m in miembros:
            rel = m.name[len(prefijo):].strip("/")
            if not rel:
                continue
            objetivo = destino / rel
            if m.isdir():
                objetivo.mkdir(parents=True, exist_ok=True)
                continue
            objetivo.parent.mkdir(parents=True, exist_ok=True)
            with tar.extractfile(m) as origen, open(objetivo, "wb") as f:
                shutil.copyfileobj(origen, f)
            os.chmod(objetivo, (m.mode & 0o777) or 0o644)
            ficheros.append(rel)
    return sorted(ficheros)


def ficheros_anteriores(raiz: Path, instalada: dict) -> list[str]:
    """Lo que trajo la versión instalada: lo que apuntó el ejecutor o, en la primera vez, `git ls-files`."""
    if instalada.get("ficheros"):
        return list(instalada["ficheros"])
    git = shutil.which("git")   # ruta completa (S607): no depende del PATH al ejecutar
    if (Path(raiz) / ".git").exists() and git:
        r = subprocess.run([git, "ls-files", "-z"], cwd=raiz, capture_output=True)
        if r.returncode == 0:
            return [p for p in r.stdout.decode("utf-8", "replace").split("\0") if p]
    return []


def copiar_ficheros(raiz: Path, rutas: list[str], destino_tar: Path) -> list[str]:
    """Copia en un .tar.gz las rutas que existen; devuelve las que no existían (se borrarán al volver atrás)."""
    no_existian = []
    destino_tar.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(destino_tar, "w:gz") as tar:
        for rel in rutas:
            completo = Path(raiz) / rel
            if completo.is_file():
                tar.add(completo, arcname=rel, recursive=False)
            elif not completo.exists():
                no_existian.append(rel)
    return no_existian


def instalar_ficheros(raiz: Path, extraido: Path, nuevos: list[str], anteriores: list[str], protegidos: list[str]) -> dict:
    escritos = borrados = 0
    for rel in nuevos:
        if _es_protegido(rel, protegidos):
            continue
        objetivo = Path(raiz) / rel
        objetivo.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(extraido / rel, objetivo)
        escritos += 1
    for rel in sorted(set(anteriores) - set(nuevos)):
        if _es_protegido(rel, protegidos):
            continue
        objetivo = Path(raiz) / rel
        if objetivo.is_file():
            objetivo.unlink()
            borrados += 1
    return {"escritos": escritos, "borrados": borrados}


def restaurar_ficheros(raiz: Path, copia_tar: Path, no_existian: list[str]) -> None:
    for rel in no_existian:
        (Path(raiz) / rel).unlink(missing_ok=True)
    with tarfile.open(copia_tar, "r:gz") as tar:
        for m in tar.getmembers():
            if not m.isfile() or m.name.startswith("/") or ".." in Path(m.name).parts:
                continue
            objetivo = Path(raiz) / m.name
            objetivo.parent.mkdir(parents=True, exist_ok=True)
            with tar.extractfile(m) as origen, open(objetivo, "wb") as f:
                shutil.copyfileobj(origen, f)
            os.chmod(objetivo, (m.mode & 0o777) or 0o644)


# ── Base de datos, órdenes del sistema y salud ────────────────────────────────

def _modulo_de_copias(modo: str):
    if str(CODIGO_SCRIPTS) not in sys.path:
        sys.path.insert(0, str(CODIGO_SCRIPTS))
    if modo == "docker":
        # import tardío: copia_docker no se carga al arrancar
        import copia_docker
        return copia_docker
    # import tardío: copia_local no se carga al arrancar
    import copia_local
    return copia_local


def copia_de_base(modo: str, raiz: Path, carpeta: Path) -> str:
    modulo = _modulo_de_copias(modo)
    try:
        if modo == "docker":
            return str(modulo.hacer_copia("-antes-de-actualizar"))
        return str(modulo.hacer_copia(raiz=str(raiz), destino_base=str(carpeta), etiqueta="-antes-de-actualizar"))
    except modulo.ErrorDeCopia as e:
        raise PasoFallido(f"copia de la base: {e}") from e


def restaurar_base(modo: str, raiz: Path, copia: str) -> None:
    modulo = _modulo_de_copias(modo)
    try:
        if modo == "docker":
            modulo.restaurar(copia, True)
        else:
            modulo.restaurar(copia, True, raiz=str(raiz))
    except modulo.ErrorDeCopia as e:
        raise PasoFallido(f"restaurar la base: {e}") from e


def _ejecutar(orden: list[str], raiz: Path, timeout: int, que: str) -> str:
    try:
        r = subprocess.run(orden, cwd=raiz, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise PasoFallido(f"{que}: {type(e).__name__}: {e}") from e
    salida = ((r.stdout or "") + (r.stderr or "")).strip()
    if r.returncode != 0:
        raise PasoFallido(f"{que} terminó con {r.returncode}: {salida[-1500:]}")
    return salida[-500:]


def _orden_de(texto: str) -> list[str]:
    if os.name != "nt":
        return shlex.split(texto)
    # 10-12-2026 (PENDIENTE 62): en Windows `posix=False` respeta las barras invertidas pero DEJA las comillas
    # («"C:\…\python.exe"» llegaba tal cual a CreateProcess: WinError 2). Se quitan las de fuera de cada trozo.
    return [t[1:-1] if len(t) >= 2 and t[0] == t[-1] == '"' else t for t in shlex.split(texto, posix=False)]


def migrar(ajustes: Mapping, raiz: Path) -> str:
    if ajustes.get("ACTUALIZACIONES_MODO") == "docker":
        return "la ejecuta el servicio migrate (scripts/migrar.py) al reiniciar el stack"
    orden = _orden_de(str(ajustes["ACTUALIZACIONES_CMD_MIGRAR"])) if ajustes.get("ACTUALIZACIONES_CMD_MIGRAR") \
        else [sys.executable, str(Path(raiz) / "scripts" / "migrar.py")]
    return _ejecutar(orden, raiz, aj.entero(ajustes, "ACTUALIZACIONES_PASO_TIMEOUT_S"), "migraciones")


def _lanzador(raiz: Path) -> list[str]:
    return ["cmd", "/c", str(Path(raiz) / "setup.bat")] if os.name == "nt" else [str(Path(raiz) / "setup.sh")]


def parar_aplicacion(ajustes: Mapping, raiz: Path) -> str:
    """Para lo que escribe en la base antes de la copia previa: así la copia es el último estado y volver atrás no
    pierde nada. La base (postgres) sigue en marcha para la copia y las migraciones."""
    timeout = aj.entero(ajustes, "ACTUALIZACIONES_PASO_TIMEOUT_S")
    if ajustes.get("ACTUALIZACIONES_CMD_PARAR"):
        return _ejecutar(_orden_de(str(ajustes["ACTUALIZACIONES_CMD_PARAR"])), raiz, timeout, "parar la aplicación")
    if ajustes.get("ACTUALIZACIONES_MODO") == "docker":
        compose = _modulo_de_copias("docker")._compose_base()
        return _ejecutar([*compose, "--profile", "app", "stop", "api", "worker", "beat"], raiz, timeout,
                         "parar api, worker y beat")
    if ajustes.get("ACTUALIZACIONES_CMD_REINICIO"):
        raise PasoFallido("hay orden de reinicio propia pero no ACTUALIZACIONES_CMD_PARAR: sin parar no se copia")
    return _ejecutar([*_lanzador(raiz), "dev", "stop"], raiz, timeout, "parar los servicios")


def reiniciar(ajustes: Mapping, raiz: Path, trabajo: Path) -> str:
    timeout = aj.entero(ajustes, "ACTUALIZACIONES_PASO_TIMEOUT_S")
    if ajustes.get("ACTUALIZACIONES_CMD_REINICIO"):
        return _ejecutar(_orden_de(str(ajustes["ACTUALIZACIONES_CMD_REINICIO"])), raiz, timeout, "reinicio")
    if ajustes.get("ACTUALIZACIONES_MODO") == "docker":
        return _ejecutar([sys.executable, str(Path(raiz) / "scripts" / "docker_stack.py"), "reconstruir"],
                         raiz, timeout, "reinicio del stack Docker")
    lanzador = _lanzador(raiz)
    _ejecutar([*lanzador, "dev", "stop"], raiz, timeout, "parar los servicios")
    registro = open(trabajo / "reinicio.log", "a", encoding="utf-8")  # lo hereda el proceso hijo
    opciones = {"creationflags": 0x00000008} if os.name == "nt" else {"start_new_session": True}
    subprocess.Popen([*lanzador, "dev", "start"], cwd=raiz, stdout=registro, stderr=subprocess.STDOUT,
                     stdin=subprocess.DEVNULL, **opciones)
    return "servicios parados y arrancados en segundo plano (registro en reinicio.log)"


PUERTO_WEB_DE_FABRICA = "127.0.0.1:8080"  # el de docker-compose.yml (`WEB_PORT`)


def url_de_salud(ajustes: Mapping) -> str:
    """`ACTUALIZACIONES_URL_SALUD`; si no, en Docker la web publicada (`PUBLIC_URL` o `WEB_PORT`, que es donde
    escucha nginx con `/health`); si no, `BACKEND_URL`.

    23-12-2026 (PENDIENTE 160): en Docker se usaba `BACKEND_URL`, que el `.env` que crea setup no trae: la salud
    pedía «/health» sin servidor, fallaba siempre y TODA actualización acababa vuelta atrás."""
    if ajustes.get("ACTUALIZACIONES_URL_SALUD"):
        return str(ajustes["ACTUALIZACIONES_URL_SALUD"])
    if ajustes.get("ACTUALIZACIONES_MODO", "docker") == "docker" or not ajustes.get("BACKEND_URL"):
        publica = str(ajustes.get("PUBLIC_URL") or "")
        if not publica:
            puerto = str(ajustes.get("WEB_PORT") or PUERTO_WEB_DE_FABRICA)
            anfitrion, _, numero = puerto.rpartition(":")
            publica = f"http://{anfitrion if anfitrion not in ('', '0.0.0.0') else '127.0.0.1'}:{numero or puerto}"  # noqa: S104 - se sustituye, no se escucha
        return f"{publica.rstrip('/')}/health"
    return f"{str(ajustes.get('BACKEND_URL')).rstrip('/')}/health"


def comprobar_salud(ajustes: Mapping) -> str:
    url = url_de_salud(ajustes)
    intentos = aj.entero(ajustes, "ACTUALIZACIONES_SALUD_INTENTOS")
    espera = float(ajustes.get("ACTUALIZACIONES_SALUD_ESPERA_S") or 0)
    ultimo = ""
    for intento in range(1, intentos + 1):
        try:
            with urllib.request.urlopen(url, timeout=max(espera, 5)) as r:  # noqa: S310 - URL de la propia instalación
                cuerpo = r.read().decode("utf-8", "replace")
                estado = (json.loads(cuerpo) if cuerpo.strip().startswith("{") else {}).get("status", "ok")
                if r.status == 200 and estado == "ok":
                    return f"responde bien al intento {intento}"
                ultimo = f"HTTP {r.status}, estado {estado}"
        except Exception as e:  # cualquier fallo de red cuenta como «aún no»
            logging.getLogger(__name__).debug("actualizar: la salud aún no responde (intento %s)", intento, exc_info=True)
            ultimo = f"{type(e).__name__}: {e}"
        if intento < intentos:
            time.sleep(espera)
    raise PasoFallido(f"la aplicación no responde bien en {url} tras {intentos} intentos ({ultimo})")


# ── Una actualización ─────────────────────────────────────────────────────────

def _comprobar_orden(raiz: Path, ajustes: Mapping, orden: Mapping, instalada: dict) -> None:
    if not orden_firmada(orden, str(ajustes.get("SECRET_KEY") or "")):
        raise PasoFallido("la orden no lleva una firma válida de esta instalación")
    if not orden.get("propuesta_por") or orden.get("propuesta_por") == orden.get("aprobada_por"):
        raise PasoFallido("separación de funciones: quien propone no puede aprobar")
    if ver.normalizar(instalada["version"]) != ver.normalizar(str(orden.get("desde") or "")):
        raise PasoFallido(f"la instalación está en {instalada['version']} y la solicitud era desde {orden.get('desde')}")


def _descargar(ajustes: Mapping, orden: Mapping, instalada: dict, carpeta: Path) -> dict:
    timeout = aj.entero(ajustes, "ACTUALIZACIONES_TIMEOUT_S")
    token = str(ajustes.get("ACTUALIZACIONES_TOKEN") or "")
    try:
        lista = ori.publicadas(str(ajustes.get("ACTUALIZACIONES_ORIGEN") or ""), token=token, timeout=timeout,
                               prepublicaciones=bool(ajustes.get("ACTUALIZACIONES_PREPUBLICACIONES")))
    except ori.OrigenNoDisponible as e:
        raise PasoFallido(str(e)) from e
    destino = ver.normalizar(str(orden["hasta"]))
    if not ver.destino_permitido(instalada["version"], destino, [p["version"] for p in lista]):
        raise PasoFallido(f"política N-1: desde {instalada['version']} no se puede ir a {destino}")
    publicacion = ori.buscar(lista, destino)
    activos = publicacion["activos"]
    rutas = {}
    for nombre in (ori.MANIFIESTO, ori.FIRMA, ori.paquete_de(destino)):
        if not activos.get(nombre):
            raise PasoFallido(f"la versión {destino} no trae {nombre}")
        rutas[nombre] = carpeta / nombre
        try:
            ori.descargar(activos[nombre], rutas[nombre], token=token, timeout=timeout,
                          max_bytes=aj.entero(ajustes, "ACTUALIZACIONES_MAX_MB") * 1024 * 1024)
        except ori.OrigenNoDisponible as e:
            raise PasoFallido(str(e)) from e
    return rutas


def _verificar(raiz: Path, ajustes: Mapping, destino: str, rutas: dict) -> str:
    firmantes = Path(str(ajustes.get("ACTUALIZACIONES_FIRMANTES") or aj.DEFECTOS["ACTUALIZACIONES_FIRMANTES"]))
    firmantes = firmantes if firmantes.is_absolute() else Path(raiz) / firmantes
    contenido = rutas[ori.MANIFIESTO].read_bytes()
    try:
        firmante = fir.verificar(contenido, rutas[ori.FIRMA].read_text(encoding="utf-8"),
                                 firmantes.read_text(encoding="utf-8") if firmantes.exists() else "")
    except fir.FirmaNoValida as e:
        raise PasoFallido(f"firma del manifiesto: {e}") from e
    try:
        manifiesto = json.loads(contenido.decode("utf-8"))
    except ValueError as e:
        raise PasoFallido("el manifiesto no es JSON") from e
    if manifiesto.get("producto") != "contecflow" or ver.normalizar(str(manifiesto.get("version"))) != destino:
        raise PasoFallido(f"el manifiesto es de {manifiesto.get('producto')} {manifiesto.get('version')}, no de {destino}")
    nombre = ori.paquete_de(destino)
    esperado = next((a.get("sha256") for a in manifiesto.get("artefactos", []) if a.get("nombre") == nombre), None)
    h = hashlib.sha256()
    with open(rutas[nombre], "rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    if not esperado or not hmac.compare_digest(h.hexdigest(), esperado):
        raise PasoFallido(f"la huella SHA-256 de {nombre} no coincide con la del manifiesto")
    return firmante


def _volver_atras(diario: Diario, ajustes: Mapping, raiz: Path, trabajo: Path, copia: dict) -> bool:
    """Deshace lo hecho con la copia previa. True si la aplicación vuelve a responder bien."""
    modo = str(ajustes.get("ACTUALIZACIONES_MODO") or "docker")
    bien = True
    pasos = [
        ("revertir_ficheros", lambda: restaurar_ficheros(raiz, Path(copia["ficheros"]), copia["no_existian"])
         if copia.get("ficheros") else None),
        ("revertir_base", lambda: restaurar_base(modo, raiz, copia["base"]) if copia.get("base") else None),
        ("revertir_reinicio", lambda: reiniciar(ajustes, raiz, trabajo)),
        ("revertir_salud", lambda: comprobar_salud(ajustes)),
    ]
    for paso, accion in pasos:
        diario.apuntar(paso, "inicio")
        try:
            detalle = accion()
            diario.apuntar(paso, "ok", detalle if isinstance(detalle, str) else "")
        except Exception as e:  # se sigue deshaciendo lo que se pueda
            logging.getLogger(__name__).warning("actualizar: fallo al volver atrás en %s", paso, exc_info=True)
            bien = False
            diario.apuntar(paso, "fallo", f"{e}")
    return bien


def aplicar(raiz: Path, ajustes: Mapping, orden: Mapping) -> dict:
    """Aplica una orden aprobada de principio a fin. Devuelve el resultado (también en `resultado.json`)."""
    raiz = Path(raiz)
    trabajo = carpeta_de_trabajo(raiz, ajustes)
    diario = Diario(trabajo, str(orden.get("id", "")))
    instalada = leer_instalada(raiz, ajustes)
    destino = ver.normalizar(str(orden.get("hasta") or ""))
    modo = str(ajustes.get("ACTUALIZACIONES_MODO") or "docker")
    carpeta = diario.carpeta
    copia: dict = {}
    datos = {"desde": instalada["version"], "hasta": destino, "codigo": orden.get("codigo")}
    paso = "orden"
    try:
        diario.apuntar("orden", "inicio")
        _comprobar_orden(raiz, ajustes, orden, instalada)
        diario.apuntar("orden", "ok")
        paso = "descarga"
        diario.apuntar(paso, "inicio")
        rutas = _descargar(ajustes, orden, instalada, carpeta / "descarga")
        diario.apuntar(paso, "ok", ", ".join(sorted(rutas)))
        paso = "verificacion"
        diario.apuntar(paso, "inicio")
        firmante = _verificar(raiz, ajustes, destino, rutas)
        nuevos = extraer_paquete(rutas[ori.paquete_de(destino)], carpeta / "extraido", destino)
        diario.apuntar(paso, "ok", f"firmado por {firmante}; {len(nuevos)} ficheros", firmante=firmante)
        _modulo_de_copias(modo)  # se carga ya: después el código de la instalación cambia
    except Exception as e:  # nada tocado todavía: termina sin volver atrás
        logging.getLogger(__name__).warning("actualizar: paso %s fallido", paso, exc_info=True)
        diario.apuntar(paso, "fallo", str(e))
        return diario.terminar("fallida", paso=paso, motivo=str(e), **datos)

    protegidos = _protegidos(ajustes, raiz, trabajo)
    anteriores = ficheros_anteriores(raiz, instalada)
    parada = False
    try:
        paso = "parada"
        diario.apuntar(paso, "inicio")
        parada = True  # aunque falle a medias, la vuelta atrás vuelve a arrancar la aplicación
        diario.apuntar(paso, "ok", parar_aplicacion(ajustes, raiz))
        paso = "copia"
        diario.apuntar(paso, "inicio")
        tocados = sorted(r for r in set(anteriores) | set(nuevos) if not _es_protegido(r, protegidos))
        copia["ficheros"] = str(carpeta / "ficheros-antes.tar.gz")
        copia["no_existian"] = copiar_ficheros(raiz, tocados, Path(copia["ficheros"]))
        copia["base"] = copia_de_base(modo, raiz, carpeta / "base")
        diario.apuntar(paso, "ok", f"{len(tocados) - len(copia['no_existian'])} ficheros y base en {copia['base']}")
        paso = "instalacion"
        diario.apuntar(paso, "inicio")
        cuenta = instalar_ficheros(raiz, carpeta / "extraido", nuevos, anteriores, protegidos)
        diario.apuntar(paso, "ok", f"{cuenta['escritos']} escritos, {cuenta['borrados']} retirados")
        for paso, accion in (("migracion", lambda: migrar(ajustes, raiz)),
                             ("reinicio", lambda: reiniciar(ajustes, raiz, trabajo)),
                             ("salud", lambda: comprobar_salud(ajustes))):
            diario.apuntar(paso, "inicio")
            diario.apuntar(paso, "ok", accion())
    except Exception as e:  # vuelta atrás automática
        logging.getLogger(__name__).warning("actualizar: paso %s fallido", paso, exc_info=True)
        diario.apuntar(paso, "fallo", str(e))
        bien = _volver_atras(diario, ajustes, raiz, trabajo, copia) if parada else True
        return diario.terminar("revertida" if bien else "fallida_sin_revertir", paso=paso, motivo=str(e), **datos)

    historial = list(instalada.get("historial") or []) + [{"desde": instalada["version"], "hasta": destino,
                                                           "codigo": orden.get("codigo"), "fecha": ahora()}]
    (trabajo / INSTALADA).write_text(json.dumps({"version": destino, "ficheros": nuevos, "fecha": ahora(),
                                                 "codigo": orden.get("codigo"), "historial": historial},
                                                ensure_ascii=False, indent=2), encoding="utf-8")
    shutil.rmtree(carpeta / "extraido", ignore_errors=True)
    podar_copias(trabajo, aj.entero(ajustes, "ACTUALIZACIONES_COPIAS_CONSERVAR"))
    return diario.terminar("completada", **datos)


def podar_copias(trabajo: Path, conservar: int) -> None:
    """Las copias previas (con datos personales: misma protección que la base) de las `conservar` últimas."""
    raiz = trabajo / "solicitudes"
    if conservar <= 0 or not raiz.is_dir():
        return
    con_copia = sorted((d for d in raiz.iterdir() if (d / "ficheros-antes.tar.gz").exists()),
                       key=lambda d: d.stat().st_mtime, reverse=True)
    for vieja in con_copia[conservar:]:
        (vieja / "ficheros-antes.tar.gz").unlink(missing_ok=True)
        shutil.rmtree(vieja / "base", ignore_errors=True)
        shutil.rmtree(vieja / "descarga", ignore_errors=True)


def aplicar_pendientes(raiz: Path, ajustes: Mapping) -> list[dict]:
    """Aplica, de una en una y con bloqueo, las órdenes que esperan (lo llama `scripts/actualizar.py`)."""
    trabajo = carpeta_de_trabajo(raiz, ajustes)
    resultados = []
    with Bloqueo(trabajo):
        for orden in ordenes_pendientes(trabajo):
            resultados.append(aplicar(raiz, ajustes, orden))
    return resultados
