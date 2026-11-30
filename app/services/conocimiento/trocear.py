"""Troceado de bloques en fragmentos para el índice, sin perder de dónde sale cada uno.

Reglas (tamaño y solape por empresa: `CONOCIMIENTO_FRAGMENTO_CARACTERES`/`_SOLAPE`):

- Se juntan párrafos seguidos hasta el tamaño; un fragmento **no cruza página ni hoja** (la cita
  dice una sola página u hoja). Su ubicación es la de su primer párrafo.
- Un párrafo más largo que el tamaño se parte por frases (y, si una frase sola no cabe, a cortes
  fijos), con el solape entre trozos para no perder el contexto del corte.
- Tope de fragmentos por fuente (`CONOCIMIENTO_FRAGMENTOS_MAX`): lo que pase no se indexa y el
  estado lo dice (`truncado`).
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from typing import Iterable, Optional

from app.services.conocimiento.extraer import Bloque


@dataclass
class Trozo:
    texto: str
    orden: int
    pagina: Optional[int] = None
    parrafo: Optional[int] = None
    hoja: Optional[str] = None
    segundo_ini: Optional[float] = None     # F5: medios (del primer segmento al último)
    segundo_fin: Optional[float] = None

    @property
    def huella(self) -> str:
        return huella(self.texto)


def huella(texto: str) -> str:
    return hashlib.sha256((texto or "").encode("utf-8")).hexdigest()


_FIN_DE_FRASE = re.compile(r"(?<=[.!?。！？;:])\s+")


def _partir(texto: str, tam: int, solape: int) -> list[str]:
    """Un texto largo en trozos de como mucho `tam` caracteres, por frases y con solape."""
    frases = [f for f in _FIN_DE_FRASE.split(texto) if f]
    piezas: list[str] = []
    actual = ""
    for f in frases:
        while len(f) > tam:                          # frase sin cortes: a trozos fijos
            if actual:
                piezas.append(actual)
                actual = ""
            piezas.append(f[:tam])
            f = f[max(1, tam - solape):]
        if actual and len(actual) + 1 + len(f) > tam:
            piezas.append(actual)
            cola = actual[-solape:] if solape else ""
            actual = f"{cola} {f}".strip() if cola and len(cola) + 1 + len(f) <= tam else f
        else:
            actual = f"{actual} {f}".strip()
    if actual:
        piezas.append(actual)
    return piezas


def trocear(bloques: Iterable[Bloque], tam: int, solape: int, maximo: int) -> tuple[list[Trozo], bool]:
    """`(fragmentos, truncado)`."""
    trozos: list[Trozo] = []
    actual: list[str] = []
    inicio: Optional[Bloque] = None
    ultimo: Optional[Bloque] = None
    cortado = False

    def emitir() -> None:
        nonlocal actual, inicio, ultimo
        if actual and inicio is not None:
            fin = (ultimo or inicio).segundo_fin
            trozos.append(Trozo("\n".join(actual), len(trozos), inicio.pagina, inicio.parrafo, inicio.hoja,
                                inicio.segundo_ini, fin if fin is not None else inicio.segundo_ini))
        actual, inicio, ultimo = [], None, None

    for b in bloques:
        texto = (b.texto or "").strip()
        if not texto:
            continue
        if inicio is not None and (b.pagina != inicio.pagina or b.hoja != inicio.hoja):
            emitir()
        if len(texto) > tam:
            emitir()
            for pieza in _partir(texto, tam, solape):
                trozos.append(Trozo(pieza, len(trozos), b.pagina, b.parrafo, b.hoja, b.segundo_ini, b.segundo_fin))
            continue
        largo = sum(len(x) + 1 for x in actual)
        if actual and largo + len(texto) > tam:
            anterior = actual[-1]
            emitir()
            if solape and len(anterior) <= solape and len(anterior) + 1 + len(texto) <= tam:
                # El párrafo anterior entero como solape, si es corto (contexto de un título).
                actual, inicio = [anterior], b
        if inicio is None:
            inicio = b
        ultimo = b
        actual.append(texto)
        if len(trozos) >= maximo:
            cortado = True
            break
    emitir()
    return trozos[:maximo], cortado or len(trozos) > maximo
