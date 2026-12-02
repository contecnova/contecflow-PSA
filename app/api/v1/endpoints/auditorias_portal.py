"""Auditorías F5: autoevaluaciones desde los portales (docs/AUDITORIAS.md §14). Dos routers con las MISMAS rutas
sobre la misma lógica (`app/services/auditorias/externos.py`, que usa la ejecución común de F2):

- `router_proveedor`, montado en `/api/v1/supplier-portal/autoevaluaciones`: contactos del portal de su proveedor
  (`proveedores.portal`; el proveedor sale SIEMPRE de la ficha de quien llama, ninguna ruta lo recibe);
- `router_cliente`, montado en `/api/v1/portal/autoevaluaciones`: usuarios del portal de clientes
  (`get_current_client`, la sesión del portal; la empresa cliente sale de su cuenta).

Solo ven lo asignado a SU proveedor o SU cliente (otra auditoría: 404, como si no existiera). Cada vista y cada
acción quedan en la auditoría encadenada con la persona.
"""
from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.auditorias_ficheros import respuesta_de_fichero
from app.api.v1.endpoints.client_portal import get_current_client
from app.core.deps import requiere_capacidad
from app.core.network import ip_del_cliente
from app.core.responses import APIResponse
from app.db.session import get_db
from app.models.client_portal import ClientUser
from app.models.user import User
from app.services.auditorias import externos

router_proveedor = APIRouter()
router_cliente = APIRouter()


def _ok(data):
    return APIResponse.ok(data=data)


class EmpezarIn(BaseModel):
    ubicacion: Optional[dict[str, Any]] = None
    idioma: Optional[str] = Field(None, max_length=5)


class RespuestasIn(BaseModel):
    respuestas: list[dict[str, Any]] = Field(default_factory=list, max_length=1000)


def _leer(db: Session, org: str, fichero: UploadFile) -> bytes:
    from app.api.v1.endpoints.auditorias_externos import _leer_publico
    return _leer_publico(fichero, org, db)


def _fichero(contenido: bytes, tipo: str, nombre: str):
    return respuesta_de_fichero(contenido, tipo, nombre)


def _con_ip(actor, request: Request):
    actor.ip = (ip_del_cliente(request) or "")[:64] or None
    return actor


# ── Portal del proveedor (`proveedores.portal`) ──────────────────────────────

@router_proveedor.get("", summary="Autoevaluaciones de mi proveedor")
def prov_listar(db: Session = Depends(get_db), u: User = Depends(requiere_capacidad("proveedores.portal"))):
    return _ok(externos.portal_listar(db, externos.actor_de_proveedor(db, u)))


@router_proveedor.get("/{auditoria_id}", summary="Una autoevaluación de mi proveedor")
def prov_ficha(auditoria_id: str, db: Session = Depends(get_db),
               u: User = Depends(requiere_capacidad("proveedores.portal"))):
    return _ok(externos.portal_ficha(db, externos.actor_de_proveedor(db, u), auditoria_id))


@router_proveedor.post("/{auditoria_id}/empezar", summary="Empezar a responderla")
def prov_empezar(auditoria_id: str, payload: EmpezarIn, request: Request, db: Session = Depends(get_db),
                 u: User = Depends(requiere_capacidad("proveedores.portal"))):
    actor = _con_ip(externos.actor_de_proveedor(db, u, escribir=True), request)
    a = externos.portal_auditoria(db, actor, auditoria_id)
    return _ok(externos.empezar(db, actor, a, payload.model_dump(exclude_unset=True),
                                dispositivo=request.headers.get("user-agent")))


@router_proveedor.put("/{auditoria_id}/respuestas", summary="Guardar respuestas (evaluación común)")
def prov_responder(auditoria_id: str, payload: RespuestasIn, request: Request, db: Session = Depends(get_db),
                   u: User = Depends(requiere_capacidad("proveedores.portal"))):
    actor = _con_ip(externos.actor_de_proveedor(db, u, escribir=True), request)
    return _ok(externos.responder(db, actor, externos.portal_auditoria(db, actor, auditoria_id), payload.respuestas))


@router_proveedor.post("/{auditoria_id}/evidencias", status_code=201, summary="Subir una evidencia")
def prov_evidencia(auditoria_id: str, request: Request, fichero: UploadFile = File(...), tipo: str = Form("adjunto"),
                   pregunta: Optional[str] = Form(None, max_length=80),
                   tomada_en: Optional[str] = Form(None, max_length=40), db: Session = Depends(get_db),
                   u: User = Depends(requiere_capacidad("proveedores.portal"))):
    actor = _con_ip(externos.actor_de_proveedor(db, u, escribir=True), request)
    a = externos.portal_auditoria(db, actor, auditoria_id)
    return _ok(externos.subir(db, actor, a, fichero, _leer(db, a.organization_id, fichero), tipo=tipo,
                              pregunta=pregunta, tomada_en=tomada_en))


@router_proveedor.get("/{auditoria_id}/evidencias/{evidencia_id}", summary="Ver una evidencia")
def prov_ver_evidencia(auditoria_id: str, evidencia_id: str, db: Session = Depends(get_db),
                       u: User = Depends(requiere_capacidad("proveedores.portal"))):
    actor = externos.actor_de_proveedor(db, u)
    a = externos.portal_auditoria(db, actor, auditoria_id)
    return _fichero(*externos.contenido_de_evidencia(db, actor, a, evidencia_id))


@router_proveedor.get("/{auditoria_id}/imagenes/{document_id}", summary="Imagen del estándar de una pregunta (F6)")
def prov_ver_imagen(auditoria_id: str, document_id: str, db: Session = Depends(get_db),
                    u: User = Depends(requiere_capacidad("proveedores.portal"))):
    actor = externos.actor_de_proveedor(db, u)
    a = externos.portal_auditoria(db, actor, auditoria_id)
    return _fichero(*externos.contenido_de_imagen(db, actor, a, document_id))


@router_proveedor.delete("/{auditoria_id}/evidencias/{evidencia_id}", summary="Quitar una evidencia propia")
def prov_borrar_evidencia(auditoria_id: str, evidencia_id: str, request: Request, db: Session = Depends(get_db),
                          u: User = Depends(requiere_capacidad("proveedores.portal"))):
    actor = _con_ip(externos.actor_de_proveedor(db, u, escribir=True), request)
    externos.portal_auditoria(db, actor, auditoria_id)
    return _ok(externos.borrar_evidencia(db, actor, evidencia_id))


@router_proveedor.post("/{auditoria_id}/firmas", summary="Firma de quien responde (PNG)")
def prov_firmar(auditoria_id: str, request: Request, fichero: UploadFile = File(...), db: Session = Depends(get_db),
                u: User = Depends(requiere_capacidad("proveedores.portal"))):
    actor = _con_ip(externos.actor_de_proveedor(db, u, escribir=True), request)
    a = externos.portal_auditoria(db, actor, auditoria_id)
    return _ok(externos.firmar(db, actor, a, fichero, _leer(db, a.organization_id, fichero)))


@router_proveedor.post("/{auditoria_id}/enviar", summary="Enviar a la empresa para revisar")
def prov_enviar(auditoria_id: str, payload: EmpezarIn, request: Request, db: Session = Depends(get_db),
                u: User = Depends(requiere_capacidad("proveedores.portal"))):
    actor = _con_ip(externos.actor_de_proveedor(db, u, escribir=True), request)
    a = externos.portal_auditoria(db, actor, auditoria_id)
    return _ok(externos.enviar(db, actor, a, payload.model_dump(exclude_unset=True)))


# ── Portal de clientes (sesión del portal) ───────────────────────────────────

@router_cliente.get("", summary="Portal: autoevaluaciones de mi empresa")
def cli_listar(db: Session = Depends(get_db), cliente: ClientUser = Depends(get_current_client)):
    return _ok(externos.portal_listar(db, externos.actor_de_cliente(cliente)))


@router_cliente.get("/{auditoria_id}", summary="Portal: una autoevaluación de mi empresa")
def cli_ficha(auditoria_id: str, db: Session = Depends(get_db), cliente: ClientUser = Depends(get_current_client)):
    return _ok(externos.portal_ficha(db, externos.actor_de_cliente(cliente), auditoria_id))


@router_cliente.post("/{auditoria_id}/empezar", summary="Portal: empezar a responderla")
def cli_empezar(auditoria_id: str, payload: EmpezarIn, request: Request, db: Session = Depends(get_db),
                cliente: ClientUser = Depends(get_current_client)):
    actor = _con_ip(externos.actor_de_cliente(cliente), request)
    a = externos.portal_auditoria(db, actor, auditoria_id)
    return _ok(externos.empezar(db, actor, a, payload.model_dump(exclude_unset=True),
                                dispositivo=request.headers.get("user-agent")))


@router_cliente.put("/{auditoria_id}/respuestas", summary="Portal: guardar respuestas (evaluación común)")
def cli_responder(auditoria_id: str, payload: RespuestasIn, request: Request, db: Session = Depends(get_db),
                  cliente: ClientUser = Depends(get_current_client)):
    actor = _con_ip(externos.actor_de_cliente(cliente), request)
    return _ok(externos.responder(db, actor, externos.portal_auditoria(db, actor, auditoria_id), payload.respuestas))


@router_cliente.post("/{auditoria_id}/evidencias", status_code=201, summary="Portal: subir una evidencia")
def cli_evidencia(auditoria_id: str, request: Request, fichero: UploadFile = File(...), tipo: str = Form("adjunto"),
                  pregunta: Optional[str] = Form(None, max_length=80),
                  tomada_en: Optional[str] = Form(None, max_length=40), db: Session = Depends(get_db),
                  cliente: ClientUser = Depends(get_current_client)):
    actor = _con_ip(externos.actor_de_cliente(cliente), request)
    a = externos.portal_auditoria(db, actor, auditoria_id)
    return _ok(externos.subir(db, actor, a, fichero, _leer(db, a.organization_id, fichero), tipo=tipo,
                              pregunta=pregunta, tomada_en=tomada_en))


@router_cliente.get("/{auditoria_id}/evidencias/{evidencia_id}", summary="Portal: ver una evidencia")
def cli_ver_evidencia(auditoria_id: str, evidencia_id: str, db: Session = Depends(get_db),
                      cliente: ClientUser = Depends(get_current_client)):
    actor = externos.actor_de_cliente(cliente)
    a = externos.portal_auditoria(db, actor, auditoria_id)
    return _fichero(*externos.contenido_de_evidencia(db, actor, a, evidencia_id))


@router_cliente.get("/{auditoria_id}/imagenes/{document_id}", summary="Portal: imagen del estándar de una pregunta (F6)")
def cli_ver_imagen(auditoria_id: str, document_id: str, db: Session = Depends(get_db),
                   cliente: ClientUser = Depends(get_current_client)):
    actor = externos.actor_de_cliente(cliente)
    a = externos.portal_auditoria(db, actor, auditoria_id)
    return _fichero(*externos.contenido_de_imagen(db, actor, a, document_id))


@router_cliente.delete("/{auditoria_id}/evidencias/{evidencia_id}", summary="Portal: quitar una evidencia propia")
def cli_borrar_evidencia(auditoria_id: str, evidencia_id: str, request: Request, db: Session = Depends(get_db),
                         cliente: ClientUser = Depends(get_current_client)):
    actor = _con_ip(externos.actor_de_cliente(cliente), request)
    externos.portal_auditoria(db, actor, auditoria_id)
    return _ok(externos.borrar_evidencia(db, actor, evidencia_id))


@router_cliente.post("/{auditoria_id}/firmas", summary="Portal: firma de quien responde (PNG)")
def cli_firmar(auditoria_id: str, request: Request, fichero: UploadFile = File(...), db: Session = Depends(get_db),
               cliente: ClientUser = Depends(get_current_client)):
    actor = _con_ip(externos.actor_de_cliente(cliente), request)
    a = externos.portal_auditoria(db, actor, auditoria_id)
    return _ok(externos.firmar(db, actor, a, fichero, _leer(db, a.organization_id, fichero)))


@router_cliente.post("/{auditoria_id}/enviar", summary="Portal: enviar a la empresa para revisar")
def cli_enviar(auditoria_id: str, payload: EmpezarIn, request: Request, db: Session = Depends(get_db),
               cliente: ClientUser = Depends(get_current_client)):
    actor = _con_ip(externos.actor_de_cliente(cliente), request)
    a = externos.portal_auditoria(db, actor, auditoria_id)
    return _ok(externos.enviar(db, actor, a, payload.model_dump(exclude_unset=True)))
