"""Traducción de los flujos M4 y M5 a un proceso BPMN ejecutable (FLUJOS_EN_BPM.md, fase P4).

Los editores siguen guardando lo mismo (pasos de `automation_workflows`, grafo JSON de
`sd_workflow_blueprint_versions`). Al guardar, la sincronización del BPM (`bpm/flujos/registro.py`,
con huella) vuelve a traducir la definición con estas funciones y deja la traducción como versión
nueva del proceso del flujo: es a la vez el diagrama que se ve en el BPM y el que ejecuta el motor
BPMN común (`bpmn_engine`). Determinista: la misma definición da el mismo XML (y la misma huella).

Correspondencia (medida sobre los dos motores viejos, tipo a tipo):

| Origen | Paso / nodo | BPMN | Acción (`bpmn_acciones`) |
|---|---|---|---|
| M4 | `action`, `webhook`, `condition`, `notify` y desconocidos | `serviceTask` + borde de error | `flujo_paso` (la misma función de paso del motor viejo: reintentos por paso con su política, webhook con el guardia común, condición con el lenguaje común) |
| M4 | `wait` | `intermediateCatchEvent` temporizador (`PT{n}M`) | — (reloj común) |
| M5 | `start` | `startEvent` | — |
| M5 | `end` | `endEvent` | — |
| M5 | `state`, `decision`, `notify`, `http_call`, `create_ticket` (y tipos que el motor no ejecuta) | `serviceTask` + borde de error + compuerta de la rama | `sd_nodo` (el mismo ejecutor del motor viejo, `workflow_engine._EJECUTORES`) |
| M5 | `approval` | compuerta exclusiva de decisión manual (bandeja del BPM o «reanudar» del diseñador) | — |
| M5 | `wait` | `intermediateCatchEvent` temporizador | — |

Las ramas se resuelven **al traducir** con la misma regla del motor viejo (`_pick_next`: rama exacta;
`next` con una sola salida; la salida marcada por defecto): cada rama posible de cada tipo de nodo
lleva su flujo con la condición `__r_<nodo> == '<rama>'`, y lo que no tiene salida va al fin de error
`sin_transicion` (el viejo dejaba la ejecución en error). Un ejecutor que lanza sale por su borde de
error al fin de error `ejecutor_fallo` (el viejo: error con «executor … falló»).
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Optional

from app.services.bpm.flujos.grafo import Grafo, ficha, limpiar

_NO_ID = re.compile(r"[^A-Za-z0-9_]")

#: Errores BPMN de la traducción: id del `bpmn:error` → código.
ERROR_FALLO, ERROR_SIN_SALIDA = "Error_fallo", "Error_sin_salida"
ERRORES = {ERROR_FALLO: "ejecutor_fallo", ERROR_SIN_SALIDA: "sin_transicion"}
FIN_FALLO, FIN_SIN_SALIDA = "E_fallo", "E_sin_salida"

#: Acciones BPMN nuevas de la P4 (`bpmn_acciones.ACCIONES`).
ACCION_M4, ACCION_M5 = "flujo_paso", "sd_nodo"

#: Ramas que puede devolver cada ejecutor del diseñador (medido en `workflow_engine`).
RAMAS_POSIBLES = {
    "state": ("next", "failure"),
    "decision": ("true", "false"),
    "notify": ("next", "failure"),
    "http_call": ("success", "failure"),
    "create_ticket": ("next", "failure"),
}

#: Reintentos de un paso M4: el elemento de la cola vieja se intentaba 3 veces (`_MAX_INTENTOS`).
REINTENTOS_M4 = 2

#: Minutos de una unidad de espera M4 (los de `cola_de_flujos._MINUTOS_POR_UNIDAD`).
_MINUTOS_POR_UNIDAD = {"minutes": 1, "hours": 60, "days": 1440}


def sid(valor) -> str:
    return _NO_ID.sub("_", str(valor))[:80]


def var_rama(nodo_id) -> str:
    """Variable de la instancia con la rama que tomó un nodo automático."""
    return "__r_" + sid(nodo_id)


def _literal(texto: str) -> Optional[str]:
    if "'" not in texto:
        return f"'{texto}'"
    if '"' not in texto:
        return f'"{texto}"'
    return None


def _temporizador(minutos: int) -> str:
    return ('<bpmn:timerEventDefinition id="{id}_t"><bpmn:timeDuration xsi:type="bpmn:tFormalExpression">'
            f"PT{max(0, int(minutos))}M</bpmn:timeDuration></bpmn:timerEventDefinition>")


def _fin_de_error(error_id: str) -> str:
    return f'<bpmn:errorEventDefinition id="{{id}}_e" errorRef="{error_id}" />'


_BORDE = '<bpmn:errorEventDefinition id="{id}_e" />'


@dataclass
class Traduccion:
    grafo: Grafo
    #: id del nodo/paso de origen → id del elemento BPMN (y al revés).
    elemento: dict = field(default_factory=dict)
    nodo: dict = field(default_factory=dict)
    #: M5: {nodo de aprobación: [(rama, destino, id del flujo)]}; la rama «*» es la de por defecto.
    ramas_de_aprobacion: dict = field(default_factory=dict)
    #: {id del elemento: tipo de nodo de origen}
    tipos: dict = field(default_factory=dict)


class _Ids:
    """Ids de elemento únicos y estables (`N_<id>`, `G_<id>`, `B_<id>`)."""

    def __init__(self):
        self.usados: set = {FIN_FALLO, FIN_SIN_SALIDA}

    def dar(self, prefijo: str, bruto) -> str:
        base = f"{prefijo}_{sid(bruto)}"
        eid, n = base, 1
        while eid in self.usados:
            n += 1
            eid = f"{base}_{n}"
        self.usados.add(eid)
        return eid


def _anadir_borde(g: Grafo, ids: _Ids, nodo_id: str) -> None:
    b = f"{nodo_id}__borde"
    g.nodo(b, "borde", ficha("bpm_flujos.d_fallo"), xml_id=ids.dar("B", nodo_id),
           attrs={"attachedToRef": nodo_id}, cuerpo=_BORDE)
    g.arista(b, "__fallo")


def _anadir_fines_de_error(g: Grafo, fallo: bool, sin_salida: bool) -> None:
    if fallo:
        g.nodo("__fallo", "fin", ficha("bpm_flujos.d_fallo"), xml_id=FIN_FALLO, cuerpo=_fin_de_error(ERROR_FALLO))
    if sin_salida:
        g.nodo("__sin_salida", "fin", ficha("bpm_flujos.d_sin_transicion"), xml_id=FIN_SIN_SALIDA,
               cuerpo=_fin_de_error(ERROR_SIN_SALIDA))


# ── M4 · flujos de automatización ───────────────────────────────────────────

def minutos_de_espera(config: dict) -> int:
    """Minutos de un paso `wait` (`duration` × unidad; 60 si no se lee, como el valor de serie).

    El viejo multiplicaba sin convertir: un `duration` escrito como texto («5») repetía la cadena y
    el paso reventaba. Aquí se lee como número (arreglo documentado en FLUJOS_EN_BPM §6.4)."""
    bruto = config.get("duration", 60)
    try:
        valor = float(bruto) if not isinstance(bruto, bool) else 60.0
    except (TypeError, ValueError):
        valor = 60.0
    return max(0, int(round(valor * _MINUTOS_POR_UNIDAD.get(config.get("unit", "minutes"), 1))))


def config_de_paso(paso) -> dict:
    try:
        cfg = json.loads(paso.config) if paso.config else {}
    except (TypeError, ValueError):
        cfg = {}
    return cfg if isinstance(cfg, dict) else {}


def traducir_flujo_de_automatizacion(nombre_disparador: str, pasos: list) -> Traduccion:
    """Pasos M4 (ya ordenados por `order`, `id`) → proceso ejecutable lineal.

    El motor viejo recorre los pasos en orden y **no** sigue `next_step_yes`/`next_step_no` (el paso
    de condición solo anota `condition_met`); la traducción hace lo mismo para dar el mismo resultado."""
    g, ids, t = Grafo(), _Ids(), Traduccion(Grafo())
    g.nodo("__inicio", "inicio", nombre_disparador, xml_id=ids.dar("N", "inicio"))
    anterior = "__inicio"
    hay_fallo = False
    for p in pasos:
        tipo = getattr(p.step_type, "value", p.step_type) or "action"
        nombre = limpiar(p.name) or ficha(f"bpm_flujos.d_paso_{tipo}", _=tipo)
        cfg = config_de_paso(p)
        eid = ids.dar("N", p.id)
        if tipo == "wait":
            g.nodo(p.id, "espera", nombre, xml_id=eid, cuerpo=_temporizador(minutos_de_espera(cfg)))
        else:
            accion = {"paso": p.id, "tipo": tipo, "nombre": p.name, "config": cfg}
            g.nodo(p.id, "servicio", nombre, xml_id=eid,
                   ext={"action": ACCION_M4, "actionConfig": json.dumps(accion, sort_keys=True, default=str),
                        "retries": str(REINTENTOS_M4)})
            _anadir_borde(g, ids, p.id)
            hay_fallo = True
        t.elemento[p.id], t.nodo[eid], t.tipos[eid] = eid, p.id, tipo
        g.arista(anterior, p.id)
        anterior = p.id
    g.nodo("__fin", "fin", ficha("bpm_flujos.d_fin"), xml_id=ids.dar("N", "fin"))
    g.arista(anterior, "__fin")
    _anadir_fines_de_error(g, hay_fallo, False)
    t.grafo = g
    return t


# ── M5 · diseñador del Service Desk ─────────────────────────────────────────

def _motor_viejo():
    from app.services.service_desk import workflow_engine as E
    return E


def _destino(grafo: dict, existentes: set, nodo_id: str, rama: str) -> Optional[str]:
    d = _motor_viejo()._pick_next(grafo, nodo_id, rama)
    return d if d in existentes else None


def ramas_de_aprobacion(grafo: dict, nodo_id: str, existentes: Optional[set] = None) -> list[tuple[str, str]]:
    """(rama, destino) de un nodo de aprobación, con la regla de `_pick_next` del motor viejo.

    Cada etiqueta de arista que sale, más `next`; y la rama «*» (cualquier otra) si hay una arista
    marcada por defecto."""
    E = _motor_viejo()
    existentes = existentes if existentes is not None else {
        str(n.get("id")) for n in grafo.get("nodes", []) or [] if isinstance(n, dict)}
    etiquetas: list[str] = []
    for e in E._outgoing(grafo, nodo_id):
        r = str(e.get("branch") or e.get("type") or "next")
        if r not in etiquetas:
            etiquetas.append(r)
    if "next" not in etiquetas:
        etiquetas.append("next")
    salida = []
    for r in etiquetas:
        d = _destino(grafo, existentes, nodo_id, r)
        if d:
            salida.append((r, d))
    por_defecto = next((str(e.get("target")) for e in E._outgoing(grafo, nodo_id)
                        if e.get("is_default") is True or str(e.get("branch") or "") == "default"), None)
    if por_defecto in existentes:
        salida.append(("*", por_defecto))
    return salida


def _minutos_del_nodo(cfg: dict) -> int:
    try:
        return int(cfg.get("wait_minutes") or 0)
    except (TypeError, ValueError):
        return 0


class _TraductorDisenador:
    """Una traducción del diseñador en curso: el grafo que se construye y qué fines de error hacen falta."""

    def __init__(self, grafo: dict):
        self.E = _motor_viejo()
        self.grafo = grafo
        self.g, self.ids, self.t = Grafo(), _Ids(), Traduccion(Grafo())
        nodos = [n for n in grafo.get("nodes", []) or [] if isinstance(n, dict) and n.get("id") is not None]
        self.existentes = {str(n["id"]) for n in nodos}
        self.inicio = self.E._start_node_id(grafo)
        self.hay_fallo = self.hay_sin_salida = False
        # El inicio delante: el diagrama y el orden de los flujos son estables.
        self.orden = sorted(nodos, key=lambda n: 0 if str(n["id"]) == self.inicio else 1)

    # ── Nodos ────────────────────────────────────────────────────────────────
    def nodo(self, n: dict) -> None:
        E, g = self.E, self.g
        nid, tipo, cfg = str(n["id"]), E._node_type(n), E._node_config(n) or {}
        nombre = limpiar((n.get("data") or {}).get("label")) or ficha(f"bpm_flujos.d_nodo_{tipo}", _=tipo)
        eid = self.ids.dar("N", nid)
        self.t.elemento[nid], self.t.nodo[eid], self.t.tipos[eid] = eid, nid, tipo
        if tipo == "start":
            # Otro inicio alcanzado por una arista: pasa (una decisión sin espera).
            g.nodo(nid, "inicio" if nid == self.inicio else "decision", nombre, xml_id=eid)
        elif tipo == "end":
            g.nodo(nid, "fin", nombre, xml_id=eid)
        elif tipo == "wait":
            g.nodo(nid, "espera", nombre, xml_id=eid, cuerpo=_temporizador(_minutos_del_nodo(cfg)))
        elif tipo == "approval":
            ext = {"candidateGroups": f"role:{cfg['approver_role']}"} if cfg.get("approver_role") else {}
            g.nodo(nid, "decision", nombre, xml_id=eid, ext=ext)
        else:
            accion = {"nodo": nid, "tipo": tipo, "config": cfg}
            g.nodo(nid, "servicio", nombre, xml_id=eid,
                   ext={"action": ACCION_M5, "actionConfig": json.dumps(accion, sort_keys=True, default=str),
                        "retries": "0"})
            _anadir_borde(g, self.ids, nid)
            self.hay_fallo = True

    # ── Flujos ───────────────────────────────────────────────────────────────
    def flujos(self, n: dict) -> None:
        nid, tipo = str(n["id"]), self.E._node_type(n)
        if tipo == "end":
            return
        if tipo in ("start", "wait"):
            self._salida_simple(nid)
        elif tipo == "approval":
            self._flujos_de_aprobacion(nid)
        else:
            self._flujos_por_resultado(nid, tipo)

    def _salida_simple(self, nid: str, rama: str = "next") -> None:
        d = _destino(self.grafo, self.existentes, nid, rama)
        if d is None:
            self.hay_sin_salida = True
        self.g.arista(nid, d or "__sin_salida")

    def _flujos_de_aprobacion(self, nid: str) -> None:
        g = self.g
        ramas = ramas_de_aprobacion(self.grafo, nid, self.existentes)
        flujos = []
        for k, (rama, destino) in enumerate(ramas):
            fid = f"R_{sid(nid)}_{k + 1}"
            etiqueta = "" if rama in ("next", "*") else ficha(f"bpm_flujos.d_rama_{rama}", _=rama)
            g.arista(nid, destino, etiqueta, xml_id=fid)
            flujos.append((rama, destino, fid))
        if len(flujos) < 2:
            # Una aprobación siempre espera a una persona: con una sola salida la compuerta pasaría
            # sola. La otra opción es «Detener» (en el viejo, una rama sin salida dejaba error).
            fid = f"R_{sid(nid)}_{len(flujos) + 1}"
            g.arista(nid, "__sin_salida", ficha("bpm_flujos.d_detener"), xml_id=fid)
            flujos.append(("__detener", "__sin_salida", fid))
            self.hay_sin_salida = True
        self.t.ramas_de_aprobacion[nid] = flujos

    def _flujos_por_resultado(self, nid: str, tipo: str) -> None:
        """Un nodo de servicio: compuerta por la rama que anota el ejecutor; sin rama, «sin salida»."""
        g = self.g
        compuerta = f"{nid}__rama"
        g.nodo(compuerta, "decision", ficha("bpm_flujos.d_rama_resultado"), xml_id=self.ids.dar("G", nid))
        g.arista(nid, compuerta)
        por_destino: dict[str, list[str]] = {}
        for rama in RAMAS_POSIBLES.get(tipo, ()):
            d = _destino(self.grafo, self.existentes, nid, rama)
            if d is not None:
                por_destino.setdefault(d, []).append(rama)
        var = var_rama(nid)
        for destino, ramas in por_destino.items():
            partes = [f"{var} == {_literal(r)}" for r in ramas if _literal(r)]
            if not partes:
                continue
            visible = next((r for r in ramas if r != "next"), "")
            g.arista(compuerta, destino, ficha(f"bpm_flujos.d_rama_{visible}", _=visible) if visible else "",
                     condicion=" or ".join(partes))
        g.arista(compuerta, "__sin_salida", por_defecto=True)
        self.hay_sin_salida = True


def traducir_disenador(grafo: dict) -> Traduccion:
    """Grafo JSON de una versión del diseñador → proceso ejecutable."""
    tr = _TraductorDisenador(grafo)
    # Primero los nodos y después los flujos.
    for n in tr.orden:
        tr.nodo(n)
    for n in tr.orden:
        tr.flujos(n)
    _anadir_fines_de_error(tr.g, tr.hay_fallo, tr.hay_sin_salida)
    tr.t.grafo = tr.g
    return tr.t
