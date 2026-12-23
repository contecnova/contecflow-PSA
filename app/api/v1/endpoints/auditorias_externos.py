"""Auditorías F5: externos que ejecutan y autoevaluaciones (docs/AUDITORIAS.md §14). Montado dentro de
`/api/v1/auditorias` ANTES de `/{auditoria_id}` (para que `/accesos`, `/autoevaluaciones`, `/externo/...` no los
capture la ficha). La lógica está en `app/services/auditorias/externos.py` y `riesgo_proveedor.py`.

Con sesión (capacidad en literal en cada firma, la sonda de guardas las ve):

- `auditorias.administrar`: accesos por enlace del auditor externo (conceder, revocar, registro) y la configuración
  de externos (código por correo, plazo máximo, intentos);
- `auditorias.gestionar`: asignar autoevaluaciones a proveedores y clientes y pasar la de un proveedor a su
  evaluación de riesgo (D-19; además `proveedores.gestionar` en el servicio);
- `auditorias.ver`: lista de lo asignado fuera, destinos y la propuesta de riesgo.

Sin sesión (`/externo/{token}/...`, docs/seguridad/rutas_anonimas.md): la credencial es el token del acceso (solo su
huella en `aud_accesos`) y, si el acceso lo exige, la sesión que abre el código por correo (cabecera
`X-Sesion-Externa`, solo su huella). La sesión de base declara su contexto («auditorias: acceso externo») y publica
la empresa del acceso al resolverlo. Límite por IP en todas (slowapi) y de intentos del código por acceso (servicio).
Token malo, caducado o revocado: el mismo 401; auditoría fuera del alcance: 404.
"""
from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter, Depends, File, Form, Header, Query, Request, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.auditorias_ficheros import respuesta_de_fichero
from app.core.deps import get_db, requiere_capacidad
from app.core.network import ip_del_cliente
from app.core.ratelimit import limiter
from app.core.config import settings
from app.core.responses import APIResponse
from app.db.session import sesion_de_sistema
from app.models.user import User
from app.services.auditorias import externos, riesgo_proveedor
from app.core.topes_de_texto import TextoId, largo_de_columna
import json
from app.core.uploads import read_upload_within_limit_sync
from app.services.auditorias import externos_sin_conexion

router = APIRouter()

_CONTEXTO = "auditorias: acceso externo"


def _ok(data):
    return APIResponse.ok(data=data)


def _ip(request: Request) -> Optional[str]:
    return ip_del_cliente(request)


def _leer_publico(fichero: UploadFile, org: str, db: Session) -> bytes:
    from app.core.config import settings
    # import tardío: los tests sustituyen `get_runtime_int`
    from app.services.settings_service import get_runtime_int
    maximo = get_runtime_int(db, "MAX_FILE_SIZE_MB", org) or settings.MAX_FILE_SIZE_MB
    return read_upload_within_limit_sync(fichero, int(maximo) * 1024 * 1024)


def _fichero(contenido: bytes, tipo: str, nombre: str):
    return respuesta_de_fichero(contenido, tipo, nombre)


# ── Esquemas ─────────────────────────────────────────────────────────────────

class AccesoIn(BaseModel):
    auditor_id: str = Field(min_length=1, max_length=36)
    auditoria_id: Optional[str] = Field(None, max_length=36)
    plan_id: Optional[str] = Field(None, max_length=36)
    modo: Optional[str] = Field(None, max_length=10)
    dias: Optional[int] = Field(None, ge=1, le=365)
    idioma: Optional[str] = Field(None, max_length=largo_de_columna("aud_accesos.idioma"))
    exige_codigo: Optional[bool] = None


class AutoevaluacionIn(BaseModel):
    destino: str = Field(min_length=1, max_length=10)
    ids: list[TextoId] = Field(min_length=1, max_length=200)
    tipo: Optional[str] = Field(None, max_length=60)
    plantilla_id: Optional[str] = Field(None, max_length=36)
    version_id: Optional[str] = Field(None, max_length=36)
    titulo: Optional[str] = Field(None, max_length=300)
    fecha_prevista: Optional[str] = Field(None, max_length=10)
    ventana_hasta: Optional[str] = Field(None, max_length=10)
    idioma: Optional[str] = Field(None, max_length=5)
    responsable_id: Optional[str] = Field(None, max_length=36)


class RiesgoIn(BaseModel):
    criteria: Optional[dict[str, int]] = None
    due_diligence_done: Optional[bool] = None
    notes: Optional[str] = Field(None, max_length=2000)


class ConfiguracionExternosIn(BaseModel):
    externos_codigo: Optional[bool] = None
    externos_max_dias: Optional[int] = Field(None, ge=1, le=365)
    externos_intentos_max: Optional[int] = Field(None, ge=1, le=20)
    in_situ_si_rojo: Optional[bool] = None
    in_situ_dias: Optional[int] = Field(None, ge=1, le=365)


class CodigoIn(BaseModel):
    codigo: str = Field(min_length=4, max_length=12)


class EmpezarExternoIn(BaseModel):
    ubicacion: Optional[dict[str, Any]] = None
    idioma: Optional[str] = Field(None, max_length=5)
    # PENDIENTE 37: lo hecho sin conexión ({dispositivo, lote, capturado_desde, capturado_hasta}) y el QR del ámbito
    # leído con la cámara ({codigo, leido_en}); los dos los comprueba el servidor.
    sin_conexion: Optional[dict[str, Any]] = None
    ambito_qr: Optional[dict[str, Any]] = None


class RespuestasExternoIn(BaseModel):
    respuestas: list[dict[str, Any]] = Field(default_factory=list, max_length=1000)
    sin_conexion: Optional[dict[str, Any]] = None


class CopiaExternaIn(BaseModel):
    """PENDIENTE 37: lo hecho sin conexión que no se pudo aplicar (igual que la copia de dentro)."""
    clave: str = Field(min_length=1, max_length=80)
    motivo: Optional[str] = Field(None, max_length=40)
    respuestas: list[dict[str, Any]] = Field(default_factory=list, max_length=1000)
    evidencias: list[dict[str, Any]] = Field(default_factory=list, max_length=200)
    sin_conexion: Optional[dict[str, Any]] = None


def json_de_formulario(texto: Optional[str]):
    """Un campo de formulario con JSON (bloque `sin_conexion`); si no es JSON válido, nada."""
    if not texto:
        return None
    try:
        return json.loads(texto)
    except ValueError:
        return None


# ── Con sesión: accesos, autoevaluaciones, riesgo y configuración ────────────

@router.get("/accesos", summary="Accesos por enlace de auditores externos (módulo)")
def listar_accesos(auditoria_id: Optional[str] = Query(None, max_length=36),
                   plan_id: Optional[str] = Query(None, max_length=36), db: Session = Depends(get_db),
                   current_user: User = Depends(requiere_capacidad("auditorias.administrar"))):
    return _ok(externos.listar_accesos(db, current_user, auditoria_id, plan_id))


@router.post("/accesos", status_code=201, summary="Conceder un enlace a un auditor externo (devuelve el token una vez)")
def conceder_acceso(payload: AccesoIn, db: Session = Depends(get_db),
                    current_user: User = Depends(requiere_capacidad("auditorias.administrar"))):
    return _ok(externos.conceder(db, current_user, payload.model_dump(exclude_unset=True)))


@router.post("/accesos/{acceso_id}/revocar", summary="Revocar un enlace de auditor externo")
def revocar_acceso(acceso_id: str, db: Session = Depends(get_db),
                   current_user: User = Depends(requiere_capacidad("auditorias.administrar"))):
    return _ok(externos.revocar(db, current_user, acceso_id))


@router.get("/accesos/{acceso_id}/registro", summary="Todo lo que consultó e hizo el externo con ese enlace")
def registro_de_acceso(acceso_id: str, db: Session = Depends(get_db),
                       current_user: User = Depends(requiere_capacidad("auditorias.administrar"))):
    return _ok(externos.registro(db, current_user, acceso_id))


@router.get("/configuracion/externos", summary="Configuración de externos (código por correo, plazo, intentos)")
def ver_configuracion_externos(db: Session = Depends(get_db),
                               current_user: User = Depends(requiere_capacidad("auditorias.ver"))):
    return _ok(externos.ver_configuracion(db, current_user))


@router.patch("/configuracion/externos", summary="Cambiar la configuración de externos")
def guardar_configuracion_externos(payload: ConfiguracionExternosIn, db: Session = Depends(get_db),
                                   current_user: User = Depends(requiere_capacidad("auditorias.administrar"))):
    return _ok(externos.guardar_configuracion(db, current_user, payload.model_dump(exclude_unset=True)))


@router.get("/autoevaluaciones", summary="Auditorías que hacen externos (proveedores, clientes, auditores)")
def listar_autoevaluaciones(destino: Optional[str] = Query(None, max_length=10), db: Session = Depends(get_db),
                            current_user: User = Depends(requiere_capacidad("auditorias.ver"))):
    return _ok(externos.listar_autoevaluaciones(db, current_user, destino))


@router.get("/autoevaluaciones/destinos", summary="Proveedores o clientes a los que se puede asignar")
def destinos(destino: str = Query(..., max_length=10), db: Session = Depends(get_db),
             current_user: User = Depends(requiere_capacidad("auditorias.gestionar"))):
    return _ok(externos.destinos(db, current_user, destino))


@router.post("/autoevaluaciones", status_code=201, summary="Asignar una autoevaluación a proveedores o clientes")
def asignar(payload: AutoevaluacionIn, db: Session = Depends(get_db),
            current_user: User = Depends(requiere_capacidad("auditorias.gestionar"))):
    return _ok(externos.asignar_autoevaluaciones(db, current_user, payload.model_dump(exclude_unset=True)))


@router.get("/{auditoria_id}/evaluacion-de-riesgo", summary="Propuesta de evaluación de riesgo del proveedor (D-19)")
def ver_riesgo(auditoria_id: str, db: Session = Depends(get_db),
               current_user: User = Depends(requiere_capacidad("auditorias.ver"))):
    return _ok(riesgo_proveedor.propuesta(db, current_user, auditoria_id))


@router.post("/{auditoria_id}/evaluacion-de-riesgo", status_code=201,
             summary="Pasar la auditoría del proveedor a su evaluación de riesgo (D-19)")
def crear_riesgo(auditoria_id: str, payload: RiesgoIn, db: Session = Depends(get_db),
                 current_user: User = Depends(requiere_capacidad("auditorias.gestionar"))):
    return _ok(riesgo_proveedor.crear(db, current_user, auditoria_id, payload.model_dump(exclude_unset=True)))


# ── Sin sesión: el enlace del auditor externo ────────────────────────────────

@router.get("/externo/{token}", summary="Enlace del auditor externo: ¿hace falta código? y su alcance")
@limiter.limit(settings.RATE_LIMIT_CONSULTA)
def externo_inicio(token: str, request: Request, x_sesion_externa: Optional[str] = Header(None, max_length=200),
                   db: Session = Depends(sesion_de_sistema(_CONTEXTO))):
    return _ok(externos.inicio(db, token, x_sesion_externa, _ip(request)))


@router.post("/externo/{token}/codigo", summary="Enviar el código de un solo uso al correo del auditor")
@limiter.limit(settings.RATE_LIMIT_ENVIO_CODIGO)
def externo_pedir_codigo(token: str, request: Request, db: Session = Depends(sesion_de_sistema(_CONTEXTO))):
    return _ok(externos.pedir_codigo(db, token, _ip(request)))


@router.post("/externo/{token}/codigo/verificar", summary="Comprobar el código y abrir la sesión del enlace")
@limiter.limit(settings.RATE_LIMIT_VERIFICACION)
def externo_verificar_codigo(token: str, payload: CodigoIn, request: Request,
                             db: Session = Depends(sesion_de_sistema(_CONTEXTO))):
    return _ok(externos.verificar_codigo(db, token, payload.codigo, _ip(request)))


def _resolver(db: Session, token: str, sesion: Optional[str], request: Request, auditoria_id: str):
    x, actor = externos.resolver(db, token, sesion=sesion, ip=_ip(request))
    return x, actor, externos.auditoria_del_alcance(db, x, auditoria_id)


@router.get("/externo/{token}/auditorias/{auditoria_id}", summary="Ficha para el auditor externo (solo su alcance)")
@limiter.limit(settings.RATE_LIMIT_LECTURA)
def externo_ficha(token: str, auditoria_id: str, request: Request,
                  x_sesion_externa: Optional[str] = Header(None, max_length=200),
                  db: Session = Depends(sesion_de_sistema(_CONTEXTO))):
    _x, actor, a = _resolver(db, token, x_sesion_externa, request, auditoria_id)
    return _ok(externos.ficha_por_enlace(db, actor, a))


@router.post("/externo/{token}/auditorias/{auditoria_id}/empezar", summary="Empezar (el auditor externo la bloquea)")
@limiter.limit(settings.RATE_LIMIT_ESCRITURA)
def externo_empezar(token: str, auditoria_id: str, payload: EmpezarExternoIn, request: Request,
                    x_sesion_externa: Optional[str] = Header(None, max_length=200),
                    db: Session = Depends(sesion_de_sistema(_CONTEXTO))):
    _x, actor, a = _resolver(db, token, x_sesion_externa, request, auditoria_id)
    return _ok(externos.empezar(db, actor, a, payload.model_dump(exclude_unset=True),
                                dispositivo=request.headers.get("user-agent")))


@router.put("/externo/{token}/auditorias/{auditoria_id}/respuestas", summary="Guardar respuestas (evaluación común)")
@limiter.limit(settings.RATE_LIMIT_INTERACTIVO)
def externo_responder(token: str, auditoria_id: str, payload: RespuestasExternoIn, request: Request,
                      x_sesion_externa: Optional[str] = Header(None, max_length=200),
                      db: Session = Depends(sesion_de_sistema(_CONTEXTO))):
    _x, actor, a = _resolver(db, token, x_sesion_externa, request, auditoria_id)
    return _ok(externos.responder(db, actor, a, payload.respuestas, payload.sin_conexion))


@router.post("/externo/{token}/auditorias/{auditoria_id}/evidencias", status_code=201,
             summary="Subir una foto, vídeo o adjunto (a Documentos)")
@limiter.limit(settings.RATE_LIMIT_SUBIDA)
def externo_evidencia(token: str, auditoria_id: str, request: Request, fichero: UploadFile = File(...),
                      tipo: str = Form("foto"), pregunta: Optional[str] = Form(None, max_length=80),
                      tomada_en: Optional[str] = Form(None, max_length=40), anotada: bool = Form(False),
                      sin_conexion: Optional[str] = Form(None, max_length=2000),
                      x_sesion_externa: Optional[str] = Header(None, max_length=200),
                      db: Session = Depends(sesion_de_sistema(_CONTEXTO))):
    _x, actor, a = _resolver(db, token, x_sesion_externa, request, auditoria_id)
    return _ok(externos.subir(db, actor, a, fichero, _leer_publico(fichero, a.organization_id, db), tipo=tipo,
                              pregunta=pregunta, tomada_en=tomada_en, anotada=anotada,
                              sin_conexion=json_de_formulario(sin_conexion)))


@router.get("/externo/{token}/auditorias/{auditoria_id}/evidencias/{evidencia_id}",
            summary="Ver una evidencia de la auditoría (solo su alcance)")
@limiter.limit(settings.RATE_LIMIT_LECTURA)
def externo_ver_evidencia(token: str, auditoria_id: str, evidencia_id: str, request: Request,
                          x_sesion_externa: Optional[str] = Header(None, max_length=200),
                          db: Session = Depends(sesion_de_sistema(_CONTEXTO))):
    _x, actor, a = _resolver(db, token, x_sesion_externa, request, auditoria_id)
    return _fichero(*externos.contenido_de_evidencia(db, actor, a, evidencia_id))


@router.get("/externo/{token}/auditorias/{auditoria_id}/imagenes/{document_id}",
            summary="Imagen del estándar de una pregunta de la auditoría (F6; solo las que usa)")
@limiter.limit(settings.RATE_LIMIT_INTERACTIVO)
def externo_ver_imagen(token: str, auditoria_id: str, document_id: str, request: Request,
                       x_sesion_externa: Optional[str] = Header(None, max_length=200),
                       db: Session = Depends(sesion_de_sistema(_CONTEXTO))):
    _x, actor, a = _resolver(db, token, x_sesion_externa, request, auditoria_id)
    return _fichero(*externos.contenido_de_imagen(db, actor, a, document_id))


@router.delete("/externo/{token}/auditorias/{auditoria_id}/evidencias/{evidencia_id}",
               summary="Quitar una evidencia propia (en curso)")
@limiter.limit(settings.RATE_LIMIT_ESCRITURA)
def externo_borrar_evidencia(token: str, auditoria_id: str, evidencia_id: str, request: Request,
                             x_sesion_externa: Optional[str] = Header(None, max_length=200),
                             db: Session = Depends(sesion_de_sistema(_CONTEXTO))):
    _x, actor, _a = _resolver(db, token, x_sesion_externa, request, auditoria_id)
    return _ok(externos.borrar_evidencia(db, actor, evidencia_id))


@router.post("/externo/{token}/auditorias/{auditoria_id}/firmas", summary="Firma del auditor externo (PNG)")
@limiter.limit(settings.RATE_LIMIT_ESCRITURA_SENSIBLE)
def externo_firmar(token: str, auditoria_id: str, request: Request, fichero: UploadFile = File(...),
                   sin_conexion: Optional[str] = Form(None, max_length=2000),
                   x_sesion_externa: Optional[str] = Header(None, max_length=200),
                   db: Session = Depends(sesion_de_sistema(_CONTEXTO))):
    _x, actor, a = _resolver(db, token, x_sesion_externa, request, auditoria_id)
    return _ok(externos.firmar(db, actor, a, fichero, _leer_publico(fichero, a.organization_id, db),
                               sin_conexion=json_de_formulario(sin_conexion)))


@router.post("/externo/{token}/auditorias/{auditoria_id}/enviar", summary="Enviar (completa; la revisa la empresa)")
@limiter.limit(settings.RATE_LIMIT_ESCRITURA_SENSIBLE)
def externo_enviar(token: str, auditoria_id: str, payload: EmpezarExternoIn, request: Request,
                   x_sesion_externa: Optional[str] = Header(None, max_length=200),
                   db: Session = Depends(sesion_de_sistema(_CONTEXTO))):
    _x, actor, a = _resolver(db, token, x_sesion_externa, request, auditoria_id)
    return _ok(externos.enviar(db, actor, a, payload.model_dump(exclude_unset=True)))


# PENDIENTE 37 (docs/AUDITORIAS.md §17.3): lo hecho sin conexión que no se pudo aplicar, como copia (no se pierde).
@router.post("/externo/{token}/auditorias/{auditoria_id}/sin-conexion/copias", status_code=201,
             summary="Guardar como copia lo hecho sin conexión que no se pudo aplicar")
@limiter.limit(settings.RATE_LIMIT_ESCRITURA_SENSIBLE)
def externo_depositar(token: str, auditoria_id: str, payload: CopiaExternaIn, request: Request,
                      x_sesion_externa: Optional[str] = Header(None, max_length=200),
                      db: Session = Depends(sesion_de_sistema(_CONTEXTO))):
    x, actor = externos.resolver(db, token, sesion=x_sesion_externa, ip=_ip(request))
    a = externos.auditoria_del_alcance(db, x, auditoria_id, con_anuladas=True)
    return _ok(externos_sin_conexion.depositar(db, actor, a, payload.model_dump()))


@router.post("/externo/{token}/auditorias/{auditoria_id}/sin-conexion/copias/{copia_id}/ficheros", status_code=201,
             summary="Fichero de una evidencia de la copia sin conexión")
@limiter.limit(settings.RATE_LIMIT_SUBIDA)
def externo_fichero_de_copia(token: str, auditoria_id: str, copia_id: str, request: Request,
                             fichero: UploadFile = File(...), local_id: str = Form(..., max_length=80),
                             x_sesion_externa: Optional[str] = Header(None, max_length=200),
                             db: Session = Depends(sesion_de_sistema(_CONTEXTO))):
    x, actor = externos.resolver(db, token, sesion=x_sesion_externa, ip=_ip(request))
    a = externos.auditoria_del_alcance(db, x, auditoria_id, con_anuladas=True)
    return _ok(externos_sin_conexion.subir_fichero(db, actor, a, copia_id, local_id, fichero,
                                                   _leer_publico(fichero, a.organization_id, db)))
