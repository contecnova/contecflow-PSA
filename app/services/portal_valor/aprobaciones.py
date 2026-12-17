"""Bandeja de aprobaciones del cliente con firma (PENDIENTE 76, bloque 2; docs/portal/PORTAL_DE_VALOR.md §4).

Lo que el equipo pide aprobar al cliente (presupuesto, cambio de alcance, hito, acta, pase a producción) es una ficha
`APC-` (`portal_aprobaciones`) con su solicitud en el **motor común de aprobaciones** (`approval_engine`, tipo
`portal_aprobacion`). El flujo por defecto tiene un único paso con aprobador `cliente` (`approval_engine/externo.py`);
la empresa puede diseñar otros (p. ej. una revisión interna antes, o dos firmas del cliente) en el diseñador de
siempre. La decisión del cliente:

- la toma un usuario del portal de esa empresa cliente con `can_approve_deliverables`, desde el móvil;
- queda **firmada**: nombre y cargo que escribe, fecha, IP, agente y la huella SHA-256 de lo que aprobó (`firma`);
  si la aprobación lleva documento, además un sobre de firma `manual` del módulo de firma electrónica con su evidencia;
- vuelve a la ficha (`fuentes.aplicar` → `aplicar_decision`), avisa al equipo y deja rastro en la cadena HMAC.
"""
from __future__ import annotations

import hashlib
import json
from types import SimpleNamespace
from typing import Optional

from app.core.codigos_de_error import error
from app.core.errores import ErrorDeDominio
from app.services.portal_valor import comun

TIPO_DE_ENTIDAD = "portal_aprobacion"


# ── Flujo por defecto ───────────────────────────────────────────────────────────────────────────────────────────────
def asegurar_flujo(db, org: str) -> None:
    """Si la empresa no tiene flujo activo para `portal_aprobacion`, crea el de un paso del cliente."""
    from app.models.billing_reports import ApprovalStep, ApprovalWorkflow
    from app.services.formato_regional import idioma_de_salida
    from app.services.textos_de_salida import texto
    hay = db.query(ApprovalWorkflow.id).filter(ApprovalWorkflow.organization_id == org,
                                               ApprovalWorkflow.entity_type == TIPO_DE_ENTIDAD,
                                               ApprovalWorkflow.is_active.is_(True)).first()
    if hay:
        return
    idioma = idioma_de_salida(db, org_id=org)
    wf = ApprovalWorkflow(organization_id=org, name=texto("pv.flujo.nombre", idioma), entity_type=TIPO_DE_ENTIDAD,
                          description=texto("pv.flujo.descripcion", idioma), is_active=True, is_default=True)
    db.add(wf)
    db.flush()
    db.add(ApprovalStep(organization_id=org, workflow_id=wf.id, step_order=1, name=texto("pv.flujo.paso", idioma),
                        approver_type="cliente", timeout_hours=24 * 14, on_timeout="escalate"))
    db.flush()


# ── Ficha ───────────────────────────────────────────────────────────────────────────────────────────────────────────
def _huella(a) -> str:
    """SHA-256 de lo que se aprueba (lo que el cliente ve), para la evidencia de la firma."""
    base = {"codigo": a.codigo, "tipo": a.tipo, "titulo": a.titulo, "descripcion": a.descripcion or "",
            "importe": comun.num(a.importe), "moneda": a.moneda, "documento_id": a.documento_id}
    return hashlib.sha256(json.dumps(base, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def ver(db, a, proyectos: Optional[dict] = None, *, para_cliente: bool = True, con_importe: bool = True) -> dict:
    proyectos = proyectos if proyectos is not None else comun.nombres_de_proyectos(db, a.organization_id,
                                                                                 [a.project_id])
    firma = dict(a.firma or {})
    if para_cliente:
        firma.pop("ip", None)
        firma.pop("agente", None)
    d = {"codigo": a.codigo, "tipo": a.tipo, "titulo": a.titulo, "descripcion": a.descripcion,
         "importe": comun.num(a.importe) if con_importe else None, "moneda": a.moneda,
         "estado": a.estado, "fecha_limite": comun.iso(a.fecha_limite), "creada": comun.iso(a.created_at),
         "decidida": comun.iso(a.decidido_at), "nota": a.nota_decision, "firma": firma or None,
         "proyecto": proyectos.get(a.project_id), "con_documento": bool(a.documento_id)}
    return d


def _de_la_empresa(db, org: str, codigo: str):
    from app.models.portal_valor import AprobacionDelCliente as A
    a = db.query(A).filter(A.organization_id == org, A.codigo == codigo).first()
    if a is None:
        raise error(404, "no_encontrado", que="solicitud")
    return a


# ── Lado del equipo ─────────────────────────────────────────────────────────────────────────────────────────────────
def crear(db, user, datos: dict) -> dict:
    """El equipo pide una aprobación al cliente: ficha + solicitud del motor (en la misma transacción)."""
    from app.models.portal_valor import TIPOS_DE_APROBACION, AprobacionDelCliente as A
    from app.models.project import Project
    from app.schemas.approvals import ApprovalRequestIn
    from app.services.approval_engine.requests import create_approval_request
    from app.services.audit import audit_log
    from app.services.fde.comun import exigir_cuenta
    org = user.organization_id
    client_id = datos["client_id"]
    exigir_cuenta(db, user, client_id)
    if datos.get("tipo") not in TIPOS_DE_APROBACION:
        raise error(422, "valor_no_valido", campo="tipo")
    project_id = None
    if datos.get("proyecto"):
        p = db.query(Project).filter(Project.organization_id == org, Project.client_id == client_id,
                                     Project.code == datos["proyecto"]).first()
        if p is None:
            raise error(404, "no_encontrado", que="proyecto")
        project_id = p.id
    asegurar_flujo(db, org)
    a = A(organization_id=org, codigo=comun.codigo_nuevo(db, "portal_aprobacion", org), client_id=client_id,
          project_id=project_id, tipo=datos["tipo"], titulo=datos["titulo"].strip(),
          descripcion=(datos.get("descripcion") or "").strip() or None, importe=datos.get("importe"),
          moneda=datos.get("moneda"), fecha_limite=datos.get("fecha_limite"), solicitado_por=user.id,
          estado="pendiente")
    db.add(a)
    db.flush()
    contexto = {"client_id": client_id, "amount": comun.num(a.importe), "currency": a.moneda, "category": a.tipo,
                "project_id": project_id}
    salida = create_approval_request(
        ApprovalRequestIn(entity_type=TIPO_DE_ENTIDAD, entity_id=a.id, entity_summary=f"{a.codigo} · {a.titulo}"[:500],
                          context={k: v for k, v in contexto.items() if v is not None}),
        db, user, confirmar=False, de_confianza=True)
    a.approval_request_id = (salida or {}).get("id") if isinstance(salida, dict) else getattr(salida, "id", None)
    audit_log(db, user, "create", TIPO_DE_ENTIDAD, a.id, a.codigo,
              new_values={"tipo": a.tipo, "titulo": a.titulo, "importe": comun.num(a.importe)})
    db.commit()
    return ver(db, a, para_cliente=False)


def retirar(db, user, codigo: str) -> dict:
    from app.services.approval_engine import fuentes
    from app.services.audit import audit_log
    from app.services.fde.comun import exigir_cuenta
    a = _de_la_empresa(db, user.organization_id, codigo)
    exigir_cuenta(db, user, a.client_id)
    if a.estado != "pendiente":
        raise error(409, "estado_no_valido_valor", estado=a.estado)
    a.estado = "retirada"
    fuentes.cerrar(db, TIPO_DE_ENTIDAD, a.id, "cancelled", "retirada")
    audit_log(db, user, "cancel", TIPO_DE_ENTIDAD, a.id, a.codigo, new_values={"estado": "retirada"})
    db.commit()
    return ver(db, a, para_cliente=False)


def listar_del_equipo(db, user, client_id: Optional[str] = None, estado: Optional[str] = None) -> list[dict]:
    from app.models.clients import Client
    from app.models.portal_valor import AprobacionDelCliente as A
    from app.services.fde.comun import clientes_visibles
    q = db.query(A).filter(A.organization_id == user.organization_id)
    visibles = clientes_visibles(db, user)
    if visibles is not None:
        q = q.filter(A.client_id.in_(visibles or {""}))
    if client_id:
        q = q.filter(A.client_id == client_id)
    if estado:
        q = q.filter(A.estado == estado)
    filas = q.order_by(A.created_at.desc()).limit(500).all()
    proyectos = comun.nombres_de_proyectos(db, user.organization_id, [a.project_id for a in filas])
    clientes = dict(db.query(Client.id, Client.name).filter(Client.organization_id == user.organization_id,
                                                            Client.id.in_({a.client_id for a in filas} or {""})))
    return [{"id": a.id, **ver(db, a, proyectos, para_cliente=False), "cliente": clientes.get(a.client_id)} for a in filas]


# ── Decisión (motor → ficha) ────────────────────────────────────────────────────────────────────────────────────────
def aplicar_decision(db, req, aprobado: bool, nota: Optional[str], actor) -> None:
    """Decisión final del motor sobre la ficha (`fuentes._APLICAR["portal_aprobacion"]`). No confirma."""
    from app.models.client_portal import ClientUser
    from app.models.portal_valor import AprobacionDelCliente as A
    a = db.query(A).filter(A.id == req.entity_id, A.organization_id == req.organization_id).first()
    if a is None or a.estado != "pendiente":
        return
    a.estado = "aprobada" if aprobado else "rechazada"
    a.decidido_at, a.nota_decision = comun.ahora(), nota
    if isinstance(actor, ClientUser):
        a.decidido_por_client_user_id = actor.id


# ── Lado del cliente ────────────────────────────────────────────────────────────────────────────────────────────────
def listar_del_cliente(db, cliente, estado: Optional[str] = None) -> list[dict]:
    from app.models.portal_valor import AprobacionDelCliente as A
    client_id = comun.cliente_de(db, cliente)
    q = db.query(A).filter(A.organization_id == cliente.organization_id, A.client_id == client_id)
    if estado:
        q = q.filter(A.estado == estado)
    filas = q.order_by(A.estado != "pendiente", A.created_at.desc()).limit(200).all()
    proyectos = comun.nombres_de_proyectos(db, cliente.organization_id, [a.project_id for a in filas])
    importe = bool(getattr(cliente, "can_view_budget", False))
    return [{**ver(db, a, proyectos, con_importe=importe),
             "puede_decidir": a.estado == "pendiente" and bool(cliente.can_approve_deliverables)} for a in filas]


def pendientes_del_cliente(db, cliente) -> int:
    from app.models.portal_valor import AprobacionDelCliente as A
    try:
        client_id = comun.cliente_de(db, cliente)
    except ErrorDeDominio:  # 403 portal_sin_cliente: sin empresa cliente no tiene nada pendiente
        return 0
    return db.query(A).filter(A.organization_id == cliente.organization_id, A.client_id == client_id,
                              A.estado == "pendiente").count()


def _sobre_firmado(db, a, cliente, evidencia: dict) -> Optional[str]:
    """Con documento: sobre `manual` de firma electrónica firmado por el cliente, con su evidencia."""
    from app.models.esign import ESignProvider, ESignStatus
    from app.services import esign_service
    firmante = SimpleNamespace(name=evidencia["nombre"], email=cliente.email, routing_order=1, user_id=None)
    sobre = esign_service.create_envelope(
        db, document_id=a.documento_id, created_by_id=a.solicitado_por, provider=ESignProvider.manual,
        subject=f"{a.codigo} · {a.titulo}"[:255], message=None, expires_days=1, signers=[firmante],
        provider_result={"status": ESignStatus.sent})
    firma = esign_service.get_signers_for_envelope(db, sobre.id)[0]
    esign_service.mark_signer_signed(db, firma, sobre, None, {**evidencia, "portal": True})
    return sobre.id


def decidir(db, cliente, codigo: str, decision: str, nota: Optional[str], nombre: str, cargo: Optional[str],
            ip: Optional[str], agente: Optional[str]) -> dict:
    """El cliente aprueba o rechaza, firmando. Pasa por el motor (`externo.decidir_como_cliente`)."""
    from app.models.billing_reports import ApprovalRequest
    from app.services.approval_engine.externo import decidir_como_cliente
    comun.exigir(cliente, "can_approve_deliverables")
    client_id = comun.cliente_de(db, cliente)
    a = _de_la_empresa(db, cliente.organization_id, codigo)
    if a.client_id != client_id:
        raise error(404, "no_encontrado", que="solicitud")
    if a.estado != "pendiente":
        raise error(409, "estado_no_valido_valor", estado=a.estado)
    if not (nombre or "").strip():
        raise error(422, "campo_obligatorio", campo="nombre")
    req = db.query(ApprovalRequest).filter(ApprovalRequest.id == a.approval_request_id,
                                           ApprovalRequest.organization_id == cliente.organization_id).first()
    if req is None:
        raise error(409, "portal_aprobacion_no_es_del_cliente")
    motor = {"aprobar": "approved", "rechazar": "rejected"}.get(decision)
    if motor is None:
        raise error(422, "valor_no_valido", campo="decision")
    evidencia = {"nombre": nombre.strip()[:200], "cargo": (cargo or "").strip()[:120] or None,
                 "email": cliente.email, "decision": decision, "fecha": comun.iso(comun.ahora()),
                 "ip": (ip or "")[:64] or None, "agente": (agente or "")[:300] or None, "sha256": _huella(a)}
    decidir_como_cliente(db, req, cliente, client_id, motor, nota)
    a.firma = evidencia
    if a.documento_id:
        try:
            a.esign_envelope_id = _sobre_firmado(db, a, cliente, evidencia)
        except Exception:
            import logging
            logging.getLogger(__name__).warning("aprobación %s: sin sobre de firma", a.codigo, exc_info=True)
    db.flush()
    comun.auditar_cliente(db, cliente, "approve" if decision == "aprobar" else "reject", TIPO_DE_ENTIDAD, a.id,
                          a.codigo, {"decision": decision, "estado": a.estado, "firma": evidencia})
    _avisar_al_equipo(db, a, decision)
    db.commit()
    return {**ver(db, a), "puede_decidir": a.estado == "pendiente"}


def _avisar_al_equipo(db, a, decision: str) -> None:
    """Campana de quien la pidió, en su idioma."""
    import uuid
    from app.models.enterprise import Notification, NotificationType
    from app.services.notifications import texto_de_aviso
    if not a.solicitado_por:
        return
    clave = "pv.equipo.aprobada" if decision == "aprobar" else "pv.equipo.rechazada"
    titulo, cuerpo = texto_de_aviso(db, a.solicitado_por,
                                    {"titulo": f"{clave}.titulo", "cuerpo": f"{clave}.cuerpo",
                                     "params": {"resumen": f"{a.codigo} · {a.titulo}"}},
                                    a.codigo, a.titulo)
    db.add(Notification(id=str(uuid.uuid4()), user_id=a.solicitado_por, type=NotificationType.system,
                        title=titulo, body=cuerpo, resource=TIPO_DE_ENTIDAD, resource_id=a.id))
