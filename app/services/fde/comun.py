"""Piezas comunes de contecflow para FDE (PENDIENTE 75, docs/FDE.md): acceso a la cuenta, códigos y nombres.

Acceso: quien tiene `fde.gestionar` ve y trabaja todas las cuentas de su empresa; quien solo tiene `fde.trabajo`,
las de sus asignaciones vigentes (`fde_asignaciones` con `desde <= hoy` y `hasta` nulo o futuro). Fuera de ellas,
403 `fde_sin_acceso_cuenta`. Todo va además acotado a la empresa por la sesión (`TenantSession`) y por
`organization_id` en cada consulta.
"""
from __future__ import annotations

import re
from datetime import date
from typing import Iterable, Optional

from sqlalchemy import or_

from app.core import timeutil
from app.core.codigos_de_error import error

_CODIGO = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,29}")

#: (entidad de numeración, prefijo) de cada ficha con código.
PREFIJOS = {
    "fde_despliegue": "DSP-", "fde_valor": "VAL-", "fde_necesidad": "NEC-", "fde_activo": "ACT-",
    "fde_incorporacion": "FUE-", "fde_estancia": "EST-",
}


def hoy() -> date:
    return timeutil.today()


def puede_gestionar(db, user) -> bool:
    from app.core.capacidades import tiene
    return tiene(db, user, "fde.gestionar")


def opcion(campo: str, valor, validos: Iterable[str], por_defecto: Optional[str] = None) -> str:
    """El valor si está en `validos` (o el de por defecto si llega vacío); 422 `fde_valor_no_permitido` si no."""
    validos = tuple(validos)
    if valor in (None, "") and por_defecto is not None:
        return por_defecto
    if valor not in validos:
        raise error(422, "fde_valor_no_permitido", campo=campo, valor=str(valor), validos=", ".join(validos))
    return valor


def texto(valor, maximo: int) -> Optional[str]:
    valor = (valor or "").strip() if isinstance(valor, str) else valor
    return (valor[:maximo] if isinstance(valor, str) else valor) or None


def codigo_dado(codigo: str) -> str:
    codigo = (codigo or "").strip()
    if not _CODIGO.fullmatch(codigo):
        raise error(422, "fde_codigo_no_valido", codigo=codigo)
    return codigo


def codigo_nuevo(db, entidad: str, org: str) -> str:
    """PREFIJO-0001 por empresa con la numeración común (`app/services/numbering.py`, docs/NUMERACION.md)."""
    from app.services.numbering import siguiente_codigo
    return siguiente_codigo(db, entidad, prefijo=PREFIJOS[entidad], relleno=4, org_id=org)


def asignaciones_vigentes(db, org: str, *, user_id: Optional[str] = None, client_id: Optional[str] = None,
                          fecha: Optional[date] = None):
    from app.models.fde import AsignacionFde as A
    fecha = fecha or hoy()
    q = db.query(A).filter(A.organization_id == org, A.desde <= fecha, or_(A.hasta.is_(None), A.hasta >= fecha))
    if user_id:
        q = q.filter(A.user_id == user_id)
    if client_id:
        q = q.filter(A.client_id == client_id)
    return q


def clientes_de(db, user) -> set[str]:
    """Clientes con asignación vigente de `user`."""
    return {a.client_id for a in asignaciones_vigentes(db, user.organization_id, user_id=user.id)}


def cliente(db, org: str, client_id: str):
    from app.models.clients import Client
    c = db.query(Client).filter(Client.organization_id == org, Client.id == client_id).first()
    if c is None:
        raise error(404, "no_encontrado", que="cliente")
    return c


def exigir_cuenta(db, user, client_id: str):
    """El cliente si `user` puede trabajar su cuenta (gestión o asignación vigente); 403 si no."""
    c = cliente(db, user.organization_id, client_id)
    if not puede_gestionar(db, user) and client_id not in clientes_de(db, user):
        raise error(403, "fde_sin_acceso_cuenta", cliente=c.name)
    return c


def clientes_visibles(db, user) -> Optional[set[str]]:
    """None = todas (gestión); si no, las asignadas."""
    return None if puede_gestionar(db, user) else clientes_de(db, user)


def nombres_de_usuarios(db, org: str, ids: Iterable[Optional[str]]) -> dict:
    from app.models.user import User
    ids = {i for i in ids if i}
    if not ids:
        return {}
    return dict(db.query(User.id, User.full_name).filter(User.organization_id == org, User.id.in_(ids)).all())


def nombres_de_clientes(db, org: str, ids: Iterable[Optional[str]]) -> dict:
    from app.models.clients import Client
    ids = {i for i in ids if i}
    if not ids:
        return {}
    return dict(db.query(Client.id, Client.name).filter(Client.organization_id == org, Client.id.in_(ids)).all())


def contacto_del_cliente(db, org: str, client_id: str, contacto_id: Optional[str]):
    """El contacto (o None) si es del cliente; 404 si no lo es. El responsable del cliente es SIEMPRE un contacto
    del cliente (`client_contacts`: su retención, bloqueo legal y copia RGPD ya existen)."""
    if not contacto_id:
        return None
    from app.models.clients import ClientContact
    c = db.query(ClientContact).filter(ClientContact.organization_id == org, ClientContact.client_id == client_id,
                                       ClientContact.id == contacto_id).first()
    if c is None:
        raise error(404, "no_encontrado", que="contacto")
    return c


def nombres_de_contactos(db, org: str, ids: Iterable[Optional[str]]) -> dict:
    from app.models.clients import ClientContact
    ids = {i for i in ids if i}
    if not ids:
        return {}
    return dict(db.query(ClientContact.id, ClientContact.full_name)
                .filter(ClientContact.organization_id == org, ClientContact.id.in_(ids)).all())


def proyectos_del_cliente(db, org: str, client_id: str, activos: bool = True) -> list:
    return proyectos_de_clientes(db, org, [client_id], activos)[client_id]


def es_proyecto_activo(p) -> bool:
    from app.models.project import ProjectStatus
    return bool(p.is_active) and p.status != ProjectStatus.cancelled


def proyectos_de_clientes(db, org: str, client_ids: Iterable[str], activos: bool = True) -> dict:
    """{client_id: [proyectos por código]} de varios clientes en UNA consulta (13-12-2026, N+1 de `/fde/cuentas`)."""
    from app.models.project import Project, ProjectStatus
    ids = list(dict.fromkeys(client_ids))
    salida: dict = {c: [] for c in ids}
    if not ids:
        return salida
    q = db.query(Project).filter(Project.organization_id == org, Project.client_id.in_(ids))
    if activos:
        q = q.filter(Project.is_active.is_(True), Project.status != ProjectStatus.cancelled)
    for p in q.order_by(Project.code).all():
        salida[p.client_id].append(p)
    return salida


def iso(valor) -> Optional[str]:
    return valor.isoformat() if valor is not None else None


def fecha(valor, campo: str) -> Optional[date]:
    if valor in (None, ""):
        return None
    if isinstance(valor, date):
        return valor
    try:
        return date.fromisoformat(str(valor)[:10])
    except ValueError:
        raise error(422, "fde_valor_no_permitido", campo=campo, valor=str(valor), validos="AAAA-MM-DD")
