"""Valores de los campos dinámicos de cada ticket.

Auditorías F7 (30-11-2026, docs/AUDITORIAS.md §16): los valores viven en el motor de formularios
común: el envío `frm_envios` del ticket (`origen_tipo = ticket`, MISMO id que el ticket), respondido
con la versión vigente de los campos dinámicos de la empresa y evaluado con la evaluación común
(`evaluar`, con el tipo, el impacto y la urgencia del ticket como contexto de las condiciones). Antes
era un ajuste por ticket en `app_settings` (`sd.ticket.dynamic_fields.<ticket>`); la migración 242 los
copió (mismos valores, comprobados) y borró esas filas. Un ticket sin empresa (no debería haberlos)
sigue en el ajuste, como antes. La forma de siempre (`{id del campo: valor}`) no cambia.
"""
from __future__ import annotations
import logging

import json
from sqlalchemy.orm import Session

from app.models.settings import AppSetting

ORIGEN_FRM = "ticket"
_CONTEXTO = ("ticket_type", "impact", "urgency", "priority", "category", "service_item_id", "client_id")


def _key(ticket_id: str) -> str:
    return f"sd.ticket.dynamic_fields.{ticket_id}"


def _ticket(db: Session, ticket_id: str):
    # tenant: el ticket es el que se acaba de guardar en la sesión de su empresa (solo se leen sus campos).
    from app.models.service_desk import Ticket
    return db.query(Ticket).filter(Ticket.id == ticket_id).first()


def _org_del_ticket(db: Session, ticket_id: str):
    """La organizacion del ticket. Revision multitenant 2026-11: el ajuste se
    guardaba con organizacion vacia (= global) y los campos de un ticket salian
    en los ajustes generales de todas las empresas."""
    from app.models.service_desk import Ticket
    fila = db.query(Ticket.organization_id).filter(Ticket.id == ticket_id).first()
    return fila[0] if fila else None


def version_de_la_empresa(db: Session, org):
    """(versión vigente, definición) de los campos dinámicos de la empresa en el motor común."""
    from app.models.formularios import FrmPlantilla
    from app.services.formularios import modulos
    p = (db.query(FrmPlantilla).filter(FrmPlantilla.organization_id == org, FrmPlantilla.uso == "service_desk")
         .order_by(FrmPlantilla.created_at).first()) if org else None
    if p is None:
        return None, {"secciones": []}
    v = modulos.vigente(db, p)
    return v, modulos.definicion(db, v)


def contexto_del_ticket(ticket) -> dict:
    """Los campos del ticket a los que se refieren las condiciones (`visible_when`)."""
    salida = {}
    for k in _CONTEXTO:
        v = getattr(ticket, k, None)
        salida[k] = getattr(v, "value", v)
    return salida


def save_ticket_dynamic_fields(db: Session, ticket_id: str, fields: dict | None) -> None:
    payload = fields or {}
    org = _org_del_ticket(db, ticket_id)
    if org:
        from app.services.formularios import adaptadores, modulos
        version, definicion = version_de_la_empresa(db, org)
        ticket = _ticket(db, ticket_id)
        modulos.guardar_envio(db, org, uso="service_desk", origen_tipo=ORIGEN_FRM, origen_id=ticket_id,
                              version=version, respuestas=adaptadores.campos_respuestas(definicion, payload),
                              contexto=contexto_del_ticket(ticket) if ticket is not None else None,
                              estado="enviado", definicion_=definicion)
        # Sin autoflush en la sesión: `build_internal_ticket` cumple la petición justo
        # después (`alm_integracion.catalogo.registrar` lee estos campos con
        # `get_ticket_dynamic_fields`); `guardar_envio` ya hace flush.
        return
    try:
        serialized = json.dumps(payload, ensure_ascii=False)
    except Exception:
        logging.getLogger(__name__).debug("save_ticket_dynamic_fields: excepcion ignorada", exc_info=True)
        serialized = "{}"
    key = _key(ticket_id)
    row = db.query(AppSetting).filter(AppSetting.key == key, AppSetting.organization_id == org).first()
    if row:
        row.value = serialized
        row.description = "Service Desk dynamic fields for ticket"
    else:
        db.add(AppSetting(key=key, organization_id=org, value=serialized,
                          description="Service Desk dynamic fields for ticket"))
    db.flush()


def _decodificar(valor) -> dict:
    if not valor:
        return {}
    try:
        data = json.loads(valor)
        return data if isinstance(data, dict) else {}
    except Exception:
        logging.getLogger(__name__).debug("get_ticket_dynamic_fields: excepcion ignorada", exc_info=True)
        return {}


def _desde_envio(db: Session, e) -> dict:
    from app.services.formularios import adaptadores, modulos
    return adaptadores.campos_desde_respuestas(modulos.definicion_de_envio(db, e), e.respuestas)


def get_ticket_dynamic_fields(db: Session, ticket_id: str) -> dict:
    from app.services.formularios import modulos
    org = _org_del_ticket(db, ticket_id)
    e = modulos.envio(db, org, ORIGEN_FRM, ticket_id) if org else None
    if e is not None:
        return _desde_envio(db, e)
    row = db.query(AppSetting).filter(AppSetting.key == _key(ticket_id), AppSetting.organization_id == org).first()
    return _decodificar(row.value if row else None)


def get_tickets_dynamic_fields(db: Session, tickets) -> dict:
    """``{ticket_id: campos}`` de varios tickets ya cargados, en pocas consultas (sin N+1).

    Segunda auditoria 2026-11 (N+1): el listado llamaba a ``get_ticket_dynamic_fields`` por fila.
    F7: primero los envíos del motor (una consulta); lo que no esté, del ajuste antiguo (otra).
    """
    if not tickets:
        return {}
    from app.services.formularios import modulos
    org_de = {t.id: t.organization_id for t in tickets}
    resultado = {i: {} for i in org_de}
    envios = modulos.envios(db, ORIGEN_FRM, list(org_de))
    for tid, e in envios.items():
        if e.organization_id == org_de.get(tid):
            resultado[tid] = _desde_envio(db, e)
    faltan = [i for i in org_de if i not in envios]
    if faltan:
        filas = db.query(AppSetting.key, AppSetting.organization_id, AppSetting.value).filter(
            AppSetting.key.in_([_key(i) for i in faltan])).all()
        prefijo = len(_key(""))
        for clave, org, valor in filas:
            tid = clave[prefijo:]
            if tid in org_de and org == org_de[tid]:
                resultado[tid] = _decodificar(valor)
    return resultado
