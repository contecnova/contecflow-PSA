from typing import Optional, List
from pydantic import BaseModel, Field
from app.core.topes_de_texto import TextoBusqueda, TextoCodigo, TextoDocumento, TextoLargo, largo_de_columna

class WikiSpaceIn(BaseModel):
    name: str = Field(..., description="Nombre del espacio wiki", max_length=largo_de_columna("wiki_spaces.name"))
    slug: str = Field(..., description="Identificador corto único del espacio (slug)", max_length=largo_de_columna("wiki_spaces.slug"))
    description: Optional[TextoLargo] = Field(default=None, description="Descripción del espacio wiki")
    project_id: Optional[str] = Field(default=None, description="ID del proyecto asociado al espacio", max_length=largo_de_columna("wiki_spaces.project_id"))
    is_public: bool = Field(default=False, description="Indica si el espacio es público")

class WikiPageIn(BaseModel):
    title: str = Field(..., description="Título de la página wiki", max_length=largo_de_columna("wiki_pages.title"))
    slug: str = Field(..., description="Identificador corto único de la página (slug)", max_length=largo_de_columna("wiki_pages.slug"))
    content: Optional[List] = Field(default=[], description="Contenido estructurado de la página")
    parent_id: Optional[str] = Field(default=None, description="ID de la página padre (jerarquía)", max_length=largo_de_columna("wiki_pages.parent_id"))
    is_published: bool = Field(default=True, description="Indica si la página está publicada")
    sort_order: int = Field(default=0, description="Orden de la página dentro del listado")
    change_note: Optional[str] = Field(default=None, description="Nota describiendo el cambio realizado", max_length=largo_de_columna("wiki_versions.change_note"))

class WikiPageVisibilityIn(BaseModel):
    visibility: str = Field(..., pattern="^(team|portal|public)$",
                            description="Quien ve la pagina: team | portal | public", max_length=largo_de_columna("wiki_pages.visibility"))

class WikiTareaIn(BaseModel):
    bloque: int = Field(..., ge=0, description="Posición de la casilla dentro de la página")
    texto: TextoLargo = Field(default="", description="Texto que la persona tenía delante: si ya no es ese, no se marca")
    hecha: bool = Field(..., description="Casilla marcada o sin marcar")

class WikiTemplateIn(BaseModel):
    name: str = Field(..., description="Nombre de la plantilla wiki", max_length=largo_de_columna("wiki_templates.name"))
    description: Optional[str] = Field(default=None, description="Descripción de la plantilla", max_length=largo_de_columna("wiki_templates.description"))
    icon: Optional[str] = Field(default=None, description="Icono asociado a la plantilla", max_length=largo_de_columna("wiki_templates.icon"))
    content: Optional[List] = Field(default=[], description="Contenido estructurado de la plantilla")

class WikiCommentIn(BaseModel):
    content: TextoDocumento = Field(..., description="Contenido del comentario")
    parent_id: Optional[str] = Field(default=None, description="ID del comentario padre (para respuestas)", max_length=largo_de_columna("threaded_comments.parent_id"))

class EpicIn(BaseModel):
    title: str = Field(..., description="Título de la épica", max_length=largo_de_columna("epics.title"))
    description: Optional[TextoLargo] = Field(default=None, description="Descripción de la épica")
    color: str = Field(default="#7c3aed", description="Color asociado a la épica (hex)", max_length=largo_de_columna("epics.color"))
    status: str = Field(default="open", description="Estado actual de la épica", max_length=largo_de_columna("epics.status"))
    priority: str = Field(default="medium", description="Prioridad de la épica", max_length=largo_de_columna("epics.priority"))
    start_date: Optional[str] = Field(default=None, description="Fecha de inicio de la épica", max_length=largo_de_columna("epics.start_date"))
    end_date: Optional[str] = Field(default=None, description="Fecha de fin de la épica", max_length=largo_de_columna("epics.end_date"))
    sort_order: int = Field(default=0, description="Orden de la épica dentro del listado")

class NQLIn(BaseModel):
    entity_type: TextoCodigo = Field(..., description="Tipo de entidad sobre la que ejecutar la consulta NQL")
    query: TextoBusqueda = Field(..., description="Consulta NQL a ejecutar")
    limit: int = Field(default=50, description="Número máximo de resultados a devolver")

class SavedFilterIn(BaseModel):
    name: str = Field(..., description="Nombre del filtro guardado", max_length=largo_de_columna("saved_filters.name"))
    entity_type: str = Field(..., description="Tipo de entidad al que aplica el filtro", max_length=largo_de_columna("saved_filters.entity_type"))
    nql_query: TextoLargo = Field(..., description="Consulta NQL asociada al filtro")
    is_shared: bool = Field(default=False, description="Indica si el filtro es compartido con otros usuarios")

class ThreadedCommentIn(BaseModel):
    content: TextoDocumento = Field(..., description="Contenido del comentario")
    parent_id: Optional[str] = Field(default=None, description="ID del comentario padre (para respuestas)", max_length=largo_de_columna("threaded_comments.parent_id"))
