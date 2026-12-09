"""IP de las consultas de los externos por enlace, fuera de la cadena de auditoría (01-12-2026, migración 260).

Docs: docs/seguridad/ip_de_accesos_externos.md (decisión, base legal y plazos). Modelo:
`app/models/ip_de_accesos_externos.py`.

- `registrar`: guarda la IP en su tabla y devuelve lo que va a la entrada de la cadena (`ip_ref` y
  `ip_huella`); la entrada ya no lleva la IP en claro (ni en la columna `ip_address` ni en `metadata`).
- `ip_de` / `ips_de`: la IP de una entrada para quien la puede ver (registro del acceso, copia RGPD);
  las entradas anteriores a la 260 la llevan aún en la cadena (no se pueden reescribir).
- `integra`: comprueba que la IP guardada es la que selló la cadena.
- `suprimir`: borra las IP de unas claves de externo (supresión RGPD), salvo bloqueo legal.
- `purgar_vencidas`: borra las de más de `EXTERNAL_ACCESS_IP_RETENTION_DAYS` (pasada diaria de retención),
  salvo bloqueo legal (tipo `ip_de_accesos_externos`).
"""
from __future__ import annotations

from app.db.buscar_texto import empieza_por
import hashlib
import hmac
from datetime import datetime, timedelta, timezone
from typing import Iterable, Optional

from sqlalchemy.orm import Session

from app.models.ip_de_accesos_externos import IpDeAccesoExterno

#: Días por defecto (ISO 27001 A.8.15: registros de acceso conservados un año para investigar incidentes;
#: el ajuste admite de 30 a 3650).
DIAS_POR_DEFECTO = 365
TIPO_DE_BLOQUEO = "ip_de_accesos_externos"


def _claves() -> list[bytes]:
    """La clave actual y las anteriores: las del llavero de auditoría (PENDIENTE 21) y después las derivadas de
    `SECRET_KEY` y sus anteriores, como hasta ahora (lo ya guardado sigue casando)."""
    from app.db.cadena_auditoria import _secretos, claves_del_llavero
    return ([hmac.new(k, b"contecflow/ip-de-accesos-externos/v2", hashlib.sha256).digest() for k in claves_del_llavero()]
            + [hmac.new(s.encode(), b"contecflow/ip-de-accesos-externos/v1", hashlib.sha256).digest()
               for s in _secretos()])


def huella(ref: str, ip: str, clave: Optional[bytes] = None) -> str:
    """HMAC-SHA256 de la referencia y la IP: sin la clave no revela la IP ni enlaza dos consultas."""
    return hmac.new(clave or _claves()[0], f"{ref}|{ip}".encode(), hashlib.sha256).hexdigest()


def registrar(db: Session, *, org: Optional[str], ip: Optional[str], origen: str,
              acceso_id: Optional[str] = None, externo: Optional[str] = None) -> dict:
    """Guarda la IP aparte; devuelve `{"ip_ref", "ip_huella"}` para la metadata de la entrada (vacío sin IP)."""
    ip = (ip or "").strip()[:64]
    if not ip or not org:
        return {}
    fila = IpDeAccesoExterno(organization_id=org, origen=origen, acceso_id=acceso_id,
                             externo=(externo or "")[:120] or None, ip=ip)
    db.add(fila)
    db.flush()
    return {"ip_ref": fila.id, "ip_huella": huella(fila.id, ip)}


def integra(fila: IpDeAccesoExterno, huella_sellada: Optional[str]) -> bool:
    """¿La IP guardada es la que selló la cadena? (con la clave actual o una anterior)."""
    if not huella_sellada:
        return False
    return any(hmac.compare_digest(huella(fila.id, fila.ip, k), huella_sellada) for k in _claves())


def ips_de(db: Session, entradas: Iterable, metas: Iterable[dict]) -> list[Optional[str]]:
    """La IP de cada entrada (misma posición): la de su tabla si sigue (y casa con la huella sellada), la que
    llevaba la propia entrada si es anterior a la 260, o nada si ya se borró."""
    entradas, metas = list(entradas), list(metas)
    refs = [m.get("ip_ref") for m in metas]
    filas = {}
    if any(refs):
        filas = {f.id: f for f in db.query(IpDeAccesoExterno).filter(
            IpDeAccesoExterno.id.in_([r for r in refs if r])).all()}
    salida = []
    for e, m, ref in zip(entradas, metas, refs, strict=True):
        if ref:
            f = filas.get(ref)
            ok = f is not None and f.organization_id == e.organization_id and integra(f, m.get("ip_huella"))
            salida.append(f.ip if ok else None)
        else:
            salida.append(e.ip_address or m.get("ip"))
    return salida


def ip_de(db: Session, entrada, meta: dict) -> Optional[str]:
    return ips_de(db, [entrada], [meta])[0]


def copia(db: Session, org: str, prefijos: list[str]) -> list[dict]:
    """Copia RGPD: las IP guardadas de unas claves de externo."""
    if not prefijos:
        return []
    from sqlalchemy import or_
    filas = (db.query(IpDeAccesoExterno)
             .filter(IpDeAccesoExterno.organization_id == org,
                     or_(*[empieza_por(IpDeAccesoExterno.externo, p) for p in prefijos]))
             .order_by(IpDeAccesoExterno.created_at.desc()).limit(5000).all())
    return [{"origen": f.origen, "acceso_id": f.acceso_id, "ip": f.ip,
             "en": f.created_at.isoformat() if f.created_at else None} for f in filas]


def suprimir(db: Session, org: str, prefijos: list[str]) -> dict:
    """Supresión RGPD: borra las IP de unas claves de externo salvo las que caen en un bloqueo legal. No confirma."""
    if not prefijos:
        return {"borradas": 0, "held": 0}
    from sqlalchemy import or_
    from app.db.bloqueo_legal import _condicion_bloqueada, bloqueos_activos
    bloqueos = bloqueos_activos(db, org)
    base = db.query(IpDeAccesoExterno).filter(IpDeAccesoExterno.organization_id == org,
                                              or_(*[empieza_por(IpDeAccesoExterno.externo, p) for p in prefijos]))
    total = base.count()
    borradas = base.filter(~_condicion_bloqueada(TIPO_DE_BLOQUEO, IpDeAccesoExterno, bloqueos)) \
                   .delete(synchronize_session=False)
    return {"borradas": int(borradas or 0), "held": int(total - (borradas or 0))}


def dias_de_retencion(db: Session, org: Optional[str]) -> int:
    from app.services.settings_service.runtime import get_runtime_int
    dias = get_runtime_int(db, "EXTERNAL_ACCESS_IP_RETENTION_DAYS", org, default=DIAS_POR_DEFECTO) or DIAS_POR_DEFECTO
    return min(max(int(dias), 30), 3650)


def purgar_vencidas(db: Session, org: str) -> int:
    """Borra las IP de la empresa con más días que su plazo, salvo bloqueo legal. No confirma."""
    from app.db.bloqueo_legal import _condicion_bloqueada, bloqueos_activos
    limite = datetime.now(timezone.utc) - timedelta(days=dias_de_retencion(db, org))
    bloqueos = bloqueos_activos(db, org)
    borradas = (db.query(IpDeAccesoExterno)
                .filter(IpDeAccesoExterno.organization_id == org, IpDeAccesoExterno.created_at < limite,
                        ~_condicion_bloqueada(TIPO_DE_BLOQUEO, IpDeAccesoExterno, bloqueos))
                .delete(synchronize_session=False))
    return int(borradas or 0)
