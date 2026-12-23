"""Motor BPMN: simulacion en memoria (`simular`).

Sale de `bpmn_engine.py` (PENDIENTE 156); se importa desde alli.
"""
from __future__ import annotations

from typing import Optional




from app.services.bpmn_motor.definicion import (
    AUTOMATICOS, Nodo, Grafo, leer,
    cumple,
)


# ── Simulacion ──────────────────────────────────────────────────────────────

class _Simulacion:
    """El recorrido en memoria de `simular`: la cola de fichas, las uniones que esperan y la salida."""

    def __init__(self, g: Grafo, salida: dict, variables: dict, decisiones: dict, max_pasos: int):
        self.g, self.salida, self.variables, self.decisiones = g, salida, variables, decisiones
        self.max_pasos = max_pasos
        self.cola: list[tuple[str, Optional[str]]] = [(g.inicio, None)]
        self.uniones: dict[str, set] = {}
        self.pasos = 0

    def anotar(self, n: Nodo) -> None:
        self.salida["path"].append({"element_id": n.id, "name": n.nombre, "type": n.tipo})

    def salir(self, n: Nodo, flujos=None) -> None:
        for f in (n.salidas if flujos is None else flujos):
            self.cola.append((self.g.flujos[f].destino, f))

    def _pedidas(self, n: Nodo) -> list:
        """Decisión manual (o forzada en `decisiones`): lo pedido que sale de `n`, o el defecto o la primera."""
        pedido = self.decisiones.get(n.id)
        elegidas = [f for f in (pedido if isinstance(pedido, list) else [pedido]) if f in n.salidas]
        return elegidas or [n.defecto or n.salidas[0]]

    def _por_condicion(self, n: Nodo) -> list:
        flujos = self.g.flujos
        elegidas = [f for f in n.salidas if f != n.defecto and flujos[f].condicion
                    and cumple(flujos[f].condicion, self.variables)]
        return elegidas or ([n.defecto] if n.defecto else [])

    def elegir(self, n: Nodo) -> None:
        if len(n.salidas) <= 1:
            self.salir(n)
            return
        elegidas = self._pedidas(n) if n.decision or n.id in self.decisiones else self._por_condicion(n)
        if n.tipo == "exclusiveGateway":
            elegidas = elegidas[:1]
        if not elegidas:
            self.salida["error"] = "no_route"
            return
        self.salir(n, elegidas)

    def vivo_dentro(self, ambito: str) -> bool:
        g = self.g
        return any(g.dentro(c, ambito) for c, _ in self.cola) or any(g.dentro(u, ambito) for u in self.uniones)

    def llegar_a_union(self, n: Nodo, flujo: Optional[str]) -> None:
        self.uniones.setdefault(n.id, set()).add(flujo)
        if n.tipo == "parallelGateway" and set(n.entradas) <= self.uniones[n.id]:
            self.uniones.pop(n.id)
            self.anotar(n)
            self.salir(n)
        elif n.tipo == "inclusiveGateway" and not any(c == n.id or self.g.alcanza(c, n.id) for c, _ in self.cola):
            self.uniones.pop(n.id)
            self.anotar(n)
            self.elegir(n)

    def terminar_ambito(self, ambito: str) -> None:
        self.cola[:] = [(c, f) for c, f in self.cola if not self.g.dentro(c, ambito)]
        for u in [u for u in self.uniones if self.g.dentro(u, ambito)]:
            self.uniones.pop(u)

    def fin(self, n: Nodo) -> None:
        if n.error_code:
            self.salida["error"] = f"bpmn_error:{n.error_code}"
        elif n.terminar and n.padre is None:
            self.cola.clear()
            self.uniones.clear()
        elif n.terminar:
            self.terminar_ambito(n.padre)
        if n.padre and self.salida["error"] is None and not self.vivo_dentro(n.padre):
            self.salir(self.g.nodos[n.padre])

    def visitar(self, n: Nodo) -> None:
        """Un elemento al que llega la ficha (no una unión)."""
        self.anotar(n)
        if n.tipo == "endEvent":
            self.fin(n)
        elif n.tipo == "subProcess":
            self.cola.append((n.inicio_interno, None))
        elif n.tipo in ("exclusiveGateway", "inclusiveGateway"):
            self.elegir(n)
        else:
            if n.tipo in AUTOMATICOS and n.accion:
                self.salida["actions"].append({"element_id": n.id, "action": n.accion})
            self.salir(n)

    def vaciar_cola(self) -> None:
        while self.cola and self.salida["error"] is None:
            self.pasos += 1
            if self.pasos > self.max_pasos:
                self.salida["error"] = "loop_limit"
                break
            nid, flujo = self.cola.pop(0)
            n = self.g.nodos[nid]
            if n.tipo in ("parallelGateway", "inclusiveGateway") and len(n.entradas) > 1:
                self.llegar_a_union(n, flujo)
            else:
                self.visitar(n)

    def correr(self) -> None:
        while True:
            self.vaciar_cola()
            # Una union inclusiva espera mientras quede algo que pueda llegar; al vaciarse la cola, pasa.
            inclusivas = [u for u in self.uniones if self.g.nodos[u].tipo == "inclusiveGateway"]
            if not inclusivas or self.salida["error"] is not None:
                break
            self.anotar(self.g.nodos[inclusivas[0]])
            self.uniones.pop(inclusivas[0])
            self.elegir(self.g.nodos[inclusivas[0]])

    def atascos(self) -> list:
        return [{"element_id": uid, "name": self.g.nodos[uid].nombre, "arrived": len(llegados),
                 "expected": len(self.g.nodos[uid].entradas)} for uid, llegados in self.uniones.items()]


def simular(xml: str, variables: Optional[dict] = None, decisiones: Optional[dict] = None,
            max_pasos: int = 500) -> dict:
    """Recorre el diagrama en memoria, sin tocar la base: para probar antes de publicar.

    Las tareas humanas se dan por completadas, los temporizadores y mensajes
    llegan al momento, las acciones automaticas no se ejecutan (se anotan), las
    llamadas a otros procesos se dan por terminadas y los bordes no saltan.
    `decisiones`: {id de compuerta: flow_id o [flow_ids]}; sin ella, la salida
    por defecto o la primera. Devuelve el recorrido, si llega al final y donde
    se queda colgada (uniones que esperan una ficha que no llegara).
    """
    g = leer(xml)
    salida = {"problems": [p.como_dict() for p in g.problemas], "warnings": [p.como_dict() for p in g.avisos],
              "path": [], "completed": False, "stuck": [], "actions": [], "error": None}
    if g.problemas:
        return salida
    sim = _Simulacion(g, salida, dict(variables or {}), decisiones or {}, max_pasos)
    sim.correr()
    salida["stuck"].extend(sim.atascos())
    salida["completed"] = not salida["stuck"] and salida["error"] is None
    return salida


# ── Serializacion ───────────────────────────────────────────────────────────

