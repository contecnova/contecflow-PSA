"""Lockfiles de Python con hashes (PENDIENTE 9, 04-12-2026).

Cada `requirements*.txt` (lo que se pide) tiene su `requirements*.lock` (lo que se instala): todas las dependencias,
también las indirectas, fijadas y con sus hashes, para Linux y Windows a la vez (`--universal`). Docker y los
lanzadores instalan con `pip install --require-hashes -r <fichero>.lock`: un paquete cambiado en el índice o una
dependencia indirecta nueva no entra sin que se vea en el lock.

Uso:
    python scripts/bloquear_dependencias.py              # regenera manteniendo las versiones ya bloqueadas
    python scripts/bloquear_dependencias.py --actualizar # deja subir las indirectas (revisar el diff)
    python scripts/bloquear_dependencias.py --comprobar  # falla si un .txt y su .lock no casan (sin red)

Necesita `uv` (https://docs.astral.sh/uv/) solo para generar; instalar no lo necesita.
"""
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
#: En este orden: los extras se resuelven sobre lo ya bloqueado de la base (mismas versiones compartidas).
FICHEROS = ("requirements", "requirements-ml", "requirements-documentos", "requirements-release")
PYTHON = "3.12"
_PIN = re.compile(r"^([A-Za-z0-9_.\-]+)(?:\[[^\]]*\])?==([^\s;#\\]+)")


def _nombre(n: str) -> str:
    return re.sub(r"[-_.]+", "-", n).lower()


def pines(ruta: Path) -> dict[str, str]:
    salida: dict[str, str] = {}
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        m = _PIN.match(linea.strip())
        if m:
            salida[_nombre(m.group(1))] = m.group(2)
    return salida


def _misma_version(a, b) -> bool:
    """`8.0` y `8.0.0` son la misma versión (PEP 440)."""
    if a is None or b is None:
        return a == b
    try:
        from packaging.version import Version
        return Version(a) == Version(b)
    except Exception:  # noqa: BLE001  sin `packaging` o versión rara: texto
        return a == b


def comprobar() -> list[str]:
    """Cada versión fijada en un `.txt` está igual en su `.lock`, y el lock lleva hashes."""
    errores: list[str] = []
    for base in FICHEROS:
        txt, lock = RAIZ / f"{base}.txt", RAIZ / f"{base}.lock"
        if not txt.exists():
            continue
        if not lock.exists():
            errores.append(f"falta {lock.name}")
            continue
        bloqueado = pines(lock)
        for nombre, version in pines(txt).items():
            if not _misma_version(bloqueado.get(nombre), version):
                errores.append(f"{txt.name}: {nombre}=={version} y {lock.name} tiene {bloqueado.get(nombre)}")
        texto = lock.read_text(encoding="utf-8")
        if texto.count("==") and texto.count("--hash=sha256:") < texto.count("=="):
            errores.append(f"{lock.name}: hay paquetes sin hash")
    return errores


def _limpiar(texto: str, base: str) -> str:
    texto = re.sub(r",? ?-c [^\s,]*\.(?:txt|lock)(?=[,\n])", "", texto)
    texto = re.sub(r"(# via [^\n]*?),\s*$", r"\1", texto, flags=re.M)
    texto = re.sub(r"\n\s*# via\s*(?=\n)", "", texto)
    cabecera = (f"# Dependencias fijadas con hashes (PENDIENTE 9, 04-12-2026). NO editar a mano: se genera con\n"
                f"#   python scripts/bloquear_dependencias.py\n"
                f"# a partir de {base}.txt. Se instala con `pip install --require-hashes -r {base}.lock`.\n")
    return cabecera + texto


def generar(actualizar: bool, extra: list[Path] | None = None) -> None:
    uv = shutil.which("uv")
    if not uv:
        sys.exit("Falta `uv` para generar los lockfiles (https://docs.astral.sh/uv/).")
    for base in FICHEROS:
        txt, lock = RAIZ / f"{base}.txt", RAIZ / f"{base}.lock"
        if not txt.exists():
            continue
        restricciones = list(extra or [])
        if not actualizar and lock.exists():
            restricciones.append(lock)
        # Todo se instala en el mismo entorno: cada extra se resuelve sobre los lockfiles anteriores.
        for anterior in FICHEROS[:FICHEROS.index(base)]:
            if (RAIZ / f"{anterior}.lock").exists():
                restricciones.append(RAIZ / f"{anterior}.lock")
        # Lo fijado a mano en los .txt manda: un pin subido en el .txt no lo frena la versión del lock anterior.
        pedidos: dict[str, str] = {}
        for b in FICHEROS:
            if (RAIZ / f"{b}.txt").exists():
                pedidos.update(pines(RAIZ / f"{b}.txt"))
        fijas: dict[str, str] = {}
        for r in restricciones:
            for nombre, version in pines(r).items():
                if nombre not in pedidos or _misma_version(pedidos[nombre], version):
                    fijas.setdefault(nombre, version)
        with tempfile.TemporaryDirectory() as tmp:
            salida = Path(tmp) / "salida.lock"
            restr = Path(tmp) / "restricciones.txt"
            restr.write_text("".join(f"{n}=={v}\n" for n, v in sorted(fijas.items())), encoding="utf-8")
            orden = [uv, "pip", "compile", str(txt), "--universal", "--python-version", PYTHON, "--generate-hashes",
                     "--native-tls", "--annotation-style", "line", "--no-header", "-o", str(salida), "-c", str(restr)]
            print(f"- {lock.name}")
            subprocess.run(orden, check=True, cwd=RAIZ)
            lock.write_text(_limpiar(salida.read_text(encoding="utf-8"), base), encoding="utf-8", newline="\n")


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--actualizar", action="store_true", help="dejar subir las dependencias indirectas")
    p.add_argument("--comprobar", action="store_true", help="solo comprobar que .txt y .lock casan")
    p.add_argument("-c", "--restriccion", action="append", type=Path, default=[],
                   help="restricciones extra (p. ej. `pip freeze` del entorno probado)")
    a = p.parse_args()
    if not a.comprobar:
        generar(a.actualizar, a.restriccion)
    errores = comprobar()
    for e in errores:
        print("NO", e)
    if not errores:
        print("OK: lockfiles al dia")
    return 1 if errores else 0


if __name__ == "__main__":
    raise SystemExit(main())
