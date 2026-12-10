"""Motor de formularios: constructor, versiones, biblioteca, bancos, norma y traducción (Auditorías F1).

Docs: docs/AUDITORIAS.md §10. La lógica está en `app/services/formularios/`. Capacidades:
`auditorias.ver` (leer plantillas, versiones, bancos, diferencias, exportar y evaluar la vista
previa) y `auditorias.plantillas` (crear, editar, publicar, versionar, duplicar, importar,
generar desde norma, traducir y bancos). Todo por empresa: una fila de otra empresa da 404.
"""
from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.deps import get_db, requiere_capacidad
from app.core.responses import APIResponse
from app.models.user import User
from app.services.formularios import bancos, desde_norma, plantillas, traduccion
from app.core.topes_de_texto import TextoCodigo

router = APIRouter()


def _ok(data):
    return APIResponse.ok(data=data)


# ── Esquemas ─────────────────────────────────────────────────────────────────

class PlantillaIn(BaseModel):
    clave: str = Field(min_length=1, max_length=80)
    nombres: dict[str, str]
    descripciones: Optional[dict[str, str]] = None
    uso: Optional[str] = Field(None, max_length=30)
    familia: Optional[str] = Field(None, max_length=30)
    idiomas: Optional[list[TextoCodigo]] = Field(None, max_length=10)
    contenido: Optional[dict[str, Any]] = None


class PlantillaCambioIn(BaseModel):
    nombres: Optional[dict[str, str]] = None
    descripciones: Optional[dict[str, str]] = None
    uso: Optional[str] = Field(None, max_length=30)
    familia: Optional[str] = Field(None, max_length=30)


class DuplicarIn(BaseModel):
    clave: str = Field(min_length=1, max_length=80)
    nombres: Optional[dict[str, str]] = None
    version_id: Optional[str] = Field(None, max_length=36)


class NuevaVersionIn(BaseModel):
    desde_id: Optional[str] = Field(None, max_length=36)


class VersionIn(BaseModel):
    secciones: list[dict[str, Any]] = Field(default_factory=list, max_length=100)
    idiomas: Optional[list[TextoCodigo]] = Field(None, max_length=10)
    notas_cambio: Optional[str] = Field(None, max_length=2000)


class PublicarIn(BaseModel):
    notas_cambio: Optional[str] = Field(None, max_length=2000)


class TraducirIn(BaseModel):
    idiomas: Optional[list[TextoCodigo]] = Field(None, max_length=10)
    usar_servicio: bool = False
    sobrescribir: bool = False


class EvaluarIn(BaseModel):
    respuestas: dict[str, Any] = Field(default_factory=dict)
    opciones: Optional[dict[str, Any]] = None


class ImportarIn(BaseModel):
    datos: dict[str, Any]
    clave: Optional[str] = Field(None, max_length=80)


class DesdeNormaIn(BaseModel):
    norma: str = Field(min_length=1, max_length=60)
    clave: str = Field(min_length=1, max_length=80)
    nombres: Optional[dict[str, str]] = None
    familia: Optional[str] = Field(None, max_length=30)
    programa_id: Optional[str] = Field(None, max_length=36)
    tipo: Optional[str] = Field(None, max_length=20)
    evidencia: Optional[str] = Field(None, max_length=15)


class BancoIn(BaseModel):
    clave: str = Field(min_length=1, max_length=80)
    nombres: dict[str, str]
    descripciones: Optional[dict[str, str]] = None
    preguntas: list[dict[str, Any]] = Field(default_factory=list, max_length=1000)


class BancoCambioIn(BaseModel):
    nombres: Optional[dict[str, str]] = None
    descripciones: Optional[dict[str, str]] = None
    activo: Optional[bool] = None
    preguntas: Optional[list[dict[str, Any]]] = Field(None, max_length=1000)


def _d(m: BaseModel) -> dict:
    return m.model_dump(exclude_unset=True)


# ── Catálogo y biblioteca ────────────────────────────────────────────────────

@router.get("/catalogo", summary="Tipos de pregunta, evidencias, usos, familias, clasificaciones y niveles LPA")
def ver_catalogo(db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("auditorias.ver"))):
    return _ok(plantillas.catalogo(db, current_user))


@router.get("/plantillas", summary="Biblioteca: plantillas de la empresa y sembradas")
def listar_plantillas(uso: Optional[str] = Query(None, max_length=30), estado: Optional[str] = Query(None, max_length=15),
                      origen: Optional[str] = Query(None, max_length=15), q: Optional[str] = Query(None, max_length=200),
                      db: Session = Depends(get_db),
                      current_user: User = Depends(requiere_capacidad("auditorias.ver"))):
    return _ok(plantillas.listar(db, current_user, uso=uso, estado=estado, origen=origen, q=q))


@router.post("/plantillas", summary="Crear una plantilla (borrador, versión 1)", status_code=201)
def crear_plantilla(payload: PlantillaIn, db: Session = Depends(get_db),
                    current_user: User = Depends(requiere_capacidad("auditorias.plantillas"))):
    return _ok(plantillas.crear(db, current_user, _d(payload)))


@router.get("/plantillas/{plantilla_id}", summary="Plantilla con sus versiones")
def ver_plantilla(plantilla_id: str, db: Session = Depends(get_db),
                  current_user: User = Depends(requiere_capacidad("auditorias.ver"))):
    return _ok(plantillas.detalle(db, current_user, plantilla_id))


@router.patch("/plantillas/{plantilla_id}", summary="Cambiar nombres, descripciones, uso o familia")
def editar_plantilla(plantilla_id: str, payload: PlantillaCambioIn, db: Session = Depends(get_db),
                     current_user: User = Depends(requiere_capacidad("auditorias.plantillas"))):
    return _ok(plantillas.editar(db, current_user, plantilla_id, _d(payload)))


@router.delete("/plantillas/{plantilla_id}", summary="Borrar una plantilla que nunca se publicó")
def borrar_plantilla(plantilla_id: str, db: Session = Depends(get_db),
                     current_user: User = Depends(requiere_capacidad("auditorias.plantillas"))):
    plantillas.borrar(db, current_user, plantilla_id)
    return _ok({"borrada": True})


@router.post("/plantillas/{plantilla_id}/retirar", summary="Retirar (deja de ofrecerse; sus versiones se conservan)")
def retirar_plantilla(plantilla_id: str, db: Session = Depends(get_db),
                      current_user: User = Depends(requiere_capacidad("auditorias.plantillas"))):
    return _ok(plantillas.retirar(db, current_user, plantilla_id, True))


@router.post("/plantillas/{plantilla_id}/reactivar", summary="Volver a ofrecer una plantilla retirada")
def reactivar_plantilla(plantilla_id: str, db: Session = Depends(get_db),
                        current_user: User = Depends(requiere_capacidad("auditorias.plantillas"))):
    return _ok(plantillas.retirar(db, current_user, plantilla_id, False))


@router.post("/plantillas/{plantilla_id}/duplicar", summary="Duplicar en una plantilla nueva (borrador)",
             status_code=201)
def duplicar_plantilla(plantilla_id: str, payload: DuplicarIn, db: Session = Depends(get_db),
                       current_user: User = Depends(requiere_capacidad("auditorias.plantillas"))):
    return _ok(plantillas.duplicar(db, current_user, plantilla_id, _d(payload)))


@router.post("/plantillas/{plantilla_id}/versiones", summary="Nueva versión (borrador) desde la publicada",
             status_code=201)
def nueva_version(plantilla_id: str, payload: NuevaVersionIn, db: Session = Depends(get_db),
                  current_user: User = Depends(requiere_capacidad("auditorias.plantillas"))):
    return _ok(plantillas.nueva_version(db, current_user, plantilla_id, payload.desde_id))


@router.get("/plantillas/{plantilla_id}/exportar", summary="Exportar a JSON (la vigente o la versión pedida)")
def exportar_plantilla(plantilla_id: str, version_id: Optional[str] = Query(None, max_length=36),
                       db: Session = Depends(get_db),
                       current_user: User = Depends(requiere_capacidad("auditorias.ver"))):
    return _ok(plantillas.exportar(db, current_user, plantilla_id, version_id))


@router.post("/importar", summary="Importar una plantilla desde JSON (borrador)", status_code=201)
def importar_plantilla(payload: ImportarIn, db: Session = Depends(get_db),
                       current_user: User = Depends(requiere_capacidad("auditorias.plantillas"))):
    return _ok(plantillas.importar(db, current_user, payload.datos, payload.clave))


@router.get("/normas", summary="Normas del catálogo de Certificaciones para «generar desde norma»")
def ver_normas(db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("auditorias.ver"))):
    return _ok(desde_norma.normas(db, current_user))


@router.post("/desde-norma", summary="Generar un borrador desde los controles de una norma", status_code=201)
def generar_desde_norma(payload: DesdeNormaIn, db: Session = Depends(get_db),
                        current_user: User = Depends(requiere_capacidad("auditorias.plantillas"))):
    return _ok(desde_norma.generar(db, current_user, _d(payload)))


# ── Versiones ────────────────────────────────────────────────────────────────

@router.get("/versiones/{version_id}", summary="Versión con su contenido y su validación")
def ver_version(version_id: str, db: Session = Depends(get_db),
                current_user: User = Depends(requiere_capacidad("auditorias.ver"))):
    return _ok(plantillas.version(db, current_user, version_id))


@router.put("/versiones/{version_id}", summary="Guardar el contenido del borrador (constructor)")
def guardar_version(version_id: str, payload: VersionIn, db: Session = Depends(get_db),
                    current_user: User = Depends(requiere_capacidad("auditorias.plantillas"))):
    return _ok(plantillas.guardar_version(db, current_user, version_id, _d(payload)))


@router.delete("/versiones/{version_id}", summary="Descartar un borrador")
def descartar_version(version_id: str, db: Session = Depends(get_db),
                      current_user: User = Depends(requiere_capacidad("auditorias.plantillas"))):
    plantillas.descartar(db, current_user, version_id)
    return _ok({"borrada": True})


@router.post("/versiones/{version_id}/publicar", summary="Validar, congelar con huella y hacerla vigente")
def publicar_version(version_id: str, payload: PublicarIn, db: Session = Depends(get_db),
                     current_user: User = Depends(requiere_capacidad("auditorias.plantillas"))):
    return _ok(plantillas.publicar(db, current_user, version_id, payload.notas_cambio))


@router.post("/versiones/{version_id}/traducir", summary="Rellenar los textos que faltan en los idiomas de la versión")
def traducir_version(version_id: str, payload: TraducirIn, db: Session = Depends(get_db),
                     current_user: User = Depends(requiere_capacidad("auditorias.plantillas"))):
    return _ok(traduccion.traducir(db, current_user, version_id, destinos=payload.idiomas,
                                   usar_servicio=payload.usar_servicio, sobrescribir=payload.sobrescribir))


@router.post("/versiones/{version_id}/evaluar", summary="Evaluar respuestas de prueba (vista previa; no guarda nada)")
def evaluar_version(version_id: str, payload: EvaluarIn, db: Session = Depends(get_db),
                    current_user: User = Depends(requiere_capacidad("auditorias.ver"))):
    return _ok(plantillas.evaluar(db, current_user, version_id, payload.respuestas, payload.opciones))


@router.get("/diferencias", summary="Diferencias entre dos versiones de la misma plantilla")
def ver_diferencias(a: str = Query(..., max_length=36), b: str = Query(..., max_length=36),
                    db: Session = Depends(get_db),
                    current_user: User = Depends(requiere_capacidad("auditorias.ver"))):
    return _ok(plantillas.diferencias(db, current_user, a, b))


# ── Bancos de preguntas ──────────────────────────────────────────────────────

@router.get("/bancos", summary="Bancos de preguntas de la empresa")
def listar_bancos(db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("auditorias.ver"))):
    return _ok(bancos.listar(db, current_user))


@router.post("/bancos", summary="Crear un banco de preguntas", status_code=201)
def crear_banco(payload: BancoIn, db: Session = Depends(get_db),
                current_user: User = Depends(requiere_capacidad("auditorias.plantillas"))):
    return _ok(bancos.crear(db, current_user, _d(payload)))


@router.get("/bancos/{banco_id}", summary="Banco con sus preguntas y su validación")
def ver_banco(banco_id: str, db: Session = Depends(get_db),
              current_user: User = Depends(requiere_capacidad("auditorias.ver"))):
    return _ok(bancos.detalle(db, current_user, banco_id))


@router.put("/bancos/{banco_id}", summary="Guardar un banco (nombres, activo y preguntas)")
def guardar_banco(banco_id: str, payload: BancoCambioIn, db: Session = Depends(get_db),
                  current_user: User = Depends(requiere_capacidad("auditorias.plantillas"))):
    return _ok(bancos.guardar(db, current_user, banco_id, _d(payload)))


@router.delete("/bancos/{banco_id}", summary="Borrar un banco (los sembrados se desactivan)")
def borrar_banco(banco_id: str, db: Session = Depends(get_db),
                 current_user: User = Depends(requiere_capacidad("auditorias.plantillas"))):
    bancos.borrar(db, current_user, banco_id)
    return _ok({"borrado": True})
