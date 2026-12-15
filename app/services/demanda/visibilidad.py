"""Qué expedientes de demanda ve cada persona (15-12-2026).

`demanda.ver` es de todos los internos y quiere decir «las solicitudes de las que se es responsable», pero la lista, las
métricas y el detalle enseñaban todas las de la empresa (importes, caso de negocio, datos del cliente) a cualquiera.
Ahora, en un solo sitio para los tres:

- quien gestiona la demanda (`demanda.gestionar`) ve todas;
- los demás, las que pidieron o crearon, las que decidieron o votaron y, ya enviadas, aquellas en las que son
  responsables de algún paso del flujo (directo, dinámico, por delegación de un ausente, de escalado con el plazo
  vencido o como aprobador de un paso que va por el motor de aprobaciones).

El número de consultas no depende de los expedientes: se leen columnas sueltas (no la foto del flujo, que es grande),
una foto por versión de flujo y, de los responsables dinámicos, «de qué proyectos, clientes y personas respondo yo».
"""
from __future__ import annotations

import json
from typing import Optional

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.services.demanda import definicion as D
from app.services.demanda.acceso import DINAMICOS, Actor, es_responsable, puede_gestionar

#: Tipos de responsable cuya respuesta no depende del expediente (se recuerda por tipo y valor).
_FIJOS = ("role", "group", "committee", "user", "department")


class _Responsabilidades:
    """De qué responde `actor`, recordado para todos los expedientes de la petición."""

    def __init__(self, db: Session, actor: Actor):
        self.db, self.actor = db, actor
        self._fijos: dict = {}
        self._dinamicos: dict = {}

    def de_un_paso(self, req, asignado: Optional[dict]) -> bool:
        tipo, valor = (asignado or {}).get("type"), (asignado or {}).get("value")
        if not tipo or tipo == "requester":   # quien pide ya ve lo suyo
            return False
        if tipo in DINAMICOS:
            clave = {"project_manager": req.project_id, "client_manager": req.client_id, "supplier": valor}.get(
                tipo, req.requester_user_id)
            return bool(clave) and clave in self._a_mi_cargo(tipo)
        if tipo not in _FIJOS:
            return es_responsable(self.db, self.actor, req, {"assignee": asignado})
        if (tipo, valor) not in self._fijos:
            self._fijos[(tipo, valor)] = es_responsable(self.db, self.actor, req, {"assignee": asignado})
        return self._fijos[(tipo, valor)]

    def _a_mi_cargo(self, tipo: str) -> set:
        """El inverso de `acceso.usuarios_dinamicos`: los ids (proyecto, cliente, solicitante o proveedor) que son míos."""
        if tipo not in self._dinamicos:
            self._dinamicos[tipo] = {i for (i,) in self._consulta(tipo).all()}
        return self._dinamicos[tipo]

    def _consulta(self, tipo: str):
        from app.models.user import User
        db, yo = self.db, self.actor.id
        if tipo == "project_manager":
            from app.models.project import Project
            return db.query(Project.id).filter(Project.pm_id == yo)
        if tipo == "client_manager":
            from app.models.clients import Client
            return db.query(Client.id).filter(Client.account_manager_id == yo)
        if tipo == "requester_manager":
            return db.query(User.id).filter(User.manager_id == yo)
        if tipo == "department_head":
            from app.models.settings import Department
            return db.query(User.id).join(Department, (Department.name == User.department)
                                          & (Department.organization_id == User.organization_id)).filter(
                Department.manager_id == yo)
        from app.models.enterprise import SubcontractorWorker
        return db.query(SubcontractorWorker.subcontractor_id).filter(SubcontractorWorker.user_id == yo)


def _responsables_del_flujo(foto: Optional[str]) -> tuple[list, list]:
    """(responsables de los pasos, [(fase, responsable de escalado)]) de la foto de un flujo."""
    try:
        flujo = json.loads(foto or "{}")
    except (TypeError, ValueError):
        return [], []
    fases = D.fases(flujo)
    return ([p.get("assignee") for f in fases for p in D.pasos(f)],
            [(f.get("key"), (f.get("escalation") or {}).get("to")) for f in fases])


def _en_las_que_intervine(db: Session, actor: Actor) -> set:
    """Expedientes con un paso que decidí, voté o me toca (o decidí) en la bandeja de aprobaciones."""
    from app.models.billing_reports import ApprovalDecision
    from app.models.demanda import DemandStepState
    from app.services.approval_engine.requests import get_pending_for_user
    de_la_bandeja = {req.entity_id for req, _ in get_pending_for_user(db, actor.user, entity_type="demand_step")}
    decididas = db.query(ApprovalDecision.request_id).filter(ApprovalDecision.approver_id == actor.id)
    return {i for (i,) in db.query(DemandStepState.request_id).filter(or_(
        DemandStepState.decided_by == actor.id,
        DemandStepState.votes.contains(str(actor.id), autoescape=True),
        DemandStepState.id.in_(de_la_bandeja or [""]),
        DemandStepState.approval_request_id.in_(decididas))).distinct()}


def ids_visibles(db: Session, actor: Actor, org_id: Optional[str], req_id: Optional[str] = None) -> Optional[set]:
    """Ids que ve `actor` (solo el de `req_id` si se da); `None` = todos (gestiona la demanda)."""
    from app.models.demanda import DemandRequest as R
    if puede_gestionar(actor):
        return None
    if actor.kind != "user":
        return set()
    consulta = db.query(R.id, R.status, R.flow_id, R.flow_version, R.project_id, R.client_id, R.client_user_id,
                        R.requester_user_id, R.created_by_user_id, R.organization_id, R.sla_breached,
                        R.current_phase_key)
    if org_id:
        consulta = consulta.filter(R.organization_id == org_id)
    if req_id:
        consulta = consulta.filter(R.id == req_id)
    filas = consulta.all()
    vistos = {r.id for r in filas if actor.id in (r.requester_user_id, r.created_by_user_id)}
    resto = [r for r in filas if r.id not in vistos and r.status != "draft"]
    if not resto:
        return vistos
    intervine = _en_las_que_intervine(db, actor)
    vistos |= {r.id for r in resto if r.id in intervine}
    resto = [r for r in resto if r.id not in intervine]

    # Una foto por versión de flujo (sin flujo, porque se borró, la suya).
    muestra = {(r.flow_id, r.flow_version) if r.flow_id else r.id: r.id for r in resto}
    fotos = dict(db.query(R.id, R.flow_snapshot).filter(R.id.in_(list(muestra.values()))).all()) if muestra else {}
    flujos = {clave: _responsables_del_flujo(fotos.get(i)) for clave, i in muestra.items()}
    mias = _Responsabilidades(db, actor)
    for r in resto:
        pasos, escalados = flujos[(r.flow_id, r.flow_version) if r.flow_id else r.id]
        if any(mias.de_un_paso(r, a) for a in pasos) or (r.sla_breached and any(
                fase == r.current_phase_key and mias.de_un_paso(r, a) for fase, a in escalados)):
            vistos.add(r.id)
    return vistos


def es_visible(db: Session, actor: Actor, req) -> bool:
    """¿Ve `actor` el expediente? La misma regla que la lista."""
    ids = ids_visibles(db, actor, req.organization_id, req.id)
    return ids is None or req.id in ids
