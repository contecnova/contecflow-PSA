"""Confianza de una respuesta, de 0 a 1 y explicable (docs/MOTOR_ANALITICO.md §11.8).

No mide si el número es correcto: mide cuánto respaldo tiene la respuesta. Cada factor sale
de algo comprobable y viaja con su código (`factores`), así que la pantalla puede decir por
qué sube o baja:

- base por origen: métrica certificada 0,9; métrica en borrador 0,7; SQL del modelo 0,6;
- `ejemplo` validado reutilizado +0,05;
- cada comprobación en `fallo` −0,2 y en `atencion` −0,05 (`vacio` y `gobernada` del SQL
  ya están en la base y no restan otra vez);
- `intentos` de corrección: −0,05 por cada uno.

`fragil` = confianza < 0,5: la pantalla lo avisa («este número es frágil»).
"""
from __future__ import annotations

from typing import Optional

BASE = {"certificada": 0.9, "borrador": 0.7, "sql": 0.6}
UMBRAL_FRAGIL = 0.5
_NO_RESTAN = {"gobernada"}


def calcular(*, accion: str, estado_metrica: Optional[str], checks: list[dict], ejemplo: bool,
             intentos: int) -> dict:
    origen = "sql" if accion == "sql" else ("certificada" if estado_metrica == "certificada" else "borrador")
    valor = BASE[origen]
    factores = [{"codigo": f"base.{origen}", "efecto": round(valor, 2)}]
    if ejemplo:
        valor += 0.05
        factores.append({"codigo": "ejemplo_validado", "efecto": 0.05})
    for c in checks:
        if c["nombre"] in _NO_RESTAN:
            continue
        if c["estado"] == "fallo":
            valor -= 0.2
            factores.append({"codigo": c["codigo"], "efecto": -0.2})
        elif c["estado"] == "atencion":
            valor -= 0.05
            factores.append({"codigo": c["codigo"], "efecto": -0.05})
    if intentos > 0:
        valor -= 0.05 * intentos
        factores.append({"codigo": "intentos_de_correccion", "efecto": round(-0.05 * intentos, 2)})
    valor = round(max(0.0, min(1.0, valor)), 2)
    return {"valor": valor, "fragil": valor < UMBRAL_FRAGIL, "factores": factores}
