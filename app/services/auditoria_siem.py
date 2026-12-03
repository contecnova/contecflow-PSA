"""Exportación del registro de auditoría a un SIEM en formato estándar (29-11-2026).

Carencia del producto medida en el programa «contecflow como proveedor» (docs/propuestas/
CERTIFICACIONES.md §14: «exportación de registros a un SIEM»; ISO 27001 A.8.15/A.8.16, TISAX 5.2.4,
IEC 62443-3-3 SR 6.1/6.2, SOX ITGC de registro y supervisión).

Formatos:
- `ecs`: una línea JSON por evento con los nombres de campo de Elastic Common Schema (`@timestamp`,
  `event.*`, `user.*`, `source.ip`, `organization.id`…). Lo leen Elastic, Splunk (HEC/JSON),
  Microsoft Sentinel, QRadar y Wazuh sin conversión.
- `cef`: ArcSight Common Event Format, una línea por evento, apto para reenviar por syslog.

Lectura incremental por la cadena: `desde_seq` devuelve los eventos con `seq` mayor, en orden; la
respuesta dice el último (`X-Ultimo-Seq`), que el colector guarda para la siguiente llamada. Cada evento
lleva `seq` y `entry_hash` de la cadena a prueba de manipulación (app/db/cadena_auditoria.py), así que
el SIEM puede detectar huecos.

Minimización (RGPD): no se exportan `old_values`, `new_values` ni `metadata` (pueden llevar datos
personales o de negocio); solo los nombres de los campos que cambiaron y, si la acción se hizo
«entrando como», quién la hizo de verdad. La exportación queda en la auditoría (`EXPORT`, `audit_siem`).
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session

from app.models.enterprise import AuditLog

FORMATOS = ("ecs", "cef")
PRODUCTO = ("contecnova", "contecflow")
# Severidad CEF (0-10) por acción; el resto, 3.
_SEVERIDAD = {
    "SOD_BLOCKED": 8, "SUPERADMIN_ACTION": 7, "LOGIN_FAILED": 6, "DELETE": 6, "GDPR_ERASE": 6,
    "PURGE": 7, "EXPORT": 5, "GRANT": 5, "REVOKE": 5, "REVOKE_PERMISSION": 5, "IMPERSONATE": 7,
    # 30-11-2026 (docs/seguridad/multitenant.md §7): acceso del superadmin a los datos de una empresa.
    "SUPERADMIN_EMPRESA_ELEGIDA": 7, "SUPERADMIN_EMPRESA_SALIDA": 4, "SUPERADMIN_EMPRESA_CADUCADA": 4,
    "SUPERADMIN_READ": 5,
}


def _json(texto: Optional[str]) -> dict:
    if not texto:
        return {}
    try:
        v = json.loads(texto)
        return v if isinstance(v, dict) else {}
    except (ValueError, TypeError):
        return {}


def _instante(valor) -> str:
    if valor is None:
        return ""
    if valor.tzinfo is None:
        valor = valor.replace(tzinfo=timezone.utc)
    return valor.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _campos_cambiados(fila: AuditLog) -> list[str]:
    return sorted(set(_json(fila.old_values)) | set(_json(fila.new_values)))


def a_ecs(fila: AuditLog) -> dict:
    meta = _json(fila.metadata_)
    evento = {
        "@timestamp": _instante(fila.created_at),
        "ecs": {"version": "8.11"},
        "event": {"kind": "event", "category": ["configuration" if fila.action in ("CREATE", "UPDATE", "DELETE")
                                                 else "iam" if fila.action in ("LOGIN", "LOGOUT", "LOGIN_FAILED")
                                                 else "process"],
                  "action": fila.action, "dataset": "contecflow.audit", "id": fila.id,
                  "sequence": fila.seq, "hash": fila.entry_hash, "severity": _SEVERIDAD.get(fila.action, 3)},
        "observer": {"vendor": PRODUCTO[0], "product": PRODUCTO[1]},
        "organization": {"id": fila.organization_id},
        "user": {"id": fila.user_id, "name": fila.user_name},
        "source": {"ip": fila.ip_address} if fila.ip_address else None,
        "user_agent": {"original": fila.user_agent} if fila.user_agent else None,
        "contecflow": {"resource": fila.resource, "resource_id": fila.resource_id,
                       "resource_name": fila.resource_name, "changed_fields": _campos_cambiados(fila),
                       "prev_hash": fila.prev_hash, "chain_key_id": fila.chain_key_id},
    }
    if meta.get("impersonated_by"):
        evento["user"]["effective"] = {"id": meta["impersonated_by"]}
    return {k: v for k, v in evento.items() if v is not None}


def _cef_cabecera(v) -> str:
    return str(v if v is not None else "").replace("\\", "\\\\").replace("|", "\\|")


def _cef_valor(v) -> str:
    return (str(v if v is not None else "").replace("\\", "\\\\").replace("=", "\\=")
            .replace("\r", " ").replace("\n", " "))


def a_cef(fila: AuditLog, version: str = "1") -> str:
    meta = _json(fila.metadata_)
    rt = int(fila.created_at.replace(tzinfo=fila.created_at.tzinfo or timezone.utc).timestamp() * 1000) \
        if fila.created_at else ""
    ext = [("rt", rt), ("act", fila.action), ("suser", fila.user_name), ("suid", fila.user_id),
           ("src", fila.ip_address), ("requestClientApplication", fila.user_agent), ("externalId", fila.id),
           ("cs1Label", "resource"), ("cs1", fila.resource), ("cs2Label", "resourceId"), ("cs2", fila.resource_id),
           ("cs3Label", "entryHash"), ("cs3", fila.entry_hash), ("cs4Label", "organization"),
           ("cs4", fila.organization_id), ("cs5Label", "changedFields"), ("cs5", ",".join(_campos_cambiados(fila))),
           ("cn1Label", "seq"), ("cn1", fila.seq)]
    if meta.get("impersonated_by"):
        ext += [("cs6Label", "impersonatedBy"), ("cs6", meta["impersonated_by"])]
    extension = " ".join(f"{k}={_cef_valor(v)}" for k, v in ext if v not in (None, ""))
    nombre = f"{fila.action} {fila.resource}"
    return "|".join(["CEF:0", _cef_cabecera(PRODUCTO[0]), _cef_cabecera(PRODUCTO[1]), _cef_cabecera(version),
                     _cef_cabecera(fila.action), _cef_cabecera(nombre),
                     str(_SEVERIDAD.get(fila.action, 3)), extension])


def exportar(db: Session, usuario, formato: str = "ecs", *, desde_seq: Optional[int] = None,
             desde: Optional[datetime] = None, hasta: Optional[datetime] = None,
             limite: Optional[int] = None, plataforma: bool = False) -> tuple[str, Optional[int], int]:
    """(cuerpo, último seq, filas) de la cadena de la empresa del usuario. Audita y confirma.

    `plataforma` (solo superadmin): la cadena global, sin empresa, donde están `SUPERADMIN_ACTION`.
    """
    from app.core.codigos_de_error import error
    from app.services.audit import audit_log
    from app.services.settings_service import get_runtime_int
    if formato not in FORMATOS:
        raise error(422, "valor_no_valido", valor=formato)
    if plataforma and not getattr(usuario, "is_superadmin", False):
        raise error(403, "solo_superadmin")
    org = None if plataforma else usuario.organization_id
    if org is None and not plataforma:  # sin empresa no se lee la cadena global por esta vía
        raise error(403, "solo_superadmin")
    maximo = int(get_runtime_int(db, "AUDIT_EXPORT_MAX_ROWS", org) or 0) or 1
    limite = max(1, min(int(limite or maximo), maximo))
    q = db.query(AuditLog).filter(AuditLog.organization_id.is_(None) if org is None
                                  else AuditLog.organization_id == org)
    if desde_seq is not None:
        q = q.filter(AuditLog.seq > desde_seq)
    if desde is not None:
        q = q.filter(AuditLog.created_at >= desde)
    if hasta is not None:
        q = q.filter(AuditLog.created_at < hasta)
    filas = q.order_by(AuditLog.created_at.asc(), AuditLog.seq.asc()).limit(limite).all()
    if formato == "ecs":
        cuerpo = "".join(json.dumps(a_ecs(f), ensure_ascii=False, default=str) + "\n" for f in filas)
    else:
        cuerpo = "".join(a_cef(f) + "\n" for f in filas)
    ultimo = max((f.seq for f in filas if f.seq is not None), default=desde_seq)
    audit_log(db, usuario, "EXPORT", "audit_siem", resource_name=f"SIEM {formato}",
              metadata={"formato": formato, "plataforma": plataforma, "filas": len(filas), "desde_seq": desde_seq, "ultimo_seq": ultimo})
    db.commit()
    return cuerpo, ultimo, len(filas)
