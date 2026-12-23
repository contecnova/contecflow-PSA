"""Motor BPMN: serializacion, detalle legible, visibilidad, listado y bandeja.

Sale de `bpmn_engine.py` (PENDIENTE 156); se importa desde alli.
"""
from __future__ import annotations

import json
import logging
import re
from typing import Iterable, Optional

from sqlalchemy.orm import Session, contains_eager, selectinload

from app.core.codigos_de_error import error
from app.models.bpmn_process import (BPMNInstance, BPMNInstanceStep, BPMNProcess)
from app.services.bpmn_motor.definicion import (
    HUMANOS, ACTIVIDADES,
    ESPERA_DECISION, ESPERA_INCIDENTE,
    ESPERAS_HUMANAS, _TERMINADOS, Nodo, Grafo, esquema, Perfil, perfil,
    candidatos, puede_completar,
)
from app.services.bpmn_motor.apoyo import (
    _ahora,
    _aware, _Grafos,
    _variables, _json, es_humano, _proceso_de,
)
from app.models.user import User
from collections import deque
from sqlalchemy import or_

logger = logging.getLogger("app.services.bpmn_engine")  # mismo nombre que antes de partir


def serializar(inst: BPMNInstance, con_pasos: bool = True, grafos: Optional[_Grafos] = None,
               nombres: Optional[dict] = None) -> dict:
    out = {
        "id": inst.id, "process_id": inst.process_id, "version": inst.version, "status": inst.status,
        "variables": _variables(inst), "error": inst.error, "error_code": inst.error_code,
        "error_params": json.loads(inst.error_params) if inst.error_params else None,
        "started_by_user_id": inst.started_by_user_id,
        "started_at": inst.started_at.isoformat() if inst.started_at else None,
        "ended_at": inst.ended_at.isoformat() if inst.ended_at else None,
        "business_key": inst.business_key, "parent_instance_id": inst.parent_instance_id,
        "suspended_at": inst.suspended_at.isoformat() if inst.suspended_at else None,
        "active_steps": [s.name or s.element_id for s in inst.steps if s.status == "active"],
        "incidents": sum(1 for s in inst.steps if s.status == "active" and s.wait_kind == ESPERA_INCIDENTE),
    }
    if con_pasos:
        out["steps"] = [serializar_paso(s, grafos, nombres) for s in inst.steps]
    return out


def serializar_paso(s: BPMNInstanceStep, grafos: Optional[_Grafos] = None, nombres: Optional[dict] = None) -> dict:
    nombres = nombres or {}
    out = {
        "id": s.id, "instance_id": s.instance_id, "element_id": s.element_id, "element_type": s.element_type,
        "name": s.name, "status": s.status, "candidate_role": s.candidate_role, "wait_kind": s.wait_kind,
        "candidate_groups": candidatos(s) if s.candidate_groups else [],
        "assignee_user_id": s.assignee_user_id, "assignee_name": nombres.get(s.assignee_user_id),
        "due_at": s.due_at.isoformat() if s.due_at else None,
        "sla_due_at": s.sla_due_at.isoformat() if s.sla_due_at else None,
        "escalated": s.escalated_at is not None,
        "overdue": bool(s.status == "active" and s.sla_due_at and _aware(s.sla_due_at) <= _ahora()),
        "attempts": s.attempts or 0,
        "completed_by_user_id": s.completed_by_user_id, "completed_by_name": nombres.get(s.completed_by_user_id),
        "result": json.loads(s.result) if s.result else None,
        "created_at": s.created_at.isoformat() if s.created_at else None,
        "completed_at": s.completed_at.isoformat() if s.completed_at else None,
        "human": es_humano(s),
    }
    if s.status == "active" and grafos is not None and es_humano(s):
        try:
            g = grafos.de(s.instance)
            n = g.nodos.get(s.element_id)
            if s.wait_kind == ESPERA_DECISION:
                out["options"] = g.opciones(s.element_id)
                out["multiple"] = bool(_json(s.result).get("multiple"))
            if n is not None:
                out["form"] = n.formulario or []
                out["approval"] = n.es_aprobacion or bool(_json(s.result).get("approval"))
                out["error_codes"] = [b.error_code or "" for b in g.bordes_de(n.id, "errorEventDefinition")]
        except Exception:  # motivo: el detalle del paso se sirve sin el grafo (definición borrada o inválida)
            logger.debug("BPMN: sin grafo para el paso %s", s.id, exc_info=True)
    return out


# ── Consultas para la API (la capa API no consulta la base) ─────────────────

def _de_la_organizacion(q, modelo, user):
    return q if getattr(user, "is_superadmin", False) else q.filter(modelo.organization_id == user.organization_id)


def proceso_para_arrancar(db: Session, process_id: str, user) -> Optional[BPMNProcess]:
    return _de_la_organizacion(db.query(BPMNProcess).filter(BPMNProcess.id == process_id,
                                                            BPMNProcess.is_active.is_(True)), BPMNProcess, user).first()


def instancia(db: Session, instance_id: str, user, bloquear: bool = False) -> BPMNInstance:
    """La instancia, si es de la organizacion del usuario.

    `bloquear`: `SELECT … FOR UPDATE` para completar y cancelar. Revision BPM
    2026-11-16: dos personas completando a la vez las dos ramas de una union
    paralela leian las dos `arrived = 1` y la union no se cerraba nunca.
    """
    q = _de_la_organizacion(db.query(BPMNInstance).filter(BPMNInstance.id == instance_id), BPMNInstance, user)
    if bloquear:
        q = q.with_for_update()
    inst = q.first()
    if inst is None:
        raise error(404, "no_encontrado", detail="Instancia no encontrada", que="instancia")
    return inst


def _personas(db: Session, ids: Iterable) -> dict:
    ids = {i for i in ids if i}
    if not ids:
        return {}
    return {i: (n or e) for i, n, e in db.query(User.id, User.full_name, User.email).filter(User.id.in_(ids)).all()}


def detalle(db: Session, inst: BPMNInstance) -> dict:
    """La instancia con su historial (y quien hizo cada paso) y las opciones de lo pendiente.

    Ficha de la bandeja (15-12-2026): ademas, los datos de la instancia en lenguaje legible
    (`data`: etiqueta del esquema, personas por su nombre y sin ids), lo que dejo cada paso
    hecho (`outcome`) y los pasos que quedan por delante (`upcoming`). Todo en esta respuesta:
    la ficha hace una sola peticion y aqui el numero de consultas no depende de los pasos.
    """
    proc = _proceso_de(db, inst)
    variables = _variables(inst)
    resultados = {s.id: _json(s.result) for s in inst.steps if s.status == "completed"}
    nombres = _personas(db, [s.completed_by_user_id for s in inst.steps] + [s.assignee_user_id for s in inst.steps]
                        + [inst.started_by_user_id] + _posibles_ids(variables, *resultados.values()))
    grafos = _Grafos(db)
    out = serializar(inst, grafos=grafos, nombres=nombres)
    out["started_by_name"] = nombres.get(inst.started_by_user_id)
    out["process_name"] = proc.name if proc else None
    campos = esquema(proc) if proc else []
    out["data"] = datos_legibles(variables, campos, nombres)
    g = _grafo_o_nada(grafos, inst)
    for paso in out["steps"]:
        paso["activity"] = paso["element_type"] in ACTIVIDADES   # la linea de tiempo no pinta compuertas ni eventos
        if paso["id"] in resultados:
            paso["outcome"] = _resultado_legible(resultados[paso["id"]], g, paso["element_id"], campos, nombres)
    out["upcoming"] = por_delante(g, inst.steps) if g is not None and inst.status not in _TERMINADOS else []
    # Sin ids a la vista (30-11-2026): cada subinstancia con su proceso y su clave de negocio.
    hijas = (db.query(BPMNInstance.id, BPMNInstance.status, BPMNInstance.process_id, BPMNInstance.business_key)
             .filter(BPMNInstance.parent_instance_id == inst.id).all())
    procesos = _nombres(db, [h[2] for h in hijas]) if hijas else {}
    out["children"] = [{"id": i, "status": st, "process_name": procesos.get(p), "business_key": bk}
                       for i, st, p, bk in hijas]
    return out


# ── Ficha legible de la instancia (15-12-2026) ──────────────────────────────

_PATRON_UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.I)
# Lo que el motor apunta en el resultado de un paso para si mismo: no es un dato de negocio.
_CLAVES_TECNICAS = frozenset({"automatic", "tipo", "approval", "approval_request_id", "approval_status", "aprobado",
                              "flow_ids", "action", "multiple", "error", "detail", "error_code", "message"})
_RAMIFICAN = frozenset({"exclusiveGateway", "inclusiveGateway", "eventBasedGateway"})


def _grafo_o_nada(grafos: _Grafos, inst: BPMNInstance) -> Optional[Grafo]:
    try:
        return grafos.de(inst)
    except Exception:
        logger.debug("BPMN: sin grafo para la instancia %s", inst.id, exc_info=True)
        return None


def _posibles_ids(*dicts: dict) -> list:
    """Los textos que pueden ser el id de una persona (caben en `users.id`, incluidos los de las listas):
    se buscan en la misma consulta que el resto de personas de la ficha."""
    tope = User.__table__.c.id.type.length
    valores = (x for d in dicts for v in d.values() for x in (v if isinstance(v, list) else [v]))
    return [v for v in valores if isinstance(v, str) and 0 < len(v) <= tope]


def _es_clave_de_id(nombre: str) -> bool:
    return nombre == "id" or nombre.endswith(("_id", "_ids", "Id", "Ids"))


def _valor_legible(valor, personas: dict):
    """El valor para una persona: un id de persona, su nombre; otro id o una estructura, nada."""
    if isinstance(valor, str) and (valor in personas or _PATRON_UUID.match(valor)):
        return personas.get(valor)
    if isinstance(valor, list):
        return ", ".join(str(x) for v in valor if (x := _valor_legible(v, personas)) is not None) or None
    return None if isinstance(valor, dict) else valor


def datos_legibles(variables: dict, campos: list, personas: dict) -> list[dict]:
    """Variables → [{name, label, type, value}]: primero las declaradas (con su etiqueta), luego el resto.

    Fuera lo que no se puede leer: ids sin persona, claves de id (`*_id`), estructuras anidadas y
    las anotaciones internas del motor (`_CLAVES_TECNICAS`).
    """
    declaradas = {c["name"]: c for c in campos}
    orden = [n for n in dict.fromkeys(c["name"] for c in campos) if n in variables]
    orden += sorted(k for k in variables if k not in declaradas and k not in _CLAVES_TECNICAS)
    out = []
    for nombre in orden:
        valor = _valor_legible(variables[nombre], personas)
        campo = declaradas.get(nombre)
        if valor is None or valor == "" or (campo is None and _es_clave_de_id(nombre)):
            continue
        out.append({"name": nombre, "label": campo["label"] if campo else None,
                    "type": campo["type"] if campo else None, "value": valor})
    return out


def _aprobado(r: dict) -> Optional[bool]:
    estado = r.get("approval_status")
    if estado in ("approved", "rejected"):
        return estado == "approved"
    return r["aprobado"] if isinstance(r.get("aprobado"), bool) else None


def _resultado_legible(r: dict, g: Optional[Grafo], element_id: str, campos: list, personas: dict) -> dict:
    """Lo que dejo un paso hecho: aprobado o no, salidas elegidas, error, mensaje y datos aportados."""
    n = g.nodos.get(element_id) if g is not None else None
    elegidas = {o["flow_id"]: o["name"] for o in g.opciones(element_id)} if n is not None and r.get("flow_ids") else {}
    return {
        "approved": _aprobado(r),
        "choices": [elegidas[f] for f in r.get("flow_ids") or [] if f in elegidas],
        "error_code": r.get("error_code") or None,
        "message": r.get("message") or None,
        "automatic": bool(r.get("automatic")),
        "data": datos_legibles(r, ((n.formulario or []) if n is not None else []) + campos, personas),
    }


def _siguientes(g: Grafo, n: Nodo) -> list[str]:
    """Por donde sigue el camino normal (sin bordes de error ni de temporizador)."""
    out = [g.flujos[f].destino for f in n.salidas if f in g.flujos]
    if n.tipo == "subProcess" and n.inicio_interno:
        out.append(n.inicio_interno)
    padre = g.nodos.get(n.padre) if n.tipo == "endEvent" and n.padre else None
    if padre is not None:
        out += [g.flujos[f].destino for f in padre.salidas if f in g.flujos]
    return out


def por_delante(g: Grafo, pasos: Iterable[BPMNInstanceStep]) -> list[dict]:
    """Las actividades que quedan desde los pasos activos, en orden de recorrido (anchura).

    `conditional`: se llega a ella pasando por una compuerta con varias salidas (puede no hacerse).
    Recorre cada nodo una sola vez: el coste es el tamaño del diagrama, sin consultas.
    """

    pasos = list(pasos)
    activos = [s.element_id for s in pasos if s.status == "active" and s.element_id in g.nodos]
    hechos = {s.element_id for s in pasos}
    vistos, cola, out = set(activos), deque((e, False) for e in activos), []
    while cola:
        nid, condicional = cola.popleft()
        n = g.nodos[nid]
        condicional = condicional or (n.tipo in _RAMIFICAN and len(n.salidas) > 1)
        for sig in _siguientes(g, n):
            if sig in vistos or sig not in g.nodos:
                continue
            vistos.add(sig)
            m = g.nodos[sig]
            if m.tipo in ACTIVIDADES and sig not in hechos:
                out.append({"element_id": sig, "name": m.nombre, "element_type": m.tipo, "role": m.rol,
                            "lane": m.calle, "conditional": condicional})
            cola.append((sig, condicional))
    return out


def gestiona_procesos(db: Session, user) -> bool:
    from app.core import capacidades
    return capacidades.tiene(db, user, "bpm.gestionar")


def puede_ver(inst: BPMNInstance, user, gestiona: bool, yo: Perfil) -> bool:
    """¿Ve `user` la instancia? (15-12-2026)

    Quien gestiona procesos (`bpm.gestionar`), quien la inicio, quien tiene o hizo uno de sus pasos y
    quien puede completar uno de los pendientes. `gestiona` y `yo` se calculan una vez por peticion.
    """
    uid = getattr(user, "id", None)
    if gestiona or (uid and inst.started_by_user_id == uid):
        return True
    if uid and any(uid in (s.assignee_user_id, s.completed_by_user_id) for s in inst.steps):
        return True
    return any(s.status == "active" and es_humano(s) and puede_completar(s, yo) for s in inst.steps)


def instancia_visible(db: Session, instance_id: str, user) -> BPMNInstance:
    """`instancia` y, ademas, que `user` pueda verla (`puede_ver`); si no, 404 como si no existiera."""
    inst = instancia(db, instance_id, user)
    gestiona = gestiona_procesos(db, user)
    if not gestiona and not puede_ver(inst, user, False, perfil(db, user)):
        raise error(404, "no_encontrado", detail="Instancia no encontrada", que="instancia")
    return inst


def _nombres(db: Session, ids) -> dict:
    return dict(db.query(BPMNProcess.id, BPMNProcess.name).filter(BPMNProcess.id.in_(set(ids) or {""})).all())


def _las_que_ve(consulta, user, yo: Perfil, limite: int) -> list[BPMNInstance]:
    """Las `limite` primeras que ve quien no gestiona procesos (15-12-2026).

    La base descarta lo que seguro no ve (ni la inicio, ni tiene o hizo un paso, ni hay un paso activo sin
    persona asignada); los grupos candidatos se miran aqui (`puede_ver`), por lotes hasta llenar el limite: filtrar
    despues de un unico `limit` devolvia menos filas de las que hay.
    """
    consulta = consulta.filter(
        (BPMNInstance.started_by_user_id == user.id)
        | BPMNInstance.steps.any((BPMNInstanceStep.assignee_user_id == user.id)
                                 | (BPMNInstanceStep.completed_by_user_id == user.id)
                                 | ((BPMNInstanceStep.status == "active")
                                    & BPMNInstanceStep.assignee_user_id.is_(None))))
    vistas: list[BPMNInstance] = []
    desde = 0
    while len(vistas) < limite:
        lote = consulta.offset(desde).limit(limite).all()
        vistas += [i for i in lote if puede_ver(i, user, False, yo)]
        if len(lote) < limite:
            break
        desde += limite
    return vistas[:limite]


def listar(db: Session, user, status: Optional[str], process_id: Optional[str], limite: int,
           q: Optional[str] = None) -> list[dict]:
    # selectinload: `active_steps` lee los pasos; sin esto, una consulta por fila.
    consulta = _de_la_organizacion(db.query(BPMNInstance).options(selectinload(BPMNInstance.steps)), BPMNInstance, user)
    if status:
        consulta = consulta.filter(BPMNInstance.status == status)
    if process_id:
        consulta = consulta.filter(BPMNInstance.process_id == process_id)
    if q:
        patron = f"%{q.strip()[:100]}%"
        ids = [i for (i,) in db.query(BPMNProcess.id).filter(BPMNProcess.name.ilike(patron)).all()]
        consulta = consulta.filter(BPMNInstance.business_key.ilike(patron) | BPMNInstance.process_id.in_(ids or [""])
                                   | (BPMNInstance.id == q.strip()))
    consulta = consulta.order_by(BPMNInstance.started_at.desc(), BPMNInstance.id)
    if gestiona_procesos(db, user):
        filas = consulta.limit(limite).all()
    else:
        filas = _las_que_ve(consulta, user, perfil(db, user), limite)
    nombres = _nombres(db, {i.process_id for i in filas})
    return [{**serializar(i, con_pasos=False), "process_name": nombres.get(i.process_id)} for i in filas]


def bandeja(db: Session, user) -> list[dict]:

    pasos = _de_la_organizacion(
        db.query(BPMNInstanceStep).join(BPMNInstance, BPMNInstance.id == BPMNInstanceStep.instance_id)
        .options(contains_eager(BPMNInstanceStep.instance))
        .filter(BPMNInstanceStep.status == "active", BPMNInstance.status == "running",
                or_(BPMNInstanceStep.wait_kind.in_(ESPERAS_HUMANAS),
                    (BPMNInstanceStep.wait_kind.is_(None)) & BPMNInstanceStep.element_type.in_(HUMANOS))),
        BPMNInstanceStep, user).order_by(BPMNInstanceStep.created_at).all()
    yo = perfil(db, user)
    mios = [p for p in pasos if puede_completar(p, yo)]
    nombres = _nombres(db, {p.instance.process_id for p in mios})
    personas = _personas(db, [p.assignee_user_id for p in mios])
    grafos = _Grafos(db)
    grafos.precargar(p.instance for p in mios)
    return [{**serializar_paso(p, grafos, personas), "process_id": p.instance.process_id,
             "process_name": nombres.get(p.instance.process_id), "business_key": p.instance.business_key,
             "variables": _variables(p.instance)} for p in mios]
