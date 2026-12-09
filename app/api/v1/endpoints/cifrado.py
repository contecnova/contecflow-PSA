"""Cifrado en reposo con KMS por empresa — `/api/v1/cifrado/*` (PENDIENTE 54, docs/seguridad/cifrado_en_reposo.md).

Todo con `cifrado.administrar` (admin de la empresa). Alta y rotación (`POST /claves`), comprobación con el KMS,
recifrado de los secretos con la clave activa e informe firmado Ed25519 (verificable sin acceso al sistema). Nunca
sale la clave de datos, su sobre ni la clave maestra; la referencia del KMS va enmascarada.
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.deps import requiere_capacidad
from app.core.responses import APIResponse
from app.db.session import get_db
from app.models.user import User
from app.services.cifrado import servicio

router = APIRouter()


class ClaveIn(BaseModel):
    proveedor: str = Field(max_length=20)
    referencia: Optional[str] = Field(default=None, max_length=500)


@router.get("/claves", summary="Claves de la empresa (versiones, proveedor, estado) y proveedores disponibles")
def estado(db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("cifrado.administrar"))):
    return APIResponse.ok(data=servicio.estado(db, current_user.organization_id))


@router.post("/claves", summary="Dar de alta o rotar la clave de la empresa (nueva versión con su KMS)")
def crear(payload: ClaveIn, db: Session = Depends(get_db),
          current_user: User = Depends(requiere_capacidad("cifrado.administrar"))):
    return APIResponse.ok(data=servicio.crear(db, current_user, payload.proveedor, payload.referencia))


@router.post("/claves/comprobar", summary="Comprobar cada versión con su KMS (desenvolver y huella)")
def comprobar(db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("cifrado.administrar"))):
    return APIResponse.ok(data=servicio.comprobar(db, current_user))


@router.post("/claves/recifrar", summary="Pasar los secretos de la empresa a la clave activa")
def recifrar(db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("cifrado.administrar"))):
    return APIResponse.ok(data=servicio.recifrar(db, current_user))


@router.post("/informe", summary="Informe de cifrado en reposo firmado (Ed25519, verificable sin acceso)")
def informe(db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("cifrado.administrar"))):
    return APIResponse.ok(data=servicio.informe(db, current_user))
