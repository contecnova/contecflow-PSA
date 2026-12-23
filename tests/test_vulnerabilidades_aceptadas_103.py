"""PENDIENTE 103 (22-12-2026): vulnerabilidades de dependencias aceptadas con motivo.

Una aceptación solo vale si tiene motivo, caduca como mucho a 90 días de aceptarse, la versión aceptada es la del
lock y el código vulnerable (`sin_uso`) no aparece en `app/` ni `scripts/`. Si algo de eso deja de cumplirse, este
test falla y la aceptación hay que revisarla (no ampliarla sin más).
"""
from __future__ import annotations

import re
from datetime import date, timedelta
from pathlib import Path

from scripts.vulnerabilidades_aceptadas import FICHERO, argumentos_pip_audit, cargar, ids_vigentes

RAIZ = Path(__file__).resolve().parent.parent
_MAX_DIAS = 90
_CAMPOS = ("id", "paquete", "version", "resumen", "motivo", "sin_uso", "aceptada_el", "revisar_antes")


def _version_en_lock(paquete: str) -> str | None:
    m = re.search(rf"^{re.escape(paquete)}==([^\s\\]+)", (RAIZ / "requirements.lock").read_text(encoding="utf-8"),
                  re.MULTILINE | re.IGNORECASE)
    return m.group(1) if m else None


def _usos(nombre: str) -> list[str]:
    patron = re.compile(rf"\b{re.escape(nombre)}\b")
    encontrados = []
    for carpeta in ("app", "scripts"):
        for f in (RAIZ / carpeta).rglob("*.py"):
            if f.name == "vulnerabilidades_aceptadas.py":
                continue
            if patron.search(f.read_text(encoding="utf-8", errors="ignore")):
                encontrados.append(str(f.relative_to(RAIZ)))
    return encontrados


def test_cada_aceptacion_esta_completa_y_caduca_pronto():
    assert FICHERO.exists()
    for v in cargar():
        faltan = [c for c in _CAMPOS if not v.get(c)]
        assert not faltan, f"{v.get('id')}: faltan {faltan}"
        assert len(v["motivo"]) >= 30, f"{v['id']}: motivo demasiado corto"
        aceptada, revisar = date.fromisoformat(v["aceptada_el"]), date.fromisoformat(v["revisar_antes"])
        assert aceptada < revisar <= aceptada + timedelta(days=_MAX_DIAS), \
            f"{v['id']}: revisar_antes ha de caer en los {_MAX_DIAS} días siguientes a aceptarla"


def test_la_version_aceptada_es_la_del_lock():
    for v in cargar():
        en_lock = _version_en_lock(v["paquete"])
        assert en_lock is not None, f"{v['id']}: {v['paquete']} ya no está en requirements.lock: quitar la aceptación"
        assert en_lock == v["version"], \
            f"{v['id']}: el lock tiene {v['paquete']}=={en_lock}; revisar si la nueva versión la corrige y quitarla"


def test_el_codigo_vulnerable_no_se_usa():
    for v in cargar():
        for nombre in v["sin_uso"]:
            usos = _usos(nombre)
            assert not usos, f"{v['id']}: «{nombre}» se usa en {usos}: la aceptación deja de valer"


def test_solo_se_ignoran_las_vigentes():
    v = cargar()[0]
    revisar = date.fromisoformat(v["revisar_antes"])
    assert v["id"] in ids_vigentes(revisar)
    assert v["id"] not in ids_vigentes(revisar + timedelta(days=1))
    assert argumentos_pip_audit(revisar)[:2] == ["--ignore-vuln", v["id"]]
    assert argumentos_pip_audit(revisar + timedelta(days=1)) == []
