"""Auditorías en campo (09-12-2026, PENDIENTE 37; docs/AUDITORIAS.md §17).

Se monta dentro de `/api/v1/auditorias` ANTES que `/{auditoria_id}`. Capacidades en literal en cada firma:

- `auditorias.ver`: la lista de ámbitos, la etiqueta QR de un ámbito y leer un QR (el ámbito y las auditorías suyas que
  la persona tiene por hacer);
- `auditorias.administrar`: alta y cambios de ámbitos y un QR nuevo;
- `auditorias.gestionar`: la auditoría in situ desde una autoevaluación de proveedor o de cliente.
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.auditorias_ficheros import respuesta_de_fichero
from app.core.deps import get_db, requiere_capacidad
from app.core.responses import APIResponse
from app.models.user import User
from app.services.auditorias import ambitos, in_situ
from app.core.topes_de_texto import TextoNombre

router = APIRouter()


def _ok(data):
    return APIResponse.ok(data=data)


class AmbitoIn(BaseModel):
    nombre: str = Field(min_length=1, max_length=200)
    codigo: Optional[str] = Field(None, max_length=60)
    nivel: Optional[str] = Field(None, max_length=20)
    padre_id: Optional[str] = Field(None, max_length=36)
    responsable_id: Optional[str] = Field(None, max_length=36)
    objeto_tipo: Optional[str] = Field(None, max_length=30)
    objeto_id: Optional[str] = Field(None, max_length=36)


class AmbitoCambioIn(BaseModel):
    nombre: Optional[str] = Field(None, max_length=200)
    codigo: Optional[str] = Field(None, max_length=60)
    nivel: Optional[str] = Field(None, max_length=20)
    padre_id: Optional[str] = Field(None, max_length=36)
    responsable_id: Optional[str] = Field(None, max_length=36)
    activo: Optional[bool] = None


class InSituIn(BaseModel):
    tipo: Optional[str] = Field(None, max_length=60)
    plantilla_id: Optional[str] = Field(None, max_length=36)
    version_id: Optional[str] = Field(None, max_length=36)
    titulo: Optional[str] = Field(None, max_length=300)
    fecha_prevista: Optional[str] = Field(None, max_length=10)
    ventana_hasta: Optional[str] = Field(None, max_length=10)
    auditor_usuario_id: Optional[str] = Field(None, max_length=36)
    equipo: Optional[list[TextoNombre]] = Field(None, max_length=50)


@router.get("/ambitos", summary="Ámbitos auditados (árbol), con o sin los inactivos")
def listar_ambitos(todos: bool = Query(False), db: Session = Depends(get_db),
                   current_user: User = Depends(requiere_capacidad("auditorias.ver"))):
    return _ok(ambitos.listar(db, current_user, todos=todos))


@router.get("/ambitos/qr/{codigo}", summary="Leer un QR: el ámbito y sus auditorías por hacer")
def leer_qr(codigo: str, db: Session = Depends(get_db),
            current_user: User = Depends(requiere_capacidad("auditorias.ver"))):
    return _ok(ambitos.por_qr(db, current_user, codigo))


@router.get("/ambitos/{ambito_id}/qr", summary="Etiqueta QR del ámbito (SVG para imprimir)")
def etiqueta_qr(ambito_id: str, db: Session = Depends(get_db),
                current_user: User = Depends(requiere_capacidad("auditorias.ver"))):
    return respuesta_de_fichero(*ambitos.imagen_qr(db, current_user, ambito_id))


@router.post("/ambitos", status_code=201, summary="Nuevo ámbito (con su QR)")
def crear_ambito(payload: AmbitoIn, db: Session = Depends(get_db),
                 current_user: User = Depends(requiere_capacidad("auditorias.administrar"))):
    return _ok(ambitos.crear(db, current_user, payload.model_dump(exclude_unset=True)))


@router.patch("/ambitos/{ambito_id}", summary="Cambiar un ámbito (nombre, código, nivel, padre, responsable, activo)")
def editar_ambito(ambito_id: str, payload: AmbitoCambioIn, db: Session = Depends(get_db),
                  current_user: User = Depends(requiere_capacidad("auditorias.administrar"))):
    return _ok(ambitos.editar(db, current_user, ambito_id, payload.model_dump(exclude_unset=True)))


@router.post("/ambitos/{ambito_id}/qr", summary="QR nuevo del ámbito (el anterior deja de valer)")
def nuevo_qr(ambito_id: str, db: Session = Depends(get_db),
             current_user: User = Depends(requiere_capacidad("auditorias.administrar"))):
    return _ok(ambitos.nuevo_qr(db, current_user, ambito_id))


@router.post("/{auditoria_id}/in-situ", status_code=201,
             summary="Auditoría in situ desde una autoevaluación de proveedor o cliente")
def crear_in_situ(auditoria_id: str, payload: InSituIn, db: Session = Depends(get_db),
                  current_user: User = Depends(requiere_capacidad("auditorias.gestionar"))):
    return _ok(in_situ.crear(db, current_user, auditoria_id, payload.model_dump(exclude_unset=True)))
