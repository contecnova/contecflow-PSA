"""Auditorías F4: trabajo sin conexión en el móvil (PWA, D7; docs/AUDITORIAS.md §13).

Se monta dentro de `/api/v1/auditorias` ANTES que `/{auditoria_id}` (igual que la planificación de F3). La subida
de lo hecho sin conexión va por las rutas de siempre de F2 (empezar, respuestas, evidencias, firmas, enviar), que
aceptan el bloque `sin_conexion` para el registro; aquí solo lo nuevo. Capacidades en literal en cada firma:

- `auditorias.ver`: la lista para llevar y las copias en conflicto (el servicio acota: las propias; con
  `auditorias.gestionar`, las de la empresa) y sus ficheros;
- `auditorias.ejecutar`: el paquete de una auditoría, depositar una copia en conflicto y sus ficheros, aplicarla
  y descartarla (quien la hizo; descartar también quien gestiona);
- `auditorias.administrar`: la política de la copia local de la empresa.
"""
from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.auditorias_ficheros import leer_con_tope, respuesta_de_fichero
from app.core.deps import get_db, requiere_capacidad
from app.core.responses import APIResponse
from app.models.user import User
from app.services.auditorias import sin_conexion

router = APIRouter()


def _ok(data):
    return APIResponse.ok(data=data)


class CopiaIn(BaseModel):
    clave: str = Field(min_length=1, max_length=80)
    motivo: Optional[str] = Field(None, max_length=40)
    respuestas: list[dict[str, Any]] = Field(default_factory=list, max_length=1000)
    evidencias: list[dict[str, Any]] = Field(default_factory=list, max_length=200)
    sin_conexion: Optional[dict[str, Any]] = None


class MotivoIn(BaseModel):
    motivo: str = Field(min_length=1, max_length=2000)


class ConfiguracionSinConexionIn(BaseModel):
    dias_copia_local: Optional[int] = Field(None, ge=sin_conexion.DIAS_COPIA_MIN, le=sin_conexion.DIAS_COPIA_MAX)
    dias_descarga: Optional[int] = Field(None, ge=sin_conexion.DIAS_DESCARGA_MIN, le=sin_conexion.DIAS_DESCARGA_MAX)
    borrar_local_al_salir: Optional[bool] = None
    ubicacion_permitida: Optional[bool] = None
    fotos_max: Optional[int] = Field(None, ge=0, le=100)
    foto_max_kb: Optional[int] = Field(None, ge=0, le=51200)
    video_max_kb: Optional[int] = Field(None, ge=0, le=sin_conexion.VIDEO_MAX_KB)


# ── Lectura (rutas fijas antes que /{auditoria_id}) ──────────────────────────

@router.get("/sin-conexion", summary="Auditorías que esta persona puede llevarse al móvil y política de la copia local")
def ver_descargables(db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("auditorias.ver"))):
    return _ok(sin_conexion.descargables(db, current_user))


@router.get("/copias-sin-conexion", summary="Copias de trabajo sin conexión que no se pudieron aplicar")
def listar_copias(auditoria_id: Optional[str] = Query(None, max_length=36),
                  estado: Optional[str] = Query(None, max_length=15), db: Session = Depends(get_db),
                  current_user: User = Depends(requiere_capacidad("auditorias.ver"))):
    return _ok(sin_conexion.listar_copias(db, current_user, auditoria_id=auditoria_id, estado=estado))


@router.get("/copias-sin-conexion/{copia_id}/ficheros/{document_id}", summary="Fichero de una copia sin conexión")
def ver_fichero(copia_id: str, document_id: str, db: Session = Depends(get_db),
                current_user: User = Depends(requiere_capacidad("auditorias.ver"))):
    contenido, tipo, nombre = sin_conexion.contenido_de_fichero(db, current_user, copia_id, document_id)
    return respuesta_de_fichero(contenido, tipo, nombre)


@router.get("/configuracion/sin-conexion", summary="Política de la copia local y límites del móvil")
def ver_configuracion(db: Session = Depends(get_db),
                      current_user: User = Depends(requiere_capacidad("auditorias.ver"))):
    return _ok(sin_conexion.ver_configuracion(db, current_user))


@router.get("/{auditoria_id}/sin-conexion", summary="Paquete para ejecutar la auditoría sin conexión")
def ver_paquete(auditoria_id: str, request: Request, db: Session = Depends(get_db),
                current_user: User = Depends(requiere_capacidad("auditorias.ejecutar"))):
    return _ok(sin_conexion.paquete(db, current_user, auditoria_id, dispositivo=request.headers.get("user-agent")))


# ── Escritura ────────────────────────────────────────────────────────────────

@router.patch("/configuracion/sin-conexion", summary="Cambiar la política de la copia local y los límites del móvil")
def guardar_configuracion(payload: ConfiguracionSinConexionIn, db: Session = Depends(get_db),
                          current_user: User = Depends(requiere_capacidad("auditorias.administrar"))):
    return _ok(sin_conexion.guardar_configuracion(db, current_user, payload.model_dump(exclude_unset=True)))


@router.post("/{auditoria_id}/sin-conexion/copias", status_code=201,
             summary="Guardar lo hecho sin conexión que no se pudo aplicar (idempotente por clave)")
def depositar(auditoria_id: str, payload: CopiaIn, db: Session = Depends(get_db),
              current_user: User = Depends(requiere_capacidad("auditorias.ejecutar"))):
    return _ok(sin_conexion.depositar(db, current_user, auditoria_id, payload.model_dump()))


@router.post("/copias-sin-conexion/{copia_id}/ficheros", summary="Fichero de una evidencia de la copia (Documentos)")
def subir_fichero(copia_id: str, fichero: UploadFile = File(...), local_id: str = Form(..., max_length=80),
                  db: Session = Depends(get_db),
                  current_user: User = Depends(requiere_capacidad("auditorias.ejecutar"))):
    return _ok(sin_conexion.subir_fichero(db, current_user, copia_id, local_id, fichero,
                                          leer_con_tope(db, getattr(current_user, "organization_id", None),
                                                        fichero)))


@router.post("/copias-sin-conexion/{copia_id}/aplicar", summary="Aplicar la copia (quien la hizo, con la auditoría en curso)")
def aplicar(copia_id: str, db: Session = Depends(get_db),
            current_user: User = Depends(requiere_capacidad("auditorias.ejecutar"))):
    return _ok(sin_conexion.aplicar(db, current_user, copia_id))


@router.post("/copias-sin-conexion/{copia_id}/descartar", summary="Dar la copia por resuelta sin aplicarla (con motivo)")
def descartar(copia_id: str, payload: MotivoIn, db: Session = Depends(get_db),
              current_user: User = Depends(requiere_capacidad("auditorias.ejecutar"))):
    return _ok(sin_conexion.descartar(db, current_user, copia_id, payload.motivo))
