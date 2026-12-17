"""Zonas y conductos de la CMDB (IEC 62443-3-2) — `/api/v1/cmdb/zonas/*` (PENDIENTE 54, docs/CMDB_ZONAS_Y_CONDUCTOS.md).

Todo con `cmdb.zonas` (dirección y PM). Zonas, conductos y CI por su código, nunca por id. Cada cambio se audita en el
servicio (`app/services/cmdb_zonas.py`).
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
from app.services import cmdb_zonas as zonas

router = APIRouter()


class ZonaIn(BaseModel):
    name: str = Field(max_length=255)
    descripcion: Optional[str] = Field(default=None, max_length=4000)
    sl_objetivo: Optional[dict] = None
    sl_alcanzado: Optional[dict] = None


class ConductoIn(ZonaIn):
    origen: str = Field(max_length=30)
    destino: str = Field(max_length=30)
    protocolos: Optional[str] = Field(default=None, max_length=255)
    cifrado: bool = False


class AsignarIn(BaseModel):
    zona: Optional[str] = Field(default=None, max_length=30)


@router.get("", summary="Zonas y conductos con su SL objetivo, alcanzado y brecha")
def listar(db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("cmdb.zonas"))):
    return APIResponse.ok(data=zonas.listar(db, current_user.organization_id))


@router.get("/{codigo}/cis", summary="Los CI de una zona")
def cis_de_la_zona(codigo: str, db: Session = Depends(get_db),
                   current_user: User = Depends(requiere_capacidad("cmdb.zonas"))):
    return APIResponse.ok(data=zonas.cis_de_la_zona(db, current_user.organization_id, codigo))


@router.put("/conductos/{codigo}", summary="Crear o cambiar un conducto entre dos zonas")
def guardar_conducto(codigo: str, payload: ConductoIn, db: Session = Depends(get_db),
                     current_user: User = Depends(requiere_capacidad("cmdb.zonas"))):
    return APIResponse.ok(data=zonas.guardar_conducto(db, current_user, codigo, payload.model_dump()))


@router.delete("/conductos/{codigo}", summary="Dar de baja un conducto")
def borrar_conducto(codigo: str, db: Session = Depends(get_db),
                    current_user: User = Depends(requiere_capacidad("cmdb.zonas"))):
    zonas.borrar_conducto(db, current_user, codigo)
    return APIResponse.ok(data={"ok": True})


@router.put("/cis/{codigo}", summary="Asignar un CI a una zona (o dejarlo sin zona)")
def asignar_ci(codigo: str, payload: AsignarIn, db: Session = Depends(get_db),
               current_user: User = Depends(requiere_capacidad("cmdb.zonas"))):
    return APIResponse.ok(data=zonas.asignar_ci(db, current_user, codigo, payload.zona))


@router.put("/{codigo}", summary="Crear o cambiar una zona")
def guardar_zona(codigo: str, payload: ZonaIn, db: Session = Depends(get_db),
                 current_user: User = Depends(requiere_capacidad("cmdb.zonas"))):
    return APIResponse.ok(data=zonas.guardar_zona(db, current_user, codigo, payload.model_dump()))


@router.delete("/{codigo}", summary="Dar de baja una zona (sus CI quedan sin zona y sus conductos de baja)")
def borrar_zona(codigo: str, db: Session = Depends(get_db),
                current_user: User = Depends(requiere_capacidad("cmdb.zonas"))):
    zonas.borrar_zona(db, current_user, codigo)
    return APIResponse.ok(data={"ok": True})
