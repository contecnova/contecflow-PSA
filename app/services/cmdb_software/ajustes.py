"""Configuración del módulo por empresa (`sw_config`, una fila).

Sin fila, los valores por defecto (todas las fuentes apagadas: el módulo
funciona sin red con importación de ficheros). Las credenciales (clave de NVD,
token de GitHub) se guardan cifradas (`app.core.encryption`) y nunca se
devuelven: la lectura dice solo si están puestas (`nvd_api_key_set`).

Lo edita *Configuración → Service desk → Software y vulnerabilidades*
(`/settings/cmdb-software`, capacidad `software.config`). Cada cambio queda en
la auditoría con antes y después, sin secretos (`metadata.secretos_cambiados`).
"""
from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session

from app.models.cmdb_software import SoftwareConfig

URLS_POR_DEFECTO = {
    "osv_url": "https://api.osv.dev",
    "nvd_url": "https://services.nvd.nist.gov/rest/json/cves/2.0",
    "ghsa_url": "https://api.github.com",
    "epss_url": "https://api.first.org/data/v1/epss",
    "kev_url": "https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json",
    "eol_url": "https://endoflife.date/api",
}
SECRETOS = ("nvd_api_key", "ghsa_token")
SEVERIDADES = ("critical", "high", "medium", "low")

_BOOLEANOS = ("osv_enabled", "nvd_enabled", "ghsa_enabled", "epss_enabled", "kev_enabled", "eol_enabled", "auto_sync")
_ENTEROS = {"max_queries": (1, 5000), "timeout_seconds": (3, 120), "sla_days_critical": (1, 3650),
            "sla_days_high": (1, 3650), "sla_days_medium": (1, 3650), "sla_days_low": (1, 3650),
            "sla_days_kev": (1, 3650), "exception_max_days": (1, 1825), "eol_warning_days": (0, 3650)}
_TEXTOS = ("osv_url", "nvd_url", "ghsa_url", "epss_url", "kev_url", "eol_url", "licenses_allowed", "licenses_denied")


def fila(db: Session, org: Optional[str], crear: bool = False) -> Optional[SoftwareConfig]:
    q = db.query(SoftwareConfig)
    q = q.filter(SoftwareConfig.organization_id == org) if org else q.filter(SoftwareConfig.organization_id.is_(None))
    c = q.first()
    if c is None and crear:
        c = SoftwareConfig(organization_id=org)
        db.add(c)
        db.flush()
    return c


def _defecto(campo: str):
    col = SoftwareConfig.__table__.c[campo]
    d = col.default.arg if col.default is not None else None
    return d


def leer(db: Session, org: Optional[str]) -> dict:
    """La configuración efectiva, sin secretos."""
    c = fila(db, org)
    salida: dict = {}
    for campo in _BOOLEANOS + tuple(_ENTEROS) + _TEXTOS + ("auto_ticket_min_severity",):
        v = getattr(c, campo) if c is not None else _defecto(campo)
        salida[campo] = v
    for campo, url in URLS_POR_DEFECTO.items():
        salida[f"{campo}_effective"] = salida.get(campo) or url
    for s in SECRETOS:
        salida[f"{s}_set"] = bool(c is not None and _tiene(db, c, s))
    salida["last_sync_at"] = c.last_sync_at.isoformat() if c is not None and c.last_sync_at else None
    salida["last_sync_status"] = c.last_sync_status if c is not None else None
    return salida


def secreto(db: Session, org: Optional[str], campo: str) -> Optional[str]:
    """D-16 resto (migración 253): las claves viven en el almacén común de credenciales
    (`conexion.cmdb_software`, `conexion_id` = id de la fila de `sw_config`)."""
    c = fila(db, org)
    if c is None:
        return None
    from app.services.integration_credentials_service import CONEXION_CMDB_SOFTWARE, secreto_de_conexion
    return secreto_de_conexion(db, CONEXION_CMDB_SOFTWARE, c.id, campo)


def _tiene(db: Session, c, campo: str) -> bool:
    from app.services.integration_credentials_service import CONEXION_CMDB_SOFTWARE, tiene_secreto_de_conexion
    return tiene_secreto_de_conexion(db, CONEXION_CMDB_SOFTWARE, c.id, campo)


def sla_dias(conf: dict, severidad: str, kev: bool = False) -> int:
    if kev:
        return int(conf.get("sla_days_kev") or 7)
    clave = f"sla_days_{severidad}" if severidad in SEVERIDADES else "sla_days_low"
    return int(conf.get(clave) or 180)


def _poner_enteros(c: SoftwareConfig, datos: dict) -> None:
    """Enteros dentro de su rango (422 si no son número o se salen)."""
    from app.core.codigos_de_error import error
    for campo, (minimo, maximo) in _ENTEROS.items():
        if campo not in datos or datos[campo] is None:
            continue
        try:
            v = int(datos[campo])
        except (TypeError, ValueError):
            raise error(422, "sw_ajuste_no_valido", campo=campo)
        if not minimo <= v <= maximo:
            raise error(422, "sw_ajuste_fuera_de_rango", campo=campo, minimo=minimo, maximo=maximo)
        setattr(c, campo, v)


def _poner_textos(c: SoftwareConfig, datos: dict) -> None:
    """Textos (vacío → nulo); las URL solo http(s)."""
    from app.core.codigos_de_error import error
    for campo in _TEXTOS:
        if campo not in datos:
            continue
        v = (str(datos[campo]).strip() or None) if datos[campo] is not None else None
        if v and campo.endswith("_url") and not v.lower().startswith(("https://", "http://")):
            raise error(422, "sw_ajuste_no_valido", campo=campo)
        setattr(c, campo, v)


def _guardar_secretos(db: Session, c: SoftwareConfig, datos: dict, usuario) -> list[str]:
    """Guarda en el almacén de credenciales los secretos que llegan (vacío: no cambia). Devuelve cuáles."""
    from app.services.integration_credentials_service import CONEXION_CMDB_SOFTWARE, guardar_secreto_de_conexion
    cambiados = []
    for s in SECRETOS:
        v = datos.get(s)
        if v is None or v == "":
            continue           # vacío o ausente: no cambia
        guardar_secreto_de_conexion(db, proveedor=CONEXION_CMDB_SOFTWARE, conexion_id=c.id, clave=s,
                                    valor=None if v == "__borrar__" else str(v),
                                    organization_id=c.organization_id,
                                    actor_id=getattr(usuario, "id", None))
        cambiados.append(s)
    return cambiados


def guardar(db: Session, org: Optional[str], datos: dict, usuario=None) -> dict:
    """Valida y guarda; audita sin secretos. No confirma (lo hace el endpoint)."""
    from app.core.codigos_de_error import error
    from app.services.audit import audit_log
    antes = leer(db, org)
    c = fila(db, org, crear=True)
    for campo in _BOOLEANOS:
        if campo in datos and datos[campo] is not None:
            setattr(c, campo, bool(datos[campo]))
    _poner_enteros(c, datos)
    _poner_textos(c, datos)
    if "auto_ticket_min_severity" in datos:
        v = datos["auto_ticket_min_severity"] or None
        if v is not None and v not in SEVERIDADES:
            raise error(422, "sw_ajuste_no_valido", campo="auto_ticket_min_severity")
        c.auto_ticket_min_severity = v
    cambiados = _guardar_secretos(db, c, datos, usuario)
    if usuario is not None:
        c.updated_by = usuario.id
    db.flush()
    despues = leer(db, org)
    audit_log(db, usuario, "UPDATE", "sw_config", c.id, "CMDB de software",
              old_values=antes, new_values=despues, metadata={"secretos_cambiados": cambiados})
    return despues
