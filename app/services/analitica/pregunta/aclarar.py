"""¿Hay que preguntar antes de contestar? (docs/MOTOR_ANALITICO.md §11.4).

Una pregunta mal entendida no da un error: da un número. Pero repreguntar siempre es un
interrogatorio. Por eso:

- Se pregunta solo si el planificador dice que no está clara (`accion = "aclarar"` o
  `claridad` por debajo de `ANALITICA_UMBRAL_CLARIDAD`; 0 = nunca) **y** trae dudas
  concretas. Sin dudas no se para: «no está clara» sin decir qué falta es peor que contestar.
- Las dudas con opciones van primero (se contestan pulsando) y como mucho tres.
- Las opciones son respuestas, no preguntas: se les quitan los signos de interrogación.
- Si la conversación ya contestó una aclaración, el planificador la ve en la memoria.

La persona contesta mandando otra pregunta en la misma conversación (o las opciones en
`aclaraciones`): se pega a la pregunta original y se vuelve a planificar.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

MAX_DUDAS = 3
MAX_OPCIONES = 6


@dataclass
class Aclaracion:
    hay_que_preguntar: bool = False
    claridad: int = 10
    motivo: str = ""
    preguntas: list = field(default_factory=list)   # [{"texto", "opciones": [...]}]

    def como_dict(self) -> dict:
        return {"claridad": self.claridad, "motivo": self.motivo, "preguntas": self.preguntas}


def _como_respuesta(opcion: Any) -> str:
    if not isinstance(opcion, (str, int, float)) or isinstance(opcion, bool):
        return ""
    return str(opcion).strip().strip("¿?？").strip()[:120]


def leer_dudas(crudas: Any) -> list[dict]:
    if not isinstance(crudas, list):
        return []
    salida = []
    for fila in crudas:
        if not isinstance(fila, dict):
            continue
        texto = str(fila.get("texto") or "").strip()[:300]
        if not texto:
            continue
        opciones = [o for o in (_como_respuesta(x) for x in (fila.get("opciones") or [])) if o][:MAX_OPCIONES]
        salida.append({"texto": texto, "opciones": opciones})
    salida.sort(key=lambda d: 0 if d["opciones"] else 1)
    return salida[:MAX_DUDAS]


def evaluar(plan: dict, umbral: int) -> Aclaracion:
    """El veredicto a partir del JSON del planificador. Nunca lanza."""
    try:
        claridad = max(0, min(10, int(plan.get("claridad", 10))))
    except (TypeError, ValueError):
        claridad = 10
    datos = plan.get("aclaracion") if isinstance(plan.get("aclaracion"), dict) else {}
    dudas = leer_dudas(datos.get("preguntas"))
    pide = plan.get("accion") == "aclarar" or claridad < umbral
    return Aclaracion(hay_que_preguntar=bool(umbral > 0 and pide and dudas), claridad=claridad,
                      motivo=str(datos.get("motivo") or "")[:300], preguntas=dudas)


def pregunta_con_aclaraciones(pregunta: str, aclaraciones: list[str]) -> str:
    """La pregunta con las opciones elegidas pegadas detrás (lo que vuelve a planificarse)."""
    limpias = [a.strip() for a in aclaraciones or [] if isinstance(a, str) and a.strip()]
    if not limpias:
        return pregunta
    return f"{pregunta.strip()} ({'; '.join(limpias)})"
