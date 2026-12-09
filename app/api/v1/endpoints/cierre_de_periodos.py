"""Cierre de periodos común — `/api/v1/cierre/*` (PENDIENTE 54, docs/CIERRE_DE_PERIODOS.md).

Cerrar y pedir reapertura con `cierre.gestionar`; aprobar o rechazar la reapertura de otra persona con
`cierre.aprobar` (por rol; quien pide no aprueba). Periodos como «AAAA-MM» y reaperturas por su código (RPE-0001),
nunca por id. Todo se audita en el servicio (`app/services/cierre_de_periodos.py`).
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
from app.services import cierre_de_periodos as cierre

router = APIRouter()


class PeriodoIn(BaseModel):
    ambito: str = Field(max_length=20)
    anio: int
    mes: int
    notas: Optional[str] = Field(default=None, max_length=2000)


class ReaperturaIn(BaseModel):
    ambito: str = Field(max_length=20)
    anio: int
    mes: int
    motivo: str = Field(default="", max_length=2000)


class DecisionIn(BaseModel):
    comentario: Optional[str] = Field(default=None, max_length=2000)


@router.get("/periodos", summary="Periodos cerrados por ámbito y peticiones de reapertura")
def listar(db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("cierre.gestionar"))):
    return APIResponse.ok(data=cierre.listar(db, current_user))


@router.post("/periodos", summary="Cerrar un mes de un ámbito (imputaciones, gastos, facturas, ingresos)")
def cerrar(payload: PeriodoIn, db: Session = Depends(get_db),
           current_user: User = Depends(requiere_capacidad("cierre.gestionar"))):
    return APIResponse.ok(data=cierre.cerrar(db, current_user, payload.ambito, payload.anio, payload.mes, payload.notas))


@router.post("/reaperturas", summary="Pedir la reapertura de un mes cerrado (con motivo)")
def pedir(payload: ReaperturaIn, db: Session = Depends(get_db),
          current_user: User = Depends(requiere_capacidad("cierre.gestionar"))):
    return APIResponse.ok(data=cierre.pedir_reapertura(db, current_user, payload.ambito, payload.anio, payload.mes,
                                                       payload.motivo))


@router.post("/reaperturas/{codigo}/aprobar", summary="Aprobar la reapertura de otra persona (SoD)")
def aprobar(codigo: str, payload: DecisionIn, db: Session = Depends(get_db),
            current_user: User = Depends(requiere_capacidad("cierre.aprobar"))):
    return APIResponse.ok(data=cierre.decidir(db, current_user, codigo, True, payload.comentario))


@router.post("/reaperturas/{codigo}/rechazar", summary="Rechazar la reapertura de otra persona (SoD)")
def rechazar(codigo: str, payload: DecisionIn, db: Session = Depends(get_db),
             current_user: User = Depends(requiere_capacidad("cierre.aprobar"))):
    return APIResponse.ok(data=cierre.decidir(db, current_user, codigo, False, payload.comentario))
