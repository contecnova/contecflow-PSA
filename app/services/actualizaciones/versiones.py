"""Versiones del producto y política N-1 (docs/DECISIONES.md §4). Solo biblioteca estándar.

Formato de `scripts/release.py`: `vMAYOR.MENOR.PARCHE` con sufijo opcional de prepublicación (`-rc.1`).

Política N-1:
- la instalación nunca puede quedar a más de una versión mayor de la última publicada;
- si hay que saltar varias, se pasa por **cada** versión mayor intermedia (con la 5 publicada y la 3 instalada,
  primero a la 4): los destinos permitidos son las versiones posteriores de la misma mayor y las de la mayor
  siguiente, nunca más allá;
- el paso recomendado es la última de la mayor siguiente si existe; si no, la última de la misma mayor.
"""
from __future__ import annotations

import re
from typing import Iterable, Optional

class VersionNoValida(Exception):
    """Texto que no tiene el formato de versión (fallo de configuración, no de quien usa la pantalla)."""


PATRON = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)(?:-([0-9A-Za-z.]+))?$")


def analizar(texto: str) -> Optional[tuple]:
    """Clave de orden de una versión (o None si no tiene el formato). Una prepublicación va antes que la final."""
    m = PATRON.match((texto or "").strip())
    if not m:
        return None
    mayor, menor, parche, pre = int(m.group(1)), int(m.group(2)), int(m.group(3)), m.group(4)
    partes_pre = tuple((0, int(p), "") if p.isdigit() else (1, 0, p) for p in pre.split(".")) if pre else ()
    return (mayor, menor, parche, 0 if pre else 1, partes_pre)


def normalizar(texto: str) -> str:
    """`1.4.0` → `v1.4.0` (lo que se muestra y se guarda)."""
    t = (texto or "").strip()
    return t if t.startswith("v") else f"v{t}"


def mayor(texto: str) -> int:
    clave = analizar(texto)
    if clave is None:
        raise VersionNoValida(texto)
    return clave[0]


def es_prepublicacion(texto: str) -> bool:
    clave = analizar(texto)
    return bool(clave and clave[3] == 0)


def ordenar(versiones: Iterable[str]) -> list[str]:
    """Versiones válidas, de la más antigua a la más reciente (sin repetir)."""
    validas = {normalizar(v) for v in versiones if analizar(v)}
    return sorted(validas, key=analizar)


def plan(instalada: str, publicadas: Iterable[str]) -> dict:
    """Qué se puede instalar desde `instalada` con la política N-1.

    Devuelve `permitidas` (destinos válidos, de más antigua a más reciente), `recomendada`, `ultima` publicada,
    `mayores_intermedias` (las que faltan por recorrer hasta la última), `hay_nueva`, `fuera_de_n1`
    (la instalación está a más de una versión mayor de la última: actualizar es obligatorio) y `pasos_hasta_la_ultima`.
    """
    actual = analizar(instalada)
    if actual is None:
        raise VersionNoValida(instalada)
    todas = ordenar(publicadas)
    posteriores = [v for v in todas if analizar(v) > actual]
    m = actual[0]
    permitidas = [v for v in posteriores if mayor(v) in (m, m + 1)]
    de_la_siguiente = [v for v in permitidas if mayor(v) == m + 1]
    recomendada = (de_la_siguiente or permitidas or [None])[-1]
    ultima = todas[-1] if todas else None
    mayor_ultima = mayor(ultima) if ultima else m
    intermedias = sorted({mayor(v) for v in posteriores if m < mayor(v) < mayor_ultima})
    return {
        "instalada": normalizar(instalada),
        "ultima": ultima,
        "permitidas": permitidas,
        "recomendada": recomendada,
        "hay_nueva": bool(posteriores),
        "fuera_de_n1": mayor_ultima - m > 1,
        "mayores_intermedias": intermedias,
        "pasos_hasta_la_ultima": max(mayor_ultima - m, 1 if posteriores else 0),
    }


def destino_permitido(instalada: str, destino: str, publicadas: Iterable[str]) -> bool:
    """`destino` es una versión publicada y la política N-1 deja ir a ella desde `instalada`."""
    if not analizar(destino):
        return False
    return normalizar(destino) in plan(instalada, publicadas)["permitidas"]
