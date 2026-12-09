"""Clasificación de la información — `/api/v1/clasificacion/*` (PENDIENTE 54, docs/seguridad/clasificacion_de_la_informacion.md).

- `GET /niveles`: el catálogo de la empresa (para pintar la marca y elegir nivel); cualquier persona de la empresa.
- `GET /niveles/admin`, `PUT /niveles/{clave}`, `DELETE /niveles/{clave}`: catálogo con su uso
  (`clasificacion.administrar`).
- `PUT /proyectos/{codigo}` y `PUT /tickets/{numero}`: nivel de un proyecto o de un ticket que la persona ve
  (`clasificacion.asignar`). Por código y número, nunca por id. Todo se audita en el servicio.
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, requiere_capacidad
from app.core.responses import APIResponse
from app.db.session import get_db
from app.models.user import User
from app.services import clasificacion

router = APIRouter()


class NivelIn(BaseModel):
    nombre: Optional[str] = Field(default=None, max_length=80)
    descripcion: Optional[str] = Field(default=None, max_length=2000)
    base: Optional[str] = Field(default=None, max_length=20)
    orden: Optional[int] = None
    color: Optional[str] = Field(default=None, max_length=20)
    exportable: bool = True
    prototipo: bool = False
    activo: bool = True


class AsignarIn(BaseModel):
    nivel: Optional[str] = Field(default=None, max_length=20)


@router.get("/niveles", summary="Niveles de clasificación de la empresa (marca y selector)")
def niveles(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return APIResponse.ok(data=clasificacion.catalogo(db, current_user.organization_id))


@router.get("/niveles/admin", summary="Catálogo de niveles con su uso (administrar)")
def niveles_admin(db: Session = Depends(get_db),
                  current_user: User = Depends(requiere_capacidad("clasificacion.administrar"))):
    return APIResponse.ok(data=clasificacion.admin(db, current_user.organization_id))


@router.put("/niveles/{clave}", summary="Crear o cambiar un nivel (los de D6 se personalizan, no se borran)")
def guardar(clave: str, payload: NivelIn, db: Session = Depends(get_db),
            current_user: User = Depends(requiere_capacidad("clasificacion.administrar"))):
    return APIResponse.ok(data=clasificacion.guardar(db, current_user, clave, payload.model_dump()))


@router.delete("/niveles/{clave}", summary="Borrar un nivel propio sin uso (un nivel D6 vuelve a su forma)")
def borrar(clave: str, db: Session = Depends(get_db),
           current_user: User = Depends(requiere_capacidad("clasificacion.administrar"))):
    clasificacion.borrar(db, current_user, clave)
    return APIResponse.ok(data={"ok": True})


@router.put("/proyectos/{codigo}", summary="Nivel de clasificación de un proyecto (por su código)")
def asignar_proyecto(codigo: str, payload: AsignarIn, db: Session = Depends(get_db),
                     current_user: User = Depends(requiere_capacidad("clasificacion.asignar"))):
    return APIResponse.ok(data=clasificacion.asignar(db, current_user, "proyecto", codigo, payload.nivel))


@router.put("/tickets/{numero}", summary="Nivel de clasificación de un ticket (por su número)")
def asignar_ticket(numero: str, payload: AsignarIn, db: Session = Depends(get_db),
                   current_user: User = Depends(requiere_capacidad("clasificacion.asignar"))):
    return APIResponse.ok(data=clasificacion.asignar(db, current_user, "ticket", numero, payload.nivel))
