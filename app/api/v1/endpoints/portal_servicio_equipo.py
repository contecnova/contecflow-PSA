"""Portal de servicio, lado del equipo (PENDIENTE 76, bloques 5-7; docs/portal/PORTAL_SERVICIO.md).

- `/api/v1/portal-alertas/*` — centro de alertas: redactar y enviar a revisión (`portal.alertas.gestionar`), aprobar
  o rechazar (`portal.alertas.aprobar`, SoD: quien redacta o envía no aprueba), publicar lo aprobado, retirar,
  reenviar y seguir los acuses.
- `/api/v1/formacion-portal/*` — catálogo de formación del portal (`formacion.gestionar`): cursos con aprobación
  (SoD), asignaciones en 4 niveles, reglas automáticas e informe por cliente (CSV/PDF).
- `/api/v1/portal-autoservicio/*` — peticiones del portal, reservas, comentarios de la documentación, papeles y la
  sesión del modo demostración (`clientes.gestionar`).

Las fichas van por su código (`ALR-`, `CUR-`, `PET-`); las claves internas viajan solo para elegir (nunca se pintan).
"""
from __future__ import annotations

from typing import Literal, Optional

from fastapi import APIRouter, Depends, File, Query, Response, UploadFile
from sqlalchemy.orm import Session

from app.core.deps import requiere_capacidad
from app.core.responses import APIResponse
from app.core.uploads import UploadProfile, read_and_validate_upload_sync
from app.db.session import get_db
from app.models.user import User
from app.schemas import portal_servicio as s
from app.services.portal_servicio import (agenda, alertas, alertas_destinos, apariencia, documentacion, formacion,
                                          formacion_asignar, formacion_informe, peticiones)

router_alertas = APIRouter()
router_formacion = APIRouter()
router_autoservicio = APIRouter()

_ALERTAS = requiere_capacidad("portal.alertas.gestionar")
_APROBAR = requiere_capacidad("portal.alertas.aprobar")
_FORMACION = requiere_capacidad("formacion.gestionar")
_CLIENTES = requiere_capacidad("clientes.gestionar")


def _fichero(contenido: bytes, nombre: str, mime: str) -> Response:
    from urllib.parse import quote
    return Response(content=contenido, media_type=mime,
                    headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(nombre)}"})


def _datos_de_alerta(payload: s.AlertaIn) -> dict:
    datos = payload.datos()
    if payload.destino is not None:
        datos["destino"] = payload.destino.model_dump()
    if payload.enlaces is not None:
        datos["enlaces"] = [e.model_dump() for e in payload.enlaces]
    return datos


# ── Centro de alertas ───────────────────────────────────────────────────────────────────────────────────────────────
@router_alertas.get("", summary="Alertas del portal (todas o por estado y tipo)")
def listar_alertas(estado: Optional[str] = Query(None, max_length=12), tipo: Optional[str] = Query(None, max_length=20),
                   db: Session = Depends(get_db), user: User = Depends(_ALERTAS)):
    return APIResponse.ok(data=alertas.listar(db, user.organization_id, estado, tipo))


@router_alertas.get("/pendientes", summary="Alertas esperando mi aprobación")
def pendientes(db: Session = Depends(get_db), user: User = Depends(_APROBAR)):
    return APIResponse.ok(data=alertas.pendientes(db, user.organization_id, user))


@router_alertas.get("/opciones", summary="Destinatarios posibles: clientes, productos de la CMDB, papeles, personas")
def opciones(db: Session = Depends(get_db), user: User = Depends(_ALERTAS)):
    return APIResponse.ok(data=alertas_destinos.opciones(db, user.organization_id))


@router_alertas.post("", summary="Redactar una alerta (borrador)")
def crear_alerta(payload: s.AlertaNuevaIn, db: Session = Depends(get_db), user: User = Depends(_ALERTAS)):
    return APIResponse.ok(data=alertas.crear(db, user, _datos_de_alerta(payload)))


@router_alertas.get("/{codigo}", summary="Detalle de la alerta con su circuito de aprobación")
def ver_alerta(codigo: str, db: Session = Depends(get_db), user: User = Depends(_ALERTAS)):
    return APIResponse.ok(data=alertas.ver(db, user.organization_id, codigo, user))


@router_alertas.patch("/{codigo}", summary="Editar el borrador")
def editar_alerta(codigo: str, payload: s.AlertaIn, db: Session = Depends(get_db), user: User = Depends(_ALERTAS)):
    return APIResponse.ok(data=alertas.editar(db, user, codigo, _datos_de_alerta(payload)))


@router_alertas.post("/{codigo}/traducir", summary="Traducir a los 8 idiomas del portal (revisable)")
def traducir(codigo: str, db: Session = Depends(get_db), user: User = Depends(_ALERTAS)):
    return APIResponse.ok(data=alertas.traducir(db, user, codigo))


@router_alertas.put("/{codigo}/traducciones", summary="Corregir una traducción")
def guardar_traduccion(codigo: str, payload: s.TraduccionIn, db: Session = Depends(get_db),
                       user: User = Depends(_ALERTAS)):
    return APIResponse.ok(data=alertas.guardar_traduccion(db, user, codigo, payload.idioma, payload.titulo,
                                                          payload.cuerpo, payload.pasos))


@router_alertas.post("/{codigo}/enviar", summary="Enviar a revisión (circuito de aprobación obligatorio)")
def enviar(codigo: str, db: Session = Depends(get_db), user: User = Depends(_ALERTAS)):
    return APIResponse.ok(data=alertas.enviar(db, user, codigo))


@router_alertas.post("/{codigo}/decision", summary="Aprobar o rechazar (quien redacta no aprueba)")
def decidir(codigo: str, payload: s.DecisionAlertaIn, db: Session = Depends(get_db), user: User = Depends(_APROBAR)):
    return APIResponse.ok(data=alertas.decidir(db, user, codigo, payload.aprobar, payload.nota))


@router_alertas.post("/{codigo}/publicar", summary="Publicar la alerta aprobada (banner, campana y sección)")
def publicar(codigo: str, db: Session = Depends(get_db), user: User = Depends(_ALERTAS)):
    return APIResponse.ok(data=alertas.publicar(db, user, codigo))


@router_alertas.post("/{codigo}/retirar", summary="Retirar la alerta")
def retirar(codigo: str, payload: s.MotivoIn, db: Session = Depends(get_db), user: User = Depends(_ALERTAS)):
    return APIResponse.ok(data=alertas.retirar(db, user, codigo, payload.motivo))


@router_alertas.post("/{codigo}/reenviar", summary="Volver a avisar a quien no la ha leído")
def reenviar(codigo: str, payload: s.ReenvioIn, db: Session = Depends(get_db), user: User = Depends(_ALERTAS)):
    return APIResponse.ok(data=alertas.reenviar(db, user, codigo, payload.client_id))


@router_alertas.get("/{codigo}/seguimiento", summary="Acuses por cliente: avisados, leídas y medidas aplicadas")
def seguimiento(codigo: str, db: Session = Depends(get_db), user: User = Depends(_ALERTAS)):
    return APIResponse.ok(data=alertas.seguimiento(db, user.organization_id, codigo))


# ── Formación del portal ────────────────────────────────────────────────────────────────────────────────────────────
@router_formacion.get("/cursos", summary="Catálogo de formación del portal")
def listar_cursos(estado: Optional[str] = Query(None, max_length=12), tipo: Optional[str] = Query(None, max_length=20),
                  db: Session = Depends(get_db), user: User = Depends(_FORMACION)):
    return APIResponse.ok(data=formacion.listar(db, user.organization_id, estado, tipo))


@router_formacion.post("/cursos", summary="Nuevo contenido (curso, documento, presentación, vídeo, enlace, cuestionario o ruta)")
def crear_curso(payload: s.CursoNuevoIn, db: Session = Depends(get_db), user: User = Depends(_FORMACION)):
    return APIResponse.ok(data=formacion.crear(db, user, payload.datos()))


@router_formacion.get("/opciones", summary="Clientes, papeles y personas del portal para asignar formación")
def opciones_de_formacion(db: Session = Depends(get_db), user: User = Depends(_FORMACION)):
    o = alertas_destinos.opciones(db, user.organization_id)
    return APIResponse.ok(data={k: o.get(k, []) for k in ("clientes", "papeles", "personas")})


@router_formacion.get("/resumen", summary="Resumen por cliente: asignadas, completadas, vencidas y adopción")
def resumen(db: Session = Depends(get_db), user: User = Depends(_FORMACION)):
    return APIResponse.ok(data=formacion_informe.resumen(db, user.organization_id))


@router_formacion.get("/cursos/{codigo}", summary="Detalle del curso")
def ver_curso(codigo: str, db: Session = Depends(get_db), user: User = Depends(_FORMACION)):
    return APIResponse.ok(data=formacion.ver(db, user.organization_id, codigo, user))


@router_formacion.patch("/cursos/{codigo}", summary="Editar (vuelve a borrador hasta aprobarse)")
def editar_curso(codigo: str, payload: s.CursoIn, db: Session = Depends(get_db), user: User = Depends(_FORMACION)):
    return APIResponse.ok(data=formacion.editar(db, user, codigo, payload.datos()))


@router_formacion.post("/cursos/{codigo}/contenido", summary="Subir el fichero del contenido (almacén con URL firmada)")
def subir_contenido(codigo: str, fichero: UploadFile = File(...), db: Session = Depends(get_db),
                    user: User = Depends(_FORMACION)):
    # Síncrona (FastAPI la corre en el pool de hilos): la sesión no toca el bucle de eventos y la lectura va con
    # tope y validación de tipo real por el validador común de subidas.
    contenido = read_and_validate_upload_sync(fichero, UploadProfile.DOCUMENT)
    return APIResponse.ok(data=formacion.subir_contenido(db, user, codigo, contenido, fichero.filename or "contenido",
                                                         fichero.content_type or "application/octet-stream"))


@router_formacion.post("/cursos/{codigo}/aprobar", summary="Aprobar la publicación (quien lo creó no aprueba)")
def aprobar_curso(codigo: str, db: Session = Depends(get_db), user: User = Depends(_FORMACION)):
    return APIResponse.ok(data=formacion.aprobar(db, user, codigo))


@router_formacion.post("/cursos/{codigo}/publicar", summary="Publicar el curso aprobado")
def publicar_curso(codigo: str, db: Session = Depends(get_db), user: User = Depends(_FORMACION)):
    return APIResponse.ok(data=formacion.publicar(db, user, codigo))


@router_formacion.post("/cursos/{codigo}/version", summary="Nueva versión del curso")
def nueva_version(codigo: str, db: Session = Depends(get_db), user: User = Depends(_FORMACION)):
    return APIResponse.ok(data=formacion.nueva_version(db, user, codigo))


@router_formacion.post("/cursos/{codigo}/retirar", summary="Retirar el curso del catálogo")
def retirar_curso(codigo: str, db: Session = Depends(get_db), user: User = Depends(_FORMACION)):
    return APIResponse.ok(data=formacion.retirar(db, user, codigo))


@router_formacion.get("/asignaciones", summary="Asignaciones (por curso o por cliente)")
def listar_asignaciones(curso: Optional[str] = Query(None, max_length=30),
                        client_id: Optional[str] = Query(None, max_length=36),
                        db: Session = Depends(get_db), user: User = Depends(_FORMACION)):
    return APIResponse.ok(data=formacion_asignar.listar(db, user.organization_id, curso, client_id))


@router_formacion.post("/asignaciones", summary="Asignar: a todos, a un cliente, a un papel o a una persona")
def asignar(payload: s.AsignacionIn, db: Session = Depends(get_db), user: User = Depends(_FORMACION)):
    return APIResponse.ok(data=formacion_asignar.asignar(db, user, payload.model_dump()))


@router_formacion.patch("/asignaciones/{clave}", summary="Cambiar el plazo (también a quien no la ha terminado)")
def cambiar_plazo(clave: str, payload: s.PlazoDeAsignacionIn, db: Session = Depends(get_db),
                  user: User = Depends(_FORMACION)):
    return APIResponse.ok(data=formacion_asignar.cambiar_plazo(db, user, clave, payload.plazo_dias, payload.plazo))


@router_formacion.delete("/asignaciones/{clave}", summary="Quitar una asignación (se conserva el avance)")
def quitar(clave: str, db: Session = Depends(get_db), user: User = Depends(_FORMACION)):
    return APIResponse.ok(data=formacion_asignar.quitar(db, user, clave))


@router_formacion.get("/reglas", summary="Reglas automáticas de asignación")
def reglas(db: Session = Depends(get_db), user: User = Depends(_FORMACION)):
    return APIResponse.ok(data=formacion_asignar.listar_reglas(db, user.organization_id))


@router_formacion.post("/reglas", summary="Nueva regla (alta de usuario, alerta o despliegue)")
def crear_regla(payload: s.ReglaIn, db: Session = Depends(get_db), user: User = Depends(_FORMACION)):
    return APIResponse.ok(data=formacion_asignar.crear_regla(db, user, payload.model_dump()))


@router_formacion.post("/reglas/{clave}/activa", summary="Activar o pausar una regla")
def activar_regla(clave: str, payload: s.ActivaIn, db: Session = Depends(get_db), user: User = Depends(_FORMACION)):
    return APIResponse.ok(data=formacion_asignar.activar_regla(db, user, clave, payload.activa))


@router_formacion.get("/informe/{client_id}", summary="Informe de formación de un cliente")
def informe(client_id: str, db: Session = Depends(get_db), user: User = Depends(_FORMACION)):
    return APIResponse.ok(data=formacion_informe.informe_cliente(db, user.organization_id, client_id))


@router_formacion.get("/informe/{client_id}/descarga", summary="Informe de formación de un cliente (CSV o PDF)")
def informe_descarga(client_id: str, formato: Literal["csv", "pdf"] = Query("pdf"), db: Session = Depends(get_db),
                     user: User = Depends(_FORMACION)):
    from app.core.idioma_de_la_peticion import actual
    if formato == "csv":
        return _fichero(formacion_informe.informe_csv(db, user.organization_id, client_id, actual())
                        .encode("utf-8-sig"), "formacion.csv", "text/csv")
    return _fichero(formacion_informe.informe_pdf(db, user.organization_id, client_id, actual()), "formacion.pdf",
                    "application/pdf")


# ── Autoservicio, reservas, comentarios y demo ──────────────────────────────────────────────────────────────────────
@router_autoservicio.get("/peticiones", summary="Peticiones del portal (todas o por estado y cliente)")
def listar_peticiones(estado: Optional[str] = Query(None, max_length=20),
                      client_id: Optional[str] = Query(None, max_length=36),
                      db: Session = Depends(get_db), user: User = Depends(_CLIENTES)):
    return APIResponse.ok(data=peticiones.listar_equipo(db, user.organization_id, estado, client_id))


@router_autoservicio.post("/peticiones/{codigo}/resolver", summary="Pasar a en curso, hecha (aplica) o rechazada")
def resolver(codigo: str, payload: s.ResolverIn, db: Session = Depends(get_db), user: User = Depends(_CLIENTES)):
    return APIResponse.ok(data=peticiones.resolver(db, user, codigo, payload.estado, payload.nota))


@router_autoservicio.get("/reservas", summary="Reservas del portal (las mías o todas)")
def reservas(todas: bool = Query(False), db: Session = Depends(get_db), user: User = Depends(_CLIENTES)):
    return APIResponse.ok(data=agenda.reservas_del_equipo(db, user, todas))


@router_autoservicio.post("/reservas/{clave}/decision", summary="Confirmar (crea la reunión) o cancelar una reserva")
def decidir_reserva(clave: str, payload: s.DecisionReservaIn, db: Session = Depends(get_db),
                    user: User = Depends(_CLIENTES)):
    return APIResponse.ok(data=agenda.decidir_reserva(db, user, clave, payload.confirmar, payload.nota))


@router_autoservicio.get("/comentarios", summary="Comentarios recientes de los clientes en la documentación")
def comentarios(db: Session = Depends(get_db), user: User = Depends(_CLIENTES)):
    return APIResponse.ok(data=documentacion.comentarios_recientes(db, user.organization_id))


@router_autoservicio.post("/comentarios/{doc}", summary="Responder en un documento compartido")
def responder(doc: str, payload: s.ComentarioIn, db: Session = Depends(get_db), user: User = Depends(_CLIENTES)):
    return APIResponse.ok(data=documentacion.responder(db, user, doc, payload.texto))


@router_autoservicio.get("/demo", summary="Modo demostración: si está activo y con qué clientes")
def demo(db: Session = Depends(get_db), user: User = Depends(_CLIENTES)):
    org = user.organization_id
    return APIResponse.ok(data={"activo": apariencia.modo_demo_activo(db, org),
                                "clientes": apariencia.clientes_de_demo(db, org)})


@router_autoservicio.post("/demo/sesion", summary="Entrar en el portal como el cliente de demostración")
def demo_sesion(payload: s.DemoIn, response: Response, db: Session = Depends(get_db), user: User = Depends(_CLIENTES)):
    from app.core.csrf import issue_csrf_cookie
    from app.services.auth_service.tokens_y_cookies import COOKIE_OPTS
    resultado = apariencia.sesion_demo(db, user, payload.client_id)
    from app.services.client_portal_service import CLIENT_TOKEN_EXPIRE_HOURS
    response.set_cookie("portal_access_token", resultado["token"], max_age=CLIENT_TOKEN_EXPIRE_HOURS * 3600,
                        **COOKIE_OPTS)
    issue_csrf_cookie(response)
    return APIResponse.ok(data={"ok": True, "client": resultado["client"]})
