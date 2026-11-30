"""Versión de una métrica: su HUELLA, no un contador (docs/MOTOR_ANALITICO.md §4).

La huella se calcula de lo que define el SQL compuesto (expresión, entidad base,
dimensiones, filtros por defecto, grano, handler), así que no se puede olvidar subirla.
NO entran la etiqueta ni la descripción: corregir una errata no invalida los recibos.
Viaja en cada recibo: tres meses después se puede comprobar si la definición es la misma
y, si no, qué cambió (`diferencias`).
"""
from __future__ import annotations

import hashlib
import json
from typing import Any

_LONGITUD = 16


def campos_versionados(d: Any) -> dict[str, Any]:
    return {
        "clave": str(getattr(d, "clave", "")),
        "tipo": str(getattr(d, "tipo", "declarativa") or "declarativa"),
        "expresion": str(getattr(d, "expresion", "") or ""),
        "entidad_base": getattr(d, "entidad_base", None),
        "grano": getattr(d, "grano", None),
        "handler": getattr(d, "handler", None),
        "dimensiones": sorted(str(x) for x in (getattr(d, "dimensiones", None) or [])),
        "filtros_defecto": {str(k): v for k, v in sorted((getattr(d, "filtros_defecto", None) or {}).items())},
    }


def version_de(d: Any) -> str:
    canonico = json.dumps(campos_versionados(d), sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonico.encode()).hexdigest()[:_LONGITUD]


def diferencias(anterior: dict[str, Any], actual: dict[str, Any]) -> dict[str, Any]:
    return {c: {"antes": anterior.get(c), "ahora": actual.get(c)}
            for c in sorted(set(anterior) | set(actual)) if anterior.get(c) != actual.get(c)}
