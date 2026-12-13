"""Reuniones en el portal: agenda, reservas y actas (PENDIENTE 76, bloque 5; docs/portal/PORTAL_SERVICIO.md §1.2).

Reutiliza las reuniones de siempre (`ai_meetings`, `ai_meeting_actions`, `app/services/reuniones`): videollamada,
grabación con consentimiento y acta con decisiones y tareas generadas por IA. Aquí solo:

- **Agenda del cliente**: sus reuniones (las de su empresa o sus proyectos) próximas y pasadas, con el resumen, las
  decisiones y las tareas del acta (nunca la transcripción).
- **Reservas**: huecos libres del equipo de su cuenta (FDE asignados y responsables de sus proyectos) en los
  próximos `PORTAL_RESERVAS_DIAS` días laborables, de `PORTAL_RESERVAS_HORA_INICIO` a `..._FIN`, de
  `PORTAL_RESERVAS_MINUTOS`; el cliente pide uno (`solicitada`) y la persona del equipo la confirma (crea la reunión
  en `ai_meetings`, con su enlace y su acta de siempre) o la rechaza.
- **Tareas del acta → peticiones**: el cliente convierte una tarea del acta en una petición (`PET-`,
  `accion_reunion`); en el back el equipo la pasa a tarea con `reuniones.servicio.accion_a_tarea`.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Optional

from app.core.codigos_de_error import error
from app.models.portal_autoservicio import ReservaDelPortal
from app.services.portal_servicio import comun


def _lista(texto) -> list:
    if not texto:
        return []
    try:
        v = json.loads(texto) if isinstance(texto, str) else texto
    except (TypeError, ValueError):
        return []
    return v if isinstance(v, list) else []


def _reuniones_q(db, org: str, client_id: str):
    from sqlalchemy import or_
    from app.models.ai_chat import AIMeeting
    from app.models.project import Project
    proyectos = db.query(Project.id).filter(Project.organization_id == org, Project.client_id == client_id)
    return db.query(AIMeeting).filter(AIMeeting.organization_id == org,
                                      or_(AIMeeting.client_id == client_id, AIMeeting.project_id.in_(proyectos)))


def agenda(db, cliente) -> dict:
    from app.models.ai_chat import AIMeetingAction
    from app.models.portal_autoservicio import PeticionDelPortal
    client_id = comun.cliente_de(db, cliente)
    org = cliente.organization_id
    ahora = comun.ahora()
    reuniones = _reuniones_q(db, org, client_id).order_by(_orden()).limit(200).all()
    acciones: dict[str, list] = {}
    for a in db.query(AIMeetingAction).filter(AIMeetingAction.organization_id == org,
                                              AIMeetingAction.meeting_id.in_([r.id for r in reuniones] or [""])):
        acciones.setdefault(a.meeting_id, []).append(a)
    convertidas = {(p.datos or {}).get("accion") for p in db.query(PeticionDelPortal).filter(
        PeticionDelPortal.organization_id == org, PeticionDelPortal.client_id == client_id,
        PeticionDelPortal.tipo == "accion_reunion")}
    proximas, pasadas = [], []
    for r in reuniones:
        fecha = _aware(r.meeting_date)
        d = {"clave": r.id, "titulo": r.title, "fecha": comun.iso(r.meeting_date), "fin": comun.iso(r.ends_at),
             "plataforma": r.platform, "enlace": r.join_url if fecha and fecha >= ahora else None,
             "resumen": r.summary if r.status in ("done", "completada", "procesada") or r.summary else None,
             "decisiones": [str(x.get("text") if isinstance(x, dict) else x) for x in _lista(r.decisions)][:30],
             "tareas": [{"clave": a.id, "texto": a.description, "responsable": a.assignee_name,
                         "fecha": comun.iso(a.due_date) or a.due_date_text,
                         "hecha": bool(a.task_id or a.is_created), "pedida": a.id in convertidas}
                        for a in acciones.get(r.id, [])][:50],
             "con_acta": bool(r.minutes_document_id)}
        (proximas if fecha and fecha >= ahora else pasadas).append(d)
    proximas.reverse()
    return {"proximas": proximas, "pasadas": pasadas, "reservas": mis_reservas(db, cliente)}


def _orden():
    from app.models.ai_chat import AIMeeting
    return AIMeeting.meeting_date.desc()


def _aware(v: Optional[datetime]) -> Optional[datetime]:
    if v is None:
        return None
    return v if v.tzinfo else v.replace(tzinfo=timezone.utc)


# ── Reservas ───────────────────────────────────────────────────────────────────────────────────────────────────────

def equipo_de(db, org: str, client_id: str) -> list:
    """Personas del equipo de la cuenta: FDE asignados vigentes y responsables de sus proyectos."""
    from app.models.fde import AsignacionFde
    from app.models.project import Project
    from app.models.user import User
    hoy = comun.hoy()
    ids = {u for (u,) in db.query(AsignacionFde.user_id).filter(
        AsignacionFde.organization_id == org, AsignacionFde.client_id == client_id, AsignacionFde.desde <= hoy,
        (AsignacionFde.hasta.is_(None)) | (AsignacionFde.hasta >= hoy))}
    ids |= {u for (u,) in db.query(Project.pm_id).filter(Project.organization_id == org,
                                                         Project.client_id == client_id, Project.pm_id.isnot(None))}
    if not ids:
        return []
    return db.query(User).filter(User.id.in_(ids), User.is_active.is_(True)).order_by(User.full_name).limit(10).all()


def huecos(db, cliente) -> list[dict]:
    from app.services.formato_regional import zona_horaria
    client_id = comun.cliente_de(db, cliente)
    org = cliente.organization_id
    aj = comun.ajustes(db, org)
    minutos = max(15, int(aj.PORTAL_RESERVAS_MINUTOS or 30))
    inicio_h, fin_h = int(aj.PORTAL_RESERVAS_HORA_INICIO or 9), int(aj.PORTAL_RESERVAS_HORA_FIN or 17)
    dias = max(1, int(aj.PORTAL_RESERVAS_DIAS or 14))
    zona = zona_horaria(db, org)
    ahora = comun.ahora()
    personas = equipo_de(db, org, client_id)
    ocupados = _ocupados(db, org, [p.id for p in personas], ahora, ahora + timedelta(days=dias * 2))
    salida = []
    for p in personas:
        libres: list[str] = []
        dia = ahora.astimezone(zona).date()
        laborables = 0
        while laborables < dias and len(libres) < 60:
            dia += timedelta(days=1)
            if dia.weekday() >= 5:
                continue
            laborables += 1
            t = datetime(dia.year, dia.month, dia.day, inicio_h, 0, tzinfo=zona)
            while t + timedelta(minutes=minutos) <= datetime(dia.year, dia.month, dia.day, fin_h, 0, tzinfo=zona):
                fin = t + timedelta(minutes=minutos)
                if not any(a < fin and t < b for a, b in ocupados.get(p.id, [])):
                    libres.append(t.astimezone(timezone.utc).isoformat())
                t = fin
        salida.append({"clave": p.id, "nombre": p.full_name, "cargo": getattr(p, "job_title", None),
                       "huecos": libres[:60], "minutos": minutos})
    return salida


def _ocupados(db, org: str, personas: list[str], desde: datetime, hasta: datetime) -> dict:
    from app.models.ai_chat import AIMeeting
    salida: dict[str, list] = {}
    for r in db.query(ReservaDelPortal).filter(ReservaDelPortal.organization_id == org,
                                               ReservaDelPortal.con_user_id.in_(personas or [""]),
                                               ReservaDelPortal.estado.in_(("solicitada", "confirmada")),
                                               ReservaDelPortal.fin >= desde, ReservaDelPortal.inicio <= hasta):
        salida.setdefault(r.con_user_id, []).append((_aware(r.inicio), _aware(r.fin)))
    for m in db.query(AIMeeting).filter(AIMeeting.organization_id == org, AIMeeting.created_by.in_(personas or [""]),
                                        AIMeeting.meeting_date >= desde, AIMeeting.meeting_date <= hasta):
        ini = _aware(m.meeting_date)
        fin = _aware(m.ends_at) or ini + timedelta(minutes=int(m.duration_min or 60))
        salida.setdefault(m.created_by, []).append((ini, fin))
    return salida


def reservar(db, cliente, con: str, inicio: datetime, motivo: str) -> dict:
    client_id = comun.cliente_de(db, cliente)
    org = cliente.organization_id
    inicio = _aware(inicio)
    libres = {h["clave"]: set(h["huecos"]) for h in huecos(db, cliente)}
    if con not in libres:
        raise error(404, "no_encontrado", que="usuario")
    if inicio.astimezone(timezone.utc).isoformat() not in libres[con]:
        raise error(409, "portal_reserva_ocupada")
    minutos = max(15, int(comun.ajustes(db, org).PORTAL_RESERVAS_MINUTOS or 30))
    r = ReservaDelPortal(organization_id=org, client_id=client_id, client_user_id=cliente.id, con_user_id=con,
                         motivo=motivo[:300], inicio=inicio, fin=inicio + timedelta(minutes=minutos),
                         estado="solicitada")
    db.add(r)
    db.flush()
    comun.auditar_cliente(db, cliente, "book", "portal_reserva", r.id, r.motivo, {"inicio": r.inicio.isoformat()})
    from app.services.notifications import notify_user
    from app.services.textos_de_salida import texto
    datos = {"cliente": (comun.ref_cliente(db, org, client_id) or {}).get("nombre") or "", "motivo": r.motivo,
             "cuando": r.inicio.isoformat()[:16].replace("T", " ")}
    notify_user(db, con, "system", texto("ps.aviso.reserva_nueva", None, **datos), None,
                action_url="/portal-autoservicio?pestana=agenda",
                aviso={"titulo": "ps.aviso.reserva_nueva", "cuerpo": None, "params": datos})
    db.commit()
    return _reserva(r, {})


def _reserva(r: ReservaDelPortal, nombres: dict) -> dict:
    return {"clave": r.id, "motivo": r.motivo, "inicio": comun.iso(r.inicio), "fin": comun.iso(r.fin),
            "estado": r.estado, "con": nombres.get(r.con_user_id), "nota": r.nota, "con_reunion": bool(r.reunion_id)}


def mis_reservas(db, cliente) -> list[dict]:
    from app.models.user import User
    filas = db.query(ReservaDelPortal).filter(ReservaDelPortal.organization_id == cliente.organization_id,
                                              ReservaDelPortal.client_user_id == cliente.id).order_by(
        ReservaDelPortal.inicio.desc()).limit(100).all()
    nombres = {u.id: u.full_name for u in db.query(User).filter(User.id.in_({r.con_user_id for r in filas} or {""}))}
    return [_reserva(r, nombres) for r in filas]


def cancelar_reserva(db, cliente, clave: str) -> dict:
    r = db.query(ReservaDelPortal).filter(ReservaDelPortal.organization_id == cliente.organization_id,
                                          ReservaDelPortal.client_user_id == cliente.id,
                                          ReservaDelPortal.id == clave).first()
    if r is None:
        raise error(404, "no_encontrado", que="reunion")
    if r.estado not in ("solicitada", "confirmada"):
        raise error(409, "estado_no_valido_valor", estado=r.estado)
    r.estado = "cancelada"
    comun.auditar_cliente(db, cliente, "cancel", "portal_reserva", r.id, r.motivo)
    db.commit()
    return _reserva(r, {})


def reservas_del_equipo(db, user, todas: bool = False) -> list[dict]:
    from app.models.client_portal import ClientUser
    from app.models.user import User
    q = db.query(ReservaDelPortal).filter(ReservaDelPortal.organization_id == user.organization_id)
    if not todas:
        q = q.filter(ReservaDelPortal.con_user_id == user.id)
    filas = q.order_by(ReservaDelPortal.inicio.desc()).limit(300).all()
    refs = comun.refs_clientes(db, user.organization_id, {r.client_id for r in filas})
    personas = {u.id: comun.ref_persona_portal(u) for u in db.query(ClientUser).filter(
        ClientUser.id.in_({r.client_user_id for r in filas} or {""}))}
    nombres = {u.id: u.full_name for u in db.query(User).filter(User.id.in_({r.con_user_id for r in filas} or {""}))}
    return [{**_reserva(r, nombres), "cliente": refs.get(r.client_id), "solicitante": personas.get(r.client_user_id),
             "mia": r.con_user_id == user.id} for r in filas]


def decidir_reserva(db, user, clave: str, confirmar: bool, nota: Optional[str]) -> dict:
    """La persona del equipo confirma (crea la reunión de siempre) o rechaza la cita pedida."""
    from app.models.ai_chat import AIMeeting
    from app.models.client_portal import ClientUser
    r = db.query(ReservaDelPortal).filter(ReservaDelPortal.organization_id == user.organization_id,
                                          ReservaDelPortal.id == clave).first()
    if r is None:
        raise error(404, "no_encontrado", que="reunion")
    if r.estado != "solicitada":
        raise error(409, "estado_no_valido_valor", estado=r.estado)
    if r.con_user_id != user.id:
        raise error(403, "portal_sin_permiso", permiso="agenda")
    r.nota = (nota or None) and nota[:500]
    if confirmar:
        m = AIMeeting(organization_id=user.organization_id, title=r.motivo[:255], meeting_date=r.inicio,
                      ends_at=r.fin, duration_min=int((r.fin - r.inicio).total_seconds() // 60),
                      client_id=r.client_id, status="programada", created_by=user.id, origin="portal")
        db.add(m)
        db.flush()
        r.reunion_id, r.estado = m.id, "confirmada"
    else:
        r.estado = "cancelada"
    comun.auditar(db, user, "confirm" if confirmar else "reject", "portal_reserva", r.id, r.motivo,
                  {"estado": r.estado})
    cu = db.query(ClientUser).filter(ClientUser.id == r.client_user_id).first()
    if cu is not None:
        comun.avisar_usuario(db, user.organization_id, cu,
                             "ps.aviso.reserva_confirmada" if confirmar else "ps.aviso.reserva_cancelada",
                             "reuniones", motivo=r.motivo, cuando=r.inicio.isoformat()[:16].replace("T", " "))
    db.commit()
    return _reserva(r, {user.id: user.full_name})


def accion_a_peticion(db, cliente, reunion: str, accion: str) -> dict:
    """La tarea de un acta pasa a ser una petición del cliente (`accion_reunion`)."""
    from app.models.ai_chat import AIMeetingAction
    from app.services.portal_servicio import peticiones
    client_id = comun.cliente_de(db, cliente)
    r = _reuniones_q(db, cliente.organization_id, client_id).filter_by(id=reunion).first()
    a = db.query(AIMeetingAction).filter(AIMeetingAction.meeting_id == getattr(r, "id", ""),
                                         AIMeetingAction.id == accion).first() if r else None
    if a is None:
        raise error(404, "no_encontrado", que="reunion")
    return peticiones.pedir(db, cliente, "accion_reunion", {"titulo": a.description[:300], "accion": a.id,
                                                            "reunion_titulo": r.title})
