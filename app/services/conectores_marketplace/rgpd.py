"""RGPD de lo traído por los conectores del marketplace (09-12-2026, PENDIENTE 42).

Lo que guarda `registros_de_conector` de una persona (empleado de Workday/BambooHR, candidato de
Greenhouse, usuario de Google Workspace, asignado de Azure DevOps) se encuentra por su **correo**,
tenga o no cuenta en contecflow:

- **Copia** (art. 15/20): sus filas, sin el id externo ni la huella.
- **Supresión** (art. 17): se borran sus filas (son una copia de la fuente: el dato original sigue en
  el sistema del proveedor, donde la empresa debe tramitarlo también). Antes, 409 si alguna está bajo
  bloqueo legal (`exigir_sin_bloqueo_legal`), sin tocar nada.

Lo enlaza `app/services/cab_service/gdpr.py`. La copia genérica (`rgpd_cobertura`) también alcanza
la tabla por `correo` y `user_id` para quien es usuario.
"""
from __future__ import annotations

import json
from typing import Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.conectores_marketplace import RegistroDeConector

TIPO = "registros_de_conector"


def registros_de(db: Session, email: Optional[str], org: Optional[str]) -> list:
    if not email or not org:
        return []
    return (db.query(RegistroDeConector)
            .filter(RegistroDeConector.organization_id == org,
                    func.lower(RegistroDeConector.correo) == email.strip().lower()).all())


def hay_datos(db: Session, email: Optional[str], org: Optional[str]) -> bool:
    return bool(registros_de(db, email, org))


def copia(db: Session, email: Optional[str], org: Optional[str]) -> dict:
    return {"connector_records": [{
        "conector": r.proveedor, "entidad": r.entidad, "codigo": r.codigo, "nombre": r.nombre, "correo": r.correo,
        "inicio": r.inicio.isoformat() if r.inicio else None, "fin": r.fin.isoformat() if r.fin else None,
        "estado": r.estado, "datos": json.loads(r.datos) if r.datos else None,
        "visto_en": r.visto_en.isoformat() if r.visto_en else None,
    } for r in registros_de(db, email, org)]}


def exigir_sin_bloqueo_legal(db: Session, email: Optional[str], org: Optional[str]) -> None:
    from app.db.bloqueo_legal import _bloqueo_de, bloqueos_activos
    filas = registros_de(db, email, org)
    if not filas:
        return
    activos = bloqueos_activos(db, org)
    casos = sorted({b.case_reference for b in (_bloqueo_de(TIPO, f, activos) for f in filas) if b is not None})
    if casos:
        from app.core.codigos_de_error import error
        raise error(409, "bloqueo_legal_no_suprimible", casos=", ".join(casos),
                    detail="Datos traídos por un conector bajo bloqueo legal: " + ", ".join(casos))


def suprimir(db: Session, email: Optional[str], org: Optional[str]) -> dict:
    """Borra sus filas. No confirma (va en la transacción de la solicitud)."""
    filas = registros_de(db, email, org)
    for f in filas:
        db.delete(f)
    return {"erased": len(filas)}
