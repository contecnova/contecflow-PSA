"""Identidad externa: vínculo con el bot de Teams e identificadores reclamables (29-11-2026).

Docs: docs/seguridad/multitenant.md §6.1 y §6.2.

- `/identidad-externa/teams/...`: la persona pide su código para `vincular <código>`,
  ve y quita su vínculo (`integraciones.usar`); quien administra integraciones ve y
  quita los de su empresa (`integraciones.administrar`).
- `/identidad-externa/identificadores...`: estado de los identificadores que la
  empresa declara (verificado, en conflicto con otra, a quién se entrega) y la
  prueba de propiedad (`integraciones.administrar`).

Todo trabaja en la empresa de la sesión; las altas, bajas y verificaciones quedan
en la auditoría desde los servicios.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.deps import requiere_capacidad
from app.core.responses import APIListResponse, APIResponse
from app.db.session import get_db
from app.models.user import User
from app.services import identificadores_reclamables as ident
from app.services import vinculos_de_bot

router = APIRouter()


class ValorIn(BaseModel):
    valor: str = Field(..., min_length=1, max_length=255)


class CodigoIn(BaseModel):
    codigo: str = Field(..., min_length=4, max_length=32)


# ── Teams: vínculo por persona ───────────────────────────────────────────────

@router.post("/teams/codigo", summary="Código de un solo uso para vincular mi usuario de Teams")
def codigo_de_teams(db: Session = Depends(get_db),
                    usuario: User = Depends(requiere_capacidad("integraciones.usar"))):
    return APIResponse.ok(data=vinculos_de_bot.generar_codigo(db, usuario))


@router.get("/teams/mios", summary="Mis vínculos con Teams")
def mis_vinculos(db: Session = Depends(get_db),
                 usuario: User = Depends(requiere_capacidad("integraciones.usar"))):
    return APIListResponse.ok(items=vinculos_de_bot.mis_vinculos(db, usuario))


@router.delete("/teams/mios/{vinculo_id}", summary="Quitar mi vínculo con Teams")
def quitar_mi_vinculo(vinculo_id: str, db: Session = Depends(get_db),
                      usuario: User = Depends(requiere_capacidad("integraciones.usar"))):
    vinculos_de_bot.quitar(db, usuario, vinculo_id)
    return APIResponse.ok(data={"ok": True})


@router.get("/teams/vinculos", summary="Vínculos con Teams de la empresa")
def vinculos_de_la_empresa(db: Session = Depends(get_db),
                           usuario: User = Depends(requiere_capacidad("integraciones.administrar"))):
    return APIListResponse.ok(items=vinculos_de_bot.vinculos_de_la_empresa(db, usuario))


@router.delete("/teams/vinculos/{vinculo_id}", summary="Quitar un vínculo con Teams de la empresa")
def quitar_vinculo(vinculo_id: str, db: Session = Depends(get_db),
                   usuario: User = Depends(requiere_capacidad("integraciones.administrar"))):
    vinculos_de_bot.quitar(db, usuario, vinculo_id, como_administrador=True)
    return APIResponse.ok(data={"ok": True})


# ── Identificadores reclamables ──────────────────────────────────────────────

@router.get("/identificadores", summary="Identificadores que declara la empresa, su verificación y conflictos")
def estado_de_identificadores(db: Session = Depends(get_db),
                              usuario: User = Depends(requiere_capacidad("integraciones.administrar"))):
    return APIListResponse.ok(items=ident.estado(db, usuario.organization_id))


@router.post("/identificadores/{espacio}/verificar", summary="Iniciar la prueba de propiedad de un identificador")
def verificar_identificador(espacio: str, payload: ValorIn, db: Session = Depends(get_db),
                            usuario: User = Depends(requiere_capacidad("integraciones.administrar"))):
    return APIResponse.ok(data=ident.iniciar_verificacion(db, usuario, espacio, payload.valor))


@router.post("/identificadores/{espacio}/confirmar", summary="Confirmar el código recibido por correo")
def confirmar_identificador(espacio: str, payload: CodigoIn, db: Session = Depends(get_db),
                            usuario: User = Depends(requiere_capacidad("integraciones.administrar"))):
    return APIResponse.ok(data=ident.confirmar_codigo(db, usuario, espacio, payload.codigo))


@router.post("/identificadores/dominio_portal/comprobar", summary="Comprobar el registro TXT del dominio propio")
def comprobar_dominio(payload: ValorIn, db: Session = Depends(get_db),
                      usuario: User = Depends(requiere_capacidad("integraciones.administrar"))):
    return APIResponse.ok(data=ident.comprobar_dns(db, usuario, payload.valor))
