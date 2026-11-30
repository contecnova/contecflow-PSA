"""30-11-2026: la migración 116 importaba `app.services.service_desk.kb_vectores`, que la 226 retiró.
En una base que aún no tenía la 116 (el Postgres de Docker), `alembic upgrade head` caía con
ModuleNotFoundError. Las bases ya migradas no lo notaban.

Vigila que todo lo que una migración importa de `app` siga existiendo. Mejor aún: que la
migración no dependa de servicios (copiar la lógica dentro, como hace ya la 116).
"""
import importlib
import re
from pathlib import Path

VERSIONES = Path(__file__).resolve().parents[1] / "alembic" / "versions"
_FROM = re.compile(r"^\s*from\s+(app(?:\.\w+)+)\s+import\s+\(?([\w, \n]+?)\)?\s*$", re.M)
_IMPORT = re.compile(r"^\s*import\s+(app(?:\.\w+)+)", re.M)


def test_las_migraciones_solo_importan_lo_que_existe():
    malos = []
    for f in sorted(VERSIONES.glob("*.py")):
        src = f.read_text(encoding="utf-8")
        for m in _IMPORT.finditer(src):
            try:
                importlib.import_module(m.group(1))
            except Exception as e:  # noqa: BLE001
                malos.append(f"{f.name}: import {m.group(1)} -> {e!r}"[:200])
        for m in _FROM.finditer(src):
            modulo = m.group(1)
            try:
                mod = importlib.import_module(modulo)
            except Exception as e:  # noqa: BLE001
                malos.append(f"{f.name}: from {modulo} -> {e!r}"[:200])
                continue
            for nombre in (x.strip().split(" as ")[0] for x in m.group(2).split(",") if x.strip()):
                if hasattr(mod, nombre):
                    continue
                try:
                    importlib.import_module(f"{modulo}.{nombre}")
                except Exception:  # noqa: BLE001
                    malos.append(f"{f.name}: from {modulo} import {nombre} (no existe)")
    assert not malos, "Migraciones que importan cosas retiradas:\n" + "\n".join(malos)
