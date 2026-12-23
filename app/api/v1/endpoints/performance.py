"""Evaluaciones de desempeño, campañas 360 y planes de desarrollo.

Auditoria 2026-08 (hallazgo 22). Las consultas de este fichero estan en
`services/performance_service.py`, y todas buscaban por id **sin acotar por
organizacion**: la pregunta de un ciclo, el objetivo de un plan y la persona
evaluada. Lo unico que impedia editar o borrar la pregunta de otro cliente era
el filtro implicito de `TenantSession`, y `organization_id` es nullable en todos
estos modelos, asi que una fila sin organizacion queda fuera de ese filtro.

Son datos nominativos sobre personas: aqui la guarda explicita no es cosmetica.
"""
from typing import Optional

from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel, Field
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
import io

from app.db.session import get_db
from app.core.deps import get_current_user, requiere_capacidad
from app.core.responses import APIResponse, APIListResponse
from app.models.user import User
from app.core.abac_enforce import enforce_abac
from app.models.performance import ReviewCycleStatus, ReviewStatus
from app.services import performance_service
from app.services.performance_service import (
    serialize_review as _ser_review,
    serialize_reviews as _ser_reviews,
    serialize_question as _ser_question,
)
from app.schemas.performance import (
    ReviewCycleIn as CycleIn,
    ReviewCycleUpdate,
    PerformanceReviewIn as ReviewIn,
    ReviewQuestionIn,
    ReviewQuestionUpdate,
    Campaign360In,
    DevPlanIn, DevPlanUpdate, DevGoalIn, DevGoalUpdate,
)
from app.models.user import UserRole
from app.core.constantes import MAX_LISTA_LARGA, MAX_TAMANO_DE_PAGINA
from app.core.codigos_de_error import error_http, desde_valor
from app.services.textos_de_salida import texto
from app.core.topes_de_texto import TextoCodigo
from app.services.etiquetas_legibles import nombre_de_fichero

router = APIRouter(tags=["Performance Reviews"])


def _is_perf_privileged_viewer(user: User) -> bool:
    if getattr(user, "is_superadmin", False):
        return True
    return user.role in (UserRole.admin, UserRole.hr)


def _can_view_subject(current_user: User, target_user: User) -> bool:
    if _is_perf_privileged_viewer(current_user):
        return True
    if current_user.id == target_user.id:
        return True
    return bool(target_user.manager_id and target_user.manager_id == current_user.id)


def _can_view_review(current_user: User, review, db: Session) -> bool:
    if _is_perf_privileged_viewer(current_user):
        return True
    if review.reviewee_id == current_user.id or review.reviewer_id == current_user.id:
        return True
    # Acotado a la organizacion de quien pregunta: sin ello, la relacion de
    # jefatura de OTRA organizacion decidia si se puede ver una evaluacion.
    reviewee = performance_service.usuario_de_la_organizacion(
        db, current_user, review.reviewee_id)
    return bool(reviewee and reviewee.manager_id == current_user.id)


def _para_quien_lee(cu: User, evaluaciones: list[dict]) -> list[dict]:
    if _is_perf_privileged_viewer(cu):
        return evaluaciones
    return [performance_service.reservar_para_la_persona_evaluada(e, cu.id) for e in evaluaciones]


def _can_view_campaign(current_user: User, camp, db: Session) -> bool:
    if _is_perf_privileged_viewer(current_user):
        return True
    if current_user.id == camp.subject_id or current_user.id == camp.created_by:
        return True
    subject = performance_service.usuario_de_la_organizacion(
        db, current_user, camp.subject_id)
    return bool(subject and subject.manager_id == current_user.id)


# ── Cycles ────────────────────────────────────────────────────────────────────

@router.get("/cycles", summary="Listar ciclos de evaluación")
def list_cycles(
    response: Response,
    db: Session = Depends(get_db), cu: User = Depends(get_current_user),
    limit: int = Query(50, ge=1, le=MAX_TAMANO_DE_PAGINA),
    offset: int = Query(0, ge=0),
):
    cycles, total = performance_service.list_cycles(db, limit=limit, offset=offset)
    response.headers["X-Total-Count"] = str(total)
    # Lista plana por retrocompat (el frontend ya consume el array). El total
    # va en el header para que paginadores futuros puedan leerlo.
    return [{"id": c.id, "name": c.name, "status": c.status,
             "start_date": str(c.start_date) if c.start_date else None,
             "end_date": str(c.end_date) if c.end_date else None,
             "total_reviews": len(c.reviews),
             "pending": sum(1 for r in c.reviews if r.status == ReviewStatus.pending),
             "submitted": sum(1 for r in c.reviews if r.status == ReviewStatus.submitted),
             } for c in cycles]


@router.post("/cycles", summary="Crear ciclo", status_code=201)
def create_cycle(payload: CycleIn, db: Session = Depends(get_db),
                 cu: User = Depends(requiere_capacidad("evaluaciones.gestionar"))):
    c = performance_service.create_cycle(
        db, created_by=cu.id, organization_id=cu.organization_id,
        **payload.model_dump())
    return APIResponse.ok(data={"id": c.id, "name": c.name})


@router.patch("/cycles/{cycle_id}", summary="Corregir nombre y fechas de un ciclo")
def update_cycle(cycle_id: str, payload: ReviewCycleUpdate, db: Session = Depends(get_db),
                 cu: User = Depends(requiere_capacidad("evaluaciones.gestionar"))):
    c = performance_service.update_cycle(db, cu, cycle_id, payload.model_dump(exclude_unset=True))
    return APIResponse.ok(data={"id": c.id, "name": c.name})


@router.post("/cycles/{cycle_id}/activate", summary="Activar ciclo")
def activate_cycle(cycle_id: str, db: Session = Depends(get_db),
                   cu: User = Depends(requiere_capacidad("evaluaciones.gestionar"))):
    c = performance_service.get_cycle(db, cycle_id)
    if not c:
        raise error_http(404, "no_encontrado", detail="Ciclo no encontrado", que="ciclo")
    if c.status != ReviewCycleStatus.draft:
        raise error_http(400, "ciclo_solo_borrador", detail=f"Solo se puede activar un ciclo en estado 'draft', actual: '{c.status}'", estado=c.status)
    performance_service.activate_cycle(db, c)
    return APIResponse.ok(data={"status": "active"})


@router.post("/cycles/{cycle_id}/close", summary="Cerrar ciclo")
def close_cycle(cycle_id: str, db: Session = Depends(get_db),
                cu: User = Depends(requiere_capacidad("evaluaciones.gestionar"))):
    c = performance_service.get_cycle(db, cycle_id)
    if not c:
        raise error_http(404, "no_encontrado", detail="Ciclo no encontrado", que="ciclo")
    if c.status != ReviewCycleStatus.active:
        raise error_http(400, "ciclo_solo_activo", detail=f"Solo se puede cerrar un ciclo activo, actual: '{c.status}'", estado=c.status)
    performance_service.close_cycle(db, c)
    return APIResponse.ok(data={"status": "closed"})


# ── Questions (configurable per cycle) ────────────────────────────────────────

@router.get("/cycles/{cycle_id}/questions", summary="Listar preguntas del ciclo")
def list_cycle_questions(cycle_id: str, db: Session = Depends(get_db),
                         cu: User = Depends(get_current_user)):
    c = performance_service.get_cycle(db, cycle_id)
    if not c:
        raise error_http(404, "no_encontrado", detail="Ciclo no encontrado", que="ciclo")
    return APIListResponse.ok(items=[_ser_question(q) for q in performance_service.list_questions(db, cycle_id)])


@router.post("/cycles/{cycle_id}/questions", summary="Añadir pregunta al ciclo", status_code=201)
def add_cycle_question(cycle_id: str, payload: ReviewQuestionIn,
                       db: Session = Depends(get_db),
                       cu: User = Depends(requiere_capacidad("evaluaciones.gestionar"))):
    q = performance_service.anadir_pregunta(db, cycle_id, payload.model_dump(exclude_unset=True))
    return APIResponse.ok(data=_ser_question(q))


@router.patch("/questions/{question_id}", summary="Actualizar pregunta")
def update_cycle_question(question_id: str, payload: ReviewQuestionUpdate,
                          db: Session = Depends(get_db),
                          cu: User = Depends(requiere_capacidad("evaluaciones.gestionar"))):
    q = performance_service.actualizar_pregunta(db, cu, question_id, payload.model_dump(exclude_unset=True))
    return APIResponse.ok(data=_ser_question(q))


@router.delete("/questions/{question_id}", summary="Eliminar pregunta", status_code=204)
def delete_cycle_question(question_id: str, db: Session = Depends(get_db),
                          cu: User = Depends(requiere_capacidad("evaluaciones.gestionar"))):
    enforce_abac(db, cu, "performance_question", question_id, action="delete")
    performance_service.borrar_pregunta(db, cu, question_id)
    return None


# Cierre de F7 (01-12-2026, docs/AUDITORIAS.md §16.8): el cuestionario entero con el constructor común.

class CuestionarioIn(BaseModel):
    preguntas: list[dict] = Field(default_factory=list, max_length=1000)


class TraducirCuestionarioIn(BaseModel):
    preguntas: list[dict] = Field(default_factory=list, max_length=1000)
    origen: Optional[str] = Field(None, max_length=5)
    idiomas: Optional[list[TextoCodigo]] = Field(None, max_length=10)
    usar_servicio: bool = False


@router.get("/cycles/{cycle_id}/formulario", summary="Cuestionario del ciclo (definición del motor común)")
def get_cycle_form(cycle_id: str, db: Session = Depends(get_db),
                   cu: User = Depends(get_current_user)):
    # Lectura como `GET /cycles/{id}/questions` (cualquiera de la empresa lo ve; editar exige evaluaciones.gestionar).
    return APIResponse.ok(data=performance_service.formulario_del_ciclo(db, cu, cycle_id))


@router.put("/cycles/{cycle_id}/formulario", summary="Guardar el cuestionario entero del ciclo (solo en borrador)")
def put_cycle_form(cycle_id: str, payload: CuestionarioIn, db: Session = Depends(get_db),
                   cu: User = Depends(requiere_capacidad("evaluaciones.gestionar"))):
    return APIResponse.ok(data=performance_service.guardar_cuestionario(db, cu, cycle_id, payload.preguntas))


@router.post("/cycles/{cycle_id}/formulario/traducir",
             summary="Propuesta de traducción del cuestionario (no guarda)")
def translate_cycle_form(cycle_id: str, payload: TraducirCuestionarioIn, db: Session = Depends(get_db),
                         cu: User = Depends(requiere_capacidad("evaluaciones.gestionar"))):
    return APIResponse.ok(data=performance_service.traducir_cuestionario(
        db, cu, cycle_id, payload.preguntas, origen=payload.origen, destinos=payload.idiomas,
        usar_servicio=payload.usar_servicio))


@router.post("/cycles/{cycle_id}/questions/seed-default",
             summary="Sembrar preguntas por defecto en el ciclo")
def seed_default_questions(cycle_id: str, db: Session = Depends(get_db),
                           cu: User = Depends(requiere_capacidad("evaluaciones.gestionar"))):
    performance_service.sembrar_preguntas_por_defecto(db, cycle_id)
    return APIListResponse.ok(items=[_ser_question(q) for q in performance_service.list_questions(db, cycle_id)])


@router.post("/cycles/{cycle_id}/clone-questions/{source_cycle_id}",
             summary="Clonar preguntas desde otro ciclo")
def clone_cycle_questions(cycle_id: str, source_cycle_id: str,
                          db: Session = Depends(get_db),
                          cu: User = Depends(requiere_capacidad("evaluaciones.gestionar"))):
    n = performance_service.clonar_preguntas(db, cycle_id, source_cycle_id)
    return APIResponse.ok(data={"cloned": n})


# ── Eligible reviewers ────────────────────────────────────────────────────────

@router.get(
    "/cycles/{cycle_id}/eligible-reviewers/{reviewee_id}/{review_type}",
    summary="Listar evaluadores elegibles para una persona y tipo de revisión",
)
def list_eligible_reviewers(cycle_id: str, reviewee_id: str, review_type: str,
                            db: Session = Depends(get_db),
                            cu: User = Depends(requiere_capacidad("evaluaciones.gestionar"))):
    if review_type not in ("self", "manager", "peer", "upward"):
        raise error_http(422, "campo_no_valido_opciones", detail="review_type debe ser self|manager|peer|upward", campo="review_type", opciones="self, manager, peer, upward")
    reviewee = performance_service.usuario_propio(db, cu, reviewee_id)
    if not reviewee:
        raise error_http(404, "no_encontrado", detail="Persona evaluada no encontrada", que="persona_evaluada")

    users = performance_service.eligible_reviewers(db, reviewee=reviewee, review_type=review_type)

    # Razón de bloqueo para que la UI pueda explicar por qué un tipo está deshabilitado
    reason = None
    if not users:
        if review_type == "manager":
            reason = texto("eval.revisor.sin_manager")
        elif review_type == "peer":
            if not reviewee.team and not reviewee.department:
                reason = texto("eval.revisor.sin_equipo")
            else:
                reason = texto("eval.revisor.sin_companeros")
        elif review_type == "upward":
            reason = texto("eval.revisor.sin_reportes")

    return APIResponse.ok(data={
        "review_type": review_type,
        "reviewee_id": reviewee_id,
        "reason_blocked": reason,
        "users": [
            {"id": u.id, "full_name": u.full_name, "email": u.email,
             "department": u.department, "team": u.team, "job_title": u.job_title}
            for u in users
        ],
    })


# ── Reviews ───────────────────────────────────────────────────────────────────

@router.get("/cycles/{cycle_id}/reviews", summary="Evaluaciones de un ciclo")
def list_reviews(
    cycle_id: str, response: Response,
    db: Session = Depends(get_db), cu: User = Depends(get_current_user),
    limit: int = Query(100, ge=1, le=MAX_LISTA_LARGA),
    offset: int = Query(0, ge=0),
):
    reviews, total = performance_service.list_cycle_reviews(
        db, cycle_id, limit=limit, offset=offset, solo_de=None if _is_perf_privileged_viewer(cu) else cu.id,
    )
    reviews = [r for r in reviews if _can_view_review(cu, r, db)]
    response.headers["X-Total-Count"] = str(total)
    return _para_quien_lee(cu, _ser_reviews(reviews))


@router.get("/my-reviews", summary="Mis evaluaciones pendientes")
def my_reviews(db: Session = Depends(get_db), cu: User = Depends(get_current_user)):
    reviews = performance_service.list_my_pending_reviews(db, cu.id)
    return APIListResponse.ok(items=_ser_reviews(reviews))


@router.post("/cycles/{cycle_id}/reviews", summary="Crear evaluación", status_code=201)
def create_review(cycle_id: str, payload: dict,
                  db: Session = Depends(get_db), cu: User = Depends(requiere_capacidad("evaluaciones.gestionar"))):
    if not payload.get("reviewee_id") or not payload.get("reviewer_id"):
        raise error_http(422, "campos_obligatorios", detail="reviewee_id y reviewer_id son obligatorios", campos="reviewee_id, reviewer_id")
    try:
        r = performance_service.create_review(
            db, cycle_id=cycle_id,
            reviewee_id=payload["reviewee_id"],
            reviewer_id=payload["reviewer_id"],
            review_type=payload.get("review_type", "peer"),
            validate_eligibility=bool(payload.get("validate_eligibility", True)),
        )
    except ValueError as e:
        raise desde_valor(400, e)
    return APIResponse.ok(data={"id": r.id})


@router.patch("/reviews/{review_id}", summary="Guardar evaluación")
def save_review(review_id: str, payload: ReviewIn,
                db: Session = Depends(get_db), cu: User = Depends(get_current_user)):
    r = performance_service.get_review(db, review_id)
    if not r:
        raise error_http(404, "no_encontrado", detail="Evaluación no encontrada", que="evaluacion")
    if r.reviewer_id != cu.id:
        raise error_http(403, "evaluacion_solo_evaluador")
    c = performance_service.get_cycle(db, r.cycle_id)
    if c and c.status == ReviewCycleStatus.closed:
        raise error_http(400, "ciclo_evaluacion_cerrado")
    r = performance_service.save_review(db, r, payload.model_dump(exclude_unset=True))
    return APIResponse.ok(data=_ser_review(r))


@router.post("/reviews/{review_id}/submit", summary="Enviar evaluación")
def submit_review(review_id: str, db: Session = Depends(get_db),
                  cu: User = Depends(get_current_user)):
    r = performance_service.get_review(db, review_id)
    if not r:
        raise error_http(404, "no_encontrado", detail="Evaluación no encontrada", que="evaluacion")
    if r.reviewer_id != cu.id:
        raise error_http(403, "sin_permiso", detail="Acceso denegado")
    c = performance_service.get_cycle(db, r.cycle_id)
    if c and c.status == ReviewCycleStatus.closed:
        raise error_http(400, "ciclo_evaluacion_cerrado")
    performance_service.submit_review(db, r)
    return APIResponse.ok(data={"status": "submitted"})


@router.get("/users/{user_id}/history", summary="Histórico de evaluaciones de un usuario")
def user_review_history(user_id: str, db: Session = Depends(get_db),
                        cu: User = Depends(get_current_user)):
    target = performance_service.usuario_propio(db, cu, user_id)
    if not _can_view_subject(cu, target):
        raise error_http(403, "sin_permiso", detail="Acceso denegado")
    reviews = performance_service.get_user_review_history(db, user_id)
    return APIListResponse.ok(items=_para_quien_lee(cu, _ser_reviews(reviews)))


# ── 360° Campaigns ────────────────────────────────────────────────────────────

@router.get("/cycles/{cycle_id}/campaigns",
            summary="Listar campañas 360° del ciclo")
def list_cycle_campaigns(
    cycle_id: str, response: Response,
    db: Session = Depends(get_db), cu: User = Depends(get_current_user),
    limit: int = Query(100, ge=1, le=MAX_LISTA_LARGA),
    offset: int = Query(0, ge=0),
):
    c = performance_service.get_cycle(db, cycle_id)
    if not c:
        raise error_http(404, "no_encontrado", detail="Ciclo no encontrado", que="ciclo")
    campaigns, total = performance_service.list_cycle_campaigns(
        db, cycle_id, limit=limit, offset=offset, solo_de=None if _is_perf_privileged_viewer(cu) else cu.id,
    )
    campaigns = [camp for camp in campaigns if _can_view_campaign(cu, camp, db)]
    response.headers["X-Total-Count"] = str(total)
    return [
        performance_service.serialize_campaign(camp)
        for camp in campaigns
    ]


@router.post("/cycles/{cycle_id}/campaigns",
             summary="Crear campaña 360° con sus evaluadores",
             status_code=201)
def create_campaign(cycle_id: str, payload: Campaign360In,
                    db: Session = Depends(get_db),
                    cu: User = Depends(requiere_capacidad("evaluaciones.responsables"))):
    # Self-service: PM / Team Lead solo pueden lanzar campañas para sus
    # reportes directos. Admin / HR pueden hacerlo para cualquiera.
    if not performance_service.can_launch_campaign_for(
        db, current_user=cu, subject_id=payload.subject_id
    ):
        raise error_http(403, "sin_permiso", detail="Solo puedes lanzar campañas para tus reportes directos")
    try:
        camp = performance_service.create_campaign(
            db,
            cycle_id=cycle_id,
            subject_id=payload.subject_id,
            created_by=cu.id,
            self_review=payload.self_review,
            manager_reviewer_id=payload.manager_reviewer_id,
            peer_reviewer_ids=payload.peer_reviewer_ids,
            upward_reviewer_ids=payload.upward_reviewer_ids,
            anonymity_threshold=payload.anonymity_threshold,
            auto_activate=payload.auto_activate,
        )
    except ValueError as e:
        raise desde_valor(400, e)
    return APIResponse.ok(data=performance_service.serialize_campaign(camp))


@router.post("/campaigns/{campaign_id}/close", summary="Cerrar campaña 360°")
def close_campaign(campaign_id: str, db: Session = Depends(get_db),
                   cu: User = Depends(requiere_capacidad("evaluaciones.gestionar"))):
    camp = performance_service.get_campaign(db, campaign_id)
    if not camp:
        raise error_http(404, "no_encontrado", detail="Campaña no encontrada", que="campana")
    performance_service.close_campaign(db, camp)
    return APIResponse.ok(data=performance_service.serialize_campaign(camp))


@router.get("/campaigns/{campaign_id}/dashboard",
            summary="Dashboard 360° agregado y anonimizado")
def campaign_dashboard(campaign_id: str, db: Session = Depends(get_db),
                       cu: User = Depends(get_current_user)):
    camp = performance_service.get_campaign(db, campaign_id)
    if not camp:
        raise error_http(404, "no_encontrado", detail="Campaña no encontrada", que="campana")
    if not _can_view_campaign(cu, camp, db):
        raise error_http(403, "sin_permiso", detail="Acceso denegado")
    datos = performance_service.aggregate_campaign(db, camp)
    # PENDIENTE 59: la pantalla solo ofrece el histórico 360 a quien lo puede ver (`_can_view_subject`).
    sujeto = performance_service.usuario_de_la_organizacion(db, cu, camp.subject_id)
    if isinstance(datos, dict):
        datos["can_view_history"] = bool(sujeto is not None and _can_view_subject(cu, sujeto))
    return APIResponse.ok(data=datos)


@router.get("/campaigns/{campaign_id}/dashboard.pdf",
            summary="Exportar dashboard 360° a PDF")
def campaign_dashboard_pdf(campaign_id: str, db: Session = Depends(get_db),
                           cu: User = Depends(requiere_capacidad("evaluaciones.gestionar"))):
    camp = performance_service.get_campaign(db, campaign_id)
    if not camp:
        raise error_http(404, "no_encontrado", detail="Campaña no encontrada", que="campana")
    dashboard = performance_service.aggregate_campaign(db, camp)
    # import tardío: app.services.campaign_pdf carga reportlab.lib, que no se carga al arrancar
    from app.services.campaign_pdf import generate_campaign_pdf
    # import tardío: app.services._pdf_marca carga reportlab.lib, que no se carga al arrancar
    from app.services._pdf_marca import PALETA_POR_DEFECTO, marca_de_organizacion

    # La marca del tenant. Auditoria 2026-08, hallazgo 32.
    marca = marca_de_organizacion(
        db, getattr(cu, "organization_id", None), base=PALETA_POR_DEFECTO)
    # 18-11-2026: en el idioma de quien lo exporta y con la hora de la empresa.
    # import tardío: los tests sustituyen `idioma_de_salida`
    from app.services.formato_regional import idioma_de_salida, sello_de_hora
    idioma = idioma_de_salida(db, user_id=cu.id, org_id=getattr(cu, "organization_id", None))
    pdf_bytes = generate_campaign_pdf(dashboard, paleta=marca.paleta, idioma=idioma,
                                      generado_el=sello_de_hora(db, getattr(cu, "organization_id", None), idioma))
    # Sin ids a la vista (30-11-2026): nombre de la persona evaluada y fecha, no el id de la campaña.
    filename = nombre_de_fichero("360", camp.subject.full_name if camp.subject else None,
                                 str(getattr(camp, "created_at", "") or "")[:10], extension="pdf")
    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/campaigns/{campaign_id}/reviews",
            summary="Listar evaluaciones individuales de una campaña")
def campaign_reviews(campaign_id: str, db: Session = Depends(get_db),
                     cu: User = Depends(requiere_capacidad("evaluaciones.gestionar"))):
    camp = performance_service.get_campaign(db, campaign_id)
    if not camp:
        raise error_http(404, "no_encontrado", detail="Campaña no encontrada", que="campana")
    return APIListResponse.ok(items=_ser_reviews(performance_service.reviews_de_campana(db, camp.id)))


@router.get("/users/{user_id}/360-history",
            summary="Histórico 360° de un subject a lo largo de varios ciclos")
def user_360_history(user_id: str, db: Session = Depends(get_db),
                     cu: User = Depends(get_current_user)):
    # PENDIENTE 59 (09-12-2026, decisión del usuario): la misma regla que el resto del módulo (`_can_view_subject`:
    # la persona, su responsable directo, RRHH y admin). Antes cualquier PM o jefe de equipo veía el de cualquiera.
    target = performance_service.usuario_propio(db, cu, user_id)
    if not _can_view_subject(cu, target):
        raise error_http(403, "sin_permiso", detail="Solo puedes consultar tu propio histórico")
    return APIResponse.ok(data=performance_service.history_360_for_subject(db, user_id))


# ── KPIs y recordatorios automáticos ────────────────────────────────────────

@router.get("/kpis", summary="KPIs agregados de evaluaciones de la organización")
def org_kpis(db: Session = Depends(get_db),
             cu: User = Depends(requiere_capacidad("evaluaciones.gestionar"))):
    from app.services import perf_reminder_service
    return APIResponse.ok(data=perf_reminder_service.org_perf_kpis(db))


@router.get("/cycles/{cycle_id}/kpis", summary="KPIs operativos de un ciclo")
def cycle_kpis(cycle_id: str, db: Session = Depends(get_db),
               cu: User = Depends(requiere_capacidad("evaluaciones.responsables"))):
    from app.services import perf_reminder_service
    data = perf_reminder_service.cycle_kpis(db, cycle_id)
    if not data:
        raise error_http(404, "no_encontrado", detail="Ciclo no encontrado", que="ciclo")
    return APIResponse.ok(data=data)


@router.post("/admin/run-reminders",
             summary="Disparar recordatorios manualmente (admin)")
def admin_run_reminders(db: Session = Depends(get_db),
                        cu: User = Depends(requiere_capacidad("evaluaciones.gestionar"))):
    from app.services import perf_reminder_service
    return APIResponse.ok(data=perf_reminder_service.send_pending_review_reminders(db))


# ── Development Plans (plan de acción tras 360°) ────────────────────────────

@router.get("/users/{user_id}/dev-plans",
            summary="Planes de desarrollo de una persona")
def list_user_plans(user_id: str, db: Session = Depends(get_db),
                    cu: User = Depends(get_current_user)):
    from app.services import dev_plan_service
    is_priv = cu.is_superadmin or cu.role in (UserRole.admin, UserRole.hr)
    if not is_priv and cu.id != user_id:
        # Manager? lo permitimos si es manager directo
        target = performance_service.usuario_de_la_organizacion(db, cu, user_id)
        if not target or target.manager_id != cu.id:
            raise error_http(403, "sin_permiso", detail="No tienes acceso a estos planes")
    plans = dev_plan_service.list_plans_for_subject(db, user_id)
    return APIListResponse.ok(items=[dev_plan_service.serialize_plan(p) for p in plans])


@router.get("/dev-plans/{plan_id}", summary="Detalle de un plan de desarrollo")
def get_dev_plan(plan_id: str, db: Session = Depends(get_db),
                 cu: User = Depends(get_current_user)):
    from app.services import dev_plan_service
    plan = dev_plan_service.get_plan(db, plan_id)
    if not plan:
        raise error_http(404, "no_encontrado", detail="Plan no encontrado", que="plan")
    if not dev_plan_service.can_view_plan(current_user=cu, plan=plan, db=db):
        raise error_http(403, "sin_permiso", detail="Sin permisos para ver este plan")
    return APIResponse.ok(data=dev_plan_service.serialize_plan(plan))


@router.post("/dev-plans", summary="Crear plan de desarrollo", status_code=201)
def create_dev_plan(payload: DevPlanIn, db: Session = Depends(get_db),
                    cu: User = Depends(get_current_user)):
    from app.services import dev_plan_service
    # Solo el subject, su manager o admin/HR pueden crear
    target = performance_service.usuario_propio(db, cu, payload.subject_id)
    is_priv = cu.is_superadmin or cu.role in (UserRole.admin, UserRole.hr)
    if not is_priv and cu.id != payload.subject_id and target.manager_id != cu.id:
        raise error_http(403, "sin_permiso", detail="Solo puedes crear planes propios o de tus reportes directos")
    plan = dev_plan_service.create_plan(
        db, subject_id=payload.subject_id, created_by=cu.id,
        organization_id=cu.organization_id,
        title=payload.title, summary=payload.summary,
        campaign_id=payload.campaign_id, cycle_id=payload.cycle_id,
        target_date=payload.target_date, next_review_at=payload.next_review_at,
        goals=[g.model_dump() for g in (payload.goals or [])],
    )
    return APIResponse.ok(data=dev_plan_service.serialize_plan(plan))


@router.patch("/dev-plans/{plan_id}", summary="Actualizar plan de desarrollo")
def patch_dev_plan(plan_id: str, payload: DevPlanUpdate,
                   db: Session = Depends(get_db),
                   cu: User = Depends(get_current_user)):
    from app.services import dev_plan_service
    plan = dev_plan_service.get_plan(db, plan_id)
    if not plan:
        raise error_http(404, "no_encontrado", detail="Plan no encontrado", que="plan")
    if not dev_plan_service.can_edit_plan(current_user=cu, plan=plan, db=db):
        raise error_http(403, "sin_permiso", detail="Sin permisos para editar este plan")
    plan = dev_plan_service.update_plan(db, plan, payload.model_dump(exclude_unset=True))
    return APIResponse.ok(data=dev_plan_service.serialize_plan(plan))


@router.post("/dev-plans/{plan_id}/goals",
             summary="Añadir objetivo al plan", status_code=201)
def add_dev_goal(plan_id: str, payload: DevGoalIn,
                 db: Session = Depends(get_db),
                 cu: User = Depends(get_current_user)):
    from app.services import dev_plan_service
    plan = dev_plan_service.get_plan(db, plan_id)
    if not plan:
        raise error_http(404, "no_encontrado", detail="Plan no encontrado", que="plan")
    if not dev_plan_service.can_edit_plan(current_user=cu, plan=plan, db=db):
        raise error_http(403, "sin_permiso", detail="Sin permisos")
    g = dev_plan_service.add_goal(db, plan, payload.model_dump(exclude_unset=True))
    return APIResponse.ok(data=dev_plan_service.serialize_goal(g))


@router.patch("/dev-goals/{goal_id}", summary="Actualizar objetivo")
def patch_dev_goal(goal_id: str, payload: DevGoalUpdate,
                   db: Session = Depends(get_db),
                   cu: User = Depends(get_current_user)):
    from app.services import dev_plan_service
    enforce_abac(db, cu, "dev_goal", goal_id, action="update")
    g = performance_service.objetivo_propio(db, cu, goal_id)
    if not dev_plan_service.can_edit_plan(current_user=cu, plan=g.plan, db=db):
        raise error_http(403, "sin_permiso", detail="Sin permisos")
    g = dev_plan_service.update_goal(db, g, payload.model_dump(exclude_unset=True))
    return APIResponse.ok(data=dev_plan_service.serialize_goal(g))


@router.delete("/dev-goals/{goal_id}", summary="Eliminar objetivo", status_code=204)
def remove_dev_goal(goal_id: str, db: Session = Depends(get_db),
                    cu: User = Depends(get_current_user)):
    from app.services import dev_plan_service
    enforce_abac(db, cu, "dev_goal", goal_id, action="delete")
    g = performance_service.objetivo_propio(db, cu, goal_id)
    if not dev_plan_service.can_edit_plan(current_user=cu, plan=g.plan, db=db):
        raise error_http(403, "sin_permiso", detail="Sin permisos")
    dev_plan_service.delete_goal(db, g)
    return None
