"""Página de estado privada del cliente (PENDIENTE 76, bloque 3; docs/portal/PORTAL_DE_VALOR.md §6).

- **Despliegues** del cliente (`cliente_despliegues` del FDE, tal cual: `fde.despliegues.resumen_de_cliente`) con
  semáforo: `activo` verde, `degradado` ámbar, `caido` rojo; con un mantenimiento en curso, «mantenimiento».
- **Disponibilidad** de los últimos `PORTAL_DISPONIBILIDAD_DIAS` días: 1 − (tiempo con alguna incidencia crítica
  (P1) del cliente abierta) / periodo. Los intervalos solapados cuentan una vez. Sin incidencias críticas, 100 %.
- **Incidencias en curso** del cliente (tickets de tipo incidencia abiertos) con el tiempo estimado de resolución
  (`sla_resolution_due` del SLA de siempre). Solo número, título, prioridad y estado: nada interno.
- **Mantenimientos** (`maintenance_windows` visibles en el portal) del cliente, de uno de sus despliegues o generales
  (sin cliente ni despliegue): próximos y en curso, y el historial.
"""
from __future__ import annotations

from datetime import timedelta
from typing import Optional

from app.services.portal_valor import comun

SEMAFORO = {"activo": "verde", "degradado": "ambar", "caido": "rojo"}
_ORDEN = {"rojo": 3, "ambar": 2, "mantenimiento": 1, "verde": 0}
HISTORIAL_DE_MANTENIMIENTOS = 20


def _aware(d):
    from datetime import timezone
    return d.replace(tzinfo=timezone.utc) if d is not None and d.tzinfo is None else d


def _mantenimientos_q(db, org: str, client_id: str):
    from sqlalchemy import and_, or_
    from app.models.cab import MaintenanceWindow as W
    from app.models.fde import ClienteDespliegue as D
    suyos = db.query(D.id).filter(D.organization_id == org, D.client_id == client_id)
    return db.query(W).filter(W.organization_id == org, W.visible_en_portal.is_(True), or_(
        W.client_id == client_id, W.despliegue_id.in_(suyos),
        and_(W.client_id.is_(None), W.despliegue_id.is_(None))))


def _ver_mantenimiento(w, nombres: dict) -> dict:
    return {"id": w.id, "nombre": w.name, "inicio": comun.iso(w.start_dt), "fin": comun.iso(w.end_dt),
            "impacto": w.impacto, "nota": w.nota_cliente, "despliegue": nombres.get(w.despliegue_id),
            "general": w.client_id is None and w.despliegue_id is None}


def mantenimientos(db, org: str, client_id: str) -> dict:
    from app.models.cab import MaintenanceWindow as W
    from app.models.fde import ClienteDespliegue as D
    ahora = comun.ahora()
    q = _mantenimientos_q(db, org, client_id)
    proximos = q.filter(W.end_dt >= ahora).order_by(W.start_dt).all()
    pasados = q.filter(W.end_dt < ahora).order_by(W.start_dt.desc()).limit(HISTORIAL_DE_MANTENIMIENTOS).all()
    ids = {w.despliegue_id for w in proximos + pasados if w.despliegue_id}
    nombres = {d.id: f"{d.codigo} · {d.nombre}" for d in db.query(D).filter(D.organization_id == org, D.id.in_(ids))} \
        if ids else {}
    return {"proximos": [{**_ver_mantenimiento(w, nombres), "en_curso": _aware(w.start_dt) <= ahora}
                         for w in proximos],
            "historial": [_ver_mantenimiento(w, nombres) for w in pasados]}


def _en_mantenimiento(db, org: str, client_id: str) -> set:
    """Despliegues con un mantenimiento en curso (o todos, `"*"`, si es general o del cliente)."""
    from app.models.cab import MaintenanceWindow as W
    ahora = comun.ahora()
    salida = set()
    for w in _mantenimientos_q(db, org, client_id).filter(W.start_dt <= ahora, W.end_dt >= ahora):
        salida.add(w.despliegue_id or "*")
    return salida


def despliegues(db, org: str, client_id: str) -> list[dict]:
    from app.models.fde import ClienteDespliegue as D
    en_mant = _en_mantenimiento(db, org, client_id)
    filas = (db.query(D).filter(D.organization_id == org, D.client_id == client_id, D.is_active.is_(True),
                                D.estado != "retirado").order_by(D.entorno, D.codigo).all())
    salida = []
    for d in filas:
        color = SEMAFORO.get(d.estado, "ambar")
        if color == "verde" and ("*" in en_mant or d.id in en_mant):
            color = "mantenimiento"
        salida.append({"codigo": d.codigo, "nombre": d.nombre, "entorno": d.entorno, "version": d.version,
                       "estado": d.estado, "semaforo": color, "actualizado": comun.iso(d.updated_at or d.created_at)})
    return salida


def semaforo_global(db, org: str, client_id: str) -> Optional[str]:
    colores = [d["semaforo"] for d in despliegues(db, org, client_id)]
    return max(colores, key=lambda c: _ORDEN.get(c, 0)) if colores else None


def _incidencias_q(db, org: str, client_id: str):
    from app.models.service_desk import Ticket, TicketType
    return db.query(Ticket).filter(Ticket.organization_id == org, Ticket.client_id == client_id,
                                   Ticket.ticket_type == TicketType.incident)


def incidencias_en_curso(db, org: str, client_id: str) -> list[dict]:
    from app.models.service_desk import ESTADOS_DE_TICKET_ABIERTOS, Ticket
    filas = (_incidencias_q(db, org, client_id).filter(Ticket.status.in_(ESTADOS_DE_TICKET_ABIERTOS))
             .order_by(Ticket.priority, Ticket.created_at).limit(50).all())
    return [{"numero": t.number, "titulo": t.title, "prioridad": getattr(t.priority, "value", t.priority),
             "estado": getattr(t.status, "value", t.status), "abierta": comun.iso(t.created_at),
             "estimada": comun.iso(t.sla_resolution_due)} for t in filas]


def disponibilidad(db, org: str, client_id: str) -> dict:
    from app.models.service_desk import Ticket, TicketPriority
    dias = max(1, int(comun.ajustes(db, org).PORTAL_DISPONIBILIDAD_DIAS or 30))
    fin = comun.ahora()
    inicio = fin - timedelta(days=dias)
    from sqlalchemy import or_
    filas = (_incidencias_q(db, org, client_id)
             .filter(Ticket.priority == TicketPriority.p1_critical, Ticket.created_at < fin,
                     or_(Ticket.resolved_at.is_(None), Ticket.resolved_at > inicio))
             .with_entities(Ticket.created_at, Ticket.resolved_at).all())
    tramos = sorted((max(_aware(a), inicio), min(_aware(b) or fin, fin)) for a, b in filas if a is not None)
    caido, actual = timedelta(0), None
    for a, b in tramos:
        if b <= a:
            continue
        if actual is None or a > actual[1]:
            if actual:
                caido += actual[1] - actual[0]
            actual = [a, b]
        else:
            actual[1] = max(actual[1], b)
    if actual:
        caido += actual[1] - actual[0]
    total = (fin - inicio).total_seconds()
    return {"dias": dias, "pct": round(max(0.0, 1 - caido.total_seconds() / total) * 100, 3),
            "incidencias_criticas": len(tramos), "minutos_sin_servicio": round(caido.total_seconds() / 60)}


def pagina(db, cliente) -> dict:
    org = cliente.organization_id
    client_id = comun.cliente_de(db, cliente)
    desp = despliegues(db, org, client_id)
    return {
        "semaforo": max((d["semaforo"] for d in desp), key=lambda c: _ORDEN.get(c, 0)) if desp else None,
        "despliegues": desp, "disponibilidad": disponibilidad(db, org, client_id),
        "incidencias": incidencias_en_curso(db, org, client_id), "mantenimientos": mantenimientos(db, org, client_id),
    }
