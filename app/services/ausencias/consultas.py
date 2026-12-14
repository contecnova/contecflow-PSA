"""Lecturas para la pantalla: quién ve una ausencia, su detalle y la bandeja de quien aprueba."""
from __future__ import annotations

import json
from typing import Optional

from sqlalchemy.orm import Session

from app.core.errores import ErrorDeDominio
from app.models.ausencias import EventoDeAusencia
from app.models.resources import Absence, AbsenceStatus
from app.services.ausencias import cupos, documentos
from app.core.codigos_de_error import error


def _rol(u) -> str:
    return str(getattr(getattr(u, "role", None), "value", getattr(u, "role", None)) or "")


def visible(db: Session, usuario, absence_id: str) -> Absence:
    """La ausencia si la puede ver: la persona, su sustituto, sus responsables,
    quien la aprueba, RRHH, administración y los jefes de equipo / PM (como el
    calendario de equipo). Si no, 404 (no se filtra que existe)."""
    a = db.query(Absence).filter(Absence.id == absence_id).first()
    if a is None:
        raise error(404, "no_encontrado", detail="Ausencia no encontrada", que="ausencia")
    if (a.user_id == usuario.id or a.substitute_id == usuario.id or usuario.is_superadmin
            or _rol(usuario) in ("admin", "hr", "pm", "team_lead")
            or documentos._es_responsable(db, usuario, a) or documentos._es_aprobador(db, usuario, a)):
        return a
    raise error(404, "no_encontrado", detail="Ausencia no encontrada", que="ausencia")


def _nombres(db: Session, ids) -> dict:
    from app.models.user import User
    ids = {i for i in ids if i}
    return dict(db.query(User.id, User.full_name).filter(User.id.in_(ids)).all()) if ids else {}


def _aprobacion(db: Session, a: Absence) -> Optional[dict]:
    from app.models.billing_reports import ApprovalRequest
    from app.services.approval_engine import pasos as _pasos
    req = db.query(ApprovalRequest).filter(ApprovalRequest.entity_type == "leave", ApprovalRequest.entity_id == a.id) \
        .order_by(ApprovalRequest.created_at.desc()).first()
    if req is None:
        return None
    pasos = _pasos.pasos_de(db, req)
    nombres = _nombres(db, [d.approver_id for d in req.decisions or []])
    return {"id": req.id, "estado": req.status, "paso_actual": req.current_step,
            "pasos": [{"orden": s.step_order, "nombre": s.name, "tipo": getattr(s, "kind", None) or "approve",
                       "aprobador": s.approver_type, "rol": s.approver_role} for s in pasos],
            "decisiones": [{"orden": d.step_order, "decision": d.decision, "nota": d.note,
                            "quien": nombres.get(d.approver_id),
                            "cuando": d.decided_at.isoformat() if getattr(d, "decided_at", None) else None}
                           for d in sorted(req.decisions or [], key=lambda d: (d.step_order, str(d.id)))]}


def _explicacion(db: Session, usuario, a: Absence) -> Optional[dict]:
    from app.services.politicas import servicio
    try:
        e = servicio.explicaciones(db, usuario, "ausencias", a.id)
    except ErrorDeDominio:
        return None
    ultima = (e.get("evaluaciones") or [None])[0]
    return ultima


def detalle(db: Session, usuario, a: Absence) -> dict:
    from app.services.absence_service import serialize_absence
    eventos = db.query(EventoDeAusencia).filter(EventoDeAusencia.absence_id == a.id) \
        .order_by(EventoDeAusencia.orden).all()
    nombres = _nombres(db, [e.actor_id for e in eventos])
    privado = serialize_absence(a, usuario, db)["private"]
    return {
        "ausencia": serialize_absence(a, usuario, db),
        "linea_de_tiempo": [{"tipo": e.tipo, "quien": nombres.get(e.actor_id),
                             "cuando": e.created_at.isoformat() if e.created_at else None,
                             "datos": {} if privado else json.loads(e.datos or "{}")} for e in eventos],
        **documentos.listar(db, usuario, a),
        "plazas": cupos.reservas_de(db, a.id),
        "posicion_en_espera": cupos.posicion(db, a.id) if a.status == AbsenceStatus.waitlisted else None,
        "aprobacion": _aprobacion(db, a),
        "explicacion": _explicacion(db, usuario, a),
        "puede_gestionar": _puede_gestionar(db, usuario, a),
    }


def _puede_gestionar(db: Session, usuario, a: Absence) -> bool:
    try:
        documentos.exigir_gestion(db, usuario, a)
        return True
    except ErrorDeDominio:
        return False


def _sin_requisitos() -> tuple:
    """Opciones de carga de las ausencias de la bandeja (PENDIENTE 79): con su persona (la usan el horario y la
    serialización; antes, una consulta más) y sin precargar los requisitos documentales de su tipo (`selectin`: una
    consulta por cada lectura de ausencias; la bandeja no los usa y, si alguien los mira, se leen entonces)."""
    from sqlalchemy.orm import defaultload, joinedload
    from app.models.ausencias import TipoDeAusencia
    return (joinedload(Absence.user), defaultload(Absence.absence_type).lazyload(TipoDeAusencia.requisitos))


def _pendientes(db: Session, usuario) -> list[dict]:
    """Lo que le toca decidir: las solicitudes `leave` del motor de aprobaciones en las que le toca el paso actual
    (no las suyas) y, sin flujo, las ausencias pendientes (todas para RRHH/admin; para PM y jefes de equipo, las de
    quien depende de él).

    PENDIENTE 79: las ausencias de las solicitudes y las pendientes, en UNA consulta, cada una con «tiene alguna
    solicitud `leave`» (antes, tres: las de las solicitudes, las pendientes y cuáles tienen flujo; y antes de eso,
    una por solicitud y otra por pendiente, por el índice `ix_approval_requests_entity_type_entity_id`)."""
    from sqlalchemy import and_, exists, or_
    from app.models.billing_reports import ApprovalRequest
    from app.services.approval_engine._base import responsable_de_nivel
    from app.services.approval_engine.requests import get_pending_for_user
    pendientes = [(req, paso) for req, paso in get_pending_for_user(db, usuario, "leave")
                  if req.entity_type == "leave"]
    ids = {req.entity_id for req, _ in pendientes}
    ve_sin_flujo = _rol(usuario) in ("admin", "hr", "pm", "team_lead") or usuario.is_superadmin
    filtros = ([Absence.id.in_(ids)] if ids else []) + (
        [and_(Absence.status == AbsenceStatus.pending, Absence.is_active.is_(True))] if ve_sin_flujo else [])
    if not filtros:
        return []
    tiene_flujo = exists().where(ApprovalRequest.organization_id == Absence.organization_id,
                                 ApprovalRequest.entity_type == "leave", ApprovalRequest.entity_id == Absence.id)
    filas = db.query(Absence, tiene_flujo).options(*_sin_requisitos()).filter(or_(*filtros)).all()
    ausencias = {a.id: a for a, _ in filas}
    salida = []
    for req, paso in pendientes:
        a = ausencias.get(req.entity_id)
        if a is None or a.user_id == usuario.id:
            continue
        salida.append({"solicitud_id": req.id, "paso": paso.name, "a": a})
    if not ve_sin_flujo:
        return salida
    vistas = {x["a"].id for x in salida}
    for a, con_flujo in filas:
        if a.status != AbsenceStatus.pending or a.is_active is not True:
            continue
        if a.id in vistas or a.user_id == usuario.id or con_flujo:
            continue
        if _rol(usuario) not in ("admin", "hr") and responsable_de_nivel(db, a.user_id, 1) != usuario.id:
            continue
        salida.append({"solicitud_id": None, "paso": None, "a": a})
    return salida


def _impacto_en_turnos(db: Session, a: Absence, ctx: dict) -> list[dict]:
    """Las celdas de cobertura de los turnos que la ausencia deja (si el rango cabe en un cuadrante)."""
    from app.services.ausencias import turnos
    con_turno = [d for d in ctx["_ausencia"]["dias"] if d.get("turno")]
    if not con_turno:
        return []
    d0, d1 = min(d["fecha"] for d in con_turno), max(d["fecha"] for d in con_turno)
    if (d1 - d0).days >= turnos.MAX_DIAS_DE_CUADRANTE:
        return []
    mios = {(d["fecha"].isoformat(), d["turno"]) for d in con_turno}
    c = turnos.cobertura(db, d0, d1, simular={"user_id": a.user_id, "dias": con_turno})
    return [y for y in c["celdas"] if (y["fecha"], y["turno_id"]) in mios]


def bandeja(db: Session, usuario) -> list[dict]:
    """Lo que este usuario tiene que decidir: las solicitudes `leave` en las que
    le toca el paso actual (motor de aprobaciones) y, sin flujo, las pendientes
    de quien depende de él. Con la explicación de las políticas y el impacto en
    la cobertura de los turnos afectados."""
    from app.core.memo_de_lectura import leyendo
    with leyendo(db):
        salida = _pendientes(db, usuario)
        # Un cálculo de saldos compartido entre las filas (tipo que manda, fichas, ausencias y movimientos de todas
        # las personas de una vez; la media diaria de cada persona y periodo, una vez).
        cache_de_saldos: dict = {}
        _preparar_ambito(db, [x["a"] for x in salida], cache_de_saldos)
        return _bandeja(db, usuario, salida, cache_de_saldos)


def _preparar_ambito(db: Session, ausencias: list, cache_de_saldos: dict) -> None:
    """PENDIENTE 79: declara el ámbito de lectura de la bandeja (las personas de las peticiones; sus días y los
    periodos de sus saldos, con los anteriores de los que arrastran) para que cuadrante, festivos, externos y
    personas se lean una vez para todas las filas, y precarga en UNA consulta las ausencias que necesitan los
    saldos (las de esas personas) y los compañeros ausentes (las de todos que solapan con alguna petición)."""
    from sqlalchemy import and_, or_
    from app.core.memo_de_lectura import declarar_ambito
    from app.services.ausencias import reglas, saldos
    if not ausencias:
        return
    fechas = [f for a in ausencias for f in (a.start_date, a.end_date)]
    d0, d1 = min(fechas), max(fechas)
    anios: set = set()
    for a in ausencias:
        rango = saldos.rango_de_lectura(db, reglas._tipo(db, a), a.start_date, cache_de_saldos)
        if rango:
            fechas.extend(rango)
            anios.update(range(rango[0].year, rango[1].year + 1))
    personas = sorted({a.user_id for a in ausencias})
    a0, a1 = min(fechas), max(fechas)
    declarar_ambito(db, personas, a0, a1)
    vivas = (AbsenceStatus.approved, AbsenceStatus.pending)  # las que cuentan como compañero ausente
    filas = db.query(Absence).options(*reglas.carga_de_solapadas()).filter(Absence.is_active.is_(True), or_(
        and_(Absence.user_id.in_(personas), Absence.status.in_(saldos.CUENTAN), Absence.start_date >= a0,
             Absence.start_date <= a1),
        and_(Absence.status.in_(vivas), Absence.start_date <= d1, Absence.end_date >= d0))).all()
    reglas.precargar_solapadas(db, d0, d1, [x for x in filas if x.status in vivas and x.start_date <= d1
                                            and x.end_date >= d0])
    de_ellas = set(personas)
    saldos.precargar_personas(db, personas, cache_de_saldos, anios, rango_de_ausencias=(a0, a1), ausencias=[
        x for x in filas if x.user_id in de_ellas and x.status in saldos.CUENTAN and a0 <= x.start_date <= a1])


def _bandeja(db: Session, usuario, salida: list, cache_de_saldos: dict) -> list[dict]:
    from app.services.absence_service import _idioma_de, serialize_absence
    from app.services.ausencias import reglas
    from app.services.horario.efectivo import personas
    idioma = _idioma_de(usuario, db)  # PENDIENTE 79: una vez, no dos consultas por fila
    from app.services.politicas import servicio
    personas(db, sorted({x["a"].user_id for x in salida}))  # todas de una vez (luego, del mapa de identidad)
    # Explicación y plazas de todas las filas en una consulta cada una (antes, tres por fila).
    explicaciones = servicio.ultimas_evaluaciones(db, usuario, "ausencias", [x["a"] for x in salida])
    plazas = cupos.reservas_de_varias(db, [x["a"].id for x in salida])
    filas = []
    for x in salida:
        a = x["a"]
        ctx = reglas.contexto_de_bandeja(db, a, cache_de_saldos)
        impacto = _impacto_en_turnos(db, a, ctx)
        filas.append({"solicitud_id": x["solicitud_id"], "paso": x["paso"], "sin_flujo": x["solicitud_id"] is None,
                      "ausencia": serialize_absence(a, usuario, db, idioma=idioma),
                      "explicacion": explicaciones.get(a.id),
                      "impacto": impacto, "companeros_ausentes": ctx["companeros_ausentes"],
                      "cobertura_restante": ctx["cobertura_restante"], "saldo_restante": ctx["saldo_restante"],
                      "plazas": plazas.get(a.id, [])})
    return sorted(filas, key=lambda f: f["ausencia"]["start_date"])
