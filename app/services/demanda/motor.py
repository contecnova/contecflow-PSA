"""Motor del flujo de demanda: fases, pasos, decisiones, puertas, pausas y plazos.

Cada expediente lleva la foto del flujo con el que nació (`flow_snapshot`): el
motor lee siempre esa foto. Cada vez que se entra en una fase sube la ronda
(`phase_round`) y se crean sus pasos; volver a una fase la abre de nuevo con
pasos nuevos (la ronda anterior queda en el historial).

Todo cambio de estado deja una fila en `demand_transitions` (hash encadenado
con la anterior del mismo expediente) y un `audit_log`. Nadie escribe
`status` ni `current_phase_key` fuera de este módulo.
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy.orm import Session

from app.core.codigos_de_error import error
from app.services.demanda import definicion as D
from app.services.demanda.acceso import SISTEMA, Actor, es_responsable, exigir_segregacion, miembros_de_grupo
from app.services.demanda.registro import _hash, ahora, datos_de, flujo_de, jload, registrar  # noqa: F401

logger = logging.getLogger(__name__)

ABIERTOS = ("in_progress", "pending_info", "on_hold")
CERRADOS = ("approved", "rejected", "withdrawn", "done")
TIPO_DE_APROBACION = "demand_step"


def _aware(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def fase_actual(req) -> Optional[dict]:
    return D.fase(flujo_de(req), req.current_phase_key)


# ── Log inmutable ────────────────────────────────────────────────────────────

def verificar_cadena(db: Session, req) -> bool:
    """Comprueba el hash encadenado del log de un expediente."""
    return not cadenas_rotas(db, [req.id])


def cadenas_rotas(db: Session, request_ids: list[str]) -> set:
    """Los expedientes cuyo log encadenado no cuadra, de muchos a la vez (PENDIENTE 89)."""
    from app.models.demanda import DemandTransition as T
    rotas: set = set()
    previos: dict = {}
    for rid, anterior, actual in db.query(T.request_id, T.prev_hash, T.hash).filter(
            T.request_id.in_(request_ids or [""])).order_by(T.request_id, T.seq):
        if anterior != previos.get(rid):
            rotas.add(rid)
        previos[rid] = actual
    return rotas


# ── Pasos ────────────────────────────────────────────────────────────────────

def estados_de_la_ronda(db: Session, req) -> list:
    from app.models.demanda import DemandStepState
    return db.query(DemandStepState).filter(DemandStepState.request_id == req.id,
                                            DemandStepState.phase_key == req.current_phase_key,
                                            DemandStepState.round == req.phase_round).all()


def paso_activo(f: dict, estados: list, clave: str) -> bool:
    """En serie, un paso solo está activo si los anteriores están resueltos."""
    st = next((s for s in estados if s.step_key == clave), None)
    if st is None or st.status != "pending":
        return False
    if f.get("parallel"):
        return True
    for p in D.pasos(f):
        if p.get("key") == clave:
            return True
        previo = next((s for s in estados if s.step_key == p.get("key")), None)
        if previo is not None and previo.status == "pending" and not p.get("optional"):
            return False
    return True


def _abrir_en_bandeja(db: Session, req, f: dict, p: dict, st, actor: Actor) -> None:
    """Paso delegado en un flujo del motor de aprobaciones: abre su solicitud."""
    from app.models.billing_reports import ApprovalRequest
    from app.services.approval_engine import fuentes
    solicitante = req.requester_user_id or (actor.id if actor.kind == "user" else None) or req.created_by_user_id
    if not solicitante:
        return
    datos = datos_de(req)
    fuentes.abrir(db, TIPO_DE_APROBACION, st.id,
                  f"{req.code} — {req.title} · {D.nombre(f.get('name'))} / {D.nombre(p.get('name'))}",
                  solicitante,
                  {"request_code": req.code, "phase": f.get("key"), "step": p.get("key"),
                   "coste": datos.get(D.campo_de_politica(flujo_de(req), "coste") or "coste"),
                   "project_id": req.project_id},
                  workflow_id=(p.get("assignee") or {}).get("value"))
    ar = db.query(ApprovalRequest).filter(ApprovalRequest.entity_type == TIPO_DE_APROBACION,
                                          ApprovalRequest.entity_id == st.id).first()
    if ar is not None:
        st.approval_request_id = ar.id


def _activar(db: Session, req, f: dict, actor: Actor) -> None:
    """Abre en la bandeja los pasos recién activos delegados en un flujo de aprobación."""
    estados = estados_de_la_ronda(db, req)
    for p in D.pasos(f):
        if (p.get("assignee") or {}).get("type") != "approval_workflow":
            continue
        st = next((s for s in estados if s.step_key == p.get("key")), None)
        if st is not None and st.approval_request_id is None and paso_activo(f, estados, p.get("key")):
            _abrir_en_bandeja(db, req, f, p, st, actor)


# ── Entrar en fase / cerrar ──────────────────────────────────────────────────

def cumple_condicion(db: Session, req, cond: dict) -> bool:
    """Condición de una fase (`{conditions, match, use_policies}`): datos y políticas."""
    si, _ = D.evaluar_puerta({"gate": cond}, datos_de(req))
    if cond.get("use_policies"):
        try:
            from app.services import politicas
            ev = politicas.evaluar(db, "demanda", req)
            etiqueta = cond.get("policy_tag")
            if ev.get("decision") in ("review", "block") or (etiqueta and etiqueta in
                                                             ((ev.get("resultado") or {}).get("etiquetas") or [])):
                si = True
        except Exception:
            logger.warning("demanda: no se pudo evaluar la condición de %s", req.id, exc_info=True)
    if not (cond.get("conditions") or cond.get("use_policies")):
        return True
    return si


def _evaluar_puerta(db: Session, req, f: dict) -> None:
    datos = datos_de(req)
    requerido, motivos = D.evaluar_puerta(f, datos)
    if (f.get("gate") or {}).get("use_policies"):
        try:
            from app.services import politicas
            ev = politicas.evaluar(db, "demanda", req)
            etiquetas = (ev.get("resultado") or {}).get("etiquetas") or []
            if ev.get("decision") in ("review", "block") or "comite" in etiquetas:
                requerido = True
                motivos.append("policy:" + ",".join(politicas.resumen(ev).get("politicas") or []) or "policy")
        except Exception:
            logger.warning("demanda: no se pudo evaluar la política de %s", req.id, exc_info=True)
    req.committee_required = requerido
    req.committee_reasons = json.dumps(motivos, ensure_ascii=False)


def entrar_en_fase(db: Session, req, clave: str, actor: Actor, decision: str, *,
                   justificacion: Optional[str] = None, paso: Optional[str] = None, bypass: bool = False,
                   datos_extra: Optional[dict] = None) -> None:
    """Mueve el expediente a la fase `clave` (o a un final `end:*`)."""
    from app.models.demanda import DemandStepState
    defn = flujo_de(req)
    desde = req.current_phase_key
    estado_previo = req.status
    if clave in (D.FIN_APROBADA, D.FIN_RECHAZADA):
        cerrar(db, req, actor, "approved" if clave == D.FIN_APROBADA else "rejected", decision,
               justificacion=justificacion, paso=paso, bypass=bypass, datos_extra=datos_extra)
        return
    f = D.fase(defn, clave)
    if f is None:
        raise error(422, "dem_destino_no_valido", destino=clave)
    if f.get("condition") and not cumple_condicion(db, req, f["condition"]):
        # Fase condicional que no aplica: se salta sola y queda en el log.
        registrar(db, req, SISTEMA, "auto_skip", desde=desde, hacia=clave, estado_previo=estado_previo,
                  datos={"condition": f.get("condition")})
        req.current_phase_key = clave
        entrar_en_fase(db, req, D.siguiente(defn, clave), actor, decision, justificacion=justificacion,
                       paso=paso, bypass=bypass, datos_extra=datos_extra)
        return
    momento = ahora()
    req.current_phase_key = clave
    req.phase_round = (req.phase_round or 0) + 1
    req.phase_entered_at = momento
    req.status = "in_progress"
    req.sla_warned = req.sla_breached = False
    horas = f.get("sla_hours")
    try:
        # D-01 (FLUJOS_EN_BPM P1): el plazo común (reloj o, con `FLUJOS_PLAZOS_EN_HORARIO_LABORAL`,
        # horas laborables del calendario SLA de la empresa).
        from app.services.flujos_comunes.reloj import plazo
        req.sla_due_at = plazo(momento, float(horas), db=db, org_id=req.organization_id)             if horas not in (None, "", 0) else None
    except (TypeError, ValueError):
        req.sla_due_at = None
    # Desde la primera fase con bloqueo, la ficha queda bloqueada para el cliente.
    i = D.indice(defn, clave)
    if any(x.get("lock_client_from_here") for x in D.fases(defn)[:i + 1]):
        req.client_locked = True
    for p in D.pasos(f):
        db.add(DemandStepState(organization_id=req.organization_id, request_id=req.id, phase_key=clave,
                               round=req.phase_round, step_key=p["key"], status="pending", votes="[]"))
    db.flush()
    if f.get("kind") == "gate":
        _evaluar_puerta(db, req, f)
    registrar(db, req, actor, decision, desde=desde, hacia=clave, paso=paso, justificacion=justificacion,
              estado_previo=estado_previo, bypass=bypass, datos=datos_extra)
    _activar(db, req, f, actor)
    from app.services.demanda import avisos
    avisos.emitir(db, req, "enter", f)


def cerrar(db: Session, req, actor: Actor, estado: str, decision: str, *, justificacion: Optional[str] = None,
           paso: Optional[str] = None, bypass: bool = False, datos_extra: Optional[dict] = None) -> None:
    estado_previo = req.status
    desde = req.current_phase_key
    _cancelar_bandeja(db, req, "cancelled", "Expediente cerrado")
    req.status = estado
    req.sla_due_at = None
    if estado != "approved":
        req.closed_at = ahora()
    registrar(db, req, actor, decision, desde=desde, hacia=None, paso=paso, justificacion=justificacion,
              estado_previo=estado_previo, bypass=bypass, datos=datos_extra)
    if estado in ("approved", "rejected"):
        from app.services.demanda.ejecucion import acciones_al_cerrar
        acciones_al_cerrar(db, req, actor, estado)
    from app.services.demanda import avisos
    avisos.emitir(db, req, "closed", fase_actual(req))


def _cancelar_bandeja(db: Session, req, estado: str, nota: str) -> None:
    from app.services.approval_engine import fuentes
    for st in estados_de_la_ronda(db, req):
        if st.approval_request_id and st.status == "pending":
            fuentes.cerrar(db, TIPO_DE_APROBACION, st.id, estado, nota)


# ── Decidir ──────────────────────────────────────────────────────────────────

def _exigir_justificacion(decision: str, justificacion: Optional[str], bypass: bool = False) -> None:
    if (decision in D.CON_JUSTIFICACION or bypass) and not (justificacion or "").strip():
        raise error(422, "dem_justificacion_obligatoria", decision=decision)


def _recuento(db: Session, p: dict, votos: list) -> tuple[int, int, int, int]:
    """(aprobaciones necesarias, a favor, en contra, miembros) según el quórum del paso.

    D-01 / FLUJOS_EN_BPM P3: las cuentas son las comunes de todos los comités
    (`flujos_comunes.aprobaciones`: any 1, all n, majority n // 2 + 1).
    """
    from app.services.flujos_comunes import aprobaciones as A
    asignado = p.get("assignee") or {}
    n = len(miembros_de_grupo(db, asignado.get("value"))) if asignado.get("type") in ("group", "committee") else 1
    n = max(n, 1)
    necesarias = A.necesarias(p.get("quorum") or "any", n)
    cuenta = A.recuento((v.get("decision") for v in votos), necesarias=necesarias, miembros=n)
    return necesarias, cuenta.a_favor, cuenta.en_contra, n


def acciones_posibles(db: Session, req, actor: Actor, f: dict, p: dict, estados: list) -> list[str]:
    """Decisiones que este actor puede tomar ahora sobre el paso (vacío si ninguna)."""
    if req.status not in ("in_progress", "on_hold") or req.current_phase_key != f.get("key"):
        return []
    if not paso_activo(f, estados, p.get("key")):
        return []
    st = next((s for s in estados if s.step_key == p.get("key")), None)
    if st and st.approval_request_id and (p.get("assignee") or {}).get("type") == "approval_workflow":
        from app.services.approval_engine import fuentes
        if fuentes.estado(db, TIPO_DE_APROBACION, st.id) == "pending":
            return []
    if not es_responsable(db, actor, req, p, f):
        return []
    votos = jload(st.votes if st else None, [])
    if actor.id and any(v.get("user_id") == actor.id for v in votos):
        return []
    lista = D.decisiones(f)
    if p.get("mode") == "task":
        lista = ["complete" if d == "approve" else d for d in lista]
    if req.status == "on_hold":
        lista = [d for d in lista if d in ("approve", "complete", "reject")]
    return lista


@dataclass
class _Decision:
    """Lo que ya se ha comprobado de una decisión y necesita cada forma de aplicarla."""
    db: Session
    req: object
    actor: Actor
    defn: dict
    f: dict
    p: dict
    st: object
    paso_clave: str
    decision: str
    destino: Optional[str]
    justificacion: Optional[str]
    es_bypass: bool

    @property
    def clave_fase(self) -> str:
        return self.f["key"]

    @property
    def nombre_de_aprobar(self) -> str:
        return "complete" if self.p.get("mode") == "task" else "approve"


def _paso_pendiente(db: Session, req, paso_clave: str) -> tuple[dict, dict, dict, object]:
    """(definición, fase, paso, estado) del paso si se puede decidir ahora; si no, el error."""
    if req.status not in ("in_progress", "on_hold"):
        raise error(409, "dem_estado_no_permite", estado=req.status)
    defn = flujo_de(req)
    f = D.fase(defn, req.current_phase_key)
    p = D.paso(f or {}, paso_clave)
    if f is None or p is None:
        raise error(404, "dem_paso_no_encontrado", paso=paso_clave)
    estados = estados_de_la_ronda(db, req)
    st = next((s for s in estados if s.step_key == paso_clave), None)
    if st is None or st.status != "pending" or not paso_activo(f, estados, paso_clave):
        # Sin ids a la vista (30-11-2026): el paso por su nombre, no por su clave interna.
        raise error(409, "dem_paso_ya_decidido", paso=D.nombre(p.get("name")) or "—")
    return defn, f, p, st


def _decision_permitida(req, f: dict, decision: str) -> str:
    """La decisión normalizada («complete» es «approve») si la fase y el estado la admiten."""
    if decision == "complete":
        decision = "approve"
    permitidas = ["approve" if d == "complete" else d for d in D.decisiones(f)]
    if decision not in permitidas or (req.status == "on_hold" and decision not in ("approve", "reject")):
        raise error(422, "dem_decision_no_permitida", decision=decision)
    return decision


def _exigir_responsable(db: Session, req, actor: Actor, f: dict, p: dict, st) -> None:
    """Fuera de la bandeja: el paso no puede estar delegado en ella y el actor debe ser responsable."""
    if st.approval_request_id:
        from app.services.approval_engine import fuentes
        if fuentes.estado(db, TIPO_DE_APROBACION, st.id) == "pending":
            raise error(409, "dem_paso_en_bandeja")
    if not es_responsable(db, actor, req, p, f):
        raise error(403, "dem_no_eres_responsable")


def _es_bypass(req, f: dict, decision: str) -> bool:
    es_bypass = decision == "fast_track" and bool(req.committee_required)
    if es_bypass and not (f.get("gate") or {}).get("allow_bypass", True):
        raise error(409, "dem_bypass_no_permitido")
    return es_bypass


def _exigir_campos(req, f: dict, decision: str) -> None:
    if decision not in ("approve", "fast_track", "to_committee"):
        return
    faltan = D.faltan(datos_de(req), f.get("required_fields") or [], req.title)
    if faltan:
        raise error(422, "dem_campos_obligatorios", campos=", ".join(faltan))


def _es_voto(actor: Actor, p: dict, decision: str) -> bool:
    """Aprobar o rechazar en un paso de grupo o comité con quórum «all» o «majority» es un voto."""
    return decision in ("approve", "reject") and p.get("quorum") in ("all", "majority") \
        and (p.get("assignee") or {}).get("type") in ("group", "committee") and actor.kind == "user"


def _votar(c: _Decision, momento: datetime) -> Optional[str]:
    """Anota el voto. Con el quórum resuelto da la decisión final; si aún falta, registra y da None."""
    votos = jload(c.st.votes, [])
    if any(v.get("user_id") == c.actor.id for v in votos):
        raise error(409, "dem_ya_votaste")
    votos.append({"user_id": c.actor.id, "name": c.actor.nombre, "decision": c.decision,
                  "note": c.justificacion, "at": momento.isoformat()})
    c.st.votes = json.dumps(votos, ensure_ascii=False)
    necesarias, a_favor, en_contra, n = _recuento(c.db, c.p, votos)
    from app.services.flujos_comunes import aprobaciones as A
    cuenta = A.recuento((v.get("decision") for v in votos), necesarias=necesarias, miembros=n)
    if cuenta.estado == A.PENDIENTE:
        registrar(c.db, c.req, c.actor, "vote_" + c.decision, desde=c.clave_fase, hacia=c.clave_fase,
                  paso=c.paso_clave, justificacion=c.justificacion, estado_previo=c.req.status,
                  datos={"a_favor": a_favor, "en_contra": en_contra, "necesarias": necesarias})
        return None
    return "approve" if cuenta.estado == A.APROBADO else "reject"


def _aplicar_aprobar(c: _Decision) -> None:
    """Aprueba el paso; si quedan pasos obligatorios pendientes sigue en la fase, si no pasa a la siguiente."""
    c.st.status = "done" if c.p.get("mode") == "task" else "approved"
    estados = estados_de_la_ronda(c.db, c.req)
    pendientes = [s for s in estados if s.status == "pending"
                  and not (D.paso(c.f, s.step_key) or {}).get("optional")]
    if pendientes:
        registrar(c.db, c.req, c.actor, c.nombre_de_aprobar, desde=c.clave_fase,
                  hacia=c.clave_fase, paso=c.paso_clave, justificacion=c.justificacion, estado_previo=c.req.status)
        _activar(c.db, c.req, c.f, c.actor)
        from app.services.demanda import avisos
        avisos.emitir(c.db, c.req, "decision", c.f)
        return
    destino_ = D.resolver_destino(c.defn, c.clave_fase,
                                  (c.f.get("targets") or {}).get("approve") or c.f.get("on_approve"), "next")
    entrar_en_fase(c.db, c.req, destino_, c.actor, c.nombre_de_aprobar,
                   justificacion=c.justificacion, paso=c.paso_clave)


def _aplicar_rechazar(c: _Decision) -> None:
    c.st.status = "rejected"
    _cancelar_bandeja(c.db, c.req, "cancelled", "Fase rechazada")
    destino_ = D.resolver_destino(c.defn, c.clave_fase,
                                  (c.f.get("targets") or {}).get("reject") or c.f.get("on_reject"), D.FIN_RECHAZADA)
    entrar_en_fase(c.db, c.req, destino_, c.actor, "reject", justificacion=c.justificacion, paso=c.paso_clave)


def _aplicar_devolver(c: _Decision) -> None:
    posibles = D.destinos_de_devolucion(c.defn, c.f)
    if c.destino not in posibles:
        raise error(422, "dem_destino_no_valido", destino=c.destino or "")
    c.st.status = "returned"
    _cancelar_bandeja(c.db, c.req, "cancelled", "Devuelta a otra fase")
    entrar_en_fase(c.db, c.req, c.destino, c.actor, "return", justificacion=c.justificacion, paso=c.paso_clave)


def _aplicar_saltar(c: _Decision) -> None:
    c.st.status = "skipped"
    _cancelar_bandeja(c.db, c.req, "cancelled", "Fase saltada")
    destino_ = c.destino if c.destino and D.fase(c.defn, c.destino) else D.siguiente(c.defn, c.clave_fase)
    entrar_en_fase(c.db, c.req, destino_, c.actor, "skip", justificacion=c.justificacion, paso=c.paso_clave,
                   bypass=True)


def _aplicar_pedir_informacion(c: _Decision) -> None:
    pedir_informacion(c.db, c.req, c.actor, c.paso_clave, c.justificacion)
    c.st.decided_by = None
    c.st.decided_at = None


def _aplicar_retener(c: _Decision) -> None:
    estado_previo = c.req.status
    c.req.status = "on_hold"
    c.st.decided_by = None
    c.st.decided_at = None
    registrar(c.db, c.req, c.actor, "hold", desde=c.clave_fase, hacia=c.clave_fase, paso=c.paso_clave,
              justificacion=c.justificacion, estado_previo=estado_previo)


def _aplicar_puerta(c: _Decision) -> None:
    """«fast_track» sale por la rama sin comité de la puerta; «to_committee», por la del comité."""
    c.st.status = "approved"
    g = c.f.get("gate") or {}
    destino_ = g.get("if_false") if c.decision == "fast_track" else g.get("if_true")
    destino_ = D.resolver_destino(c.defn, c.clave_fase, destino_, "next")
    entrar_en_fase(c.db, c.req, destino_, c.actor, c.decision, justificacion=c.justificacion, paso=c.paso_clave,
                   bypass=c.es_bypass,
                   datos_extra={"committee_required": c.req.committee_required,
                                "reasons": jload(c.req.committee_reasons, [])})


_APLICAR = {"approve": _aplicar_aprobar, "reject": _aplicar_rechazar, "return": _aplicar_devolver,
            "skip": _aplicar_saltar, "request_info": _aplicar_pedir_informacion, "hold": _aplicar_retener,
            "fast_track": _aplicar_puerta, "to_committee": _aplicar_puerta}


def decidir(db: Session, req, actor: Actor, paso_clave: str, decision: str, *,
            destino: Optional[str] = None, justificacion: Optional[str] = None,
            desde_bandeja: bool = False) -> None:
    """Una decisión sobre un paso de la fase actual. Commitea."""
    defn, f, p, st = _paso_pendiente(db, req, paso_clave)
    decision = _decision_permitida(req, f, decision)
    if not desde_bandeja:
        _exigir_responsable(db, req, actor, f, p, st)
    exigir_segregacion(db, actor, req, f)
    es_bypass = _es_bypass(req, f, decision)
    _exigir_justificacion(decision, justificacion, es_bypass)
    _exigir_campos(req, f, decision)
    momento = ahora()
    c = _Decision(db=db, req=req, actor=actor, defn=defn, f=f, p=p, st=st, paso_clave=paso_clave,
                  decision=decision, destino=destino, justificacion=justificacion, es_bypass=es_bypass)

    if _es_voto(actor, p, decision):
        decision = _votar(c, momento)
        if decision is None:
            db.commit()
            return
        c.decision = decision

    st.decided_by = actor.id if actor.kind == "user" else None
    st.decided_at = momento
    st.note = justificacion
    if req.status == "on_hold":
        req.status = "in_progress"
    aplicar = _APLICAR.get(decision)
    if aplicar is not None:
        aplicar(c)
    db.commit()


def pedir_informacion(db: Session, req, actor: Actor, paso_clave: Optional[str], justificacion: str) -> None:
    """«Pendiente de información»: vuelve al solicitante y para el reloj si la fase lo dice."""
    f = fase_actual(req) or {}
    estado_previo = req.status
    req.status = "pending_info"
    if f.get("pause_on_info", True):
        req.paused_since = ahora()
    registrar(db, req, actor, "request_info", desde=req.current_phase_key, hacia=req.current_phase_key,
              paso=paso_clave, justificacion=justificacion, estado_previo=estado_previo)
    from app.services.demanda import avisos
    avisos.emitir(db, req, "info_requested", f, {"mensaje": justificacion})


def reanudar(db: Session, req, actor: Actor, nota: Optional[str] = None) -> None:
    """El solicitante aporta la información: vuelve a la fase y corre el reloj (sin contar la pausa)."""
    if req.status != "pending_info":
        raise error(409, "dem_estado_no_permite", estado=req.status)
    pausado = 0.0
    if req.paused_since:
        pausado = max(0.0, (ahora() - _aware(req.paused_since)).total_seconds())
        req.paused_seconds = (req.paused_seconds or 0.0) + pausado
        if req.sla_due_at:
            req.sla_due_at = _aware(req.sla_due_at) + timedelta(seconds=pausado)
        req.paused_since = None
    req.status = "in_progress"
    registrar(db, req, actor, "info_provided", desde=req.current_phase_key, hacia=req.current_phase_key,
              justificacion=nota, estado_previo="pending_info", datos={"paused_seconds": round(pausado)})
    from app.services.demanda import avisos
    avisos.emitir(db, req, "decision", fase_actual(req))


# ── Puente con la bandeja de aprobaciones ────────────────────────────────────

def aplicar_desde_bandeja(req_aprobacion, decision: str, actor_usuario, db: Session) -> None:
    """Decisión final de la bandeja sobre un paso delegado (`fuentes.aplicar`)."""
    from app.models.demanda import DemandRequest, DemandStepState
    st = db.query(DemandStepState).filter(DemandStepState.id == req_aprobacion.entity_id).first()
    if st is None or st.status != "pending":
        return
    req = db.query(DemandRequest).filter(DemandRequest.id == st.request_id).first()
    if req is None or req.current_phase_key != st.phase_key or req.phase_round != st.round:
        return
    from app.services.demanda.acceso import de_usuario
    nota = getattr(req_aprobacion, "final_note", None)
    decidir(db, req, de_usuario(actor_usuario), st.step_key,
            "approve" if decision == "approved" else "reject",
            justificacion=nota or ("Aprobado en la bandeja" if decision == "approved" else "Rechazado en la bandeja"),
            desde_bandeja=True)


# ── Plazos ───────────────────────────────────────────────────────────────────

def estado_del_plazo(req) -> Optional[str]:
    if req.status == "pending_info":
        return "paused"
    if req.status not in ("in_progress", "on_hold") or not req.sla_due_at:
        return None
    vence = _aware(req.sla_due_at)
    momento = ahora()
    if momento >= vence:
        return "breached"
    entrada = _aware(req.phase_entered_at) or momento
    f = fase_actual(req) or {}
    pct = float(f.get("sla_warn_pct") or 80) / 100.0
    total = (vence - entrada).total_seconds()
    if total > 0 and (momento - entrada).total_seconds() >= total * pct:
        return "warning"
    return "ok"


def horas_efectivas(req) -> float:
    """Horas desde el envío, sin contar las pausas por información pendiente."""
    if not req.submitted_at:
        return 0.0
    fin = _aware(req.closed_at) or ahora()
    pausa = (req.paused_seconds or 0.0)
    if req.paused_since:
        pausa += max(0.0, (ahora() - _aware(req.paused_since)).total_seconds())
    return round(max(0.0, (fin - _aware(req.submitted_at)).total_seconds() - pausa) / 3600.0, 2)


def revisar_plazos(db: Session, org_id: Optional[str]) -> dict:
    """Avisa al acercarse y al vencer el plazo de la fase (una vez por fase y ronda)."""
    from app.models.demanda import DemandRequest
    from app.services.demanda import avisos
    q = db.query(DemandRequest).filter(DemandRequest.status.in_(("in_progress", "on_hold")),
                                       DemandRequest.sla_due_at.isnot(None))
    if org_id:
        q = q.filter(DemandRequest.organization_id == org_id)
    avisados = vencidos = 0
    for req in q.all():
        estado = estado_del_plazo(req)
        f = fase_actual(req)
        if estado == "breached" and not req.sla_breached:
            req.sla_breached = req.sla_warned = True
            registrar(db, req, SISTEMA, "sla_breach", desde=req.current_phase_key, hacia=req.current_phase_key,
                      estado_previo=req.status)
            avisos.emitir(db, req, "sla_breach", f)
            vencidos += 1
        elif estado == "warning" and not req.sla_warned:
            req.sla_warned = True
            avisos.emitir(db, req, "sla_warning", f)
            avisados += 1
    db.commit()
    return {"warned": avisados, "breached": vencidos}
