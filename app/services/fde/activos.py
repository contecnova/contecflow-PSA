"""Catálogo de piezas reutilizables y sus usos por cliente (PENDIENTE 75, docs/FDE.md §1.6).

Cualquiera con `fde.trabajo` propone un activo (en `borrador`) y anota dónde lo usa (en las cuentas que lleva); solo
`fde.gestionar` lo valida o lo deja obsoleto. Búsqueda por código, nombre, descripción y tipo (`q`); el buscador
global y Nexus lo encuentran por su ficha (`__ficha__ = fde_activo`). Todo cambio en la cadena de auditoría.
"""
from __future__ import annotations

from typing import Optional

from sqlalchemy import func, or_

from app.core.codigos_de_error import error
from app.models.fde import ESTADOS_DE_ACTIVO, TIPOS_DE_ACTIVO
from app.services.audit import audit_log
from app.services.fde import comun


def _usos(db, org: str, ids: list[str]) -> dict:
    from app.models.fde import ActivoUso as U, ClienteDespliegue as D
    salida: dict[str, list] = {i: [] for i in ids}
    if not ids:
        return salida
    # Dos consultas y no un `outerjoin`: el filtro de empresa de la sesión sobre `D` vaciaría los usos sin despliegue.
    filas = db.query(U).filter(U.organization_id == org, U.activo_id.in_(ids)).all()
    con_despliegue = {u.despliegue_id for u in filas if u.despliegue_id}
    codigos = dict(db.query(D.id, D.codigo).filter(D.organization_id == org, D.id.in_(con_despliegue)).all()
                   ) if con_despliegue else {}
    clientes = comun.nombres_de_clientes(db, org, (u.client_id for u in filas))
    for u in filas:
        salida[u.activo_id].append({"id": u.id, "client_id": u.client_id, "cliente": clientes.get(u.client_id),
                                    "despliegue": codigos.get(u.despliegue_id), "version_usada": u.version_usada,
                                    "desde": comun.iso(u.desde)})
    return salida


def _ver(a, usos: list, autores: dict) -> dict:
    return {"codigo": a.codigo, "nombre": a.nombre, "tipo": a.tipo, "descripcion": a.descripcion,
            "repositorio": a.repositorio, "version": a.version, "autor": autores.get(a.autor_user_id),
            "estado": a.estado, "usos": usos, "clientes": len({u["client_id"] for u in usos}),
            "actualizado": comun.iso(a.updated_at or a.created_at)}


def listar(db, user, q: Optional[str] = None, tipo: Optional[str] = None, estado: Optional[str] = None) -> list[dict]:
    from app.models.fde import ActivoReutilizable as A
    org = user.organization_id
    consulta = db.query(A).filter(A.organization_id == org)
    if tipo:
        consulta = consulta.filter(A.tipo == comun.opcion("tipo", tipo, TIPOS_DE_ACTIVO))
    if estado:
        consulta = consulta.filter(A.estado == comun.opcion("estado", estado, ESTADOS_DE_ACTIVO))
    if q:
        patron = f"%{q.strip().lower()[:100]}%"
        consulta = consulta.filter(or_(func.lower(A.codigo).like(patron), func.lower(A.nombre).like(patron),
                                       func.lower(func.coalesce(A.descripcion, "")).like(patron)))
    filas = consulta.order_by(A.codigo).limit(500).all()
    usos = _usos(db, org, [a.id for a in filas])
    autores = comun.nombres_de_usuarios(db, org, (a.autor_user_id for a in filas))
    return [_ver(a, usos[a.id], autores) for a in filas]


def _activo(db, org: str, codigo: str):
    from app.models.fde import ActivoReutilizable as A
    a = db.query(A).filter(A.organization_id == org, A.codigo == comun.codigo_dado(codigo)).first()
    if a is None:
        raise error(404, "no_encontrado", que="activo")
    return a


def _vista(db, org: str, a) -> dict:
    return _ver(a, _usos(db, org, [a.id])[a.id], comun.nombres_de_usuarios(db, org, [a.autor_user_id]))


def guardar(db, user, datos: dict, codigo: Optional[str] = None) -> dict:
    from app.models.fde import ActivoReutilizable as A
    org = user.organization_id
    a = _activo(db, org, codigo) if codigo else None
    gestion = comun.puede_gestionar(db, user)
    if a is not None and not gestion and a.autor_user_id != user.id:
        raise error(403, "sin_permiso")
    antes = None if a is None else {k: getattr(a, k) for k in ("nombre", "tipo", "version", "estado", "repositorio")}
    if a is None:
        a = A(organization_id=org, codigo=comun.codigo_nuevo(db, "fde_activo", org), autor_user_id=user.id,
              estado="borrador")
        db.add(a)
    nombre = comun.texto(datos.get("nombre", a.nombre), 255)
    if not nombre:
        raise error(422, "campo_obligatorio", campo="nombre")
    a.nombre = nombre
    a.tipo = comun.opcion("tipo", datos.get("tipo", a.tipo), TIPOS_DE_ACTIVO, "otro")
    for campo, maximo in (("descripcion", 10000), ("repositorio", 500), ("version", 60)):
        if campo in datos:
            setattr(a, campo, comun.texto(datos.get(campo), maximo))
    if "estado" in datos and datos["estado"] != a.estado:
        nuevo = comun.opcion("estado", datos["estado"], ESTADOS_DE_ACTIVO)
        if nuevo != "borrador" and not gestion:
            raise error(403, "sin_permiso")                   # validar u obsoleto: gestión
        a.estado = nuevo
    db.flush()
    audit_log(db, user, "UPDATE" if antes else "CREATE", "activos_reutilizables", a.id, f"{a.codigo} · {a.nombre}",
              old_values=antes, new_values={k: getattr(a, k) for k in ("nombre", "tipo", "version", "estado",
                                                                      "repositorio")}, organization_id=org)
    db.commit()
    return _vista(db, org, a)


def anotar_uso(db, user, codigo: str, datos: dict) -> dict:
    from app.models.fde import ActivoUso as U, ClienteDespliegue as D
    org = user.organization_id
    a = _activo(db, org, codigo)
    c = comun.exigir_cuenta(db, user, datos.get("client_id"))
    despliegue_id = None
    if datos.get("despliegue"):
        d = db.query(D).filter(D.organization_id == org, D.codigo == datos["despliegue"], D.client_id == c.id).first()
        if d is None:
            raise error(404, "no_encontrado", que="despliegue")
        despliegue_id = d.id
    u = db.query(U).filter(U.activo_id == a.id, U.client_id == c.id,
                           U.despliegue_id.is_(None) if despliegue_id is None else U.despliegue_id == despliegue_id
                           ).first()
    if u is None:
        u = U(organization_id=org, activo_id=a.id, client_id=c.id, despliegue_id=despliegue_id)
        db.add(u)
    u.version_usada = comun.texto(datos.get("version_usada"), 60) or a.version
    u.desde = comun.fecha(datos.get("desde"), "desde") or u.desde or comun.hoy()
    db.flush()
    audit_log(db, user, "CREATE", "activo_usos", u.id, f"{a.codigo} · {c.name}",
              new_values={"activo": a.codigo, "cliente": c.name, "despliegue": datos.get("despliegue"),
                          "version": u.version_usada}, organization_id=org)
    db.commit()
    return _vista(db, org, a)


def quitar_uso(db, user, codigo: str, uso_id: str) -> dict:
    from app.models.fde import ActivoUso as U
    org = user.organization_id
    a = _activo(db, org, codigo)
    u = db.query(U).filter(U.organization_id == org, U.activo_id == a.id, U.id == uso_id).first()
    if u is None:
        raise error(404, "no_encontrado", que="activo")
    comun.exigir_cuenta(db, user, u.client_id)
    audit_log(db, user, "DELETE", "activo_usos", u.id, a.codigo,
              old_values={"activo": a.codigo, "client_id": u.client_id, "version": u.version_usada},
              organization_id=org)
    db.delete(u)
    db.commit()
    return _vista(db, org, a)
