"""Grafo de un flujo → diagrama BPMN 2.0 con su capa de dibujo (docs/BPM.md §12.3).

Cada adaptador (`adaptadores.py`) traduce su definición a un `Grafo` de nodos y aristas; aquí se
convierte en XML BPMN que el BPM guarda como versión del proceso y que el visor abre colocado.

- Tipos de nodo: `inicio`, `fin`, `tarea`, `usuario`, `servicio`, `regla`, `envio`, `decision`,
  `paralelo` y `espera` (temporizador). Se pintan con el elemento BPMN equivalente.
- Los textos de estructura («Inicio», «¿Aprobado?», el nombre de un disparador…) no se escriben en
  un idioma: van como **ficha traducible** `⟦clave|param=valor|_=alternativa⟧` y el frontend la
  traduce al abrir el diagrama (`pages/bpm/flujos.ts::traducirDiagramaDeFlujo`). Así la huella no
  depende del idioma y cada persona ve el diagrama en el suyo. Los nombres que escribió alguien
  (un paso, un estado, una regla) van tal cual.
- El proceso es `isExecutable="false"`: documenta un flujo que ejecuta su propio motor; el BPM no
  lo arranca (docs/BPM.md §12.5).
- Colocación por capas (el camino más largo desde el inicio, sin contar las vueltas atrás); las
  vueltas atrás se dibujan por debajo. Determinista: el mismo grafo da el mismo XML.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from xml.sax.saxutils import escape

from app.services.bpmn_process_service import BPMN_TARGET_NAMESPACE

_ATRIBUTO = {'"': "&quot;"}

#: tipo de nodo -> (elemento BPMN, ancho, alto)
ELEMENTOS: dict[str, tuple[str, int, int]] = {
    "inicio": ("startEvent", 36, 36),
    "fin": ("endEvent", 36, 36),
    "tarea": ("task", 120, 80),
    "usuario": ("userTask", 120, 80),
    "servicio": ("serviceTask", 120, 80),
    "regla": ("businessRuleTask", 120, 80),
    "envio": ("sendTask", 120, 80),
    "decision": ("exclusiveGateway", 50, 50),
    "paralelo": ("parallelGateway", 50, 50),
    "espera": ("intermediateCatchEvent", 36, 36),
}
TIPOS_DE_NODO = frozenset(ELEMENTOS)

_COLUMNA = 190      # separación horizontal entre capas
_FILA = 130         # separación vertical entre nodos de una misma capa
_X0, _Y0 = 160, 100


def ficha(clave: str, **params) -> str:
    """Texto traducible para el frontend: `⟦clave|k=v⟧`. Los valores no pueden romper la ficha."""
    partes = [clave]
    for k, v in params.items():
        if v is None:
            continue
        partes.append(f"{k}={limpiar(v)}")
    return "⟦" + "|".join(partes) + "⟧"


def limpiar(valor, maximo: int = 200) -> str:
    """Texto de una etiqueta: sin los caracteres de la ficha, sin saltos y con un tope."""
    s = re.sub(r"[⟦⟧|\r\n\t]+", " ", str(valor if valor is not None else "")).strip()
    return s[:maximo]


@dataclass
class Nodo:
    id: str
    tipo: str
    nombre: str = ""


@dataclass
class Arista:
    origen: str
    destino: str
    nombre: str = ""


@dataclass
class Grafo:
    nodos: list[Nodo] = field(default_factory=list)
    aristas: list[Arista] = field(default_factory=list)

    def nodo(self, id_: str, tipo: str, nombre: str = "") -> str:
        if tipo not in TIPOS_DE_NODO:
            raise ValueError(f"tipo de nodo desconocido: {tipo}")
        if not any(n.id == id_ for n in self.nodos):
            self.nodos.append(Nodo(id_, tipo, nombre))
        return id_

    def arista(self, origen: str, destino: str, nombre: str = "") -> None:
        if origen and destino:
            self.aristas.append(Arista(origen, destino, nombre))

    def normalizado(self) -> dict:
        """Lo que cuenta para la huella (orden incluido: el adaptador lo da determinista)."""
        return {"nodos": [[n.id, n.tipo, n.nombre] for n in self.nodos],
                "aristas": [[a.origen, a.destino, a.nombre] for a in self.aristas]}


def _id_xml(bruto: str, usados: set) -> str:
    base = "N_" + re.sub(r"[^A-Za-z0-9_]", "_", str(bruto))[:80]
    eid, n = base, 1
    while eid in usados:
        n += 1
        eid = f"{base}_{n}"
    usados.add(eid)
    return eid


def _completar(g: Grafo) -> Grafo:
    """Garantiza un inicio y un fin, y quita aristas a nodos que no existen."""
    ids = {n.id for n in g.nodos}
    aristas = [a for a in g.aristas if a.origen in ids and a.destino in ids]
    nodos = list(g.nodos)
    if not nodos:
        nodos = [Nodo("__inicio", "inicio", ficha("bpm_flujos.d_inicio")),
                 Nodo("__fin", "fin", ficha("bpm_flujos.d_fin"))]
        aristas = [Arista("__inicio", "__fin")]
        return Grafo(nodos, aristas)
    entradas = {a.destino for a in aristas}
    salidas = {a.origen for a in aristas}
    if not any(n.tipo == "inicio" for n in nodos):
        primeros = [n.id for n in nodos if n.id not in entradas] or [nodos[0].id]
        nodos.insert(0, Nodo("__inicio", "inicio", ficha("bpm_flujos.d_inicio")))
        aristas = [Arista("__inicio", p) for p in primeros] + aristas
    if not any(n.tipo == "fin" for n in nodos):
        ultimos = [n.id for n in nodos if n.id not in salidas and n.tipo != "inicio"]
        if ultimos:
            nodos.append(Nodo("__fin", "fin", ficha("bpm_flujos.d_fin")))
            aristas += [Arista(u, "__fin") for u in ultimos]
    return Grafo(nodos, aristas)


def _capas(g: Grafo) -> tuple[dict[str, int], set[int]]:
    """Capa de cada nodo y las aristas que vuelven atrás (índices), por recorrido en profundidad."""
    orden = [n.id for n in g.nodos]
    salen: dict[str, list[tuple[int, str]]] = {i: [] for i in orden}
    for k, a in enumerate(g.aristas):
        salen[a.origen].append((k, a.destino))
    atras: set[int] = set()
    estado: dict[str, int] = {}

    inicios = [n.id for n in g.nodos if n.tipo == "inicio"] + orden
    for raiz in inicios:
        if raiz in estado:
            continue
        pila = [(raiz, iter(salen[raiz]))]
        estado[raiz] = 1
        while pila:
            nodo, hijos = pila[-1]
            siguiente = next(hijos, None)
            if siguiente is None:
                estado[nodo] = 2
                pila.pop()
                continue
            k, destino = siguiente
            if estado.get(destino) == 1:
                atras.add(k)
            elif destino not in estado:
                estado[destino] = 1
                pila.append((destino, iter(salen[destino])))
    capa = {i: 0 for i in orden}
    # Camino más largo sobre el grafo sin las vueltas atrás (acíclico): relajación en orden topológico.
    grados = {i: 0 for i in orden}
    adelante = [(a.origen, a.destino) for k, a in enumerate(g.aristas) if k not in atras]
    for _o, d in adelante:
        grados[d] += 1
    cola = [i for i in orden if grados[i] == 0]
    while cola:
        actual = cola.pop(0)
        for o, d in adelante:
            if o == actual:
                capa[d] = max(capa[d], capa[o] + 1)
                grados[d] -= 1
                if grados[d] == 0:
                    cola.append(d)
    return capa, atras


def a_bpmn(clave_proceso: str, nombre: str, grafo: Grafo) -> str:
    """XML BPMN 2.0 (proceso + BPMNDI) del grafo. `clave_proceso` da los ids del proceso."""
    g = _completar(grafo)
    usados: set = set()
    xid = {n.id: _id_xml(n.id, usados) for n in g.nodos}
    capa, atras = _capas(g)

    # Posiciones: columna por capa, fila por orden de aparición dentro de la capa.
    filas: dict[int, int] = {}
    caja: dict[str, tuple[int, int, int, int]] = {}
    for n in g.nodos:
        _el, ancho, alto = ELEMENTOS[n.tipo]
        c = capa[n.id]
        f = filas.get(c, 0)
        filas[c] = f + 1
        cx = _X0 + c * _COLUMNA + 60
        cy = _Y0 + f * _FILA + 40
        caja[n.id] = (cx - ancho // 2, cy - alto // 2, ancho, alto)
    fondo = max((y + h for (_x, y, _w, h) in caja.values()), default=_Y0) + 50

    flujos = [(f"F_{k + 1}", a) for k, a in enumerate(g.aristas)]
    partes: list[str] = []
    for n in g.nodos:
        el = ELEMENTOS[n.tipo][0]
        entradas = "".join(f"<bpmn:incoming>{fid}</bpmn:incoming>" for fid, a in flujos if a.destino == n.id)
        salidas = "".join(f"<bpmn:outgoing>{fid}</bpmn:outgoing>" for fid, a in flujos if a.origen == n.id)
        cuerpo = entradas + salidas
        if n.tipo == "espera":
            cuerpo += f'<bpmn:timerEventDefinition id="{xid[n.id]}_t" />'
        partes.append(f'<bpmn:{el} id="{xid[n.id]}" name="{escape(n.nombre or "", _ATRIBUTO)}">{cuerpo}</bpmn:{el}>')
    for fid, a in flujos:
        nombre_attr = f' name="{escape(a.nombre, _ATRIBUTO)}"' if a.nombre else ""
        partes.append(f'<bpmn:sequenceFlow id="{fid}"{nombre_attr} sourceRef="{xid[a.origen]}" '
                      f'targetRef="{xid[a.destino]}" />')

    formas: list[str] = []
    for n in g.nodos:
        x, y, w, h = caja[n.id]
        formas.append(f'<bpmndi:BPMNShape id="{xid[n.id]}_di" bpmnElement="{xid[n.id]}">'
                      f'<dc:Bounds x="{x}" y="{y}" width="{w}" height="{h}" /></bpmndi:BPMNShape>')
    for k, (fid, a) in enumerate(flujos):
        xo, yo, wo, ho = caja[a.origen]
        xd, yd, wd, hd = caja[a.destino]
        if k in atras or capa[a.destino] <= capa[a.origen]:
            puntos = [(xo + wo // 2, yo + ho), (xo + wo // 2, fondo), (xd + wd // 2, fondo), (xd + wd // 2, yd + hd)]
        else:
            ys, yt = yo + ho // 2, yd + hd // 2
            puntos = [(xo + wo, ys)]
            if ys != yt:
                medio = xo + wo + (xd - xo - wo) // 2
                puntos += [(medio, ys), (medio, yt)]
            puntos.append((xd, yt))
        formas.append(f'<bpmndi:BPMNEdge id="{fid}_di" bpmnElement="{fid}">'
                      + "".join(f'<di:waypoint x="{px}" y="{py}" />' for px, py in puntos)
                      + "</bpmndi:BPMNEdge>")

    pid = "Process_" + re.sub(r"[^A-Za-z0-9_]", "_", clave_proceso)[:100]
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<bpmn:definitions xmlns:bpmn="http://www.omg.org/spec/BPMN/20100524/MODEL" '
        'xmlns:bpmndi="http://www.omg.org/spec/BPMN/20100524/DI" '
        'xmlns:dc="http://www.omg.org/spec/DD/20100524/DC" '
        'xmlns:di="http://www.omg.org/spec/DD/20100524/DI" '
        f'id="Definitions_{pid}" targetNamespace="{BPMN_TARGET_NAMESPACE}">'
        f'<bpmn:process id="{pid}" name="{escape(nombre or "", _ATRIBUTO)}" isExecutable="false">'
        + "".join(partes)
        + "</bpmn:process>"
        f'<bpmndi:BPMNDiagram id="BPMNDiagram_1"><bpmndi:BPMNPlane id="BPMNPlane_1" bpmnElement="{pid}">'
        + "".join(formas)
        + "</bpmndi:BPMNPlane></bpmndi:BPMNDiagram></bpmn:definitions>"
    )
