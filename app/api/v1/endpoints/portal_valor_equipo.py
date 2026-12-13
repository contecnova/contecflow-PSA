"""Portal de valor, lado del equipo — `/api/v1/portal-valor/*` (PENDIENTE 76; FDE → pestaña «Portal»).

`fde.trabajo` y acceso a la cuenta (`fde.comun.exigir_cuenta`, en el servicio): revisar, editar y publicar el informe
ejecutivo; pedir aprobaciones al cliente; mantenimientos, riesgos y demos que ve el cliente. Fichas por su código
(`INF-`, `APC-`, `RSK-`, `DEL-`); el cliente de la cuenta por su id (como el resto del FDE, sin enseñarlo).
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.core.deps import requiere_capacidad
from app.core.responses import APIResponse
from app.db.session import get_db
from app.models.user import User
from app.schemas import portal_valor as s
from app.services.portal_valor import aprobaciones, equipo, informes

router = APIRouter()
_TRABAJO = requiere_capacidad("fde.trabajo")


def _exigir(db, user, client_id: str) -> None:
    from app.services.fde.comun import exigir_cuenta
    exigir_cuenta(db, user, client_id)


# ── Informes ejecutivos ─────────────────────────────────────────────────────────────────────────────────────────────
@router.get("/informes", summary="Informes ejecutivos de una cuenta (o de todas las visibles)")
def listar_informes(client_id: Optional[str] = Query(None, max_length=36),
                    estado: Optional[str] = Query(None, max_length=12), db: Session = Depends(get_db),
                    current_user: User = Depends(_TRABAJO)):
    if client_id:
        _exigir(db, current_user, client_id)
    return APIResponse.ok(data=informes.listar_del_equipo(db, current_user, client_id, estado))


@router.post("/informes", summary="Preparar (o rehacer) el borrador del informe de un mes")
def generar_informe(payload: s.GenerarInformeIn, db: Session = Depends(get_db),
                    current_user: User = Depends(_TRABAJO)):
    _exigir(db, current_user, payload.client_id)
    inf = informes.generar(db, current_user.organization_id, payload.client_id, payload.periodo, current_user.id)
    return APIResponse.ok(data=informes.ver(inf))


@router.get("/informes/{codigo}", summary="Detalle del informe (texto y cifras)")
def ver_informe(codigo: str, db: Session = Depends(get_db), current_user: User = Depends(_TRABAJO)):
    det = informes._informe(db, current_user.organization_id, codigo)
    _exigir(db, current_user, det.client_id)
    return APIResponse.ok(data=informes.ver(det))


@router.get("/informes/{codigo}/pdf", summary="Vista previa del PDF del informe")
def pdf_de_informe(codigo: str, db: Session = Depends(get_db), current_user: User = Depends(_TRABAJO)):
    inf = informes._informe(db, current_user.organization_id, codigo)
    _exigir(db, current_user, inf.client_id)
    return Response(content=informes.bytes_del_pdf(db, inf), media_type="application/pdf",
                    headers={"Content-Disposition": f"inline; filename={inf.codigo}.pdf"})


@router.put("/informes/{codigo}/texto", summary="Corregir la redacción del borrador")
def editar_informe(codigo: str, payload: s.TextoDeInformeIn, db: Session = Depends(get_db),
                   current_user: User = Depends(_TRABAJO)):
    _exigir(db, current_user, informes._informe(db, current_user.organization_id, codigo).client_id)
    return APIResponse.ok(data=informes.editar(db, current_user, codigo, payload.texto))


@router.post("/informes/{codigo}/publicar", summary="Publicar el informe (portal ya; correo a su hora)")
def publicar_informe(codigo: str, db: Session = Depends(get_db), current_user: User = Depends(_TRABAJO)):
    _exigir(db, current_user, informes._informe(db, current_user.organization_id, codigo).client_id)
    return APIResponse.ok(data=informes.publicar(db, current_user, codigo))


@router.post("/informes/{codigo}/retirar", summary="Retirar un informe del portal")
def retirar_informe(codigo: str, db: Session = Depends(get_db), current_user: User = Depends(_TRABAJO)):
    _exigir(db, current_user, informes._informe(db, current_user.organization_id, codigo).client_id)
    return APIResponse.ok(data=informes.retirar(db, current_user, codigo))


# ── Aprobaciones del cliente ────────────────────────────────────────────────────────────────────────────────────────
@router.get("/aprobaciones", summary="Aprobaciones pedidas a los clientes")
def listar_aprobaciones(client_id: Optional[str] = Query(None, max_length=36),
                        estado: Optional[str] = Query(None, max_length=12), db: Session = Depends(get_db),
                        current_user: User = Depends(_TRABAJO)):
    return APIResponse.ok(data=aprobaciones.listar_del_equipo(db, current_user, client_id, estado))


@router.post("/aprobaciones", summary="Pedir una aprobación al cliente (motor común, paso del cliente)")
def pedir_aprobacion(payload: s.AprobacionIn, db: Session = Depends(get_db), current_user: User = Depends(_TRABAJO)):
    return APIResponse.ok(data=aprobaciones.crear(db, current_user, payload.model_dump(exclude_unset=True)))


@router.post("/aprobaciones/{codigo}/retirar", summary="Retirar una aprobación pendiente")
def retirar_aprobacion(codigo: str, db: Session = Depends(get_db), current_user: User = Depends(_TRABAJO)):
    return APIResponse.ok(data=aprobaciones.retirar(db, current_user, codigo))


# ── Transparencia: mantenimientos, riesgos y demos ──────────────────────────────────────────────────────────────────
@router.get("/cuentas/{client_id}", summary="Mantenimientos, riesgos y entregas de la cuenta y lo que ve el cliente")
def vista_de_cuenta(client_id: str, db: Session = Depends(get_db), current_user: User = Depends(_TRABAJO)):
    return APIResponse.ok(data=equipo.vista(db, current_user, client_id))


@router.post("/cuentas/{client_id}/mantenimientos", summary="Anunciar un mantenimiento al cliente")
def crear_mantenimiento(client_id: str, payload: s.MantenimientoIn, db: Session = Depends(get_db),
                        current_user: User = Depends(_TRABAJO)):
    return APIResponse.ok(data=equipo.guardar_mantenimiento(db, current_user, client_id, payload.model_dump()))


@router.put("/cuentas/{client_id}/mantenimientos/{ventana_id}", summary="Cambiar un mantenimiento anunciado")
def editar_mantenimiento(client_id: str, ventana_id: str, payload: s.MantenimientoIn, db: Session = Depends(get_db),
                         current_user: User = Depends(_TRABAJO)):
    return APIResponse.ok(data=equipo.guardar_mantenimiento(db, current_user, client_id, payload.model_dump(),
                                                            ventana_id))


@router.put("/cuentas/{client_id}/riesgos", summary="Enseñar u ocultar un riesgo al cliente, con su texto")
def riesgo_en_portal(client_id: str, payload: s.RiesgoEnPortalIn, db: Session = Depends(get_db),
                     current_user: User = Depends(_TRABAJO)):
    return APIResponse.ok(data=equipo.riesgo_en_portal(db, current_user, client_id, payload.proyecto, payload.codigo,
                                                       payload.visible, payload.descripcion_cliente))


@router.put("/cuentas/{client_id}/demos", summary="Enlace de demo de una entrega")
def demo_de_entrega(client_id: str, payload: s.DemoDeEntregaIn, db: Session = Depends(get_db),
                    current_user: User = Depends(_TRABAJO)):
    return APIResponse.ok(data=equipo.demo_de_entrega(db, current_user, client_id, payload.proyecto, payload.codigo,
                                                      payload.demo_url))
