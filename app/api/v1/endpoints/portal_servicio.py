"""Portal de servicio del cliente — `/api/v1/portal/servicio/*` (PENDIENTE 76, bloques 5-7; docs/portal/PORTAL_SERVICIO.md).

Con la sesión del portal (`get_current_client`); cada servicio acota a la empresa cliente del usuario y a sus papeles
(administrador, usuario clave, responsable de formación). Las fichas van por su código (`ALR-`, `PET-`, `CUR-`,
`CER-`), nunca por id en pantalla. La única ruta sin sesión es la exportación con clave de API (`X-Api-Key`).
"""
from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Header, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.api.v1.endpoints.client_portal import get_current_client
from app.core.responses import APIResponse
from app.db.session import get_db, publicar_contexto_de_tenant, sesion_de_sistema
from app.models.client_portal import ClientUser
from app.models.portal_autoservicio import ClaveApiDelCliente
from app.schemas import portal_servicio as s
from app.services.portal_servicio import (agenda, alertas, apariencia, cumplimiento, documentacion,
                                          formacion_avance, integraciones, peticiones)
from app.services.portal_valor.comun import cliente_de
from urllib.parse import quote

router = APIRouter()


def _fichero(contenido: bytes, nombre: str, mime: str) -> Response:
    return Response(content=contenido, media_type=mime,
                    headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(nombre)}"})


# ── Inicio: primer acceso guiado, marca, comparativa y adopción ─────────────────────────────────────────────────────
@router.get("/inicio", summary="Resumen de inicio (nada de pantallas vacías) y pasos del primer acceso")
def inicio(db: Session = Depends(get_db), cliente: ClientUser = Depends(get_current_client)):
    return APIResponse.ok(data={"resumen": apariencia.resumen_de_inicio(db, cliente),
                                "primer_acceso": apariencia.primer_acceso(db, cliente),
                                "banner": alertas.banner(db, cliente)})


@router.post("/primer-acceso", summary="Marcar un paso del primer acceso o terminarlo")
def paso(payload: s.PasoIn, db: Session = Depends(get_db), cliente: ClientUser = Depends(get_current_client)):
    return APIResponse.ok(data=apariencia.marcar_paso(db, cliente, payload.paso, payload.terminar))


@router.get("/marca", summary="Marca blanca del portal (logotipo, colores y nombre)")
def marca(db: Session = Depends(get_db), cliente: ClientUser = Depends(get_current_client)):
    return APIResponse.ok(data=apariencia.marca(db, cliente))


@router.get("/marca/logotipo", summary="Logotipo de la empresa proveedora (imagen; la de la sesión del cliente)")
def marca_logotipo(db: Session = Depends(get_db), cliente: ClientUser = Depends(get_current_client)):
    # PENDIENTE 96: la empresa sale de la sesión del portal, nunca de la URL (un cliente solo ve el de su proveedor).
    from app.services import logotipo_de_empresa
    from app.api.descargas import respuesta_entera
    return respuesta_entera(logotipo_de_empresa.descarga(logotipo_de_empresa.del_portal(db, cliente)))


@router.get("/comparativa", summary="Comparativa anónima con empresas del mismo sector (con mínimo)")
def comparativa(db: Session = Depends(get_db), cliente: ClientUser = Depends(get_current_client)):
    return APIResponse.ok(data=apariencia.comparativa(db, cliente))


@router.get("/adopcion", summary="Adopción del portal en mi empresa")
def adopcion(db: Session = Depends(get_db), cliente: ClientUser = Depends(get_current_client)):
    return APIResponse.ok(data=apariencia.adopcion_de_mi_empresa(db, cliente))


# ── PWA: notificaciones push ────────────────────────────────────────────────────────────────────────────────────────
@router.get("/push/clave", summary="Clave pública VAPID para suscribirse a las notificaciones")
def push_clave(_cliente: ClientUser = Depends(get_current_client)):
    # Solo autentica: la clave pública VAPID es la misma para todos (no hay dato del cliente que acotar).
    return APIResponse.ok(data=apariencia.clave_publica())


@router.post("/push", summary="Suscribir este dispositivo a las notificaciones del portal")
def push_alta(payload: s.SuscripcionIn, db: Session = Depends(get_db), cliente: ClientUser = Depends(get_current_client)):
    return APIResponse.ok(data=apariencia.suscribir(db, cliente, payload.endpoint, payload.p256dh, payload.auth))


@router.post("/push/baja", summary="Dejar de recibir notificaciones en este dispositivo")
def push_baja(payload: s.BajaPushIn, db: Session = Depends(get_db), cliente: ClientUser = Depends(get_current_client)):
    return APIResponse.ok(data=apariencia.desuscribir(db, cliente, payload.endpoint))


# ── Bloque 6: alertas ───────────────────────────────────────────────────────────────────────────────────────────────
@router.get("/alertas", summary="Alertas publicadas para mí, con su acuse")
def mis_alertas(db: Session = Depends(get_db), cliente: ClientUser = Depends(get_current_client)):
    return APIResponse.ok(data=alertas.del_cliente(db, cliente))


@router.get("/alertas/banner", summary="Alertas vigentes sin leer para el banner")
def banner(db: Session = Depends(get_db), cliente: ClientUser = Depends(get_current_client)):
    return APIResponse.ok(data=alertas.banner(db, cliente))


@router.post("/alertas/{codigo}/acuse", summary="Acuse «leída» o «medida aplicada»")
def acuse(codigo: str, payload: s.AcuseIn, db: Session = Depends(get_db), cliente: ClientUser = Depends(get_current_client)):
    return APIResponse.ok(data=alertas.marcar(db, cliente, codigo, payload.accion, payload.nota))


# ── Bloque 7: mi formación ──────────────────────────────────────────────────────────────────────────────────────────
@router.get("/formacion", summary="Mi formación: asignada, recomendada, obligatoria con plazo y completada")
def mi_formacion(db: Session = Depends(get_db), cliente: ClientUser = Depends(get_current_client)):
    return APIResponse.ok(data=formacion_avance.mi_formacion(db, cliente))


@router.get("/formacion/certificados", summary="Mis certificados")
def mis_certificados(db: Session = Depends(get_db), cliente: ClientUser = Depends(get_current_client)):
    return APIResponse.ok(data=formacion_avance.mis_certificados(db, cliente))


@router.get("/formacion/certificados/{codigo}/pdf", summary="Descargar un certificado")
def certificado(codigo: str, db: Session = Depends(get_db), cliente: ClientUser = Depends(get_current_client)):
    contenido, nombre = formacion_avance.pdf_certificado(db, cliente, codigo)
    return _fichero(contenido, f"{nombre}.pdf", "application/pdf")


@router.get("/formacion/equipo", summary="Formación de mi equipo (responsable de formación)")
def formacion_equipo(db: Session = Depends(get_db), cliente: ClientUser = Depends(get_current_client)):
    return APIResponse.ok(data=formacion_avance.equipo(db, cliente))


@router.get("/formacion/{codigo}", summary="Abrir un curso en el visor")
def abrir(codigo: str, db: Session = Depends(get_db), cliente: ClientUser = Depends(get_current_client)):
    return APIResponse.ok(data=formacion_avance.abrir(db, cliente, codigo))


@router.post("/formacion/{codigo}/avance", summary="Guardar el avance")
def avance(codigo: str, payload: s.AvanceIn, db: Session = Depends(get_db), cliente: ClientUser = Depends(get_current_client)):
    return APIResponse.ok(data=formacion_avance.guardar_avance(db, cliente, codigo, payload.avance_pct,
                                                               payload.posicion))


@router.post("/formacion/{codigo}/cuestionario", summary="Responder el cuestionario")
def cuestionario(codigo: str, payload: s.RespuestasIn, db: Session = Depends(get_db),
                 cliente: ClientUser = Depends(get_current_client)):
    return APIResponse.ok(data=formacion_avance.responder(db, cliente, codigo, payload.respuestas))


# ── Bloque 5: autoservicio ──────────────────────────────────────────────────────────────────────────────────────────
@router.get("/usuarios", summary="Usuarios de mi empresa con sus papeles y si entran con SSO")
def usuarios(db: Session = Depends(get_db), cliente: ClientUser = Depends(get_current_client)):
    return APIResponse.ok(data=peticiones.usuarios_y_papeles(db, cliente))


@router.post("/usuarios/papel", summary="Dar o quitar un papel (administrador del portal)")
def papel(payload: s.PapelIn, db: Session = Depends(get_db), cliente: ClientUser = Depends(get_current_client)):
    return APIResponse.ok(data=peticiones.cambiar_papel(db, cliente, payload.usuario, payload.papel, payload.quitar))


@router.get("/catalogo", summary="Catálogo de servicios con precio y plazo")
def catalogo(db: Session = Depends(get_db), cliente: ClientUser = Depends(get_current_client)):
    return APIResponse.ok(data=peticiones.catalogo(db, cliente))


@router.get("/peticiones", summary="Peticiones de autoservicio de mi empresa")
def mis_peticiones(db: Session = Depends(get_db), cliente: ClientUser = Depends(get_current_client)):
    return APIResponse.ok(data=peticiones.mias(db, cliente))


@router.post("/peticiones", summary="Pedir alta o baja de usuario, un servicio, horas, una bolsa o formación")
def pedir(payload: s.PeticionIn, db: Session = Depends(get_db), cliente: ClientUser = Depends(get_current_client)):
    return APIResponse.ok(data=peticiones.pedir(db, cliente, payload.tipo, payload.datos()))


@router.post("/peticiones/{codigo}/decision", summary="Aprobación interna del cliente (otro administrador)")
def decidir_peticion(codigo: str, payload: s.DecisionClienteIn, db: Session = Depends(get_db),
                     cliente: ClientUser = Depends(get_current_client)):
    return APIResponse.ok(data=peticiones.decidir_cliente(db, cliente, codigo, payload.aprobar, payload.nota))


@router.post("/peticiones/{codigo}/cancelar", summary="Cancelar una petición mía aún sin empezar")
def cancelar_peticion(codigo: str, db: Session = Depends(get_db), cliente: ClientUser = Depends(get_current_client)):
    return APIResponse.ok(data=peticiones.cancelar(db, cliente, codigo))


# ── Reuniones: agenda, reservas y actas ─────────────────────────────────────────────────────────────────────────────
@router.get("/agenda", summary="Reuniones, decisiones, tareas de las actas y mis reservas")
def ver_agenda(db: Session = Depends(get_db), cliente: ClientUser = Depends(get_current_client)):
    return APIResponse.ok(data=agenda.agenda(db, cliente))


@router.get("/agenda/huecos", summary="Huecos libres de mi equipo para reservar")
def huecos(db: Session = Depends(get_db), cliente: ClientUser = Depends(get_current_client)):
    return APIResponse.ok(data=agenda.huecos(db, cliente))


@router.post("/agenda/reservas", summary="Reservar una reunión con mi equipo")
def reservar(payload: s.ReservaIn, db: Session = Depends(get_db), cliente: ClientUser = Depends(get_current_client)):
    return APIResponse.ok(data=agenda.reservar(db, cliente, payload.con, payload.inicio, payload.motivo))


@router.post("/agenda/reservas/{clave}/cancelar", summary="Cancelar mi reserva")
def cancelar_reserva(clave: str, db: Session = Depends(get_db), cliente: ClientUser = Depends(get_current_client)):
    return APIResponse.ok(data=agenda.cancelar_reserva(db, cliente, clave))


@router.post("/agenda/acciones", summary="Pasar una tarea del acta a petición")
def accion(payload: s.AccionIn, db: Session = Depends(get_db), cliente: ClientUser = Depends(get_current_client)):
    return APIResponse.ok(data=agenda.accion_a_peticion(db, cliente, payload.reunion, payload.accion))


# ── Documentación viva ──────────────────────────────────────────────────────────────────────────────────────────────
@router.get("/documentacion", summary="Documentación compartida y actas")
def documentos(db: Session = Depends(get_db), cliente: ClientUser = Depends(get_current_client)):
    return APIResponse.ok(data=documentacion.listar(db, cliente))


@router.get("/documentacion/buscar", summary="Buscar en la documentación (semántica)")
def buscar(q: str = Query(..., min_length=2, max_length=300), db: Session = Depends(get_db),
           cliente: ClientUser = Depends(get_current_client)):
    return APIResponse.ok(data=documentacion.buscar(db, cliente, q))


@router.get("/documentacion/{doc}", summary="Documento con versiones, enlace firmado y comentarios")
def documento(doc: str, db: Session = Depends(get_db), cliente: ClientUser = Depends(get_current_client)):
    return APIResponse.ok(data=documentacion.detalle(db, cliente, doc))


@router.post("/documentacion/{doc}/comentarios", summary="Comentar un documento")
def comentar(doc: str, payload: s.ComentarioIn, db: Session = Depends(get_db), cliente: ClientUser = Depends(get_current_client)):
    return APIResponse.ok(data=documentacion.comentar(db, cliente, doc, payload.texto))


# ── Integraciones: Teams/Slack, webhooks, API y exportación ─────────────────────────────────────────────────────────
@router.get("/integraciones", summary="Integraciones y claves de API de mi empresa")
def ver_integraciones(db: Session = Depends(get_db), cliente: ClientUser = Depends(get_current_client)):
    return APIResponse.ok(data=integraciones.listar(db, cliente))


@router.post("/integraciones", summary="Conectar Teams, Slack o un webhook (administrador)")
def crear_integracion(payload: s.IntegracionIn, db: Session = Depends(get_db), cliente: ClientUser = Depends(get_current_client)):
    return APIResponse.ok(data=integraciones.crear(db, cliente, payload.tipo, payload.nombre, payload.url,
                                                   list(payload.eventos), payload.secreto))


@router.delete("/integraciones/{clave}", summary="Quitar una integración")
def borrar_integracion(clave: str, db: Session = Depends(get_db), cliente: ClientUser = Depends(get_current_client)):
    return APIResponse.ok(data=integraciones.borrar(db, cliente, clave))


@router.post("/integraciones/{clave}/probar", summary="Enviar un mensaje de prueba")
def probar_integracion(clave: str, db: Session = Depends(get_db), cliente: ClientUser = Depends(get_current_client)):
    return APIResponse.ok(data=integraciones.probar(db, cliente, clave))


@router.post("/claves-api", summary="Crear una clave de API (el secreto se ve una sola vez)")
def crear_clave(payload: s.ClaveApiIn, db: Session = Depends(get_db), cliente: ClientUser = Depends(get_current_client)):
    return APIResponse.ok(data=integraciones.crear_clave(db, cliente, payload.nombre))


@router.delete("/claves-api/{clave}", summary="Revocar una clave de API")
def revocar_clave(clave: str, db: Session = Depends(get_db), cliente: ClientUser = Depends(get_current_client)):
    return APIResponse.ok(data=integraciones.revocar_clave(db, cliente, clave))


@router.get("/exportar", summary="Exportar los datos de mi empresa (JSON o CSV)")
def exportar(formato: Literal["json", "csv"] = Query("json"), db: Session = Depends(get_db),
             cliente: ClientUser = Depends(get_current_client)):
    datos = integraciones.exportar(db, cliente.organization_id, cliente_de(db, cliente), formato)
    if formato == "csv":
        return _fichero(datos.encode("utf-8-sig"), "portal.csv", "text/csv")
    return APIResponse.ok(data=datos)


#: Sesión de la exportación con clave de API: la búsqueda de la clave corre entre empresas (con nombre) y, en cuanto
#: se resuelve, se publica la empresa y el cliente de la clave. Una sola instancia: FastAPI la reutiliza en la
#: dependencia de autenticación y en la ruta (misma sesión en la misma petición).
_SESION_CLAVE_API = sesion_de_sistema("portal: exportación con clave de API")


def get_portal_api_key(x_api_key: str = Header(..., max_length=200),
                       db: Session = Depends(_SESION_CLAVE_API)) -> ClaveApiDelCliente:
    """Autenticación por clave de API del cliente (cabecera `X-Api-Key`, se guarda solo su huella), como dependencia:
    visible en OpenAPI y para los vigilantes. 401 si no existe o está revocada."""
    k = integraciones.cliente_por_clave(db, x_api_key)
    publicar_contexto_de_tenant(db, k, es_cliente=True)
    return k


@router.get("/api/exportar", summary="Exportación con clave de API (X-Api-Key), sin sesión")
def exportar_con_clave(formato: Literal["json", "csv"] = Query("json"),
                       k: ClaveApiDelCliente = Depends(get_portal_api_key),
                       db: Session = Depends(_SESION_CLAVE_API)):
    datos = integraciones.exportar(db, k.organization_id, k.client_id, formato)
    if formato == "csv":
        return _fichero(datos.encode("utf-8-sig"), "portal.csv", "text/csv")
    return APIResponse.ok(data=datos)


# ── Cumplimiento: SLA certificados, RGPD y evidencias ───────────────────────────────────────────────────────────────
@router.get("/cumplimiento", summary="SLA de 12 meses, retención y evidencias disponibles")
def ver_cumplimiento(db: Session = Depends(get_db), cliente: ClientUser = Depends(get_current_client)):
    return APIResponse.ok(data=cumplimiento.resumen(db, cliente))


@router.get("/cumplimiento/sla/{periodo}", summary="Certificado de SLA de un mes (PDF con huella)")
def certificado_sla(periodo: str, db: Session = Depends(get_db), cliente: ClientUser = Depends(get_current_client)):
    contenido, nombre = cumplimiento.certificado_sla(db, cliente, periodo[:7])
    return _fichero(contenido, f"{nombre}.pdf", "application/pdf")


@router.get("/cumplimiento/alertas.csv", summary="Evidencia de alertas y acuses (CSV)")
def evidencia_alertas(db: Session = Depends(get_db), cliente: ClientUser = Depends(get_current_client)):
    return _fichero(cumplimiento.evidencia_alertas(db, cliente).encode("utf-8-sig"), "alertas.csv", "text/csv")


@router.get("/cumplimiento/formacion", summary="Evidencia de formación (PDF o CSV)")
def evidencia_formacion(formato: Literal["pdf", "csv"] = Query("pdf"), db: Session = Depends(get_db),
                        cliente: ClientUser = Depends(get_current_client)):
    contenido, mime, nombre = cumplimiento.evidencia_formacion(db, cliente, formato)
    return _fichero(contenido, nombre, mime)
