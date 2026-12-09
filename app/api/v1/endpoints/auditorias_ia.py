"""Auditorías F7: IA opcional por empresa, siempre como propuesta (D11; docs/AUDITORIAS.md §16.4).

Se monta DENTRO del router de `auditorias.py` (prefijo `/api/v1/auditorias`) y antes de `/{auditoria_id}`. La
lógica, la gobernanza (Hub de IA, clasificación, proveedor local) y el registro están en
`app/services/auditorias/ia.py`. Ninguna ruta guarda lo que propone la IA: la persona lo confirma por las rutas de
siempre (constructor, hallazgo a mano, acciones). Capacidades en literal en cada firma.
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.deps import get_db, requiere_capacidad
from app.core.responses import APIResponse
from app.models.user import User
from app.services.auditorias import ia

router = APIRouter()


class PreguntasIaIn(BaseModel):
    norma: Optional[str] = Field(None, max_length=80)
    texto: Optional[str] = Field(None, max_length=20000)
    idioma: Optional[str] = Field(None, max_length=5)


class IdiomaIn(BaseModel):
    idioma: Optional[str] = Field(None, max_length=5)


class RespuestasIaIn(BaseModel):
    idioma: Optional[str] = Field(None, max_length=5)
    todas: bool = False


class ConfiguracionIaIn(BaseModel):
    ia_activada: Optional[bool] = None


@router.get("/configuracion/ia", summary="¿Está activada la IA de auditorías? (tope de clasificación y proveedor local)")
def ver_configuracion_ia(db: Session = Depends(get_db),
                         current_user: User = Depends(requiere_capacidad("auditorias.ver"))):
    return APIResponse.ok(data=ia.ver_configuracion(db, current_user))


@router.patch("/configuracion/ia", summary="Activar o apagar la IA de auditorías para la empresa")
def guardar_configuracion_ia(payload: ConfiguracionIaIn, db: Session = Depends(get_db),
                             current_user: User = Depends(requiere_capacidad("auditorias.administrar"))):
    return APIResponse.ok(data=ia.guardar_configuracion(db, current_user, payload.model_dump(exclude_unset=True)))


@router.post("/ia/preguntas", summary="Proponer preguntas a partir de una norma o un texto (no guarda nada)")
def proponer_preguntas(payload: PreguntasIaIn, db: Session = Depends(get_db),
                       current_user: User = Depends(requiere_capacidad("auditorias.plantillas"))):
    return APIResponse.ok(data=ia.proponer_preguntas(db, current_user, payload.model_dump(exclude_unset=True)))


@router.post("/{auditoria_id}/ia/resumen", summary="Resumen propuesto de la auditoría (no guarda nada)")
def resumir(auditoria_id: str, payload: IdiomaIn, db: Session = Depends(get_db),
            current_user: User = Depends(requiere_capacidad("auditorias.gestionar"))):
    return APIResponse.ok(data=ia.resumir(db, current_user, auditoria_id, payload.idioma))


@router.post("/{auditoria_id}/ia/hallazgos", summary="Hallazgos, causa raíz y acción propuestos (no crea nada)")
def proponer_hallazgos(auditoria_id: str, payload: IdiomaIn, db: Session = Depends(get_db),
                       current_user: User = Depends(requiere_capacidad("auditorias.gestionar"))):
    return APIResponse.ok(data=ia.proponer_hallazgos(db, current_user, auditoria_id, payload.idioma))


@router.post("/{auditoria_id}/ia/respuestas", summary="Respuestas propuestas para lo que falta (no guarda nada)")
def proponer_respuestas(auditoria_id: str, payload: RespuestasIaIn, db: Session = Depends(get_db),
                        current_user: User = Depends(requiere_capacidad("auditorias.ejecutar"))):
    return APIResponse.ok(data=ia.proponer_respuestas(db, current_user, auditoria_id, payload.idioma, payload.todas))
