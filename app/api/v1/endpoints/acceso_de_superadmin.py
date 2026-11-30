"""Empresa elegida del superadmin (30-11-2026, docs/seguridad/multitenant.md §5.1 y §7).

Ruta de plataforma (`/plataforma`, en `RUTAS_DE_PLATAFORMA`): solo el superadmin.

- `GET /plataforma/acceso-empresa`: la empresa elegida de esta sesión (o null) y los límites.
- `GET /plataforma/acceso-empresa/empresas`: las empresas activas entre las que elegir.
- `POST /plataforma/acceso-empresa` `{organization_id, motivo, minutos?}`: elige (o cambia).
- `DELETE /plataforma/acceso-empresa`: sale de la empresa elegida.

Elegir, cambiar y salir quedan en la auditoría de la empresa y en la de la plataforma.
"""
from typing import Optional

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.deps import require_superadmin
from app.db.session import get_db
from app.models.user import User
from app.core.responses import APIResponse
from app.services import acceso_de_superadmin as _acceso

router = APIRouter()


class EleccionDeEmpresaIn(BaseModel):
    organization_id: str = Field(..., min_length=1, max_length=36)
    motivo: str = Field(..., min_length=3, max_length=500)
    minutos: Optional[int] = Field(None, ge=5, le=1440)


def _estado(db: Session, user: User, request: Request) -> dict:
    sid = _acceso.sid_de_la_peticion(request)
    acceso = _acceso.vigente(db, user, sid)
    return {"acceso": _acceso.resumen(db, acceso), "con_sesion": bool(sid), **_acceso.configuracion(db)}


@router.get("/acceso-empresa", summary="Empresa elegida de la sesión del superadmin")
def estado_de_acceso(request: Request, db: Session = Depends(get_db),
                     current_user: User = Depends(require_superadmin)):
    return APIResponse.ok(data=_estado(db, current_user, request))


@router.get("/acceso-empresa/empresas", summary="Empresas activas entre las que elegir")
def empresas(db: Session = Depends(get_db), current_user: User = Depends(require_superadmin)):
    return APIResponse.ok(data=_acceso.empresas_para_elegir(db))


@router.post("/acceso-empresa", summary="Elegir (o cambiar) la empresa de la sesión, con motivo")
def elegir_empresa(payload: EleccionDeEmpresaIn, request: Request, db: Session = Depends(get_db),
                   current_user: User = Depends(require_superadmin)):
    from app.core.network import extract_client_ip
    _acceso.elegir(db, current_user, _acceso.sid_de_la_peticion(request), payload.organization_id,
                   payload.motivo, payload.minutos, ip=extract_client_ip(request))
    return APIResponse.ok(data=_estado(db, current_user, request))


@router.delete("/acceso-empresa", summary="Salir de la empresa elegida")
def salir_de_empresa(request: Request, db: Session = Depends(get_db),
                     current_user: User = Depends(require_superadmin)):
    _acceso.salir(db, current_user, _acceso.sid_de_la_peticion(request), "salida")
    return APIResponse.ok(data=_estado(db, current_user, request))
