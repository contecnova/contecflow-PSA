"""Elevación temporal de privilegios (JIT) — `/api/v1/pam/*` (PENDIENTE 54, docs/seguridad/elevacion_temporal.md).

Pedir y ver las propias con `pam.pedir`; aprobar, rechazar y revocar las de otros con `pam.aprobar` (por rol, nunca
elevada; quien pide no aprueba). Las elevaciones se nombran por su código (ELV-0001), nunca por id. Todo cambio va a
la cadena de auditoría en el servicio (`app/services/pam.py`).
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
from app.services import pam
from app.core.topes_de_texto import TextoCodigo

router = APIRouter()


class PeticionIn(BaseModel):
    capacidades: list[TextoCodigo] = Field(default_factory=list, max_length=50)
    motivo: str = Field(default="", max_length=2000)
    minutos: Optional[int] = None


class DecisionIn(BaseModel):
    comentario: Optional[str] = Field(default=None, max_length=2000)


@router.get("/elevaciones", summary="Mis elevaciones (y las de la empresa si apruebo), con lo que puedo pedir")
def listar(db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("pam.pedir"))):
    return APIResponse.ok(data=pam.listar(db, current_user))


@router.post("/elevaciones", summary="Pedir una elevación temporal (motivo y minutos)")
def pedir(payload: PeticionIn, db: Session = Depends(get_db),
          current_user: User = Depends(requiere_capacidad("pam.pedir"))):
    return APIResponse.ok(data=pam.pedir(db, current_user, payload.capacidades, payload.motivo, payload.minutos))


@router.post("/elevaciones/{codigo}/aprobar", summary="Aprobar una elevación de otra persona (SoD)")
def aprobar(codigo: str, payload: DecisionIn, db: Session = Depends(get_db),
            current_user: User = Depends(requiere_capacidad("pam.aprobar"))):
    return APIResponse.ok(data=pam.decidir(db, current_user, codigo, True, payload.comentario))


@router.post("/elevaciones/{codigo}/rechazar", summary="Rechazar una elevación de otra persona (SoD)")
def rechazar(codigo: str, payload: DecisionIn, db: Session = Depends(get_db),
             current_user: User = Depends(requiere_capacidad("pam.aprobar"))):
    return APIResponse.ok(data=pam.decidir(db, current_user, codigo, False, payload.comentario))


@router.post("/elevaciones/{codigo}/terminar", summary="Cancelar o terminar la mía, o revocar la de otro (aprobador)")
def terminar(codigo: str, payload: DecisionIn, db: Session = Depends(get_db),
             current_user: User = Depends(requiere_capacidad("pam.pedir"))):
    return APIResponse.ok(data=pam.terminar(db, current_user, codigo, payload.comentario))
