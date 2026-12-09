"""Almacenamiento S3 por empresa (PENDIENTE 52, 09-12-2026; docs/ALMACENAMIENTO.md).

Configuración → Organización → Almacenamiento. Solo la administración de la empresa (`org.administrar`); todo sobre la
empresa de la sesión. El destino y sus claves se guardan con `PUT /settings/integrations/almacen_empresa/{campo}`
(registro cifrado; los secretos nunca se devuelven).

- `GET  /settings/almacen`: modo, cifrado, destino (sin secretos), última prueba y migraciones.
- `PUT  /settings/almacen` `{modo?, cifrado?}`: dónde se escribe a partir de ahora y el cifrado en reposo.
- `POST /settings/almacen/probar`: prueba de conexión de verdad (bucket, escribir cifrado, leer, borrar).
- `POST /settings/almacen/migraciones` `{destino}`: trasladar los ficheros al otro destino (en el worker).
- `POST /settings/almacen/migraciones/{codigo}/reanudar`: seguir una interrumpida o con fallos desde su cursor.
"""
from typing import Optional

from fastapi import APIRouter, Depends, Path
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.deps import requiere_capacidad
from app.core.responses import APIResponse
from app.db.session import get_db
from app.models.user import User
from app.services import almacen_migracion as _mig
from app.services import almacen_por_empresa as _alm

router = APIRouter()

_CODIGO = Path(..., pattern=r"^MIG-\d{4,}$", max_length=20)


class AjusteIn(BaseModel):
    modo: Optional[str] = Field(None, max_length=20)
    cifrado: Optional[str] = Field(None, max_length=20)


class MigracionIn(BaseModel):
    destino: str = Field(..., max_length=20)


@router.get("/almacen", summary="Almacenamiento de la empresa: destino, cifrado, prueba y migraciones")
def ver(db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("org.administrar"))):
    return APIResponse.ok(data=_alm.estado(db, current_user.organization_id))


@router.put("/almacen", summary="Cambiar el modo (plataforma o propio) y el cifrado en reposo")
def guardar(payload: AjusteIn, db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("org.administrar"))):
    return APIResponse.ok(data=_alm.guardar(db, current_user, current_user.organization_id,
                                            modo=payload.modo, cifrado=payload.cifrado))


@router.post("/almacen/probar", summary="Probar la conexión con el destino propio")
def probar(db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("org.administrar"))):
    return APIResponse.ok(data=_alm.probar(db, current_user, current_user.organization_id))


@router.post("/almacen/migraciones", summary="Trasladar los ficheros de la empresa al otro destino")
def migrar(payload: MigracionIn, db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("org.administrar"))):
    return APIResponse.ok(data=_mig.iniciar(db, current_user, current_user.organization_id, payload.destino))


@router.post("/almacen/migraciones/{codigo}/reanudar", summary="Reanudar una migración interrumpida o con fallos")
def reanudar(codigo: str = _CODIGO, db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("org.administrar"))):
    return APIResponse.ok(data=_mig.reanudar(db, current_user, current_user.organization_id, codigo))
