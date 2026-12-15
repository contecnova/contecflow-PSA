"""UAT (docs/uat/): matriz rol × pantalla generada del código y cobertura de rutas.

Uso:
    python scripts/uat_cobertura.py            # escribe la matriz en 01_roles_y_accesos.md y lista lo no cubierto
    python scripts/uat_cobertura.py --solo-ver # no escribe nada; solo informa

- La matriz sale de las dos únicas fuentes de verdad de los permisos: `frontend/src/permisos/navegacion.ts`
  (qué capacidad abre cada ruta) y `app/core/capacidades.py` (qué roles base tienen cada capacidad). Se escribe entre
  las marcas `<!-- matriz:inicio -->` y `<!-- matriz:fin -->`; el resto del fichero no se toca.
- Cobertura: rutas declaradas en `navegacion.ts` que no cita ningún caso (`**Ruta:** \\`/...\\``) en `docs/uat/*.md`.

No es un test ni bloquea nada (decisión del usuario: sin vigilantes nuevos); se ejecuta antes de una entrega.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

NAVEGACION = RAIZ / "frontend" / "src" / "permisos" / "navegacion.ts"
UAT = RAIZ / "docs" / "uat"
MATRIZ = UAT / "01_roles_y_accesos.md"
INICIO, FIN = "<!-- matriz:inicio -->", "<!-- matriz:fin -->"


def rutas_declaradas() -> list[tuple[str, str | None]]:
    """(patrón, capacidad) de cada ruta de `RUTAS`, en orden de declaración."""
    texto = NAVEGACION.read_text(encoding="utf-8")
    cuerpo = texto.split("export const RUTAS", 1)[1].split("\n]\n", 1)[0]
    salida: list[tuple[str, str | None]] = []
    for m in re.finditer(r"\.\.\.con\((undefined|'([^']+)'),\s*\[(.*?)\]\)", cuerpo, re.S):
        capacidad = m.group(2)
        for patron in re.findall(r"'(/[^']*)'", m.group(3)):
            salida.append((patron, capacidad))
    return salida


def matriz(rutas: list[tuple[str, str | None]]) -> str:
    from app.core.capacidades import CAPACIDADES, ROLES

    cab = "| Ruta | Capacidad | " + " | ".join(ROLES) + " | superadmin |"
    sep = "|" + "---|" * (len(ROLES) + 3)
    filas = [cab, sep]
    for patron, cap in rutas:
        roles = ROLES if cap is None else CAPACIDADES[cap].roles
        marcas = " | ".join("✅" if r in roles else "⛔" for r in ROLES)
        filas.append(f"| `{patron}` | {cap or '— (con sesión)'} | {marcas} | ✅ |")
    return "\n".join(filas)


def rutas_citadas() -> set[str]:
    citadas: set[str] = set()
    for f in UAT.glob("*.md"):
        for linea in f.read_text(encoding="utf-8").splitlines():
            if "**Ruta:**" in linea:
                citadas.update(re.findall(r"`(/[^`\s]*)`", linea))
    return citadas


def cubierta(patron: str, citadas: set[str]) -> bool:
    if patron in citadas:
        return True
    rx = re.compile("^" + re.sub(r":[^/]+", "[^/]+", patron) + "$")
    return any(rx.match(c) for c in citadas)


def main() -> int:
    solo_ver = "--solo-ver" in sys.argv
    rutas = rutas_declaradas()
    if not solo_ver and MATRIZ.exists():
        texto = MATRIZ.read_text(encoding="utf-8")
        if INICIO in texto and FIN in texto:
            antes, resto = texto.split(INICIO, 1)
            _, despues = resto.split(FIN, 1)
            MATRIZ.write_text(f"{antes}{INICIO}\n{matriz(rutas)}\n{FIN}{despues}", encoding="utf-8")
            print(f"Matriz escrita: {len(rutas)} rutas.")
    citadas = rutas_citadas()
    sin = [p for p, _ in rutas if not cubierta(p, citadas)]
    print(f"Rutas declaradas: {len(rutas)} · con algún caso: {len(rutas) - len(sin)} · sin caso: {len(sin)}")
    for p in sin:
        print(f"  sin caso: {p}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
