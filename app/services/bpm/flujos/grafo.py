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
  lo arranca (docs/BPM.md §12.5). **Salvo** los flujos de automatización y el diseñador del Service
  Desk (FLUJOS_EN_BPM P4, 30-11-2026): su grafo ya es la traducción ejecutable
  (`flujos_comunes/traduccion.py`) y `a_bpmn(..., ejecutable=True)` escribe además las extensiones
  (`contecflow:action`…), las condiciones de los flujos, la salida por defecto, los eventos de borde
  y los errores. Los campos de ejecución de `Nodo`/`Arista` solo entran en la huella cuando existen,
  así que la huella de los demás tipos no cambia.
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
    # P4 (ejecutable): evento de borde de error pegado a una tarea automática.
    "borde": ("boundaryEvent", 36, 36),
}

#: Espacio de nombres de las extensiones del motor (`bpmn_engine.CONTECFLOW_NS`).
_NS_CONTECFLOW = "http://contecflow.io/schema/bpmn/1.0"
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
    # P4 (solo grafos ejecutables): id del elemento en el XML, extensiones `contecflow:*`,
    # atributos BPMN (`attachedToRef`…) y cuerpo XML (temporizador, definición de error).
    xml_id: str = ""
    ext: dict = field(default_factory=dict)
    attrs: dict = field(default_factory=dict)
    cuerpo: str = ""


@dataclass
class Arista:
    origen: str
    destino: str
    nombre: str = ""
    # P4: id del flujo en el XML, condición (`variable op valor`) y salida por defecto.
    xml_id: str = ""
    condicion: str = ""
    por_defecto: bool = False


@dataclass
class Grafo:
    nodos: list[Nodo] = field(default_factory=list)
    aristas: list[Arista] = field(default_factory=list)

    def nodo(self, id_: str, tipo: str, nombre: str = "", **ejecucion) -> str:
        if tipo not in TIPOS_DE_NODO:
            from app.core.codigos_de_error import ErrorConCodigo
            raise ErrorConCodigo("valor_no_valido", detail=f"tipo de nodo desconocido: {tipo}", valor=tipo)
        if not any(n.id == id_ for n in self.nodos):
            self.nodos.append(Nodo(id_, tipo, nombre, **ejecucion))
        return id_

    def arista(self, origen: str, destino: str, nombre: str = "", **ejecucion) -> None:
        if origen and destino:
            self.aristas.append(Arista(origen, destino, nombre, **ejecucion))

    def normalizado(self) -> dict:
        """Lo que cuenta para la huella (orden incluido: el adaptador lo da determinista).

        Los campos de ejecución (P4) se añaden solo si tienen valor: un grafo de documentación da
        exactamente la misma huella que antes."""
        def _n(n: Nodo) -> list:
            base = [n.id, n.tipo, n.nombre]
            extra = {k: v for k, v in (("xml_id", n.xml_id), ("ext", n.ext), ("attrs", n.attrs),
                                       ("cuerpo", n.cuerpo)) if v}
            return base + [extra] if extra else base

        def _a(a: Arista) -> list:
            base = [a.origen, a.destino, a.nombre]
            extra = {k: v for k, v in (("xml_id", a.xml_id), ("condicion", a.condicion),
                                       ("por_defecto", a.por_defecto)) if v}
            return base + [extra] if extra else base

        return {"nodos": [_n(n) for n in self.nodos], "aristas": [_a(a) for a in self.aristas]}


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
    atras = _aristas_atras(g, orden)
    return _capa_por_camino_mas_largo(g, orden, atras), atras


def _aristas_atras(g: Grafo, orden: list[str]) -> set[int]:
    """Índices de las aristas que cierran un ciclo (recorrido en profundidad, primero desde los inicios)."""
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
    return atras


def _capa_por_camino_mas_largo(g: Grafo, orden: list[str], atras: set[int]) -> dict[str, int]:
    """Camino más largo sobre el grafo sin las vueltas atrás (acíclico): relajación en orden topológico."""
    capa = {i: 0 for i in orden}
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
    return capa


def _ids_de_nodos(g: Grafo) -> dict[str, str]:
    """Id XML de cada nodo: el suyo si lo trae y no está repetido; si no, uno derivado de su id."""
    usados: set = set()
    xid: dict[str, str] = {}
    for n in g.nodos:
        if n.xml_id and n.xml_id not in usados:
            xid[n.id] = n.xml_id
            usados.add(n.xml_id)
    for n in g.nodos:
        if n.id not in xid:
            xid[n.id] = _id_xml(n.id, usados)
    return xid


def _cajas(g: Grafo, capa: dict[str, int], anfitrion: dict) -> dict[str, tuple[int, int, int, int]]:
    """Posiciones: columna por capa, fila por orden de aparición dentro de la capa; los bordes, sobre su tarea."""
    filas: dict[int, int] = {}
    caja: dict[str, tuple[int, int, int, int]] = {}
    for n in g.nodos:
        if n.tipo == "borde":
            continue
        _el, ancho, alto = ELEMENTOS[n.tipo]
        c = capa[n.id]
        f = filas.get(c, 0)
        filas[c] = f + 1
        cx = _X0 + c * _COLUMNA + 60
        cy = _Y0 + f * _FILA + 40
        caja[n.id] = (cx - ancho // 2, cy - alto // 2, ancho, alto)
    for b, host in anfitrion.items():
        hx, hy, hw, hh = caja.get(host, (_X0, _Y0, 120, 80))
        caja[b] = (hx + hw - 28, hy + hh - 18, 36, 36)   # en el borde inferior de su tarea
    return caja


def _flujos_con_id(g: Grafo) -> list[tuple[str, Arista]]:
    """(id XML, arista) de cada flujo: el suyo si no está repetido; si no, `F_<n>`."""
    usados_f: set = set()
    flujos = []
    for k, a in enumerate(g.aristas):
        fid = a.xml_id if a.xml_id and a.xml_id not in usados_f else f"F_{k + 1}"
        usados_f.add(fid)
        flujos.append((fid, a))
    return flujos


def _atributos_ejecutables(n: Nodo, xid: dict[str, str], defecto: dict[str, str]) -> str:
    """Atributos BPMN del nodo, salida por defecto y extensiones `contecflow:*` (solo en modo ejecutable)."""
    extra = ""
    for k, v in n.attrs.items():
        valor = xid.get(v, v) if k == "attachedToRef" else v
        extra += f' {k}="{escape(str(valor), _ATRIBUTO)}"'
    if n.id in defecto:
        extra += f' default="{defecto[n.id]}"'
    for k, v in n.ext.items():
        extra += f' contecflow:{k}="{escape(str(v), _ATRIBUTO)}"'
    return extra


def _xml_de_nodo(n: Nodo, xid: dict[str, str], flujos: list, defecto: dict[str, str], ejecutable: bool) -> str:
    el = ELEMENTOS[n.tipo][0]
    entradas = "".join(f"<bpmn:incoming>{fid}</bpmn:incoming>" for fid, a in flujos if a.destino == n.id)
    salidas = "".join(f"<bpmn:outgoing>{fid}</bpmn:outgoing>" for fid, a in flujos if a.origen == n.id)
    cuerpo = entradas + salidas
    if n.cuerpo:
        cuerpo += n.cuerpo.replace("{id}", xid[n.id])
    elif n.tipo == "espera":
        cuerpo += f'<bpmn:timerEventDefinition id="{xid[n.id]}_t" />'
    extra = _atributos_ejecutables(n, xid, defecto) if ejecutable else ""
    return (f'<bpmn:{el} id="{xid[n.id]}" name="{escape(n.nombre or "", _ATRIBUTO)}"{extra}>'
            f'{cuerpo}</bpmn:{el}>')


def _xml_de_flujo(fid: str, a: Arista, xid: dict[str, str], ejecutable: bool) -> str:
    nombre_attr = f' name="{escape(a.nombre, _ATRIBUTO)}"' if a.nombre else ""
    if ejecutable and a.condicion:
        return (f'<bpmn:sequenceFlow id="{fid}"{nombre_attr} sourceRef="{xid[a.origen]}" '
                f'targetRef="{xid[a.destino]}"><bpmn:conditionExpression xsi:type="bpmn:tFormalExpression">'
                f'{escape(a.condicion)}</bpmn:conditionExpression></bpmn:sequenceFlow>')
    return (f'<bpmn:sequenceFlow id="{fid}"{nombre_attr} sourceRef="{xid[a.origen]}" '
            f'targetRef="{xid[a.destino]}" />')


def _puntos_de_arista(origen: tuple, destino: tuple, hacia_atras: bool, fondo: int) -> list[tuple[int, int]]:
    """Recorrido de la arista: por debajo de todo si vuelve atrás; si avanza, en escalón por el medio."""
    xo, yo, wo, ho = origen
    xd, yd, wd, hd = destino
    if hacia_atras:
        return [(xo + wo // 2, yo + ho), (xo + wo // 2, fondo), (xd + wd // 2, fondo), (xd + wd // 2, yd + hd)]
    ys, yt = yo + ho // 2, yd + hd // 2
    puntos = [(xo + wo, ys)]
    if ys != yt:
        medio = xo + wo + (xd - xo - wo) // 2
        puntos += [(medio, ys), (medio, yt)]
    puntos.append((xd, yt))
    return puntos


def a_bpmn(clave_proceso: str, nombre: str, grafo: Grafo, *, ejecutable: bool = False,
           errores: dict | None = None) -> str:
    """XML BPMN 2.0 (proceso + BPMNDI) del grafo. `clave_proceso` da los ids del proceso.

    `ejecutable` (P4): `isExecutable="true"`, extensiones `contecflow:*` de cada nodo, condición de
    cada flujo, salida por defecto de las compuertas y eventos de borde. `errores`: {id: errorCode}
    de los `bpmn:error` que usan los fines y bordes de error."""
    g = _completar(grafo)
    xid = _ids_de_nodos(g)
    capa, atras = _capas(g)
    anfitrion = {n.id: n.attrs.get("attachedToRef") for n in g.nodos if n.tipo == "borde"}
    for b, host in anfitrion.items():
        if host in capa:
            capa[b] = capa[host]
    caja = _cajas(g, capa, anfitrion)
    fondo = max((y + h for (_x, y, _w, h) in caja.values()), default=_Y0) + 50

    flujos = _flujos_con_id(g)
    defecto = {a.origen: fid for fid, a in flujos if a.por_defecto}
    partes = [_xml_de_nodo(n, xid, flujos, defecto, ejecutable) for n in g.nodos]
    partes += [_xml_de_flujo(fid, a, xid, ejecutable) for fid, a in flujos]

    formas: list[str] = []
    for n in g.nodos:
        x, y, w, h = caja[n.id]
        formas.append(f'<bpmndi:BPMNShape id="{xid[n.id]}_di" bpmnElement="{xid[n.id]}">'
                      f'<dc:Bounds x="{x}" y="{y}" width="{w}" height="{h}" /></bpmndi:BPMNShape>')
    for k, (fid, a) in enumerate(flujos):
        hacia_atras = k in atras or capa[a.destino] <= capa[a.origen]
        puntos = _puntos_de_arista(caja[a.origen], caja[a.destino], hacia_atras, fondo)
        formas.append(f'<bpmndi:BPMNEdge id="{fid}_di" bpmnElement="{fid}">'
                      + "".join(f'<di:waypoint x="{px}" y="{py}" />' for px, py in puntos)
                      + "</bpmndi:BPMNEdge>")

    pid = "Process_" + re.sub(r"[^A-Za-z0-9_]", "_", clave_proceso)[:100]
    espacios = ""
    if ejecutable:
        espacios = (f'xmlns:contecflow="{_NS_CONTECFLOW}" '
                    'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" ')
    definiciones_de_error = "".join(
        f'<bpmn:error id="{escape(eid, _ATRIBUTO)}" errorCode="{escape(codigo, _ATRIBUTO)}" />'
        for eid, codigo in sorted((errores or {}).items()))
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<bpmn:definitions xmlns:bpmn="http://www.omg.org/spec/BPMN/20100524/MODEL" '
        'xmlns:bpmndi="http://www.omg.org/spec/BPMN/20100524/DI" '
        'xmlns:dc="http://www.omg.org/spec/DD/20100524/DC" '
        'xmlns:di="http://www.omg.org/spec/DD/20100524/DI" '
        f'{espacios}'
        f'id="Definitions_{pid}" targetNamespace="{BPMN_TARGET_NAMESPACE}">'
        f'{definiciones_de_error}'
        f'<bpmn:process id="{pid}" name="{escape(nombre or "", _ATRIBUTO)}" '
        f'isExecutable="{"true" if ejecutable else "false"}">'
        + "".join(partes)
        + "</bpmn:process>"
        f'<bpmndi:BPMNDiagram id="BPMNDiagram_1"><bpmndi:BPMNPlane id="BPMNPlane_1" bpmnElement="{pid}">'
        + "".join(formas)
        + "</bpmndi:BPMNPlane></bpmndi:BPMNDiagram></bpmn:definitions>"
    )
