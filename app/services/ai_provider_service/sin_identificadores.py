"""Regla de salida común a toda la IA: nunca identificadores a la vista (30-11-2026).

Regla permanente de la herramienta: lo que lee una persona no lleva UUID, ids
internos, campos `*_id` ni nombres técnicos de tablas, vistas, columnas o
claves. La IA (Nexus, NexusAssist, el asistente del portal, los módulos de IA,
los agentes) recibe datos con ids porque las herramientas los necesitan para
encadenar llamadas, así que la prohibición va en las instrucciones de sistema
de TODA llamada de cara a la persona: `call_ai` la añade (despacho.py) salvo
en las llamadas internas (`skip_guardrails=True`: embeddings, sondas).

El motor analítico, además, limpia el texto de salida
(`app/services/analitica/salida/legible.py`, docs/MOTOR_ANALITICO.md §18).
Vigilante: tests/test_sin_ids_a_la_vista.py.
"""
from __future__ import annotations

from typing import Optional

#: Marca para no añadirla dos veces (un prompt que ya la trae, una reentrada).
MARCA = "[sin-identificadores]"

REGLA_SIN_IDENTIFICADORES = (
    f"{MARCA} Output rule (mandatory): never show internal identifiers to the person. "
    "Do not write UUIDs, numeric or hexadecimal ids, fields ending in _id, nor technical names of "
    "tables, views, columns or keys. Refer to every record by its business code and name "
    "(e.g. «PRJ-0001 · Rediseño web», «TCK-00042 · No arranca el portátil») or by the person's name "
    "(e.g. «Ana Torres»); if you only have an id, describe the record by its type "
    "(«a task of the project») instead of quoting the id. If a person's name is not available to "
    "you, use the pseudonym you were given, never the id. "
    "Regla de salida (obligatoria): nunca muestres identificadores internos; usa siempre código y "
    "nombre, o el nombre de la persona (o su seudónimo)."
)


def con_regla(system: Optional[str]) -> str:
    """El prompt de sistema con la regla al final (una sola vez)."""
    if system and MARCA in system:
        return system
    return f"{system}\n\n{REGLA_SIN_IDENTIFICADORES}" if system else REGLA_SIN_IDENTIFICADORES
