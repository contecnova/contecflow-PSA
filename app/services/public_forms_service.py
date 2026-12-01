"""Service layer for public intake forms.

Auditorías F7 (30-11-2026, docs/AUDITORIAS.md §16): los campos adicionales de un formulario público
viven en el motor de formularios común. La definición es una plantilla del motor (mismo id que el
formulario, `uso = publico`, una versión congelada por cada cambio) y lo que manda cada persona son
las respuestas del envío (`frm_envios`, mismo id que el envío). El servidor valida lo enviado con la
evaluación común (`evaluar`: obligatorias, tipos, visibilidad) antes de crear el ticket o la tarea.
Las columnas `public_forms.fields_config` y `public_form_submissions.extra_fields` se retiraron en la
migración 242 tras copiarlas y comprobarlas fila a fila. Asunto, descripción, prioridad y categoría
siguen siendo columnas del envío: son el ticket o la tarea que se crea.
"""
import json
import logging
import secrets
import uuid
from typing import Optional

from sqlalchemy.orm import Session

from app.core.paginacion import Pagina, Paginacion, paginar
from app.models.public_forms import PublicForm, PublicFormSubmission
from app.models.service_desk import Ticket, TicketStatus, TicketType, TicketPriority
from app.core.codigos_de_error import ErrorConCodigo

log = logging.getLogger(__name__)

# ── Priority mapping ───────────────────────────────────────────────────────────

_PRIORITY_MAP = {
    "critical": TicketPriority.p1_critical,
    "high": TicketPriority.p2_high,
    "medium": TicketPriority.p3_medium,
    "low": TicketPriority.p4_low,
}

def map_priority(p: str) -> TicketPriority:
    return _PRIORITY_MAP.get(p, TicketPriority.p3_medium)


# ── Form CRUD ──────────────────────────────────────────────────────────────────

ORIGEN_FRM = "envio_publico"


def _plantilla(db: Session, form: PublicForm, crear: bool = False, usuario_id: Optional[str] = None):
    from app.models.formularios import FrmPlantilla
    from app.services.formularios import modulos
    p = db.get(FrmPlantilla, form.id)
    if p is None and crear:
        p = modulos.plantilla_de_modulo(db, form.organization_id, uso="publico", plantilla_id=form.id,
                                        nombres={"es": form.name}, usuario_id=usuario_id)
    return p


def version_y_definicion(db: Session, form: PublicForm):
    """(versión vigente, definición) de los campos adicionales del formulario (vacía si no tiene)."""
    from app.services.formularios import modulos
    p = _plantilla(db, form)
    if p is None:
        return None, {"secciones": []}
    v = modulos.vigente(db, p)
    return v, modulos.definicion(db, v)


def guardar_campos(db: Session, form: PublicForm, campos: list, usuario_id: Optional[str] = None) -> None:
    """Los campos adicionales (forma de siempre `[{id, label, type, required, options}]` o la del motor)."""
    from app.services.formato_regional import idioma
    from app.services.formularios import adaptadores, modulos
    if not campos and _plantilla(db, form) is None:
        return
    p = _plantilla(db, form, crear=True, usuario_id=usuario_id)
    if isinstance(campos, dict) and "secciones" in campos:
        definicion = campos
    else:
        definicion = adaptadores.campos_definicion(campos or [], "publico", idioma(db, org_id=form.organization_id))
    modulos.definir(db, p, definicion, usuario_id=usuario_id)


def campos_de(db: Session, form: PublicForm) -> list:
    from app.services.formularios import adaptadores
    _, definicion = version_y_definicion(db, form)
    return adaptadores.campos_desde_motor(definicion)


def extra_fields_de(db: Session, subs) -> dict:
    """{id del envío: extra_fields (forma de siempre)} de varios envíos en una consulta."""
    from app.services.formularios import adaptadores, modulos
    envios = modulos.envios(db, ORIGEN_FRM, [s.id for s in subs or []])
    # Cierre de F7 (01-12-2026): las definiciones de todas las versiones en bloque (antes, una por envío).
    defs = modulos.definiciones(db, [e.version_id for e in envios.values() if e.version_id])
    return {i: adaptadores.campos_desde_respuestas(defs.get(e.version_id) or {"secciones": []}, e.respuestas)
            for i, e in envios.items()}


def list_forms(db: Session, user_id: str) -> list[PublicForm]:
    return db.query(PublicForm).filter(
        PublicForm.created_by == user_id,
        PublicForm.is_active == True,
    ).all()


def create_form(
    db: Session,
    *,
    name: str,
    description: Optional[str],
    form_type: str,
    is_active: bool,
    target_project_id: Optional[str],
    target_group_id: Optional[str],
    default_priority: str,
    default_category: Optional[str],
    success_message: Optional[str],
    notify_emails: list[str],
    created_by: str,
    fields: Optional[list] = None,
) -> PublicForm:
    form = PublicForm(
        id=str(uuid.uuid4()),
        name=name,
        description=description,
        form_type=form_type,
        token=secrets.token_urlsafe(32),
        is_active=is_active,
        target_project_id=target_project_id,
        target_group_id=target_group_id,
        default_priority=default_priority,
        default_category=default_category,
        success_message=success_message,
        notify_emails=json.dumps(notify_emails),
        created_by=created_by,
    )
    db.add(form)
    db.flush()
    if fields:
        guardar_campos(db, form, fields, created_by)
    db.commit()
    db.refresh(form)
    return form


def get_form_by_id(db: Session, form_id: str) -> Optional[PublicForm]:
    return db.query(PublicForm).filter(
        PublicForm.id == form_id,
        PublicForm.is_active == True,
    ).first()


def update_form(db: Session, form: PublicForm, updates: dict, usuario_id: Optional[str] = None) -> PublicForm:
    if "fields" in updates:
        guardar_campos(db, form, updates.pop("fields") or [], usuario_id)
    for field, value in updates.items():
        if field == "notify_emails":
            setattr(form, field, json.dumps(value))
        else:
            setattr(form, field, value)
    db.commit()
    db.refresh(form)
    return form


def delete_form(db: Session, form: PublicForm) -> None:
    form.is_active = False
    db.commit()


def list_submissions(db: Session, form_id: str, pagina: Optional[Paginacion] = None) -> Pagina:
    q = (
        db.query(PublicFormSubmission)
        .filter(PublicFormSubmission.form_id == form_id)
        .order_by(PublicFormSubmission.submitted_at.desc(), PublicFormSubmission.id)
    )
    return paginar(q, pagina, "forms.submissions")


# ── Public (unauthenticated) ───────────────────────────────────────────────────

def get_active_form_by_token(db: Session, token: str) -> Optional[PublicForm]:
    from sqlalchemy import or_, select
    from app.models.mfa import Organization
    return (
        db.query(PublicForm)
        .filter(PublicForm.token == token, PublicForm.is_active == True,
                # Revision multitenant 2026-11b: el formulario de una empresa
                # desactivada no se sirve ni acepta envios (404, como uno inactivo).
                or_(PublicForm.organization_id.is_(None),
                    PublicForm.organization_id.in_(
                        select(Organization.id).where(Organization.is_active == True))))  # noqa: E712
        .first()
    )


def _next_ticket_number(ticket_type: str, db: Session, org_id: Optional[str] = None) -> str:
    """El numerador comun: antes esta copia no bloqueaba ni miraba la organizacion."""
    from app.services.sla_service import next_ticket_number
    return next_ticket_number(ticket_type, db, org_id)


def destino_de_la_empresa(db: Session, org_id: Optional[str], target_project_id: Optional[str],
                          target_group_id: Optional[str]) -> bool:
    """Auditoria 2026-11-22 (03, medios m-p): el proyecto y el grupo destino
    son de la empresa del formulario. Antes se aceptaba cualquier id, y un
    envio anonimo creaba tickets/tareas en el proyecto o grupo de otra empresa.
    Se compara la empresa explicitamente (un superadmin no lleva filtro)."""
    from app.models.project import Project
    from app.models.service_desk.agents import AgentGroup
    for modelo, ident in ((Project, target_project_id), (AgentGroup, target_group_id)):
        if not ident:
            continue
        fila = db.query(modelo.organization_id).filter(modelo.id == ident).first()
        if fila is None or (org_id is not None and fila[0] != org_id):
            return False
    return True


def validar_destino(form_type: str, target_project_id: Optional[str], *, db: Optional[Session] = None,
                    target_group_id: Optional[str] = None, org_id: Optional[str] = None) -> None:
    """Un formulario de tareas necesita proyecto: una tarea no existe sin él.
    Con `db`, además, proyecto y grupo han de ser de la empresa `org_id`."""
    if form_type not in ("ticket", "task"):
        raise ErrorConCodigo("valor_no_valido", detail="form_type: ticket o task", valor=form_type)
    if form_type == "task" and not target_project_id:
        raise ErrorConCodigo("formulario_sin_proyecto")
    if db is not None and not destino_de_la_empresa(db, org_id, target_project_id, target_group_id):
        raise ErrorConCodigo("formulario_destino_ajeno")


def submit_form(
    db: Session,
    *,
    form: PublicForm,
    submitter_name: Optional[str],
    submitter_email: Optional[str],
    subject: str,
    description: Optional[str],
    priority: str,
    category: Optional[str],
    extra_fields: dict,
    ip_address: Optional[str],
) -> tuple[PublicFormSubmission, Optional[str]]:
    """Guarda el envío y crea el ticket o la tarea, en la empresa del formulario.

    Revisión 2026-11. Medido antes: la petición es anónima, la sesión no tenía
    empresa y el ticket se creaba con `organization_id` vacío, así que ninguna
    empresa lo veía en su Service Desk. Además, `form_type="task"` no creaba
    nada. Ahora todo se hace como la empresa del formulario.
    """
    from app.services.service_desk.ticket_events import como_organizacion

    from app.core.codigos_de_error import error as _error
    from app.services.formularios import adaptadores, modulos

    created_entity_id = None
    created_entity_type = None
    # F7: los campos adicionales se validan con la evaluación común antes de crear nada.
    version, definicion = version_y_definicion(db, form)
    respuestas = adaptadores.campos_respuestas(definicion, extra_fields or {})
    if adaptadores.preguntas_de(definicion):
        resultado = adaptadores.resumen(modulos.evaluar_envio(definicion, respuestas))
        if not resultado["completa"]:
            raise _error(422, "frm_respuestas_incompletas", faltan=", ".join(sorted(resultado["errores_por_pregunta"])))
    with como_organizacion(db, form.organization_id):
        sp = db.begin_nested()
        try:
            # Un formulario antiguo con destino de otra empresa no crea nada alli.
            if not destino_de_la_empresa(db, form.organization_id, form.target_project_id, form.target_group_id):
                raise ErrorConCodigo("formulario_destino_ajeno")
            if form.form_type == "ticket":
                entidad = Ticket(
                    number=_next_ticket_number("incident", db, form.organization_id),
                    ticket_type=TicketType.incident,
                    title=subject[:255],
                    description=description or "",
                    priority=map_priority(priority),
                    support_level="l1",
                    project_id=form.target_project_id,
                    assigned_group_id=form.target_group_id,
                    requester_name=submitter_name,
                    requester_email=submitter_email,
                    source="public_form",
                    status=TicketStatus.new,
                    organization_id=form.organization_id,
                )
            else:
                from app.models.task import Task, TaskPriority, TaskStatus
                from app.services.numbering import next_numbered_code
                quien = " · ".join(x for x in (submitter_name, submitter_email) if x)
                entidad = Task(
                    code=next_numbered_code(db, "task", prefix="TSK", padding=5),
                    project_id=form.target_project_id,
                    title=subject[:500],
                    description=(description or "") + (f"\n\n— {quien}" if quien else ""),
                    priority=TaskPriority(priority) if priority in TaskPriority.__members__ else TaskPriority.medium,
                    status=TaskStatus.todo,
                    organization_id=form.organization_id,
                )
            db.add(entidad)
            db.flush()
            sp.commit()
            created_entity_id, created_entity_type = entidad.id, form.form_type
        except Exception as exc:
            sp.rollback()
            log.warning("No se pudo crear %s desde el formulario %s: %s", form.form_type, form.id, exc)

        sub = PublicFormSubmission(
            id=str(uuid.uuid4()),
            form_id=form.id,
            submitter_name=submitter_name,
            submitter_email=submitter_email,
            subject=subject,
            description=description,
            priority=priority,
            category=category,
            created_entity_id=created_entity_id,
            created_entity_type=created_entity_type,
            ip_address=ip_address,
            organization_id=form.organization_id,
        )
        db.add(sub)
        db.flush()
        if respuestas or version is not None:
            modulos.guardar_envio(db, form.organization_id, uso="publico", origen_tipo=ORIGEN_FRM, origen_id=sub.id,
                                  version=version, respuestas=respuestas, estado="enviado", definicion_=definicion)
        form.submission_count = (form.submission_count or 0) + 1
        db.commit()

    return sub, created_entity_id


def avisar_por_correo(form_nombre: str, destinatarios: list, asunto: str, descripcion: Optional[str],
                      remitente: Optional[str], referencia: Optional[str]) -> None:
    """Avisa a `notify_emails` de un envío (revisión 2026-11: se guardaban y no se usaban)."""
    from html import escape
    from app.core.segundo_plano import encolar
    from app.services.notification_service import send_email_notification
    cuerpo = (f"<p><strong>{escape(form_nombre)}</strong></p><p>{escape(asunto)}</p>"
              f"<p>{escape(descripcion or '')}</p><p>{escape(remitente or '')}</p>"
              + (f"<p>{escape(referencia)}</p>" if referencia else ""))
    for destino in destinatarios or []:
        try:
            encolar(send_email_notification, destino, f"[{form_nombre}] {asunto}", cuerpo)
        except Exception:
            log.warning("No se pudo avisar a %s del formulario %s", destino, form_nombre, exc_info=True)


# ── Serialization helper ───────────────────────────────────────────────────

def serialize_form(form) -> dict:
    import json as _json
    from sqlalchemy.orm import object_session
    db = object_session(form)
    return {
        "id": form.id,
        "name": form.name,
        "description": form.description,
        "form_type": form.form_type,
        "token": form.token,
        "is_active": form.is_active,
        "target_project_id": form.target_project_id,
        "target_group_id": form.target_group_id,
        "default_priority": form.default_priority,
        "default_category": form.default_category,
        "success_message": form.success_message,
        "notify_emails": _json.loads(form.notify_emails or "[]"),
        "submission_count": form.submission_count,
        "created_by": form.created_by,
        "created_at": form.created_at.isoformat() if form.created_at else None,
        "public_url": f"/intake/{form.token}",
        # F7: los campos adicionales (forma de siempre) y su definición en el motor común.
        "fields": campos_de(db, form) if db is not None else [],
        "formulario": version_y_definicion(db, form)[1] if db is not None else {"secciones": []},
    }
