"""A quién llega una alerta del portal (PENDIENTE 76, bloque 6; docs/portal/PORTAL_SERVICIO.md §2.3).

`destino` de la alerta:

- `{"modo": "todos"}`: todos los usuarios activos del portal de todas las empresas cliente;
- `{"modo": "clientes", "clientes": [client_id…]}`: los de esas empresas;
- `{"modo": "afectados", "productos": [sw_product_id…], "despliegues": true}`: las empresas con una instancia de esos
  productos en la CMDB (`sw_instances.client_id`) y, si `despliegues`, las que tienen un despliegue activo del FDE
  (`cliente_despliegues`);
- `{"modo": "rol", "papeles": ["usuario_clave"…], "clientes": [opcional]}`: quien tiene ese papel en su empresa;
- `{"modo": "personas", "personas": [client_user_id…]}`: usuarios concretos.

`resolver` devuelve `{client_user_id: client_id}` (los ids nunca se enseñan: la pantalla pinta «código · nombre»).
"""
from __future__ import annotations

from typing import Optional

from app.core.errores import ErrorDeDominio
from app.services.portal_servicio import comun


def _clientes_con_portal(db, org: str) -> list[str]:
    """Empresas cliente que tienen algún usuario del portal (por su empresa o por sus proyectos)."""
    from app.models.client_portal import ClientUser, client_user_projects
    from app.models.project import Project
    ids = {c for (c,) in db.query(ClientUser.client_org_id).filter(
        ClientUser.organization_id == org, ClientUser.client_org_id.isnot(None),
        ClientUser.is_active.isnot(False), ClientUser.archived_at.is_(None)).distinct()}
    ids |= {c for (c,) in db.query(Project.client_id).join(
        client_user_projects, client_user_projects.c.project_id == Project.id).filter(
        Project.organization_id == org, Project.client_id.isnot(None)).distinct()}
    return sorted(ids)


def clientes_afectados(db, org: str, productos: Optional[list] = None, despliegues: bool = False) -> list[str]:
    ids: set[str] = set()
    if productos:
        from app.models.cmdb_software import SoftwareInstance
        ids |= {c for (c,) in db.query(SoftwareInstance.client_id).filter(
            SoftwareInstance.organization_id == org, SoftwareInstance.product_id.in_(list(productos)),
            SoftwareInstance.client_id.isnot(None), SoftwareInstance.is_active.isnot(False)).distinct()}
    if despliegues:
        from app.models.fde import ClienteDespliegue
        ids |= {c for (c,) in db.query(ClienteDespliegue.client_id).filter(
            ClienteDespliegue.organization_id == org, ClienteDespliegue.is_active.is_(True),
            ClienteDespliegue.estado == "activo").distinct()}
    return sorted(ids)


def _usuarios_de(db, org: str, clientes: list[str]) -> dict[str, str]:
    salida: dict[str, str] = {}
    for client_id in clientes:
        for u in comun.usuarios_del_cliente(db, org, client_id):
            salida.setdefault(u.id, client_id)
    return salida


def resolver(db, org: str, destino: Optional[dict]) -> dict[str, str]:
    d = destino or {}
    modo = d.get("modo") or "todos"
    if modo == "todos":
        return _usuarios_de(db, org, _clientes_con_portal(db, org))
    if modo == "clientes":
        return _usuarios_de(db, org, [c for c in d.get("clientes") or [] if c])
    if modo == "afectados":
        return _usuarios_de(db, org, clientes_afectados(db, org, d.get("productos"), bool(d.get("despliegues"))))
    if modo == "rol":
        from app.models.portal_autoservicio import PapelDelPortal
        q = db.query(PapelDelPortal.client_user_id, PapelDelPortal.client_id).filter(
            PapelDelPortal.organization_id == org, PapelDelPortal.papel.in_(list(d.get("papeles") or [""])))
        if d.get("clientes"):
            q = q.filter(PapelDelPortal.client_id.in_(list(d["clientes"])))
        activos = _usuarios_activos(db, org, [u for u, _c in q.all()])
        return {u: c for u, c in q.all() if u in activos}
    if modo == "personas":
        from app.models.client_portal import ClientUser
        salida = {}
        for cu in db.query(ClientUser).filter(ClientUser.organization_id == org,
                                              ClientUser.id.in_(list(d.get("personas") or [""])),
                                              ClientUser.is_active.isnot(False), ClientUser.archived_at.is_(None)):
            try:
                salida[cu.id] = comun.cliente_de(db, cu)
            except ErrorDeDominio:  # 403 portal_sin_cliente: sin empresa cliente no puede recibirla
                continue
        return salida
    return {}


def _usuarios_activos(db, org: str, ids: list[str]) -> set[str]:
    from app.models.client_portal import ClientUser
    if not ids:
        return set()
    return {i for (i,) in db.query(ClientUser.id).filter(ClientUser.organization_id == org, ClientUser.id.in_(ids),
                                                          ClientUser.is_active.isnot(False),
                                                          ClientUser.archived_at.is_(None))}


def describir(db, org: str, destino: Optional[dict]) -> dict:
    """El destino legible para la pantalla: nombres de clientes, productos, papeles y personas (sin ids)."""
    d = dict(destino or {"modo": "todos"})
    salida = {"modo": d.get("modo") or "todos", "despliegues": bool(d.get("despliegues")),
              "papeles": list(d.get("papeles") or [])}
    refs = comun.refs_clientes(db, org, d.get("clientes") or [])
    salida["clientes"] = [refs[c] for c in d.get("clientes") or [] if c in refs]
    if d.get("productos"):
        from app.models.cmdb_software import SoftwareProduct
        salida["productos"] = [p for (p,) in db.query(SoftwareProduct.name).filter(
            SoftwareProduct.organization_id == org, SoftwareProduct.id.in_(list(d["productos"]))).order_by(
            SoftwareProduct.name)]
    else:
        salida["productos"] = []
    if d.get("personas"):
        from app.models.client_portal import ClientUser
        salida["personas"] = [{"nombre": n, "correo": e} for n, e in db.query(ClientUser.full_name, ClientUser.email)
                              .filter(ClientUser.organization_id == org, ClientUser.id.in_(list(d["personas"])))]
    else:
        salida["personas"] = []
    return salida


def opciones(db, org: str) -> dict:
    """Lo que se puede elegir como destino: clientes, productos de la CMDB, papeles y usuarios del portal.

    El `valor` viaja para guardar la elección; la pantalla solo pinta la etiqueta (código · nombre).
    """
    from app.models.client_portal import ClientUser
    from app.models.clients import Client
    from app.models.cmdb_software import SoftwareProduct
    clientes = [{"valor": c.id, "codigo": c.short_name or "", "nombre": c.name}
                for c in db.query(Client).filter(Client.organization_id == org,
                                                 Client.id.in_(_clientes_con_portal(db, org) or [""]))
                .order_by(Client.name).limit(1000)]
    productos = [{"valor": i, "nombre": n} for i, n in db.query(SoftwareProduct.id, SoftwareProduct.name).filter(
        SoftwareProduct.organization_id == org).order_by(SoftwareProduct.name).limit(1000)]
    personas = [{"valor": u.id, "nombre": u.full_name, "correo": u.email} for u in db.query(ClientUser).filter(
        ClientUser.organization_id == org, ClientUser.is_active.isnot(False), ClientUser.archived_at.is_(None))
        .order_by(ClientUser.full_name).limit(2000)]
    return {"clientes": clientes, "productos": productos, "papeles": comun.papeles_validos(db, org),
            "personas": personas}
