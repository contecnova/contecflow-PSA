"""Ajustes del motor analítico y utilidades comunes (docs/MOTOR_ANALITICO.md §8).

Todo parámetro sale de un ajuste por empresa (grupo `analitica` de Configuración) con su
respaldo en `config.py` (`AnaliticaSettingsMixin`). Ninguno está escrito en el código.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any, Optional
from app.services.formato_regional import IDIOMA_DE_RESPALDO, idioma_en_curso

#: Identificador de empresa admitido en el SQL reescrito y en el nombre del fichero del almacén.
_ID_EMPRESA = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def empresa_valida(org_id: Optional[str]) -> str:
    """El id de empresa, comprobado (va como literal en el SQL y en una ruta de fichero)."""
    from app.core.codigos_de_error import error
    if not org_id or not _ID_EMPRESA.match(str(org_id)):
        raise error(400, "analitica_campo_no_valido", campo="organization_id")
    return str(org_id)


def ajuste(db, clave: str, org_id: Optional[str]) -> Any:
    from app.services.settings_service.por_empresa import ajuste_de_empresa
    return ajuste_de_empresa(db, clave, org_id)


@dataclass(frozen=True)
class Limites:
    sql_libre: bool
    filas_max: int
    tiempo_max_ms: int
    coste_max: float


def limites(db, org_id: Optional[str]) -> Limites:
    return Limites(
        sql_libre=bool(ajuste(db, "ANALITICA_SQL_LIBRE", org_id)),
        filas_max=max(1, int(ajuste(db, "ANALITICA_FILAS_MAX", org_id))),
        tiempo_max_ms=max(100, int(ajuste(db, "ANALITICA_TIEMPO_MAX_MS", org_id))),
        coste_max=float(ajuste(db, "ANALITICA_COSTE_MAX", org_id)),
    )


# ── JSON e i18n ──────────────────────────────────────────────────────────────

def cargar(raw: Any, defecto: Any = None) -> Any:
    if raw is None or raw == "":
        return defecto
    if not isinstance(raw, str):
        return raw
    try:
        valor = json.loads(raw)
    except (TypeError, ValueError):
        return defecto
    return defecto if valor is None else valor


def volcar(valor: Any) -> Optional[str]:
    if valor is None:
        return None
    return json.dumps(valor, ensure_ascii=False, sort_keys=True, default=str)


def texto(i18n: Any, idioma: Optional[str] = None) -> str:
    """El texto en el idioma pedido, o en castellano, o el primero que haya."""
    idioma = idioma_en_curso(idioma)  # PENDIENTE 64: sin idioma, la cadena
    datos = cargar(i18n, {}) if not isinstance(i18n, dict) else i18n
    if not isinstance(datos, dict):
        return str(datos or "")
    return str(datos.get(idioma) or datos.get(IDIOMA_DE_RESPALDO) or next(iter(datos.values()), "") or "")
