"""Motor analítico: API (F1 base y F2 pregunta en lenguaje natural; sin pantallas aún).
Docs: docs/MOTOR_ANALITICO.md §9 y §11.

La lógica está en `app/services/analitica/` (fachada `servicio.py`). Capacidades:
`analitica.metricas` (consultar métricas certificadas, explicar cambios y recibos),
`analitica.preguntar` (pregunta en lenguaje natural con SSE, conversaciones propias,
historial, valorar y SQL libre validado), `analitica.catalogo` (ejemplos validados,
capa semántica, métricas en borrador, ensayo y almacén), `analitica.certificar`
(certificar y retirar, D9) y `analitica.auditar` (auditoría de preguntas de la empresa).

Un superadmin trabaja en una empresa concreta con `?org_id=`; el resto, en la suya.
"""
from __future__ import annotations

from typing import Any, Literal, Optional

from fastapi import APIRouter, Depends, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.constantes import MAX_TAMANO_DE_PAGINA
from app.core.deps import get_current_user, get_db, requiere_capacidad
from app.core.responses import APIResponse
from app.models.user import User
from app.services.analitica import servicio
from app.services.analitica.ajustes import empresa_valida
from app.services.analitica.catalogo import repositorio
from app.services.analitica.gobierno import auditoria
from app.services.analitica.gobierno.alcance import capacidades
from app.services.analitica.metricas import gobierno
from app.services.analitica.metricas.modelo import MetricQuery
from app.services.formato_regional import idioma_en_curso
from app.services.traduccion.idiomas import IDIOMAS_DE_OPERADOR
from app.core.topes_de_texto import TextoCodigo, TextoLargo, TextoNombre

router = APIRouter()


def _idioma(request: Request) -> str:
    """El de la petición (`X-Idioma` → `Accept-Language`) entre los de operador; si no, la cadena (PENDIENTE 64)."""
    return idioma_en_curso(admitidos=IDIOMAS_DE_OPERADOR)


def _org(org_id: Optional[str] = Query(None, max_length=64),
         current_user: User = Depends(get_current_user)) -> str:
    # 30-11-2026: el superadmin trabaja SOLO en la empresa que ha elegido (acceso_de_superadmin
    # la fija en `organization_id`); antes podía pedir otra con `org_id` y consultarla sin elegirla.
    if org_id and org_id != current_user.organization_id:
        from app.core.codigos_de_error import error
        raise error(409, "empresa_requerida", detail="Elige esa empresa para consultar sus datos", motivo="superadmin")
    return empresa_valida(current_user.organization_id)


# ── Esquemas de entrada ──────────────────────────────────────────────────────

class ConsultaIn(BaseModel):
    consulta: MetricQuery
    preferencia: Literal["auto", "postgres", "duckdb"] = "auto"
    frescura_max_min: Optional[int] = Field(None, ge=0, le=100000)
    pregunta: Optional[str] = Field(None, max_length=4000)
    #: 30-11-2026 (F5b): `panel` = una tesela de DashKit (`useCifraDelCatalogo`); canal propio en la auditoría.
    canal: Literal["api", "panel"] = "api"


class ConsultaSqlIn(BaseModel):
    sql: str = Field(min_length=1, max_length=20000)
    pregunta: Optional[str] = Field(None, max_length=4000)
    preferencia: Literal["auto", "postgres", "duckdb"] = "auto"
    frescura_max_min: Optional[int] = Field(None, ge=0, le=100000)


class MetricaIn(BaseModel):
    clave: Optional[str] = Field(None, max_length=80)
    tipo: Optional[Literal["declarativa", "calculada"]] = None
    etiqueta_i18n: Optional[dict[str, str]] = None
    descripcion_i18n: Optional[dict[str, str]] = None
    categoria: Optional[str] = Field(None, max_length=60)
    expresion: Optional[str] = Field(None, max_length=4000)
    entidad_base: Optional[str] = Field(None, max_length=60)
    dimensiones: Optional[list[TextoNombre]] = None
    filtros_defecto: Optional[dict[str, Any]] = None
    grano: Optional[str] = Field(None, max_length=20)
    grafico_defecto: Optional[str] = Field(None, max_length=30)
    handler: Optional[str] = Field(None, max_length=80)
    propietario_id: Optional[str] = Field(None, max_length=36)


class EntidadIn(BaseModel):
    etiqueta_i18n: Optional[dict[str, str]] = None
    descripcion_i18n: Optional[dict[str, str]] = None
    activa: Optional[bool] = None


class ColumnaIn(BaseModel):
    etiqueta_i18n: Optional[dict[str, str]] = None
    descripcion_i18n: Optional[dict[str, str]] = None
    value_map: Optional[dict[str, Any]] = None
    unidad: Optional[str] = Field(None, max_length=30)
    sinonimos: Optional[list[TextoNombre]] = None
    sensibilidad: Optional[Literal["publica", "interna", "personal", "salarial"]] = None
    capacidad_requerida: Optional[str] = Field(None, max_length=80)
    visible: Optional[bool] = None


class TerminoIn(BaseModel):
    termino: Optional[str] = Field(None, max_length=200)
    definicion_i18n: Optional[dict[str, str]] = None
    alias: Optional[list[TextoCodigo]] = None
    entidad: Optional[str] = Field(None, max_length=60)
    metrica_clave: Optional[str] = Field(None, max_length=80)


class RelacionIn(BaseModel):
    origen: str = Field(max_length=60)
    columna_origen: str = Field(max_length=80)
    destino: str = Field(max_length=60)
    columna_destino: str = Field(max_length=80)
    admite_nulos: bool = True


class ActivaIn(BaseModel):
    activa: bool


class CargaIn(BaseModel):
    completa: bool = False


def _solo_enviados(modelo: BaseModel) -> dict:
    return modelo.model_dump(exclude_unset=True)


# ── Métricas ─────────────────────────────────────────────────────────────────

@router.get("/metricas", summary="Catálogo de métricas (certificadas; todas con `analitica.catalogo`)")
def listar_metricas(request: Request, estado: Optional[str] = Query(None, pattern="^(borrador|certificada|retirada)$"),
                    categoria: Optional[str] = Query(None, max_length=60), org: str = Depends(_org),
                    db: Session = Depends(get_db),
                    current_user: User = Depends(requiere_capacidad("analitica.metricas"))):
    return APIResponse.ok(data=gobierno.listar(db, org, capacidades(db, current_user), _idioma(request), estado,
                                               categoria))


@router.get("/metricas/{clave}", summary="Ficha de una métrica")
def ficha_metrica(clave: str, request: Request, org: str = Depends(_org), db: Session = Depends(get_db),
                  current_user: User = Depends(requiere_capacidad("analitica.metricas"))):
    caps = capacidades(db, current_user)
    m = gobierno.cargar_metrica(db, org, clave)
    if m.estado != "certificada" and "analitica.catalogo" not in caps:
        from app.core.codigos_de_error import error
        raise error(404, "analitica_metrica_no_encontrada", clave=clave)
    datos = gobierno.serializar(m, _idioma(request), detalle="analitica.catalogo" in caps)
    return APIResponse.ok(data=gobierno.con_etiquetas_de_dimension(db, org, _idioma(request), [datos])[0])


@router.post("/metricas/{clave}/consultar", summary="Ejecución gobernada de una métrica (enrutada, auditada, con recibo)")
def consultar_metrica(clave: str, datos: ConsultaIn, request: Request, org: str = Depends(_org),
                      db: Session = Depends(get_db),
                      current_user: User = Depends(requiere_capacidad("analitica.metricas"))):
    consulta = datos.consulta.model_copy(update={"metric": clave})
    return APIResponse.ok(data=servicio.consultar_metrica(
        db, current_user, clave, consulta, org_id=org, canal=datos.canal, preferencia=datos.preferencia,
        frescura_max_min=datos.frescura_max_min, pregunta=datos.pregunta, idioma=_idioma(request)))


@router.post("/metricas", summary="Crear una métrica en borrador")
def crear_metrica(datos: MetricaIn, org: str = Depends(_org), db: Session = Depends(get_db),
                  current_user: User = Depends(requiere_capacidad("analitica.catalogo"))):
    resultado = gobierno.crear(db, current_user, org, _solo_enviados(datos))
    return APIResponse.ok(data=resultado)


@router.put("/metricas/{clave}", summary="Editar una métrica (si cambia su definición, vuelve a borrador)")
def editar_metrica(clave: str, datos: MetricaIn, org: str = Depends(_org), db: Session = Depends(get_db),
                   current_user: User = Depends(requiere_capacidad("analitica.catalogo"))):
    resultado = gobierno.editar(db, current_user, org, clave, _solo_enviados(datos))
    return APIResponse.ok(data=resultado)


@router.post("/metricas/{clave}/ensayar", summary="Ensayo sin leer datos (necesario para certificar)")
def ensayar_metrica(clave: str, org: str = Depends(_org), db: Session = Depends(get_db),
                    current_user: User = Depends(requiere_capacidad("analitica.catalogo"))):
    resultado = gobierno.ensayar(db, current_user, org, clave, capacidades(db, current_user))
    return APIResponse.ok(data=resultado)


@router.post("/metricas/{clave}/certificar", summary="Certificar (D9: administración y nunca quien la creó)")
def certificar_metrica(clave: str, org: str = Depends(_org), db: Session = Depends(get_db),
                       current_user: User = Depends(requiere_capacidad("analitica.certificar"))):
    resultado = gobierno.certificar(db, current_user, org, clave, capacidades(db, current_user))
    return APIResponse.ok(data=resultado)


@router.post("/metricas/{clave}/retirar", summary="Retirar una métrica")
def retirar_metrica(clave: str, org: str = Depends(_org), db: Session = Depends(get_db),
                    current_user: User = Depends(requiere_capacidad("analitica.certificar"))):
    resultado = gobierno.retirar(db, current_user, org, clave, capacidades(db, current_user))
    return APIResponse.ok(data=resultado)


# ── SQL libre (D3) ───────────────────────────────────────────────────────────

@router.post("/consulta-sql", summary="SQL libre validado por la política (si la empresa lo permite)")
def consulta_sql(datos: ConsultaSqlIn, request: Request, org: str = Depends(_org), db: Session = Depends(get_db),
                 current_user: User = Depends(requiere_capacidad("analitica.preguntar"))):
    return APIResponse.ok(data=servicio.ejecutar_sql(
        db, current_user, datos.sql, org_id=org, canal="api", pregunta=datos.pregunta, preferencia=datos.preferencia,
        frescura_max_min=datos.frescura_max_min, idioma=_idioma(request)))


# ── Capa semántica ───────────────────────────────────────────────────────────

@router.get("/catalogo/entidades", summary="Entidades y columnas de la capa semántica de la empresa")
def listar_entidades(request: Request, org: str = Depends(_org), db: Session = Depends(get_db),
                     current_user: User = Depends(requiere_capacidad("analitica.catalogo"))):
    return APIResponse.ok(data=repositorio.listar_entidades(db, org, _idioma(request)))


@router.put("/catalogo/entidades/{clave}", summary="Renombrar, describir u ocultar una entidad")
def editar_entidad(clave: str, datos: EntidadIn, org: str = Depends(_org), db: Session = Depends(get_db),
                   current_user: User = Depends(requiere_capacidad("analitica.catalogo"))):
    resultado = repositorio.editar_entidad(db, current_user, org, clave, _solo_enviados(datos))
    return APIResponse.ok(data=resultado)


@router.put("/catalogo/entidades/{clave}/columnas/{columna}",
            summary="Etiqueta, sinónimos, value_map, sensibilidad y visibilidad de una columna")
def editar_columna(clave: str, columna: str, datos: ColumnaIn, org: str = Depends(_org),
                   db: Session = Depends(get_db),
                   current_user: User = Depends(requiere_capacidad("analitica.catalogo"))):
    resultado = repositorio.editar_columna(db, current_user, org, clave, columna, _solo_enviados(datos),
                                           capacidades(db, current_user))
    return APIResponse.ok(data=resultado)


@router.get("/catalogo/glosario", summary="Glosario de la empresa")
def listar_glosario(request: Request, org: str = Depends(_org), db: Session = Depends(get_db),
                    current_user: User = Depends(requiere_capacidad("analitica.catalogo"))):
    return APIResponse.ok(data=repositorio.listar_glosario(db, org, _idioma(request)))


@router.post("/catalogo/glosario", summary="Añadir un término")
def crear_termino(datos: TerminoIn, org: str = Depends(_org), db: Session = Depends(get_db),
                  current_user: User = Depends(requiere_capacidad("analitica.catalogo"))):
    resultado = repositorio.guardar_termino(db, current_user, org, _solo_enviados(datos))
    return APIResponse.ok(data=resultado)


@router.put("/catalogo/glosario/{termino_id}", summary="Editar un término")
def editar_termino(termino_id: str, datos: TerminoIn, org: str = Depends(_org), db: Session = Depends(get_db),
                   current_user: User = Depends(requiere_capacidad("analitica.catalogo"))):
    resultado = repositorio.guardar_termino(db, current_user, org, _solo_enviados(datos), termino_id)
    return APIResponse.ok(data=resultado)


@router.delete("/catalogo/glosario/{termino_id}", summary="Borrar un término")
def borrar_termino(termino_id: str, org: str = Depends(_org), db: Session = Depends(get_db),
                   current_user: User = Depends(requiere_capacidad("analitica.catalogo"))):
    repositorio.borrar_termino(db, current_user, org, termino_id)
    return APIResponse.ok(data={"id": termino_id})


@router.get("/catalogo/relaciones", summary="Relaciones n:1 entre entidades")
def listar_relaciones(org: str = Depends(_org), db: Session = Depends(get_db),
                      current_user: User = Depends(requiere_capacidad("analitica.catalogo"))):
    return APIResponse.ok(data=repositorio.listar_relaciones(db, org))


@router.post("/catalogo/relaciones", summary="Declarar una relación manual")
def crear_relacion(datos: RelacionIn, org: str = Depends(_org), db: Session = Depends(get_db),
                   current_user: User = Depends(requiere_capacidad("analitica.catalogo"))):
    resultado = repositorio.crear_relacion(db, current_user, org, datos.model_dump())
    return APIResponse.ok(data=resultado)


@router.put("/catalogo/relaciones/{relacion_id}", summary="Activar o desactivar una relación")
def activar_relacion(relacion_id: str, datos: ActivaIn, org: str = Depends(_org), db: Session = Depends(get_db),
                     current_user: User = Depends(requiere_capacidad("analitica.catalogo"))):
    resultado = repositorio.activar_relacion(db, current_user, org, relacion_id, datos.activa)
    return APIResponse.ok(data=resultado)


# ── Recibos ──────────────────────────────────────────────────────────────────

@router.get("/recibos/clave-publica", summary="Clave pública Ed25519 de los recibos (y las anteriores aceptadas)")
def clave_publica(current_user: User = Depends(requiere_capacidad("analitica.metricas"))):
    from app.services.analitica.salida import recibos
    return APIResponse.ok(data=recibos.clave_publica() or {"kid": None, "algoritmo": "Ed25519", "clave": None,
                                                           "anteriores": []})


@router.get("/recibos/{recibo_id}", summary="Un recibo (propio, o de la empresa con `analitica.auditar`)")
def ver_recibo(recibo_id: str, org: str = Depends(_org), db: Session = Depends(get_db),
               current_user: User = Depends(requiere_capacidad("analitica.metricas"))):
    return APIResponse.ok(data=servicio.recibo(db, current_user, recibo_id, org_id=org))


@router.post("/recibos/{recibo_id}/verificar", summary="Verificar la firma de un recibo")
def verificar_recibo(recibo_id: str, org: str = Depends(_org), db: Session = Depends(get_db),
                     current_user: User = Depends(requiere_capacidad("analitica.metricas"))):
    return APIResponse.ok(data=servicio.recibo(db, current_user, recibo_id, verificar=True, org_id=org))


# ── Auditoría y almacén ──────────────────────────────────────────────────────

@router.get("/auditoria", summary="Preguntas y consultas de la empresa (con rechazos y motor)")
def ver_auditoria(usuario_id: Optional[str] = Query(None, max_length=36),
                  estado: Optional[str] = Query(None, pattern="^(ok|vacio|aclarar|error|rechazada)$"),
                  metrica: Optional[str] = Query(None, max_length=80), page: int = Query(1, ge=1),
                  page_size: int = Query(50, ge=1, le=MAX_TAMANO_DE_PAGINA), org: str = Depends(_org),
                  db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("analitica.auditar"))):
    return APIResponse.ok(data=auditoria.listar(db, org, usuario_id=usuario_id, estado=estado, metrica=metrica,
                                                page=page, page_size=page_size))


@router.get("/almacen/estado", summary="Frescura del almacén DuckDB de la empresa, por entidad")
def estado_almacen(org: str = Depends(_org), db: Session = Depends(get_db),
                   current_user: User = Depends(requiere_capacidad("analitica.catalogo"))):
    return APIResponse.ok(data=servicio.estado_almacen(db, current_user, org_id=org))


@router.post("/almacen/cargar", summary="Cargar el almacén de la empresa (en segundo plano)")
def cargar_almacen(datos: CargaIn, org: str = Depends(_org), db: Session = Depends(get_db),
                   current_user: User = Depends(requiere_capacidad("analitica.catalogo"))):
    return APIResponse.ok(data=servicio.cargar_almacen(db, current_user, completa=datos.completa, org_id=org))


# ── F2: pregunta en lenguaje natural (docs/MOTOR_ANALITICO.md §11) ───────────

class PreguntaIn(BaseModel):
    pregunta: str = Field(min_length=1, max_length=4000)
    conversacion_id: Optional[str] = Field(None, max_length=36)
    #: Opciones elegidas tras una aclaración (se pegan a la pregunta y se vuelve a planificar).
    aclaraciones: list[TextoLargo] = Field(default_factory=list, max_length=6)
    #: 29-11-2026: «contesta igual» — no pedir aclaración; responder con la interpretación más probable.
    sin_aclarar: bool = False
    canal: Literal["pantalla", "api"] = "pantalla"
    preferencia: Literal["auto", "postgres", "duckdb"] = "auto"
    frescura_max_min: Optional[int] = Field(None, ge=0, le=100000)


class ConversacionIn(BaseModel):
    titulo: str = Field("", max_length=200)
    canal: Literal["pantalla", "api"] = "pantalla"


class ValoracionIn(BaseModel):
    valor: Literal[1, -1]
    comentario: Optional[str] = Field(None, max_length=2000)


class EjemploIn(BaseModel):
    tipo: Literal["validada", "correccion", "certificada"] = "validada"
    plan: Optional[MetricQuery] = None
    sql: Optional[str] = Field(None, max_length=20000)


class EjemploActivaIn(BaseModel):
    activa: bool


class PeriodoIn(BaseModel):
    start: Optional[str] = Field(None, max_length=60)
    end: Optional[str] = Field(None, max_length=60)


class ExplicarIn(BaseModel):
    periodo_a: PeriodoIn
    periodo_b: PeriodoIn
    dimension: Optional[str] = Field(None, max_length=200)
    preferencia: Literal["auto", "postgres", "duckdb"] = "auto"


def _idioma_de_respuesta(request: Request, db: Session, usuario) -> str:
    """El idioma de la interfaz (`X-Idioma`/`Accept-Language`) o, si no es es/en/zh, el del perfil."""
    from app.services.analitica.pregunta.flujo import resolver_idioma
    cabecera = request.headers.get("x-idioma") or request.headers.get("accept-language")
    return resolver_idioma(db, usuario, cabecera)


def _evento_sse(datos: dict) -> str:
    import json
    return f"data: {json.dumps(datos, ensure_ascii=False, default=str)}\n\n"


def _flujo_sse(user_id: str, org: str, datos: PreguntaIn, idioma: str):
    """El flujo con su propia sesión: la de la petición se cierra antes de emitir.

    Se recarga a la persona, se publica su contexto de tenant y se trabaja en la empresa de
    la petición (`con_empresa`): el filtro de `TenantSession` actúa igual que en `/preguntar`.
    """
    from app.db.contexto_de_tenant import con_empresa
    from app.db.session import SessionLocal, publicar_contexto_de_tenant, sin_filtro_de_tenant
    from app.services.user_service import get_user_by_id
    db = SessionLocal()
    try:
        with sin_filtro_de_tenant(db):
            usuario = get_user_by_id(db, user_id)
        if usuario is None:
            yield _evento_sse({"tipo": "error", "estado_http": 401, "codigo": "sesion_invalida", "params": {}})
            return
        publicar_contexto_de_tenant(db, usuario)
        with con_empresa(db, org):
            for ev in servicio.preguntar_eventos(
                    db, usuario, datos.pregunta, org_id=org, conversacion_id=datos.conversacion_id,
                    aclaraciones=datos.aclaraciones, canal=datos.canal, idioma=idioma,
                    preferencia=datos.preferencia, frescura_max_min=datos.frescura_max_min,
                    sin_aclarar=datos.sin_aclarar):
                yield _evento_sse(ev)
    finally:
        db.close()


@router.post("/preguntar", summary="Pregunta en lenguaje natural (respuesta completa o aclaración)")
def preguntar(datos: PreguntaIn, request: Request, org: str = Depends(_org), db: Session = Depends(get_db),
              current_user: User = Depends(requiere_capacidad("analitica.preguntar"))):
    return APIResponse.ok(data=servicio.preguntar(
        db, current_user, datos.pregunta, org_id=org, conversacion_id=datos.conversacion_id,
        aclaraciones=datos.aclaraciones, canal=datos.canal, idioma=_idioma_de_respuesta(request, db, current_user),
        preferencia=datos.preferencia, frescura_max_min=datos.frescura_max_min, sin_aclarar=datos.sin_aclarar))


@router.post("/preguntar/stream", summary="Pregunta en lenguaje natural con las fases en streaming (SSE)")
def preguntar_stream(datos: PreguntaIn, request: Request, org: str = Depends(_org), db: Session = Depends(get_db),
                     current_user: User = Depends(requiere_capacidad("analitica.preguntar"))):
    """Eventos `data: {json}`: `{"tipo": "fase", "fase": "entendiendo|consultando|verificando|dibujando|
    redactando"}` y uno final `aclaracion`, `respuesta` o `error` (con `codigo`, `params` y `estado_http`)."""
    from fastapi.responses import StreamingResponse
    idioma = _idioma_de_respuesta(request, db, current_user)
    return StreamingResponse(_flujo_sse(current_user.id, org, datos, idioma), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.get("/conversaciones", summary="Mis conversaciones con el motor analítico")
def listar_conversaciones(page: int = Query(1, ge=1), page_size: int = Query(30, ge=1, le=MAX_TAMANO_DE_PAGINA),
                          org: str = Depends(_org), db: Session = Depends(get_db),
                          current_user: User = Depends(requiere_capacidad("analitica.preguntar"))):
    return APIResponse.ok(data=servicio.conversaciones(db, current_user, org_id=org, page=page, page_size=page_size))


@router.post("/conversaciones", summary="Abrir una conversación")
def crear_conversacion(datos: ConversacionIn, request: Request, org: str = Depends(_org),
                       db: Session = Depends(get_db),
                       current_user: User = Depends(requiere_capacidad("analitica.preguntar"))):
    return APIResponse.ok(data=servicio.crear_conversacion(
        db, current_user, titulo=datos.titulo, canal=datos.canal,
        idioma=_idioma_de_respuesta(request, db, current_user), org_id=org))


@router.get("/conversaciones/{conversacion_id}", summary="Una conversación con sus turnos (propia)")
def ver_conversacion(conversacion_id: str, org: str = Depends(_org), db: Session = Depends(get_db),
                     current_user: User = Depends(requiere_capacidad("analitica.preguntar"))):
    return APIResponse.ok(data=servicio.conversacion(db, current_user, conversacion_id, org_id=org))


@router.delete("/conversaciones/{conversacion_id}", summary="Borrar una conversación propia (respeta el bloqueo legal)")
def borrar_conversacion(conversacion_id: str, org: str = Depends(_org), db: Session = Depends(get_db),
                        current_user: User = Depends(requiere_capacidad("analitica.preguntar"))):
    servicio.borrar_conversacion(db, current_user, conversacion_id, org_id=org)
    return APIResponse.ok(data={"id": conversacion_id, "borrada": True})


@router.get("/preguntas", summary="Historial de mis preguntas (todas las conversaciones)")
def historial(page: int = Query(1, ge=1), page_size: int = Query(30, ge=1, le=MAX_TAMANO_DE_PAGINA),
              org: str = Depends(_org), db: Session = Depends(get_db),
              current_user: User = Depends(requiere_capacidad("analitica.preguntar"))):
    return APIResponse.ok(data=servicio.historial(db, current_user, org_id=org, page=page, page_size=page_size))


@router.post("/preguntas/{pregunta_id}/valorar", summary="Valorar una respuesta (+1 o -1 y comentario)")
def valorar(pregunta_id: str, datos: ValoracionIn, org: str = Depends(_org), db: Session = Depends(get_db),
            current_user: User = Depends(requiere_capacidad("analitica.preguntar"))):
    return APIResponse.ok(data=servicio.valorar(db, current_user, pregunta_id, datos.valor, datos.comentario,
                                                org_id=org))


@router.post("/preguntas/{pregunta_id}/ejemplo", summary="Guardar la pregunta como ejemplo validado o su corrección")
def guardar_ejemplo(pregunta_id: str, datos: EjemploIn, org: str = Depends(_org), db: Session = Depends(get_db),
                    current_user: User = Depends(requiere_capacidad("analitica.catalogo"))):
    return APIResponse.ok(data=servicio.guardar_ejemplo(
        db, current_user, pregunta_id, tipo=datos.tipo, plan=datos.plan.model_dump() if datos.plan else None,
        sql=datos.sql, org_id=org))


@router.get("/preguntas/ejemplos", summary="Banco de ejemplos validados de la empresa (filtros y paginación)")
def listar_ejemplos(activa: Optional[bool] = Query(None),
                    tipo: Optional[str] = Query(None, pattern="^(validada|correccion|certificada)$"),
                    origen: Optional[str] = Query(None, pattern="^(motor|ask_data)$"),
                    texto: Optional[str] = Query(None, max_length=200),
                    page: int = Query(1, ge=1), page_size: int = Query(30, ge=1, le=MAX_TAMANO_DE_PAGINA),
                    org: str = Depends(_org), db: Session = Depends(get_db),
                    current_user: User = Depends(requiere_capacidad("analitica.catalogo"))):
    return APIResponse.ok(data=servicio.listar_ejemplos(db, current_user, activa=activa, tipo=tipo, origen=origen,
                                                        texto=texto, page=page, page_size=page_size, org_id=org))


@router.put("/preguntas/ejemplos/{ejemplo_id}", summary="Retirar (desactivar) o volver a activar un ejemplo")
def activar_ejemplo(ejemplo_id: str, datos: EjemploActivaIn, org: str = Depends(_org), db: Session = Depends(get_db),
                    current_user: User = Depends(requiere_capacidad("analitica.catalogo"))):
    return APIResponse.ok(data=servicio.activar_ejemplo(db, current_user, ejemplo_id, datos.activa, org_id=org))


@router.post("/metricas/{clave}/explicar", summary="Por qué ha cambiado una métrica entre dos periodos")
def explicar_metrica(clave: str, datos: ExplicarIn, request: Request, org: str = Depends(_org),
                     db: Session = Depends(get_db),
                     current_user: User = Depends(requiere_capacidad("analitica.metricas"))):
    return APIResponse.ok(data=servicio.explicar_cambio(
        db, current_user, clave, datos.periodo_a.model_dump(), datos.periodo_b.model_dump(),
        dimension=datos.dimension, org_id=org, canal="api", idioma=_idioma(request), preferencia=datos.preferencia))


# ── F4: proyección y anomalías de una métrica (cálculo único del motor; §13.4) ──

class ProyectarIn(BaseModel):
    consulta: Optional[MetricQuery] = None
    horizonte: int = Field(6, ge=1, le=36)
    metodo: Literal["holt", "tendencia", "media_movil", "arima", "prophet"] = "holt"


class AnomaliasIn(BaseModel):
    consulta: Optional[MetricQuery] = None
    metodo: Literal["auto", "zscore", "isolation_forest"] = "auto"
    umbral: float = Field(2.5, ge=1.0, le=6.0)


def _consulta_de_serie(clave: str, consulta: Optional[MetricQuery]) -> MetricQuery:
    return (consulta or MetricQuery(metric=clave)).model_copy(update={"metric": clave})


@router.post("/metricas/{clave}/proyectar", summary="Previsión de la serie de una métrica (auditada, con recibo)")
def proyectar_metrica(clave: str, datos: ProyectarIn, request: Request, org: str = Depends(_org),
                      db: Session = Depends(get_db),
                      current_user: User = Depends(requiere_capacidad("analitica.metricas"))):
    return APIResponse.ok(data=servicio.proyectar(db, current_user, clave, _consulta_de_serie(clave, datos.consulta),
                                                  horizonte=datos.horizonte, metodo=datos.metodo, org_id=org,
                                                  canal="api", idioma=_idioma(request)))


@router.post("/metricas/{clave}/anomalias", summary="Anomalías de la serie de una métrica (auditada, con recibo)")
def anomalias_metrica(clave: str, datos: AnomaliasIn, request: Request, org: str = Depends(_org),
                      db: Session = Depends(get_db),
                      current_user: User = Depends(requiere_capacidad("analitica.metricas"))):
    return APIResponse.ok(data=servicio.anomalias(db, current_user, clave, _consulta_de_serie(clave, datos.consulta),
                                                  metodo=datos.metodo, umbral=datos.umbral, org_id=org, canal="api",
                                                  idioma=_idioma(request)))


# ── F5: exportador único (CSV, XLSX o PDF) de una consulta gobernada (§14.3) ──

@router.post("/metricas/{clave}/exportar", summary="Exportar una métrica (CSV, XLSX o PDF; auditada, con recibo)")
def exportar_metrica(clave: str, datos: ConsultaIn, request: Request,
                     formato: Literal["csv", "xlsx", "pdf"] = Query("csv"), org: str = Depends(_org),
                     db: Session = Depends(get_db),
                     current_user: User = Depends(requiere_capacidad("analitica.metricas"))):
    """La misma ejecución que `/consultar` (alcance, capacidad de la métrica, auditoría y recibo) servida
    como fichero por el exportador único. Exige además `exportar.usar` y deja `exportar.analitica`."""
    from app.api.descargas import respuesta_de_descarga
    from app.core.codigos_de_error import error
    from app.services.analitica.salida.exportar import auditar_exportacion, exportar
    if not getattr(current_user, "is_superadmin", False) and "exportar.usar" not in capacidades(db, current_user):
        raise error(403, "capacidad_requerida", capacidad="exportar.usar")
    consulta = datos.consulta.model_copy(update={"metric": clave})
    r = servicio.consultar_metrica(db, current_user, clave, consulta, org_id=org, canal="api",
                                   preferencia=datos.preferencia, frescura_max_min=datos.frescura_max_min,
                                   pregunta=datos.pregunta or f"exportar {clave} ({formato})", idioma=_idioma(request))
    # §18.7: `r` ya viene por la capa legible: cabecera de negocio (idioma y unidad), filas sin ids.
    from app.services.analitica.salida.legible import cabecera
    columnas, filas = cabecera(r, _idioma(request)), list(r.get("filas") or [])
    recibo = (r.get("recibo") or {}).get("id")
    titulo = (r.get("etiquetas") or {}).get(clave) or clave   # el nombre de negocio de la métrica
    # Sin ids a la vista (30-11-2026): el fichero se llama como la métrica para el negocio, no por su clave.
    from app.services.etiquetas_legibles import nombre_de_fichero
    descarga = exportar(formato, nombre=nombre_de_fichero(titulo), cabecera=columnas, filas=filas, titulo=titulo,
                        cabeceras={"X-Recibo": recibo} if recibo else None)
    auditar_exportacion(db, current_user, "analitica", formato, len(filas), objeto=clave,
                        extra={"recibo": recibo, "pregunta_id": r.get("pregunta_id")}, confirmar=True)
    return respuesta_de_descarga(descarga)
