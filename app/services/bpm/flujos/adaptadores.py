"""Un adaptador por tipo de flujo (docs/BPM.md §12.2): definición → grafo, responsable, editor y uso.

Tipos registrados (medido el 30-11-2026; lo excluido y por qué, en docs/BPM.md §12.1):

| tipo | definición (tablas) | ejecuciones medidas |
|---|---|---|
| `aprobacion` | `approval_workflows` + `approval_steps` | `approval_requests` + `approval_decisions` |
| `automatizacion_regla` | `automation_rules` | `automation_executions` (solo cuántas) |
| `automatizacion_flujo` | `automation_workflows` + `workflow_steps` | `workflow_executions` |
| `demanda` | `demand_flows` | `demand_requests` + `demand_transitions` |
| `estados_proyecto` | `workflow_states` + `workflow_transitions` (por proyecto) | `tasks` del proyecto |
| `disenador_sd` | `sd_workflow_blueprints` + `_versions` | `sd_workflow_runs` + `_run_steps` |
| `politica` | `politicas` + `politica_reglas` (familia: versión publicada o la última) | `politica_evaluaciones` (solo cuántas) |
| `ciclo_ticket` | `sd_ticket_lifecycles` + `_states` + `_transitions` | `sd_tickets` del tipo |

Cada adaptador:
- `modelos()`: {clase del modelo: función que da el id de origen a partir de la fila}; lo usa el
  enganche (`app/db/flujos_en_bpm.py`) sin consultar la base dentro del `flush`.
- `resolver(db, clave)`: convierte una clave apuntada por el enganche en el id de origen (la regla
  de una política apunta a su versión, `v:<id>`, y aquí se pasa a su familia).
- `ids(db, org)`: los orígenes que existen en la empresa.
- `leer(db, org, origen_id)`: la `Definicion` o None si ya no existe.
- `uso(db, org, origen_id, desde)`: las cifras medidas (`uso.Uso`).
"""
from __future__ import annotations
from app.db.buscar_texto import contiene
import logging

import json
from dataclasses import dataclass
from datetime import datetime
from typing import Callable, Optional

from sqlalchemy.orm import Session

from app.models.service_desk._enums import ESTADOS_DE_TICKET_CERRADOS, TicketStatus
from app.services.bpm.flujos import uso as U
from app.services.bpm.flujos.grafo import Grafo, ficha, limpiar


@dataclass
class Definicion:
    nombre: str
    descripcion: Optional[str]
    categoria: str
    grafo: Grafo
    activo: bool
    responsable_user_id: Optional[str]
    version_origen: Optional[int]
    #: Dónde se edita: {"seccion": <id de Configuración>, "consulta"?: …} o {"ruta": "/…"}.
    editor: dict
    #: FLUJOS_EN_BPM P4: el grafo es la traducción ejecutable (`flujos_comunes/traduccion.py`) y el
    #: proceso del BPM la ejecuta (flujos de automatización y diseñador del Service Desk).
    ejecutable: bool = False


def _json(texto, defecto):
    if texto is None or texto == "":
        return defecto
    if isinstance(texto, (dict, list)):
        return texto
    try:
        return json.loads(texto)
    except (TypeError, ValueError):
        return defecto


def _valor(v):
    return getattr(v, "value", v)


def _i18n(nombre) -> str:
    """Nombre {es, en, zh} → ficha que el frontend pinta en el idioma de quien mira."""
    if isinstance(nombre, dict):
        partes = {k: v for k, v in nombre.items() if isinstance(k, str) and len(k) <= 5 and v}
        if not partes:
            return ""
        primero = partes.get("es") or next(iter(partes.values()))
        return ficha("i18n", _=primero, **partes)
    return limpiar(nombre)


class Adaptador:
    tipo: str = ""
    categoria: str = "admin"

    def modelos(self) -> dict[type, Callable[[object], Optional[str]]]:
        raise NotImplementedError

    def resolver(self, db: Session, clave: str) -> Optional[str]:
        return clave

    def ids(self, db: Session, org: str) -> list[str]:
        raise NotImplementedError

    def leer(self, db: Session, org: str, origen_id: str) -> Optional[Definicion]:
        raise NotImplementedError

    def uso(self, db: Session, org: str, origen_id: str, desde: datetime) -> U.Uso:
        return U.sin_ejecuciones()


# ── Aprobaciones ──────────────────────────────────────────────────────────────

def _texto_del_paso(p) -> str:
    """Nombre del paso de aprobación con su plazo y su quórum, si los tiene."""
    partes = [limpiar(p.name)]
    if p.timeout_hours:
        partes.append(ficha("bpm_flujos.d_plazo_horas", n=p.timeout_hours,
                            accion=p.on_timeout or "", _=f"{p.timeout_hours} h"))
    if p.parallel_quorum and (p.required_approvals or 1) > 1:
        partes.append(ficha("bpm_flujos.d_quorum", n=p.required_approvals))
    return " · ".join(x for x in partes if x)


def _nodos_de_la_etapa(g: Grafo, orden, nombres: list, anterior: str, salida: str) -> str:
    """Los pasos de una etapa (uno solo, o en paralelo entre dos compuertas); devuelve su último nodo."""
    if len(nombres) == 1:
        p, texto = nombres[0]
        nid = g.nodo(f"paso_{p.id}", "envio" if p.kind == "inform" else "usuario", texto)
        g.arista(anterior, nid, salida)
        return nid
    abre = g.nodo(f"par_{orden}", "paralelo")
    cierra = g.nodo(f"par_{orden}_fin", "paralelo")
    g.arista(anterior, abre, salida)
    for p, texto in nombres:
        nid = g.nodo(f"paso_{p.id}", "envio" if p.kind == "inform" else "usuario", texto)
        g.arista(abre, nid)
        g.arista(nid, cierra)
    return cierra


class Aprobacion(Adaptador):
    tipo = "aprobacion"
    categoria = "admin"

    def modelos(self):
        from app.models.billing_reports import ApprovalStep, ApprovalWorkflow
        return {ApprovalWorkflow: lambda o: o.id, ApprovalStep: lambda o: o.workflow_id}

    def ids(self, db, org):
        from app.models.billing_reports import ApprovalWorkflow as W
        return [i for (i,) in db.query(W.id).filter(W.organization_id == org).order_by(W.id)]

    def leer(self, db, org, origen_id):
        from app.models.billing_reports import ApprovalStep as S, ApprovalWorkflow as W
        w = db.query(W).filter(W.id == origen_id, W.organization_id == org).first()
        if w is None:
            return None
        pasos = (db.query(S).filter(S.workflow_id == w.id, S.organization_id == org)
                 .order_by(S.step_order, S.id).all())
        g = Grafo()
        inicio = g.nodo("inicio", "inicio", ficha("bpm_flujos.d_solicitud", entidad=w.entity_type, _=w.entity_type))
        aprobada = g.nodo("fin_aprobada", "fin", ficha("bpm_flujos.d_aprobada"))
        rechazada = None
        anterior = inicio
        if _json(w.auto_approval_rules, []):
            g.nodo("auto", "decision", ficha("bpm_flujos.d_auto_aprobacion"))
            g.arista(anterior, "auto")
            g.arista("auto", aprobada, ficha("bpm_flujos.d_si"))
            anterior, salida = "auto", ficha("bpm_flujos.d_no")
        else:
            salida = ""
        etapas: dict[int, list] = {}
        for p in pasos:
            etapas.setdefault(p.step_order or 0, []).append(p)
        for orden, grupo in sorted(etapas.items()):
            nombres = [(p, _texto_del_paso(p)) for p in grupo]
            condicion = next((p.step_condition for p in grupo if p.step_condition), None)
            if condicion:
                cid = g.nodo(f"cond_{orden}", "decision", ficha("bpm_flujos.d_si_cumple", c=_resumen(condicion)))
                g.arista(anterior, cid, salida)
                anterior, salida, saltar_desde = cid, ficha("bpm_flujos.d_si"), cid
            else:
                saltar_desde = None
            fin_etapa = _nodos_de_la_etapa(g, orden, nombres, anterior, salida)
            salida = ""
            if any(p.kind != "inform" for p, _t in nombres):
                did = g.nodo(f"dec_{orden}", "decision", ficha("bpm_flujos.d_aprobado_pregunta"))
                g.arista(fin_etapa, did)
                rechazada = rechazada or g.nodo("fin_rechazada", "fin", ficha("bpm_flujos.d_rechazada"))
                g.arista(did, rechazada, ficha("bpm_flujos.d_no"))
                fin_etapa, salida = did, ficha("bpm_flujos.d_si")
            if saltar_desde:
                # Sin cumplirse la condición del paso, el flujo sigue al siguiente.
                g.nodo(f"union_{orden}", "decision")
                g.arista(fin_etapa, f"union_{orden}", salida)
                g.arista(saltar_desde, f"union_{orden}", ficha("bpm_flujos.d_no"))
                fin_etapa, salida = f"union_{orden}", ""
            anterior = fin_etapa
        if w.chain_on_approval_workflow_id:
            cad = g.nodo("encadenado", "servicio", ficha("bpm_flujos.d_flujo_encadenado"))
            g.arista(anterior, cad, salida)
            anterior, salida = cad, ""
        g.arista(anterior, aprobada, salida)
        return Definicion(nombre=w.name, descripcion=w.description, categoria=self.categoria, grafo=g,
                          activo=bool(w.is_active), responsable_user_id=None, version_origen=None,
                          editor={"seccion": "approval-workflows"})

    def uso(self, db, org, origen_id, desde):
        from app.models.billing_reports import ApprovalDecision as D, ApprovalRequest as R, ApprovalStep as S
        u = U.Uso(con_ejecuciones=True, fuente="approval_requests")
        sols = (db.query(R).filter(R.organization_id == org, R.workflow_id == origen_id, R.created_at >= desde)
                .order_by(R.created_at.desc()).limit(U.LIMITE_FILAS).all())
        u.ejecuciones = len(sols)
        U.duraciones(u, (U.horas(s.created_at, s.completed_at) for s in sols
                         if s.status in ("approved", "rejected")))
        if sols:
            por_sol: dict[str, list] = {}
            for d in (db.query(D).filter(D.organization_id == org, D.request_id.in_([s.id for s in sols]),
                                         D.decision.in_(("approved", "rejected")))
                      .order_by(D.request_id, D.decided_at).all()):
                por_sol.setdefault(d.request_id, []).append(d)
            esperas: dict[int, list] = {}
            momento = U.ahora()
            for s in sols:
                previo = s.created_at
                for d in por_sol.get(s.id, []):
                    esperas.setdefault(d.step_order, []).append(U.horas(previo, d.decided_at))
                    previo = d.decided_at
                if s.status == "pending":
                    esperas.setdefault(s.current_step or 1, []).append(U.horas(s.step_started_at or previo, momento))
            nombres: dict[int, str] = {}
            for p in db.query(S).filter(S.workflow_id == origen_id, S.organization_id == org).all():
                nombres[p.step_order] = (nombres[p.step_order] + " / " + p.name) if p.step_order in nombres else p.name
            u.atasco = U.atasco_de(esperas, nombres)
        return u


def _resumen(condicion) -> str:
    """Una condición JSON en una línea legible (campo operador valor), sin tope de anidado."""
    c = _json(condicion, condicion)
    if isinstance(c, dict):
        if "conditions" in c or "condiciones" in c:
            hijos = c.get("conditions") or c.get("condiciones") or []
            union = " o " if (c.get("match") or c.get("modo")) in ("any", "alguna", "o") else " y "
            return limpiar(union.join(_resumen(h) for h in hijos), 160)
        if "field" in c or "campo" in c:
            return limpiar(f"{c.get('field') or c.get('campo')} {c.get('operator') or c.get('op') or '='} "
                           f"{c.get('value', c.get('valor', ''))}", 160)
        return limpiar(", ".join(f"{k} = {v}" for k, v in c.items()), 160)
    return limpiar(c, 160)


# ── Automatizaciones ─────────────────────────────────────────────────────────

def _disparador(tipo) -> str:
    t = _valor(tipo) or ""
    return ficha(f"automations.trig_{t}", _=t)


def _accion(tipo) -> str:
    t = _valor(tipo) or ""
    return ficha(f"automations.act_{t}", _=t)


class AutomatizacionRegla(Adaptador):
    tipo = "automatizacion_regla"

    def modelos(self):
        from app.models.automations import AutomationRule
        return {AutomationRule: lambda o: o.id}

    def ids(self, db, org):
        from app.models.automations import AutomationRule as R
        return [i for (i,) in db.query(R.id).filter(R.organization_id == org).order_by(R.id)]

    def leer(self, db, org, origen_id):
        from app.models.automations import AutomationRule as R
        r = db.query(R).filter(R.id == origen_id, R.organization_id == org).first()
        if r is None:
            return None
        g = Grafo()
        anterior = g.nodo("inicio", "inicio", _disparador(r.trigger_type))
        fin = g.nodo("fin", "fin", ficha("bpm_flujos.d_fin"))
        salida = ""
        if _json(r.trigger_conditions, None):
            g.nodo("cond", "decision", ficha("bpm_flujos.d_si_cumple", c=_resumen(r.trigger_conditions)))
            g.arista(anterior, "cond")
            sin = g.nodo("sin_accion", "fin", ficha("bpm_flujos.d_sin_accion"))
            g.arista("cond", sin, ficha("bpm_flujos.d_no"))
            anterior, salida = "cond", ficha("bpm_flujos.d_si")
        ultimo, salida = _acciones(g, _json(r.actions, []), anterior, salida, "a")
        g.arista(ultimo, fin, salida)
        return Definicion(nombre=r.name, descripcion=r.description, categoria=self.categoria, grafo=g,
                          activo=bool(r.is_active), responsable_user_id=r.created_by, version_origen=None,
                          editor={"ruta": "/automations"})

    def uso(self, db, org, origen_id, desde):
        from app.models.automations import AutomationExecution as E
        filas = (db.query(E.success).filter(E.organization_id == org, E.rule_id == origen_id, E.executed_at >= desde)
                 .order_by(E.executed_at.desc()).limit(U.LIMITE_FILAS).all())
        # Una regla se ejecuta de una vez: no hay duración ni pasos con espera que medir.
        return U.Uso(con_ejecuciones=True, fuente="automation_executions", ejecuciones=len(filas),
                     extra={"fallidas": sum(1 for (ok,) in filas if ok is False)})


def _acciones(g: Grafo, acciones: list, anterior: str, salida: str, prefijo: str) -> tuple[str, str]:
    """Encadena las acciones (con sus ramas `conditional_branch`); devuelve el último nodo y su salida."""
    for i, a in enumerate(acciones if isinstance(acciones, list) else []):
        if not isinstance(a, dict):
            continue
        nid = f"{prefijo}{i}"
        params = a.get("params") or {}
        if a.get("type") == "conditional_branch":
            g.nodo(nid, "decision", ficha("bpm_flujos.d_si_cumple", c=_resumen(params.get("condition") or params)))
            g.arista(anterior, nid, salida)
            union = g.nodo(f"{nid}_u", "decision")
            for rama, etiqueta in (("if_true", "bpm_flujos.d_si"), ("if_false", "bpm_flujos.d_no")):
                ult, sal = _acciones(g, params.get(rama) or [], nid, ficha(etiqueta), f"{nid}{rama[3]}")
                g.arista(ult, union, sal)
            anterior, salida = union, ""
            continue
        g.nodo(nid, "servicio", _accion(a.get("type")))
        g.arista(anterior, nid, salida)
        anterior, salida = nid, ""
    return anterior, salida


_TIPO_DE_PASO = {"action": "servicio", "condition": "decision", "wait": "espera", "webhook": "servicio",
                 "notify": "envio"}


class AutomatizacionFlujo(Adaptador):
    tipo = "automatizacion_flujo"

    def modelos(self):
        from app.models.billing_reports import AutomationWorkflow, WorkflowStep
        return {AutomationWorkflow: lambda o: o.id, WorkflowStep: lambda o: o.workflow_id}

    def ids(self, db, org):
        from app.models.billing_reports import AutomationWorkflow as W
        return [i for (i,) in db.query(W.id).filter(W.organization_id == org).order_by(W.id)]

    def leer(self, db, org, origen_id):
        from app.models.billing_reports import AutomationWorkflow as W, WorkflowStep as S
        w = db.query(W).filter(W.id == origen_id, W.organization_id == org).first()
        if w is None:
            return None
        pasos = db.query(S).filter(S.workflow_id == w.id, S.organization_id == org).order_by(S.order, S.id).all()
        # FLUJOS_EN_BPM P4 (30-11-2026): el grafo es la traducción ejecutable (la que corre el motor
        # BPMN). Antes se dibujaban las ramas sí/no de los pasos de condición y la condición del
        # disparador, que el motor nunca seguía (recorre los pasos en orden): ahora el BPM enseña lo
        # que de verdad se ejecuta.
        from app.services.flujos_comunes.traduccion import traducir_flujo_de_automatizacion
        g = traducir_flujo_de_automatizacion(_disparador(w.trigger_type), pasos).grafo
        return Definicion(nombre=w.name, descripcion=w.description, categoria=self.categoria, grafo=g,
                          activo=_valor(w.status) != "archived", responsable_user_id=w.created_by,
                          version_origen=None, editor={"ruta": "/automations"}, ejecutable=True)

    def uso(self, db, org, origen_id, desde):
        # FLUJOS_EN_BPM P4: las ejecuciones son instancias BPMN del proceso del flujo (las nuevas y,
        # tras la retirada P6, las copiadas del motor viejo). Mientras el motor viejo no se retira,
        # se suman las suyas (`workflow_executions` y la cola).
        from app.services.flujos_comunes import retirada
        u = U.Uso(con_ejecuciones=True, fuente="bpmn_instances")
        n, durs, esperas = U.de_instancias(db, org, self.tipo, origen_id, desde)
        if not retirada.retirado(db, "M4"):
            n2, durs2, esperas2 = self._uso_viejo(db, org, origen_id, desde)
            n, durs = n + n2, durs + durs2
            for k, v in esperas2.items():
                esperas.setdefault(k, []).extend(v)
            u.extra["motor_viejo"] = n2
        u.ejecuciones = n
        U.duraciones(u, durs)
        u.atasco = U.atasco_de(esperas)
        u.extra["atasco_por"] = "espera_por_paso"
        return u

    def _uso_viejo(self, db, org, origen_id, desde) -> tuple[int, list, dict]:
        from app.models.billing_reports import WorkflowExecution as E, WorkflowStep as S
        from app.models.bookings import WorkflowQueueItem as Q
        ejecs = (db.query(E).filter(E.organization_id == org, E.workflow_id == origen_id, E.started_at >= desde)
                 .order_by(E.started_at.desc()).limit(U.LIMITE_FILAS).all())
        # D-01 / FLUJOS_EN_BPM P0 (30-11-2026): el motor abre la ejecución al EMPEZAR y la cierra al
        # TERMINAR (también tras sus esperas), así que su duración es real. Las filas anteriores al
        # arreglo se escribían al terminar con inicio = fin (o inicio posterior): se dejan fuera de la
        # duración para no meter ceros falsos.
        durs = [U.horas(e.started_at, e.completed_at) for e in ejecs
                if e.status == "completed" and e.started_at and e.completed_at
                and U.utc(e.completed_at) > U.utc(e.started_at)]
        pasos = [p.name or _valor(p.step_type) for p in
                 db.query(S).filter(S.workflow_id == origen_id, S.organization_id == org).order_by(S.order, S.id)]
        esperas: dict = {}
        momento = U.ahora()
        for q in (db.query(Q).filter(Q.organization_id == org, Q.workflow_id == origen_id, Q.created_at >= desde,
                                     Q.execution_id.isnot(None),
                                     Q.status.in_(("pending", "processing", "failed")))
                  .order_by(Q.created_at.desc()).limit(U.LIMITE_FILAS)):
            i = q.step_index or 0
            nombre = pasos[i] if i < len(pasos) else str(i)
            esperas.setdefault(nombre, []).append(U.horas(q.created_at, momento))
        return len(ejecs), durs, esperas


# ── Demanda ──────────────────────────────────────────────────────────────────

_FASE = {"gate": "decision", "approval": "usuario", "committee": "usuario", "review": "usuario",
         "work": "tarea", "intake": "tarea", "end": "fin"}


class Demanda(Adaptador):
    tipo = "demanda"
    categoria = "proyectos"

    def modelos(self):
        from app.models.demanda import DemandFlow
        return {DemandFlow: lambda o: o.id}

    def ids(self, db, org):
        from app.models.demanda import DemandFlow as F
        return [i for (i,) in db.query(F.id).filter(F.organization_id == org).order_by(F.id)]

    def leer(self, db, org, origen_id):
        from app.models.demanda import DemandFlow as F
        from app.services.demanda import definicion as D
        f = db.query(F).filter(F.id == origen_id, F.organization_id == org).first()
        if f is None:
            return None
        defn = _json(f.definition, {})
        try:
            dia = D.diagrama(defn)
        except Exception:  # noqa: BLE001 - una definición rota se documenta vacía, no rompe la sincronización
            logging.getLogger(__name__).debug("leer: excepcion ignorada", exc_info=True)
            dia = {"nodes": [], "edges": []}
        g = Grafo()
        g.nodo("__inicio", "inicio", ficha("bpm_flujos.d_inicio"))
        for n in dia.get("nodes", []):
            nombre = _i18n(n.get("label")) or limpiar(n.get("id"))
            if n.get("parallel"):
                nombre += " " + ficha("bpm_flujos.d_en_paralelo")
            g.nodo(str(n["id"]), _FASE.get(n.get("kind"), "tarea"), nombre)
        primera = next((str(n["id"]) for n in dia.get("nodes", []) if n.get("kind") != "end"), None)
        if primera:
            g.arista("__inicio", primera)
        for a in dia.get("edges", []):
            etiqueta = a.get("label") or ""
            g.arista(str(a.get("from")), str(a.get("to")), ficha(f"bpm_flujos.d_arista_{etiqueta}", _=etiqueta)
                     if etiqueta else "")
        return Definicion(nombre=f.name, descripcion=f.description, categoria=self.categoria, grafo=g,
                          activo=bool(f.is_active), responsable_user_id=f.updated_by or f.created_by,
                          version_origen=f.version, editor={"seccion": "demanda"})

    def uso(self, db, org, origen_id, desde):
        from app.models.demanda import DemandFlow as F, DemandRequest as R, DemandTransition as T
        u = U.Uso(con_ejecuciones=True, fuente="demand_requests")
        sols = (db.query(R).filter(R.organization_id == org, R.flow_id == origen_id, R.created_at >= desde)
                .order_by(R.created_at.desc()).limit(U.LIMITE_FILAS).all())
        u.ejecuciones = len(sols)
        U.duraciones(u, (U.horas(s.submitted_at, s.closed_at) for s in sols if s.closed_at))
        esperas: dict = {}
        if sols:
            momento = U.ahora()
            previo: dict = {}
            for t in (db.query(T).filter(T.organization_id == org, T.request_id.in_([s.id for s in sols]))
                      .order_by(T.request_id, T.seq).all()):
                antes = previo.get(t.request_id)
                if antes is not None and antes.to_phase:
                    esperas.setdefault(antes.to_phase, []).append(U.horas(antes.created_at, t.created_at))
                previo[t.request_id] = t
            for s in sols:
                if not s.closed_at and s.current_phase_key and s.phase_entered_at:
                    esperas.setdefault(s.current_phase_key, []).append(U.horas(s.phase_entered_at, momento))
        f = db.query(F).filter(F.id == origen_id, F.organization_id == org).first()
        nombres = {}
        if f is not None:
            for fase in _json(f.definition, {}).get("phases", []) or []:
                if isinstance(fase, dict) and fase.get("key"):
                    nombres[fase["key"]] = fase.get("name") or fase["key"]
        u.atasco = U.atasco_de(esperas, nombres)
        return u


# ── Estados de proyecto ──────────────────────────────────────────────────────

class EstadosProyecto(Adaptador):
    tipo = "estados_proyecto"
    categoria = "proyectos"

    def modelos(self):
        from app.models.custom_fields import WorkflowState, WorkflowTransition
        return {WorkflowState: lambda o: o.project_id, WorkflowTransition: lambda o: o.project_id}

    def ids(self, db, org):
        from app.models.custom_fields import WorkflowState as S
        # D-29: las filas sin proyecto son el catálogo de estados de la empresa, no un flujo.
        return [i for (i,) in db.query(S.project_id).filter(S.organization_id == org, S.project_id.isnot(None))
                .distinct().order_by(S.project_id)]

    def leer(self, db, org, origen_id):
        from app.models.custom_fields import WorkflowState as S, WorkflowTransition as T
        from app.models.project import Project
        p = db.query(Project).filter(Project.id == origen_id, Project.organization_id == org).first()
        if p is None:
            return None
        estados = (db.query(S).filter(S.project_id == p.id, S.organization_id == org, S.is_active.is_(True))
                   .order_by(S.sort_order, S.id).all())
        trans = (db.query(T).filter(T.project_id == p.id, T.organization_id == org, T.is_active.is_(True))
                 .order_by(T.from_state_id, T.to_state_id, T.id).all())
        g = Grafo()
        g.nodo("__inicio", "inicio", ficha("bpm_flujos.d_inicio"))
        fin = g.nodo("__fin", "fin", ficha("bpm_flujos.d_fin"))
        for s in estados:
            g.nodo(s.id, "tarea", limpiar(s.name))
        iniciales = [s.id for s in estados if s.is_initial] or [s.id for s in estados[:1]]
        for i in iniciales:
            g.arista("__inicio", i)
        ids = {s.id for s in estados}
        for t in trans:
            if t.from_state_id in ids and t.to_state_id in ids:
                partes = [limpiar(t.label)]
                if t.required_role:
                    partes.append(ficha("bpm_flujos.d_solo_rol", rol=t.required_role))
                if t.requires_comment:
                    partes.append(ficha("bpm_flujos.d_con_comentario"))
                g.arista(t.from_state_id, t.to_state_id, " · ".join(x for x in partes if x))
        for s in estados:
            if s.is_final:
                g.arista(s.id, fin)
        return Definicion(nombre=p.name, descripcion=None, categoria=self.categoria, grafo=g,
                          activo=bool(getattr(p, "is_active", True)) and bool(estados),
                          responsable_user_id=getattr(p, "pm_id", None), version_origen=None,
                          editor={"seccion": "project-workflows"})

    def uso(self, db, org, origen_id, desde):
        from app.models.custom_fields import WorkflowState as S
        from app.models.task import Task
        u = U.Uso(con_ejecuciones=True, fuente="tasks")
        filas = (db.query(Task.status, Task.created_at, Task.completed_at)
                 .filter(Task.organization_id == org, Task.project_id == origen_id, Task.created_at >= desde)
                 .order_by(Task.created_at.desc()).limit(U.LIMITE_FILAS).all())
        u.ejecuciones = len(filas)
        U.duraciones(u, (U.horas(c, f) for _s, c, f in filas if f))
        # No hay historial de cambios de estado de tareas: el atasco es el estado con las tareas
        # abiertas más antiguas (antigüedad desde que se crearon), medido sobre las abiertas.
        momento = U.ahora()
        finales = {v for (v,) in db.query(S.value).filter(S.project_id == origen_id, S.organization_id == org,
                                                           S.is_final.is_(True), S.is_active.is_(True))}
        nombres = {v: n for v, n in db.query(S.value, S.name).filter(S.project_id == origen_id,
                                                                     S.organization_id == org)}
        esperas: dict = {}
        for s, c, f in filas:
            v = _valor(s)
            if not f and v not in finales and v != "done":
                esperas.setdefault(v, []).append(U.horas(c, momento))
        u.atasco = U.atasco_de(esperas, nombres)
        u.extra["atasco_por"] = "antiguedad_abiertas"
        return u


# ── Diseñador del service desk ───────────────────────────────────────────────

_NODO_SD = {"start": "inicio", "end": "fin", "state": "usuario", "action": "servicio", "decision": "decision",
            "approval": "usuario", "wait": "espera", "notify": "envio", "http_call": "servicio",
            "create_ticket": "servicio"}


def _grafo_publicado_o_ultimo(bp) -> tuple[dict, Optional[int]]:
    v = next((x for x in bp.versions if x.is_published), None) or (bp.versions[0] if bp.versions else None)
    if v is None:
        return {}, None
    return _json(v.graph_json, {}), v.version


class DisenadorSd(Adaptador):
    tipo = "disenador_sd"
    categoria = "servicedesk"

    def modelos(self):
        from app.models.workflow_designer import WorkflowBlueprint, WorkflowBlueprintVersion
        return {WorkflowBlueprint: lambda o: o.id, WorkflowBlueprintVersion: lambda o: o.blueprint_id}

    def ids(self, db, org):
        from app.models.workflow_designer import WorkflowBlueprint as B
        return [i for (i,) in db.query(B.id).filter(B.organization_id == org).order_by(B.id)]

    def leer(self, db, org, origen_id):
        from app.models.workflow_designer import WorkflowBlueprint as B
        bp = db.query(B).filter(B.id == origen_id, B.organization_id == org).first()
        if bp is None:
            return None
        grafo, version = _grafo_publicado_o_ultimo(bp)
        # FLUJOS_EN_BPM P4 (30-11-2026): el grafo es la traducción ejecutable del grafo publicado
        # (o del último, si aún no hay publicado): es el que corre el motor BPMN. Además de los nodos
        # del diseñador lleva la compuerta de la rama de cada nodo automático y los fines de error.
        from app.services.flujos_comunes.traduccion import traducir_disenador
        g = traducir_disenador(grafo).grafo
        return Definicion(nombre=bp.name, descripcion=bp.description, categoria=self.categoria, grafo=g,
                          activo=bool(bp.is_active) and _valor(bp.status) != "archived",
                          responsable_user_id=bp.created_by_user_id, version_origen=version,
                          editor={"ruta": f"/sd/workflow-designer?id={bp.id}"}, ejecutable=True)

    def uso(self, db, org, origen_id, desde):
        # FLUJOS_EN_BPM P4: instancias BPMN del proceso del flujo (+ las del motor viejo mientras no
        # se retire, P6).
        from app.services.flujos_comunes import retirada
        u = U.Uso(con_ejecuciones=True, fuente="bpmn_instances")
        n, durs, esperas = U.de_instancias(db, org, self.tipo, origen_id, desde)
        if not retirada.retirado(db, "M5"):
            n2, durs2, esperas2 = self._uso_viejo(db, org, origen_id, desde)
            n, durs = n + n2, durs + durs2
            for k, v in esperas2.items():
                esperas.setdefault(k, []).extend(v)
            u.extra["motor_viejo"] = n2
        u.ejecuciones = n
        U.duraciones(u, durs)
        u.atasco = U.atasco_de(esperas)
        return u

    def _uso_viejo(self, db, org, origen_id, desde) -> tuple[int, list, dict]:
        from app.models.workflow_designer import WorkflowBlueprint as B, WorkflowRun as R, WorkflowRunStep as S
        runs = (db.query(R).filter(R.organization_id == org, R.blueprint_id == origen_id, R.started_at >= desde)
                .order_by(R.started_at.desc()).limit(U.LIMITE_FILAS).all())
        durs = [U.horas(r.started_at, r.completed_at) for r in runs if _valor(r.status) == "completed"]
        bp = db.query(B).filter(B.id == origen_id, B.organization_id == org).first()
        nombres = {}
        if bp is not None:
            grafo, _v = _grafo_publicado_o_ultimo(bp)
            nombres = {str(n.get("id")): limpiar((n.get("data") or {}).get("label"))
                       or ficha(f"bpm_flujos.d_nodo_{n.get('type')}", _=n.get("type"))
                       for n in grafo.get("nodes", []) or [] if isinstance(n, dict)}
        esperas: dict = {}
        if runs:
            momento = U.ahora()
            for s in db.query(S).filter(S.organization_id == org, S.run_id.in_([r.id for r in runs])).all():
                fin = s.completed_at or (momento if _valor(s.status) == "waiting" else None)
                esperas.setdefault(nombres.get(s.node_id, s.node_id), []).append(U.horas(s.created_at, fin))
        return len(runs), durs, esperas


# ── Políticas ────────────────────────────────────────────────────────────────

class Politica(Adaptador):
    tipo = "politica"

    def modelos(self):
        from app.models.politicas import Politica as P, ReglaDePolitica
        return {P: lambda o: o.familia_id, ReglaDePolitica: lambda o: f"v:{o.politica_id}" if o.politica_id else None}

    def resolver(self, db, clave):
        if not clave.startswith("v:"):
            return clave
        from app.models.politicas import Politica as P
        fila = db.query(P.familia_id).filter(P.id == clave[2:]).first()
        return fila[0] if fila else None

    def ids(self, db, org):
        from app.models.politicas import Politica as P
        return [i for (i,) in db.query(P.familia_id).filter(P.organization_id == org).distinct().order_by(P.familia_id)]

    def _vigente(self, db, org, familia):
        from app.models.politicas import Politica as P
        versiones = (db.query(P).filter(P.familia_id == familia, P.organization_id == org)
                     .order_by(P.version.desc()).all())
        return next((v for v in versiones if v.estado == "publicada"), None) or (versiones[0] if versiones else None), versiones

    def leer(self, db, org, origen_id):
        from app.models.politicas import ReglaDePolitica as R
        p, versiones = self._vigente(db, org, origen_id)
        if p is None:
            return None
        reglas = db.query(R).filter(R.politica_id == p.id, R.organization_id == org).order_by(R.orden, R.id).all()
        g = Grafo()
        anterior = g.nodo("inicio", "inicio", ficha("bpm_flujos.d_evaluar_politica", dominio=p.dominio, _=p.dominio))
        decision = g.nodo("fin", "fin", ficha("bpm_flujos.d_decision_combinada"))
        salida = ""
        for r in reglas:
            if not r.activa:
                continue
            cid = g.nodo(f"r_{r.id}", "decision", ficha("bpm_flujos.d_si_cumple", c=limpiar(r.nombre)))
            g.arista(anterior, cid, salida)
            tipos = []
            for res in _json(r.resultados, []) or []:
                if isinstance(res, dict) and res.get("tipo") and res["tipo"] not in tipos:
                    tipos.append(str(res["tipo"]))
            rid = g.nodo(f"res_{r.id}", "regla", ficha("bpm_flujos.d_resultados", lista=", ".join(tipos) or "—"))
            g.arista(cid, rid, ficha("bpm_flujos.d_si"))
            if r.detener:
                g.arista(rid, decision, ficha("bpm_flujos.d_detener"))
                anterior, salida = cid, ficha("bpm_flujos.d_no")
            else:
                union = g.nodo(f"u_{r.id}", "decision")
                g.arista(rid, union)
                g.arista(cid, union, ficha("bpm_flujos.d_no"))
                anterior, salida = union, ""
        g.arista(anterior, decision, salida)
        activo = any(v.estado != "retirada" and v.activa for v in versiones)
        return Definicion(nombre=p.nombre, descripcion=p.descripcion, categoria=self.categoria, grafo=g,
                          activo=activo, responsable_user_id=p.publicada_por or p.created_by,
                          version_origen=p.version, editor={"seccion": "policies", "consulta": f"dominio={p.dominio}"})

    def uso(self, db, org, origen_id, desde):
        from app.models.politicas import EvaluacionDePolitica as E
        p, _v = self._vigente(db, org, origen_id)
        if p is None:
            return U.Uso(con_ejecuciones=True, fuente="politica_evaluaciones", ejecuciones=0)
        n = (db.query(E.id).filter(E.organization_id == org, E.dominio == p.dominio, E.created_at >= desde,
                                   contiene(E.explicacion, origen_id))
             .order_by(E.created_at.desc()).limit(U.LIMITE_FILAS).count())
        # Una evaluación es instantánea: no hay duración ni pasos con espera.
        return U.Uso(con_ejecuciones=True, fuente="politica_evaluaciones", ejecuciones=n)


# ── Ciclos de vida de tickets ────────────────────────────────────────────────

# Estados base que cierran un ciclo de ticket (cerrado o cancelado; `resolved` aún admite reapertura).
_CIERRE = tuple(e for e in ESTADOS_DE_TICKET_CERRADOS if e != TicketStatus.resolved.value)


class CicloTicket(Adaptador):
    tipo = "ciclo_ticket"
    categoria = "servicedesk"

    def modelos(self):
        from app.models.service_desk.mercado import TicketLifecycle, TicketLifecycleState, TicketLifecycleTransition
        return {TicketLifecycle: lambda o: o.id, TicketLifecycleState: lambda o: o.lifecycle_id,
                TicketLifecycleTransition: lambda o: o.lifecycle_id}

    def ids(self, db, org):
        from app.models.service_desk.mercado import TicketLifecycle as L
        return [i for (i,) in db.query(L.id).filter(L.organization_id == org).order_by(L.id)]

    def leer(self, db, org, origen_id):
        from app.models.service_desk.mercado import (TicketLifecycle as L, TicketLifecycleState as S,
                                                     TicketLifecycleTransition as T)
        c = db.query(L).filter(L.id == origen_id, L.organization_id == org).first()
        if c is None:
            return None
        estados = db.query(S).filter(S.lifecycle_id == c.id, S.organization_id == org).order_by(S.sort_order, S.key).all()
        trans = db.query(T).filter(T.lifecycle_id == c.id, T.organization_id == org).order_by(T.from_key, T.to_key).all()
        g = Grafo()
        g.nodo("__inicio", "inicio", ficha("bpm_flujos.d_inicio"))
        fin = g.nodo("__fin", "fin", ficha("bpm_flujos.d_fin"))
        for s in estados:
            g.nodo(s.key, "tarea", limpiar(s.label))
        iniciales = [s.key for s in estados if s.is_initial] or [s.key for s in estados[:1]]
        for i in iniciales:
            g.arista("__inicio", i)
        if trans:
            for t in trans:
                g.arista(t.from_key, t.to_key)
        else:
            # Sin transiciones declaradas cualquier estado lleva a cualquier otro: se dibuja el orden
            # de la lista con la marca «libre».
            for a, b in zip(estados, estados[1:], strict=False):
                g.arista(a.key, b.key, ficha("bpm_flujos.d_transicion_libre"))
        cierres = [s.key for s in estados if s.base_status in _CIERRE] or [s.key for s in estados[-1:]]
        for k in cierres:
            g.arista(k, fin)
        return Definicion(nombre=c.name, descripcion=None, categoria=self.categoria, grafo=g,
                          activo=bool(c.is_active), responsable_user_id=None, version_origen=None,
                          editor={"seccion": "sd"})

    def uso(self, db, org, origen_id, desde):
        from app.models.service_desk.mercado import TicketLifecycle as L, TicketLifecycleState as S
        from app.models.service_desk.tickets import Ticket
        u = U.Uso(con_ejecuciones=True, fuente="sd_tickets")
        c = db.query(L).filter(L.id == origen_id, L.organization_id == org).first()
        if c is None:
            u.ejecuciones = 0
            return u
        filas = (db.query(Ticket.status, Ticket.lifecycle_state, Ticket.created_at, Ticket.resolved_at)
                 .filter(Ticket.organization_id == org, Ticket.ticket_type == c.ticket_type,
                         Ticket.created_at >= desde)
                 .order_by(Ticket.created_at.desc()).limit(U.LIMITE_FILAS).all())
        u.ejecuciones = len(filas)
        U.duraciones(u, (U.horas(cr, r) for _s, _l, cr, r in filas if r))
        # Como en los estados de proyecto: el estado con los tickets abiertos más antiguos.
        momento = U.ahora()
        nombres = {k: lbl for k, lbl in db.query(S.key, S.label).filter(S.lifecycle_id == c.id, S.organization_id == org)}
        esperas: dict = {}
        for s, estado, cr, r in filas:
            if r is None and _valor(s) not in ("resolved",) + _CIERRE:
                esperas.setdefault(estado or _valor(s), []).append(U.horas(cr, momento))
        u.atasco = U.atasco_de(esperas, nombres)
        u.extra["atasco_por"] = "antiguedad_abiertas"
        return u


ADAPTADORES: dict[str, Adaptador] = {a.tipo: a for a in (
    Aprobacion(), AutomatizacionRegla(), AutomatizacionFlujo(), Demanda(), EstadosProyecto(), DisenadorSd(),
    Politica(), CicloTicket(),
)}
TIPOS: tuple[str, ...] = tuple(ADAPTADORES)
