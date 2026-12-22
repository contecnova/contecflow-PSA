"""Historial de la importación desde Excel (PENDIENTE 99).

Cada importación confirmada deja su trabajo en `import_jobs`, la tabla del historial de Ajustes › Importar datos
(`GET /billing-reports/import/jobs`): qué tipo, cuántas filas, cuántas nuevas se dieron de alta (y de qué, en
`result_data`), los errores (como mucho `IMPORTAR_ERRORES_EN_HISTORIAL`), quién y cuándo.

- Bien: el trabajo entra en la MISMA transacción que las altas (si se deshacen, tampoco queda el trabajo).
- Mal (filas con errores o una fila que el alta rechaza): todo se deshace y se guarda solo el trabajo fallido, con
  sus errores, en otra transacción. «Nada que importar» no es una importación: no deja trabajo.

Sin el fichero ni su nombre (RGPD: el de personas lleva datos personales), igual que el rastro de la auditoría.
"""
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone

from typing import Any

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errores import ErrorDeDominio
from app.services.textos_de_salida import texto

_logger = logging.getLogger(__name__)

#: Códigos que no son una importación fallida (no se intentó dar de alta nada).
_SIN_TRABAJO = {"importar_nada_que_importar"}


def _a_json(valor) -> str:
    return json.dumps(valor, ensure_ascii=False, default=str)


def _error(fila: int | None, columna: str | None, code: str, params: dict) -> dict:
    """Un error del trabajo: fila, columna (su título), código y parámetros (la pantalla lo traduce) y el texto en el
    idioma de quien importa (por si el código deja de existir)."""
    return {"row": fila, "field": columna, "code": code, "params": params, "error": texto(code, params)}


def _errores_de_filas(definicion: Any, filas: list) -> list[dict]:
    titulos = {c.clave: texto(f"importar.col.{definicion.tipo}.{c.clave}") for c in definicion.columnas}  # = motor.titulo
    return [_error(f.numero, titulos.get(e["columna"]), e["code"], e["params"])
            for f in filas for e in f.errores][:settings.IMPORTAR_ERRORES_EN_HISTORIAL]


def _trabajo(usuario, definicion: Any, totales: dict, **campos):
    from app.models.billing_reports import ImportJob
    filas = sum(totales.values())
    return ImportJob(entity_type=definicion.tipo, total_rows=filas, processed=filas, created_by=usuario.id,
                     completed_at=datetime.now(timezone.utc), **campos)


def hecha(db: Session, usuario, definicion: Any, totales: dict, creados: dict) -> None:
    """El trabajo de una importación confirmada (dentro de su transacción)."""
    from app.models.billing_reports import ImportStatus
    db.add(_trabajo(usuario, definicion, totales, status=ImportStatus.completed, succeeded=totales["nuevas"],
                    failed_rows=0, errors=_a_json([]),
                    result_data=_a_json({"creados": creados, "repetidas": totales["repetidas"]})))


def fallida(db: Session, usuario, definicion: Any, filas: list, totales: dict, e: ErrorDeDominio) -> None:
    """El trabajo de una importación que no entró (ya deshecha): sus errores, en otra transacción. Si no se puede
    guardar, se anota y sale el error de la importación, no este."""
    if e.code in _SIN_TRABAJO:
        return
    from app.models.billing_reports import ImportStatus
    errores = _errores_de_filas(definicion, filas) if totales["con_errores"] else [
        _error((e.params or {}).get("fila"), None, e.code or "importar_fila_fallida", dict(e.params or {}))]
    try:
        db.add(_trabajo(usuario, definicion, totales, status=ImportStatus.failed, succeeded=0,
                        failed_rows=totales["con_errores"] or 1, errors=_a_json(errores),
                        result_data=_a_json({"creados": {}, "repetidas": totales["repetidas"]})))
        db.commit()
    except Exception:  # noqa: BLE001 — el historial no tapa el error de la importación
        _logger.warning("No se pudo guardar el trabajo de la importación fallida (%s)", definicion.tipo, exc_info=True)
        db.rollback()
