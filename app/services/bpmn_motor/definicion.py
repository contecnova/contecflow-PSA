"""Motor BPMN: lectura y validacion del XML, condiciones, variables y quien puede completar.

Sale de `bpmn_engine.py` (PENDIENTE 156); se importa desde alli.
"""
from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from typing import Any, Optional
from xml.etree.ElementTree import ParseError

from defusedxml import DefusedXmlException
from defusedxml.ElementTree import fromstring as _fromstring
from sqlalchemy.orm import Session

from app.core.codigos_de_error import ErrorConCodigo, error
from app.models.bpmn_process import (BPMNInstanceStep)
from app.models.billing_reports import ApprovalGroup
from app.models.service_desk.agents import AgentGroupMember
from app.models.user import UserRole
from app.services.flujos_comunes import condiciones as C


logger = logging.getLogger("app.services.bpmn_engine")  # mismo nombre que antes de partir

_NS = "{http://www.omg.org/spec/BPMN/20100524/MODEL}"
#: Espacio de nombres de las extensiones propias (`contecflow:assignee`…). Al
#: leer se aceptan esos nombres en cualquier espacio de nombres (tambien los de
#: Camunda al importar: `camunda:assignee`, `camunda:candidateGroups`…).
CONTECFLOW_NS = "http://contecflow.io/schema/bpmn/1.0"
_EXTENSIONES = {"assignee", "candidateGroups", "candidateUsers", "dueIn", "dueDate", "formFields", "action",
                "actionConfig", "retries", "approval", "resultVariable"}

HUMANOS = {"task", "userTask", "manualTask"}
AUTOMATICOS = {"serviceTask", "scriptTask", "sendTask", "businessRuleTask"}
ACTIVIDADES = HUMANOS | AUTOMATICOS | {"receiveTask", "subProcess", "callActivity"}
_SOPORTADOS = ACTIVIDADES | {"startEvent", "endEvent", "exclusiveGateway", "parallelGateway", "inclusiveGateway",
                             "intermediateCatchEvent", "intermediateThrowEvent", "boundaryEvent"}
_IGNORADOS = {"laneSet", "documentation", "extensionElements", "textAnnotation", "association", "dataObject",
              "dataObjectReference", "dataStoreReference", "group", "ioSpecification", "property",
              "dataInputAssociation", "dataOutputAssociation", "multiInstanceLoopCharacteristics_"}

#: Por que espera un paso (`BPMNInstanceStep.wait_kind`).
ESPERA_TAREA, ESPERA_DECISION, ESPERA_TEMPORIZADOR, ESPERA_UNION = "task", "decision", "timer", "join"
ESPERA_MENSAJE, ESPERA_SUBPROCESO, ESPERA_LLAMADA = "message", "subprocess", "call"
ESPERA_TRABAJO, ESPERA_REINTENTO, ESPERA_INCIDENTE, ESPERA_APROBACION = "job", "retry", "incident", "approval"
#: Los que completa una persona desde la bandeja.
ESPERAS_HUMANAS = {ESPERA_TAREA, ESPERA_DECISION}

#: Estados de una instancia (la API valida el filtro contra esta lista).
ESTADOS_DE_INSTANCIA = ("running", "suspended", "completed", "cancelled", "failed")
_TERMINADOS = ("completed", "cancelled", "failed")

#: Tipos de variable (`variables_schema` y `formFields`).
TIPOS_DE_VARIABLE = ("string", "text", "number", "integer", "boolean", "date", "enum", "user")

#: Profundidad maxima de llamadas entre procesos (callActivity dentro de callActivity…).
_MAX_PROFUNDIDAD = 10

# Nombre de calle (lane) → rol. Ademas del propio valor del rol (`UserRole`),
# los nombres con que se muestra en la interfaz en los tres idiomas. Solo los
# roles internos: son los que tienen bandeja.
_ALIAS_DE_ROL = {
    "admin": ("dirección", "direccion", "dirección / admin", "administrador", "administrator", "管理员"),
    "pm": ("project manager", "jefe de proyecto", "项目经理"),
    "team_lead": ("team lead", "responsable de equipo", "团队负责人"),
    "hr": ("rrhh", "recursos humanos", "human resources", "人力资源"),
    "employee": ("empleado", "员工"),
}

_NOMBRE_DE_VARIABLE = re.compile(r"^[A-Za-z_][\w.]{0,99}$")
_EXPRESION = re.compile(r"^\$\{\s*([A-Za-z_][\w.]*)\s*\}$")


def rol_de_calle(nombre: Optional[str]) -> Optional[str]:
    """El rol que exige una calle (o un candidato) por su nombre, o None si no es un rol."""

    clave = (nombre or "").strip().lower()
    if clave.startswith("role:"):
        clave = clave[5:]
    if not clave:
        return None
    for rol in UserRole:
        if rol.value not in _ALIAS_DE_ROL:
            continue   # subcontractor: no entra en la bandeja (`require_internal_user`)
        if clave == rol.value or clave in _ALIAS_DE_ROL[rol.value]:
            return rol.value
    return None


# ── Grafo ────────────────────────────────────────────────────────────────────

@dataclass
class Nodo:
    id: str
    tipo: str
    nombre: Optional[str]
    entradas: list = field(default_factory=list)
    salidas: list = field(default_factory=list)
    defecto: Optional[str] = None
    rol: Optional[str] = None
    calle: Optional[str] = None              # nombre de la calle (rol o grupo)
    terminar: bool = False
    temporizador: Optional[tuple] = None     # ("duration"|"date", texto)
    definiciones: list = field(default_factory=list)
    decision: bool = False                   # compuerta sin condiciones: elige una persona
    padre: Optional[str] = None              # subproceso que lo contiene (None: el proceso)
    inicio_interno: Optional[str] = None     # subProcess: su startEvent
    adjunto: Optional[str] = None            # boundaryEvent: actividad a la que va pegado
    interrumpe: bool = True                  # boundaryEvent: cancelActivity
    bordes: list = field(default_factory=list)   # actividad: sus boundaryEvent
    mensaje: Optional[str] = None            # nombre del mensaje que espera
    error_code: Optional[str] = None         # endEvent/boundaryEvent de error (None en el borde: todos)
    llamado: Optional[str] = None            # callActivity: clave del proceso
    ext: dict = field(default_factory=dict)  # extensiones (assignee, formFields, action…)
    formulario: Optional[list] = None        # formFields ya leidos

    @property
    def accion(self) -> Optional[str]:
        return (self.ext.get("action") or "").strip() or None if self.tipo in AUTOMATICOS else None

    @property
    def es_aprobacion(self) -> bool:
        return str(self.ext.get("approval", "")).strip().lower() in ("true", "1", "yes", "si", "sí") \
            or self.accion == "approval"


@dataclass
class Flujo:
    id: str
    origen: str
    destino: str
    condicion: Optional[str]
    nombre: Optional[str] = None


@dataclass
class Problema:
    """Lo que impide ejecutar un diagrama (o, como aviso, lo que conviene revisar).

    `code` lo traduce la interfaz (`bpm.problema_<code>`, con `element` y
    `extra` como parametros); `texto` es la version legible en castellano que
    va en el 422 del arranque y en los logs.
    """
    code: str
    texto: str
    element: Optional[str] = None
    extra: Optional[str] = None

    def como_dict(self) -> dict:
        return {"code": self.code, "element": self.element, "extra": self.extra, "detail": self.texto}

    def __str__(self) -> str:
        return self.texto


@dataclass
class Grafo:
    nodos: dict
    flujos: dict
    inicio: Optional[str]
    problemas: list
    avisos: list = field(default_factory=list)
    _alcance: dict = field(default_factory=dict)

    def opciones(self, nodo_id: str) -> list[dict]:
        """Las salidas de una decision manual, con su etiqueta."""
        n = self.nodos.get(nodo_id)
        if n is None:
            return []
        out = []
        for fid in n.salidas:
            f = self.flujos[fid]
            destino = self.nodos.get(f.destino)
            out.append({"flow_id": fid, "name": f.nombre or (destino.nombre if destino else None) or f.destino,
                        "default": fid == n.defecto})
        return out

    def dentro(self, nodo_id: str, ambito: Optional[str]) -> bool:
        """¿Esta `nodo_id` dentro del subproceso `ambito` (a cualquier profundidad)? None: el proceso."""
        if ambito is None:
            return nodo_id in self.nodos
        n = self.nodos.get(nodo_id)
        while n is not None and n.padre is not None:
            if n.padre == ambito:
                return True
            n = self.nodos.get(n.padre)
        return False

    def sucesores(self, nodo_id: str) -> list[str]:
        n = self.nodos[nodo_id]
        out = [self.flujos[f].destino for f in n.salidas]
        out += n.bordes
        if n.tipo == "subProcess" and n.inicio_interno:
            out.append(n.inicio_interno)
        if n.tipo == "endEvent" and n.padre:
            out.append(n.padre)   # al cerrar el ambito, la ficha sale por el subproceso
        return out

    def alcanza(self, origen: str, destino: str) -> bool:
        """¿Puede una ficha en `origen` llegar a `destino`? (sin atravesar `destino`)."""
        clave = (origen, destino)
        if clave not in self._alcance:
            vistos, pila, hay = {origen}, [origen], False
            while pila and not hay:
                for s in self.sucesores(pila.pop()):
                    if s == destino:
                        hay = True
                        break
                    if s not in vistos and s in self.nodos:
                        vistos.add(s)
                        pila.append(s)
            self._alcance[clave] = hay
        return self._alcance[clave]

    def bordes_de(self, nodo_id: str, definicion: str) -> list:
        n = self.nodos.get(nodo_id)
        return [self.nodos[b] for b in (n.bordes if n else []) if definicion in self.nodos[b].definiciones]


def _local(tag: str) -> str:
    return tag.split("}", 1)[-1]


def _etiqueta(n: Nodo) -> str:
    return n.nombre or n.id


def _xml_seguro(xml: str):
    """XML del usuario: sin DTD, sin entidades, sin referencias externas (XXE)."""
    return _fromstring(xml, forbid_dtd=True, forbid_entities=True, forbid_external=True)


def _extensiones(el) -> dict:
    """Atributos de extension (con espacio de nombres) que entiende el motor."""
    out = {}
    for k, v in el.attrib.items():
        if k.startswith("{") and _local(k) in _EXTENSIONES:
            out[_local(k)] = v
    return out


def leer_formulario(texto: Optional[str]) -> Optional[list]:
    """`formFields` (JSON) → lista de campos validos; None si no hay; ValueError si esta mal."""
    if not texto or not str(texto).strip():
        return None
    datos = json.loads(texto)
    if not isinstance(datos, list):
        raise ErrorConCodigo("bpm_formulario_no_lista", detail="formFields no es una lista")
    campos = []
    for c in datos:
        if not isinstance(c, dict) or not _NOMBRE_DE_VARIABLE.match(str(c.get("name", ""))):
            raise ErrorConCodigo("bpm_formulario_campo_sin_nombre", detail="campo sin nombre valido")
        tipo = c.get("type") or "string"
        if tipo not in TIPOS_DE_VARIABLE:
            raise ErrorConCodigo("bpm_formulario_tipo_no_valido", tipo=tipo, detail=f"tipo {tipo}")
        campos.append({"name": c["name"], "label": str(c.get("label") or c["name"])[:200], "type": tipo,
                       "required": bool(c.get("required")), "personal": bool(c.get("personal")),
                       "options": [str(o)[:200] for o in (c.get("options") or [])][:100]})
    return campos


def _proceso_con_inicio(raiz) -> tuple[Any, Optional[Problema]]:
    """El único proceso (piscina) con evento de inicio, o el problema que lo impide."""
    con_inicio = [p for p in raiz.iter(f"{_NS}process") if p.find(f"{_NS}startEvent") is not None]
    if not con_inicio:
        return None, Problema("no_start", "El diagrama no tiene evento de inicio")
    if len(con_inicio) > 1:
        return None, Problema("multiple_pools", "Hay varios procesos (piscinas) con inicio: no se soporta")
    return con_inicio[0], None


def _calles(proceso) -> dict:
    """id de elemento → nombre de su calle (lane)."""
    calles = {}
    for calle in proceso.iter(f"{_NS}lane"):
        for ref in calle.findall(f"{_NS}flowNodeRef"):
            if ref.text and calle.get("name"):
                calles[ref.text.strip()] = calle.get("name").strip()
    return calles


def _definiciones(el) -> list:
    return [_local(d.tag) for d in el if _local(d.tag).endswith("EventDefinition")]


@dataclass
class _Lectura:
    """Lo que se va reuniendo al recorrer el XML de un proceso."""
    calles: dict
    mensajes: dict
    errores: dict
    nodos: dict = field(default_factory=dict)
    flujos: dict = field(default_factory=dict)
    problemas: list = field(default_factory=list)
    avisos: list = field(default_factory=list)

    def flujo(self, el) -> None:
        cond = el.find(f"{_NS}conditionExpression")
        self.flujos[el.get("id")] = Flujo(el.get("id"), el.get("sourceRef"), el.get("targetRef"),
                                          (cond.text or "").strip() if cond is not None and cond.text else None,
                                          el.get("name"))

    def nodo(self, el, tipo: str, padre: Optional[str]) -> Nodo:
        defs = _definiciones(el)
        calle = self.calles.get(el.get("id")) or (self.nodos[padre].calle if padre and padre in self.nodos else None)
        n = Nodo(el.get("id"), tipo, el.get("name"), defecto=el.get("default"), calle=calle,
                 rol=rol_de_calle(calle), definiciones=defs, padre=padre, ext=_extensiones(el))
        self.nodos[n.id] = n
        _comprobar(el, n, defs, self.mensajes, self.errores, self.problemas, self.avisos)
        return n

    def ambito(self, contenedor, padre: Optional[str]) -> None:
        for hijo in contenedor:
            tipo = _local(hijo.tag)
            if tipo in _IGNORADOS:
                continue
            if tipo == "sequenceFlow":
                self.flujo(hijo)
                continue
            n = self.nodo(hijo, tipo, padre)
            if tipo == "subProcess" and n.tipo in _SOPORTADOS:
                self.ambito(hijo, n.id)
                self.inicio_de_subproceso(hijo, n)

    def inicio_de_subproceso(self, el, n: Nodo) -> None:
        internos = [c for c in el if _local(c.tag) == "startEvent"]
        simples = [c for c in internos if not _definiciones(c)]
        if len(simples) != 1 or len(internos) != 1:
            self.problemas.append(Problema("subprocess_without_start",
                                           f"el subproceso «{_etiqueta(n)}» necesita un único inicio simple",
                                           _etiqueta(n)))
        else:
            n.inicio_interno = simples[0].get("id")


def _enlazar_flujos(nodos: dict, flujos: dict, problemas: list) -> None:
    for f in flujos.values():
        if f.origen not in nodos or f.destino not in nodos:
            # Antes: KeyError (500) al llegar la ficha a un destino inexistente.
            problemas.append(Problema("dangling_flow", f"el flujo «{f.id}» une elementos que no existen", f.id))
            continue
        nodos[f.origen].salidas.append(f.id)
        nodos[f.destino].entradas.append(f.id)
        if f.condicion and _condicion(f.condicion) is None:
            problemas.append(Problema("bad_condition",
                                      f"condición que no se puede evaluar en el flujo «{f.id}»: {f.condicion}",
                                      f.nombre or f.id, f.condicion[:200]))


def _pegar_borde(n: Nodo, nodos: dict, problemas: list) -> None:
    host = nodos.get(n.adjunto or "")
    if host is None or host.tipo not in ACTIVIDADES:
        problemas.append(Problema("boundary_without_host",
                                  f"el evento de borde «{_etiqueta(n)}» no va pegado a una actividad",
                                  _etiqueta(n)))
        return
    host.bordes.append(n.id)
    n.padre = host.padre


def _tipar_compuerta(n: Nodo, flujos: dict, avisos: list) -> None:
    """Una compuerta con varias salidas sin condiciones es una decisión manual; con condiciones, avisa
    de las salidas que nunca se toman."""
    n.decision = not any(flujos[f].condicion for f in n.salidas)
    if n.decision:
        return
    for f in [flujos[f] for f in n.salidas if not flujos[f].condicion and f != n.defecto]:
        avisos.append(Problema("flow_never_taken",
                               f"la salida «{f.nombre or f.id}» de «{_etiqueta(n)}» no tiene condición "
                               "ni es la de por defecto: nunca se toma", f.nombre or f.id))


def _revisar_nodos(nodos: dict, flujos: dict, problemas: list, avisos: list) -> None:
    for n in nodos.values():
        if n.tipo == "boundaryEvent":
            _pegar_borde(n, nodos, problemas)
        if n.tipo in ("exclusiveGateway", "inclusiveGateway") and len(n.salidas) > 1:
            _tipar_compuerta(n, flujos, avisos)
        if n.defecto and n.defecto not in n.salidas:
            problemas.append(Problema("bad_default", f"la salida por defecto de «{_etiqueta(n)}» no sale de él",
                                      _etiqueta(n)))


def _elegir_inicio(nodos: dict, avisos: list) -> Optional[str]:
    """El inicio del proceso: el simple si lo hay; si tiene definición, se avisa."""
    inicios = [n for n in nodos.values() if n.tipo == "startEvent" and n.padre is None]
    if not inicios:
        return None
    simples = [n for n in inicios if not n.definiciones]
    inicio = (simples or inicios)[0]
    if inicio.id and inicio.definiciones:
        avisos.append(Problema("start_with_definition",
                               "el inicio tiene definición (mensaje o temporizador): se arranca a mano o por la API",
                               _etiqueta(inicio), ", ".join(inicio.definiciones)))
    return inicio.id


def _avisar_inalcanzables(g: Grafo) -> None:
    alcanzables, pila = {g.inicio}, [g.inicio]
    while pila:
        for s in g.sucesores(pila.pop()):
            if s in g.nodos and s not in alcanzables:
                alcanzables.add(s)
                pila.append(s)
    for n in g.nodos.values():
        if n.id not in alcanzables and n.tipo != "startEvent":
            g.avisos.append(Problema("unreachable", f"«{_etiqueta(n)}» no se alcanza desde el inicio",
                                     _etiqueta(n)))


def leer(xml: str) -> Grafo:
    """El grafo ejecutable del diagrama, lo que impide ejecutarlo y los avisos."""
    try:
        raiz = _xml_seguro(xml)
    except (ParseError, DefusedXmlException, ValueError, TypeError) as exc:
        # XML mal formado, los rechazos de defusedxml (DTD, entidades) y lo que no
        # es texto XML: el problema vuelve a la pantalla con su codigo.
        return Grafo({}, {}, None, [Problema("invalid_xml", f"XML no valido: {exc}", extra=str(exc)[:200])])
    proceso, problema = _proceso_con_inicio(raiz)
    if problema is not None:
        return Grafo({}, {}, None, [problema])
    lectura = _Lectura(
        calles=_calles(proceso),
        mensajes={m.get("id"): (m.get("name") or m.get("id")) for m in raiz.iter(f"{_NS}message")},
        errores={e.get("id"): (e.get("errorCode") or e.get("name") or e.get("id")) for e in raiz.iter(f"{_NS}error")},
    )
    lectura.ambito(proceso, None)
    nodos, flujos, problemas, avisos = lectura.nodos, lectura.flujos, lectura.problemas, lectura.avisos
    _enlazar_flujos(nodos, flujos, problemas)
    _revisar_nodos(nodos, flujos, problemas, avisos)
    inicio = _elegir_inicio(nodos, avisos)
    for n in nodos.values():
        if n.tipo != "endEvent" and not n.salidas and n.tipo in _SOPORTADOS:
            problemas.append(Problema("no_outgoing", f"«{_etiqueta(n)}» no tiene salida", _etiqueta(n)))
    g = Grafo(nodos, flujos, inicio, problemas, avisos)
    if inicio and not problemas:
        _avisar_inalcanzables(g)
    return g


@dataclass
class _Revision:
    """Lo que necesitan las comprobaciones de un elemento: el XML, su nodo y dónde anotar."""
    el: Any
    n: Nodo
    defs: list
    mensajes: dict
    errores: dict
    problemas: list

    @property
    def etq(self) -> str:
        return _etiqueta(self.n)

    def mal(self, code, texto, extra=None) -> None:
        self.problemas.append(Problema(code, texto, self.etq, extra))


def _soportado(r: _Revision) -> bool:
    """¿Sabe el motor ejecutar este elemento? Si no, deja el problema y no hay más que mirar."""
    tipo, etq, el = r.n.tipo, r.etq, r.el
    if tipo not in _SOPORTADOS:
        r.mal("unsupported_element", f"{tipo} «{etq}»", tipo)
        return False
    if tipo == "subProcess" and el.get("triggeredByEvent") == "true":
        r.mal("unsupported_element", f"subproceso de evento «{etq}»", "eventSubProcess")
        return False
    if any(_local(c.tag) in ("multiInstanceLoopCharacteristics", "standardLoopCharacteristics") for c in el):
        r.mal("unsupported_element", f"actividad múltiple o en bucle «{etq}»", "loop")
    if "compensateEventDefinition" in r.defs or el.get("isForCompensation") == "true":
        r.mal("unsupported_element", f"compensación «{etq}»", "compensation")
        return False
    return True


def _temporizador(r: _Revision) -> Optional[tuple]:
    timer = r.el.find(f"{_NS}timerEventDefinition")
    dur, fecha = timer.find(f"{_NS}timeDuration"), timer.find(f"{_NS}timeDate")
    if timer.find(f"{_NS}timeCycle") is not None:
        r.mal("invalid_timer", f"temporizador cíclico «{r.etq}»: no se soporta")
        return None
    if dur is not None and dur.text and _duracion(dur.text.strip()) is not None:
        return ("duration", dur.text.strip())
    if fecha is not None and fecha.text and _fecha(fecha.text.strip()) is not None:
        return ("date", fecha.text.strip())
    r.mal("invalid_timer", f"temporizador sin duración ni fecha válidas «{r.etq}»")
    return None


def _mensaje(r: _Revision) -> Optional[str]:
    d = r.el.find(f"{_NS}messageEventDefinition")
    ref = d.get("messageRef") if d is not None else r.el.get("messageRef")
    nombre = r.mensajes.get(ref) if ref else None
    if not nombre:
        r.mal("message_without_name", f"«{r.etq}» espera un mensaje sin nombre (messageRef)")
    return nombre


def _error_referido(r: _Revision, defecto: Optional[str]) -> Optional[str]:
    d = r.el.find(f"{_NS}errorEventDefinition")
    return r.errores.get(d.get("errorRef")) if d.get("errorRef") else defecto


def _espera_temporizador_o_mensaje(r: _Revision) -> bool:
    """Un evento que espera un temporizador o un mensaje; False si no es ninguno de los dos."""
    if r.defs == ["timerEventDefinition"]:
        r.n.temporizador = _temporizador(r)
    elif r.defs == ["messageEventDefinition"]:
        r.n.mensaje = _mensaje(r)
    else:
        return False
    return True


def _comprobar_fin(r: _Revision) -> None:
    defs = r.defs
    r.n.terminar = "terminateEventDefinition" in defs
    if "errorEventDefinition" in defs:
        r.n.error_code = _error_referido(r, "error")
    otras = [d for d in defs if d not in ("terminateEventDefinition", "errorEventDefinition")]
    if otras or len(defs) > 1:
        r.mal("end_with_definition", f"endEvent con {', '.join(defs)} «{r.etq}»", ", ".join(otras or defs))


def _comprobar_captura(r: _Revision) -> None:
    if not _espera_temporizador_o_mensaje(r):
        r.mal("catch_without_timer", f"intermediateCatchEvent sin temporizador ni mensaje «{r.etq}»")


def _comprobar_lanzamiento(r: _Revision) -> None:
    if r.defs:
        r.mal("throw_with_definition", f"intermediateThrowEvent con {', '.join(r.defs)} «{r.etq}»",
              ", ".join(r.defs))


def _comprobar_recepcion(r: _Revision) -> None:
    r.n.mensaje = _mensaje(r)


def _comprobar_borde(r: _Revision) -> None:
    n = r.n
    n.adjunto = r.el.get("attachedToRef")
    n.interrumpe = r.el.get("cancelActivity", "true") != "false"
    if _espera_temporizador_o_mensaje(r):
        return
    if r.defs == ["errorEventDefinition"]:
        n.error_code = _error_referido(r, None)
        n.interrumpe = True
        return
    r.mal("boundary_unsupported", f"evento de borde «{r.etq}» con {', '.join(r.defs) or 'ninguna definición'}",
          ", ".join(r.defs))


def _comprobar_llamada(r: _Revision) -> None:
    r.n.llamado = (r.el.get("calledElement") or "").strip() or None
    if not r.n.llamado:
        r.mal("call_without_target", f"la llamada «{r.etq}» no dice a qué proceso (calledElement)")


#: Lo propio de cada tipo de elemento; el resto de tipos no tiene comprobación propia.
_COMPROBAR_POR_TIPO = {
    "endEvent": _comprobar_fin,
    "intermediateCatchEvent": _comprobar_captura,
    "intermediateThrowEvent": _comprobar_lanzamiento,
    "receiveTask": _comprobar_recepcion,
    "boundaryEvent": _comprobar_borde,
    "callActivity": _comprobar_llamada,
}


def _es_objeto_json(texto: str) -> bool:
    try:
        return isinstance(json.loads(texto), dict)
    except ValueError:
        return False


def _reintentos_validos(texto: str) -> bool:
    try:
        return 0 <= int(texto) <= 20
    except ValueError:
        return False


def _comprobar_accion(r: _Revision) -> None:
    # import tardío: ciclo con app.services.bpmn_acciones
    from app.services.bpmn_acciones import ACCIONES
    ext, etq = r.n.ext, r.etq
    if ext["action"].strip() not in ACCIONES:
        r.mal("unknown_action", f"acción desconocida «{ext['action']}» en «{etq}»", ext["action"][:60])
    if ext.get("actionConfig") and not _es_objeto_json(ext["actionConfig"]):
        r.mal("bad_action_config", f"actionConfig de «{etq}» no es un objeto JSON")


def _comprobar_extensiones(r: _Revision) -> None:
    """Los atributos de extensión: acción automática, formulario, plazo y reintentos."""
    n, ext, etq = r.n, r.n.ext, r.etq
    if n.tipo in AUTOMATICOS and ext.get("action"):
        _comprobar_accion(r)
    if ext.get("formFields"):
        try:
            n.formulario = leer_formulario(ext["formFields"])
        except (ValueError, TypeError):
            r.mal("bad_form", f"formulario no válido en «{etq}»")
    if ext.get("dueIn") and _duracion(ext["dueIn"].strip()) is None:
        r.mal("invalid_due", f"plazo (dueIn) no válido en «{etq}»: {ext['dueIn']}", ext["dueIn"][:40])
    if ext.get("retries") and not _reintentos_validos(ext["retries"]):
        r.mal("bad_retries", f"reintentos no válidos en «{etq}» (0-20)")


def _comprobar(el, n: Nodo, defs: list, mensajes: dict, errores: dict, problemas: list, avisos: list) -> None:
    """Lo que el motor sabe hacer con este elemento, o el problema que lo impide."""
    r = _Revision(el, n, defs, mensajes, errores, problemas)
    if not _soportado(r):
        return
    propio = _COMPROBAR_POR_TIPO.get(n.tipo)
    if propio is not None:
        propio(r)
    _comprobar_extensiones(r)


def validar(xml: str) -> dict:
    """¿Se puede ejecutar este diagrama? Con los problemas (bloquean) y los avisos, cada uno con su codigo."""
    g = leer(xml)
    return {"executable": not g.problemas, "problems": [p.como_dict() for p in g.problemas],
            "warnings": [p.como_dict() for p in g.avisos]}


# ── Condiciones, duraciones y fechas ────────────────────────────────────────

# Paso 2 de FLUJOS_EN_BPM (P2, 30-11-2026): el lenguaje de condiciones es el común
# (`flujos_comunes.condiciones`, el árbol de políticas con traza). El texto BPMN se LEE con su
# adaptador (`variable op valor` con and/or; nunca se evalúa código) y se evalúa con el núcleo.
from app.services.flujos_comunes.condiciones import leer_texto_bpmn as _condicion
from app.services.flujos_comunes.condiciones import valor_bpmn as _valor  # noqa: F401


def cumple(texto: Optional[str], variables: dict) -> bool:
    return C.cumple(C.desde_texto_bpmn(texto or ""), variables)


_DURACION = re.compile(r"^P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?$")


def _duracion(texto: str) -> Optional[timedelta]:
    m = _DURACION.match(texto or "")
    if not m or not any(m.groups()):
        return None
    d, h, mi, s = (int(x or 0) for x in m.groups())
    return timedelta(days=d, hours=h, minutes=mi, seconds=s)


def _fecha(texto: str) -> Optional[datetime]:
    try:
        f = datetime.fromisoformat(str(texto).replace("Z", "+00:00"))
    except ValueError:
        return None
    return f if f.tzinfo else f.replace(tzinfo=timezone.utc)


def _interpolar(texto: str, variables: dict) -> str:
    """`${var}` dentro de un texto → su valor (solo sustitucion, nunca evaluacion)."""
    return re.sub(r"\$\{\s*([A-Za-z_][\w.]*)\s*\}", lambda m: str(variables.get(m.group(1), "")), texto or "")


# ── Variables ───────────────────────────────────────────────────────────────

def validar_variables(db: Session, org, variables: Optional[dict]) -> dict:
    """Las variables que llegan de la API, comprobadas (nombre y tamaño)."""
    # import tardío: los tests sustituyen `get_runtime_int`
    from app.services.settings_service import get_runtime_int

    variables = variables or {}
    if not isinstance(variables, dict):
        raise error(422, "bpm_variables_nombre_no_valido", nombres="?")
    malos = [k for k in variables if not isinstance(k, str) or not _NOMBRE_DE_VARIABLE.match(k)]
    if malos:
        raise error(422, "bpm_variables_nombre_no_valido", nombres=", ".join(map(str, malos[:10])))
    tope = get_runtime_int(db, "BPMN_MAX_VARIABLES_BYTES", org)
    tamano = len(json.dumps(variables, default=str).encode("utf8"))
    if tope and tamano > tope:
        raise error(413, "bpm_variables_demasiado_grandes", bytes=tamano, max=tope)
    return variables


def esquema(proc_o_texto) -> list:
    """Las variables declaradas de un proceso (`variables_schema`)."""
    texto = getattr(proc_o_texto, "variables_schema", proc_o_texto)
    if not texto:
        return []
    try:
        datos = json.loads(texto) if isinstance(texto, str) else texto
        return leer_formulario(json.dumps(datos)) or []
    except (ValueError, TypeError):
        return []


# Cada conversor devuelve el valor ya tipado o lanza ValueError/TypeError (→ 422).
def _a_texto(valor, opciones):
    if isinstance(valor, (dict, list)):
        raise ValueError
    return str(valor)[:5000]


def _a_numero(valor, opciones):
    if isinstance(valor, bool):
        raise ValueError
    return float(valor)


def _a_entero(valor, opciones):
    if isinstance(valor, bool) or float(valor) != int(float(valor)):
        raise ValueError
    return int(float(valor))


_VERDADEROS = ("true", "1", "yes", "si", "sí")
_FALSOS = ("false", "0", "no")


def _a_booleano(valor, opciones):
    if isinstance(valor, bool):
        return valor
    t = str(valor).strip().lower()
    if t in _VERDADEROS:
        return True
    if t in _FALSOS:
        return False
    raise ValueError


def _a_fecha(valor, opciones):
    return date.fromisoformat(str(valor)[:10]).isoformat()


def _a_opcion(valor, opciones):
    if opciones and str(valor) not in opciones:
        raise ValueError
    return str(valor)


_CONVERSORES = {
    "string": _a_texto, "text": _a_texto, "user": _a_texto,
    "number": _a_numero, "integer": _a_entero, "boolean": _a_booleano,
    "date": _a_fecha, "enum": _a_opcion,
}


def _tipar(nombre: str, valor, tipo: str, opciones: Optional[list] = None):
    """`valor` convertido a `tipo`, o 422 `bpm_variable_tipo_no_valido`. Un tipo desconocido no convierte."""
    conversor = _CONVERSORES.get(tipo)
    if valor is None or conversor is None:
        return valor
    try:
        return conversor(valor, opciones)
    except (TypeError, ValueError):
        raise error(422, "bpm_variable_tipo_no_valido", nombre=nombre, tipo=tipo)


def tipar_variables(campos: list, variables: dict, *, exigir: bool = False, solo_declaradas: bool = False) -> dict:
    """Variables convertidas a su tipo declarado.

    `exigir`: los campos `required` tienen que venir (formulario de una tarea).
    `solo_declaradas`: una variable que no es del formulario es un 422.
    """
    por_nombre = {c["name"]: c for c in campos}
    if solo_declaradas:
        sobran = [k for k in variables if k not in por_nombre]
        if sobran:
            raise error(422, "bpm_variable_no_declarada", nombres=", ".join(sobran[:10]))
    out = dict(variables)
    for c in campos:
        if c["name"] in variables:
            out[c["name"]] = _tipar(c["name"], variables[c["name"]], c["type"], c.get("options"))
        if exigir and c.get("required") and out.get(c["name"]) in (None, ""):
            raise error(422, "bpm_campo_obligatorio", nombre=c.get("label") or c["name"])
    return out


# ── Asignacion ──────────────────────────────────────────────────────────────

@dataclass
class Perfil:
    """Quien mira la bandeja o completa un paso: su rol y sus grupos (una consulta por peticion)."""
    id: str
    rol: Optional[str]
    admin: bool
    grupos: set = field(default_factory=set)     # "approval:<id>", "team:<id>"


def perfil(db: Optional[Session], user) -> Perfil:
    rol = getattr(user.role, "value", user.role)
    p = Perfil(user.id, rol, bool(getattr(user, "is_superadmin", False)) or rol == "admin")
    if db is None:
        return p
    for gid, miembros in db.query(ApprovalGroup.id, ApprovalGroup.member_ids).all():
        try:
            if user.id in json.loads(miembros or "[]"):
                p.grupos.add(f"approval:{gid}")
        except (TypeError, ValueError):
            continue
    for (gid,) in db.query(AgentGroupMember.group_id).filter(AgentGroupMember.user_id == user.id).all():
        p.grupos.add(f"team:{gid}")
    return p


def candidatos(paso: BPMNInstanceStep) -> list[str]:
    out = [t for t in (paso.candidate_groups or "").split(",") if t]
    if paso.candidate_role:
        out.append(f"role:{paso.candidate_role}")
    return out


def puede_completar(paso: BPMNInstanceStep, quien, db: Optional[Session] = None) -> bool:
    """¿Puede `quien` (usuario o `Perfil`) completar el paso? Admin siempre (salvo segregacion, aparte)."""
    p = quien if isinstance(quien, Perfil) else perfil(db, quien)
    if p.admin:
        return True
    if paso.assignee_user_id:
        return paso.assignee_user_id == p.id
    tokens = candidatos(paso)
    if not tokens:
        return True
    return any(t == f"role:{p.rol}" or t == f"user:{p.id}" or t in p.grupos for t in tokens)


