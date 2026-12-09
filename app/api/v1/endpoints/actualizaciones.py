"""Actualizaciones de la plataforma (PENDIENTE 53, docs/DECISIONES.md §4; docs/DESPLIEGUE.md).

Ruta de plataforma (`/plataforma`, en `RUTAS_DE_PLATAFORMA`): solo el superadministrador de plataforma (la versión
es de la instalación, no de una empresa). Configuración → Sistema → Actualizaciones.

- `GET  /plataforma/actualizaciones[?refrescar=true]`: versión instalada, publicadas con sus notas, plan N-1,
  solicitudes con sus pasos e historial de versiones (consulta al origen auditada).
- `GET  /plataforma/actualizaciones/aviso`: hay versión nueva / es obligatoria (fuera de N-1), para el aviso.
- `POST /plataforma/actualizaciones/solicitudes` `{version, motivo, referencia_cab?}`: proponer.
- `POST /plataforma/actualizaciones/solicitudes/{codigo}/aprobar` `{comentario?}`: aprobar (otra persona: SoD).
- `POST /plataforma/actualizaciones/solicitudes/{codigo}/rechazar` `{motivo}`.

Cada consulta, propuesta, decisión, paso y resultado queda en la cadena de auditoría de la plataforma.
"""
from typing import Optional

from fastapi import APIRouter, Depends, Path
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.deps import require_superadmin
from app.core.responses import APIResponse
from app.db.session import get_db
from app.models.user import User
from app.services.actualizaciones import servicio as _act

router = APIRouter()

_CODIGO = Path(..., pattern=r"^ACT-\d{4,}$", max_length=20)


class PropuestaIn(BaseModel):
    version: str = Field(..., min_length=5, max_length=40)
    motivo: str = Field(..., min_length=5, max_length=2000)
    referencia_cab: Optional[str] = Field(None, max_length=200)


class AprobacionIn(BaseModel):
    comentario: Optional[str] = Field(None, max_length=2000)


class RechazoIn(BaseModel):
    motivo: str = Field(..., min_length=5, max_length=2000)


@router.get("/actualizaciones", summary="Versión instalada, versiones publicadas y solicitudes de actualización")
def estado(refrescar: bool = False, db: Session = Depends(get_db), current_user: User = Depends(require_superadmin)):
    return APIResponse.ok(data=_act.estado(db, current_user, forzar=refrescar))


@router.get("/actualizaciones/aviso", summary="Aviso de versión nueva u obligatoria (fuera de N-1)")
def aviso(db: Session = Depends(get_db), current_user: User = Depends(require_superadmin)):
    return APIResponse.ok(data=_act.aviso(db, current_user))


@router.post("/actualizaciones/solicitudes", summary="Proponer una actualización (política N-1)")
def proponer(payload: PropuestaIn, db: Session = Depends(get_db), current_user: User = Depends(require_superadmin)):
    sol = _act.proponer(db, current_user, payload.version, payload.motivo, payload.referencia_cab)
    return APIResponse.ok(data=_act.publica(sol))


@router.post("/actualizaciones/solicitudes/{codigo}/aprobar", summary="Aprobar una actualización (SoD: no quien la propuso)")
def aprobar(payload: AprobacionIn, codigo: str = _CODIGO, db: Session = Depends(get_db),
            current_user: User = Depends(require_superadmin)):
    return APIResponse.ok(data=_act.publica(_act.aprobar(db, current_user, codigo, payload.comentario)))


@router.post("/actualizaciones/solicitudes/{codigo}/rechazar", summary="Rechazar una actualización propuesta")
def rechazar(payload: RechazoIn, codigo: str = _CODIGO, db: Session = Depends(get_db),
             current_user: User = Depends(require_superadmin)):
    return APIResponse.ok(data=_act.publica(_act.rechazar(db, current_user, codigo, payload.motivo)))
