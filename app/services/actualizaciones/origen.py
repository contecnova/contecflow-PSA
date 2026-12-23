"""Versiones publicadas de verdad (docs/DECISIONES.md §4, «Origen y vistas»). Solo biblioteca estándar.

Dos orígenes, según `ACTUALIZACIONES_ORIGEN`:

- **GitHub Releases** (`https://api.github.com/repos/<dueño>/<repo>/releases`, o cualquier API compatible): cada
  publicación con su etiqueta, fecha, notas (el cuerpo) y los activos `MANIFIESTO.json`, `MANIFIESTO.json.sig` y
  `contecflow-<v>.tar.gz`. Con repositorio privado, `ACTUALIZACIONES_TOKEN` (en `.env`, nunca en git).
- **Carpeta** (ruta local o `file://`): una subcarpeta por versión con lo que deja `scripts/release.py publicar` en
  `versiones/<v>/` (más `NOTAS.md` si se quieren notas). Sirve para instalaciones sin salida a internet (se copia la
  carpeta de la versión) y para la prueba de punta a punta.

Las borradores y, salvo `ACTUALIZACIONES_PREPUBLICACIONES=1`, las prepublicaciones no cuentan.
"""
from __future__ import annotations

import json
import os
import shutil
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Optional

from app.services.actualizaciones import versiones as ver

MANIFIESTO = "MANIFIESTO.json"
FIRMA = "MANIFIESTO.json.sig"
NOTAS = "NOTAS.md"


class OrigenNoDisponible(Exception):
    """No se ha podido consultar el origen de las versiones (red, permisos o formato)."""


def paquete_de(version: str) -> str:
    return f"contecflow-{ver.normalizar(version)}.tar.gz"


def _es_carpeta(origen: str) -> bool:
    return origen.startswith("file://") or not origen.lower().startswith(("http://", "https://"))


def _ruta_de(origen: str) -> Path:
    if origen.startswith("file://"):
        # url2pathname (que ya des-escapa) convierte «/C:/…» en «C:\…» en Windows; Path(«/C:/…») daba «\C:\…».
        return Path(urllib.request.url2pathname(urllib.parse.urlparse(origen).path))
    return Path(origen)


def _cabeceras(token: str, binario: bool = False) -> dict:
    h = {"User-Agent": "contecflow-actualizaciones",
         "Accept": "application/octet-stream" if binario else "application/vnd.github+json"}
    if token:
        h["Authorization"] = f"Bearer {token}"
    return h


def _abrir(url: str, token: str, timeout: float, binario: bool = False):
    # PENDIENTE 70 (ruff S310): solo http(s); `file:` y otros esquemas no llegan a urlopen
    # (las carpetas locales van por `_ruta_de`).
    if urllib.parse.urlparse(url).scheme not in ("https", "http"):
        raise OrigenNoDisponible(f"esquema no permitido: {urllib.parse.urlparse(url).scheme or '—'}")
    peticion = urllib.request.Request(url, headers=_cabeceras(token, binario))  # noqa: S310 - esquema comprobado arriba
    return urllib.request.urlopen(peticion, timeout=timeout)  # noqa: S310 - origen fijado por la plataforma (.env)


def publicadas(origen: str, *, token: str = "", timeout: float = 20, prepublicaciones: bool = False) -> list[dict]:
    """Lista de versiones publicadas (de la más antigua a la más reciente):
    `{version, fecha, notas, activos: {nombre: url}}`."""
    if not origen:
        raise OrigenNoDisponible("no hay origen de versiones configurado (ACTUALIZACIONES_ORIGEN)")
    lista = _de_carpeta(_ruta_de(origen)) if _es_carpeta(origen) else _de_github(origen, token, timeout)
    lista = [p for p in lista if ver.analizar(p["version"])
             and (prepublicaciones or not (ver.es_prepublicacion(p["version"]) or p.get("prepublicacion")))]
    for p in lista:
        p.pop("prepublicacion", None)
    return sorted(lista, key=lambda p: ver.analizar(p["version"]))


def _de_carpeta(carpeta: Path) -> list[dict]:
    if not carpeta.is_dir():
        raise OrigenNoDisponible(f"no existe la carpeta de versiones {carpeta}")
    lista = []
    for sub in sorted(carpeta.iterdir()):
        if not sub.is_dir() or not ver.analizar(sub.name) or not (sub / MANIFIESTO).exists():
            continue
        fecha = ""
        try:
            fecha = json.loads((sub / MANIFIESTO).read_text(encoding="utf-8")).get("fecha", "")
        except (OSError, ValueError):  # motivo: dato opcional ilegible: se ignora
            pass
        notas = (sub / NOTAS).read_text(encoding="utf-8") if (sub / NOTAS).exists() else ""
        activos = {f.name: f.resolve().as_uri() for f in sub.iterdir() if f.is_file()}
        lista.append({"version": ver.normalizar(sub.name), "fecha": fecha, "notas": notas, "activos": activos})
    return lista


def _de_github(url: str, token: str, timeout: float) -> list[dict]:
    lista, pagina = [], 1
    while pagina <= 10:  # 10 × 100 publicaciones: de sobra con dos mayores al año
        sep = "&" if "?" in url else "?"
        try:
            with _abrir(f"{url}{sep}per_page=100&page={pagina}", token, timeout) as r:
                datos = json.loads(r.read().decode("utf-8"))
        except (OSError, ValueError) as e:
            raise OrigenNoDisponible(f"no se pudo consultar {url}: {e}") from e
        if not isinstance(datos, list):
            raise OrigenNoDisponible("la respuesta del origen no es una lista de publicaciones")
        for p in datos:
            if p.get("draft"):
                continue
            activos = {}
            for a in p.get("assets") or []:
                # Con token se baja por la API (vale para repositorios privados); sin él, el enlace público.
                activos[a.get("name", "")] = (a.get("url") if token and a.get("url") else a.get("browser_download_url", ""))
            lista.append({"version": ver.normalizar(p.get("tag_name", "")), "fecha": p.get("published_at") or "",
                          "notas": p.get("body") or "", "activos": activos, "prepublicacion": bool(p.get("prerelease"))})
        if len(datos) < 100:
            break
        pagina += 1
    return lista


def descargar(url: str, destino: Path, *, token: str = "", timeout: float = 60, max_bytes: int = 0) -> int:
    """Baja `url` (http(s) o file://) a `destino`. Devuelve los bytes. Corta si pasa de `max_bytes` (>0)."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    total = 0
    if url.startswith("file://"):
        origen = _ruta_de(url)
        if max_bytes and origen.stat().st_size > max_bytes:
            raise OrigenNoDisponible(f"{origen.name} pasa del tamaño máximo ({max_bytes} bytes)")
        shutil.copyfile(origen, destino)
        return destino.stat().st_size
    try:
        with _abrir(url, token, timeout, binario=True) as r, open(destino, "wb") as f:
            while True:
                bloque = r.read(1 << 20)
                if not bloque:
                    break
                total += len(bloque)
                if max_bytes and total > max_bytes:
                    raise OrigenNoDisponible(f"la descarga pasa del tamaño máximo ({max_bytes} bytes)")
                f.write(bloque)
    except OSError as e:
        raise OrigenNoDisponible(f"no se pudo descargar {os.path.basename(urllib.parse.urlparse(url).path)}: {e}") from e
    return total


def buscar(lista: list[dict], version: str) -> Optional[dict]:
    v = ver.normalizar(version)
    return next((p for p in lista if p["version"] == v), None)
