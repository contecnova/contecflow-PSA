"""Del campo al producto (PENDIENTE 75, docs/FDE.md §1.5).

- **Peticiones de campo**: son `FeatureRequest` (las del portal) con `origen = campo`; las crea un FDE en un proyecto
  del cliente que lleva, con la numeración común `FR-` de la empresa. Nada de una tabla aparte.
- **Necesidades**: agrupan peticiones equivalentes de varios clientes (`necesidad_peticiones`, N:M). Su **peso** se
  calcula al leer: nº de clientes distintos × factor de urgencia (su posición en `URGENCIAS`, 1…4) × (1 + ingresos de
  esos clientes en los últimos 12 meses / ingresos de todos los clientes en ese tiempo). Ingresos = facturas emitidas
  (no borrador ni anuladas). Al **aceptarla** se enlaza a una épica (una existente o una nueva en el proyecto de
  producto que se diga).
- **Parches por cliente**: `tasks.solo_para_cliente` y `git_pull_requests.solo_para_cliente` miden la deuda de fork
  por cliente.
Todo cambio en la cadena de auditoría.
"""
from __future__ import annotations

from datetime import timedelta
from typing import Optional

from sqlalchemy import func

from app.core.codigos_de_error import error
from app.models.fde import ESTADOS_DE_NECESIDAD, URGENCIAS
from app.services.audit import audit_log
from app.services.fde import comun


def _ver_peticion(f, proyecto, cliente: Optional[str]) -> dict:
    return {"id": f.id, "codigo": f.code, "titulo": f.title, "estado": getattr(f.status, "value", f.status),
            "prioridad": getattr(f.priority, "value", f.priority), "origen": f.origen,
            "proyecto": proyecto.code if proyecto else None, "proyecto_nombre": proyecto.name if proyecto else None,
            "project_id": f.project_id, "client_id": proyecto.client_id if proyecto else None, "cliente": cliente,
            "descripcion": f.description, "justificacion": f.business_justification, "area": f.affected_area,
            "creada": comun.iso(f.submitted_at)}


def peticiones(db, user, client_id: Optional[str] = None, origen: Optional[str] = None,
               sin_necesidad: bool = False) -> list[dict]:
    from app.models.client_portal import FeatureRequest as F
    from app.models.fde import NecesidadPeticion as NP
    from app.models.project import Project
    org = user.organization_id
    q = db.query(F, Project).join(Project, Project.id == F.project_id).filter(F.organization_id == org)
    if client_id:
        comun.exigir_cuenta(db, user, client_id)
        q = q.filter(Project.client_id == client_id)
    else:
        visibles = comun.clientes_visibles(db, user)
        if visibles is not None:
            q = q.filter(Project.client_id.in_(visibles or {""}))
    if origen:
        q = q.filter(F.origen == comun.opcion("origen", origen, ("portal", "campo")))
    if sin_necesidad:
        agrupadas = db.query(NP.feature_request_id).filter(NP.organization_id == org)
        q = q.filter(F.id.notin_(agrupadas))
    filas = q.order_by(F.submitted_at.desc()).limit(500).all()
    clientes = comun.nombres_de_clientes(db, org, (p.client_id for _f, p in filas))
    return [_ver_peticion(f, p, clientes.get(p.client_id)) for f, p in filas]


def crear_peticion(db, user, datos: dict) -> dict:
    """Petición de campo en un proyecto del cliente (el indicado o el primero activo)."""
    from app.models.client_portal import FeatureRequest as F, FeatureRequestPriority
    from app.models.project import Project
    from app.services.numbering import maximo_numerico, siguiente_codigo
    org = user.organization_id
    c = comun.exigir_cuenta(db, user, datos.get("client_id"))
    proyectos = comun.proyectos_del_cliente(db, org, c.id)
    if datos.get("proyecto"):
        p = next((p for p in proyectos if p.code == datos["proyecto"]), None)
        if p is None:
            raise error(404, "no_encontrado", que="proyecto")
    elif proyectos:
        p = proyectos[0]
    else:
        raise error(422, "fde_cliente_sin_proyecto", cliente=c.name)
    titulo = comun.texto(datos.get("titulo"), 255)
    descripcion = comun.texto(datos.get("descripcion"), 10000)
    if not titulo or not descripcion:
        raise error(422, "campo_obligatorio", campo="titulo" if not titulo else "descripcion")
    prioridad = comun.opcion("prioridad", datos.get("prioridad"), [x.value for x in FeatureRequestPriority], "medium")
    codigo = siguiente_codigo(db, "portal_feature_request", prefijo="FR-", relleno=3, org_id=org,
                              maximo_existente=lambda: maximo_numerico(
                                  x for (x,) in db.query(F.code).join(Project, Project.id == F.project_id)
                                  .filter(Project.organization_id == org)))
    f = F(organization_id=org, code=codigo, project_id=p.id, title=titulo, description=descripcion,
          business_justification=comun.texto(datos.get("justificacion"), 10000),
          affected_area=comun.texto(datos.get("area"), 100), priority=FeatureRequestPriority(prioridad),
          origen="campo")
    db.add(f)
    db.flush()
    audit_log(db, user, "CREATE", "feature_requests", f.id, f"{f.code} · {f.title}",
              new_values={"origen": "campo", "cliente": c.name, "proyecto": p.code, "prioridad": prioridad},
              organization_id=org)
    db.commit()
    return _ver_peticion(f, p, c.name)


# ── Necesidades de producto ──────────────────────────────────────────────────

def ingresos_12m(db, org: str) -> tuple[dict, float]:
    """Facturación emitida de los últimos 12 meses por cliente y total (una consulta para todas las necesidades)."""
    from app.models.billing_reports import Invoice, InvoiceStatus
    desde = comun.hoy() - timedelta(days=365)
    base = db.query(Invoice.client_id, func.coalesce(func.sum(Invoice.total), 0)).filter(
        Invoice.organization_id == org, Invoice.issue_date >= desde,
        Invoice.status.notin_((InvoiceStatus.draft, InvoiceStatus.cancelled)), Invoice.client_id.isnot(None)
    ).group_by(Invoice.client_id).all()
    todos = {c: float(t or 0) for c, t in base}
    return todos, sum(todos.values())


def peso(urgencia: str, clientes: set[str], ingresos: tuple[dict, float], votos: int = 0,
         peso_del_voto: float = 0.0) -> dict:
    """PENDIENTE 76: los votos del portal multiplican por (1 + votos × `PORTAL_VOTOS_PESO`)."""
    por_cliente, total = ingresos
    suma = sum(por_cliente.get(c, 0.0) for c in clientes)
    factor = (URGENCIAS.index(urgencia) + 1) if urgencia in URGENCIAS else 1
    valor = len(clientes) * factor * (1 + (suma / total if total else 0)) * (1 + votos * peso_del_voto)
    return {"valor": round(valor, 2), "clientes": len(clientes), "ingresos_12m": round(suma, 2),
            "factor_urgencia": factor, "votos": votos}


def _peticiones_de(db, org: str, ids: list[str]) -> dict:
    from app.models.client_portal import FeatureRequest as F
    from app.models.fde import NecesidadPeticion as NP
    from app.models.project import Project
    salida: dict[str, list] = {i: [] for i in ids}
    if not ids:
        return salida
    filas = (db.query(NP.necesidad_id, F, Project).join(F, F.id == NP.feature_request_id)
             .join(Project, Project.id == F.project_id)
             .filter(NP.organization_id == org, NP.necesidad_id.in_(ids)).all())
    clientes = comun.nombres_de_clientes(db, org, (p.client_id for _n, _f, p in filas))
    from app.services.portal_valor.votos import contar
    votos = contar(db, org, [f.id for _n, f, _p in filas])
    for nid, f, p in filas:
        salida[nid].append({**_ver_peticion(f, p, clientes.get(p.client_id)), "votos": votos.get(f.id, 0)})
    return salida


def _ver_necesidad(n, pets: list, epicas: dict, ingresos: tuple[dict, float], peso_del_voto: float = 0.0) -> dict:
    clientes = {p["client_id"] for p in pets if p["client_id"]}
    votos = sum(p.get("votos", 0) for p in pets)
    return {"codigo": n.codigo, "titulo": n.titulo, "descripcion": n.descripcion, "estado": n.estado,
            "urgencia": n.urgencia, "epica": epicas.get(n.epic_id), "peticiones": pets,
            "peso": peso(n.urgencia, clientes, ingresos, votos, peso_del_voto), "creada": comun.iso(n.created_at)}


def _peso_del_voto(db, org: str) -> float:
    from app.services.portal_valor.comun import ajustes
    return float(ajustes(db, org).PORTAL_VOTOS_PESO or 0)


def _epicas(db, org: str, ids) -> dict:
    from app.models.epics import Epic
    from app.models.project import Project
    ids = {i for i in ids if i}
    if not ids:
        return {}
    return {e.id: {"id": e.id, "titulo": e.title, "proyecto": p.code, "estado": e.status,
                   "ruta": f"/epics?project={p.id}"}
            for e, p in db.query(Epic, Project).join(Project, Project.id == Epic.project_id)
            .filter(Epic.organization_id == org, Epic.id.in_(ids))}


def necesidades(db, user, estado: Optional[str] = None) -> list[dict]:
    from app.models.fde import NecesidadDeProducto as N
    org = user.organization_id
    q = db.query(N).filter(N.organization_id == org)
    if estado:
        q = q.filter(N.estado == comun.opcion("estado", estado, ESTADOS_DE_NECESIDAD))
    filas = q.order_by(N.codigo).all()
    pets = _peticiones_de(db, org, [n.id for n in filas])
    epicas = _epicas(db, org, (n.epic_id for n in filas))
    ingresos = ingresos_12m(db, org)
    salida = [_ver_necesidad(n, pets[n.id], epicas, ingresos, _peso_del_voto(db, org)) for n in filas]
    return sorted(salida, key=lambda x: -x["peso"]["valor"])


def _necesidad(db, org: str, codigo: str):
    from app.models.fde import NecesidadDeProducto as N
    n = db.query(N).filter(N.organization_id == org, N.codigo == comun.codigo_dado(codigo)).first()
    if n is None:
        raise error(404, "no_encontrado", que="necesidad")
    return n


def _vincular(db, org: str, n, codigos: list[str]) -> list[str]:
    from app.models.client_portal import FeatureRequest as F
    from app.models.fde import NecesidadPeticion as NP
    codigos = [c for c in dict.fromkeys(codigos or []) if isinstance(c, str)]
    filas = db.query(F).filter(F.organization_id == org, F.code.in_(codigos)).all() if codigos else []
    if len(filas) != len(codigos):
        raise error(404, "no_encontrado", que="peticion")
    ya = {i for (i,) in db.query(NP.feature_request_id).filter(NP.necesidad_id == n.id)}
    for f in filas:
        if f.id not in ya:
            db.add(NP(organization_id=org, necesidad_id=n.id, feature_request_id=f.id))
    return [f.code for f in filas]


def guardar_necesidad(db, user, datos: dict, codigo: Optional[str] = None) -> dict:
    """Crea o cambia una necesidad (título, descripción, urgencia) y le añade peticiones (`peticiones`: códigos)."""
    from app.models.fde import NecesidadDeProducto as N
    org = user.organization_id
    n = _necesidad(db, org, codigo) if codigo else None
    antes = None if n is None else {"titulo": n.titulo, "urgencia": n.urgencia, "estado": n.estado,
                                         "descripcion": n.descripcion}
    if n is None:
        n = N(organization_id=org, codigo=comun.codigo_nuevo(db, "fde_necesidad", org), created_by_user_id=user.id)
        db.add(n)
    titulo = comun.texto(datos.get("titulo", n.titulo), 255)
    if not titulo:
        raise error(422, "campo_obligatorio", campo="titulo")
    n.titulo = titulo
    if "descripcion" in datos:
        n.descripcion = comun.texto(datos.get("descripcion"), 10000)
    n.urgencia = comun.opcion("urgencia", datos.get("urgencia", n.urgencia), URGENCIAS, "media")
    db.flush()
    anadidas = _vincular(db, org, n, datos.get("peticiones") or [])
    audit_log(db, user, "UPDATE" if antes else "CREATE", "necesidades_de_producto", n.id, f"{n.codigo} · {n.titulo}",
              old_values=antes, new_values={"titulo": n.titulo, "urgencia": n.urgencia, "descripcion": n.descripcion,
                                                 "peticiones": anadidas},
              organization_id=org)
    db.commit()
    return ver_necesidad(db, org, n)


def ver_necesidad(db, org: str, n) -> dict:
    return _ver_necesidad(n, _peticiones_de(db, org, [n.id])[n.id], _epicas(db, org, [n.epic_id]),
                          ingresos_12m(db, org), _peso_del_voto(db, org))


def quitar_peticion(db, user, codigo: str, peticion: str) -> dict:
    from app.models.client_portal import FeatureRequest as F
    from app.models.fde import NecesidadPeticion as NP
    org = user.organization_id
    n = _necesidad(db, org, codigo)
    f = db.query(F).filter(F.organization_id == org, F.code == peticion).first()
    if f is None:
        raise error(404, "no_encontrado", que="peticion")
    db.query(NP).filter(NP.necesidad_id == n.id, NP.feature_request_id == f.id).delete(synchronize_session=False)
    audit_log(db, user, "UPDATE", "necesidades_de_producto", n.id, f"{n.codigo} · {n.titulo}",
              old_values={"peticion": f.code}, new_values={"peticion": None}, organization_id=org)
    db.commit()
    return ver_necesidad(db, org, n)


def decidir(db, user, codigo: str, datos: dict) -> dict:
    """Cambia el estado. Al aceptar se enlaza a una épica: `epica_id` existente o una nueva en `proyecto`."""
    from app.models.epics import Epic
    from app.models.project import Project
    org = user.organization_id
    n = _necesidad(db, org, codigo)
    estado = comun.opcion("estado", datos.get("estado"), ESTADOS_DE_NECESIDAD)
    antes = {"estado": n.estado, "epic_id": n.epic_id}
    if estado == "aceptada":
        if datos.get("epica_id"):
            e = db.query(Epic).filter(Epic.organization_id == org, Epic.id == datos["epica_id"]).first()
            if e is None:
                raise error(404, "no_encontrado", que="epica")
            n.epic_id = e.id
        elif datos.get("proyecto"):
            p = db.query(Project).filter(Project.organization_id == org, Project.code == datos["proyecto"]).first()
            if p is None:
                raise error(404, "no_encontrado", que="proyecto")
            e = Epic(organization_id=org, project_id=p.id, title=n.titulo[:500], description=n.descripcion,
                     status="open", priority={"critica": "critical", "alta": "high", "media": "medium",
                                              "baja": "low"}.get(n.urgencia, "medium"), created_by=user.id)
            db.add(e)
            db.flush()
            audit_log(db, user, "CREATE", "epics", e.id, e.title, new_values={"necesidad": n.codigo},
                      organization_id=org)
            n.epic_id = e.id
    n.estado = estado
    audit_log(db, user, "UPDATE", "necesidades_de_producto", n.id, f"{n.codigo} · {n.titulo}", old_values=antes,
              new_values={"estado": n.estado, "epic_id": n.epic_id}, organization_id=org)
    db.commit()
    return ver_necesidad(db, org, n)


# ── Parches por cliente ──────────────────────────────────────────────────────

def parches(db, user, client_id: str) -> dict:
    from app.models.git_integration import GitPullRequest as PR
    from app.models.task import Task
    org = user.organization_id
    comun.exigir_cuenta(db, user, client_id)
    ids = [p.id for p in comun.proyectos_del_cliente(db, org, client_id, activos=False)]
    if not ids:
        return {"tareas": [], "prs": []}
    tareas = db.query(Task).filter(Task.organization_id == org, Task.project_id.in_(ids),
                                   Task.solo_para_cliente.is_(True)).order_by(Task.code).limit(500).all()
    prs = db.query(PR).filter(PR.organization_id == org, PR.project_id.in_(ids),
                              PR.solo_para_cliente.is_(True)).order_by(PR.created_at.desc()).limit(500).all()
    return {"tareas": [{"codigo": t.code, "titulo": t.title, "estado": getattr(t.status, "value", t.status)}
                       for t in tareas],
            "prs": [{"id": p.id, "repositorio": p.repo_full_name, "numero": p.pr_number, "titulo": p.pr_title,
                     "estado": getattr(p.status, "value", p.status), "url": p.pr_url} for p in prs]}


def marcar_tarea(db, user, codigo: str, solo_para_cliente: bool) -> dict:
    from app.models.project import Project
    from app.models.task import Task
    org = user.organization_id
    t = db.query(Task).filter(Task.organization_id == org, Task.code == codigo).first()
    if t is None:
        raise error(404, "no_encontrado", que="tarea")
    client_id = db.query(Project.client_id).filter(Project.id == t.project_id).scalar()
    if not client_id:
        raise error(404, "no_encontrado", que="cliente")
    comun.exigir_cuenta(db, user, client_id)
    antes = bool(t.solo_para_cliente)
    t.solo_para_cliente = bool(solo_para_cliente)
    audit_log(db, user, "UPDATE", "tasks", t.id, f"{t.code} · {t.title}", old_values={"solo_para_cliente": antes},
              new_values={"solo_para_cliente": t.solo_para_cliente}, organization_id=org)
    db.commit()
    return {"codigo": t.code, "solo_para_cliente": t.solo_para_cliente}


def marcar_pr(db, user, pr_id: str, solo_para_cliente: bool) -> dict:
    from app.models.git_integration import GitPullRequest as PR
    from app.models.project import Project
    org = user.organization_id
    p = db.query(PR).filter(PR.organization_id == org, PR.id == pr_id).first()
    if p is None:
        raise error(404, "no_encontrado", que="pull_request")
    client_id = db.query(Project.client_id).filter(Project.id == p.project_id).scalar() if p.project_id else None
    if not client_id:
        raise error(404, "no_encontrado", que="cliente")
    comun.exigir_cuenta(db, user, client_id)
    antes = bool(p.solo_para_cliente)
    p.solo_para_cliente = bool(solo_para_cliente)
    audit_log(db, user, "UPDATE", "git_pull_requests", p.id, f"{p.repo_full_name}#{p.pr_number}",
              old_values={"solo_para_cliente": antes}, new_values={"solo_para_cliente": p.solo_para_cliente},
              organization_id=org)
    db.commit()
    return {"id": p.id, "solo_para_cliente": p.solo_para_cliente}
