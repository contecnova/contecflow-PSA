"""Piezas comunes del gestor documental: clasificación (D6), ajustes, auditoría y fechas.

Manual técnico: docs/DOCUMENTOS.md.
"""
from __future__ import annotations

import logging
from datetime import date, datetime, timezone
from typing import Iterable, Optional

from app.core.codigos_de_error import error

logger = logging.getLogger(__name__)

#: Niveles de clasificación de la información (D6, decisión del usuario 30-11-2026), de menos a
#: más. El orden ES la jerarquía. Son política (TISAX), no textos: la pantalla los traduce
#: (`documentos.clasificacion.<nivel>`).
CLASIFICACIONES: tuple[str, ...] = ("publico", "interno", "confidencial", "restringido")

#: Niveles de acceso, de menos a más (los de `DocumentAccessLevel`).
NIVELES: tuple[str, ...] = ("viewer", "editor", "admin")

#: Disposición al fin de la retención (por tipo): a la papelera, pedir decisión o conservar.
DISPOSICIONES: tuple[str, ...] = ("papelera", "aprobar", "conservar")

#: Estados de una versión (control documental, ISO 9001 / 27001 «documento vigente»).
ESTADOS_DE_VERSION: tuple[str, ...] = ("borrador", "en_aprobacion", "vigente", "obsoleto")

RECURSO = "documents"
RECURSO_CARPETA = "documentos_carpetas"
RECURSO_TIPO = "documentos_tipos"


def ahora() -> datetime:
    # import tardío: los tests sustituyen `utcnow_aware`
    from app.core.timeutil import utcnow_aware  # PENDIENTE 146: un único reloj
    return utcnow_aware()


def hoy() -> date:
    return ahora().date()


def aware(valor: Optional[datetime]) -> Optional[datetime]:
    """SQLite devuelve las fechas sin zona: se leen como UTC."""
    if valor is None or valor.tzinfo:
        return valor
    return valor.replace(tzinfo=timezone.utc)


def valor(enum_o_texto) -> str:
    return getattr(enum_o_texto, "value", enum_o_texto) or ""


# ── Clasificación ────────────────────────────────────────────────────────────

def validar_clasificacion(nivel: Optional[str], *, obligatoria: bool = False) -> Optional[str]:
    if nivel in (None, ""):
        if obligatoria:
            raise error(422, "documento_clasificacion_no_valida", nivel="", validos=list(CLASIFICACIONES))
        return None
    if nivel not in CLASIFICACIONES:
        raise error(422, "documento_clasificacion_no_valida", nivel=nivel, validos=list(CLASIFICACIONES))
    return nivel


def maxima(niveles: Iterable[Optional[str]]) -> Optional[str]:
    """La más alta de las dadas (vacías fuera)."""
    validos = [n for n in niveles if n in CLASIFICACIONES]
    return max(validos, key=CLASIFICACIONES.index) if validos else None


def por_encima(nivel: str, tope: str) -> bool:
    return CLASIFICACIONES.index(nivel) > CLASIFICACIONES.index(tope)


# ── Ajustes (Config. dinámica; sin números en el código) ─────────────────────

def _ajuste_str(db, clave: str, org) -> Optional[str]:
    from app.core.config import settings
    # import tardío: ciclo con app.services.settings_service
    from app.services.settings_service import get_runtime_str
    return get_runtime_str(db, clave, org) or getattr(settings, clave, None)


def _ajuste_int(db, clave: str, org) -> int:
    from app.core.config import settings
    # import tardío: ciclo con app.services.settings_service
    from app.services.settings_service import get_runtime_int
    leido = get_runtime_int(db, clave, org)
    return int(leido if leido is not None else getattr(settings, clave))


def clasificacion_por_defecto(db, org) -> str:
    nivel = _ajuste_str(db, "DOCUMENTOS_CLASIFICACION_POR_DEFECTO", org)
    return nivel if nivel in CLASIFICACIONES else "interno"


def tope_ia_externa(db, org) -> str:
    """Clasificación más alta que puede salir a un proveedor de IA externo (D6: «interno»)."""
    nivel = _ajuste_str(db, "CONOCIMIENTO_MAX_CLASIF_EXTERNA", org)
    return nivel if nivel in CLASIFICACIONES else "interno"


def dias_de_papelera(db, org) -> int:
    return max(1, _ajuste_int(db, "DOCUMENTOS_PAPELERA_DIAS", org))


# ── Auditoría encadenada ─────────────────────────────────────────────────────

def auditar(db, usuario, accion: str, recurso: str, ident, nombre=None, *, antes=None, despues=None,
            metadatos=None, org=None) -> None:
    """Una entrada en `audit_logs` (la cadena HMAC la pone `app/db/cadena_auditoria.py`).

    Desde un trabajo de fondo no hay sesión de empresa: la entrada se sella con `org`.
    """
    # import tardío: ciclo con app.services.audit
    from app.services.audit import audit_log
    entrada = audit_log(db, usuario, accion, recurso, str(ident) if ident is not None else None, nombre,
                        old_values=antes, new_values=despues, metadata=metadatos)
    if org and getattr(entrada, "organization_id", None) is None:
        entrada.organization_id = org


def empresa_de(db, usuario) -> Optional[str]:
    """La empresa en la que se trabaja: la de la sesión (superadmin con empresa elegida) o la del usuario."""
    return ((getattr(db, "info", None) or {}).get("organization_id")
            or getattr(usuario, "organization_id", None))


def tiene_capacidad(db, usuario, capacidad: str) -> bool:
    if getattr(usuario, "is_superadmin", False):
        return True
    # import tardío: ciclo con app.core.capacidades
    from app.core.capacidades import tiene
    try:
        return tiene(db, usuario, capacidad)
    except KeyError:
        return False


def nombre_de_texto(nombre: Optional[str], *, campo: str = "nombre", maximo: int = 255) -> str:
    limpio = " ".join((nombre or "").split())
    if not limpio:
        raise error(422, "campo_obligatorio", campo=campo)
    if "/" in limpio or "\\" in limpio:
        raise error(422, "documentos_nombre_no_valido", campo=campo)
    return limpio[:maximo]
