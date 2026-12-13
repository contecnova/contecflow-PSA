"""Agenda de campo: estancias en cliente (PENDIENTE 75, docs/FDE.md §1.8).

- Una estancia es de una persona en un cliente, de `desde` a `hasta`, in situ o en remoto, con ubicación y notas.
  Una persona no tiene dos estancias que se solapen.
- **Gastos**: los de la persona con `expenses.trip` = código de la estancia, o en esas fechas en proyectos del cliente
  (la hoja de gastos de siempre; no hay tabla de enlace). **Ausencias**: las suyas aprobadas que pisan la estancia.
- **Calendario**: el calendario de siempre (`/calendar`) las pinta (`GET /fde/estancias?desde&hasta`).
- Quién ve qué: con `fde.gestionar`, todas; con `fde.trabajo`, las propias y las de las cuentas que lleva (su equipo).
  La ubicación de una persona es dato personal: entra en su copia RGPD (copia genérica por `user_id`) y su borrado
  respeta el bloqueo legal (`app/db/bloqueo_legal.py`, tipo `estancias_en_cliente`).
"""
from __future__ import annotations

from datetime import date
from typing import Optional

from sqlalchemy import and_, or_

from app.core.codigos_de_error import error
from app.models.fde import MODALIDADES
from app.services.audit import audit_log
from app.services.fde import comun


def _ver(e, usuarios: dict, clientes: dict) -> dict:
    return {"codigo": e.codigo, "user_id": e.user_id, "usuario": usuarios.get(e.user_id), "client_id": e.client_id,
            "cliente": clientes.get(e.client_id), "desde": comun.iso(e.desde), "hasta": comun.iso(e.hasta),
            "modalidad": e.modalidad, "ubicacion": e.ubicacion, "notas": e.notas}


def listar(db, user, desde: Optional[date] = None, hasta: Optional[date] = None, client_id: Optional[str] = None,
           user_id: Optional[str] = None) -> list[dict]:
    from app.models.fde import EstanciaEnCliente as E
    org = user.organization_id
    q = db.query(E).filter(E.organization_id == org)
    if not comun.puede_gestionar(db, user):
        mias = comun.clientes_de(db, user)
        q = q.filter(or_(E.user_id == user.id, E.client_id.in_(mias or {""})))
    if desde:
        q = q.filter(E.hasta >= desde)
    if hasta:
        q = q.filter(E.desde <= hasta)
    if client_id:
        q = q.filter(E.client_id == client_id)
    if user_id:
        q = q.filter(E.user_id == user_id)
    filas = q.order_by(E.desde, E.codigo).limit(2000).all()
    usuarios = comun.nombres_de_usuarios(db, org, (e.user_id for e in filas))
    clientes = comun.nombres_de_clientes(db, org, (e.client_id for e in filas))
    return [_ver(e, usuarios, clientes) for e in filas]


def _estancia(db, org: str, codigo: str):
    from app.models.fde import EstanciaEnCliente as E
    e = db.query(E).filter(E.organization_id == org, E.codigo == comun.codigo_dado(codigo)).first()
    if e is None:
        raise error(404, "no_encontrado", que="estancia")
    return e


def _puede_editar(db, user, e) -> None:
    if e.user_id != user.id and not comun.puede_gestionar(db, user):
        raise error(403, "sin_permiso")


def ficha(db, user, codigo: str) -> dict:
    from app.models.expenses import Expense
    from app.models.project import Project
    from app.models.resources import Absence
    org = user.organization_id
    e = _estancia(db, org, codigo)
    visibles = comun.clientes_visibles(db, user)
    if e.user_id != user.id and visibles is not None and e.client_id not in visibles:
        raise error(403, "fde_sin_acceso_cuenta", cliente=comun.nombres_de_clientes(db, org, [e.client_id]).get(e.client_id))
    proyectos = [i for (i,) in db.query(Project.id).filter(Project.organization_id == org,
                                                            Project.client_id == e.client_id)]
    gastos = db.query(Expense).filter(
        Expense.organization_id == org, Expense.user_id == e.user_id,
        or_(Expense.trip == e.codigo,
            and_(Expense.expense_date >= e.desde, Expense.expense_date <= e.hasta,
                 Expense.project_id.in_(proyectos or [""])))).order_by(Expense.expense_date).all()
    ausencias = db.query(Absence).filter(Absence.organization_id == org, Absence.user_id == e.user_id,
                                         Absence.is_active.is_(True),
                                         Absence.start_date <= e.hasta, Absence.end_date >= e.desde).all()
    datos = _ver(e, comun.nombres_de_usuarios(db, org, [e.user_id]), comun.nombres_de_clientes(db, org, [e.client_id]))
    datos["gastos"] = [{"codigo": g.code, "fecha": comun.iso(g.expense_date), "descripcion": g.description,
                        "importe": g.amount, "moneda": g.currency, "estado": getattr(g.status, "value", g.status),
                        "por_viaje": g.trip == e.codigo} for g in gastos]
    datos["total_gastos"] = round(sum(float(g.amount or 0) for g in gastos), 2)
    datos["ausencias"] = [{"desde": comun.iso(a.start_date), "hasta": comun.iso(a.end_date),
                           "estado": getattr(a.status, "value", a.status)} for a in ausencias]
    return datos


def _sin_solape(db, org: str, user_id: str, desde: date, hasta: date, salvo: Optional[str]) -> None:
    from app.models.fde import EstanciaEnCliente as E
    q = db.query(E).filter(E.organization_id == org, E.user_id == user_id, E.desde <= hasta, E.hasta >= desde)
    if salvo:
        q = q.filter(E.id != salvo)
    otra = q.first()
    if otra is not None:
        raise error(409, "fde_estancia_solapada", estancia=otra.codigo)


def guardar(db, user, datos: dict, codigo: Optional[str] = None) -> dict:
    from app.models.fde import EstanciaEnCliente as E
    from app.models.user import User
    org = user.organization_id
    e = _estancia(db, org, codigo) if codigo else None
    if e is not None:
        _puede_editar(db, user, e)
    persona = (e.user_id if e else None) or datos.get("user_id") or user.id
    if persona != user.id and not comun.puede_gestionar(db, user):
        raise error(403, "sin_permiso")
    if not db.query(User.id).filter(User.organization_id == org, User.id == persona).first():
        raise error(404, "no_encontrado", que="usuario")
    client_id = datos.get("client_id") or (e.client_id if e else None)
    c = comun.exigir_cuenta(db, user, client_id)
    desde = comun.fecha(datos.get("desde"), "desde") or (e.desde if e else None)
    hasta = comun.fecha(datos.get("hasta"), "hasta") or (e.hasta if e else None) or desde
    if desde is None:
        raise error(422, "campo_obligatorio", campo="desde")
    if hasta < desde:
        raise error(422, "fde_fechas_no_validas")
    _sin_solape(db, org, persona, desde, hasta, e.id if e else None)
    antes = None if e is None else {"client_id": e.client_id, "desde": comun.iso(e.desde), "hasta": comun.iso(e.hasta),
                                    "modalidad": e.modalidad, "ubicacion": e.ubicacion}
    if e is None:
        e = E(organization_id=org, codigo=comun.codigo_nuevo(db, "fde_estancia", org), user_id=persona)
        db.add(e)
    e.client_id, e.desde, e.hasta = c.id, desde, hasta
    e.modalidad = comun.opcion("modalidad", datos.get("modalidad", e.modalidad), MODALIDADES, "in_situ")
    if "ubicacion" in datos:
        e.ubicacion = comun.texto(datos.get("ubicacion"), 255)
    if "notas" in datos:
        e.notas = comun.texto(datos.get("notas"), 4000)
    db.flush()
    audit_log(db, user, "UPDATE" if antes else "CREATE", "estancias_en_cliente", e.id, f"{e.codigo} · {c.name}",
              old_values=antes, new_values={"client_id": e.client_id, "desde": comun.iso(e.desde),
                                            "hasta": comun.iso(e.hasta), "modalidad": e.modalidad,
                                            "ubicacion": e.ubicacion}, organization_id=org)
    db.commit()
    return ficha(db, user, e.codigo)


def borrar(db, user, codigo: str) -> None:
    org = user.organization_id
    e = _estancia(db, org, codigo)
    _puede_editar(db, user, e)
    audit_log(db, user, "DELETE", "estancias_en_cliente", e.id, e.codigo,
              old_values={"user_id": e.user_id, "client_id": e.client_id, "desde": comun.iso(e.desde),
                          "hasta": comun.iso(e.hasta)}, organization_id=org)
    db.delete(e)          # el bloqueo legal lo para en `before_flush` si la estancia está retenida
    db.commit()
