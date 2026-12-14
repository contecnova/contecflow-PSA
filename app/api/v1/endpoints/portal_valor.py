"""Portal de valor del cliente — `/api/v1/portal/valor/*` (PENDIENTE 76, bloques 1-4; docs/portal/PORTAL_DE_VALOR.md).

Con la sesión del portal (`get_current_client`: usuario del portal activo, contexto de tenant publicado). Cada servicio
acota a la empresa cliente del usuario y a sus permisos (`can_view_budget`, `can_approve_deliverables`,
`can_request_changes`). Las fichas van por su código (`INF-`, `APC-`, `PAG-`, `FR-`) o el número de factura, nunca
por id en pantalla. La única ruta sin sesión es la del enlace firmado del informe (token con caducidad).
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.api.v1.endpoints.client_portal import get_current_client
from app.core.network import ip_del_cliente
from app.core.responses import APIResponse
from app.db.session import get_db
from app.models.client_portal import ClientUser
from app.schemas import portal_valor as s
from app.services.portal_valor import (aprobaciones, asistente, estado, facturas, informes, portada, proyecto,
                                       votos)

router = APIRouter()


def _pdf(contenido: bytes, nombre: str) -> Response:
    from urllib.parse import quote
    return Response(content=contenido, media_type="application/pdf",
                    headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(nombre)}.pdf"})


# ── Bloque 1: lo conseguido e informe ejecutivo ──────────────────────────────────────────────────────────────────────
@router.get("/portada", summary="Lo que hemos conseguido juntos: indicadores, resultados y lo pendiente")
def ver_portada(db: Session = Depends(get_db), cliente: ClientUser = Depends(get_current_client)):
    return APIResponse.ok(data=portada.valor(db, cliente))


@router.get("/informes", summary="Informes ejecutivos publicados de mi empresa")
def listar_informes(db: Session = Depends(get_db), cliente: ClientUser = Depends(get_current_client)):
    return APIResponse.ok(data=informes.listar_del_cliente(db, cliente))


@router.get("/informes/destinatarios", summary="A quién se envía el informe ejecutivo")
def listar_destinatarios(db: Session = Depends(get_db), cliente: ClientUser = Depends(get_current_client)):
    return APIResponse.ok(data=informes.destinatarios(db, cliente))


@router.post("/informes/destinatarios", summary="Añadir un destinatario del informe (can_approve_deliverables)")
def anadir_destinatario(payload: s.DestinatarioIn, db: Session = Depends(get_db),
                        cliente: ClientUser = Depends(get_current_client)):
    return APIResponse.ok(data=informes.anadir_destinatario(db, cliente, payload.email, payload.nombre))


@router.delete("/informes/destinatarios", summary="Dar de baja un destinatario del informe")
def quitar_destinatario(email: str = Query(..., max_length=255), db: Session = Depends(get_db),
                        cliente: ClientUser = Depends(get_current_client)):
    return APIResponse.ok(data=informes.quitar_destinatario(db, cliente, email))


@router.get("/informe-firmado", summary="PDF del informe por el enlace firmado del correo (sin sesión, caduca)")
def informe_firmado(token: str = Query(..., max_length=4000), db: Session = Depends(get_db)):
    inf, contenido = informes.leer_enlace(db, token)
    return _pdf(contenido, inf.codigo)


@router.get("/informes/{codigo}/pdf", summary="Descargar el PDF de un informe publicado")
def pdf_de_informe(codigo: str, db: Session = Depends(get_db), cliente: ClientUser = Depends(get_current_client)):
    inf = informes.del_cliente(db, cliente, codigo)
    return _pdf(informes.bytes_del_pdf(db, inf), inf.codigo)


# ── Bloque 2: aprobaciones con firma y facturas ──────────────────────────────────────────────────────────────────────
@router.get("/aprobaciones", summary="Bandeja de aprobaciones del cliente")
def listar_aprobaciones(estado_: Optional[str] = Query(None, alias="estado", max_length=12),
                        db: Session = Depends(get_db), cliente: ClientUser = Depends(get_current_client)):
    return APIResponse.ok(data=aprobaciones.listar_del_cliente(db, cliente, estado_))


@router.post("/aprobaciones/{codigo}/decision", summary="Aprobar o rechazar con firma (can_approve_deliverables)")
def decidir_aprobacion(codigo: str, payload: s.DecisionIn, request: Request, db: Session = Depends(get_db),
                       cliente: ClientUser = Depends(get_current_client)):
    return APIResponse.ok(data=aprobaciones.decidir(
        db, cliente, codigo, payload.decision, payload.nota, payload.nombre, payload.cargo,
        ip_del_cliente(request), request.headers.get("user-agent")))


@router.get("/facturas", summary="Facturas, estado de cobro, resumen y previsión (can_view_budget)")
def listar_facturas(db: Session = Depends(get_db), cliente: ClientUser = Depends(get_current_client)):
    return APIResponse.ok(data=facturas.listar(db, cliente))


@router.get("/facturas/pdf", summary="Descargar el PDF de una factura por su número")
def pdf_de_factura(numero: str = Query(..., max_length=30), db: Session = Depends(get_db),
                   cliente: ClientUser = Depends(get_current_client)):
    contenido, nombre = facturas.pdf(db, cliente, numero)
    return _pdf(contenido, nombre)


@router.post("/facturas/pagar", summary="Pagar una factura online con la pasarela configurada")
def pagar_factura(numero: str = Query(..., max_length=30), db: Session = Depends(get_db),
                  cliente: ClientUser = Depends(get_current_client)):
    return APIResponse.ok(data=facturas.pagar(db, cliente, numero))


@router.post("/pagos/{codigo}/confirmar", summary="Confirmar un pago de la pasarela de pruebas (nunca en producción)")
def confirmar_pago_de_pruebas(codigo: str, db: Session = Depends(get_db),
                              cliente: ClientUser = Depends(get_current_client)):
    return APIResponse.ok(data=facturas.confirmar_doble(db, cliente, codigo))


# ── Bloque 3: estado del servicio y proyecto en vivo ────────────────────────────────────────────────────────────────
@router.get("/estado", summary="Página de estado privada: despliegues, disponibilidad, incidencias y mantenimientos")
def ver_estado(db: Session = Depends(get_db), cliente: ClientUser = Depends(get_current_client)):
    return APIResponse.ok(data=estado.pagina(db, cliente))


@router.get("/proyecto", summary="Proyecto en vivo: roadmap, presupuesto (can_view_budget) y riesgos")
def ver_proyecto(db: Session = Depends(get_db), cliente: ClientUser = Depends(get_current_client)):
    return APIResponse.ok(data=proyecto.en_vivo(db, cliente))


# ── Bloque 4: asistente de la cuenta y votaciones ───────────────────────────────────────────────────────────────────
@router.post("/asistente", summary="Preguntar al asistente sobre los datos de mi cuenta (solo lectura)")
def preguntar(payload: s.PreguntaIn, db: Session = Depends(get_db),
              cliente: ClientUser = Depends(get_current_client)):
    return APIResponse.ok(data=asistente.preguntar(db, cliente, payload.mensaje, payload.historial))


@router.post("/asistente/{accion_id}/confirmar", summary="Confirmar la petición que propuso el asistente")
def confirmar_propuesta(accion_id: str, db: Session = Depends(get_db),
                        cliente: ClientUser = Depends(get_current_client)):
    return APIResponse.ok(data=asistente.confirmar(db, cliente, accion_id))


@router.post("/asistente/{accion_id}/cancelar", summary="Descartar la petición que propuso el asistente")
def cancelar_propuesta(accion_id: str, db: Session = Depends(get_db),
                       cliente: ClientUser = Depends(get_current_client)):
    return APIResponse.ok(data=asistente.cancelar(db, cliente, accion_id))


@router.get("/votaciones", summary="Peticiones de mi empresa con sus votos")
def listar_votaciones(db: Session = Depends(get_db), cliente: ClientUser = Depends(get_current_client)):
    return APIResponse.ok(data=votos.listar(db, cliente))


@router.get("/votaciones/{codigo}", summary="Ficha de una petición de mi empresa (explicación, respuesta y votos)")
def ver_votacion(codigo: str, db: Session = Depends(get_db), cliente: ClientUser = Depends(get_current_client)):
    return APIResponse.ok(data=votos.detalle(db, cliente, codigo))


@router.post("/votaciones/{codigo}/voto", summary="Votar (o quitar el voto) una petición")
def votar(codigo: str, db: Session = Depends(get_db), cliente: ClientUser = Depends(get_current_client)):
    return APIResponse.ok(data=votos.votar(db, cliente, codigo))
