"""Service Desk — Knowledge Base subdomain router."""
from fastapi import APIRouter, Depends, Query, Header, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from typing import Optional

from app.db.session import get_db
from app.core.deps import get_current_user, requiere_capacidad
from app.core.responses import APIListResponse, APIResponse
from app.models.user import User
from app.core.abac_enforce import enforce_abac
from app.services.service_desk.ticket_ops_service import commit_or_rollback as _commit_or_rollback
from app.schemas.service_desk import KBArticleIn, KBArticleUpdate
from app.services.service_desk.kb_service import (
    list_kb_articles_scoped, serialize_kb_articles, permisos_de_publicacion,
    get_kb_article_and_increment_view, serialize_kb_article_detail,
    build_kb_article, get_scoped_kb_article_or_404, apply_kb_article_update,
    update_kb_helpful_vote, delete_kb_article as delete_kb_article_svc,
    list_kb_versions, serialize_kb_versions, rollback_kb_to_version,
)
from app.core.constantes import MAX_TAMANO_DE_PAGINA
from app.core.codigos_de_error import error_http

router = APIRouter()


from app.core.deps import get_portal_client_or_user as lector_de_la_kb  # noqa: E402
from app.services.service_desk.portal_auth_service import Lector  # noqa: E402
from app.core.topes_de_texto import TextoId
from app.schemas._fechas import FechaOpcional


def _lector_externo(lector: Lector) -> bool:
    """Externos como internos (16-11-2026): el subcontratado lee la base como un
    agente, pero solo lo PUBLICADO. Antes, con sesion, recibia tambien
    borradores, articulos en revision y su historial de versiones."""
    from app.services.politica_de_visibilidad import es_externo
    return lector.usuario is not None and es_externo(lector.usuario)


@router.get("/kb", summary="Artículos de base de conocimiento")
def list_kb_articles(
    search: Optional[str] = None, category_id: Optional[str] = None,
    public_only: bool = False, status: Optional[str] = None,
    lang: Optional[str] = Query(None, max_length=16),
    page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=MAX_TAMANO_DE_PAGINA),
    response: Response = None,
    db: Session = Depends(get_db), authorization: Optional[str] = Header(None),
    lector: Lector = Depends(lector_de_la_kb),
):
    solo_publico = public_only or lector.solo_publico
    if _lector_externo(lector):
        status = "published"
    articles = list_kb_articles_scoped(
        db=db, search=search, category_id=category_id, public_only=solo_publico,
        page=page, page_size=page_size, response=response, authorization=authorization,
        status=status,
    )
    # Al subcontratado no: la revisión y la publicación piden personal interno (`sd.completo`).
    permisos = (permisos_de_publicacion(db, lector.usuario)
                if lector.usuario is not None and not solo_publico and not _lector_externo(lector) else None)
    items = serialize_kb_articles(articles, solo_publico, permisos)
    if lector.cliente is not None:
        items = _en_su_idioma(db, items, lector, lang)
    return APIListResponse.ok(items=items, page=page, page_size=page_size)


def _en_su_idioma(db: Session, items: list[dict], lector: Lector, lang: Optional[str]) -> list[dict]:
    """Traduccion en tiempo real (16-11-2026): el cliente del portal lee la version
    publicada (revisada) en su idioma —el de la pantalla del portal o el de su
    perfil— si la hay; si no, el original."""
    from app.services.traduccion.kb import localizar
    return localizar(db, items, lang or getattr(lector.cliente, "language", None))


@router.get("/kb/suggest", summary="Artículos que podrían resolver lo que se está escribiendo")
def sugerir_articulos(q: str = Query(..., min_length=1, max_length=500), db: Session = Depends(get_db),
                      lector: Lector = Depends(lector_de_la_kb), lang: Optional[str] = Query(None, max_length=16)):
    """Va ANTES de `/kb/{article_id}`: si no, «suggest» se tomaria por un id."""
    from app.services.service_desk.kb_sugerencias import sugerir
    items = sugerir(db, q, solo_publico=lector.solo_publico)
    if lector.cliente is not None:
        items = _en_su_idioma(db, items, lector, lang)
    return APIListResponse.ok(items=items)


# ── Calidad de la base (revisión 2026-11). Antes de `/kb/{article_id}`. ──────

class CorreccionIn(BaseModel):
    question: str = Field(..., min_length=3, max_length=4000)
    answer: str = Field(..., min_length=3, max_length=20000)
    is_public: bool = False
    gap_id: Optional[TextoId] = None


class CorreccionEdicionIn(BaseModel):
    question: Optional[str] = Field(None, min_length=3, max_length=4000)
    answer: Optional[str] = Field(None, min_length=3, max_length=20000)
    is_public: Optional[bool] = None


class EstadoIn(BaseModel):
    status: str = Field(..., max_length=20)


@router.get("/kb/quality", summary="Calidad de la base: preguntas sin respuesta, correcciones y avisos")
def calidad_de_la_kb(db: Session = Depends(get_db), _rol: User = Depends(requiere_capacidad("sd.completo"))):
    from app.services.service_desk.kb_calidad import resumen
    return APIResponse.ok(data=resumen(db))


@router.post("/kb/quality/run", summary="Pasar ahora la revisión de caducados y contradicciones (admin)")
def pasar_calidad(db: Session = Depends(get_db), current_user: User = Depends(requiere_capacidad("sd.administrar"))):
    from app.services.service_desk.kb_calidad import pasada
    # Segunda auditoria 2026-11 (n.º 20): la pasada (comparaciones con IA entre
    # articulos) va al worker. Con cola: 202 `{status: "queued"}`.
    from app.core.segundo_plano import EN_COLA, encolar, respuesta_en_cola
    resultado = encolar(pasada, current_user.organization_id, _sesion=db)
    if resultado is EN_COLA:
        return respuesta_en_cola()
    return APIResponse.ok(data=resultado)


@router.post("/kb/corrections", summary="Dejar la respuesta buena para una pregunta (se aplica al momento)")
def crear_correccion(payload: CorreccionIn, db: Session = Depends(get_db),
                     current_user: User = Depends(get_current_user), _rol: User = Depends(requiere_capacidad("sd.completo"))):
    from app.services.service_desk.kb_calidad import crear_correccion as _crear
    from app.services.service_desk.kb_service import puede_publicar
    # Una corrección pasa por delante de los artículos: la deja quien puede publicar.
    if not puede_publicar(db, current_user):
        raise error_http(403, "kb_solo_publicadores", detail="Solo quien puede publicar en la base deja correcciones")
    corr = _crear(db, current_user, payload.question, payload.answer, es_publica=payload.is_public,
                  gap_id=payload.gap_id)
    return APIResponse.ok(data={"id": corr.id})


def _cambiar_estado(modelo, fila_id: str, payload: EstadoIn, db: Session, usuario: User):
    from app.services.service_desk.kb_calidad import cerrar
    try:
        cerrar(db, modelo, fila_id, payload.status, usuario)
    except ValueError:
        raise error_http(422, "estado_no_valido")
    except LookupError:
        raise error_http(404, "no_encontrado_generico")
    return APIResponse.ok(data={"ok": True})


@router.patch("/kb/corrections/{correction_id}", summary="Archivar o reactivar una corrección")
def estado_correccion(correction_id: str, payload: EstadoIn, db: Session = Depends(get_db),
                      current_user: User = Depends(get_current_user), _rol: User = Depends(requiere_capacidad("sd.completo"))):
    from app.models.service_desk.kb_calidad import KBCorrection
    from app.services.service_desk.kb_service import puede_publicar
    if not puede_publicar(db, current_user):
        raise error_http(403, "kb_solo_publicadores", detail="Solo quien puede publicar en la base cambia correcciones")
    return _cambiar_estado(KBCorrection, correction_id, payload, db, current_user)


@router.put("/kb/corrections/{correction_id}", summary="Corregir el texto de una respuesta guardada")
def editar_correccion(correction_id: str, payload: CorreccionEdicionIn, db: Session = Depends(get_db),
                      current_user: User = Depends(requiere_capacidad("sd.completo"))):
    from app.services.service_desk.kb_calidad import editar_correccion as _editar
    from app.services.service_desk.kb_service import puede_publicar
    if not puede_publicar(db, current_user):
        raise error_http(403, "kb_solo_publicadores", detail="Solo quien puede publicar en la base cambia correcciones")
    corr = _editar(db, current_user, correction_id, {k: v.strip() if isinstance(v, str) else v
                                                     for k, v in payload.model_dump(exclude_none=True).items()})
    return APIResponse.ok(data={"id": corr.id})


@router.patch("/kb/gaps/{gap_id}", summary="Descartar o reabrir una pregunta sin respuesta")
def estado_hueco(gap_id: str, payload: EstadoIn, db: Session = Depends(get_db),
                 current_user: User = Depends(get_current_user), _rol: User = Depends(requiere_capacidad("sd.completo"))):
    from app.models.service_desk.kb_calidad import KBGap
    return _cambiar_estado(KBGap, gap_id, payload, db, current_user)


class SeguimientoIn(BaseModel):
    owner_id: Optional[str] = Field(None, max_length=36)
    due_date: FechaOpcional = None
    follow_status: Optional[str] = Field(None, max_length=20)


class TareaDeHuecoIn(BaseModel):
    project_id: str = Field(..., min_length=1, max_length=36)
    owner_id: Optional[str] = Field(None, max_length=36)
    due_date: FechaOpcional = None


class ArticuloDeHuecoIn(BaseModel):
    article_id: Optional[str] = Field(None, max_length=36)


@router.patch("/kb/gaps/{gap_id}/seguimiento", summary="Responsable, plazo y estado de seguimiento de una pregunta sin respuesta")
def seguimiento_hueco(gap_id: str, payload: SeguimientoIn, db: Session = Depends(get_db),
                      current_user: User = Depends(requiere_capacidad("sd.completo"))):
    from app.services.service_desk.kb_calidad import actualizar_seguimiento
    return APIResponse.ok(data=actualizar_seguimiento(db, current_user, gap_id, payload.model_dump(exclude_unset=True)))


@router.post("/kb/gaps/{gap_id}/tarea", summary="Convertir una pregunta sin respuesta en tarea (avisa al responsable)")
def tarea_de_hueco(gap_id: str, payload: TareaDeHuecoIn, db: Session = Depends(get_db),
                   current_user: User = Depends(requiere_capacidad("sd.completo"))):
    from app.services.service_desk.kb_calidad import convertir_en_tarea
    # La tarea se crea con las mismas reglas que `POST /tasks` (ABAC y proyecto visible).
    enforce_abac(db, current_user, "task", action="create")
    return APIResponse.ok(data=convertir_en_tarea(db, current_user, gap_id, payload.project_id,
                                                  payload.owner_id, payload.due_date))


@router.put("/kb/gaps/{gap_id}/articulo", summary="Enlazar el artículo que responderá la pregunta (al publicarlo, se cierra)")
def articulo_de_hueco(gap_id: str, payload: ArticuloDeHuecoIn, db: Session = Depends(get_db),
                      current_user: User = Depends(requiere_capacidad("sd.completo"))):
    from app.services.service_desk.kb_calidad import enlazar_articulo
    return APIResponse.ok(data=enlazar_articulo(db, current_user, gap_id, payload.article_id))


@router.patch("/kb/findings/{finding_id}", summary="Dar por resuelto o descartar un aviso")
def estado_aviso(finding_id: str, payload: EstadoIn, db: Session = Depends(get_db),
                 current_user: User = Depends(get_current_user), _rol: User = Depends(requiere_capacidad("sd.completo"))):
    from app.models.service_desk.kb_calidad import KBFinding
    return _cambiar_estado(KBFinding, finding_id, payload, db, current_user)


@router.post("/kb/{article_id}/deflected", summary="El artículo resolvió el problema sin abrir ticket")
def marcar_desvio(article_id: str, db: Session = Depends(get_db), lector: Lector = Depends(lector_de_la_kb)):
    from app.services.service_desk.kb_service import registrar_desvio
    registrar_desvio(db, article_id)
    _commit_or_rollback(db)
    return APIResponse.ok(data={"ok": True})


class RevisionIn(BaseModel):
    publish: bool
    comment: Optional[str] = Field(None, max_length=4000)


@router.post("/kb/{article_id}/submit", summary="Enviar el artículo a revisión")
def enviar_a_revision(article_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user),
                      _rol: User = Depends(requiere_capacidad("sd.completo"))):
    from app.services.service_desk.kb_service import enviar_a_revision as svc
    a = get_scoped_kb_article_or_404(db, current_user, article_id)
    svc(db, a, current_user)
    _commit_or_rollback(db)
    return APIResponse.ok(data={"ok": True, "status": "in_review"})


@router.post("/kb/{article_id}/review", summary="Publicar o devolver un artículo en revisión")
def revisar(article_id: str, payload: RevisionIn, db: Session = Depends(get_db),
            current_user: User = Depends(get_current_user), _rol: User = Depends(requiere_capacidad("sd.completo"))):
    from app.services.service_desk.kb_service import revisar as svc
    a = get_scoped_kb_article_or_404(db, current_user, article_id)
    svc(db, a, current_user, payload.publish, payload.comment)
    _commit_or_rollback(db)
    return APIResponse.ok(data={"ok": True, "status": getattr(a.status, "value", a.status)})


@router.get("/kb/{article_id}", summary="Detalle de artículo KB")
def get_kb_article(article_id: str, db: Session = Depends(get_db), lector: Lector = Depends(lector_de_la_kb),
                   lang: Optional[str] = Query(None, max_length=16)):
    a = get_kb_article_and_increment_view(db, article_id, solo_publico=lector.solo_publico)
    if _lector_externo(lector) and getattr(a.status, "value", a.status) != "published":
        db.rollback()
        raise error_http(404, "no_encontrado", detail="Artículo no encontrado", que="articulo")
    _commit_or_rollback(db)
    datos = serialize_kb_article_detail(a)
    if lector.cliente is not None:
        datos = _en_su_idioma(db, [datos], lector, lang)[0]
    return APIResponse.ok(data=datos)


@router.post("/kb", summary="Crear artículo KB")
def create_kb_article(payload: KBArticleIn, db: Session = Depends(get_db), current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("sd.completo")),  # auditoria 2026-09: dominio: los agentes escriben la base de conocimiento
):
    from app.services.service_desk.kb_service import exigir_que_pueda_publicar
    exigir_que_pueda_publicar(db, current_user, payload.status)
    a = build_kb_article(db, payload, current_user.id)
    _commit_or_rollback(db); db.refresh(a)
    return APIResponse.ok(data={"id": a.id, "number": a.number})


@router.patch("/kb/{article_id}", summary="Actualizar artículo KB")
def update_kb_article(article_id: str, payload: KBArticleUpdate, db: Session = Depends(get_db), current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("sd.completo")),  # auditoria 2026-09: dominio: los agentes escriben la base de conocimiento
):
    from app.services.service_desk.kb_service import exigir_que_pueda_publicar
    a = get_scoped_kb_article_or_404(db, current_user, article_id)
    if payload.status:
        exigir_que_pueda_publicar(db, current_user, payload.status)
    apply_kb_article_update(db, a, payload, changed_by_user_id=current_user.id)
    _commit_or_rollback(db)
    return APIResponse.ok(data={"ok": True})


@router.delete("/kb/{article_id}", summary="Eliminar artículo KB")
def delete_kb_article(article_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("sd.completo")),  # auditoria 2026-09: dominio: los agentes escriben la base de conocimiento
):
    enforce_abac(db, current_user, "sd_kb_article", article_id, action="delete")
    delete_kb_article_svc(db, current_user, article_id)
    _commit_or_rollback(db)
    return APIResponse.ok(data={"ok": True})


@router.post("/kb/{article_id}/helpful", summary="Marcar artículo como útil")
def mark_helpful(article_id: str, helpful: bool = True, db: Session = Depends(get_db),
                 lector: Lector = Depends(lector_de_la_kb)):
    update_kb_helpful_vote(db, article_id, helpful, solo_publico=lector.solo_publico)
    _commit_or_rollback(db)
    return APIResponse.ok(data={"ok": True})


# NOTE: GET /known-errors is canonically served by problem_management.py (KEDB).
# Removed here to avoid duplicate routes.


@router.get("/kb/{article_id}/versions", summary="Historial de versiones de artículo KB")
def get_kb_versions(
    article_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    _ = get_scoped_kb_article_or_404(db, current_user, article_id)
    if _lector_externo(Lector(usuario=current_user)):
        # Externos como internos (16-11-2026): el historial guarda borradores.
        raise error_http(404, "no_encontrado", detail="Artículo no encontrado", que="articulo")
    items = list_kb_versions(db, article_id)
    return APIListResponse.ok(items=serialize_kb_versions(items, db))


@router.post("/kb/{article_id}/rollback/{version}", summary="Rollback de artículo KB a versión previa")
def rollback_kb(
    article_id: str,
    version: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    _rol: User = Depends(requiere_capacidad("sd.completo")),  # auditoria 2026-09: dominio: los agentes escriben la base de conocimiento
):
    from app.services.service_desk.kb_service import exigir_que_pueda_recuperar
    article = get_scoped_kb_article_or_404(db, current_user, article_id)
    exigir_que_pueda_recuperar(db, current_user, article_id, version)
    rollback_kb_to_version(db, article, version, changed_by_user_id=current_user.id)
    _commit_or_rollback(db)
    return APIResponse.ok(data={"ok": True, "article_id": article_id, "rolled_back_to": version})
