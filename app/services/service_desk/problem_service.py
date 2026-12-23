import logging
from datetime import datetime, timezone

from sqlalchemy.orm import Session, joinedload

from app.models.service_desk._enums import ESTADOS_DE_PROBLEMA_RESUELTOS, ProblemStatus
from app.models.project import Project
from app.models.service_desk import Problem, Ticket
from app.models.user import User
from app.schemas.service_desk import ProblemIn, ProblemUpdateIn
from app.services.service_desk.scoping import (
    scope_problem_query as _scope_problem_query,
    scope_ticket_query as _scope_ticket_query,
)
from app.services.sla_service import next_problem_number as _next_problem_number
from app.core.errores import ErrorDeDominio
from app.core.codigos_de_error import ErrorConCodigo, desde_valor, error
from app.core.config import settings  # topes de tokens de IA (19-11-2026)
import json as _json
from app.models.service_desk import IncidentToProblem
from app.services.service_desk.change_service import build_change_request, next_change_number
from app.services.sla_service import next_problem_number
from app.services.textos_de_salida import texto_para

logger = logging.getLogger(__name__)


def cerrar_problema(db, current_user, problem_id: str) -> dict:
    """Cierra un problema. Es lo que hace el boton de borrar de la interfaz.

    Auditoria 2026-08 (hallazgo 37). `DELETE /sd/problems/{id}` **no existia**,
    asi que el boton de borrar de `ITSMKnowledgeTab` **no hacia nada** — uno de
    los dos borrados silenciosos que la auditoria dejo anotados.

    **No borra la fila**, y eso es la decision de fondo: un problema es el
    registro de una investigacion, con su analisis de causa raiz, sus incidentes
    vinculados y su posible entrada en la base de errores conocidos. Borrarlo
    dejaria huerfano todo eso. `ProblemStatus` no tiene `cancelled`, asi que el
    estado terminal es `closed`, que es el que ya usa el resto del modulo.

    Idempotente: cerrar uno ya cerrado no es un error.
    """
    from app.models.service_desk import ProblemStatus

    problema = get_scoped_problem_or_404(db, current_user, problem_id)
    ya_estaba = problema.status == ProblemStatus.closed
    if not ya_estaba:
        problema.status = ProblemStatus.closed

        problema.resolved_at = (
            problema.resolved_at or datetime.now(timezone.utc))
    return {
        "ok": True,
        "id": problema.id,
        "status": ProblemStatus.closed.value,
        "already_closed": ya_estaba,
    }


def list_problems_payload(db: Session, current_user: User, page: int, page_size: int) -> list[dict]:
    q = db.query(Problem).options(
        joinedload(Problem.ci),
        joinedload(Problem.owner),
        joinedload(Problem.related_tickets),
    )
    q = _scope_problem_query(q, db, current_user)
    problems = (
        q.order_by(Problem.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return [
        {
            "id": p.id,
            "number": p.number,
            "title": p.title,
            "description": p.description,
            "status": p.status,
            "priority": p.priority,
            "root_cause": p.root_cause,
            "workaround": p.workaround,
            # Auditoria 2026-11: sin este campo la interfaz lo pisaba con "" al editar.
            "fix_description": p.fix_description,
            "ci_name": p.ci.name if p.ci else None,
            "owner_name": p.owner.full_name if p.owner else None,
            # PENDIENTE 59: el responsable (no se muestra) no aprueba su propio análisis de causa.
            "owner_user_id": p.owner_user_id,
            "related_ticket_count": len(p.related_tickets),
            "created_at": str(p.created_at)[:10],
            "resolved_at": str(p.resolved_at)[:10] if p.resolved_at else None,
        }
        for p in problems
    ]


def _validate_problem_org_constraints(db: Session, current_user: User, project_id: str = None, owner_user_id: str = None, *, update: bool = False) -> None:
    if current_user.is_superadmin or not current_user.organization_id:
        return

    if project_id:
        project = db.query(Project).filter(
            Project.id == project_id,
            Project.organization_id == current_user.organization_id,
        ).first()
        if not project:
            if update:
                raise error(403, "mover_fuera_de_empresa", detail="No puedes mover problemas fuera de tu organización")
            raise error(403, "proyecto_fuera_de_empresa", detail="No puedes crear problemas para proyectos fuera de tu organización")

    if owner_user_id:
        owner = db.query(User).filter(User.id == owner_user_id).first()
        if not owner or owner.organization_id != current_user.organization_id:
            raise error(403, "responsable_fuera_de_empresa", detail="No puedes asignar un owner fuera de tu organización")


def create_problem_record(db: Session, current_user: User, payload: ProblemIn) -> Problem:
    _validate_problem_org_constraints(
        db,
        current_user,
        project_id=payload.project_id,
        owner_user_id=payload.owner_user_id,
        update=False,
    )
    datos = payload.model_dump(exclude={"status"})
    publicar = payload.status == ProblemStatus.known_error.value
    problem = Problem(number=_next_problem_number(db), **datos)
    if payload.status and not publicar:
        problem.status = ProblemStatus(payload.status)
        if problem.status in ESTADOS_DE_PROBLEMA_RESUELTOS:
            problem.resolved_at = datetime.now(timezone.utc)
    db.add(problem)
    if publicar:
        _publicar_error_conocido(db, current_user, problem)
    return problem


def _publicar_error_conocido(db: Session, current_user: User, problem: Problem) -> None:
    """Un problema en «error conocido» tiene que estar en la base de errores conocidos: las dos cosas a la vez."""
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    # import tardío: ciclo con app.services.service_desk.known_error_service
    from app.services.service_desk.known_error_service import promote_to_known_error
    db.flush()
    db.refresh(problem)   # los enumerados del alta llegan como texto
    try:
        promote_to_known_error(db, problem)
    except ErrorConCodigo as exc:
        raise desde_valor(400, exc)
    audit_log(db, current_user, "CREATE", "sd_known_errors", problem.id, problem.number,
              new_values={"title": problem.title, "workaround": problem.workaround})


def get_scoped_problem_or_404(db: Session, current_user: User, problem_id: str) -> Problem:
    problem = _scope_problem_query(db.query(Problem), db, current_user).filter(Problem.id == problem_id).first()
    if not problem:
        raise ErrorDeDominio(404)
    return problem


def apply_problem_update(db: Session, current_user: User, problem: Problem, payload: ProblemUpdateIn) -> None:
    _validate_problem_org_constraints(
        db,
        current_user,
        project_id=None,   # la edición no mueve de proyecto (leerlo del cuerpo daba un 500 en todas las ediciones)
        owner_user_id=payload.owner_user_id,
        update=True,
    )
    datos = payload.model_dump(exclude_unset=True)
    publicar = datos.get("status") == ProblemStatus.known_error.value and problem.status != ProblemStatus.known_error
    if publicar:
        datos.pop("status")
    for k, v in datos.items():
        setattr(problem, k, v)
    if problem.status == ProblemStatus.known_error and not (problem.workaround or "").strip():
        # La regla vale también después de publicarlo: no se puede vaciar.
        raise desde_valor(400, ErrorConCodigo("error_conocido_sin_solucion_temporal",
                                              detail="A known error must keep its workaround"))
    if publicar:
        _publicar_error_conocido(db, current_user, problem)
    else:
        # import tardío: ciclo con app.services.service_desk.known_error_service
        from app.services.service_desk.known_error_service import copiar_del_problema
        copiar_del_problema(db, problem)
    if payload.status in ESTADOS_DE_PROBLEMA_RESUELTOS:
        problem.resolved_at = datetime.now(timezone.utc)


def link_ticket_to_problem_record(db: Session, current_user: User, problem_id: str, ticket_id: str) -> None:
    problem = get_scoped_problem_or_404(db, current_user, problem_id)
    ticket = _scope_ticket_query(db.query(Ticket), db, current_user).filter(Ticket.id == ticket_id).first()
    if not ticket:
        raise ErrorDeDominio(404)
    ticket.problem_id = problem.id


def unlink_ticket_from_problem_record(db: Session, current_user: User, problem_id: str, ticket_id: str) -> None:
    """Quita el ticket del problema: la FK del ticket y la fila de `sd_incident_to_problem`."""
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    problem = get_scoped_problem_or_404(db, current_user, problem_id)
    ticket = _scope_ticket_query(db.query(Ticket), db, current_user).filter(Ticket.id == ticket_id).first()
    if not ticket:
        raise ErrorDeDominio(404)
    quitadas = db.query(IncidentToProblem).filter(
        IncidentToProblem.problem_id == problem.id, IncidentToProblem.ticket_id == ticket.id,
    ).delete(synchronize_session=False)
    if not quitadas and ticket.problem_id != problem.id:
        raise ErrorDeDominio(404)
    if ticket.problem_id == problem.id:
        ticket.problem_id = None
    audit_log(db, current_user, "UPDATE", "sd_problems", problem.id, problem.number,
              old_values={"ticket": ticket.number}, new_values={"ticket": None})


# ── RCA with AI ───────────────────────────────────────────────────────────────

def _t(db: Session, clave: str, org_id=None, user_id=None, **datos) -> str:
    """Texto de este servicio en el idioma del usuario o de la empresa."""
    return texto_para(db, clave, user_id=user_id, org_id=org_id, **datos)


def suggest_rca_from_ai(db: Session, problem: Problem, user_id: str | None = None) -> dict:
    """Call the configured AI provider to suggest a root cause for *problem*.

    Gathers the descriptions of all linked tickets and asks the AI to identify
    the most likely root cause, type, and a suggested workaround.

    Returns:
        {
          "root_cause": str,
          "rca_type": str,          # hardware | software | process | human | network | unknown
          "workaround": str,
          "confidence": int,         # 0-100
          "provider_used": str,
        }

    Saves suggestions to problem.rca_ai_suggestion (JSON) and
    problem.rca_type if not already set. Does NOT commit.
    """
    from app.services.ai_provider_service import call_ai

    linked_tickets = (
        db.query(Ticket)
        .filter(Ticket.problem_id == problem.id)
        .all()
    )
    ticket_summaries = "\n".join(
        f"- [{t.number}] {t.title}: {(t.description or '')[:300]}"
        for t in linked_tickets
    ) or "(no linked tickets)"

    prompt = (
        "You are an ITIL-certified problem manager performing Root Cause Analysis.\n\n"
        f"Problem title: {problem.title}\n"
        f"Problem description: {problem.description}\n\n"
        f"Linked incidents ({len(linked_tickets)}):\n{ticket_summaries}\n\n"
        "Identify the most likely root cause. Respond ONLY with valid JSON:\n"
        '{"root_cause": "...", "rca_type": "hardware|software|process|human|network|unknown", '
        '"workaround": "...", "confidence": 0-100}'
    )

    provider_used = "unknown"
    suggestion: dict = {}

    try:
        result = call_ai(
            db=db,
            messages=[{"role": "user", "content": prompt}],
            system="You are an ITIL problem manager. Respond only with valid JSON.",
            max_tokens=settings.AI_BRIEF_ANSWER_MAX_TOKENS,
            # Segunda auditoria 2026-11 (#33): desde el worker no hay usuario;
            # sin la organizacion no aplicaban su tope de gasto ni su proveedor.
            organization_id=getattr(problem, "organization_id", None),
            # Auditoria 2026-11-22 (4.3): con el usuario si lo hay (endpoint).
            user_id=user_id,
        )
        # Auditoria 2026-11-22 (A-SD10): `call_ai` devuelve texto; hacer
        # `.get(...)` sobre el lanzaba AttributeError y la RCA con IA caia
        # siempre en «manual RCA required».
        raw = (result if isinstance(result, str) else (result or {}).get("content", "") or "").strip()

        # Extract JSON from response (may be wrapped in markdown)
        start = raw.find("{")
        end = raw.rfind("}") + 1
        if start >= 0 and end > start:
            suggestion = _json.loads(raw[start:end])
            provider_used = "ai"
        else:
            # Sin JSON es un aviso (sin proveedor, bloqueo de politica...): no
            # se escribe como causa raiz del problema.
            suggestion = {"root_cause": "", "rca_type": "unknown", "confidence": 0,
                          "workaround": "", "ai_message": raw[:500]}
    except Exception as exc:
        logger.warning("suggest_rca_from_ai: AI call failed: %s", exc)
        suggestion = {
            "root_cause": _t(db, "problema.rca_manual", getattr(problem, "organization_id", None), user_id),
            "rca_type": "unknown",
            "confidence": 0,
            "workaround": "",
        }

    suggestion["provider_used"] = provider_used

    # Persist to problem (caller must commit)
    problem.rca_ai_suggestion = _json.dumps(suggestion)
    if not problem.rca_type and suggestion.get("rca_type"):
        problem.rca_type = suggestion["rca_type"]
    if not problem.root_cause and suggestion.get("root_cause"):
        problem.root_cause = suggestion["root_cause"]
    if not problem.workaround and suggestion.get("workaround"):
        problem.workaround = suggestion["workaround"]

    return suggestion


# ── Auto-create problem from correlated tickets ───────────────────────────────

def create_problem_from_correlation(
    db: Session,
    ticket_ids: list[str],
    category: str,
    priority: str,
    auto_rca: bool = True,
) -> Problem:
    """Create a new Problem and link all provided ticket IDs to it.

    Optionally triggers AI-based RCA suggestion immediately.
    Does NOT commit — caller must commit.
    """

    # Build a descriptive title from the most common words in ticket titles
    tickets = db.query(Ticket).filter(Ticket.id.in_(ticket_ids)).all()
    if not tickets:
        raise error(400, "sin_tickets_para_correlacion", detail="No tickets found for correlation")

    # Use the first ticket title as a base if we have few tickets
    org_idioma = tickets[0].organization_id
    base_title = tickets[0].title if tickets else _t(db, "problema.auto.base", org_idioma)
    title = _t(db, "problema.auto.titulo", org_idioma, base=category or base_title, n=len(tickets))

    description = (
        _t(db, "problema.auto.descripcion", org_idioma, n=len(tickets), categoria=category, prioridad=priority)
        + "\n\n"
        + "\n".join(f"- [{t.number}] {t.title}" for t in tickets)
    )

    # La deteccion corre en el worker, sin organizacion en la sesion: el
    # problema es de la organizacion de sus tickets.
    org_id = tickets[0].organization_id
    problem = Problem(
        organization_id=org_id,
        number=next_problem_number(db, org_id),
        title=title,
        description=description,
        priority=priority,
        status="open",
        auto_detected=True,
        affected_services_json=_json.dumps(
            list({t.ci_id for t in tickets if t.ci_id})
        ),
    )
    db.add(problem)
    db.flush()  # get problem.id before linking

    # Link all tickets
    for ticket in tickets:
        ticket.problem_id = problem.id

    # Optionally trigger AI RCA
    if auto_rca:
        try:
            suggest_rca_from_ai(db, problem)
        except Exception as exc:
            logger.warning("Auto-RCA failed during problem creation: %s", exc)

    logger.info(
        "Auto-created Problem %s from %d correlated tickets (category=%s)",
        problem.number,
        len(tickets),
        category,
    )
    return problem


# ── Problem → Change (RFC) flow ───────────────────────────────────────────────

def create_change_from_problem(
    db: Session,
    current_user: User,
    problem_id: str,
    change_type: str = "normal",
    planned_start: str | None = None,
    planned_end: str | None = None,
    custom_title: str | None = None,
    custom_description: str | None = None,
) -> dict:
    """Create an ITSMChangeRequest linked to a Problem to address its root cause.

    Prefills the RFC from the problem's root_cause, workaround, and linked CIs.
    Does NOT commit — caller must commit.

    Returns a dict with the new change's id, number, and status.
    """

    problem = get_scoped_problem_or_404(db, current_user, problem_id)

    linked_tickets = db.query(Ticket).filter(Ticket.problem_id == problem.id).all()
    affected_cis: list[str] = []
    try:
        if problem.affected_services_json:
            affected_cis = _json.loads(problem.affected_services_json)
    # intentional: best-effort fallback, log noise outweighs diagnostic value
    except Exception:
        logger.warning("create_change_from_problem: no se pudo crear el cambio desde el problema", exc_info=True)

    def _u(clave: str, **datos) -> str:
        return _t(db, clave, getattr(problem, "organization_id", None), current_user.id, **datos)

    title = custom_title or _u("problema.rfc.titulo", titulo=problem.title[:200])
    description = custom_description or _u(
        "problema.rfc.descripcion", numero=problem.number,
        causa=problem.root_cause or _u("problema.rfc.pendiente"),
        workaround=problem.workaround or _u("problema.rfc.ninguno"),
        incidentes=", ".join(t.number for t in linked_tickets) or _u("problema.rfc.ninguno"),
        descripcion=problem.description or "")

    # Map problem priority to change risk
    _risk_map = {
        "p1_critical": "critical",
        "p2_high": "high",
        "p3_medium": "medium",
        "p4_low": "low",
    }
    # Auditoria 2026-11-22 (4.4): el valor del enum; `str()` daba «TicketPriority.p1_critical».
    risk = _risk_map.get(str(getattr(problem.priority, "value", problem.priority)), "medium")

    payload = {
        "title": title,
        "description": description,
        "change_type": change_type,
        "risk": risk,
        "priority": getattr(problem.priority, "value", problem.priority) if problem.priority else "p3_medium",
        "business_justification": _u("problema.rfc.justificacion", numero=problem.number),
        "impact_description": _u("problema.rfc.impacto", cis=", ".join(affected_cis) or _u("problema.rfc.por_determinar")),
        "related_problem_id": problem.id,
        "rollback_plan": problem.workaround or _u("problema.rfc.vuelta_atras"),
    }
    if planned_start:
        payload["planned_start"] = planned_start
    if planned_end:
        payload["planned_end"] = planned_end

    number = next_change_number(db)
    change = build_change_request(payload, requester_id=current_user.id, number=number)
    db.add(change)
    db.flush()

    logger.info(
        "Change %s created from Problem %s by %s",
        change.number,
        problem.number,
        current_user.id,
    )
    return {"id": change.id, "number": change.number, "status": getattr(change.status, "value", change.status)}
