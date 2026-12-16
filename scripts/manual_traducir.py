"""Traduce el manual de usuario: solo las secciones del castellano que han cambiado (docs/MANUAL.md).

    python scripts/manual_traducir.py                        # traduce lo que falte o haya cambiado
    python scripts/manual_traducir.py --comprobar            # no traduce: dice qué falta (sale con 1 si hay algo)
    python scripts/manual_traducir.py --revisada PAGINA en   # una persona da por buena esa traducción
    python scripts/manual_traducir.py --registrar            # apunta las escritas fuera de aquí, sin revisar

El castellano (`frontend/src/manual/contenido/es`) es la fuente. Cada página se parte por sus títulos `##`; de cada
sección se guarda la huella del castellano del que salió su traducción (`huellas.json`), así que cambiar un párrafo
solo retraduce su sección. Traduce el proveedor elegido en la aplicación (ajuste `TRANSLATION_PROVIDER`: la IA
configurada, DeepL o Azure). Sin proveedor no falla nada: la página queda «desfasada» y la pantalla lo avisa.
Lo traducido por una máquina queda «sin revisar» hasta `--revisada`.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Callable

RAIZ = Path(__file__).resolve().parents[1]
MANUAL = RAIZ / "frontend" / "src" / "manual"
DESTINOS = ("en", "zh")
#: Lo que una traducción tiene que conservar tal cual: textos de la pantalla, destinos de enlaces, capturas y avisos.
INTOCABLE = re.compile(r"\{\{[\w.:-]+\}\}|\]\((?:manual|app|portal|captura|https?):[^)]*\)|\[!\w+\]")
Traductor = Callable[[str, str], str]


def secciones(texto: str) -> list[str]:
    """La cabecera y cada `##`, en orden. Unidas dan el texto original."""
    return [s for s in re.split(r"(?m)^(?=## )", texto.replace("\r\n", "\n")) if s]


def huella(seccion: str) -> str:
    return hashlib.sha256(seccion.strip().encode()).hexdigest()[:16]


def conserva_lo_intocable(original: str, traducida: str) -> bool:
    return sorted(INTOCABLE.findall(original)) == sorted(INTOCABLE.findall(traducida))


def pendientes(fuente: str, traducida: str | None, huellas: list[str]) -> list[int]:
    """Las secciones del castellano sin una traducción hecha desde su texto de ahora."""
    actuales = [huella(s) for s in secciones(fuente)]
    if traducida is None or len(secciones(traducida)) != len(huellas):
        return list(range(len(actuales)))
    return [i for i, h in enumerate(actuales) if h not in huellas]


def componer(fuente: str, traducida: str | None, huellas: list[str], idioma: str, traducir: Traductor) -> str:
    """La página traducida: reaprovecha cada sección que no ha cambiado (aunque se haya movido) y traduce el resto."""
    faltan, salida = set(pendientes(fuente, traducida, huellas)), []
    hechas = dict(zip(huellas, secciones(traducida or ""), strict=False))
    for i, original in enumerate(secciones(fuente)):
        nueva = traducir(original, idioma).strip() + "\n\n" if i in faltan else hechas[huella(original)].strip() + "\n\n"
        if not conserva_lo_intocable(original, nueva):
            raise ValueError("la traducción ha cambiado un botón, un enlace o una captura: " + original.splitlines()[0])
        salida.append(nueva)
    return "".join(salida).strip() + "\n"


def _leer_json(ruta: Path) -> dict:
    return json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else {}


def _guardar_json(ruta: Path, datos: dict) -> None:
    ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")


def _anotar(datos: dict, pagina: str, idioma: str, valor) -> None:
    """Pone o quita (None) el valor de una página y un idioma."""
    de_la_pagina = datos.setdefault(pagina, {})
    if valor is None:
        de_la_pagina.pop(idioma, None)
    else:
        de_la_pagina[idioma] = valor
    if not de_la_pagina:
        del datos[pagina]


def _traductor() -> Traductor:
    sys.path.insert(0, str(RAIZ))
    from app.db.session import SessionLocal
    from app.services.traduccion import ajustes
    from app.services.traduccion.proveedores import proveedor_de
    db = SessionLocal()
    proveedor = proveedor_de(db, None, ajustes.proveedor(db, None))

    def traducir(texto: str, idioma: str) -> str:
        return proveedor.traducir([texto], idioma, "es", [[]])[0].texto
    return traducir


def actualizar(carpeta: Path, *, traducir: Traductor | None, avisar=print) -> int:
    """Pone al día todas las páginas. Sin `traducir` solo mira y marca. Devuelve cuántas quedan pendientes."""
    huellas, estado = _leer_json(carpeta / "huellas.json"), _leer_json(carpeta / "estado.json")
    quedan = 0
    for origen in sorted((carpeta / "contenido" / "es").glob("*.md")):
        pagina, fuente = origen.stem, origen.read_text(encoding="utf-8")
        for idioma in DESTINOS:
            destino = carpeta / "contenido" / idioma / origen.name
            previa = destino.read_text(encoding="utf-8") if destino.exists() else None
            conocidas = huellas.get(pagina, {}).get(idioma, [])
            actuales = [huella(s) for s in secciones(fuente)]
            if conocidas == actuales and previa is not None:
                continue
            faltan = pendientes(fuente, previa, conocidas)
            try:
                if traducir is None:
                    raise LookupError(f"{len(faltan)} sección(es) por traducir")
                nueva = componer(fuente, previa, conocidas, idioma, traducir)
            except Exception as exc:  # noqa: BLE001 - una página que falla no detiene las demás
                quedan += 1
                _anotar(estado, pagina, idioma, "desfasada" if previa is not None else None)
                avisar(f"[manual] {pagina} ({idioma}): {exc}")
                continue
            destino.parent.mkdir(parents=True, exist_ok=True)
            destino.write_text(nueva, encoding="utf-8", newline="\n")
            _anotar(huellas, pagina, idioma, actuales)
            if faltan or estado.get(pagina, {}).get(idioma) == "desfasada":
                _anotar(estado, pagina, idioma, "sin_revisar")
            avisar(f"[manual] {pagina} ({idioma}): {len(faltan)} sección(es) traducidas")
    _guardar_json(carpeta / "huellas.json", huellas)
    _guardar_json(carpeta / "estado.json", estado)
    return quedan


def dar_por_revisada(carpeta: Path, pagina: str, idioma: str, *, estado_final: str | None = None) -> None:
    """Una persona responde de que la traducción corresponde al castellano de ahora (sin `estado_final`)."""
    fuente = (carpeta / "contenido" / "es" / f"{pagina}.md").read_text(encoding="utf-8")
    traducida = (carpeta / "contenido" / idioma / f"{pagina}.md").read_text(encoding="utf-8")
    originales, traducidas = secciones(fuente), secciones(traducida)
    if len(originales) != len(traducidas):
        raise SystemExit(f"[manual] {pagina} ({idioma}): {len(traducidas)} secciones y el castellano tiene {len(originales)}")
    for o, t in zip(originales, traducidas, strict=True):
        if not conserva_lo_intocable(o, t):
            raise SystemExit(f"[manual] {pagina} ({idioma}): no coinciden botones, enlaces o capturas en «{o.splitlines()[0]}»")
    huellas, estado = _leer_json(carpeta / "huellas.json"), _leer_json(carpeta / "estado.json")
    _anotar(huellas, pagina, idioma, [huella(s) for s in originales])
    _anotar(estado, pagina, idioma, estado_final)
    _guardar_json(carpeta / "huellas.json", huellas)
    _guardar_json(carpeta / "estado.json", estado)


def registrar(carpeta: Path) -> int:
    """Las traducciones que existen y no constan (las escribió una IA o una persona fuera de aquí): hechas, sin revisar."""
    huellas, nuevas = _leer_json(carpeta / "huellas.json"), 0
    for idioma in DESTINOS:
        for f in sorted((carpeta / "contenido" / idioma).glob("*.md")):
            if idioma not in huellas.get(f.stem, {}):
                dar_por_revisada(carpeta, f.stem, idioma, estado_final="sin_revisar")
                nuevas += 1
    return nuevas


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--comprobar", action="store_true", help="no traduce: dice qué falta")
    p.add_argument("--revisada", nargs=2, metavar=("PAGINA", "IDIOMA"), help="da por buena una traducción")
    p.add_argument("--registrar", action="store_true", help="apunta como «sin revisar» las traducciones escritas fuera")
    a = p.parse_args(argv)
    if a.registrar:
        print(f"[manual] {registrar(MANUAL)} traducción(es) registradas")
        return 0
    if a.revisada:
        dar_por_revisada(MANUAL, *a.revisada)
        return 0
    quedan = actualizar(MANUAL, traducir=None if a.comprobar else _traductor())
    print(f"[manual] {'al día' if not quedan else str(quedan) + ' traducción(es) pendientes'}")
    return 1 if quedan else 0


if __name__ == "__main__":
    sys.exit(main())
