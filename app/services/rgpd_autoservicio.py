"""Autoservicio RGPD: la persona pide sus derechos y ve en qué estado están (04-12-2026).

El registro único sigue siendo `gdpr_requests` (`app.models.cab.GDPRRequest`) y la
tramitación sigue siendo de quien administre el RGPD: aquí NADA se aprueba ni se
ejecuta, solo se da de alta, se consulta y, ya completada una de acceso o
portabilidad, se descarga la copia.

Dos tipos de interesado:

- **Persona de la aplicación** (empleado, subcontratado...): el alta pasa por
  `cab_service.gdpr.create_gdpr_request`, el alta canónica, con la persona fijada
  desde su sesión.
- **Contacto del portal de clientes** (`ClientUser`, sin fila en `users`): no puede
  ser `requestor_id` (apunta a `users`), así que el alta escribe la misma fila con
  `subject_email` = su correo y sin solicitante; el plazo es el mismo
  (`COMPLIANCE_GDPR_MAX_DAYS`). La tramitación del administrador lo reconoce por
  correo (`datos_personales_de_contactos`).

El sujeto NUNCA viene del cuerpo de la petición. Solo se listan y descargan las
solicitudes del propio sujeto, siempre dentro de su empresa.
"""
from __future__ import annotations

import logging

from types import SimpleNamespace
from typing import Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.codigos_de_error import error
from app.models.cab import GDPRRequest, GDPRRequestStatus, GDPRRequestType
from app.services.audit import audit_log

#: Derechos que la persona puede pedir sobre sí misma (RGPD arts. 15 a 18 y 20).
TIPOS_PEDIBLES = ("access", "portability", "rectification", "erasure", "restriction")

#: Qué hay que contar para pedirlo: la rectificación sin decir qué corregir no se puede tramitar.
_LARGO_MINIMO_RECTIFICACION = 5
_ABIERTAS = (GDPRRequestStatus.pending, GDPRRequestStatus.processing)


def _tipo_valido(valor: str) -> GDPRRequestType:
    """El tipo como enum; `restriction` puede no existir aún en el enum (otro frente lo añade)."""
    if valor not in TIPOS_PEDIBLES:
        raise error(422, "rgpd_tipo_no_soportado", tipo=valor)
    try:
        return GDPRRequestType(valor)
    except ValueError:
        raise error(422, "rgpd_tipo_no_soportado", tipo=valor)


def _notas(tipo: GDPRRequestType, notas: Optional[str]) -> Optional[str]:
    notas = (notas or "").strip() or None
    if tipo == GDPRRequestType.rectification and (notas is None or len(notas) < _LARGO_MINIMO_RECTIFICACION):
        raise error(422, "rgpd_rectificacion_sin_texto")
    return notas


def _propias(db: Session, sujeto):
    """Consulta de las solicitudes DEL sujeto (de su empresa), según sea persona o contacto del portal."""
    q = db.query(GDPRRequest).filter(GDPRRequest.organization_id == sujeto.organization_id)
    if _es_contacto_del_portal(sujeto):
        return q.filter(GDPRRequest.subject_user_id.is_(None),
                        func.lower(GDPRRequest.subject_email) == (sujeto.email or "").strip().lower())
    return q.filter(GDPRRequest.subject_user_id == sujeto.id)


def _es_contacto_del_portal(sujeto) -> bool:
    from app.models.client_portal import ClientUser
    return isinstance(sujeto, ClientUser)


def _con_copia(req: GDPRRequest) -> bool:
    from app.services.cab_service.gdpr import _CON_COPIA, _tipo
    return _tipo(req) in _CON_COPIA and req.status == GDPRRequestStatus.completed and bool(req.export_data)


def _ficha(db: Session, req: GDPRRequest) -> dict:
    from app.services.cab_service.gdpr import _copia_caducada
    return {
        "id": req.id,  # solo para pedir la copia; la pantalla no lo muestra
        "request_type": getattr(req.request_type, "value", req.request_type),
        "status": getattr(req.status, "value", req.status),
        "notes": req.notes,
        "deadline": str(req.deadline) if req.deadline else None,
        "created_at": str(req.created_at)[:10] if req.created_at else None,
        "completed_at": str(req.completed_at)[:10] if req.completed_at else None,
        "has_export": _con_copia(req) and not _copia_caducada(db, req),
    }


def listar(db: Session, sujeto) -> list[dict]:
    filas = _propias(db, sujeto).order_by(GDPRRequest.created_at.desc(), GDPRRequest.id).all()
    return [_ficha(db, r) for r in filas]


def _exigir_sin_abierta(db: Session, sujeto, tipo: GDPRRequestType) -> None:
    if _propias(db, sujeto).filter(GDPRRequest.request_type == tipo, GDPRRequest.status.in_(_ABIERTAS)).first():
        raise error(409, "rgpd_solicitud_abierta")


def pedir(db: Session, sujeto, tipo_pedido: str, notas: Optional[str]) -> dict:
    """Alta de una solicitud sobre el propio sujeto. Pendiente hasta que la tramite el administrador."""
    tipo = _tipo_valido(tipo_pedido)
    notas = _notas(tipo, notas)
    _exigir_sin_abierta(db, sujeto, tipo)
    if _es_contacto_del_portal(sujeto):
        return _pedir_como_contacto(db, sujeto, tipo, notas)
    from app.services.cab_service.gdpr import create_gdpr_request
    payload = SimpleNamespace(request_type=tipo, subject_user_id=sujeto.id, subject_email=None, notes=notas)
    res = create_gdpr_request(payload, sujeto, db)
    _avisar_a_administradores(db, sujeto.organization_id, tipo)
    return res


def _pedir_como_contacto(db: Session, contacto, tipo: GDPRRequestType, notas: Optional[str]) -> dict:
    from datetime import timedelta
    from app.core import timeutil
    from app.services.cab_service.gdpr import _plazo
    org = contacto.organization_id
    plazo = timeutil.today() + timedelta(days=_plazo(db, org))
    req = GDPRRequest(organization_id=org, request_type=tipo, subject_user_id=None,
                      subject_email=(contacto.email or "").strip(), requestor_id=None,
                      notes=notas, deadline=plazo)
    db.add(req)
    db.flush()
    audit_log(db, None, "GDPR_REQUEST", "client_user", contacto.id, contacto.email,
              new_values={"type": tipo.value, "self_service": True, "portal": True},
              organization_id=org, user_name=contacto.full_name)
    db.commit()
    _avisar_a_administradores(db, org, tipo)
    return {"ok": True, "id": req.id, "deadline": str(plazo)}


def copia_propia(db: Session, solicitud_id: str, sujeto) -> dict:
    """La copia de una solicitud de acceso o portabilidad COMPLETADA del propio sujeto (auditada)."""
    from app.services.cab_service.gdpr import _copia_caducada, _leer_copia, _tipo, _ttl_de_copia
    req = _propias(db, sujeto).filter(GDPRRequest.id == solicitud_id).first()
    if req is None:
        raise error(404, "no_encontrado", detail="Solicitud no encontrada", que="solicitud")
    if not _con_copia(req):
        raise error(404, "rgpd_sin_copia")
    if _copia_caducada(db, req):
        req.export_data = None
        db.commit()
        raise error(410, "rgpd_copia_caducada", dias=_ttl_de_copia(db, req.organization_id))
    if _es_contacto_del_portal(sujeto):
        audit_log(db, None, "EXPORT", "gdpr_request", req.id, "gdpr export", metadata={"type": _tipo(req).value, "self_service": True},
                  organization_id=req.organization_id, user_name=sujeto.full_name)
    else:
        audit_log(db, sujeto, "EXPORT", "gdpr_request", req.id, "gdpr export",
                  metadata={"type": _tipo(req).value, "self_service": True})
    db.commit()
    return _leer_copia(req)


# PENDIENTE 7 (04-12-2026): la solicitud del interesado avisa a los administradores de la empresa (antes solo
# aparecía en su pestaña RGPD y el plazo legal corría sin que nadie lo supiera).
logger = logging.getLogger(__name__)

TEXTOS = {
    "rgpd.aviso.titulo": {"es": "Nueva solicitud RGPD", "en": "New GDPR request", "zh": "新的 GDPR 请求"},
    "rgpd.aviso.nueva": {"es": "Una persona ha pedido «{tipo}» sobre sus datos. Tramítala antes del plazo legal.",
                         "en": "A person has requested «{tipo}» about their data. Process it before the legal deadline.",
                         "zh": "有人就其个人数据提出了「{tipo}」请求。请在法定期限前处理。"},
}


def _registrar_textos() -> None:
    from app.services import textos_de_salida
    for clave, valor in TEXTOS.items():
        textos_de_salida.TEXTOS.setdefault(clave, valor)


_registrar_textos()


def _avisar_a_administradores(db: Session, org, tipo: GDPRRequestType) -> None:
    """Aviso a los administradores activos de la empresa. Nunca rompe el alta."""
    try:
        from app.services.notifications import notify_role
        from app.services.textos_de_salida import texto
        from app.services.formato_regional import IDIOMA_DE_RESPALDO
        # Respaldo en el idioma de la instalación; cada administrador lo recibe en el suyo (`aviso`).
        notify_role(db, "admin", "system", texto("rgpd.aviso.titulo", IDIOMA_DE_RESPALDO),
                    texto("rgpd.aviso.nueva", IDIOMA_DE_RESPALDO, tipo=tipo.value), resource="gdpr_request",
                    action_url="/settings/enterprise?tab=gdpr", organization_id=org,
                    aviso={"titulo": "rgpd.aviso.titulo", "cuerpo": "rgpd.aviso.nueva", "params": {"tipo": tipo.value}})
    except Exception:
        logger.warning("aviso de solicitud RGPD no enviado (org=%s)", org, exc_info=True)
