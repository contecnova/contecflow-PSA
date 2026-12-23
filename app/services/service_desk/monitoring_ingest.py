"""Entrada de alertas de monitorizacion: de una alerta a una incidencia.

Auditoria 2026-11: no habia entrada de alertas. La «correlacion de alertas»
agrupaba tickets ya abiertos; nada convertia una alerta de Prometheus, Zabbix
o Datadog en incidencia. Ahora:

- una alerta nueva abre una incidencia (prioridad segun su gravedad,
  `SD_EVENT_SEVERITY_MAP`; enlazada al CI si su codigo o nombre casa);
- la misma alerta mientras sigue abierta solo suma repeticiones;
- al recuperarse se anota en la incidencia y, si nadie la ha tocado y
  `SD_EVENT_AUTO_RESOLVE` lo permite, se resuelve sola.

Formatos: el de Alertmanager (`{"alerts": [...]}`) y uno generico
(`{"key", "status", "severity", "title", "description", "ci"}`, o una lista).
La organizacion sale del token (`X-Contecflow-Event-Token`), que se guarda en
Credenciales > «Monitoring alerts».
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.models.service_desk._enums import ESTADOS_DE_TICKET_ABIERTOS
from app.models.service_desk import ConfigurationItem, MonitoringAlert, Ticket, TicketComment
from app.services import settings_service as _ss
from app.services.service_desk.ticket_events import como_organizacion
from app.core.codigos_de_error import error
from app.services.webhooks_entrantes.firma import verificar_token
from app.services.textos_de_salida import texto_para
from app.db.session import exigir_organizacion_activa, sin_filtro_de_tenant
from app.models.settings import IntegrationCredential
from app.schemas.service_desk import TicketUpdateIn
from app.services.git_service import unica_empresa
from app.services.integration_credentials_service import _field_spec, _resolve_value
from app.services.service_desk.ticket_update_service import apply_ticket_update

logger = logging.getLogger(__name__)

_ABIERTOS = ESTADOS_DE_TICKET_ABIERTOS


@dataclass
class Alerta:
    clave: str
    estado: str                  # firing | resolved
    gravedad: Optional[str]
    titulo: str
    descripcion: Optional[str]
    ci: Optional[str]


# ── Organizacion por token ───────────────────────────────────────────────────

def token_de_cabeceras(propia: Optional[str], authorization: Optional[str]) -> Optional[str]:
    """El token del evento: `X-Contecflow-Event-Token` o, si no viene, `Authorization: Bearer`.

    PENDIENTE 47: Alertmanager (`webhook_configs[].http_config.authorization`) solo sabe
    mandar `Authorization: <tipo> <credencial>`; con eso no hace falta `http_headers`.
    """
    if propia:
        return propia
    tipo, _, valor = (authorization or "").partition(" ")
    return (valor.strip() or None) if tipo.lower() == "bearer" else None


def organizacion_del_token(db: Session, token: Optional[str]) -> Optional[str]:
    """La organizacion cuyo token de monitorizacion es este. 403 si ninguna."""

    if not token:
        raise error(403, "token_requerido", detail="Falta X-Contecflow-Event-Token")
    campo = _field_spec("monitoring", "ingest_token")
    with sin_filtro_de_tenant(db):
        filas = db.query(IntegrationCredential).filter(
            IntegrationCredential.provider == "monitoring", IntegrationCredential.key == "ingest_token").all()
    for fila in filas:
        # 29-11-2026 (revisión multitenant): solo el valor de la PROPIA fila.
        # `_resolve_value` cae al token del entorno cuando la fila está vacía: el
        # token global autenticaba como la empresa B si B tenía la fila sin valor. El
        # del entorno solo vale en la fila global (y esa exige una sola empresa).
        propio = bool(fila.value_encrypted or fila.value)
        valor = _resolve_value(fila, campo) if (propio or fila.organization_id is None) else None
        if valor and verificar_token(str(valor), token):   # D-17: verificación común
            return _empresa_de_la_alerta(db, fila.organization_id)
    raise error(403, "token_no_valido", detail="Token de monitorización inválido")


def _empresa_de_la_alerta(db: Session, org_id: Optional[str]) -> str:
    """La empresa a la que van las alertas del token.

    Revision multitenant 2026-11b: un token GLOBAL (sin empresa) devolvia None
    y el proceso corria sin filtro: la deduplicacion casaba alertas abiertas de
    cualquier empresa y los tickets nuevos quedaban sin ella. Con una sola
    empresa activa es esa; con varias, el token tiene que ser de una. Y una
    empresa desactivada no recibe alertas.
    """
    if org_id is None:
        org_id = unica_empresa(db)
        if org_id is None:
            raise error(403, "monitorizacion_token_global_varias_empresas")
    exigir_organizacion_activa(db, org_id)
    return org_id


# ── Formatos ─────────────────────────────────────────────────────────────────

def leer(payload) -> list[Alerta]:
    """Alertmanager o el formato generico (un objeto o una lista).

    Alertmanager manda `version: "4"` (webhook_config, documentación oficial). Una versión
    distinta se acepta igual (los campos que se leen son los mismos) pero queda en el log
    para verlo si el formato cambia.
    """
    if isinstance(payload, dict) and isinstance(payload.get("alerts"), list):
        version = payload.get("version")
        if version is not None and str(version) != "4":
            logger.warning("Alertmanager: versión de webhook %s (se esperaba 4)", version)
        salida = []
        for a in payload["alerts"]:
            etiquetas, notas = a.get("labels") or {}, a.get("annotations") or {}
            clave = a.get("fingerprint") or json.dumps(etiquetas, sort_keys=True)
            salida.append(Alerta(
                clave=f"alertmanager:{clave}"[:255],
                estado="resolved" if a.get("status") == "resolved" else "firing",
                gravedad=etiquetas.get("severity"),
                titulo=(notas.get("summary") or etiquetas.get("alertname") or "Alerta")[:500],
                descripcion=notas.get("description"),
                ci=etiquetas.get("instance") or etiquetas.get("host") or etiquetas.get("service"),
            ))
        return salida
    elementos = payload if isinstance(payload, list) else [payload]
    salida = []
    for e in elementos:
        if not isinstance(e, dict) or not (e.get("key") and e.get("title")):
            raise error(422, "campos_obligatorios", detail="Cada alerta necesita key y title", campos="key, title")
        salida.append(Alerta(
            clave=str(e["key"])[:255], estado="resolved" if e.get("status") == "resolved" else "firing",
            gravedad=e.get("severity"), titulo=str(e["title"])[:500], descripcion=e.get("description"),
            ci=e.get("ci"),
        ))
    return salida


# ── Proceso ──────────────────────────────────────────────────────────────────

def _prioridad(db: Session, gravedad: Optional[str], org_id: Optional[str]) -> str:
    try:
        mapa = json.loads(_ss.get_runtime_str(db, "SD_EVENT_SEVERITY_MAP", org_id) or "{}")
    except ValueError:
        logger.warning("SD_EVENT_SEVERITY_MAP no es JSON válido")
        mapa = {}
    return mapa.get((gravedad or "").lower(), "p3_medium")


def _ci(db: Session, referencia: Optional[str]) -> Optional[str]:
    if not referencia:
        return None
    ref = referencia.split(":")[0].strip().lower()
    ci = db.query(ConfigurationItem.id).filter(or_(
        func.lower(ConfigurationItem.code) == ref, func.lower(ConfigurationItem.name) == ref)).first()
    return ci[0] if ci else None


def _abierta(db: Session, alerta: Alerta, source: str) -> Optional[MonitoringAlert]:
    return db.query(MonitoringAlert).filter(
        MonitoringAlert.source == source, MonitoringAlert.dedupe_key == alerta.clave,
        MonitoringAlert.status == "firing",
    ).first()


def _tocada_por_alguien(db: Session, ticket: Ticket) -> bool:
    """Si un agente ha comentado: entonces la resolucion la decide una persona."""
    return db.query(TicketComment.id).filter(TicketComment.ticket_id == ticket.id,
                                             TicketComment.author_user_id.isnot(None)).first() is not None


def _al_recuperarse(db: Session, fila: MonitoringAlert, org_id: Optional[str]) -> None:

    ahora = datetime.now(timezone.utc)
    fila.status, fila.resolved_at, fila.last_seen_at = "resolved", ahora, ahora
    ticket = db.get(Ticket, fila.ticket_id) if fila.ticket_id else None
    if ticket is None or getattr(ticket.status, "value", ticket.status) not in _ABIERTOS:
        return
    db.add(TicketComment(ticket_id=ticket.id, organization_id=ticket.organization_id, is_public=False,
                         author_name=texto_para(db, "monitorizacion.autor", org_id=ticket.organization_id),
                         body=texto_para(db, "monitorizacion.recuperada", org_id=ticket.organization_id, origen=fila.source)))
    if _ss.get_runtime_bool(db, "SD_EVENT_AUTO_RESOLVE", org_id) and not _tocada_por_alguien(db, ticket) \
            and ticket.approval_status != "pending":
        ticket.resolution = "Recuperado automáticamente: la alerta de monitorización volvió a la normalidad."
        apply_ticket_update(db, ticket, ticket.id, TicketUpdateIn(status="resolved"), current_user_id=None,
                            old_assigned_to=ticket.assigned_to_user_id, old_support_level=ticket.support_level)


def procesar(db: Session, org_id: Optional[str], source: str, alertas: list[Alerta]) -> dict:
    """Aplica las alertas. No confirma la transaccion."""
    # import tardío: los tests sustituyen `build_channel_ticket`
    from app.services.service_desk.ticket_creation_service import build_channel_ticket

    cuenta = {"created": 0, "repeated": 0, "resolved": 0, "ignored": 0}
    with como_organizacion(db, org_id):
        for a in alertas:
            fila = _abierta(db, a, source)
            if a.estado == "resolved":
                if fila is None:
                    cuenta["ignored"] += 1
                else:
                    _al_recuperarse(db, fila, org_id)
                    cuenta["resolved"] += 1
                continue
            if fila is not None:
                fila.occurrences += 1
                fila.last_seen_at = datetime.now(timezone.utc)
                cuenta["repeated"] += 1
                continue
            ci_id = _ci(db, a.ci)
            ticket = build_channel_ticket(
                db, org_id=org_id, titulo=a.titulo, descripcion=a.descripcion or a.titulo,
                source="monitoring", requester_name=f"Monitorización ({source})",
                priority=_prioridad(db, a.gravedad, org_id), ticket_type="incident", ci_id=ci_id,
            )
            db.add(MonitoringAlert(organization_id=org_id, source=source, dedupe_key=a.clave,
                                   severity=a.gravedad, title=a.titulo, description=a.descripcion,
                                   ci_id=ci_id, ticket_id=ticket.id))
            db.flush()
            cuenta["created"] += 1
    return cuenta


def ultimas(db: Session, limite: int) -> list[dict]:
    filas = (db.query(MonitoringAlert, Ticket.number).outerjoin(Ticket, Ticket.id == MonitoringAlert.ticket_id)
             .order_by(MonitoringAlert.last_seen_at.desc()).limit(limite).all())
    return [{"id": m.id, "source": m.source, "status": m.status, "severity": m.severity, "title": m.title,
             "occurrences": m.occurrences, "ticket_id": m.ticket_id, "ticket_number": numero,
             "first_seen_at": m.first_seen_at.isoformat() if m.first_seen_at else None,
             "last_seen_at": m.last_seen_at.isoformat() if m.last_seen_at else None} for m, numero in filas]
