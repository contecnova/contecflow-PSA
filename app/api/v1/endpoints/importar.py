"""Importar desde Excel (PENDIENTE 98, docs/IMPORTAR_DESDE_EXCEL.md).

Tres rutas por tipo, colgadas de la lista de cada ficha (mismo prefijo y mismo módulo GRC):

- `GET  …/import/template`: la plantilla .xlsx en el idioma de quien la pide.
- `POST …/import/preview`: vista previa fila a fila; no guarda nada.
- `POST …/import/confirm`: alta de las filas nuevas en una transacción (todas o ninguna).

Cada ruta exige lo mismo que dar de alta esa ficha a mano, ni más ni menos (PENDIENTE 99): clientes
`clientes.dirigir` (el alta, `create_client_record`, solo deja a admin y PM: con `clientes.gestionar` un jefe de
equipo o RRHH veía el botón y cada fila fallaba), personas `personas.administrar` (+ ABAC), proyectos
`proyectos.dirigir`, CMDB `cmdb.gestionar`, imputaciones solo la sesión (como `POST /imputations`: cada persona
imputa SUS horas) y gastos `gastos.trabajar` (como `POST /expenses`: cada persona presenta SUS gastos). Los
servicios de alta aplican además sus propias comprobaciones (rol, pertenencia al proyecto, cupos del plan, cierre de
periodo). El fichero solo vive en la memoria de la petición: no se guarda.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, File, UploadFile
from sqlalchemy.orm import Session

from app.api.descargas import respuesta_de_descarga
from app.core.abac_enforce import enforce_abac
from app.core.config import settings
from app.core.deps import get_current_user, get_db, requiere_capacidad
from app.core.responses import APIResponse
from app.core.uploads import UploadProfile, read_upload_within_limit_sync, safe_filename, validate_upload
from app.models.user import User
from app.services.importacion import tipos

router = APIRouter()


def _fichero(file: UploadFile) -> tuple[bytes, str]:
    """Los bytes (como mucho `IMPORTAR_MAX_MB`) y el nombre saneado; mismo control de tipo que las demás
    importaciones de datos."""
    contenido = read_upload_within_limit_sync(file, settings.IMPORTAR_MAX_MB * 1024 * 1024)
    nombre = safe_filename(file.filename)
    if contenido:
        validate_upload(nombre, file.content_type or "", contenido, UploadProfile.DATA_IMPORT)
    return contenido, nombre


def _vista_previa(db: Session, usuario: User, tipo: str, file: UploadFile):
    contenido, nombre = _fichero(file)
    return APIResponse.ok(data=tipos.vista_previa(db, usuario, tipo, contenido, nombre))


def _confirmar(db: Session, usuario: User, tipo: str, file: UploadFile):
    contenido, nombre = _fichero(file)
    return APIResponse.ok(data=tipos.confirmar(db, usuario, tipo, contenido, nombre))


# ── Clientes y contactos ─────────────────────────────────────────────────────

@router.get("/clients/import/template", summary="Plantilla Excel para importar clientes y contactos")
def plantilla_clientes(_: User = Depends(requiere_capacidad("clientes.dirigir"))):
    return respuesta_de_descarga(tipos.plantilla("clientes"))


@router.post("/clients/import/preview", summary="Vista previa de la importación de clientes (no guarda)")
def vista_previa_clientes(file: UploadFile = File(...), db: Session = Depends(get_db),
                          cu: User = Depends(requiere_capacidad("clientes.dirigir"))):
    return _vista_previa(db, cu, "clientes", file)


@router.post("/clients/import/confirm", summary="Importar clientes y contactos (todo o nada)")
def confirmar_clientes(file: UploadFile = File(...), db: Session = Depends(get_db),
                       cu: User = Depends(requiere_capacidad("clientes.dirigir"))):
    return _confirmar(db, cu, "clientes", file)


# ── Personas ─────────────────────────────────────────────────────────────────

@router.get("/users/import/template", summary="Plantilla Excel para importar personas")
def plantilla_personas(_: User = Depends(requiere_capacidad("personas.administrar"))):
    return respuesta_de_descarga(tipos.plantilla("personas"))


@router.post("/users/import/preview", summary="Vista previa de la importación de personas (no guarda)")
def vista_previa_personas(file: UploadFile = File(...), db: Session = Depends(get_db),
                          cu: User = Depends(requiere_capacidad("personas.administrar"))):
    enforce_abac(db, cu, "user", action="create")
    return _vista_previa(db, cu, "personas", file)


@router.post("/users/import/confirm", summary="Importar personas (todo o nada)")
def confirmar_personas(file: UploadFile = File(...), db: Session = Depends(get_db),
                       cu: User = Depends(requiere_capacidad("personas.administrar"))):
    enforce_abac(db, cu, "user", action="create")
    return _confirmar(db, cu, "personas", file)


# ── Proyectos y tareas ───────────────────────────────────────────────────────

@router.get("/projects/import/template", summary="Plantilla Excel para importar proyectos y tareas")
def plantilla_proyectos(_: User = Depends(requiere_capacidad("proyectos.dirigir"))):
    return respuesta_de_descarga(tipos.plantilla("proyectos"))


@router.post("/projects/import/preview", summary="Vista previa de la importación de proyectos (no guarda)")
def vista_previa_proyectos(file: UploadFile = File(...), db: Session = Depends(get_db),
                           cu: User = Depends(requiere_capacidad("proyectos.dirigir"))):
    return _vista_previa(db, cu, "proyectos", file)


@router.post("/projects/import/confirm", summary="Importar proyectos y tareas (todo o nada)")
def confirmar_proyectos(file: UploadFile = File(...), db: Session = Depends(get_db),
                        cu: User = Depends(requiere_capacidad("proyectos.dirigir"))):
    return _confirmar(db, cu, "proyectos", file)


# ── Activos de la CMDB ───────────────────────────────────────────────────────

@router.get("/sd/cmdb/import/template", summary="Plantilla Excel para importar activos de la CMDB")
def plantilla_cmdb(_: User = Depends(requiere_capacidad("cmdb.gestionar"))):
    return respuesta_de_descarga(tipos.plantilla("cmdb"))


@router.post("/sd/cmdb/import/preview", summary="Vista previa de la importación de activos de la CMDB (no guarda)")
def vista_previa_cmdb(file: UploadFile = File(...), db: Session = Depends(get_db),
                      cu: User = Depends(requiere_capacidad("cmdb.gestionar"))):
    return _vista_previa(db, cu, "cmdb", file)


@router.post("/sd/cmdb/import/confirm", summary="Importar activos de la CMDB (todo o nada)")
def confirmar_cmdb(file: UploadFile = File(...), db: Session = Depends(get_db),
                   cu: User = Depends(requiere_capacidad("cmdb.gestionar"))):
    return _confirmar(db, cu, "cmdb", file)


# ── Imputaciones de horas (PENDIENTE 99) ─────────────────────────────────────
# Como `POST /imputations`: solo la sesión, y cada fila es una imputación de quien importa (el servicio no deja
# imputar en nombre de otro). Exentas revisadas en tests/test_guardas_de_rol.py.

@router.get("/imputations/import/template", summary="Plantilla Excel para importar imputaciones de horas propias")
def plantilla_imputaciones(_: User = Depends(get_current_user)):
    return respuesta_de_descarga(tipos.plantilla("imputaciones"))


@router.post("/imputations/import/preview", summary="Vista previa de la importación de imputaciones (no guarda)")
def vista_previa_imputaciones(file: UploadFile = File(...), db: Session = Depends(get_db),
                              cu: User = Depends(get_current_user)):
    return _vista_previa(db, cu, "imputaciones", file)


@router.post("/imputations/import/confirm", summary="Importar imputaciones de horas propias (todo o nada)")
def confirmar_imputaciones(file: UploadFile = File(...), db: Session = Depends(get_db),
                           cu: User = Depends(get_current_user)):
    return _confirmar(db, cu, "imputaciones", file)


# ── Gastos (PENDIENTE 99) ────────────────────────────────────────────────────
# Como `POST /expenses` (`gastos.trabajar`): cada fila es un gasto de quien importa, en borrador.

@router.get("/expenses/import/template", summary="Plantilla Excel para importar gastos propios")
def plantilla_gastos(_: User = Depends(requiere_capacidad("gastos.trabajar"))):
    return respuesta_de_descarga(tipos.plantilla("gastos"))


@router.post("/expenses/import/preview", summary="Vista previa de la importación de gastos (no guarda)")
def vista_previa_gastos(file: UploadFile = File(...), db: Session = Depends(get_db),
                        cu: User = Depends(requiere_capacidad("gastos.trabajar"))):
    return _vista_previa(db, cu, "gastos", file)


@router.post("/expenses/import/confirm", summary="Importar gastos propios en borrador (todo o nada)")
def confirmar_gastos(file: UploadFile = File(...), db: Session = Depends(get_db),
                     cu: User = Depends(requiere_capacidad("gastos.trabajar"))):
    return _confirmar(db, cu, "gastos", file)
