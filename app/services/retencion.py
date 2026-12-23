"""Políticas de retención generales y bloqueo legal (revisión 2026-11, lo que ya tenía el gestor documental).

Hasta ahora sólo el chat de colaboración tenía retención. Esto la extiende a
los tipos de registro donde tiene sentido, con la misma regla en todos:

- **Política** por empresa y tipo: cuántos días se guarda (`keep_days`). Nace
  apagada; la **vista previa** dice cuántos registros borraría y cuántos salva
  un bloqueo antes de activarla. Mínimo `RETENTION_MIN_DAYS`.
- **Bloqueo legal**: lo que coincide (tipo, o todos, + campo = valor; p. ej. el
  cliente de un litigio) no se borra **ni por retención ni a mano**: el borrado
  manual de un registro bloqueado devuelve 409 (evento `before_flush`).
- Un trabajo diario aplica las políticas activas; cada pasada queda en el
  registro de auditoría con lo borrado por tipo.

Lo que NO se retiene, a propósito: el registro de auditoría (es la evidencia; la
cadena se rompería) ni los datos financieros, que la ley obliga a conservar.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from app.core.codigos_de_error import error

logger = logging.getLogger(__name__)


from app.db.bloqueo_legal import (  # noqa: F401 (API publica de retencion)
    TIPOS, BloqueoLegalActivo, Tipo, _bloqueo_de, _condicion_bloqueada, _sin_filtro,
    bloqueos_activos, comprobar_borrados,
)
from app.models.enterprise import AuditLog
from app.models.governance import LegalHold, RetentionPolicy
from app.services.cab_service.gdpr import purgar_copias_caducadas
from app.services.collaboration.compliance import run_retention_de_empresa
from app.services.etiquetas_legibles import etiquetas
from sqlalchemy import inspect


#: Tabla a la que apunta un campo de bloqueo → tipo de `etiquetas_legibles` (la pantalla elige por nombre y enseña el nombre).
_TIPO_DE_TABLA = {"users": "user", "clients": "client", "projects": "project", "sd_tickets": "ticket", "documents": "document",
                  "tasks": "task"}


def _tipo_en(entidad: str, campo: str) -> str | None:
    modelo = TIPOS[entidad].modelo()
    if campo == "id":
        return _TIPO_DE_TABLA.get(modelo.__tablename__)
    columna = inspect(modelo).columns.get(campo)
    for fk in (columna.foreign_keys if columna is not None else ()):
        return _TIPO_DE_TABLA.get(fk.target_fullname.split(".")[0])
    # Columnas sin clave ajena declarada: solo cuando el nombre no deja dudas.
    if campo.endswith("user_id"):
        return "user"
    return {"client_id": "client", "project_id": "project", "ticket_id": "ticket", "document_id": "document"}.get(campo)


def tipo_del_campo(entidad: str, campo: str) -> str | None:
    """A qué apunta `campo` (persona, cliente, proyecto…); None si es texto o si entre varios tipos no coincide."""
    tipos = {_tipo_en(e, campo) for e, t in TIPOS.items() if campo in t.campos and entidad in ("*", e)}
    return tipos.pop() if len(tipos) == 1 else None


def lista_de_bloqueos(db, org) -> list[dict]:
    with _sin_filtro(db):
        filas = db.query(LegalHold).filter(LegalHold.organization_id == org).order_by(LegalHold.created_at.desc()).all()
    tipos = {h.id: tipo_del_campo(h.entity, h.field) for h in filas}
    nombres = {t: etiquetas(db, org, t, [h.value for h in filas if tipos[h.id] == t]) for t in set(tipos.values()) if t}
    return [{"id": h.id, "case_reference": h.case_reference, "reason": h.reason, "entity": h.entity,
             "field": h.field, "value": h.value,
             # 16-12-2026: el nombre de lo bloqueado; la pantalla enseñaba el identificador.
             "value_label": nombres.get(tipos[h.id], {}).get(h.value), "is_active": h.is_active, "created_at": h.created_at,
             "released_at": h.released_at} for h in filas]


def crear_bloqueo(db, usuario, datos: dict) -> str:
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    validar_bloqueo(datos["entity"], datos["field"])
    h = LegalHold(organization_id=usuario.organization_id, created_by=usuario.id, **datos)
    db.add(h)
    db.flush()
    audit_log(db, usuario, "LEGAL_HOLD", "legal_hold", h.id, h.case_reference, new_values=datos)
    db.commit()
    return h.id


def levantar_bloqueo(db, usuario, bloqueo_id: str) -> None:
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    with _sin_filtro(db):
        h = db.query(LegalHold).filter(LegalHold.id == bloqueo_id,
                                       LegalHold.organization_id == usuario.organization_id).first()
    if h is None:
        raise error(404, "no_encontrado_generico", detail="No existe")
    h.is_active, h.released_at, h.released_by = False, datetime.now(timezone.utc), usuario.id
    audit_log(db, usuario, "LEGAL_HOLD_RELEASED", "legal_hold", h.id, h.case_reference)
    db.commit()


def validar_bloqueo(entidad: str, campo: str) -> None:
    if entidad != "*" and entidad not in TIPOS:
        raise error(422, "tipo_desconocido", tipo=entidad)
    validos = set().union(*(t.campos for t in TIPOS.values())) if entidad == "*" else set(TIPOS[entidad].campos)
    if campo not in validos:
        raise error(422, "retencion_campo_no_valido", entidad=entidad, campo=campo, validos=sorted(validos))


# ── Vista previa y aplicación ─────────────────────────────────────────────────

def _corte(dias: int) -> datetime:
    return datetime.now(timezone.utc) - timedelta(days=int(dias))


def _vencidos(db, org, clave: str, dias: int):
    tipo = TIPOS[clave]
    M = tipo.modelo()
    q = db.query(M).filter(tipo.empresa(M) == org, tipo.fecha(M) < _corte(dias))
    if tipo.condicion:
        q = q.filter(tipo.condicion(M))
    return M, q


def minimo_de_dias(db, org) -> int:
    from app.core.config import settings
    # import tardío: los tests sustituyen `get_runtime_int`
    from app.services.settings_service import get_runtime_int
    return int(get_runtime_int(db, "RETENTION_MIN_DAYS", org) or settings.RETENTION_MIN_DAYS)


def politicas(db, org) -> list[dict]:
    """Una fila por tipo retenible: la política de la empresa (o ninguna)."""
    with _sin_filtro(db):
        filas = {p.entity: p for p in db.query(RetentionPolicy).filter(RetentionPolicy.organization_id == org)}
    salida = []
    for clave, tipo in TIPOS.items():
        p = filas.get(clave)
        salida.append({"entity": clave, "hold_fields": list(tipo.campos),
                       "hold_field_types": {c: t for c in tipo.campos if (t := _tipo_en(clave, c))},
                       "keep_days": p.keep_days if p else None, "is_active": bool(p and p.is_active),
                       "last_run_at": p.last_run_at.isoformat() if p and p.last_run_at else None,
                       "last_deleted": p.last_deleted if p else None})
    return salida


def guardar_politica(db, org, usuario, clave: str, dias: int, activa: bool) -> dict:
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    if clave not in TIPOS:
        raise error(422, "tipo_desconocido", tipo=clave)
    minimo = minimo_de_dias(db, org)
    if dias < minimo:
        raise error(422, "retencion_minimo_dias", detail=f"Mínimo {minimo} días (RETENTION_MIN_DAYS)", dias=minimo)
    with _sin_filtro(db):
        p = db.query(RetentionPolicy).filter(RetentionPolicy.organization_id == org,
                                             RetentionPolicy.entity == clave).first()
    if p is None:
        p = RetentionPolicy(organization_id=org, entity=clave)
        db.add(p)
    p.keep_days, p.is_active, p.updated_by = int(dias), bool(activa), usuario.id
    audit_log(db, usuario, "UPDATE", "retention_policy", clave, clave,
              new_values={"keep_days": int(dias), "is_active": bool(activa)})
    db.commit()
    return next(x for x in politicas(db, org) if x["entity"] == clave)


def vista_previa(db, org, clave: str, dias: int) -> dict:
    """Cuántos registros borraría hoy esa política y cuántos salva un bloqueo."""
    bloqueos = bloqueos_activos(db, org)
    with _sin_filtro(db):
        M, q = _vencidos(db, org, clave, dias)
        total = q.count()
        retenidos = q.filter(_condicion_bloqueada(clave, M, bloqueos)).count()
    return {"entity": clave, "keep_days": dias, "expired": total, "held": retenidos,
            "would_delete": total - retenidos, "cutoff": _corte(dias).isoformat()}


def aplicar(db, org, usuario=None) -> dict:
    """Borra lo vencido y no bloqueado de cada política activa. Registro a registro
    (para que el ORM aplique sus cascadas); lo que no se puede borrar se cuenta."""
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    bloqueos = bloqueos_activos(db, org)
    with _sin_filtro(db):
        activas = db.query(RetentionPolicy).filter(RetentionPolicy.organization_id == org,
                                                   RetentionPolicy.is_active.is_(True)).all()
    informe = {}
    for p in activas:
        if p.entity not in TIPOS:
            continue
        borrados, fallidos = 0, 0
        with _sin_filtro(db):
            M, q = _vencidos(db, org, p.entity, p.keep_days)
            ids = [i for (i,) in q.filter(~_condicion_bloqueada(p.entity, M, bloqueos)).with_entities(M.id)]
            for i in ids:
                try:
                    with db.begin_nested():
                        fila = db.get(M, i)
                        if fila is not None:
                            db.delete(fila)
                    borrados += 1
                except Exception:
                    fallidos += 1
                    logger.warning("retención: no se pudo borrar %s %s", p.entity, i, exc_info=True)
        p.last_run_at, p.last_deleted = datetime.now(timezone.utc), borrados
        informe[p.entity] = {"deleted": borrados, "failed": fallidos, "keep_days": p.keep_days}
    if informe:
        audit_log(db, usuario, "RETENTION_PURGE", "retention", None, "retention run",
                  metadata={"organization_id": org, "by_entity": informe, "active_holds": len(bloqueos)})
        _sellar(db, org)
    db.commit()
    return informe


def _sellar(db, org) -> None:
    """El trabajo de fondo no tiene sesión de empresa: la entrada de auditoría va a la suya."""
    for obj in db.new:
        if isinstance(obj, AuditLog) and obj.organization_id is None:
            obj.organization_id = org


# Segunda auditoría 2026-11 (#19): `aplicar_job` (sesión propia SIN contexto de
# tenant, sin llamadas) se borró; el worker llama a `aplicar` por organización.


def pasada_diaria(db, org) -> dict:
    """La pasada diaria de retención de una empresa (`app.worker.aplicar_retencion`).

    Políticas de retención (respetan el bloqueo legal), copias RGPD caducadas
    (A64, `COMPLIANCE_GDPR_EXPORT_TTL_DAYS`) y retención del chat (M77). Un fallo
    del chat no deshace lo anterior: se registra y la pasada sigue.
    """
    informe = aplicar(db, org)
    if isinstance(informe, dict):
        informe["copias_rgpd_caducadas"] = purgar_copias_caducadas(db, org)
        try:
            informe["chat"] = run_retention_de_empresa(db, org)
        except Exception:
            db.rollback()
            logger.exception("retención del chat de %s", org)
        # 24-11-2026 (migración 214): grabaciones, transcripciones y consentimientos de
        # las llamadas con clientes del portal, con los días del grupo `portal_chat`.
        try:
            from app.services.portal_conversation_service.grabacion import purgar_caducadas
            informe["grabaciones_del_portal"] = purgar_caducadas(db, org)
        except Exception:
            db.rollback()
            logger.exception("retención de grabaciones del portal de %s", org)
        # 01-12-2026 (migración 260): IP de las consultas de los externos por enlace, a los
        # `EXTERNAL_ACCESS_IP_RETENTION_DAYS` (salvo bloqueo legal; docs/seguridad/ip_de_accesos_externos.md).
        try:
            from app.services.ip_de_accesos_externos import purgar_vencidas
            informe["ips_de_accesos_externos"] = purgar_vencidas(db, org)
            db.commit()
        except Exception:
            db.rollback()
            logger.exception("retención de las IP de accesos externos de %s", org)
    return informe
