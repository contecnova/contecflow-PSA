"""Auditorías: utilidades y carga con visibilidad comunes a ejecución, hallazgos, evidencias y sin conexión.

Vivían en `ejecucion.py`; `hallazgos.py` y `sin_conexion.py` las importaban de allí arriba y `ejecucion.py`
importaba a su vez esos módulos dentro de cada función, cerrando un ciclo (auditoría 2026-11 de arquitectura,
#43; 01-12-2026). Aquí no dependen de ninguno de ellos y todos las importan arriba.
"""
from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session

from app.core.codigos_de_error import error
from app.models.auditorias import ORIGEN_MODULO, AudAuditoria, AudTipo
from app.services.auditorias import catalogo
from app.services.auditorias.comun import org_de, puede

#: Estados terminados.
TERMINADOS = ("cerrada", "anulada")


def ahora() -> datetime:
    from app.core.timeutil import utcnow_aware  # PENDIENTE 146: un único reloj
    return utcnow_aware()


def hoy() -> date:
    from app.core import timeutil
    return timeutil.today()


def iso(v) -> Optional[str]:
    return v.isoformat() if v is not None else None


def fecha(v, campo: str) -> Optional[date]:
    if v in (None, ""):
        return None
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    try:
        return date.fromisoformat(str(v)[:10])
    except ValueError as exc:
        raise error(422, "aud_campo_no_valido", campo=campo) from exc


def fecha_hora(v, campo: str) -> Optional[datetime]:
    if v in (None, ""):
        return None
    try:
        d = v if isinstance(v, datetime) else datetime.fromisoformat(str(v).replace("Z", "+00:00"))
    except ValueError as exc:
        raise error(422, "aud_campo_no_valido", campo=campo) from exc
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def tipo_de(db: Session, a: AudAuditoria) -> Optional[AudTipo]:
    return catalogo.tipo(db, a.organization_id, a.tipo)


def participa(a: AudAuditoria, user_id: str) -> bool:
    return user_id in {a.auditor_usuario_id, a.bloqueada_por, a.responsable_id, a.auditado_id, a.creado_por} \
        or user_id in (a.equipo or [])


def visible(db: Session, usuario, a: AudAuditoria) -> AudAuditoria:
    """Con `auditorias.gestionar`, todas las de la empresa; si no, solo aquellas en las que participa (404)."""
    if a is None or a.organization_id != org_de(usuario):
        raise error(404, "no_encontrado", que="aud_auditoria")
    if not puede(db, usuario, "auditorias.gestionar") and not participa(a, usuario.id):
        raise error(404, "no_encontrado", que="aud_auditoria")
    return a


def cargar(db: Session, usuario, auditoria_id: str, *, modulo: bool = True) -> AudAuditoria:
    a = visible(db, usuario, db.get(AudAuditoria, auditoria_id) if auditoria_id else None)
    if modulo and a.origen != ORIGEN_MODULO:
        # Las de Certificaciones se ejecutan por su fachada (D2) hasta que se retiren los alias (F6).
        raise error(409, "aud_de_certificacion")
    return a
