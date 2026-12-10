"""Auditorías F2: ejecución, puntuación, hallazgos y acciones, informe y bandeja única (docs/AUDITORIAS.md §11).

Prefijo `/api/v1/auditorias`. La lógica está en `app/services/auditorias/` (`ejecucion`, `evidencias`,
`hallazgos`, `bandeja`, `informe`). Capacidades en literal en cada firma (la sonda de guardas las ve):

- `auditorias.ver`: bandeja, lista, ficha, informe PDF, evidencias e imágenes del estándar, hallazgos y acciones
  (el servicio acota: sin `auditorias.gestionar`, solo las auditorías en las que se participa);
- `auditorias.ejecutar`: empezar, responder, evidencias, firmas, enviar; corregir un hallazgo; hacer y editar
  las acciones propias;
- `auditorias.gestionar`: crear, asignar, revisar, hallazgos, cerrar, anular, destino, acciones y verificar
  (con SoD en el servicio) y el panel;
- `auditorias.plantillas`: subir la imagen del estándar desde el constructor.

Todo por empresa (fila de otra empresa = 404). Las filas de Certificaciones (`origen = 'certificacion'`) salen en
la bandeja, la lista y el panel; sus hallazgos y acciones se tratan con la fachada de Certificaciones (que exige
además `certificaciones.auditar`).

F6 (docs/AUDITORIAS.md §15.2, D2): la pantalla de Certificaciones usa ya estas rutas y las 14 de
`/certificaciones/auditorias|hallazgos|acciones` quedan obsoletas (docs/integraciones/RUTAS_OBSOLETAS.md). Para las
de Certificaciones: `GET ?ficha=certificacion[&programa_cert_id=]` y `GET /hallazgos?ficha=certificacion[&…]`
devuelven la ficha de Certificaciones (todas o las del programa; con `certificaciones.ver`); `POST` con `programa_cert_id`, `PATCH /{id}` y `POST /{id}/hallazgos`
de una de Certificaciones van a su fachada (con `certificaciones.auditar`): `services/auditorias/de_certificacion.py`.
"""
from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.auditorias_ficheros import leer_con_tope, respuesta_de_fichero
from app.api.descargas import respuesta_de_descarga
from app.core.deps import get_db, requiere_capacidad
from app.core.responses import APIResponse
from app.models.user import User
from app.services.auditorias import bandeja, de_certificacion, ejecucion, evidencias, hallazgos, informe

router = APIRouter()

# F3 (docs/AUDITORIAS.md §12): planificación, LPA y escalado. Se monta PRIMERO para que `/programas`,
# `/planes`, `/calendario`… no los capture `/{auditoria_id}`.
from app.api.v1.endpoints import auditorias_planificacion as _planificacion  # noqa: E402

router.include_router(_planificacion.router)

# F4 (docs/AUDITORIAS.md §13): trabajo sin conexión (lista para llevar, paquete, copias en conflicto y política de la
# copia local). También antes de `/{auditoria_id}`.
from app.api.v1.endpoints import auditorias_sin_conexion as _sin_conexion  # noqa: E402

router.include_router(_sin_conexion.router)

# F5 (docs/AUDITORIAS.md §14): accesos del auditor externo, autoevaluaciones de proveedores y clientes, evaluación de
# riesgo del proveedor y las rutas sin sesión del enlace (`/externo/{token}/...`). También antes de `/{auditoria_id}`.
from app.api.v1.endpoints import auditorias_externos as _externos  # noqa: E402

router.include_router(_externos.router)

# PENDIENTE 37 (docs/AUDITORIAS.md §17): ámbitos y su QR, leer un QR y la auditoría in situ desde una autoevaluación.
# También antes de `/{auditoria_id}`.
from app.api.v1.endpoints import auditorias_en_campo as _en_campo  # noqa: E402

router.include_router(_en_campo.router)

# F7 (docs/AUDITORIAS.md §16.4): IA opcional por empresa, siempre como propuesta. También antes de `/{auditoria_id}`.
from app.api.v1.endpoints import auditorias_ia as _ia  # noqa: E402
from app.core.topes_de_texto import TextoNombre

router.include_router(_ia.router)


def _ok(data):
    return APIResponse.ok(data=data)


def _d(m: BaseModel) -> dict:
    return m.model_dump(exclude_unset=True)


def _leer(db: Session, usuario: User, fichero: UploadFile) -> bytes:
    """El fichero con el tope de tamaño de la empresa (el mismo de `/documents/upload`)."""
    return leer_con_tope(db, getattr(usuario, "organization_id", None), fichero)


def _json(texto: Optional[str]):
    """Un campo de formulario con JSON (ubicación, bloque `sin_conexion`); si no es JSON válido, nada."""
    if not texto:
        return None
    import json
    try:
        return json.loads(texto)
    except ValueError:
        return None


def _fichero(contenido: bytes, tipo: str, nombre: str) -> Response:
    return respuesta_de_fichero(contenido, tipo, nombre)


# ── Esquemas ─────────────────────────────────────────────────────────────────

class AuditoriaIn(BaseModel):
    tipo: str = Field(min_length=1, max_length=60)
    titulo: Optional[str] = Field(None, max_length=300)
    plantilla_id: Optional[str] = Field(None, max_length=36)
    version_id: Optional[str] = Field(None, max_length=36)
    ambito_id: Optional[str] = Field(None, max_length=36)
    auditor_usuario_id: Optional[str] = Field(None, max_length=36)
    equipo: Optional[list[TextoNombre]] = Field(None, max_length=50)
    auditado_id: Optional[str] = Field(None, max_length=36)
    responsable_id: Optional[str] = Field(None, max_length=36)
    fecha_prevista: Optional[str] = Field(None, max_length=10)
    ventana_hasta: Optional[str] = Field(None, max_length=10)
    nivel_lpa: Optional[int] = Field(None, ge=1, le=20)
    idioma: Optional[str] = Field(None, max_length=5)
    # F6 (§15.2): una auditoría de Certificaciones (la de un programa; va a su fachada).
    programa_cert_id: Optional[str] = Field(None, max_length=36)
    marco: Optional[str] = Field(None, max_length=60)
    entidad_id: Optional[str] = Field(None, max_length=36)
    auditor_externo_id: Optional[str] = Field(None, max_length=36)
    fecha_inicio: Optional[str] = Field(None, max_length=10)
    fecha_fin: Optional[str] = Field(None, max_length=10)
    plan: Optional[str] = Field(None, max_length=20000)


class AuditoriaCambioIn(BaseModel):
    titulo: Optional[str] = Field(None, max_length=300)
    ambito_id: Optional[str] = Field(None, max_length=36)
    auditor_usuario_id: Optional[str] = Field(None, max_length=36)
    equipo: Optional[list[TextoNombre]] = Field(None, max_length=50)
    auditado_id: Optional[str] = Field(None, max_length=36)
    responsable_id: Optional[str] = Field(None, max_length=36)
    fecha_prevista: Optional[str] = Field(None, max_length=10)
    ventana_hasta: Optional[str] = Field(None, max_length=10)
    nivel_lpa: Optional[int] = Field(None, ge=1, le=20)
    idioma: Optional[str] = Field(None, max_length=5)
    # F6 (§15.2): solo para las de Certificaciones (plan, agenda, muestras, resultado, estado y conclusión).
    tipo: Optional[str] = Field(None, max_length=60)
    marco: Optional[str] = Field(None, max_length=60)
    entidad_id: Optional[str] = Field(None, max_length=36)
    auditor_externo_id: Optional[str] = Field(None, max_length=36)
    fecha_inicio: Optional[str] = Field(None, max_length=10)
    fecha_fin: Optional[str] = Field(None, max_length=10)
    plan: Optional[str] = Field(None, max_length=20000)
    agenda: Optional[list[Any]] = Field(None, max_length=500)
    muestras: Optional[list[Any]] = Field(None, max_length=2000)
    resultado: Optional[str] = Field(None, max_length=20000)
    conclusion: Optional[str] = Field(None, max_length=20)
    estado: Optional[str] = Field(None, max_length=15)


class UbicacionIn(BaseModel):
    ubicacion: Optional[dict[str, Any]] = None
    idioma: Optional[str] = Field(None, max_length=5)
    # F4: lo hecho sin conexión ({dispositivo, lote, capturado_desde, capturado_hasta}) para el registro.
    sin_conexion: Optional[dict[str, Any]] = None
    # PENDIENTE 37: el QR del ámbito leído con la cámara ({codigo, leido_en}); lo compara el servidor.
    ambito_qr: Optional[dict[str, Any]] = None


class RespuestasIn(BaseModel):
    respuestas: list[dict[str, Any]] = Field(default_factory=list, max_length=1000)
    motivo: Optional[str] = Field(None, max_length=2000)
    sin_conexion: Optional[dict[str, Any]] = None       # F4: registro de la sincronización
    ia: Optional[dict[str, Any]] = None                 # PENDIENTE 49: {token, preguntas} tomadas de la IA


class RevisarIn(BaseModel):
    hallazgos: Optional[list[dict[str, Any]]] = Field(None, max_length=1000)


class CerrarIn(BaseModel):
    conclusion: str = Field(min_length=1, max_length=20)
    resultado: Optional[str] = Field(None, max_length=20000)


class MotivoIn(BaseModel):
    motivo: str = Field(min_length=1, max_length=2000)


class HallazgoIn(BaseModel):
    tipo: str = Field(min_length=1, max_length=30)
    titulo: str = Field(min_length=1, max_length=300)
    descripcion: Optional[str] = Field(None, max_length=8000)
    pregunta: Optional[str] = Field(None, max_length=80)
    critica: Optional[bool] = None
    fecha_limite: Optional[str] = Field(None, max_length=10)
    control_id: Optional[str] = Field(None, max_length=36)     # F6: control común (las de Certificaciones)


class HallazgoCambioIn(BaseModel):
    tipo: Optional[str] = Field(None, max_length=30)
    titulo: Optional[str] = Field(None, max_length=300)
    descripcion: Optional[str] = Field(None, max_length=8000)
    critica: Optional[bool] = None
    fecha_limite: Optional[str] = Field(None, max_length=10)
    estado: Optional[str] = Field(None, max_length=15)


class CerrarHallazgoIn(BaseModel):
    comentario: Optional[str] = Field(None, max_length=4000)


class DestinoIn(BaseModel):
    destino: str = Field(min_length=1, max_length=15)
    riesgo_id: Optional[str] = Field(None, max_length=36)
    leccion_id: Optional[str] = Field(None, max_length=36)
    project_id: Optional[str] = Field(None, max_length=36)
    probability: Optional[str] = Field(None, max_length=15)
    impact: Optional[str] = Field(None, max_length=15)
    owner_id: Optional[str] = Field(None, max_length=36)
    categoria: Optional[str] = Field(None, max_length=40)
    recomendacion: Optional[str] = Field(None, max_length=4000)


class AccionIn(BaseModel):
    clase: Optional[str] = Field(None, max_length=15)
    metodo: Optional[str] = Field(None, max_length=15)
    analisis: Optional[dict[str, Any]] = None
    analisis_causa: Optional[str] = Field(None, max_length=8000)
    plan: str = Field(min_length=1, max_length=8000)
    responsable_id: Optional[str] = Field(None, max_length=36)
    fecha_limite: Optional[str] = Field(None, max_length=10)


class AccionCambioIn(BaseModel):
    clase: Optional[str] = Field(None, max_length=15)
    metodo: Optional[str] = Field(None, max_length=15)
    analisis: Optional[dict[str, Any]] = None
    analisis_causa: Optional[str] = Field(None, max_length=8000)
    plan: Optional[str] = Field(None, max_length=8000)
    responsable_id: Optional[str] = Field(None, max_length=36)
    fecha_limite: Optional[str] = Field(None, max_length=10)
    estado: Optional[str] = Field(None, max_length=15)


class VerificarIn(BaseModel):
    eficaz: bool
    verificacion: Optional[str] = Field(None, max_length=4000)


# ── Lectura (rutas fijas antes que /{auditoria_id}) ──────────────────────────

@router.get("/bandeja", summary="Bandeja única: lo pendiente de la persona (módulo y Certificaciones)")
def ver_bandeja(origen: Optional[str] = Query(None, max_length=20), db: Session = Depends(get_db),
                current_user: User = Depends(requiere_capacidad("auditorias.ver"))):
    return _ok(bandeja.bandeja(db, current_user, origen=origen))


@router.get("/panel", summary="Panel de gestión: estados, semáforos, nota media, hallazgos y acciones")
def ver_panel(origen: Optional[str] = Query(None, max_length=20), db: Session = Depends(get_db),
              current_user: User = Depends(requiere_capacidad("auditorias.gestionar"))):
    return _ok(ejecucion.panel(db, current_user, origen=origen))


@router.get("/catalogo", summary="Tipos, plantillas publicadas, ámbitos y listas de valores")
def ver_catalogo(db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("auditorias.ver"))):
    return _ok(ejecucion.catalogo_de_ejecucion(db, current_user))


@router.get("", summary="Auditorías (las mías; con auditorias.gestionar, todas)")
def listar(tipo: Optional[str] = Query(None, max_length=60), estado: Optional[str] = Query(None, max_length=15),
           origen: Optional[str] = Query(None, max_length=20), ambito_id: Optional[str] = Query(None, max_length=36),
           semaforo: Optional[str] = Query(None, max_length=10), q: Optional[str] = Query(None, max_length=200),
           mias: bool = False, limite: int = Query(200, ge=1, le=1000),
           programa_cert_id: Optional[str] = Query(None, max_length=36),
           ficha: Optional[str] = Query(None, pattern="^certificacion$"), db: Session = Depends(get_db),
           current_user: User = Depends(requiere_capacidad("auditorias.ver"))):
    if programa_cert_id or ficha:
        # F6 (§15.2): las de un programa de certificación, con su ficha (antes GET /certificaciones/auditorias).
        return _ok(de_certificacion.listar(db, current_user, programa_cert_id))
    return _ok(ejecucion.listar(db, current_user, tipo=tipo, estado=estado, origen=origen, ambito_id=ambito_id,
                                semaforo=semaforo, q=q, solo_mias=mias, limite=limite))


@router.get("/hallazgos", summary="Hallazgos (de los dos orígenes) con sus acciones")
def listar_hallazgos(auditoria_id: Optional[str] = Query(None, max_length=36),
                     estado: Optional[str] = Query(None, max_length=15), origen: Optional[str] = Query(None, max_length=20),
                     solo_abiertos: bool = False, programa_cert_id: Optional[str] = Query(None, max_length=36),
                     ficha: Optional[str] = Query(None, pattern="^certificacion$"), db: Session = Depends(get_db),
                     current_user: User = Depends(requiere_capacidad("auditorias.ver"))):
    if programa_cert_id or ficha:
        # F6 (§15.2): los de un programa de certificación, con su ficha (antes GET /certificaciones/hallazgos).
        return _ok(de_certificacion.hallazgos(db, current_user, programa_cert_id, solo_abiertos=solo_abiertos))
    return _ok(hallazgos.listar_hallazgos(db, current_user, auditoria_id=auditoria_id, estado=estado, origen=origen,
                                          solo_abiertos=solo_abiertos))


@router.get("/acciones", summary="Acciones (las mías; con auditorias.gestionar, todas)")
def listar_acciones(estado: Optional[str] = Query(None, max_length=15), origen: Optional[str] = Query(None, max_length=20),
                    solo_vencidas: bool = False, mias: bool = False, db: Session = Depends(get_db),
                    current_user: User = Depends(requiere_capacidad("auditorias.ver"))):
    return _ok(hallazgos.listar_acciones(db, current_user, estado=estado, origen=origen, solo_vencidas=solo_vencidas,
                                         mias=mias))


@router.get("/evidencias/{evidencia_id}/contenido", summary="Fichero de una evidencia o firma")
def ver_evidencia(evidencia_id: str, db: Session = Depends(get_db),
                  current_user: User = Depends(requiere_capacidad("auditorias.ver"))):
    contenido, tipo, nombre = evidencias.contenido_de_evidencia(db, current_user, evidencia_id)
    return _fichero(contenido, tipo, nombre)


@router.get("/imagenes/{document_id}", summary="Imagen del estándar de una pregunta")
def ver_imagen(document_id: str, db: Session = Depends(get_db),
               current_user: User = Depends(requiere_capacidad("auditorias.ver"))):
    contenido, tipo, nombre = evidencias.contenido_de_imagen(db, current_user, document_id)
    return _fichero(contenido, tipo, nombre)


@router.get("/{auditoria_id}", summary="Ficha de la auditoría (formulario, respuestas, evaluación, hallazgos)")
def ver(auditoria_id: str, db: Session = Depends(get_db),
        current_user: User = Depends(requiere_capacidad("auditorias.ver"))):
    return _ok(ejecucion.ficha(db, current_user, auditoria_id))


@router.get("/{auditoria_id}/informe", summary="Informe PDF (exportador único, marca de la empresa)")
def ver_informe(auditoria_id: str, idioma: Optional[str] = Query(None, max_length=5), db: Session = Depends(get_db),
                current_user: User = Depends(requiere_capacidad("auditorias.ver"))):
    return respuesta_de_descarga(informe.informe(db, current_user, auditoria_id, idioma))


# ── Planificación a mano, revisión y cierre (auditorias.gestionar) ───────────

@router.post("", status_code=201, summary="Nueva auditoría con una versión publicada del formulario")
def crear(payload: AuditoriaIn, db: Session = Depends(get_db),
          current_user: User = Depends(requiere_capacidad("auditorias.gestionar"))):
    datos = _d(payload)
    if datos.get("programa_cert_id"):
        return _ok(de_certificacion.crear(db, current_user, datos))
    return _ok(ejecucion.crear(db, current_user, de_certificacion.solo_del_modulo(datos)))


@router.patch("/{auditoria_id}", summary="Editar o asignar (mientras se planifica)")
def editar(auditoria_id: str, payload: AuditoriaCambioIn, db: Session = Depends(get_db),
           current_user: User = Depends(requiere_capacidad("auditorias.gestionar"))):
    datos = _d(payload)
    if de_certificacion.es_de_certificacion(db, current_user, auditoria_id):
        return _ok(de_certificacion.editar(db, current_user, auditoria_id, datos))
    return _ok(ejecucion.editar(db, current_user, auditoria_id,
                                {k: v for k, v in de_certificacion.solo_del_modulo(datos).items() if k != "tipo"}))


@router.post("/{auditoria_id}/revisar", summary="Pasar a revisión: hallazgos propuestos → hallazgos (SoD)")
def revisar(auditoria_id: str, payload: RevisarIn, db: Session = Depends(get_db),
            current_user: User = Depends(requiere_capacidad("auditorias.gestionar"))):
    return _ok(ejecucion.revisar(db, current_user, auditoria_id, payload.hallazgos))


@router.post("/{auditoria_id}/hallazgos", status_code=201, summary="Hallazgo a mano")
def crear_hallazgo(auditoria_id: str, payload: HallazgoIn, db: Session = Depends(get_db),
                   current_user: User = Depends(requiere_capacidad("auditorias.gestionar"))):
    datos = _d(payload)
    if de_certificacion.es_de_certificacion(db, current_user, auditoria_id):
        return _ok(de_certificacion.crear_hallazgo(db, current_user, auditoria_id, datos))
    datos.pop("control_id", None)
    return _ok(hallazgos.crear_hallazgo(db, current_user, auditoria_id, datos))


@router.post("/{auditoria_id}/cerrar", summary="Cerrar con conclusión (SoD; no favorable con NC mayor abierta)")
def cerrar(auditoria_id: str, payload: CerrarIn, db: Session = Depends(get_db),
           current_user: User = Depends(requiere_capacidad("auditorias.gestionar"))):
    return _ok(ejecucion.cerrar(db, current_user, auditoria_id, payload.conclusion, payload.resultado))


@router.post("/{auditoria_id}/anular", summary="Anular con motivo")
def anular(auditoria_id: str, payload: MotivoIn, db: Session = Depends(get_db),
           current_user: User = Depends(requiere_capacidad("auditorias.gestionar"))):
    return _ok(ejecucion.anular(db, current_user, auditoria_id, payload.motivo))


# ── Ejecución (auditorias.ejecutar) ──────────────────────────────────────────

@router.post("/{auditoria_id}/empezar", summary="Empezar (un auditor por auditoría)")
def empezar(auditoria_id: str, payload: UbicacionIn, request: Request, db: Session = Depends(get_db),
            current_user: User = Depends(requiere_capacidad("auditorias.ejecutar"))):
    return _ok(ejecucion.empezar(db, current_user, auditoria_id, _d(payload),
                                 dispositivo=request.headers.get("user-agent")))


@router.put("/{auditoria_id}/respuestas", summary="Guardar un lote de respuestas (idempotente) y evaluar")
def responder(auditoria_id: str, payload: RespuestasIn, db: Session = Depends(get_db),
              current_user: User = Depends(requiere_capacidad("auditorias.ejecutar"))):
    return _ok(ejecucion.responder(db, current_user, auditoria_id, payload.respuestas, payload.motivo,
                                   sin_conexion=payload.sin_conexion, ia=payload.ia))


@router.post("/{auditoria_id}/evidencias", status_code=201, summary="Subir una foto, vídeo o adjunto")
def subir_evidencia(auditoria_id: str, fichero: UploadFile = File(...), tipo: str = Form("foto"),
                    pregunta: Optional[str] = Form(None), tomada_en: Optional[str] = Form(None),
                    anotada: bool = Form(False), ubicacion: Optional[str] = Form(None),
                    sin_conexion: Optional[str] = Form(None, max_length=2000),
                    db: Session = Depends(get_db),
                    current_user: User = Depends(requiere_capacidad("auditorias.ejecutar"))):
    return _ok(evidencias.subir(db, current_user, auditoria_id, fichero, _leer(db, current_user, fichero), tipo=tipo,
                                pregunta=pregunta, tomada_en=tomada_en, anotada=anotada, ubicacion=_json(ubicacion),
                                sin_conexion=_json(sin_conexion)))


@router.delete("/evidencias/{evidencia_id}", summary="Quitar una evidencia (en curso)")
def borrar_evidencia(evidencia_id: str, db: Session = Depends(get_db),
                     current_user: User = Depends(requiere_capacidad("auditorias.ejecutar"))):
    return _ok(evidencias.borrar(db, current_user, evidencia_id))


@router.post("/{auditoria_id}/firmas", summary="Firma manuscrita (PNG) del auditor o del auditado")
def firmar(auditoria_id: str, fichero: UploadFile = File(...), rol: str = Form("auditor"),
           sin_conexion: Optional[str] = Form(None, max_length=2000),
           db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("auditorias.ejecutar"))):
    return _ok(evidencias.firmar(db, current_user, auditoria_id, fichero, _leer(db, current_user, fichero), rol,
                                 sin_conexion=_json(sin_conexion)))


@router.post("/{auditoria_id}/enviar", summary="Enviar (completa, con nota y semáforo)")
def enviar(auditoria_id: str, payload: UbicacionIn, db: Session = Depends(get_db),
           current_user: User = Depends(requiere_capacidad("auditorias.ejecutar"))):
    return _ok(ejecucion.enviar(db, current_user, auditoria_id, _d(payload)))


# ── Hallazgos y acciones ─────────────────────────────────────────────────────

@router.patch("/hallazgos/{hallazgo_id}", summary="Editar un hallazgo")
def editar_hallazgo(hallazgo_id: str, payload: HallazgoCambioIn, db: Session = Depends(get_db),
                    current_user: User = Depends(requiere_capacidad("auditorias.gestionar"))):
    return _ok(hallazgos.editar_hallazgo(db, current_user, hallazgo_id, _d(payload)))


@router.post("/hallazgos/{hallazgo_id}/corregido", summary="Marcar corregido")
def hallazgo_corregido(hallazgo_id: str, db: Session = Depends(get_db),
                       current_user: User = Depends(requiere_capacidad("auditorias.ejecutar"))):
    return _ok(hallazgos.marcar_corregido(db, current_user, hallazgo_id))


@router.post("/hallazgos/{hallazgo_id}/cerrar", summary="Cerrar un hallazgo (SoD: no quien corrigió)")
def cerrar_hallazgo(hallazgo_id: str, payload: CerrarHallazgoIn, db: Session = Depends(get_db),
                    current_user: User = Depends(requiere_capacidad("auditorias.gestionar"))):
    return _ok(hallazgos.cerrar_hallazgo(db, current_user, hallazgo_id, payload.comentario))


@router.post("/hallazgos/{hallazgo_id}/destino", summary="Destino del hallazgo: acción, riesgo o mejora (D12)")
def destino_hallazgo(hallazgo_id: str, payload: DestinoIn, db: Session = Depends(get_db),
                     current_user: User = Depends(requiere_capacidad("auditorias.gestionar"))):
    return _ok(hallazgos.destino(db, current_user, hallazgo_id, _d(payload)))


@router.post("/hallazgos/{hallazgo_id}/acciones", status_code=201, summary="Nueva acción (nace como tarea)")
def crear_accion(hallazgo_id: str, payload: AccionIn, db: Session = Depends(get_db),
                 current_user: User = Depends(requiere_capacidad("auditorias.gestionar"))):
    return _ok(hallazgos.crear_accion(db, current_user, hallazgo_id, _d(payload)))


@router.patch("/acciones/{accion_id}", summary="Editar una acción (su responsable o quien gestiona)")
def editar_accion(accion_id: str, payload: AccionCambioIn, db: Session = Depends(get_db),
                  current_user: User = Depends(requiere_capacidad("auditorias.ejecutar"))):
    return _ok(hallazgos.editar_accion(db, current_user, accion_id, _d(payload)))


@router.post("/acciones/{accion_id}/hecha", summary="Marcar hecha (programa la verificación de eficacia)")
def accion_hecha(accion_id: str, db: Session = Depends(get_db),
                 current_user: User = Depends(requiere_capacidad("auditorias.ejecutar"))):
    return _ok(hallazgos.marcar_hecha(db, current_user, accion_id))


@router.post("/acciones/{accion_id}/verificar", summary="Verificar la eficacia (SoD: no quien la hizo)")
def verificar_accion(accion_id: str, payload: VerificarIn, db: Session = Depends(get_db),
                     current_user: User = Depends(requiere_capacidad("auditorias.gestionar"))):
    return _ok(hallazgos.verificar(db, current_user, accion_id, payload.eficaz, payload.verificacion))


# ── Imagen del estándar (constructor de formularios) ─────────────────────────

@router.post("/imagenes", status_code=201, summary="Subir la imagen del estándar de una pregunta")
def subir_imagen(fichero: UploadFile = File(...), db: Session = Depends(get_db),
                 current_user: User = Depends(requiere_capacidad("auditorias.plantillas"))):
    return _ok(evidencias.subir_imagen(db, current_user, fichero, _leer(db, current_user, fichero)))
