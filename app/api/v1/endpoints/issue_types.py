"""
Contecflow v20 — thin router delegating to app.services.issue_type_service
  issue-types/{project_id}  — Tipos de issue CRUD + campos por tipo
  (rev. 173) las dependencias de tareas viven solo en /tasks/dependencies
  epic-dependencies         — Dependencias épicas con tipo Gantt
  fts/search                — Búsqueda full-text unificada
  fts/index                 — Indexar/actualizar entrada FTS
"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from typing import Optional, List
from pydantic import BaseModel

from app.db.session import get_db
from app.core.deps import get_current_user, requiere_capacidad
from app.models.user import User
from app.core.abac_enforce import enforce_abac
from app.core.responses import APIListResponse, APIResponse
import app.services.issue_type_service as _svc
from app.core.constantes import MAX_TAMANO_DE_PAGINA
from app.core.codigos_de_error import error_http, desde_valor
from app.core.topes_de_texto import TextoCodigo, TextoLargo, TextoNombre, largo_de_columna
from pydantic import Field

router = APIRouter()


def _404(msg: str):
    raise error_http(404, "no_encontrado", detail=f"{msg} no encontrado", que="tipo_de_incidencia")


# ════════════════════════════════════════════════════════════════
# Pydantic schemas
# ════════════════════════════════════════════════════════════════

class IssueTypeIn(BaseModel):
    name: str = Field(max_length=largo_de_columna("issue_types.name"))
    value: str = Field(max_length=largo_de_columna("issue_types.value"))
    icon: Optional[str] = Field(None, max_length=largo_de_columna("issue_types.icon"))
    color: str = Field("#7a8aaa", max_length=largo_de_columna("issue_types.color"))
    description: Optional[str] = Field(None, max_length=largo_de_columna("issue_types.description"))
    is_subtask: bool = False
    sort_order: int = 0
    field_keys: Optional[List[TextoNombre]] = []


class EpicDepIn(BaseModel):
    epic_id: str = Field(max_length=largo_de_columna("epic_dependency_meta.epic_id"))
    depends_on_id: str = Field(max_length=largo_de_columna("epic_dependency_meta.depends_on_id"))
    dep_type: TextoCodigo = "finish_to_start"
    lag_days: int = 0


class EpicDepPatch(BaseModel):
    dep_type: Optional[TextoCodigo] = None
    lag_days: Optional[int] = Field(None, ge=0, le=3650)


class FTSIndexIn(BaseModel):
    entity_type: str = Field(max_length=largo_de_columna("fts_index.entity_type"))
    entity_id: str = Field(max_length=largo_de_columna("fts_index.entity_id"))
    project_id: Optional[str] = Field(None, max_length=largo_de_columna("fts_index.project_id"))
    title: Optional[TextoLargo] = None
    body: Optional[TextoLargo] = None
    tags: Optional[TextoLargo] = None


# ════════════════════════════════════════════════════════════════
# 1. TIPOS DE ISSUE
# ════════════════════════════════════════════════════════════════

@router.get("/issue-types/{project_id}", response_model=APIListResponse[dict], summary="Tipos de issue del proyecto")
def list_issue_types(
    project_id: str,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=MAX_TAMANO_DE_PAGINA),
    db: Session = Depends(get_db),
    cu: User = Depends(get_current_user),
):
    items = _svc.list_issue_types(project_id, db)
    return APIListResponse.ok(items=items, page=page, page_size=page_size)


@router.post("/issue-types/{project_id}/init", summary="Inicializar tipos de issue estándar")
def init_issue_types(
    project_id: str,
    db: Session = Depends(get_db),
    cu: User = Depends(requiere_capacidad("proyectos.dirigir")),
):
    try:
        return APIResponse.ok(data=_svc.init_issue_types(project_id, db))
    except ValueError as e:
        msg = str(e)
        if msg.startswith("404:"):
            _404(msg[4:])
        raise desde_valor(400, e)


@router.post("/issue-types/{project_id}", summary="Crear tipo de issue")
def create_issue_type(
    project_id: str,
    p: IssueTypeIn,
    db: Session = Depends(get_db),
    cu: User = Depends(requiere_capacidad("proyectos.dirigir")),
):
    try:
        return APIResponse.ok(data=_svc.create_issue_type(project_id, p.model_dump(), db))
    except ValueError as e:
        msg = str(e)
        if msg.startswith("404:"):
            _404(msg[4:])
        raise desde_valor(400, e)


@router.patch("/issue-types/{project_id}/{type_id}", summary="Actualizar tipo de issue")
def update_issue_type(
    project_id: str, type_id: str,
    p: IssueTypeIn,
    db: Session = Depends(get_db),
    cu: User = Depends(requiere_capacidad("proyectos.dirigir")),
):
    try:
        return APIResponse.ok(data=_svc.update_issue_type(project_id, type_id, p.model_dump(), db))
    except ValueError as e:
        msg = str(e)
        if msg.startswith("404:"):
            _404(msg[4:])
        raise desde_valor(400, e)


@router.delete("/issue-types/{project_id}/{type_id}", summary="Eliminar tipo de issue")
def delete_issue_type(
    project_id: str, type_id: str,
    db: Session = Depends(get_db),
    cu: User = Depends(requiere_capacidad("proyectos.dirigir")),
):
    enforce_abac(db, cu, "issue_type", type_id, action="delete")
    try:
        return APIResponse.ok(data=_svc.delete_issue_type(project_id, type_id, db))
    except ValueError as e:
        msg = str(e)
        if msg.startswith("404:"):
            _404(msg[4:])
        raise desde_valor(400, e)


# ════════════════════════════════════════════════════════════════
# 2. DEPENDENCIAS DE TAREAS CON TIPO Y METADATOS
# ════════════════════════════════════════════════════════════════

# Rev. 173 (16-11-2026): aquí estaban GET/POST/PATCH/DELETE /task-dependencies,
# un segundo API de dependencias sobre la tabla `task_dependency_meta` que el
# Gantt y el CPM no leían. Sus filas se migraron a `task_dependencies` y su
# función la cubre /tasks/dependencies (con `link_type` para los vínculos
# informativos y PATCH para cambiar tipo, desfase y nota).


# ════════════════════════════════════════════════════════════════
# 3. DEPENDENCIAS DE ÉPICAS CON TIPO GANTT
# ════════════════════════════════════════════════════════════════

@router.get("/epic-dependencies/{project_id}", summary="Dependencias de épicas del proyecto")
def get_epic_dependencies(
    project_id: str,
    db: Session = Depends(get_db),
    cu: User = Depends(get_current_user),
):
    return APIListResponse.ok(items=_svc.get_epic_dependencies(project_id, db))


@router.post("/epic-dependencies", summary="Crear dependencia entre épicas con tipo")
def create_epic_dependency(
    p: EpicDepIn,
    db: Session = Depends(get_db),
    cu: User = Depends(requiere_capacidad("proyectos.dirigir")),
):
    try:
        return APIResponse.ok(data=_svc.create_epic_dependency(p.model_dump(), cu.id, db))
    except ValueError as e:
        msg = str(e)
        if msg.startswith("404:"):
            raise error_http(404, getattr(e, "codigo", "no_encontrado_generico"), detail=msg[4:],
                             **(getattr(e, "params", None) or {}))
        raise desde_valor(400, e)


@router.patch("/epic-dependencies/{dep_id}", summary="Cambiar el tipo o el desfase de una dependencia de épica")
def update_epic_dependency(
    dep_id: str,
    p: EpicDepPatch,
    db: Session = Depends(get_db),
    cu: User = Depends(requiere_capacidad("proyectos.dirigir")),
):
    enforce_abac(db, cu, "epic_dependency", dep_id, action="update")
    try:
        return APIResponse.ok(data=_svc.update_epic_dependency(dep_id, p.model_dump(exclude_unset=True), cu, db))
    except ValueError as e:
        msg = str(e)
        if msg.startswith("404:"):
            raise error_http(404, getattr(e, "codigo", "no_encontrado_generico"), detail=msg[4:],
                             **(getattr(e, "params", None) or {}))
        raise desde_valor(400, e)


@router.delete("/epic-dependencies/{dep_id}", summary="Eliminar dependencia de épica")
def delete_epic_dependency(
    dep_id: str,
    db: Session = Depends(get_db),
    cu: User = Depends(requiere_capacidad("proyectos.dirigir")),
):
    enforce_abac(db, cu, "epic_dependency", dep_id, action="delete")
    try:
        return APIResponse.ok(data=_svc.delete_epic_dependency(dep_id, db))
    except ValueError as e:
        msg = str(e)
        if msg.startswith("404:"):
            raise error_http(404, getattr(e, "codigo", "no_encontrado_generico"), detail=msg[4:],
                             **(getattr(e, "params", None) or {}))
        raise desde_valor(400, e)


# ════════════════════════════════════════════════════════════════
# 4. BÚSQUEDA FULL-TEXT UNIFICADA
# ════════════════════════════════════════════════════════════════

@router.post("/fts/index", summary="Indexar o actualizar entrada FTS")
def index_entity(
    p: FTSIndexIn,
    db: Session = Depends(get_db),
    cu: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("proyectos.administrar")),  # auditoria 2026-09: excepcion revisada: reindexar la busqueda es mantenimiento
):
    return APIResponse.ok(data=_svc.index_entity(p.model_dump(), db))


@router.post("/fts/index/bulk", summary="Indexar múltiples entidades de un proyecto")
def bulk_index(
    project_id: str,
    db: Session = Depends(get_db),
    cu: User = Depends(requiere_capacidad("proyectos.dirigir")),
):
    return APIResponse.ok(data=_svc.bulk_index(project_id, db))


@router.get("/fts/search", summary="Búsqueda full-text unificada")
def fts_search(
    q: str,
    project_id: Optional[str] = None,
    entity_types: Optional[str] = None,
    limit: int = Query(30, ge=1, le=MAX_TAMANO_DE_PAGINA),
    db: Session = Depends(get_db),
    cu: User = Depends(get_current_user),
):
    try:
        return APIResponse.ok(data=_svc.fts_search(q, project_id, entity_types, limit, db, cu))
    except ValueError as e:
        raise desde_valor(400, e)
