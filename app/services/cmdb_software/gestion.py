"""Gestión de hallazgos: listado, triaje, remediación y excepciones.

Estados (`VulnerabilityFinding.status`) y transiciones manuales:

    open ──► triaged ──► in_progress ──► mitigated
      │         │             │              │
      └─────────┴─────────────┴──────────────┴──► false_positive
    accepted  ← solo por una excepción aprobada (y vuelve a open al caducar o revocarse)
    resolved  ← solo la reevaluación (el componente ya no está o ya no es vulnerable)

Remediación (el enlace queda en el hallazgo):

- **ticket**: incidente sobre el CI de la instancia (`build_internal_ticket`);
- **problema**: problema sobre el CI (`create_problem_record`);
- **cambio**: petición de cambio con los CIs afectados (`create_change_record`
  + `score_and_persist`, que calcula su impacto);
- **tarea**: en el proyecto del software (desarrollo propio; `create_task_record`).

Excepción (riesgo aceptado): motivo, controles compensatorios y caducidad
(`exception_max_days`). Si la empresa tiene un flujo de aprobación por defecto
para `vuln_exception`, la decide la bandeja de aprobaciones
(`approval_engine.fuentes`); si no, la decide quien tenga `software.aprobar`,
nunca quien la pidió. Aprobada → hallazgo `accepted`; caducada o revocada →
`open` (trabajo diario `caducar_excepciones`).
"""
from __future__ import annotations
import logging

import json
from datetime import date, datetime, timedelta, timezone
from app.core import timeutil
from typing import Callable, Optional

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.codigos_de_error import error
from app.db.precarga import precargar
from app.models.cmdb_software import (SoftwareInstance, SoftwareProduct, SoftwareVersion, Vulnerability,
                                      VulnerabilityException, VulnerabilityFinding)
from app.models.service_desk.cmdb import ConfigurationItem
from app.services.audit import audit_log
from app.services.cmdb_software import ajustes
from app.services.cmdb_software.correlacion import ABIERTOS, ORDEN_SEV, VIVOS
from app.core.umbrales import tono_de
from app.models.billing_reports import ApprovalRequest
from app.models.service_desk._enums import ESTADOS_DE_TICKET_CERRADOS
from app.models.service_desk.tickets import Ticket
from app.models.user import User
from app.schemas import TaskCreate
from app.schemas.service_desk import ProblemIn, TicketCreateIn
from app.services.service_desk.change_service import create_change_record
from app.services.service_desk.comment_service import add_internal_comment
from app.services.service_desk.problem_service import create_problem_record
from app.services.service_desk.ticket_creation_service import build_internal_ticket
from app.services.task_service import create_task_record
from app.services.textos_de_salida import texto as _tx

TRANSICIONES = {
    "open": ("triaged", "in_progress", "mitigated", "false_positive"),
    "triaged": ("open", "in_progress", "mitigated", "false_positive"),
    "in_progress": ("triaged", "mitigated", "false_positive"),
    "mitigated": ("in_progress", "false_positive"),
    "false_positive": ("open",),
}
#: Marca de los tickets que abre el trabajo diario (además de `vulnerabilidad`, la de todos los de remediación).
ETIQUETA_AUTOMATICA = "ticket-automatico"
PRIORIDAD_TICKET = {"critical": "p1_critical", "high": "p2_high", "medium": "p3_medium", "unknown": "p3_medium",
                    "low": "p4_low", "none": "p4_low"}


def ahora() -> datetime:
    # import tardío: los tests sustituyen `utcnow_aware`
    from app.core.timeutil import utcnow_aware  # PENDIENTE 146: un único reloj
    return utcnow_aware()


def _q(db, modelo, org):
    q = db.query(modelo)
    return q.filter(modelo.organization_id == org) if org else q


def hallazgo(db, org, id_) -> VulnerabilityFinding:
    f = _q(db, VulnerabilityFinding, org).filter(VulnerabilityFinding.id == id_).first() if id_ else None
    if f is None:
        raise error(404, "sw_hallazgo_no_encontrado")
    return f


def _dias_restantes(f: VulnerabilityFinding) -> Optional[float]:
    if not f.sla_due_at or f.status not in VIVOS:
        return None
    due = f.sla_due_at if f.sla_due_at.tzinfo else f.sla_due_at.replace(tzinfo=timezone.utc)
    return round((due - ahora()).total_seconds() / 86400, 1)


def serializar(db: Session, f: VulnerabilityFinding, v: Optional[Vulnerability] = None,
               p: Optional[SoftwareProduct] = None, i: Optional[SoftwareInstance] = None,
               host: Optional[ConfigurationItem] = None, padre: Optional[tuple] = None, org=None) -> dict:
    v = v or db.get(Vulnerability, f.vulnerability_id)
    p = p or db.get(SoftwareProduct, f.product_id)
    if i is None and f.instance_id:
        i = db.get(SoftwareInstance, f.instance_id)
    if host is None and i is not None and i.ci_id:
        host = db.get(ConfigurationItem, i.ci_id)
    if padre is None and f.parent_version_id:
        pv = db.get(SoftwareVersion, f.parent_version_id)
        pp = db.get(SoftwareProduct, pv.product_id) if pv else None
        padre = (pp.id if pp else None, pp.name if pp else None, pv.version if pv else None)
    restantes = _dias_restantes(f)
    tono = None
    if restantes is not None:
        try:
            tono = tono_de("vencimiento", restantes, db=db, org_id=org or f.organization_id)
        except Exception:  # el semáforo es informativo
            logging.getLogger(__name__).debug("serializar: excepcion ignorada", exc_info=True)
            tono = "danger" if restantes < 0 else None
    return {
        "id": f.id, "status": f.status, "severity": f.severity, "priority_score": f.priority_score,
        "score_detail": json.loads(f.score_detail) if f.score_detail else None,
        # Versión desconocida: posible afectado (sin SLA hasta confirmarlo).
        "possible": bool(f.score_detail and json.loads(f.score_detail).get("possible")),
        "vulnerability_id": f.vulnerability_id, "vuln_id": v.vuln_id if v else None,
        "title": v.title if v else None, "cvss_score": v.cvss_score if v else None,
        "epss_score": v.epss_score if v else None, "kev": bool(v.kev) if v else False,
        "aliases": json.loads(v.aliases) if v and v.aliases else [],
        "product_id": f.product_id, "product_name": p.name if p else None, "affected_version": f.affected_version,
        "fixed_version": f.fixed_version, "instance_id": f.instance_id, "instance_name": i.name if i else None,
        "ci_id": host.id if host else None, "ci_name": host.name if host else None,
        "parent_version_id": f.parent_version_id, "parent_product_id": padre[0] if padre else None,
        "parent_product_name": padre[1] if padre else None, "parent_version": padre[2] if padre else None,
        "environment": f.environment, "exposure": f.exposure,
        "first_seen_at": f.first_seen_at.isoformat() if f.first_seen_at else None,
        "last_seen_at": f.last_seen_at.isoformat() if f.last_seen_at else None,
        "sla_due_at": f.sla_due_at.isoformat() if f.sla_due_at else None, "sla_days_left": restantes,
        "sla_tone": tono, "sla_breached": restantes is not None and restantes < 0,
        "assignee_user_id": f.assignee_user_id, "ticket_id": f.ticket_id, "change_id": f.change_id,
        "problem_id": f.problem_id, "task_id": f.task_id, "notes": f.notes, "resolution": f.resolution,
        "closed_at": f.closed_at.isoformat() if f.closed_at else None,
        "verified_at": f.verified_at.isoformat() if f.verified_at else None,
    }


def serializar_varios(db: Session, filas: list[VulnerabilityFinding], org=None) -> list[dict]:
    """Las fichas de muchos hallazgos: sus vulnerabilidades, productos, instancias y máquinas, de una vez (PENDIENTE 89)."""
    vulns = {v.id: v for v in precargar(db, Vulnerability, (f.vulnerability_id for f in filas))}
    insts = {i.id: i for i in precargar(db, SoftwareInstance, (f.instance_id for f in filas))}
    cis = {c.id: c for c in precargar(db, ConfigurationItem, (i.ci_id for i in insts.values()))}
    versiones = {v.id: v for v in precargar(db, SoftwareVersion, (f.parent_version_id for f in filas))}
    prods = {p.id: p for p in precargar(db, SoftwareProduct, [f.product_id for f in filas]
                                        + [v.product_id for v in versiones.values()])}
    salida = []
    for f in filas:
        i = insts.get(f.instance_id)
        pv = versiones.get(f.parent_version_id)
        pp = prods.get(pv.product_id) if pv else None
        padre = (pp.id if pp else None, pp.name if pp else None, pv.version if pv else None)
        salida.append(serializar(db, f, vulns.get(f.vulnerability_id), prods.get(f.product_id), i,
                                 cis.get(i.ci_id) if i else None, padre, org=org))
    return salida


def _por_estado(consulta, estado: Optional[str]):
    """``live`` (vivos), ``open_all`` (abiertos) o un estado concreto."""
    if estado == "live":
        return consulta.filter(VulnerabilityFinding.status.in_(VIVOS))
    if estado == "open_all":
        return consulta.filter(VulnerabilityFinding.status.in_(ABIERTOS))
    if estado:
        return consulta.filter(VulnerabilityFinding.status == estado)
    return consulta


def _por_producto(db: Session, org, consulta, producto_id: str):
    """Hallazgos del producto o de versiones suyas que llevan el componente vulnerable."""
    versiones = [x for (x,) in _q(db, SoftwareVersion, org).with_entities(SoftwareVersion.id)
                 .filter(SoftwareVersion.product_id == producto_id)]
    return consulta.filter(or_(VulnerabilityFinding.product_id == producto_id,
                               VulnerabilityFinding.parent_version_id.in_(versiones or [""])))


def _por_ci(db: Session, org, consulta, ci_id: str):
    """Hallazgos de las instancias del CI o de las versiones que corren en él."""
    instancias = [x for (x,) in _q(db, SoftwareInstance, org).with_entities(SoftwareInstance.id)
                  .filter(SoftwareInstance.ci_id == ci_id)]
    versiones = [x for (x,) in _q(db, SoftwareInstance, org).with_entities(SoftwareInstance.version_id)
                 .filter(SoftwareInstance.ci_id == ci_id, SoftwareInstance.version_id.isnot(None))]
    return consulta.filter(or_(VulnerabilityFinding.instance_id.in_(instancias or [""]),
                               VulnerabilityFinding.parent_version_id.in_(versiones or [""])))


def _por_texto(db: Session, org, consulta, q: str):
    """Por id, título o alias de la vulnerabilidad, o por nombre del producto."""
    patron = f"%{q.strip()}%"
    prods = [x for (x,) in _q(db, SoftwareProduct, org).with_entities(SoftwareProduct.id)
             .filter(SoftwareProduct.name.ilike(patron))]
    return consulta.filter(or_(Vulnerability.vuln_id.ilike(patron), Vulnerability.title.ilike(patron),
                               Vulnerability.aliases.ilike(patron),
                               VulnerabilityFinding.product_id.in_(prods or [""])))


def _por_posible(consulta, posible: bool):
    """Solo los posibles (versión desconocida) o solo los confirmados."""
    marca = VulnerabilityFinding.score_detail.like('%"possible": true%')
    return consulta.filter(marca if posible else ~marca | VulnerabilityFinding.score_detail.is_(None))


def listar(db: Session, org, estado: Optional[str] = None, severidad: Optional[str] = None,
           producto_id: Optional[str] = None, ci_id: Optional[str] = None, kev: Optional[bool] = None,
           fuera_de_sla: Optional[bool] = None, q: Optional[str] = None, entorno: Optional[str] = None,
           pagina: int = 1, por_pagina: int = 50, posible: Optional[bool] = None) -> dict:
    consulta = _q(db, VulnerabilityFinding, org).join(Vulnerability,
                                                      Vulnerability.id == VulnerabilityFinding.vulnerability_id)
    consulta = _por_estado(consulta, estado)
    if severidad:
        consulta = consulta.filter(VulnerabilityFinding.severity.in_(severidad.split(",")))
    if producto_id:
        consulta = _por_producto(db, org, consulta, producto_id)
    if ci_id:
        consulta = _por_ci(db, org, consulta, ci_id)
    if kev is not None:
        consulta = consulta.filter(Vulnerability.kev.is_(bool(kev)))
    if fuera_de_sla:
        consulta = consulta.filter(VulnerabilityFinding.status.in_(VIVOS), VulnerabilityFinding.sla_due_at < ahora())
    if entorno:
        consulta = consulta.filter(VulnerabilityFinding.environment == entorno)
    if posible is not None:
        consulta = _por_posible(consulta, posible)
    if q:
        consulta = _por_texto(db, org, consulta, q)
    total = consulta.count()
    filas = (consulta.order_by(VulnerabilityFinding.priority_score.desc().nullslast(),
                               VulnerabilityFinding.sla_due_at.asc())
             .offset((pagina - 1) * por_pagina).limit(por_pagina).all())
    return {"items": serializar_varios(db, filas, org), "total": total, "page": pagina,
            "page_size": por_pagina}


def detalle(db: Session, org, f: VulnerabilityFinding) -> dict:
    # import tardío: ciclo con app.services.cmdb_software.analisis
    from app.services.cmdb_software.analisis import impacto
    datos = serializar(db, f, org=org)
    v = db.get(Vulnerability, f.vulnerability_id)
    datos["vulnerability"] = {
        "description": v.description, "cvss_vector": v.cvss_vector, "cvss_version": v.cvss_version,
        "epss_percentile": v.epss_percentile, "kev_added": v.kev_added.isoformat() if v.kev_added else None,
        "cwe": json.loads(v.cwe) if v.cwe else [], "references": json.loads(v.references) if v.references else [],
        "published_at": v.published_at.isoformat() if v.published_at else None, "source": v.source}
    datos["impact"] = impacto(db, org, finding_id=f.id)
    datos["exceptions"] = [serializar_excepcion(e) for e in _q(db, VulnerabilityException, org)
                           .filter(VulnerabilityException.finding_id == f.id)
                           .order_by(VulnerabilityException.created_at.desc())]
    return datos


def cambiar(db: Session, org, f: VulnerabilityFinding, datos: dict, usuario) -> VulnerabilityFinding:
    antes = {"status": f.status, "assignee_user_id": f.assignee_user_id, "notes": f.notes}
    nuevo = datos.get("status")
    if nuevo and nuevo != f.status:
        if nuevo not in TRANSICIONES.get(f.status, ()):
            raise error(422, "sw_estado_no_valido", desde=f.status, hacia=nuevo)
        f.status = nuevo
        if nuevo == "false_positive":
            f.closed_at, f.resolution = ahora(), "not_affected"
        elif nuevo == "open":
            f.closed_at = None
        if nuevo == "mitigated":
            f.resolution = "mitigated"
    if "assignee_user_id" in datos:
        f.assignee_user_id = datos["assignee_user_id"] or None
    if "notes" in datos:
        f.notes = datos["notes"] or None
    db.flush()
    audit_log(db, usuario, "UPDATE", "sw_finding", f.id, f.finding_key[:80], old_values=antes,
              new_values={"status": f.status, "assignee_user_id": f.assignee_user_id, "notes": f.notes})
    return f


# ── Remediación ──────────────────────────────────────────────────────────────

def _contexto_texto(db, f: VulnerabilityFinding) -> tuple[str, str, list[str]]:
    # import tardío: los tests sustituyen `idioma_de_salida`
    from app.services.formato_regional import idioma_de_salida
    datos = serializar(db, f)
    _id = idioma_de_salida(db, org_id=getattr(f, "organization_id", None))
    titulo = _tx("sw_remediacion.titulo", _id, vuln=datos['vuln_id'], producto=datos['product_name'],
                 version=datos['affected_version'] or '').strip()
    cis = []
    if datos["ci_id"]:
        cis.append(datos["ci_id"])
    if f.parent_version_id:
        cis += [i.ci_id for i in db.query(SoftwareInstance).filter(
            SoftwareInstance.version_id == f.parent_version_id, SoftwareInstance.is_active.is_(True),
            SoftwareInstance.ci_id.isnot(None))]
    lineas = [datos.get("title") or "", "",
              _tx("sw_remediacion.vulnerabilidad", _id, vuln=datos['vuln_id'], severidad=datos['severity'],
                  cvss=datos['cvss_score'], kev=", KEV" if datos['kev'] else ""),
              _tx("sw_remediacion.afecta", _id, producto=datos['product_name'], version=datos['affected_version'] or ''),
              _tx("sw_remediacion.corregida", _id,
                  version=datos['fixed_version'] or _tx("sw_remediacion.sin_version", _id))]
    if datos["parent_product_name"]:
        lineas.append(_tx("sw_remediacion.dentro_de", _id, producto=datos['parent_product_name'],
                          version=datos['parent_version'] or ''))
    if datos["ci_name"]:
        lineas.append(_tx("sw_remediacion.maquina", _id, nombre=datos['ci_name']))
    if datos["sla_due_at"]:
        lineas.append(_tx("sw_remediacion.plazo", _id, fecha=datos['sla_due_at'][:10]))
    return titulo[:250], "\n".join(lineas), list(dict.fromkeys(cis))


def _remediar_con_ticket(db: Session, f: VulnerabilityFinding, usuario, datos: dict, titulo: str,
                         descripcion: str, cis: list[str], prioridad: str) -> str:
    t = build_internal_ticket(db, TicketCreateIn(title=titulo, description=descripcion, ticket_type="incident",
                                                 priority=prioridad, ci_id=cis[0] if cis else None,
                                                 tags="vulnerabilidad"), usuario.id)
    db.flush()
    return t.id


def _remediar_con_problema(db: Session, f: VulnerabilityFinding, usuario, datos: dict, titulo: str,
                           descripcion: str, cis: list[str], prioridad: str) -> str:
    p = create_problem_record(db, usuario, ProblemIn(title=titulo, description=descripcion, priority=prioridad,
                                                     ci_id=cis[0] if cis else None,
                                                     owner_user_id=f.assignee_user_id))
    p.affected_services_json = json.dumps(cis) if cis else None
    db.flush()
    return p.id


def _remediar_con_cambio(db: Session, f: VulnerabilityFinding, usuario, datos: dict, titulo: str,
                         descripcion: str, cis: list[str], prioridad: str) -> str:
    # import tardío: los tests sustituyen `idioma_de_salida`
    from app.services.formato_regional import idioma_de_salida
    _id = idioma_de_salida(db, org_id=getattr(f, "organization_id", None))
    fixed = f.fixed_version or _tx("sw_remediacion.version_corregida", _id)
    c = create_change_record(db, usuario, {
        "title": _tx("sw_remediacion.cambio_titulo", _id, titulo=titulo)[:250], "description": descripcion, "change_type": "normal",
        "risk": "high" if ORDEN_SEV.get(f.severity, 2) >= 3 else "medium", "priority": prioridad,
        "implementation_plan": datos.get("implementation_plan") or _tx("sw_remediacion.cambio_plan", _id, version=fixed),
        "rollback_plan": datos.get("rollback_plan"), "business_justification": descripcion[:2000],
        "planned_start": datos.get("planned_start"), "planned_end": datos.get("planned_end")})
    c.affected_cis = json.dumps(cis) if cis else None
    db.flush()
    try:
        from app.services.service_desk.change_impact_service.cab import score_and_persist
        with db.begin_nested():
            score_and_persist(db, c.id)
    except Exception:  # el cambio queda creado aunque no se puntúe ahora
        logging.getLogger(__name__).debug("remediar: excepcion ignorada", exc_info=True)
    return c.id


def _proyecto_de_tarea(db: Session, f: VulnerabilityFinding, datos: dict) -> Optional[str]:
    """El proyecto pedido; si no, el del software que lleva el componente; si no, el del producto."""
    prod = db.get(SoftwareProduct, f.product_id)
    proyecto = datos.get("project_id")
    if not proyecto and f.parent_version_id:
        pv = db.get(SoftwareVersion, f.parent_version_id)
        padre = db.get(SoftwareProduct, pv.product_id) if pv else None
        proyecto = padre.project_id if padre else None
    return proyecto or (prod.project_id if prod else None)


def _remediar_con_tarea(db: Session, f: VulnerabilityFinding, usuario, datos: dict, titulo: str,
                        descripcion: str, cis: list[str], prioridad: str) -> str:
    proyecto = _proyecto_de_tarea(db, f, datos)
    if not proyecto:
        raise error(422, "sw_sin_proyecto")
    t = create_task_record(db, TaskCreate(project_id=proyecto, title=titulo, description=descripcion,
                                          assignee_id=f.assignee_user_id), usuario)
    return t.id


#: tipo de remediación → (campo del hallazgo que la enlaza, quién la crea).
_REMEDIACIONES: dict[str, tuple[str, Callable]] = {
    "ticket": ("ticket_id", _remediar_con_ticket), "problem": ("problem_id", _remediar_con_problema),
    "change": ("change_id", _remediar_con_cambio), "task": ("task_id", _remediar_con_tarea)}


def remediar(db: Session, org, f: VulnerabilityFinding, tipo: str, usuario, datos: Optional[dict] = None) -> dict:
    """Crea el ticket, problema, cambio o tarea de remediación y lo enlaza."""
    datos = datos or {}
    if f.status in ("resolved", "false_positive"):
        raise error(422, "sw_hallazgo_cerrado")
    if tipo not in _REMEDIACIONES:
        raise error(422, "sw_valor_no_valido", campo="type", valor=tipo)
    campo, crear = _REMEDIACIONES[tipo]
    if getattr(f, campo):
        raise error(409, "sw_remediacion_existente", tipo=tipo)
    titulo, descripcion, cis = _contexto_texto(db, f)
    prioridad = PRIORIDAD_TICKET.get(f.severity, "p3_medium")
    creado_id = crear(db, f, usuario, datos, titulo, descripcion, cis, prioridad)
    setattr(f, campo, creado_id)
    if f.status in ("open", "triaged"):
        f.status = "in_progress"
    db.flush()
    audit_log(db, usuario, "UPDATE", "sw_finding", f.id, f.finding_key[:80],
              new_values={campo: creado_id, "status": f.status}, metadata={"remediation": tipo})
    return {"type": tipo, "id": creado_id, "finding": serializar(db, f, org=org)}


# ── Excepciones ──────────────────────────────────────────────────────────────

def serializar_excepcion(e: VulnerabilityException) -> dict:
    return {"id": e.id, "finding_id": e.finding_id, "reason": e.reason,
            "compensating_controls": e.compensating_controls, "expires_at": e.expires_at.isoformat(),
            "status": e.status, "requested_by": e.requested_by, "decided_by": e.decided_by,
            "decided_at": e.decided_at.isoformat() if e.decided_at else None, "decision_note": e.decision_note,
            "approval_request_id": e.approval_request_id,
            "created_at": e.created_at.isoformat() if e.created_at else None}


def pedir_excepcion(db: Session, org, f: VulnerabilityFinding, datos: dict, usuario) -> VulnerabilityException:
    if f.status not in ABIERTOS:
        raise error(422, "sw_hallazgo_cerrado")
    motivo = (datos.get("reason") or "").strip()
    if len(motivo) < 10:
        raise error(422, "sw_excepcion_motivo")
    conf = ajustes.leer(db, org)
    maximo = int(conf.get("exception_max_days") or 180)
    try:
        caduca = date.fromisoformat(str(datos.get("expires_at"))[:10])
    except ValueError:
        raise error(422, "sw_excepcion_caducidad", max=maximo)
    hoy = timeutil.today()
    if not (hoy < caduca <= hoy + timedelta(days=maximo)):
        raise error(422, "sw_excepcion_caducidad", max=maximo)
    if _q(db, VulnerabilityException, org).filter(VulnerabilityException.finding_id == f.id,
                                                  VulnerabilityException.status.in_(("pending", "approved"))).first():
        raise error(409, "sw_excepcion_ya_pendiente")
    e = VulnerabilityException(organization_id=org, finding_id=f.id, reason=motivo,
                               compensating_controls=(datos.get("compensating_controls") or "").strip() or None,
                               expires_at=caduca, status="pending", requested_by=usuario.id)
    db.add(e)
    db.flush()
    audit_log(db, usuario, "SUBMIT", "sw_vuln_exception", e.id, f.finding_key[:80],
              new_values=serializar_excepcion(e))
    # Bandeja de aprobaciones, si la empresa tiene flujo para este tipo (sin
    # flujo, `abrir` no hace nada y la decide software.aprobar).
    # Baja (auditoría 22-11-2026): antes un `except Exception` lo tragaba todo
    # y `abrir` hacía `rollback` (la excepción recién creada se perdía o quedaba
    # sin aprobador). Ahora `propagar=True`: si falla, falla todo el alta.
    # import tardío: ciclo con app.services.approval_engine.fuentes
    from app.services.approval_engine import fuentes
    v = db.get(Vulnerability, f.vulnerability_id)
    p = db.get(SoftwareProduct, f.product_id)
    # import tardío: los tests sustituyen `idioma_de_salida`
    from app.services.formato_regional import idioma_de_salida
    fuentes.abrir(db, "vuln_exception", e.id,
                  _tx("sw_remediacion.excepcion", idioma_de_salida(db, org_id=org),
                      vuln=v.vuln_id if v else '', producto=p.name if p else '',
                      version=f.affected_version or '', fecha=caduca.isoformat()), usuario.id,
                  contexto={"severity": f.severity, "kev": bool(v and v.kev), "days": (caduca - hoy).days},
                  propagar=True)
    req = db.query(ApprovalRequest).filter(ApprovalRequest.entity_type == "vuln_exception",
                                           ApprovalRequest.entity_id == e.id).first()
    if req is not None:
        e.approval_request_id = req.id
        db.flush()
    return e


def _aplicar_decision(db: Session, e: VulnerabilityException, aprobada: bool, usuario, nota: Optional[str]) -> None:
    f = db.get(VulnerabilityFinding, e.finding_id)
    e.status = "approved" if aprobada else "rejected"
    e.decided_by, e.decided_at, e.decision_note = getattr(usuario, "id", None), ahora(), nota
    if aprobada and f is not None and f.status in ABIERTOS:
        f.status = "accepted"
    db.flush()
    audit_log(db, usuario, "APPROVE" if aprobada else "REJECT", "sw_vuln_exception", e.id,
              f.finding_key[:80] if f else None, new_values=serializar_excepcion(e))


def decidir_excepcion(db: Session, org, e: VulnerabilityException, aprobada: bool, usuario,
                      nota: Optional[str] = None) -> VulnerabilityException:
    if e.status != "pending":
        raise error(422, "sw_excepcion_no_pendiente")
    if e.requested_by == usuario.id and not getattr(usuario, "is_superadmin", False):
        raise error(403, "sw_excepcion_propia")
    if e.approval_request_id:
        raise error(409, "sw_excepcion_en_bandeja")
    _aplicar_decision(db, e, aprobada, usuario, nota)
    return e


def aplicar_desde_bandeja(db: Session, excepcion_id: str, aprobada: bool, actor, nota: Optional[str]) -> None:
    """Decisión final del motor de aprobaciones (`approval_engine.fuentes.aplicar`)."""
    e = db.get(VulnerabilityException, excepcion_id)
    if e is not None and e.status == "pending":
        _aplicar_decision(db, e, aprobada, actor, nota)


def revocar_excepcion(db: Session, org, e: VulnerabilityException, usuario) -> VulnerabilityException:
    if e.status not in ("pending", "approved"):
        raise error(422, "sw_excepcion_no_pendiente")
    e.status = "revoked"
    e.decided_by, e.decided_at = usuario.id, ahora()
    f = db.get(VulnerabilityFinding, e.finding_id)
    if f is not None and f.status == "accepted":
        f.status = "open"
    db.flush()
    audit_log(db, usuario, "UPDATE", "sw_vuln_exception", e.id, None, new_values={"status": "revoked"})
    return e


def caducar_excepciones(db: Session, org) -> int:
    """Excepciones aprobadas vencidas → `expired` y su hallazgo vuelve a `open`."""
    hoy = timeutil.today()
    n = 0
    for e in _q(db, VulnerabilityException, org).filter(VulnerabilityException.status == "approved",
                                                        VulnerabilityException.expires_at < hoy):
        e.status = "expired"
        f = db.get(VulnerabilityFinding, e.finding_id)
        if f is not None and f.status == "accepted":
            f.status = "open"
        audit_log(db, None, "UPDATE", "sw_vuln_exception", e.id, None, old_values={"status": "approved"},
                  new_values={"status": "expired"}, metadata={"reason": "expired"})
        n += 1
    db.flush()
    return n


def excepcion(db, org, id_) -> VulnerabilityException:
    e = _q(db, VulnerabilityException, org).filter(VulnerabilityException.id == id_).first() if id_ else None
    if e is None:
        raise error(404, "sw_excepcion_no_encontrada")
    return e


def listar_excepciones(db: Session, org, estado: Optional[str] = None) -> list[dict]:
    q = _q(db, VulnerabilityException, org)
    if estado:
        q = q.filter(VulnerabilityException.status == estado)
    filas = q.order_by(VulnerabilityException.created_at.desc()).limit(500).all()
    hallazgos = serializar_varios(db, precargar(db, VulnerabilityFinding, (e.finding_id for e in filas)), org)
    por_id = {h["id"]: h for h in hallazgos}
    salida = []
    for e in filas:
        d = serializar_excepcion(e)
        if e.finding_id in por_id:
            d["finding"] = por_id[e.finding_id]
        salida.append(d)
    return salida


# ── Ticket automático ────────────────────────────────────────────────────────

#: Vulnerabilidades y sitios que se detallan en el texto del ticket (el resto, como «y N más»; todas en el módulo).
MAX_EN_EL_TICKET = 40


def _texto_del_grupo(db: Session, org, producto: SoftwareProduct, version: Optional[str],
                     hallazgos: list[VulnerabilityFinding]) -> tuple[str, str]:
    """(título, descripción) del ticket que corrige todos los hallazgos de una versión de un producto."""
    # import tardío: los tests sustituyen `idioma_de_salida`
    from app.services.formato_regional import idioma_de_salida
    _id = idioma_de_salida(db, org_id=org)

    def lista(valores: list[str]) -> str:
        resto = len(valores) - MAX_EN_EL_TICKET
        return ", ".join(valores[:MAX_EN_EL_TICKET]) + (_tx("sw_remediacion.y_mas", _id, n=resto) if resto > 0 else "")

    peor_primero = sorted(hallazgos, key=lambda f: (-ORDEN_SEV.get(f.severity, 0), -(f.priority_score or 0)))
    codigos = dict(db.query(Vulnerability.id, Vulnerability.vuln_id).filter(
        Vulnerability.id.in_({f.vulnerability_id for f in hallazgos})).all())
    vulns = list(dict.fromkeys(f"{codigos.get(f.vulnerability_id)} ({f.severity})" for f in peor_primero))
    instancias = {f.instance_id for f in hallazgos if f.instance_id}
    padres = {f.parent_version_id for f in hallazgos if f.parent_version_id}
    sitios = [n for (n,) in db.query(SoftwareInstance.name).filter(SoftwareInstance.id.in_(instancias))] if instancias else []
    if padres:
        sitios += [f"{n} {v or ''}".strip() for n, v in db.query(SoftwareProduct.name, SoftwareVersion.version).join(
            SoftwareVersion, SoftwareVersion.product_id == SoftwareProduct.id).filter(SoftwareVersion.id.in_(padres))]
    corregidas = sorted({f.fixed_version for f in hallazgos if f.fixed_version})
    plazo = min((f.sla_due_at for f in hallazgos if f.sla_due_at), default=None)
    lineas = [_tx("sw_remediacion.afecta", _id, producto=producto.name, version=version or ""),
              _tx("sw_remediacion.corregida", _id, version=", ".join(corregidas) or _tx("sw_remediacion.sin_version", _id)),
              _tx("sw_remediacion.grupo_vulns", _id, n=len(vulns), lista=lista(vulns))]
    if sitios:
        sitios = sorted(set(sitios))
        lineas.append(_tx("sw_remediacion.grupo_sitios", _id, n=len(sitios), lista=lista(sitios)))
    if plazo:
        lineas.append(_tx("sw_remediacion.plazo", _id, fecha=plazo.date().isoformat()))
    titulo = _tx("sw_remediacion.grupo_titulo", _id, n=len(vulns), producto=producto.name, version=version or "").strip()
    return titulo[:250], "\n".join(lineas)


def _ticket_abierto_del_grupo(db: Session, org, producto_id: str, version: Optional[str], prioridad: str):
    """El ticket automático sin cerrar de esa versión que ya tiene al menos esa prioridad, o None."""
    iguales_o_mas = sorted({p for p in PRIORIDAD_TICKET.values() if p <= prioridad})   # p1_… < p2_… < p3_…
    return (db.query(Ticket).join(VulnerabilityFinding, VulnerabilityFinding.ticket_id == Ticket.id)
            .filter(VulnerabilityFinding.organization_id == org, VulnerabilityFinding.product_id == producto_id,
                    VulnerabilityFinding.affected_version.is_(None) if version is None
                    else VulnerabilityFinding.affected_version == version,
                    Ticket.tags.contains(ETIQUETA_AUTOMATICA), Ticket.priority.in_(iguales_o_mas),
                    Ticket.status.notin_(ESTADOS_DE_TICKET_CERRADOS))
            .order_by(Ticket.created_at).first())


def _ticket_para_grupo(db: Session, org, producto: SoftwareProduct, version: Optional[str],
                       hallazgos: list[VulnerabilityFinding], dueno) -> bool:
    """Enlaza los hallazgos al ticket abierto de esa versión o abre uno. ``True`` si lo abre."""
    prioridad = min(PRIORIDAD_TICKET.get(f.severity, "p3_medium") for f in hallazgos)
    titulo, descripcion = _texto_del_grupo(db, org, producto, version, hallazgos)
    t = _ticket_abierto_del_grupo(db, org, producto.id, version, prioridad)
    abierto = t is None
    if abierto:
        t = build_internal_ticket(db, TicketCreateIn(title=titulo, description=descripcion, ticket_type="incident",
                                                     priority=prioridad, tags=f"vulnerabilidad,{ETIQUETA_AUTOMATICA}"),
                                  dueno.id)
        db.flush()
    else:
        add_internal_comment(db, t, t.id, f"{titulo}\n{descripcion}", False, dueno)
    for f in hallazgos:
        f.ticket_id = t.id
        if f.status in ("open", "triaged"):
            f.status = "in_progress"
    db.flush()
    for f in hallazgos:
        audit_log(db, dueno, "UPDATE", "sw_finding", f.id, f.finding_key[:80],
                  new_values={"ticket_id": t.id, "status": f.status}, metadata={"remediation": "ticket", "auto": True})
    return abierto


def tickets_automaticos(db: Session, org, ids_nuevos: list[str]) -> int:
    """Tickets de los hallazgos nuevos desde la severidad configurada, a nombre del propietario del producto.

    **Uno por versión de producto que hay que actualizar**, no uno por hallazgo (16-12-2026): la corrección es la
    misma para todas sus vulnerabilidades y para todos los sitios donde está. Con uno por hallazgo, una empresa con
    29 productos abrió 20 853 tickets en una noche (serían 90) y decenas de miles de avisos."""
    minimo = ajustes.leer(db, org).get("auto_ticket_min_severity")
    if not minimo or not ids_nuevos:
        return 0
    severidades = [s for s, orden in ORDEN_SEV.items() if orden >= ORDEN_SEV[minimo]]
    grupos: dict[tuple, list] = {}
    for f in _q(db, VulnerabilityFinding, org).filter(
            VulnerabilityFinding.id.in_(ids_nuevos), VulnerabilityFinding.ticket_id.is_(None),
            VulnerabilityFinding.severity.in_(severidades)).order_by(VulnerabilityFinding.id):
        grupos.setdefault((f.product_id, f.affected_version), []).append(f)
    if not grupos:
        return 0
    productos = {p.id: p for p in _q(db, SoftwareProduct, org).filter(SoftwareProduct.id.in_({p for p, _v in grupos}))}
    duenos = {u.id: u for u in db.query(User).filter(
        User.id.in_({p.owner_user_id for p in productos.values() if p.owner_user_id}), User.is_active.is_(True))}
    n = 0
    for (producto_id, version), hallazgos in grupos.items():
        producto = productos.get(producto_id)
        dueno = duenos.get(producto.owner_user_id) if producto else None
        if dueno is None:
            continue
        try:
            with db.begin_nested():
                n += _ticket_para_grupo(db, org, producto, version, hallazgos, dueno)
        except Exception:  # un ticket que no se puede abrir no para el resto
            logging.getLogger(__name__).warning("tickets_automaticos: no se pudo abrir el de %s %s",
                                                producto.name, version, exc_info=True)
    return n
