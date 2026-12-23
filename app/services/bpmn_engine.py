"""Motor de ejecucion de los procesos BPMN 2.0 guardados en /bpm.

Guia funcional y de administracion: `docs/BPM.md`. Historia: auditoria 2026-11
(el editor no ejecutaba nada), revision 16-11-2026 (decisiones manuales,
codigos traducibles), auditoria 22-11-2026 (las tareas de servicio ya no se
dan por hechas solas) y revision 23-11-2026 (migracion 204: todo lo de abajo
que no estaba).

El motor recorre el XML de la version **publicada** con fichas y guarda cada
elemento que atraviesa como un paso de la instancia (`bpmn_instance_steps`):
eso es tambien su historial. Una instancia se queda siempre en la version con
que arranco (salvo migracion explicita, `migrar`).

Elementos que ejecuta:

- **startEvent** (el de inicio sin definicion; los de mensaje o temporizador se
  aceptan como inicio manual con un aviso de validacion).
- **userTask, task, manualTask**: tarea humana en la bandeja. Asignacion por
  persona (`assignee`), candidatos (`candidateUsers`, `candidateGroups`: rol
  base, grupo de aprobacion o cola de agentes) o la calle (lane) del diagrama.
  Plazo de la tarea (`dueIn` ISO 8601 o `dueDate`): al vencer se escala
  (aviso y marca). Formulario (`formFields`): campos tipados que se validan al
  completar. `approval="true"`: la tarea es una aprobacion (segregacion).
- **serviceTask, sendTask, businessRuleTask, scriptTask**: con `action` (lista
  cerrada de `bpmn_acciones.ACCIONES`: ticket, cambio, demanda, aprobacion,
  politica, aviso, variables) se ejecutan solas en una cola con reintentos
  (`retries`) e incidente si se agotan; sin `action` esperan confirmacion
  humana (auditoria 22-11-2026). **Nunca se ejecuta codigo del diagrama**: un
  `scriptTask` sin accion es una tarea que confirma una persona.
- **receiveTask** e **intermediateCatchEvent** de mensaje: esperan el mensaje
  (`correlacionar`, por instancia o por clave de negocio).
- **intermediateCatchEvent** de temporizador (`timeDuration` o `timeDate`).
- **exclusiveGateway**: la primera condicion que se cumple, o la de por
  defecto; sin ninguna condicion, decision manual en la bandeja.
- **inclusiveGateway**: reparte por todas las salidas cuya condicion se cumple
  (o la de por defecto); sin condiciones, decision manual de una o varias
  salidas. Como union espera mientras quede alguna ficha que aun pueda llegar.
- **parallelGateway**: reparte por todas; como union espera una ficha por
  cada flujo de entrada.
- **subProcess** (incrustado): su inicio interno; termina cuando no le queda
  nada pendiente dentro.
- **callActivity** (`calledElement` = clave de otro proceso de la empresa):
  arranca una instancia hija con la version publicada y sigue cuando termina,
  con sus variables.
- **boundaryEvent**: temporizador (interrumpe o no), mensaje y error, sobre
  tareas, subprocesos y llamadas.
- **endEvent**: normal; de terminacion (corta su ambito); de error (lo captura
  el borde de error mas cercano; si nadie, la instancia falla).
- **intermediateThrowEvent** sin definicion: pasa.

Lo demas (compensacion, senales, escalados BPMN, condicionales, enlaces,
compuertas complejas o por eventos, subprocesos de evento, transacciones,
temporizadores ciclicos) hace que el diagrama no se pueda publicar: mejor no
arrancar que quedarse a medias. `validar()` devuelve los problemas (bloquean) y
los avisos (no bloquean) con un codigo por problema (`bpm.problema_<code>`).

Seguridad: el XML se parsea con `defusedxml` sin DTD (sin XXE ni expansion de
entidades); las condiciones son comparaciones simples (`var op valor`), no
codigo; las acciones automaticas son una lista cerrada.
"""
from __future__ import annotations

import json
import logging
from datetime import timedelta
from typing import Iterable, Optional

from sqlalchemy.orm import Session, contains_eager

from app.core.codigos_de_error import error
from app.services.textos_de_salida import texto_para
from app.models.bpmn_process import (BPMNInstance, BPMNInstanceStep, BPMNProcess, BPMNProcessStatus,
                                     BPMNProcessVersion)


logger = logging.getLogger(__name__)

# PENDIENTE 156 (22-12-2026): el fichero tenia 2.600 lineas; la lectura, la simulacion y las vistas
# viven en `app/services/bpmn_motor/` y se reexportan aqui con su nombre de siempre.
from app.services.bpmn_motor.definicion import (  # noqa: F401
    _NS, CONTECFLOW_NS, _EXTENSIONES, HUMANOS, AUTOMATICOS, ACTIVIDADES,
    _SOPORTADOS, _IGNORADOS, ESPERA_TAREA, ESPERA_DECISION, ESPERA_TEMPORIZADOR, ESPERA_UNION,
    ESPERA_MENSAJE, ESPERA_SUBPROCESO, ESPERA_LLAMADA, ESPERA_TRABAJO, ESPERA_REINTENTO, ESPERA_INCIDENTE,
    ESPERA_APROBACION, ESPERAS_HUMANAS, ESTADOS_DE_INSTANCIA, _TERMINADOS, TIPOS_DE_VARIABLE, _MAX_PROFUNDIDAD,
    _ALIAS_DE_ROL, _NOMBRE_DE_VARIABLE, _EXPRESION, rol_de_calle, Nodo, Flujo,
    Problema, Grafo, _local, _etiqueta, _xml_seguro, _extensiones,
    leer_formulario, _proceso_con_inicio, _calles, _definiciones, _Lectura, _enlazar_flujos,
    _pegar_borde, _tipar_compuerta, _revisar_nodos, _elegir_inicio, _avisar_inalcanzables, leer,
    _Revision, _soportado, _temporizador, _mensaje, _error_referido, _espera_temporizador_o_mensaje,
    _comprobar_fin, _comprobar_captura, _comprobar_lanzamiento, _comprobar_recepcion, _comprobar_borde, _comprobar_llamada,
    _COMPROBAR_POR_TIPO, _es_objeto_json, _reintentos_validos, _comprobar_accion, _comprobar_extensiones, _comprobar,
    validar, _condicion, _valor, cumple, _DURACION,
    _duracion, _fecha, _interpolar, validar_variables, esquema, _a_texto,
    _a_numero, _a_entero, _VERDADEROS, _FALSOS, _a_booleano, _a_fecha,
    _a_opcion, _CONVERSORES, _tipar, tipar_variables, Perfil, perfil,
    candidatos, puede_completar,
)
from app.services.bpmn_motor.apoyo import (  # noqa: F401
    _Resolutor, _valor_de, _candidatos_del_paso, _plazo_del_paso, _asignar, _ahora,
    _MARCAS_DE_PASO, _CERROJO_DE_MARCAS, _marca_de_paso, _aware, version_ejecutable, _Grafos,
    _grafo, _variables, _json, es_humano, _proceso_de,
)
from app.services.bpmn_motor.simulacion import (  # noqa: F401
    _Simulacion, simular,
)
from app.services.bpmn_motor.vistas import (  # noqa: F401
    serializar, serializar_paso, _de_la_organizacion, proceso_para_arrancar, instancia, _personas,
    detalle, _PATRON_UUID, _CLAVES_TECNICAS, _RAMIFICAN, _grafo_o_nada, _posibles_ids,
    _es_clave_de_id, _valor_legible, datos_legibles, _aprobado, _resultado_legible, _siguientes,
    por_delante, gestiona_procesos, puede_ver, instancia_visible, _nombres, _las_que_ve,
    listar, bandeja,
)
from app.services.entrada_service import organizacion_desactivada
from app.services.service_desk.ticket_events import como_organizacion


def _limite(db: Session, org) -> int:
    from app.core.config import settings
    # import tardío: los tests sustituyen `get_runtime_int`
    from app.services.settings_service import get_runtime_int
    # Un 0 o un valor vacio en Ajustes no quita la proteccion contra bucles.
    return get_runtime_int(db, "BPMN_MAX_AUTOMATIC_STEPS", org) or settings.BPMN_MAX_AUTOMATIC_STEPS


def _paso(db, inst, nodo: Nodo, estado: str, **kw) -> BPMNInstanceStep:
    # FLUJOS_EN_BPM P4: la hora del paso la pone el motor (con microsegundos). Con la del servidor,
    # todos los pasos de una misma transaccion (PostgreSQL: `now()` es la de su inicio) empataban y el
    # historial salia desordenado.
    kw.setdefault("created_at", _marca_de_paso())
    p = BPMNInstanceStep(instance_id=inst.id, organization_id=inst.organization_id, element_id=nodo.id,
                         element_type=nodo.tipo, name=nodo.nombre, status=estado,
                         completed_at=_ahora() if estado == "completed" else None, **kw)
    db.add(p)
    return p


def _activos(db: Session, inst: BPMNInstance) -> list[BPMNInstanceStep]:
    db.flush()
    return db.query(BPMNInstanceStep).filter(BPMNInstanceStep.instance_id == inst.id,
                                             BPMNInstanceStep.status == "active").all()


def _cerrar_paso(p: BPMNInstanceStep, estado: str = "cancelled") -> None:
    p.status = estado
    p.completed_at = _ahora()


def _fallar(inst: BPMNInstance, codigo: str, motivo: str, **params) -> None:
    inst.status = "failed"
    inst.error = motivo[:500]
    inst.error_code = codigo
    inst.error_params = json.dumps(params, default=str) if params else None
    inst.ended_at = _ahora()


#: Método de `_Corrida` que trata la llegada de una ficha a cada tipo de elemento; los demás, `_entrar_y_seguir`.
_ENTRADA_POR_TIPO = {
    **{t: "_entrar_tarea" for t in HUMANOS},
    **{t: "_entrar_automatico" for t in AUTOMATICOS},
    "receiveTask": "_entrar_espera_de_mensaje",
    "intermediateCatchEvent": "_entrar_captura",
    "endEvent": "_entrar_fin",
    "exclusiveGateway": "_entrar_compuerta",
    "inclusiveGateway": "_entrar_compuerta",
    "parallelGateway": "_entrar_paralela",
    "subProcess": "_entrar_subproceso",
    "callActivity": "_entrar_llamada",
}


class _Corrida:
    """Una pasada del motor sobre una instancia: la cola de fichas y lo que hace falta para moverlas."""

    def __init__(self, db: Session, inst: BPMNInstance, g: Grafo, profundidad: int = 0, avisar_padre: bool = True):
        self.db, self.inst, self.g = db, inst, g
        self.avisar_padre = avisar_padre   # False: la llamada que la arranco mira el resultado ella misma
        self.pendientes: list[tuple[str, Optional[str]]] = []
        self.resolutor = _Resolutor(db, inst.organization_id)
        self.profundidad = profundidad
        self.avisos: list[tuple[str, BPMNInstanceStep]] = []   # (user_id, paso) a avisar al terminar

    # -- fichas --
    def salir(self, n: Nodo, flujos: Optional[Iterable[str]] = None) -> None:
        for f in (n.salidas if flujos is None else flujos):
            self.pendientes.append((self.g.flujos[f].destino, f))

    def quitar_fichas(self, ambito: Optional[str]) -> None:
        self.pendientes = [(nid, f) for nid, f in self.pendientes if not self.g.dentro(nid, ambito)]

    # -- bucle --
    def avanzar(self, entradas: list[tuple[str, Optional[str]]]) -> None:
        self.pendientes += entradas
        limite = _limite(self.db, self.inst.organization_id)
        vueltas = 0
        while self.inst.status == "running":
            if not self.pendientes:
                if self.revisar():
                    continue
                break
            vueltas += 1
            if vueltas > limite:
                _fallar(self.inst, "loop_limit", f"Más de {limite} pasos automáticos seguidos: ¿un bucle sin espera?",
                        limit=limite)
                break
            nodo_id, flujo = self.pendientes.pop(0)
            if nodo_id in self.g.nodos:
                self.entrar(self.g.nodos[nodo_id], flujo)
        self.db.flush()
        if self.inst.status == "running" and not _activos(self.db, self.inst):
            self.inst.status = "completed"
            self.inst.ended_at = _ahora()
        if self.inst.status in _TERMINADOS and self.avisar_padre:
            _al_terminar(self.db, self.inst, self.profundidad)
        if self.inst.status in _TERMINADOS:
            _al_terminar_flujo(self.db, self.inst)
        self.avisar()

    def revisar(self) -> bool:
        """Sin fichas en la cola: uniones inclusivas que ya pueden pasar y subprocesos vacios."""
        activos = _activos(self.db, self.inst)
        hubo = False
        for p in activos:
            n = self.g.nodos.get(p.element_id)
            if n is None or p.status != "active":
                continue
            if p.wait_kind == ESPERA_UNION and n.tipo == "inclusiveGateway":
                otros = [q for q in activos if q.id != p.id and q.status == "active"]
                if not any(self.g.alcanza(q.element_id, n.id) for q in otros if q.element_id in self.g.nodos):
                    _cerrar_paso(p, "completed")
                    self.repartir(n)
                    hubo = True
            elif p.wait_kind == ESPERA_SUBPROCESO:
                dentro = [q for q in activos if q.status == "active" and self.g.dentro(q.element_id, n.id)]
                if not dentro:
                    _cerrar_paso(p, "completed")
                    self.cancelar_bordes(n.id)
                    self.salir(n)
                    hubo = True
        return hubo

    # -- elementos --
    def entrar(self, n: Nodo, flujo: Optional[str]) -> None:
        """Una ficha llega a `n`: lo que hace depende del tipo de elemento (`_ENTRADA_POR_TIPO`)."""
        variables = _variables(self.inst)
        metodo = _ENTRADA_POR_TIPO.get(n.tipo, "_entrar_y_seguir")
        getattr(self, metodo)(n, flujo, variables)

    def _entrar_tarea(self, n: Nodo, flujo: Optional[str], variables: dict) -> None:
        """Paso humano (o automático sin acción): queda esperando a una persona."""
        extra = {"result": json.dumps({"automatic": False, "tipo": n.tipo})} if n.tipo in AUTOMATICOS else {}
        if n.es_aprobacion:
            extra = {"result": json.dumps({**_json(extra.get("result")), "approval": True})}
        asignacion = _asignar(self.resolutor, self.inst, n, variables)
        p = _paso(self.db, self.inst, n, "active", wait_kind=ESPERA_TAREA, **asignacion, **extra)
        if asignacion.get("assignee_user_id"):
            self.avisos.append((asignacion["assignee_user_id"], p))
        self.crear_bordes(n)

    def _entrar_automatico(self, n: Nodo, flujo: Optional[str], variables: dict) -> None:
        if not n.accion:
            self._entrar_tarea(n, flujo, variables)
            return
        _paso(self.db, self.inst, n, "active", wait_kind=ESPERA_TRABAJO, due_at=_ahora(), candidate_role=n.rol,
              result=json.dumps({"automatic": True, "action": n.accion}))
        self.crear_bordes(n)

    def _entrar_espera_de_mensaje(self, n: Nodo, flujo: Optional[str], variables: dict) -> None:
        _paso(self.db, self.inst, n, "active", wait_kind=ESPERA_MENSAJE, result=json.dumps({"message": n.mensaje}))
        self.crear_bordes(n)

    def _entrar_captura(self, n: Nodo, flujo: Optional[str], variables: dict) -> None:
        """Evento intermedio: espera un mensaje o un temporizador."""
        if n.mensaje:
            self._entrar_espera_de_mensaje(n, flujo, variables)
            return
        clase, texto = n.temporizador
        vence = _ahora() + _duracion(texto) if clase == "duration" else _fecha(texto)
        _paso(self.db, self.inst, n, "active", due_at=vence, wait_kind=ESPERA_TEMPORIZADOR)

    def _entrar_fin(self, n: Nodo, flujo: Optional[str], variables: dict) -> None:
        """Fin: con error lo lanza; de terminación cancela su ámbito (el proceso entero si no tiene padre)."""
        _paso(self.db, self.inst, n, "completed", **({"result": json.dumps({"error": n.error_code})} if n.error_code else {}))
        if n.error_code:
            self.lanzar_error(n.padre, n.error_code, desde=n.id)
            return
        if not n.terminar:
            return
        self.cancelar_ambito(n.padre)
        if n.padre is None:
            self.inst.status = "completed"
            self.inst.ended_at = _ahora()

    def _entrar_compuerta(self, n: Nodo, flujo: Optional[str], variables: dict) -> None:
        if n.tipo == "inclusiveGateway" and len(n.entradas) > 1:
            self.llegar_a_union(n, flujo)
            return
        self.repartir(n)

    def _entrar_paralela(self, n: Nodo, flujo: Optional[str], variables: dict) -> None:
        if len(n.entradas) > 1:
            self.llegar_a_union(n, flujo)
            return
        self._entrar_y_seguir(n, flujo, variables)

    def _entrar_subproceso(self, n: Nodo, flujo: Optional[str], variables: dict) -> None:
        _paso(self.db, self.inst, n, "active", wait_kind=ESPERA_SUBPROCESO)
        self.crear_bordes(n)
        self.pendientes.append((n.inicio_interno, None))

    def _entrar_llamada(self, n: Nodo, flujo: Optional[str], variables: dict) -> None:
        p = _paso(self.db, self.inst, n, "active", wait_kind=ESPERA_LLAMADA)
        self.crear_bordes(n)
        self.db.flush()
        self.llamar(n, p, variables)

    def _entrar_y_seguir(self, n: Nodo, flujo: Optional[str], variables: dict) -> None:
        """startEvent, parallelGateway de reparto, throw sin definicion: se cumple y sigue."""
        _paso(self.db, self.inst, n, "completed")
        self.salir(n)

    def repartir(self, n: Nodo) -> None:
        """Salida de una compuerta exclusiva o inclusiva (o union inclusiva ya completa)."""
        if len(n.salidas) <= 1:
            _paso(self.db, self.inst, n, "completed")
            self.salir(n)
            return
        if n.decision:
            res = {"multiple": True} if n.tipo == "inclusiveGateway" else {}
            _paso(self.db, self.inst, n, "active", candidate_role=n.rol, wait_kind=ESPERA_DECISION,
                  **({"result": json.dumps(res)} if res else {}),
                  **{k: v for k, v in _asignar(self.resolutor, self.inst, n, _variables(self.inst)).items()
                     if k != "candidate_role"})
            return
        _paso(self.db, self.inst, n, "completed")
        variables = _variables(self.inst)
        con = [f for f in n.salidas if f != n.defecto and self.g.flujos[f].condicion
               and cumple(self.g.flujos[f].condicion, variables)]
        if n.tipo == "exclusiveGateway":
            con = con[:1]
        elegidos = con or ([n.defecto] if n.defecto else [])
        if not elegidos:
            _fallar(self.inst, "no_route",
                    f"Ninguna condición de «{_etiqueta(n)}» se cumple y no hay salida por defecto",
                    element=_etiqueta(n))
            return
        self.salir(n, elegidos)

    def llegar_a_union(self, n: Nodo, flujo: Optional[str]) -> None:
        """Una ficha llega a una union. Paralela: una por flujo de entrada. Inclusiva: la decide `revisar`."""
        self.db.flush()
        union = self.db.query(BPMNInstanceStep).filter(
            BPMNInstanceStep.instance_id == self.inst.id, BPMNInstanceStep.element_id == n.id,
            BPMNInstanceStep.status == "active").first()
        if union is None:
            union = _paso(self.db, self.inst, n, "active", arrived=0, wait_kind=ESPERA_UNION,
                          result=json.dumps({"flows": []}))
        llegados = _json(union.result).get("flows") or []
        if flujo and flujo not in llegados:
            llegados.append(flujo)
        union.result = json.dumps({"flows": llegados})
        union.arrived = (union.arrived or 0) + 1
        if n.tipo == "parallelGateway" and set(n.entradas) <= set(llegados):
            _cerrar_paso(union, "completed")
            self.salir(n)

    def crear_bordes(self, host: Nodo) -> None:
        for bid in host.bordes:
            b = self.g.nodos[bid]
            if b.temporizador:
                clase, texto = b.temporizador
                vence = _ahora() + _duracion(texto) if clase == "duration" else _fecha(texto)
                _paso(self.db, self.inst, b, "active", due_at=vence, wait_kind=ESPERA_TEMPORIZADOR,
                      result=json.dumps({"boundary": host.id}))
            elif b.mensaje:
                _paso(self.db, self.inst, b, "active", wait_kind=ESPERA_MENSAJE,
                      result=json.dumps({"message": b.mensaje, "boundary": host.id}))

    def cancelar_bordes(self, host_id: str) -> None:
        bordes = set(self.g.nodos[host_id].bordes) if host_id in self.g.nodos else set()
        if not bordes:
            return
        for p in _activos(self.db, self.inst):
            if p.element_id in bordes:
                _cerrar_paso(p)

    def cancelar_paso(self, p: BPMNInstanceStep) -> None:
        """Cancela un paso activo y lo que cuelga de el (aprobacion abierta, instancia hija)."""
        if p.status != "active":
            return
        _cerrar_paso(p)
        if p.wait_kind == ESPERA_APROBACION:
            # import tardío: ciclo con app.services.approval_engine.fuentes
            from app.services.approval_engine import fuentes
            fuentes.cerrar(self.db, TIPO_DE_APROBACION, p.id, "cancelled", "BPM")
        if p.wait_kind == ESPERA_LLAMADA:
            for hija in self.db.query(BPMNInstance).filter(BPMNInstance.parent_step_id == p.id,
                                                           BPMNInstance.status.in_(("running", "suspended"))).all():
                _cancelar_instancia(self.db, hija)

    def cancelar_ambito(self, ambito: Optional[str]) -> None:
        """Termina todo lo activo dentro de `ambito` (None: la instancia entera) y sus fichas."""
        for p in _activos(self.db, self.inst):
            if self.g.dentro(p.element_id, ambito) or p.element_id not in self.g.nodos and ambito is None:
                self.cancelar_paso(p)
        self.quitar_fichas(ambito)

    def interrumpir(self, host: Nodo) -> None:
        """Un borde que interrumpe: cancela la actividad, lo de dentro y sus otros bordes."""
        for p in _activos(self.db, self.inst):
            if p.element_id == host.id or p.element_id in host.bordes or self.g.dentro(p.element_id, host.id):
                self.cancelar_paso(p)
        self.quitar_fichas(host.id)

    def lanzar_error(self, ambito: Optional[str], codigo: str, desde: Optional[str] = None) -> bool:
        """Un error BPMN: lo captura el borde de error mas cercano; si no, sube al padre o falla."""
        cadena = []
        if desde and desde in self.g.nodos and self.g.nodos[desde].tipo in ACTIVIDADES:
            cadena.append(desde)
        a = ambito
        while a is not None:
            cadena.append(a)
            a = self.g.nodos[a].padre
        for host_id in cadena:
            for b in self.g.bordes_de(host_id, "errorEventDefinition"):
                if b.error_code in (None, codigo):
                    self.interrumpir(self.g.nodos[host_id])
                    _paso(self.db, self.inst, b, "completed", result=json.dumps({"error": codigo}))
                    self.salir(b)
                    return True
        self.cancelar_ambito(None)
        self.pendientes.clear()
        _fallar(self.inst, "bpmn_error", f"Error BPMN «{codigo}» sin capturar", code=codigo)
        return False

    def llamar(self, n: Nodo, paso: BPMNInstanceStep, variables: dict) -> None:
        """callActivity: arranca la hija con la version publicada del proceso llamado."""
        if self.profundidad >= _MAX_PROFUNDIDAD:
            self.lanzar_error(n.padre, "call_depth", desde=n.id)
            return
        q = self.db.query(BPMNProcess).filter(BPMNProcess.key == n.llamado, BPMNProcess.is_active.is_(True))
        if self.inst.organization_id:
            q = q.filter(BPMNProcess.organization_id == self.inst.organization_id)
        proc = q.first()
        try:
            if proc is None:
                raise error(404, "no_encontrado", que="proceso")
            if proc.status == BPMNProcessStatus.archived:
                raise error(409, "bpm_proceso_archivado")
            v = version_ejecutable(self.db, proc)
            g = leer(v.bpmn_xml)
            if g.problemas:
                raise error(422, "bpm_diagrama_no_ejecutable", problemas="; ".join(map(str, g.problemas[:5])))
        except Exception:  # el motivo concreto va en el paso; la ficha sigue como error BPMN
            logger.info("BPMN: la llamada %s de la instancia %s no arranca", n.llamado, self.inst.id, exc_info=True)
            paso.result = json.dumps({"called": n.llamado, "error": "call_failed"})
            self.lanzar_error(n.padre, "call_failed", desde=n.id)
            return
        hija = BPMNInstance(process_id=proc.id, version=v.version, organization_id=self.inst.organization_id,
                            status="running", variables=json.dumps(variables),
                            started_by_user_id=self.inst.started_by_user_id, business_key=self.inst.business_key,
                            parent_instance_id=self.inst.id, parent_step_id=paso.id)
        self.db.add(hija)
        self.db.flush()
        paso.result = json.dumps({"called": n.llamado, "child": hija.id})
        _Corrida(self.db, hija, g, self.profundidad + 1, avisar_padre=False).avanzar([(g.inicio, None)])
        # La hija puede terminar sin esperar nada: se sigue aqui mismo, en esta corrida.
        if hija.status == "completed":
            self.inst.variables = json.dumps({**_variables(self.inst), **_variables(hija)})
            _cerrar_paso(paso, "completed")
            self.cancelar_bordes(n.id)
            self.salir(n)
        elif hija.status in ("failed", "cancelled"):
            codigo = _json(hija.error_params).get("code") or "call_failed"
            self.lanzar_error(n.padre, codigo, desde=n.id)

    # -- avisos --
    def avisar(self) -> None:
        for uid, p in self.avisos:
            _avisar_asignacion(self.db, uid, self.inst, p)
        self.avisos = []


def _avanzar(db: Session, inst: BPMNInstance, g: Grafo, entradas: list[tuple[str, Optional[str]]]) -> None:
    """Compatibilidad: entra en cada (nodo, flujo por el que llega) y sigue hasta que todo espera."""
    _Corrida(db, inst, g).avanzar(entradas)


def _al_terminar(db: Session, inst: BPMNInstance, profundidad: int = 0) -> None:
    """Una instancia hija termina: su padre sigue (completada) o recibe un error (fallida o cancelada)."""
    if not inst.parent_step_id or not inst.parent_instance_id:
        return
    padre = db.query(BPMNInstance).filter(BPMNInstance.id == inst.parent_instance_id).first()
    paso = db.query(BPMNInstanceStep).filter(BPMNInstanceStep.id == inst.parent_step_id).first()
    if padre is None or paso is None or padre.status != "running" or paso.status != "active":
        return
    g = _grafo(db, padre)
    n = g.nodos.get(paso.element_id)
    if n is None:
        return
    corrida = _Corrida(db, padre, g, max(0, profundidad - 1))
    if inst.status == "completed":
        padre.variables = json.dumps({**_variables(padre), **_variables(inst)})
        _cerrar_paso(paso, "completed")
        corrida.cancelar_bordes(n.id)
        corrida.salir(n)
    else:
        codigo = inst.error_params and _json(inst.error_params).get("code") or \
            ("call_cancelled" if inst.status == "cancelled" else "call_failed")
        corrida.lanzar_error(n.padre, codigo, desde=n.id)
    corrida.avanzar([])


def _al_terminar_flujo(db: Session, inst: BPMNInstance) -> None:
    """FLUJOS_EN_BPM P4: una instancia de un flujo de otro editor termina → su motor de origen lo anota
    (contadores del flujo de automatización, motivo legible del fallo). Idempotente."""
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.flujos_comunes import en_bpmn
    if not getattr(inst, "origen_tipo", None):
        return
    en_bpmn.al_terminar(db, inst)


def _cancelar_instancia(db: Session, inst: BPMNInstance) -> None:
    """Cancela la instancia, sus pasos activos (con aprobaciones abiertas) y sus hijas."""
    g = None
    try:
        g = _grafo(db, inst)
    except Exception:  # sin diagrama se cancela igual paso a paso
        logger.debug("BPMN: cancelar %s sin grafo", inst.id, exc_info=True)
    corrida = _Corrida(db, inst, g or Grafo({}, {}, None, []))
    for p in _activos(db, inst):
        corrida.cancelar_paso(p)
    inst.status = "cancelled"
    inst.ended_at = _ahora()


def _avisar_asignacion(db: Session, user_id: str, inst: BPMNInstance, paso: BPMNInstanceStep) -> None:
    """Aviso en la campana a quien se le asigna una tarea. Un fallo del aviso no para el proceso."""
    try:
        from app.services.notifications import notify_user
        nombre = paso.name or paso.element_id
        notify_user(db, user_id, "task_assigned", texto_para(db, "bpm.tarea_asignada", user_id=user_id, tarea=nombre), None, "bpmn_instance", inst.id,
                    "/inbox?tab=procesos", aviso={"titulo": "bpm.tarea_asignada", "params": {"tarea": nombre}})
    except Exception:  # accesorio
        logger.warning("BPMN: no se pudo avisar de la tarea %s", paso.id, exc_info=True)


TIPO_DE_APROBACION = "bpmn_step"


def iniciar(db: Session, proc: BPMNProcess, user, variables: Optional[dict] = None,
            business_key: Optional[str] = None) -> BPMNInstance:
    if proc.status == BPMNProcessStatus.archived:
        raise error(409, "bpm_proceso_archivado")
    variables = validar_variables(db, proc.organization_id, variables)
    variables = tipar_variables(esquema(proc), variables)
    v = version_ejecutable(db, proc)
    g = leer(v.bpmn_xml)
    if g.problemas:
        raise error(422, "bpm_diagrama_no_ejecutable", problemas="; ".join(map(str, g.problemas[:20])))
    inst = BPMNInstance(process_id=proc.id, version=v.version, organization_id=proc.organization_id,
                        status="running", variables=json.dumps(variables), started_by_user_id=user.id,
                        business_key=(business_key or "").strip()[:120] or None)
    db.add(inst)
    db.flush()
    _Corrida(db, inst, g).avanzar([(g.inicio, None)])
    _auditar(db, user, "CREATE", inst, proc.name, {"version": v.version, "status": inst.status,
                                                   "business_key": inst.business_key})
    db.commit()
    ejecutar_trabajos(db, instancia_id=inst.id)
    return inst


def _es_aprobacion(paso: BPMNInstanceStep) -> bool:
    return paso.wait_kind in (ESPERA_DECISION, ESPERA_APROBACION) or bool(_json(paso.result).get("approval"))


def exigir_segregacion(db: Session, inst: BPMNInstance, paso: BPMNInstanceStep, user) -> None:
    """Quien diseño o publico la version que corre no aprueba en ella, si la empresa lo exige.

    Ajuste `BPMN_SEGREGACION_DE_FUNCIONES` (por empresa, apagado de serie).
    Aplica a decisiones, tareas marcadas `approval` y aprobaciones del motor.
    El admin no se la salta: la segregacion es justo para el que puede todo.
    """
    # import tardío: los tests sustituyen `get_runtime_bool`
    from app.services.settings_service import get_runtime_bool
    if not _es_aprobacion(paso) or not get_runtime_bool(db, "BPMN_SEGREGACION_DE_FUNCIONES", inst.organization_id,
                                                         default=False):
        return
    v = db.query(BPMNProcessVersion).filter(BPMNProcessVersion.process_id == inst.process_id,
                                            BPMNProcessVersion.version == inst.version).first()
    if v is not None and user.id in (v.created_by_user_id, v.published_by_user_id):
        # import tardío: los tests sustituyen `audit_log`
        from app.services.audit import audit_log
        audit_log(db, user, "SOD_BLOCKED", "bpmn_instance", inst.id, None,
                  new_values={"step_id": paso.id, "version": inst.version})
        db.commit()
        raise error(403, "bpm_segregacion_de_funciones")


def _paso_a_completar(db: Session, inst: BPMNInstance, paso_id: str, user) -> BPMNInstanceStep:
    """El paso pendiente que `user` puede completar, o el error que lo impide (404/409/403/segregación)."""
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.flujos_comunes import en_bpmn
    paso = db.query(BPMNInstanceStep).filter(BPMNInstanceStep.id == paso_id,
                                             BPMNInstanceStep.instance_id == inst.id).first()
    if paso is None:
        raise error(404, "no_encontrado", detail="Paso no encontrado", que="paso")
    if inst.status != "running" or paso.status != "active" or not es_humano(paso):
        raise error(409, "bpm_paso_no_pendiente")
    if not puede_completar(paso, user, db):
        raise error(403, "bpm_paso_de_otro_rol", rol=paso.candidate_role or "-")
    exigir_segregacion(db, inst, paso, user)
    if getattr(inst, "origen_tipo", None):
        # FLUJOS_EN_BPM P4: la aprobación de un flujo del diseñador lleva la segregación común (quien
        # lanzó la ejecución no la aprueba), también si se decide desde la bandeja del BPM.
        en_bpmn.antes_de_completar(db, inst, paso, user)
    return paso


def _completar_con_error(db: Session, inst: BPMNInstance, paso: BPMNInstanceStep, n: Nodo, g: Grafo,
                         corrida: "_Corrida", user, variables: dict, error_code: str) -> BPMNInstance:
    """Quien confirma una tarea puede decir que fallo: lo captura su borde de error."""
    if not any(b.error_code in (None, error_code) for b in g.bordes_de(n.id, "errorEventDefinition")):
        raise error(422, "bpm_error_sin_captura", codigo=error_code)
    variables = tipar_variables(esquema(_proceso_de(db, inst)), variables)
    if variables:
        inst.variables = json.dumps({**_variables(inst), **variables})
    _anotar(paso, user, {**variables, "error_code": error_code})
    corrida.lanzar_error(n.padre, error_code, desde=n.id)
    corrida.avanzar([])
    _auditar(db, user, "UPDATE", inst, None, {"step": paso.element_id, "error_code": error_code})
    db.commit()
    ejecutar_trabajos(db, instancia_id=inst.id)
    return inst


def _salidas_elegidas(paso: BPMNInstanceStep, n: Nodo, flow_id: Optional[str],
                      flow_ids: Optional[list]) -> Optional[list]:
    """En una decisión manual, las salidas elegidas (sin repetir); None en otro paso. 422 si no valen."""
    if paso.wait_kind != ESPERA_DECISION:
        return None
    multiple = bool(_json(paso.result).get("multiple"))
    elegidas = [f for f in (flow_ids or ([flow_id] if flow_id else [])) if f]
    if not elegidas or any(f not in n.salidas for f in elegidas) or (len(elegidas) > 1 and not multiple):
        raise error(422, "bpm_elige_salida")
    return list(dict.fromkeys(elegidas))


def completar(db: Session, inst: BPMNInstance, paso_id: str, user, variables: Optional[dict] = None,
              flow_id: Optional[str] = None, flow_ids: Optional[list] = None,
              error_code: Optional[str] = None) -> BPMNInstance:
    paso = _paso_a_completar(db, inst, paso_id, user)
    variables = validar_variables(db, inst.organization_id, variables)
    g = _grafo(db, inst)
    n = g.nodos.get(paso.element_id)
    if n is None:
        raise error(409, "bpm_paso_fuera_de_diagrama")
    corrida = _Corrida(db, inst, g)
    if error_code:
        return _completar_con_error(db, inst, paso, n, g, corrida, user, variables, error_code)
    salidas = _salidas_elegidas(paso, n, flow_id, flow_ids)
    if n.formulario:
        variables = tipar_variables(n.formulario, variables, exigir=True, solo_declaradas=True)
    variables = tipar_variables(esquema(_proceso_de(db, inst)), variables)
    if variables:
        inst.variables = json.dumps({**_variables(inst), **variables})
    con_salidas = {"flow_ids": salidas} if salidas else {}
    _anotar(paso, user, {**variables, **con_salidas})
    corrida.cancelar_bordes(n.id)
    if paso.wait_kind == ESPERA_DECISION:
        corrida.salir(n, salidas)
    else:
        corrida.salir(n)
    corrida.avanzar([])
    _auditar(db, user, "COMPLETE", inst, None, {"step": paso.element_id, "step_id": paso.id, **con_salidas})
    db.commit()
    ejecutar_trabajos(db, instancia_id=inst.id)
    return inst


def _anotar(paso: BPMNInstanceStep, user, aporte: dict) -> None:
    previo = _json(paso.result)
    paso.status = "completed"
    paso.completed_at = _ahora()
    paso.completed_by_user_id = getattr(user, "id", None)
    paso.result = json.dumps({**{k: v for k, v in previo.items() if k in ("automatic", "tipo", "approval")},
                              **aporte}, default=str)



def cancelar(db: Session, inst: BPMNInstance, user=None) -> BPMNInstance:
    if inst.status not in ("running", "suspended"):
        raise error(409, "bpm_instancia_terminada")
    _cancelar_instancia(db, inst)
    _auditar(db, user, "CANCEL", inst, None, {"status": "cancelled"})
    _al_terminar(db, inst)
    _al_terminar_flujo(db, inst)
    db.commit()
    return inst


def suspender(db: Session, inst: BPMNInstance, user) -> BPMNInstance:
    """Para la instancia: nadie completa sus pasos y sus temporizadores esperan."""
    if inst.status != "running":
        raise error(409, "bpm_instancia_no_en_curso")
    inst.status, inst.suspended_at = "suspended", _ahora()
    _auditar(db, user, "SUSPEND", inst, None, {"status": "suspended"})
    db.commit()
    return inst


def reanudar(db: Session, inst: BPMNInstance, user) -> BPMNInstance:
    """Reanuda una instancia suspendida; lo vencido mientras tanto salta en la siguiente pasada."""
    if inst.status != "suspended":
        raise error(409, "bpm_instancia_no_suspendida")
    inst.status, inst.suspended_at = "running", None
    _auditar(db, user, "RESUME", inst, None, {"status": "running"})
    db.commit()
    ejecutar_trabajos(db, instancia_id=inst.id)
    return inst


def migrar(db: Session, inst: BPMNInstance, version: int, user) -> BPMNInstance:
    """Pasa una instancia en curso a otra version del mismo proceso.

    Solo si cada paso activo existe en la version destino con el mismo tipo y
    en el mismo ambito; si no, 409 con los elementos que lo impiden.
    """
    if inst.status not in ("running", "suspended"):
        raise error(409, "bpm_instancia_terminada")
    if version == inst.version:
        return inst
    destino = _Grafos(db).version(inst.process_id, version)
    if destino.problemas:
        raise error(422, "bpm_diagrama_no_ejecutable", problemas="; ".join(map(str, destino.problemas[:20])))
    origen = _grafo(db, inst)
    malos = []
    for p in _activos(db, inst):
        a, b = origen.nodos.get(p.element_id), destino.nodos.get(p.element_id)
        if b is None or a is None or a.tipo != b.tipo or a.padre != b.padre:
            malos.append(p.name or p.element_id)
    if malos:
        raise error(409, "bpm_migracion_incompatible", elementos=", ".join(malos[:20]))
    anterior = inst.version
    inst.version = version
    _auditar(db, user, "MIGRATE", inst, None, {"from_version": anterior, "to_version": version})
    db.commit()
    return inst


def reasignar(db: Session, inst: BPMNInstance, paso_id: str, user_id: Optional[str], actor) -> BPMNInstance:
    """Asigna (o libera, con None) un paso humano pendiente a una persona de la empresa."""
    paso = db.query(BPMNInstanceStep).filter(BPMNInstanceStep.id == paso_id,
                                             BPMNInstanceStep.instance_id == inst.id).first()
    if paso is None:
        raise error(404, "no_encontrado", detail="Paso no encontrado", que="paso")
    if inst.status not in ("running", "suspended") or paso.status != "active" or not es_humano(paso):
        raise error(409, "bpm_paso_no_pendiente")
    nuevo = None
    if user_id:
        nuevo = _Resolutor(db, inst.organization_id).usuario(user_id)
        if nuevo is None:
            raise error(404, "no_encontrado", detail="Usuario no encontrado", que="usuario")
    anterior = paso.assignee_user_id
    paso.assignee_user_id = nuevo
    _auditar(db, actor, "REASSIGN", inst, None, {"step_id": paso.id, "step": paso.element_id,
                                                 "from_user": anterior, "to_user": nuevo})
    if nuevo:
        _avisar_asignacion(db, nuevo, inst, paso)
    db.commit()
    return inst


def reintentar(db: Session, inst: BPMNInstance, paso_id: str, actor) -> BPMNInstance:
    """Un incidente (accion automatica que fallo tras sus reintentos) vuelve a la cola."""
    paso = db.query(BPMNInstanceStep).filter(BPMNInstanceStep.id == paso_id,
                                             BPMNInstanceStep.instance_id == inst.id).first()
    if paso is None or paso.status != "active" or paso.wait_kind != ESPERA_INCIDENTE:
        raise error(409, "bpm_paso_no_pendiente")
    paso.wait_kind, paso.attempts, paso.due_at = ESPERA_TRABAJO, 0, _ahora()
    _auditar(db, actor, "RETRY", inst, None, {"step_id": paso.id, "step": paso.element_id})
    db.commit()
    ejecutar_trabajos(db, instancia_id=inst.id)
    return inst


def _entregar_mensaje(db: Session, paso: BPMNInstanceStep, mensaje: str, user, variables: dict,
                     grafos: "_Grafos") -> Optional[BPMNInstance]:
    """Entrega `mensaje` al paso que lo espera; la instancia que lo recibió, o None si ya no aplica."""
    if _json(paso.result).get("message") != mensaje or paso.status != "active":
        return None
    inst = db.query(BPMNInstance).filter(BPMNInstance.id == paso.instance_id).with_for_update().first()
    if inst is None or inst.status != "running":
        return None
    g = grafos.de(inst)
    n = g.nodos.get(paso.element_id)
    if n is None:
        return None
    variables_t = tipar_variables(esquema(_proceso_de(db, inst)), variables)
    if variables_t:
        inst.variables = json.dumps({**_variables(inst), **variables_t})
    corrida = _Corrida(db, inst, g)
    _anotar(paso, user, {**variables_t, "message": mensaje})
    if n.tipo == "boundaryEvent":
        host = g.nodos[n.adjunto]
        if n.interrumpe:
            corrida.interrumpir(host)
    else:
        corrida.cancelar_bordes(n.id)
    corrida.salir(n)
    corrida.avanzar([])
    _auditar(db, user, "MESSAGE", inst, None, {"message": mensaje, "step": paso.element_id})
    return inst


def correlacionar(db: Session, mensaje: str, user, *, instancia_id: Optional[str] = None,
                  business_key: Optional[str] = None, variables: Optional[dict] = None) -> list[str]:
    """Entrega un mensaje a las instancias que lo esperan (por instancia o por clave de negocio).

    Devuelve los ids de las instancias que lo recibieron; 404 si ninguna lo esperaba.
    """
    variables = validar_variables(db, getattr(user, "organization_id", None), variables)
    q = db.query(BPMNInstanceStep).join(BPMNInstance, BPMNInstance.id == BPMNInstanceStep.instance_id).filter(
        BPMNInstanceStep.status == "active", BPMNInstanceStep.wait_kind == ESPERA_MENSAJE,
        BPMNInstance.status == "running")
    q = _de_la_organizacion(q, BPMNInstance, user)
    if instancia_id:
        q = q.filter(BPMNInstance.id == instancia_id)
    elif business_key:
        q = q.filter(BPMNInstance.business_key == business_key)
    else:
        raise error(422, "bpm_mensaje_sin_destino")
    recibidas = []
    grafos = _Grafos(db)
    for paso in q.order_by(BPMNInstanceStep.created_at).all():
        inst = _entregar_mensaje(db, paso, mensaje, user, variables, grafos)
        if inst is not None:
            recibidas.append(inst.id)
            db.commit()
            ejecutar_trabajos(db, instancia_id=inst.id)
    if not recibidas:
        raise error(404, "bpm_mensaje_sin_receptor", mensaje=mensaje)
    return recibidas


def _auditar(db: Session, user, accion: str, inst: BPMNInstance, nombre: Optional[str], valores: dict) -> None:
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    audit_log(db, user, accion, "bpmn_instance", inst.id, nombre, new_values=valores)


# ── Trabajos: acciones automaticas, reintentos e incidentes ─────────────────

def _reintentos(db: Session, n: Optional[Nodo], org) -> int:
    # import tardío: los tests sustituyen `get_runtime_int`
    from app.services.settings_service import get_runtime_int
    if n is not None and n.ext.get("retries"):
        try:
            return max(0, min(20, int(n.ext["retries"])))
        except ValueError:  # motivo: valor no valido: se ignora
            pass
    v = get_runtime_int(db, "BPMN_SERVICE_RETRIES", org)
    return 3 if v is None else max(0, v)


def ejecutar_trabajos(db: Session, instancia_id: Optional[str] = None, limite: int = 50,
                      en_linea: bool = False) -> dict:
    """Ejecuta las acciones automaticas vencidas (cada una en su transaccion).

    Exito: el paso se completa con las variables que devuelve la accion y la
    instancia sigue. Fallo: se deshace lo de esa accion, se cuenta el intento y
    se programa el siguiente (1, 2, 4… minutos); agotados, si la tarea tiene un
    borde de error que lo captura (codigo `action_failed` o sin codigo) la
    ficha sale por el; si no, el paso queda como **incidente** (visible en la
    instancia y en las metricas; se reintenta a mano).

    `en_linea` (FLUJOS_EN_BPM P4): dentro de la transaccion de quien llama, sin
    confirmar: cada accion en un punto de guardado (`begin_nested`) que se
    deshace si falla. Lo usa el arranque de un flujo del diseñador desde un
    evento de ticket, que corre dentro del alta o el cambio del ticket (como el
    motor viejo: sus nodos se ejecutaban en la misma transaccion).
    """
    if en_linea:
        return _ejecutar_trabajos_en_linea(db, instancia_id, limite)
    from app.services import bpmn_acciones

    hechos = fallos = 0
    for _ in range(limite):
        q = (db.query(BPMNInstanceStep).join(BPMNInstance, BPMNInstance.id == BPMNInstanceStep.instance_id)
             .filter(BPMNInstanceStep.status == "active",
                     BPMNInstanceStep.wait_kind.in_((ESPERA_TRABAJO, ESPERA_REINTENTO)),
                     BPMNInstanceStep.due_at <= _ahora(), BPMNInstance.status == "running"))
        if instancia_id:
            q = q.filter(BPMNInstance.id == instancia_id)
        paso = q.order_by(BPMNInstanceStep.due_at).first()
        if paso is None:
            break
        paso_id, inst_id = paso.id, paso.instance_id
        inst = db.query(BPMNInstance).filter(BPMNInstance.id == inst_id).first()
        g = _grafo(db, inst)
        n = g.nodos.get(paso.element_id)
        try:
            if n is None:
                raise RuntimeError("paso fuera del diagrama")
            salida = bpmn_acciones.ejecutar(db, inst, paso, n)
            if salida is bpmn_acciones.ESPERAR:
                db.commit()
                hechos += 1
                continue
            salida = salida or {}
            if salida:
                inst.variables = json.dumps({**_variables(inst), **salida}, default=str)
            _anotar(paso, None, {"automatic": True, "action": n.accion, **salida})
            corrida = _Corrida(db, inst, g)
            corrida.cancelar_bordes(n.id)
            corrida.salir(n)
            corrida.avanzar([])
            _auditar(db, None, "AUTOMATIC_STEP", inst, None, {"step": n.id, "action": n.accion})
            db.commit()
            hechos += 1
        except Exception as exc:  # cualquier fallo de la accion se cuenta y se reintenta
            db.rollback()
            fallos += 1
            logger.warning("BPMN: la accion de %s (instancia %s) fallo", paso_id, inst_id, exc_info=True)
            _anotar_fallo(db, paso_id, inst_id, exc)
    return {"jobs_done": hechos, "jobs_failed": fallos}


def _completar_trabajo(db: Session, inst: BPMNInstance, g: Grafo, paso: BPMNInstanceStep, n: Nodo,
                       salida: dict) -> None:
    if salida:
        inst.variables = json.dumps({**_variables(inst), **salida}, default=str)
    _anotar(paso, None, {"automatic": True, "action": n.accion, **salida})
    corrida = _Corrida(db, inst, g)
    corrida.cancelar_bordes(n.id)
    corrida.salir(n)
    corrida.avanzar([])
    _auditar(db, None, "AUTOMATIC_STEP", inst, None, {"step": n.id, "action": n.accion})


def _ejecutar_trabajos_en_linea(db: Session, instancia_id: Optional[str], limite: int) -> dict:
    """`ejecutar_trabajos(en_linea=True)`: sin `commit` ni `rollback` de la sesion (puntos de guardado)."""
    from app.services import bpmn_acciones

    hechos = fallos = 0
    vistos: set = set()
    for _ in range(limite):
        db.flush()
        q = (db.query(BPMNInstanceStep).join(BPMNInstance, BPMNInstance.id == BPMNInstanceStep.instance_id)
             .filter(BPMNInstanceStep.status == "active",
                     BPMNInstanceStep.wait_kind.in_((ESPERA_TRABAJO, ESPERA_REINTENTO)),
                     BPMNInstanceStep.due_at <= _ahora(), BPMNInstance.status == "running"))
        if instancia_id:
            q = q.filter(BPMNInstance.id == instancia_id)
        if vistos:
            # Un paso que fallo y queda en reintento no se repite en esta misma pasada.
            q = q.filter(BPMNInstanceStep.id.notin_(vistos))
        paso = q.order_by(BPMNInstanceStep.due_at).first()
        if paso is None:
            break
        paso_id, inst_id = paso.id, paso.instance_id
        vistos.add(paso_id)
        inst = db.query(BPMNInstance).filter(BPMNInstance.id == inst_id).first()
        g = _grafo(db, inst)
        n = g.nodos.get(paso.element_id)
        try:
            with db.begin_nested():
                if n is None:
                    raise RuntimeError("paso fuera del diagrama")
                salida = bpmn_acciones.ejecutar(db, inst, paso, n)
                if salida is not bpmn_acciones.ESPERAR:
                    _completar_trabajo(db, inst, g, paso, n, salida or {})
            hechos += 1
        except Exception as exc:  # cualquier fallo de la accion se cuenta (como en la cola
            fallos += 1
            logger.warning("BPMN: la accion de %s (instancia %s) fallo", paso_id, inst_id, exc_info=True)
            _anotar_fallo(db, paso_id, inst_id, exc, confirmar=False)
    db.flush()
    return {"jobs_done": hechos, "jobs_failed": fallos}


def _anotar_fallo(db: Session, paso_id: str, inst_id: str, exc: Exception, confirmar: bool = True) -> None:
    paso = db.query(BPMNInstanceStep).filter(BPMNInstanceStep.id == paso_id).first()
    inst = db.query(BPMNInstance).filter(BPMNInstance.id == inst_id).first()
    if paso is None or inst is None:
        return
    g = _grafo(db, inst)
    n = g.nodos.get(paso.element_id)
    paso.attempts = (paso.attempts or 0) + 1
    motivo = getattr(exc, "code", None) or type(exc).__name__
    detalle = str(getattr(exc, "detail", None) or exc)[:300]  # noqa: F811 (variable local; `detalle()` es de vistas)
    if paso.attempts <= _reintentos(db, n, inst.organization_id):
        paso.wait_kind = ESPERA_REINTENTO
        paso.due_at = _ahora() + timedelta(minutes=2 ** (paso.attempts - 1))
        paso.result = json.dumps({**_json(paso.result), "last_error": motivo, "detail": detalle})
    elif n is not None and any(b.error_code in (None, "action_failed") for b in g.bordes_de(n.id, "errorEventDefinition")):
        corrida = _Corrida(db, inst, g)
        _anotar(paso, None, {"automatic": True, "action": n.accion, "error": motivo, "detail": detalle})
        corrida.lanzar_error(n.padre, "action_failed", desde=n.id)
        corrida.avanzar([])
    else:
        paso.wait_kind = ESPERA_INCIDENTE
        paso.result = json.dumps({**_json(paso.result), "last_error": motivo, "detail": detalle})
        _auditar(db, None, "INCIDENT", inst, None, {"step": paso.element_id, "error": motivo})
    if confirmar:
        db.commit()
    else:
        db.flush()


def aplicar_desde_bandeja(req, decision: str, actor, db: Session) -> None:
    """Decision final del motor de aprobaciones sobre un paso BPMN (`fuentes.aplicar`)."""
    paso = db.query(BPMNInstanceStep).filter(BPMNInstanceStep.id == req.entity_id).first()
    if paso is None or paso.status != "active" or paso.wait_kind != ESPERA_APROBACION:
        return
    inst = db.query(BPMNInstance).filter(BPMNInstance.id == paso.instance_id).first()
    if inst is None or inst.status != "running":
        return
    g = _grafo(db, inst)
    n = g.nodos.get(paso.element_id)
    if n is None:
        return
    var = (n.ext.get("resultVariable") or "aprobado").strip()
    aporte = {var: decision == "approved", "approval_status": decision}
    inst.variables = json.dumps({**_variables(inst), **aporte})
    _anotar(paso, actor, {**aporte, "approval_request_id": req.id})
    corrida = _Corrida(db, inst, g)
    corrida.cancelar_bordes(n.id)
    corrida.salir(n)
    corrida.avanzar([])
    _auditar(db, actor, "APPROVE" if decision == "approved" else "REJECT", inst, None,
             {"step": n.id, "approval_request_id": req.id})
    db.commit()
    ejecutar_trabajos(db, instancia_id=inst.id)


def comprobar_en_bandeja(req, actor, db: Session) -> None:
    """Antes de anotar la decision del motor de aprobaciones: segregacion de funciones BPM."""
    if actor is None:
        return
    paso = db.query(BPMNInstanceStep).filter(BPMNInstanceStep.id == req.entity_id).first()
    if paso is None:
        return
    inst = db.query(BPMNInstance).filter(BPMNInstance.id == paso.instance_id).first()
    if inst is not None:
        exigir_segregacion(db, inst, paso, actor)


# ── Tarea periodica ─────────────────────────────────────────────────────────

def vencer_temporizadores(db: Session) -> dict:
    """La pasada del worker (cada minuto): temporizadores, acciones en cola y plazos de tareas."""
    vencidos = (db.query(BPMNInstanceStep)
                .join(BPMNInstance, BPMNInstance.id == BPMNInstanceStep.instance_id)
                .options(contains_eager(BPMNInstanceStep.instance))
                .filter(BPMNInstanceStep.status == "active",
                        (BPMNInstanceStep.wait_kind == ESPERA_TEMPORIZADOR)
                        | (BPMNInstanceStep.wait_kind.is_(None)
                           & (BPMNInstanceStep.element_type == "intermediateCatchEvent")),
                        BPMNInstanceStep.due_at <= _ahora(),
                        BPMNInstance.status == "running")
                .all())
    grafos = _Grafos(db)
    n = fallos = 0
    for paso in vencidos:
        inst = paso.instance
        # Segunda auditoría 2026-11 (#10): organización desactivada → se salta;
        # el temporizador sigue vencido y salta si se reactiva.
        if organizacion_desactivada(db, inst.organization_id):
            continue
        with como_organizacion(db, inst.organization_id):
            if inst.status != "running" or paso.status != "active":
                continue   # otro temporizador de la misma instancia la termino
            # M75 (auditoría 22-11-2026): un fallo en una instancia se deshace
            # y se anota; ya no deja la sesión abortada para las demás.
            try:
                g = grafos.de(inst)
                nodo = g.nodos[paso.element_id]
                corrida = _Corrida(db, inst, g)
                _cerrar_paso(paso, "completed")
                if nodo.tipo == "boundaryEvent":
                    if nodo.interrumpe:
                        corrida.interrumpir(g.nodos[nodo.adjunto])
                    corrida.salir(nodo)
                else:
                    corrida.salir(nodo)
                corrida.avanzar([])
                db.commit()
                n += 1
            except Exception:
                db.rollback()
                fallos += 1
                logger.exception("BPMN: temporizador %s de la instancia %s", paso.id, inst.id)
    trabajos = {"jobs_done": 0, "jobs_failed": 0}
    orgs = {o for (o,) in db.query(BPMNInstance.organization_id).join(
        BPMNInstanceStep, BPMNInstanceStep.instance_id == BPMNInstance.id).filter(
        BPMNInstanceStep.status == "active", BPMNInstanceStep.wait_kind.in_((ESPERA_TRABAJO, ESPERA_REINTENTO)),
        BPMNInstanceStep.due_at <= _ahora(), BPMNInstance.status == "running").distinct().all()}
    for org in orgs:
        if organizacion_desactivada(db, org):
            continue
        with como_organizacion(db, org):
            r = ejecutar_trabajos(db)
            trabajos = {k: trabajos[k] + r[k] for k in trabajos}
    escalados = escalar_plazos(db)
    return {"timers_fired": n, "failed": fallos, **trabajos, "escalated": escalados}


def escalar_plazos(db: Session) -> int:
    """Tareas humanas con el plazo vencido: se marcan, se avisa y queda en la auditoria (una vez)."""
    vencidas = (db.query(BPMNInstanceStep).join(BPMNInstance, BPMNInstance.id == BPMNInstanceStep.instance_id)
                .options(contains_eager(BPMNInstanceStep.instance))
                .filter(BPMNInstanceStep.status == "active", BPMNInstanceStep.sla_due_at <= _ahora(),
                        BPMNInstanceStep.escalated_at.is_(None), BPMNInstance.status == "running")
                .limit(500).all())
    n = 0
    for paso in vencidas:
        inst = paso.instance
        if organizacion_desactivada(db, inst.organization_id):
            continue
        with como_organizacion(db, inst.organization_id):
            try:
                paso.escalated_at = _ahora()
                destinatarios = {u for u in (paso.assignee_user_id, inst.started_by_user_id) if u}
                from app.services.notifications import notify_user
                for uid in destinatarios:
                    try:
                        nombre = paso.name or paso.element_id
                        notify_user(db, uid, "task_overdue", texto_para(db, "bpm.tarea_vencida", user_id=uid, tarea=nombre), None,
                                    "bpmn_instance", inst.id, "/inbox?tab=procesos",
                                    aviso={"titulo": "bpm.tarea_vencida", "params": {"tarea": nombre}})
                    except Exception:  # el aviso es accesorio
                        logger.warning("BPMN: aviso de plazo %s", paso.id, exc_info=True)
                _auditar(db, None, "ESCALATE", inst, None, {"step": paso.element_id, "step_id": paso.id,
                                                            "sla_due_at": str(paso.sla_due_at)})
                db.commit()
                n += 1
            except Exception:
                db.rollback()
                logger.exception("BPMN: escalado del paso %s", paso.id)
    return n
