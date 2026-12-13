"""Asignaciones FDE ↔ cliente y escritorio «Mis cuentas» (PENDIENTE 75, docs/FDE.md §1.1).

Una tarjeta por cuenta con salud, valor, despliegues, UAT pendiente, incidencias abiertas y SLA en riesgo, siguiente
hito, horas del mes, peticiones de campo abiertas y avance de la incorporación de datos. Cada dato lleva la ruta de
su pantalla de siempre (la tarjeta no duplica pantallas). Las asignaciones se dan y se terminan con `fde.gestionar`
y quedan en la cadena de auditoría.
"""
from __future__ import annotations

from datetime import date
from typing import Optional

from sqlalchemy import case, func

from app.core.codigos_de_error import error
from app.core.invalidacion_por_tablas import vigilar
from app.services.audit import audit_log
from app.services.fde import comun
from app.models.fde import PAPELES


def _ver_asignacion(a, usuarios: dict, clientes: dict) -> dict:
    hoy = comun.hoy()
    return {"id": a.id, "user_id": a.user_id, "usuario": usuarios.get(a.user_id), "client_id": a.client_id,
            "cliente": clientes.get(a.client_id), "papel": a.papel, "desde": comun.iso(a.desde),
            "hasta": comun.iso(a.hasta), "vigente": a.desde <= hoy and (a.hasta is None or a.hasta >= hoy)}


def listar_asignaciones(db, user, client_id: Optional[str] = None, solo_vigentes: bool = False) -> list[dict]:
    from app.models.fde import AsignacionFde as A
    org = user.organization_id
    q = comun.asignaciones_vigentes(db, org, client_id=client_id) if solo_vigentes else \
        db.query(A).filter(A.organization_id == org, *([A.client_id == client_id] if client_id else []))
    filas = q.order_by(A.desde.desc()).all()
    usuarios = comun.nombres_de_usuarios(db, org, (a.user_id for a in filas))
    clientes = comun.nombres_de_clientes(db, org, (a.client_id for a in filas))
    return [_ver_asignacion(a, usuarios, clientes) for a in filas]


def asignar(db, user, datos: dict) -> dict:
    from app.models.fde import AsignacionFde as A
    from app.models.user import User
    org = user.organization_id
    c = comun.cliente(db, org, datos.get("client_id"))
    persona = db.query(User).filter(User.organization_id == org, User.id == datos.get("user_id")).first()
    if persona is None:
        raise error(404, "no_encontrado", que="usuario")
    papel = comun.opcion("papel", datos.get("papel"), PAPELES, "fde")
    desde = comun.fecha(datos.get("desde"), "desde") or comun.hoy()
    hasta = comun.fecha(datos.get("hasta"), "hasta")
    if hasta is not None and hasta < desde:
        raise error(422, "fde_fechas_no_validas")
    a = A(organization_id=org, user_id=persona.id, client_id=c.id, papel=papel, desde=desde, hasta=hasta)
    db.add(a)
    db.flush()
    audit_log(db, user, "ASSIGN", "fde_asignaciones", a.id, f"{persona.full_name} · {c.name}",
              new_values={"usuario": persona.full_name, "cliente": c.name, "papel": papel,
                          "desde": desde.isoformat(), "hasta": comun.iso(hasta)}, organization_id=org)
    db.commit()
    return _ver_asignacion(a, {persona.id: persona.full_name}, {c.id: c.name})


def terminar(db, user, asignacion_id: str, hasta: Optional[date] = None) -> dict:
    from app.models.fde import AsignacionFde as A
    org = user.organization_id
    a = db.query(A).filter(A.organization_id == org, A.id == asignacion_id).first()
    if a is None:
        raise error(404, "no_encontrado", que="asignacion")
    fin = hasta or comun.hoy()
    if fin < a.desde:
        raise error(422, "fde_fechas_no_validas")
    antes = comun.iso(a.hasta)
    a.hasta = fin
    audit_log(db, user, "UPDATE", "fde_asignaciones", a.id, None, old_values={"hasta": antes},
              new_values={"hasta": fin.isoformat()}, organization_id=org)
    db.commit()
    return _ver_asignacion(a, comun.nombres_de_usuarios(db, org, [a.user_id]),
                           comun.nombres_de_clientes(db, org, [a.client_id]))


# ── Escritorio ───────────────────────────────────────────────────────────────
#
# 13-12-2026: todo en lote. Medido con la demo (15 cuentas): `GET /fde/cuentas?todas=true` hacía 884 consultas
# (una tanda por cuenta y por dato, y la salud del cliente completa con su presupuesto y entregas, que la tarjeta no
# usa). Ahora cada dato es UNA consulta agrupada para todas las cuentas (ver la medida en CHANGELOG).

def _proyectos_a_cliente(proyectos_por_cliente: dict) -> dict:
    return {p.id: cid for cid, ps in proyectos_por_cliente.items() for p in ps}


def _uat_pendiente(db, org: str, proyectos_por_cliente: dict) -> dict:
    from app.models.client_portal import UATSession, UATStatus
    cliente_de = _proyectos_a_cliente(proyectos_por_cliente)
    salida = {cid: 0 for cid in proyectos_por_cliente}
    if cliente_de:
        for pid, n in db.query(UATSession.project_id, func.count(UATSession.id)).filter(
                UATSession.organization_id == org, UATSession.project_id.in_(list(cliente_de)),
                UATSession.status.in_((UATStatus.pending, UATStatus.in_progress))).group_by(UATSession.project_id).all():
            salida[cliente_de[pid]] += int(n or 0)
    return salida


def _incidencias(db, org: str, ids: list) -> dict:
    from app.models.service_desk import Ticket
    from app.models.service_desk._enums import ESTADOS_DE_TICKET_ABIERTOS, SLAStatus
    en_riesgo = func.sum(case((Ticket.sla_resolution_status.in_((SLAStatus.at_risk, SLAStatus.breached)), 1), else_=0))
    filas = {cid: (n, r) for cid, n, r in db.query(Ticket.client_id, func.count(Ticket.id), en_riesgo).filter(
        Ticket.organization_id == org, Ticket.client_id.in_(ids),
        Ticket.status.in_(ESTADOS_DE_TICKET_ABIERTOS)).group_by(Ticket.client_id).all()}
    return {cid: {"abiertas": int(filas.get(cid, (0, 0))[0] or 0), "sla_en_riesgo": int(filas.get(cid, (0, 0))[1] or 0)}
            for cid in ids}


def _siguiente_hito(db, org: str, proyectos_por_cliente: dict) -> dict:
    from app.models.financial import ProjectMilestone as H
    cliente_de = _proyectos_a_cliente(proyectos_por_cliente)
    proyecto = {p.id: p for ps in proyectos_por_cliente.values() for p in ps}
    salida: dict = {cid: None for cid in proyectos_por_cliente}
    if not cliente_de:
        return salida
    hoy = comun.hoy()
    for h in (db.query(H).filter(H.organization_id == org, H.project_id.in_(list(cliente_de)), H.is_active.is_(True),
                                 H.is_completed.is_(False), H.due_date.isnot(None)).order_by(H.due_date).all()):
        cid = cliente_de[h.project_id]
        if salida[cid] is None:  # el primero por fecha de cada cuenta
            p = proyecto[h.project_id]
            salida[cid] = {"nombre": h.name, "fecha": comun.iso(h.due_date), "proyecto": p.code,
                           "proyecto_nombre": p.name, "vencido": h.due_date < hoy, "ruta": f"/projects/{p.id}"}
    return salida


def _horas_del_mes(db, org: str, proyectos_por_cliente: dict, user_id: Optional[str] = None) -> dict:
    from app.models.imputation import Imputation as I
    cliente_de = _proyectos_a_cliente(proyectos_por_cliente)
    salida = {cid: 0.0 for cid in proyectos_por_cliente}
    if not cliente_de:
        return salida
    hoy = comun.hoy()
    q = db.query(I.project_id, func.coalesce(func.sum(I.hours), 0)).filter(
        I.organization_id == org, I.project_id.in_(list(cliente_de)), I.date >= hoy.replace(day=1), I.date <= hoy)
    if user_id:
        q = q.filter(I.user_id == user_id)
    for pid, horas in q.group_by(I.project_id).all():
        salida[cliente_de[pid]] += float(horas or 0)
    return {cid: round(h, 2) for cid, h in salida.items()}


def _peticiones_abiertas(db, org: str, proyectos_por_cliente: dict) -> dict:
    from app.models.client_portal import FeatureRequest as F, FeatureRequestStatus as S
    cliente_de = _proyectos_a_cliente(proyectos_por_cliente)
    salida = {cid: {"abiertas": 0, "de_campo": 0} for cid in proyectos_por_cliente}
    if not cliente_de:
        return salida
    de_campo = func.sum(case((F.origen == "campo", 1), else_=0))
    for pid, n, campo in db.query(F.project_id, func.count(F.id), de_campo).filter(
            F.organization_id == org, F.project_id.in_(list(cliente_de)),
            F.status.notin_((S.rejected, S.done))).group_by(F.project_id).all():
        cid = cliente_de[pid]
        salida[cid] = {"abiertas": salida[cid]["abiertas"] + int(n or 0), "de_campo": salida[cid]["de_campo"] + int(campo or 0)}
    return salida


def tarjetas(db, user, clientes: list, papeles: dict, equipos: dict) -> list[dict]:
    """Las tarjetas de varias cuentas (clientes `clientes`), con un número fijo de consultas."""
    from app.services.fde import despliegues, incorporacion, salud, valor
    org = user.organization_id
    ids = [c.id for c in clientes]
    if not ids:
        return []
    todos = comun.proyectos_de_clientes(db, org, ids, activos=False)
    activos = {cid: [p for p in ps if comun.es_proyecto_activo(p)] for cid, ps in todos.items()}
    saludes = salud.calcular_en_lote(db, org, ids, activos)
    valores = valor.indicadores_en_lote(db, org, ids, todos)
    desp = despliegues.resumen_de_clientes(db, org, ids)
    uat = _uat_pendiente(db, org, activos)
    incid = _incidencias(db, org, ids)
    hitos = _siguiente_hito(db, org, activos)
    horas = _horas_del_mes(db, org, activos)
    mias = _horas_del_mes(db, org, activos, user.id)
    peticiones = _peticiones_abiertas(db, org, activos)
    incorp = incorporacion.avance_de_clientes(db, org, ids)
    return [{
        "client_id": c.id, "cliente": c.name, "papel": papeles.get(c.id), "equipo": equipos.get(c.id, []),
        "salud": saludes[c.id], "valor": valores[c.id], "despliegues": desp[c.id], "uat_pendiente": uat[c.id],
        "incidencias": incid[c.id], "siguiente_hito": hitos[c.id], "horas_mes": horas[c.id], "mis_horas_mes": mias[c.id],
        "peticiones": peticiones[c.id], "incorporacion": incorp[c.id],
        "proyectos": [{"codigo": p.code, "nombre": p.name, "ruta": f"/projects/{p.id}"} for p in activos[c.id]],
        "rutas": {"cliente": f"/clients?client={c.id}", "uat": "/uat", "incidencias": "/service-desk",
                  "horas": "/time", "peticiones": "/client-portal"},
    } for c in clientes]


#: PENDIENTE 78 (13-12-2026): el escritorio FDE junta ~35 consultas agregadas de una veintena de tablas (salud,
#: valor, despliegues, UAT, incidencias, márgenes…): 760 ms con la demo de 10 años. Va a la caché común por
#: empresa y persona (`CACHE_COMPARTIDA_TTL_S`); las escrituras en las tablas propias de FDE la invalidan al
#: confirmar; lo que viene de fuera (tickets, horas, gastos) se refleja al caducar el TTL.
CACHE_ESCRITORIO = "fde.cuentas"
_TABLAS_FDE = {"fde_asignaciones", "cliente_despliegues", "valor_resultados", "valor_mediciones",
               "necesidades_de_producto", "necesidad_peticiones", "activos_reutilizables", "activo_usos",
               "incorporacion_fuentes", "estancias_en_cliente", "clients"}
vigilar(CACHE_ESCRITORIO, _TABLAS_FDE)


def mis_cuentas(db, user, todas: bool = False) -> dict:
    """Escritorio: mis cuentas (asignaciones vigentes) o, con `todas` y `fde.gestionar`, todas las cuentas con
    alguna asignación vigente. En caché (ver `CACHE_ESCRITORIO`)."""
    from app.core import cache_compartida as cache
    return cache.obtener_o_calcular(CACHE_ESCRITORIO, user.organization_id, lambda: _mis_cuentas(db, user, todas),
                                    partes={"u": user.id, "todas": bool(todas)})


def _mis_cuentas(db, user, todas: bool) -> dict:
    from app.models.clients import Client
    org = user.organization_id
    gestion = comun.puede_gestionar(db, user)
    vigentes = comun.asignaciones_vigentes(db, org).all()
    if todas and gestion:
        cuentas = {a.client_id for a in vigentes}
    else:
        cuentas = {a.client_id for a in vigentes if a.user_id == user.id}
    usuarios = comun.nombres_de_usuarios(db, org, (a.user_id for a in vigentes))
    clientes = db.query(Client).filter(Client.organization_id == org, Client.id.in_(cuentas)).order_by(Client.name).all() \
        if cuentas else []
    papeles, equipos = {}, {}
    for c in clientes:
        del_cliente = [a for a in vigentes if a.client_id == c.id]
        papeles[c.id] = next((a.papel for a in del_cliente if a.user_id == user.id), None)
        equipos[c.id] = [{"usuario": usuarios.get(a.user_id), "papel": a.papel}
                         for a in sorted(del_cliente, key=lambda a: (PAPELES.index(a.papel) if a.papel in PAPELES else 9,
                                                                    usuarios.get(a.user_id) or ""))]
    return {"puede_gestionar": gestion, "todas": bool(todas and gestion),
            "cuentas": tarjetas(db, user, clientes, papeles, equipos)}
