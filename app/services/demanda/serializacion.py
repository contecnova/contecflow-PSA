"""Cómo sale un expediente por la API (operador y portal).

`resumen` para listas y `detalle` para la ficha. El cliente del portal no ve
comentarios ni documentos internos, ni campos `client_visible: false`, ni las
versiones de los campos internos. Los nombres de tipos, fases, pasos y campos
salen en el idioma de quien pide (con `*_i18n` aparte).
"""
from __future__ import annotations

import json
from typing import Optional

from sqlalchemy.orm import Session

from app.services.demanda import definicion as D
from app.services.demanda.acceso import Actor, puede_gestionar
from app.services.demanda.motor import (acciones_posibles, datos_de, estado_del_plazo, estados_de_la_ronda,
                                        flujo_de, horas_efectivas, jload)
from app.services.formato_regional import idioma_en_curso


def _nombres_de_usuario(db: Session, ids: set) -> dict:
    from app.models.user import User
    ids = {i for i in ids if i}
    if not ids:
        return {}
    return {u.id: u.full_name for u in db.query(User).filter(User.id.in_(ids)).all()}


def cache_de(db: Session, filas: list, idioma: Optional[str] = None) -> dict:
    """Tipos, proyectos y solicitantes de muchos expedientes, de una vez, para `resumen` (PENDIENTE 89)."""
    from app.models.client_portal import ClientUser
    from app.models.demanda import DemandRequestType
    from app.models.project import Project
    from app.models.user import User
    idioma = idioma_en_curso(idioma)
    cache: dict = {}

    def leer(clase: str, ids, columnas, valor) -> None:
        ids = {i for i in ids if i}
        cache.update({(clase, i): None for i in ids})
        if ids:
            cache.update({(clase, f[0]): valor(f) for f in db.query(*columnas).filter(columnas[0].in_(ids))})
    leer("proyecto", (r.project_id for r in filas), (Project.id, Project.name), lambda f: f[1])
    leer("cliente", (r.client_user_id for r in filas), (ClientUser.id, ClientUser.full_name), lambda f: f[1])
    leer("persona", (r.requester_user_id for r in filas if not r.client_user_id), (User.id, User.full_name), lambda f: f[1])
    tipos = {t.id: t for t in db.query(DemandRequestType).filter(
        DemandRequestType.id.in_({r.type_id for r in filas if r.type_id} or {""}))}
    for r in filas:
        cache[("tipo", r.type_id)] = _nombre_del_tipo(tipos.get(r.type_id), r, idioma)
    return cache


def _nombre_del_tipo(t, req, idioma: str) -> str:
    return (D.nombre(jload(t.name_i18n, {}), idioma) or t.name) if t else req.type_key


def resumen(db: Session, req, idioma: Optional[str] = None, cache: Optional[dict] = None) -> dict:
    idioma = idioma_en_curso(idioma)  # PENDIENTE 64: sin idioma, la cadena
    cache = cache if cache is not None else cache_de(db, [req], idioma)
    defn = flujo_de(req)
    f = D.fase(defn, req.current_phase_key) or {}
    solicitante = (cache.get(("cliente", req.client_user_id)) if req.client_user_id
                   else cache.get(("persona", req.requester_user_id)))
    return {"id": req.id, "code": req.code, "title": req.title, "type_key": req.type_key,
            "type_name": cache[("tipo", req.type_id)], "origin": req.origin, "status": req.status,
            "current_phase_key": req.current_phase_key, "current_phase_name": D.nombre(f.get("name"), idioma) or None,
            "project_id": req.project_id, "project_name": cache.get(("proyecto", req.project_id)), "standalone": bool(req.standalone),
            "scope_kind": req.scope_kind, "scope_ref_id": req.scope_ref_id, "requester_name": solicitante,
            "created_at": req.created_at, "submitted_at": req.submitted_at, "sla_due_at": req.sla_due_at,
            "sla_state": estado_del_plazo(req), "closed_at": req.closed_at, "flow_version": req.flow_version}


def _campo_dict(c: dict, idioma: str, editables: list, requeridos: list) -> dict:
    return {"key": c["key"], "label": D.nombre(c.get("label"), idioma), "label_i18n": c.get("label"),
            "type": c.get("type", "text"),
            "options": [{"value": o.get("value"), "label": D.nombre(o.get("label"), idioma)} for o in c.get("options") or []],
            "critical": bool(c.get("critical")), "owner": c.get("owner", "client"),
            "client_visible": c.get("client_visible", True), "editable": c["key"] in editables,
            "required_now": c["key"] in requeridos}


def _estado_de_fase(req, f: dict, i: int, i_actual: int, ultimos: list) -> str:
    """Estado de la fase en la ficha según los pasos de su última ronda."""
    if f["key"] == req.current_phase_key and req.status in ("in_progress", "pending_info", "on_hold"):
        return "current"
    if ultimos and all(s.status in ("approved", "done") for s in ultimos):
        return "done"
    if ultimos and any(s.status == "skipped" for s in ultimos):
        return "skipped"
    if ultimos and any(s.status == "rejected" for s in ultimos):
        return "rejected"
    if i_actual >= 0 and i < i_actual and not ultimos:
        return "skipped"
    return "pending"


def _acciones_del_paso(db: Session, req, actor: Actor, f: dict, p: dict, actuales: list) -> list:
    """Lo que el actor puede decidir en el paso: el operador en la fase actual; el cliente, solo en
    los pasos asignados al solicitante de la fase actual."""
    if f["key"] != req.current_phase_key:
        return []
    if actor.kind != "client" or (p.get("assignee") or {}).get("type") == "requester":
        return acciones_posibles(db, req, actor, f, p, actuales)
    return []


def _paso_dict(p: dict, st, puede: list, cliente: bool, nombres: dict, idioma: str) -> dict:
    item = {"key": p["key"], "name": D.nombre(p.get("name"), idioma), "mode": p.get("mode", "approval"),
            "status": st.status if st else None, "can_decide": bool(puede), "decisions": puede}
    if cliente:
        return item
    asignado = p.get("assignee") or {}
    item.update({"assignee_label": asignado.get("label") or asignado.get("type"),
                 "assignee": p.get("assignee"), "quorum": p.get("quorum", "any")})
    if st:
        item.update({"decided_by_name": nombres.get(st.decided_by), "decided_at": st.decided_at, "note": st.note,
                     "votes": jload(st.votes, []), "approval_request_id": st.approval_request_id})
    else:
        item.update({"decided_by_name": None, "decided_at": None, "note": None, "votes": [],
                     "approval_request_id": None})
    return item


def _fases(db: Session, req, actor: Actor, defn: dict, idioma: str) -> list[dict]:
    """Las fases del flujo con su estado y sus pasos (el cliente solo ve los que puede decidir)."""
    from app.models.demanda import DemandStepState
    cliente = actor.kind == "client"
    estados = db.query(DemandStepState).filter(DemandStepState.request_id == req.id).all()
    nombres = _nombres_de_usuario(db, {s.decided_by for s in estados})
    actuales = estados_de_la_ronda(db, req) if req.current_phase_key else []
    i_actual = D.indice(defn, req.current_phase_key)
    fases = []
    for i, f in enumerate(D.fases(defn)):
        de_la_fase = [s for s in estados if s.phase_key == f["key"]]
        ronda = max((s.round for s in de_la_fase), default=0)
        ultimos = [s for s in de_la_fase if s.round == ronda]
        pasos = []
        for p in D.pasos(f):
            st = next((s for s in ultimos if s.step_key == p["key"]), None)
            puede = _acciones_del_paso(db, req, actor, f, p, actuales)
            pasos.append(_paso_dict(p, st, puede, cliente, nombres, idioma))
        fase = {"key": f["key"], "name": D.nombre(f.get("name"), idioma), "kind": f.get("kind", "approval"),
                "status": _estado_de_fase(req, f, i, i_actual, ultimos), "parallel": bool(f.get("parallel"))}
        if cliente:
            fase["steps"] = [x for x in pasos if x["can_decide"]]
        else:
            es_actual = f["key"] == req.current_phase_key
            fase.update({"steps": pasos, "return_targets": D.destinos_de_devolucion(defn, f),
                         "entered_at": req.phase_entered_at if es_actual else None,
                         "sla_due_at": req.sla_due_at if es_actual else None,
                         "sla_hours": f.get("sla_hours")})
        fases.append(fase)
    return fases


def detalle(db: Session, req, actor: Actor, idioma: Optional[str] = None) -> dict:
    idioma = idioma_en_curso(idioma)  # PENDIENTE 64: sin idioma, la cadena
    from app.models.demanda import DemandComment, DemandFieldVersion, DemandTransition
    from app.services.demanda.expediente import campos_editables, es_solicitante, puede_editar_como_solicitante
    cliente = actor.kind == "client"
    defn = flujo_de(req)
    datos = datos_de(req)
    d = resumen(db, req, idioma)
    editables = campos_editables(db, actor, req)
    actual = D.fase(defn, req.current_phase_key) or {}
    if req.status == "draft":
        requeridos = defn.get("submit_required") or []
    else:
        requeridos = actual.get("required_fields") or []
    visibles = [c for c in D.campos(defn) if not cliente or c.get("client_visible", True)]
    d["flow"] = {"id": req.flow_id, "version": req.flow_version}
    d["data"] = {c["key"]: datos.get(c["key"]) for c in visibles}
    d["fields"] = [_campo_dict(c, idioma, editables, requeridos) for c in visibles]
    d["title_editable"] = "title" in editables
    fases = _fases(db, req, actor, defn, idioma)
    d["phases"] = fases
    transiciones = db.query(DemandTransition).filter(DemandTransition.request_id == req.id) \
        .order_by(DemandTransition.seq).all()
    d["transitions"] = [{"id": t.id, "seq": t.seq, "from_phase": t.from_phase, "to_phase": t.to_phase,
                         "step_key": t.step_key, "decision": t.decision, "to_status": t.to_status,
                         "actor_name": t.actor_name,
                         "actor_kind": "client" if t.actor_client_id else ("user" if t.actor_user_id else "system"),
                         "actor_role": t.actor_role, "justification": t.justification, "is_bypass": bool(t.is_bypass),
                         "created_at": t.created_at} for t in transiciones
                        if not cliente or not t.decision.startswith("vote_")]
    versiones = db.query(DemandFieldVersion).filter(DemandFieldVersion.request_id == req.id) \
        .order_by(DemandFieldVersion.created_at).all()
    claves_visibles = {c["key"] for c in visibles}
    d["field_versions"] = [{"field": v.field, "value": jload(v.value, None), "source": v.source,
                            "phase_key": v.phase_key, "author_name": v.author_name, "note": v.note,
                            "created_at": v.created_at} for v in versiones if v.field in claves_visibles]
    # PENDIENTE 27: documentos del gestor del módulo `demanda` (migración 268), con los nombres de siempre.
    from app.services.demanda.documentos import del_expediente
    docs = del_expediente(db, req)
    d["documents"] = [{"id": x.id, "tag": x.tag, "phase_key": x.phase_key, "file_name": x.file_name, "size": x.size,
                       "mime": x.mime, "uploaded_by_name": x.uploaded_by_name, "is_annex": bool(x.is_annex),
                       "personal_data": bool(x.personal_data), "internal": bool(x.internal),
                       "created_at": x.created_at} for x in docs if not cliente or not x.internal]
    comentarios = db.query(DemandComment).filter(DemandComment.request_id == req.id) \
        .order_by(DemandComment.created_at).all()
    d["comments"] = [{"id": c.id, "body": c.body, "internal": bool(c.internal), "phase_key": c.phase_key,
                      "author_name": c.author_name, "author_kind": "client" if c.author_client_id else "user",
                      "created_at": c.created_at} for c in comentarios if not cliente or not c.internal]
    d["committee"] = {"required": req.committee_required, "date": req.committee_date,
                      "reasons": jload(req.committee_reasons, [])}
    # Sin ids a la vista (30-11-2026): lo creado, también por «código · nombre» (campos *_label).
    # GRC: el cliente solo ve la etiqueta de su proyecto; lo interno (CR, propuesta, acciones), no.
    from app.services.etiquetas_legibles import etiqueta as _etiqueta
    org = getattr(req, "organization_id", None)

    def etiqueta(db_, org_, tipo, ident):
        return None if cliente and tipo != "project" else _etiqueta(db_, org_, tipo, ident)
    tipo_de_accion = {"create_project": "project", "create_change_request": "change_request",
                      "create_portfolio_proposal": "proposal", "create_task": "task", "create_ticket": "ticket"}
    acciones_hechas = jload(req.executed_actions, [])
    for a in acciones_hechas:
        if isinstance(a, dict) and a.get("id"):
            a["label"] = etiqueta(db, org, tipo_de_accion.get(a.get("action")), a.get("id"))
    d["result"] = {"kind": req.result_kind, "project_id": req.result_project_id,
                   "project_label": etiqueta(db, org, "project", req.result_project_id),
                   "change_request_id": req.result_change_request_id,
                   "change_request_label": etiqueta(db, org, "change_request", req.result_change_request_id),
                   "proposal_id": req.result_proposal_id,
                   "proposal_label": etiqueta(db, org, "proposal", req.result_proposal_id),
                   "actions": acciones_hechas}
    d["client_locked"] = bool(req.client_locked)
    d["metrics"] = {"effective_hours": horas_efectivas(req), "paused_hours": round((req.paused_seconds or 0) / 3600, 2)}
    solicitante = es_solicitante(actor, req)
    gestiona = puede_gestionar(actor)
    abierto = req.status not in ("approved", "rejected", "withdrawn", "done")
    d["actions"] = {
        "can_edit_fields": bool(editables), "can_submit": (req.status == "draft" and (solicitante or (
            actor.kind == "user" and req.created_by_user_id == actor.id))) or (req.status == "pending_info" and (
                solicitante or gestiona)),
        "can_comment": True, "can_upload": abierto or req.status == "approved", "can_withdraw": solicitante and abierto,
        "can_schedule_committee": (not cliente and gestiona and actual.get("kind") == "committee"
                                   and req.status in ("in_progress", "on_hold")),
        "can_generate_summary": not cliente and gestiona and req.status != "draft",
        "can_execute": not cliente and gestiona and req.status == "approved" and not req.result_kind,
        "execution_modes": defn.get("execution") or list(D.MODOS_DE_EJECUCION),
        "client_editable_phase": puede_editar_como_solicitante(req) if solicitante else False,
    }
    if cliente:
        pedido = next((t for t in reversed(transiciones) if t.decision == "request_info"), None)
        d["info_request"] = pedido.justification if pedido and req.status == "pending_info" else None
    return d


def cargar_json(texto) -> dict:
    try:
        return json.loads(texto) if texto else {}
    except ValueError:
        return {}
