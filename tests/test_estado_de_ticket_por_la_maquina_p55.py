"""PENDIENTE 55 [A2]: el estado de un ticket solo cambia por la máquina de estados (`apply_ticket_update` /
`cambiar_estado_por_automatismo`), que deja historial, ciclo de vida, SLA y auditoría encadenada. Antes había 12
escrituras directas de `ticket.status`."""
from __future__ import annotations

import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
_ESCRITURA = re.compile(r"\b(ticket|duplicate|tk|tkt)\.status\s*=[^=]")
#: Con motivo.
PERMITIDAS = {
    # Estado inicial de un ticket que se está creando (aún sin historial que contar).
    "app/services/service_desk/ticket_creation_service.py",
    # Deshacer una espera: vuelve al estado de la instantánea y reconcilia el SLA a mano; deja historial.
    "app/services/service_desk/ticket_ops_service.py",
}


def test_ninguna_escritura_directa_del_estado_de_un_ticket():
    # 10-12-2026 (PENDIENTE 62): `as_posix()`; con `str()` en Windows la ruta llevaba «\\» y no casaba con PERMITIDAS.
    sitios = [f"{p.relative_to(RAIZ).as_posix()}:{n}" for p in (RAIZ / "app").rglob("*.py")
              if p.relative_to(RAIZ).as_posix() not in PERMITIDAS and "models" not in p.parts
              for n, linea in enumerate(p.read_text(encoding="utf-8").splitlines(), 1)
              if _ESCRITURA.search(linea) and not linea.lstrip().startswith("#")]
    assert sitios == [], "usa cambiar_estado_por_automatismo: " + ", ".join(sitios)
